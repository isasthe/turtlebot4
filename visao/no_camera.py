"""Completa cada detecção feita dentro da OAK-D com cor e posição, e avisa o coordenador.

Roda na Raspberry, depois do carregar_modelo.sh, com a pasta missao/ ao lado de visao/ (como no repo):
  python3 visao/no_camera.py --ros-args -r __ns:=/robot1 -p modelo:=$HOME/isac_visao/ep30.json -p cor:=preta
  Foto de cada observação (ensaio de um robô só): -p fotos:=$HOME/isac_visao/fotos
Saídas:
  <ns>/visao/deteccoes  tudo o que passou do limiar. x, y: metros a partir de base_footprint (x à frente,
                        y à esquerda); x_mapa, y_mapa com a localização ligada; null quando não há como calcular.
  /missao/observacao    o que o coordenador lê: {"robo", "objeto", "x", "y", "confianca", "distancia"} no mapa, só do
                        3º quadro seguido em diante, até `alcance` m e, na garrafa, na cor pedida (sem cor, só `bottle`).
A cor vem de /missao/estado (pedido da rodada); sem ela, do parâmetro `cor`. Calibração: robot1; `horizonte` ajusta a inclinação de cada câmera.
"""

import json
import os
import sys
import time
from math import hypot
from pathlib import Path

import cv2
import numpy as np
import rclpy
from message_filters import ApproximateTimeSynchronizer, Subscriber
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Image
from rclpy.time import Time
from std_msgs.msg import String
from tf2_ros import Buffer, TransformException
from vision_msgs.msg import Detection2DArray

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from missao.detectores import CORES, TRANSPARENTE, cor_do_objeto, cor_dominante, fracao_da_cor  # noqa: E402
from missao.percepcao_camera import (HORIZONTE, com_horizonte, ligar_tf, ponto_no_chao,  # noqa: E402
                                     transformacao_no_mapa, transformar)

FRACAO_MINIMA = 0.3  # o mesmo limiar de cor usado em missao/
# Confiança mínima por classe, medida na OAK-D (visao/visao.md). A câmera já corta em 0,10
# (confidence_threshold do .json), o menor valor daqui.
LIMIARES = {'rubiks_cube': 0.10, 'bottle': 0.20, 'skateboard': 0.30}
LIMIAR_PADRAO = 0.25  # classes ainda não medidas
# Classe do modelo -> id no catálogo da missão. Só os objetos da prova saem daqui.
NOMES = {'bottle': 'garrafa', 'skateboard': 'garrafa', 'sports ball': 'bola', 'rubiks_cube': 'cubo', 'teddy bear': 'urso'}
# `skateboard` é o que o modelo diz das garrafas térmicas preta, bege e vermelha (09/12): só vale com a cor pedida conferida.
# Filtro de borda: caixa que encosta na borda da imagem não vira observação. EM ANÁLISE, desligado por padrão
# (-p borda:=0); ligue com -p borda:=3. A favor: em 10/12 o piso tátil (cubo 0,75) e um móvel branco (cubo
# 0,13) do robot2 estavam no canto. Contra: um objeto real visto só de lado, no canto da imagem, deixa de
# contar. O fundo da imagem não muda nada: base cortada embaixo já fica sem posição (ponto_no_chao).
# Ligado, só na rodada de 10/12 22:31, que não teve nenhuma observação (causa não provada). O registro
# abaixo diz quantas caixas reais e falsas encostam na borda antes de decidir.
BORDA_PADRAO = 0     # px
# Registro: uma linha por objeto e motivo a cada REGISTRO_S, no no_camera.log (trazido ao PC pelo rodada.sh).
REGISTRO_S = 2.0
# Largura física máxima (m) de cada objeto, estimada pela caixa e pela distância no chão. Mede-se: cubo 0,05 a 0,06 m (robot1 e
# robot2, 11/12); o piso tátil amarelo e vermelho que o modelo chamou de cubo 0,75 deu 0,12 a 0,14 m. `-p largura_cubo:=0` desliga.
LARGURA_CUBO = 0.10
QUADROS_SEGUIDOS = 3  # antes de avisar o coordenador. Sugestão ainda não testada no robô


