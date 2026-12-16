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
from missao.detectores import cor_do_objeto  # noqa: E402
from missao.percepcao_camera import HORIZONTE, com_horizonte, ligar_tf, transformacao_no_mapa  # noqa: E402
from visao.comum import BORDA_PADRAO, LARGURA_CUBO, Visao  # noqa: E402


def main():
    """Sobe o nó; existe porque a câmera dá classe e caixa, mas a missão precisa de cor e posição no mapa."""
    rclpy.init()
    no = rclpy.create_node('visao_cor')
    modelo = no.declare_parameter('modelo', '').value
    cor_fixa = cor_do_objeto(no.declare_parameter('cor', '').value)
    alcance = no.declare_parameter('alcance', 2.5).value      # o mesmo de percepcao.alcance no lab.yaml
    borda = no.declare_parameter('borda', BORDA_PADRAO).value  # px; 0 desliga o filtro de borda (em análise)
    largura_cubo = no.declare_parameter('largura_cubo', LARGURA_CUBO).value   # m; 0 desliga
    K = com_horizonte(no.declare_parameter('horizonte', HORIZONTE).value)   # inteiro, por robô: scripts/robos.sh
    # Pasta para uma foto de cada observação publicada (no máximo uma por objeto a cada 5 s); vazio, não grava.
    # Para ensaios de um robô só, em que nenhum outro robô confirma o objeto (10/12).
    fotos = no.declare_parameter('fotos', '').value
    if fotos:
        os.makedirs(fotos, exist_ok=True)
    ultima_foto = {}
    robo = no.get_namespace().strip('/')
    visao = Visao(robo, K, lambda texto: no.get_logger().info(texto), cor_fixa, alcance, borda, largura_cubo)
    with open(modelo) as arquivo:
        nomes = json.load(arquivo)['mappings']['labels']
    saida = no.create_publisher(String, 'visao/deteccoes', 10)
    observacao = no.create_publisher(String, '/missao/observacao', 20)
    tf = Buffer()
    ligar_tf(no, tf, robo)
    pedido = {'cores': {}}   # objeto -> cor pedida
    no.create_subscription(String, '/missao/estado',
                           lambda m: pedido.update(cores=json.loads(m.data).get('cores') or {}), 10)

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
        caixas = []
        for d in deteccoes.detections:
            hipotese, caixa = d.results[0].hypothesis, d.bbox
            cx, cy = caixa.center.position.x, caixa.center.position.y
            caixas.append((nomes[int(hipotese.class_id)], hipotese.score,
                           (cx - caixa.size_x / 2, cy - caixa.size_y / 2, cx + caixa.size_x / 2, cy + caixa.size_y / 2)))
        lista, publicar = visao.quadro(caixas, hsv, quadro.width, quadro.height, pose, no_mapa, pedido['cores'])
        saida.publish(String(data=json.dumps(lista, ensure_ascii=False)))
        for objeto, item, mensagem in publicar:
            observacao.publish(String(data=json.dumps(mensagem)))
            agora = time.time()
            if fotos and not mensagem.get('pista') and agora - ultima_foto.get(objeto, 0) > 5:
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