def main():
    """Sobe o nó; existe porque a câmera dá classe e caixa, mas a missão precisa de cor e posição no mapa."""
    rclpy.init()
    no = rclpy.create_node('visao_cor')
    modelo = no.declare_parameter('modelo', '').value
    cor_fixa = cor_do_objeto(no.declare_parameter('cor', '').value)
    alcance = no.declare_parameter('alcance', 2.5).value      # o mesmo de percepcao.alcance no lab.yaml
    borda = no.declare_parameter('borda', BORDA_PADRAO).value  # px; 0 desliga o filtro de borda (em análise)
    largura_cubo = no.declare_parameter('largura_cubo', LARGURA_CUBO).value   # m; 0 desliga
    registrado = {}   # (objeto, motivo) -> instante da última linha no log

    def registrar(item, objeto, motivo):
        """Toda detecção de objeto da prova vai ao log com o destino, para saber por que não virou observação."""
        agora = time.monotonic()
        if agora - registrado.get((objeto, motivo), 0.0) < REGISTRO_S:
            return
        registrado[(objeto, motivo)] = agora
        d = f"{hypot(item['x'], item['y']):.2f} m" if item.get('x') is not None else 'sem distância'
        larg = f" larg {item['largura']:.2f} m" if item.get('largura') is not None else ''
        no.get_logger().info(f"{objeto} ({item['classe']} {item['confianca']:.2f}) caixa {item['caixa']} {d} "
                             f"mapa ({item.get('x_mapa')}, {item.get('y_mapa')}){larg}: {motivo}")
    K = com_horizonte(no.declare_parameter('horizonte', HORIZONTE).value)   # inteiro, por robô: scripts/robos.sh
    # Pasta para uma foto de cada observação publicada (no máximo uma por objeto a cada 5 s); vazio, não grava.
    # Para ensaios de um robô só, em que nenhum outro robô confirma o objeto (10/12).
    fotos = no.declare_parameter('fotos', '').value
    if fotos:
        os.makedirs(fotos, exist_ok=True)
    ultima_foto = {}
    robo = no.get_namespace().strip('/')
    with open(modelo) as arquivo:
        nomes = json.load(arquivo)['mappings']['labels']
    saida = no.create_publisher(String, 'visao/deteccoes', 10)
    observacao = no.create_publisher(String, '/missao/observacao', 20)
    tf = Buffer()
    ligar_tf(no, tf, robo)
    pedido = {'cores': {}}   # objeto -> cor pedida
    no.create_subscription(String, '/missao/estado',
                           lambda m: pedido.update(cores=json.loads(m.data).get('cores') or {}), 10)
    contagem = {}   # objeto -> quadros seguidos em que apareceu

    def chegou(deteccoes, quadro):
        imagem = np.frombuffer(quadro.data, np.uint8).reshape(quadro.height, quadro.width, 3)
        hsv = cv2.cvtColor(imagem, cv2.COLOR_BGR2HSV if quadro.encoding == 'bgr8' else cv2.COLOR_RGB2HSV)
        try:   # a ligação base → câmera é fixa: vale a última recebida
            pose = tf.lookup_transform('base_footprint', quadro.header.frame_id, Time()).transform
        except TransformException as erro:
            pose = None
            no.get_logger().warn(f'sem TF da câmera: {erro}', throttle_duration_sec=5.0)
        try:   # onde o robô estava no mapa no instante da foto; sem localização ligada não há `map`
            no_mapa = transformacao_no_mapa(tf, 'base_footprint', Time.from_msg(quadro.header.stamp)).transform
        except TransformException as erro:
            no_mapa = None
            no.get_logger().warn(f'sem posição no mapa: {erro}', throttle_duration_sec=5.0)
        lista, melhores = [], {}
        for d in deteccoes.detections:
            hipotese, caixa = d.results[0].hypothesis, d.bbox
            classe = nomes[int(hipotese.class_id)]
            if classe not in NOMES:
                continue
            cx, cy = caixa.center.position.x, caixa.center.position.y
            u0, u1 = (int(max(0, cx + s * caixa.size_x / 2)) for s in (-1, 1))
            v0, v1 = (int(max(0, cy + s * caixa.size_y / 2)) for s in (-1, 1))
            item = {'classe': classe, 'confianca': round(hipotese.score, 2),
                    'caixa': [u0, v0, u1, v1], 'x': None, 'y': None, 'x_mapa': None, 'y_mapa': None}
            if hipotese.score < LIMIARES.get(classe, LIMIAR_PADRAO):
                registrar(item, NOMES[classe], f'confiança abaixo de {LIMIARES.get(classe, LIMIAR_PADRAO)}')
                continue
            if pose:
                tr, q = pose.translation, pose.rotation
                chao = ponto_no_chao((u0, v0, u1, v1), (tr.x, tr.y, tr.z), (q.x, q.y, q.z, q.w), K,
                                     altura_imagem=quadro.height)
                if chao:
                    item.update(x=round(chao[0], 2), y=round(chao[1], 2))
                if chao and no_mapa:
                    tr, q = no_mapa.translation, no_mapa.rotation
                    x, y, _ = transformar((*chao, 0.0), (tr.x, tr.y, tr.z), (q.x, q.y, q.z, q.w))
                    item.update(x_mapa=round(float(x), 2), y_mapa=round(float(y), 2))
            objeto = NOMES[classe]
            cor = cor_do_objeto(pedido['cores'].get(objeto) or '') or (cor_fixa if objeto == 'garrafa' else None)
            if cor == TRANSPARENTE and objeto == 'garrafa':
                # Sem cor: vale o formato (só `bottle`) e nenhuma cor da tabela pode dominar a caixa (medido em 09/12:
                # transparente até 0,09 em cada cor; vermelha, preta e bege 0,53 a 0,75).
                caixa_hsv = hsv[v0:v1, u0:u1]
                fracao = max(fracao_da_cor(caixa_hsv, np.ones(caixa_hsv.shape[:2], bool), c) for c in CORES)
                item.update(cor=cor, fracao_cor=round(fracao, 2), confere=classe == 'bottle' and fracao < FRACAO_MINIMA)
            elif objeto != 'cubo' and (cor not in (None, TRANSPARENTE) or (objeto == 'garrafa' and classe != 'bottle')):
                dentro = np.zeros(hsv.shape[:2], bool)
                dentro[v0:v1, u0:u1] = True
                fracao = fracao_da_cor(hsv, dentro, cor) if cor else 0.0
                item.update(cor=cor, fracao_cor=round(fracao, 2), confere=fracao >= FRACAO_MINIMA)
            lista.append(item)
            margem = max(borda, 3)    # mede sempre (3 px), mesmo com o filtro desligado
            item['na_borda'] = (u0 <= margem or v0 <= margem or u1 >= quadro.width - margem
                                or v1 >= quadro.height - margem)
            if item['x'] is not None:
                item['largura'] = round((u1 - u0) * hypot(item['x'], item['y']) / K[0][0], 3)
            if item['x'] is None:
                motivo = 'sem posição no chão (sem TF da câmera ou caixa acima do horizonte)'
            elif item['x_mapa'] is None:
                motivo = 'sem posição no mapa'
            elif hypot(item['x'], item['y']) > alcance:
                motivo = f'além do alcance de {alcance} m'
            elif objeto == 'cubo' and largura_cubo and item['largura'] > largura_cubo:
                motivo = f"largura {item['largura']} m maior que a de um cubo ({largura_cubo} m)"
            elif not item.get('confere', True):
                motivo = f"cor não confere ({item.get('cor')}, fração {item.get('fracao_cor')})"
            elif borda and item['na_borda']:
                motivo = 'na borda da imagem (filtro ligado)'
            else:
                motivo = 'candidata' + (' (na borda; filtro desligado)' if item['na_borda'] else '')
                if item['confianca'] > melhores.get(objeto, {}).get('confianca', 0):
                    melhores[objeto] = item
            registrar(item, objeto, motivo)
        saida.publish(String(data=json.dumps(lista, ensure_ascii=False)))
        if not (pose and no_mapa):
            return                 # quadro sem TF não conta nem zera a sequência
        seguidos = {objeto: contagem.get(objeto, 0) + 1 for objeto in melhores}
        contagem.clear()
        contagem.update(seguidos)
        for objeto, item in melhores.items():
            if contagem[objeto] >= QUADROS_SEGUIDOS:
                registrar(item, objeto, f'OBSERVAÇÃO publicada ({contagem[objeto]} quadros seguidos)')
                # Cor vista, para o operador saber qual achou mesmo sem ter dito a cor: a pedida, se conferiu;
                # senão a dominante na caixa. O cubo mágico tem várias cores: fica sem.
                vista = item.get('cor') if item.get('confere') else None
                if vista is None and objeto != 'cubo':
                    u0, v0, u1, v1 = item['caixa']
                    caixa_hsv = hsv[v0:v1, u0:u1]
                    vista = cor_dominante(caixa_hsv, np.ones(caixa_hsv.shape[:2], bool), FRACAO_MINIMA)
                observacao.publish(String(data=json.dumps(
                    {'robo': robo, 'objeto': objeto, 'x': item['x_mapa'], 'y': item['y_mapa'],
                     'confianca': item['confianca'], 'distancia': round(hypot(item['x'], item['y']), 2),
                     'cor': vista})))
                agora = time.time()
                if fotos and agora - ultima_foto.get(objeto, 0) > 5:
                    ultima_foto[objeto] = agora
                    foto = cv2.cvtColor(imagem, cv2.COLOR_RGB2BGR) if quadro.encoding == 'rgb8' else imagem.copy()
                    u0, v0, u1, v1 = item['caixa']
                    cv2.rectangle(foto, (u0, v0), (u1, v1), (0, 255, 0), 2)
                    cv2.putText(foto, f"{objeto} {item['confianca']:.2f} mapa ({item['x_mapa']}, {item['y_mapa']})",
                                (5, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
                    cv2.imwrite(os.path.join(fotos, time.strftime(f'{objeto}-%H%M%S.jpg')), foto)

    entradas = [Subscriber(no, tipo, topico, qos_profile=qos_profile_sensor_data)
                for tipo, topico in ((Detection2DArray, 'oakd/nn/detections'),
                                     (Image, 'oakd/nn/passthrough/image_raw'))]
    ApproximateTimeSynchronizer(entradas, queue_size=10, slop=0.05).registerCallback(chegou)
    rclpy.spin(no)


if __name__ == '__main__':
    main()
