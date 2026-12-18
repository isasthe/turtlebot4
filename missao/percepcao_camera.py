"""Percepção pela câmera de cada robô: o mesmo contrato da percepção simulada.

Uso, no container (robôs físicos ou simulação com câmeras):
    python3 missao/percepcao_camera.py missao/config/lab.yaml --detector nenhum

Entrada, por robô (nomes em `percepcao.topicos` na configuração; confirme com
`ros2 topic list` no robô, pois variam entre TurtleBot 4 e TurtleBot 4 Lite):
    imagem RGB, profundidade alinhada e camera_info da OAK-D, e o TF do robô.
Saída:
    /missao/observacao  JSON {"robo", "objeto", "x", "y", "confianca", "distancia"} no referencial map
    /missao/deteccoes   JSON com todas as detecções (publicadas ou não), para depuração
    /missao/<robô>/deteccoes_imagem  o quadro com as caixas desenhadas (RViz: frota-visao.rviz)
    logs/percepcao-<data>.jsonl      uma linha por detecção, com o motivo de não publicar
Observa todo o catálogo, não só o pedido: o coordenador guarda os avistamentos fora do pedido.
Configuração em `percepcao` do YAML: confianca_minima, taxa_hz (quadros/s por robô), deteccao.

O detector é plugável (missao/detectores.py), escolhido em `percepcao.detector` ou por
`--detector`: `hsv` (ou `cor`, segmentação HSV da cor dita no catálogo), `yoloe` (só a classe),
`yoloe_hsv` (classe e cor na máscara) ou `nenhum`, que não detecta nada e serve para testar o
encanamento. Os parâmetros do HSV vêm de `percepcao.deteccao`; os do YOLOE, de `percepcao.yoloe`.
Com máscara (YOLOE), a profundidade é a mediana na máscara, e não no miolo da caixa.
"""

import argparse
import json
import sys
import time
from datetime import datetime
from math import isfinite
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from missao.config import carregar_config  # noqa: E402
from missao.detectores import DETECTORES  # noqa: E402


def ponto_na_camera(u, v, profundidade_m, K):
    """Pixel (u, v) com profundidade em metros -> (x, y, z) no frame óptico da câmera.

    K é a matriz intrínseca 3x3 do camera_info (fx, fy, cx, cy). Frame óptico: z para frente,
    x para a direita, y para baixo.
    """
    fx, fy, cx, cy = K[0][0], K[1][1], K[0][2], K[1][2]
    z = float(profundidade_m)
    return ((u - cx) * z / fx, (v - cy) * z / fy, z)


def profundidade_em_metros(imagem, codificacao):
    """Imagem de profundidade em float32 e metros; leitura inválida vira NaN.

    32FC1: já em metros (a simulação marca "sem retorno" com inf). 16UC1: milímetros, como a
    OAK-D real (0 = sem leitura). Outra codificação é erro, para não errar a escala em silêncio.
    """
    if codificacao == '32FC1':
        metros = np.array(imagem, dtype=np.float32)
    elif codificacao in ('16UC1', 'mono16'):
        metros = np.array(imagem, dtype=np.float32) * 0.001
    else:
        raise ValueError(f'codificação de profundidade não suportada: {codificacao}')
    metros[~np.isfinite(metros) | (metros <= 0)] = np.nan
    return metros


def topicos_tf(robo):
    """Tópicos de TF do namespace do robô. A simulação com vários robôs não tem /tf global."""
    return f'/{robo}/tf', f'/{robo}/tf_static'


def ligar_tf(node, buffer, robo, grupo=None):
    """Alimenta o `buffer` com o TF do próprio robô (o TransformListener padrão assina /tf).
    `grupo`: grupo de callbacks próprio, para o TF chegar enquanto o detector trabalha."""
    from rclpy.qos import DurabilityPolicy, QoSProfile
    from tf2_msgs.msg import TFMessage
    tf, estatico = topicos_tf(robo)
    node.create_subscription(
        TFMessage, tf, lambda m: [buffer.set_transform(x, 'percepcao') for x in m.transforms],
        QoSProfile(depth=100), callback_group=grupo)
    node.create_subscription(
        TFMessage, estatico, lambda m: [buffer.set_transform_static(x, 'percepcao') for x in m.transforms],
        QoSProfile(depth=100, durability=DurabilityPolicy.TRANSIENT_LOCAL), callback_group=grupo)


def profundidade_da_caixa(profundidade, caixa, escala=0.001):
    """Mediana das profundidades válidas no miolo da caixa (metade central), em metros.

    A OAK-D publica profundidade em milímetros (uint16); `escala` converte para metros.
    Devolve None sem leitura válida.
    """
    u0, v0, u1, v1 = caixa
    du, dv = (u1 - u0) / 4, (v1 - v0) / 4
    recorte = profundidade[int(v0 + dv):int(v1 - dv) + 1, int(u0 + du):int(u1 - du) + 1]
    validos = recorte[(recorte > 0) & np.isfinite(recorte)].astype(float) * escala
    if validos.size == 0:
        return None
    return float(np.median(validos))


def caixa_na_profundidade(caixa, largura, altura, forma_profundidade):
    """Caixa da prévia da OAK-D real -> pixels da profundidade alinhada, de outra forma.

    A prévia quadrada (250 ou 640) é o recorte central da altura inteira do quadro 16:9, e a profundidade alinhada
    é o quadro inteiro (18/12, conferido com o urso e o cubo). Por isso a escala vem da altura e a largura ganha o
    deslocamento do recorte. Escalar largura e altura em separado, como no `ponto_no_mapa` (Gazebo), põe a caixa
    fora do objeto na câmera real.
    """
    alt_p, larg_p = forma_profundidade[:2]
    s = alt_p / altura
    dx = (larg_p - largura * s) / 2
    u0, v0, u1, v1 = caixa
    return (u0 * s + dx, v0 * s, u1 * s + dx, v1 * s)


def profundidade_da_mascara(profundidade_m, mascara):
    """Mediana da profundidade (metros, NaN = inválido) na máscara erodida de 1 px, ou None.

    A máscara vem na resolução do RGB e é amostrada na da profundidade. A erosão tira a borda do
    objeto, onde a profundidade mistura o objeto e o fundo; se ela apagar tudo, usa a máscara inteira.
    """
    alt, larg = profundidade_m.shape[:2]
    m = np.asarray(mascara, bool)
    linhas = (np.arange(alt) * m.shape[0] / alt).astype(int)
    colunas = (np.arange(larg) * m.shape[1] / larg).astype(int)
    m = m[np.ix_(linhas, colunas)]
    miolo = m.copy()
    miolo[1:, :] &= m[:-1, :]
    miolo[:-1, :] &= m[1:, :]
    miolo[:, 1:] &= m[:, :-1]
    miolo[:, :-1] &= m[:, 1:]
    valores = profundidade_m[miolo if miolo.any() else m]
    valores = valores[np.isfinite(valores) & (valores > 0)]
    return float(np.median(valores)) if valores.size else None


def transformar(ponto, translacao, quaternio):
    """Aplica a transformação (translação, quatérnio x,y,z,w) a um ponto 3D."""
    x, y, z, w = quaternio
    R = np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
    ])
    return tuple(R @ np.array(ponto, dtype=float) + np.array(translacao, dtype=float))


ESPERA_TF = 3.0   # s (relógio de parede) tentando de novo uma detecção cujo TF ainda não chegou
IDADE_MAXIMA = 1.5  # s simulados: imagem mais velha que isso na fila é pulada (o robô já passou)


def transformacao_no_mapa(buffer, quadro, instante):
    """Transformação quadro → map para uma imagem do instante `instante`.

    Tenta primeiro tudo no instante da imagem. Se falhar, ancora no `odom`: odom → câmera no instante
    da imagem (odometria, rápida e local) e map → odom o mais recente (correção do AMCL, que muda
    devagar). Em 03/12, com a CPU sobrecarregada, o map → odom chegava 1–7 s atrasado e 15 de 36
    detecções foram descartadas, entre elas o cone visto de frente pelo robot1. Se ainda assim o TF
    for mais novo que o último dado (imagem à frente do TF), usa o TF mais recente.
    """
    from rclpy.time import Time
    try:
        return buffer.lookup_transform('map', quadro, instante)
    except Exception:
        pass
    try:
        return buffer.lookup_transform_full('map', Time(), quadro, instante, 'odom')
    except Exception:
        # 15/12, robot1 real, visão no PC: o TF chega pelo Wi-Fi 10 a 100 ms depois da imagem, e as duas buscas
        # acima pedem "extrapolação para o futuro". Foram 55 quadros sem posição, nenhuma sequência de 3 quadros
        # seguidos e zero observações. A 0,2 m/s, 0,1 s de atraso são 2 cm: serve o TF mais recente.
        return buffer.lookup_transform('map', quadro, Time())


def ponto_no_mapa(caixa, profundidade_m, forma_rgb, K, translacao, quaternio, mascara=None):
    """(x, y, z) no mapa do objeto, ou None sem profundidade válida.

    Sem `mascara`, usa o centro e o miolo da caixa (pixels do RGB); com ela (bool, do tamanho do
    RGB), o centróide e a mediana na máscara. `profundidade_m`: imagem em metros (NaN = inválido),
    possivelmente de outra resolução que o RGB (preview da OAK-D). `translacao` e `quaternio`:
    transformação câmera → map.
    """
    if mascara is not None and np.any(mascara):
        z = profundidade_da_mascara(profundidade_m, mascara)
        if z is None:
            return None
        vs, us = np.nonzero(mascara)
        u, v = float(us.mean()), float(vs.mean())
        return transformar(ponto_na_camera(u, v, z, K), translacao, quaternio), z
    fu, fv = profundidade_m.shape[1] / forma_rgb[1], profundidade_m.shape[0] / forma_rgb[0]
    z = profundidade_da_caixa(profundidade_m, (caixa[0] * fu, caixa[1] * fv, caixa[2] * fu, caixa[3] * fv),
                              escala=1.0)
    if z is None:
        return None
    u, v = (caixa[0] + caixa[2]) / 2, (caixa[1] + caixa[3]) / 2
    return transformar(ponto_na_camera(u, v, z, K), translacao, quaternio), z


# Intrínsecas da prévia 640×640 da OAK-D, calibradas com trena no robot1 (07/12). Não usar o camera_info
# dela: informa focal de 512 px. O cy, com a inclinação de 0,55° do TF, dá o horizonte medido (linha 313).
K_PREVIA = ((894.0, 0.0, 321.0), (0.0, 894.0, 322.0), (0.0, 0.0, 1.0))
HORIZONTE = 313   # linha do horizonte de K_PREVIA


def com_horizonte(horizonte):
    """K_PREVIA com o horizonte na linha `horizonte`. Existe porque cada câmera está inclinada um pouco diferente
    do que o TF diz: no robot2 o horizonte medido é ~270, e com 313 ele errava 0,4 a 1,7 m a 1,3-2,1 m."""
    return (K_PREVIA[0], (0.0, K_PREVIA[1][1], K_PREVIA[1][2] + horizonte - HORIZONTE), K_PREVIA[2])


def ponto_no_chao(caixa, translacao, quaternio, K=K_PREVIA, altura_imagem=640):
    """(x, y) onde o objeto da caixa toca o chão, no referencial do TF dado (base_footprint ou map).
    Existe para dar posição às detecções sem profundidade, que no robô não cabe junto com a rede.
    None se a base está cortada na borda de baixo ou não aponta para o chão.
    """
    u0, _, u1, v1 = caixa
    if v1 >= altura_imagem - 4:   # a caixa de um objeto cortado nem sempre encosta: já veio até 638 de 640
        return None
    # O raio da câmera que passa pelo meio da base é origem + s * direção; o chão é z = 0.
    origem = np.array(translacao, dtype=float)
    direcao = np.array(transformar(ponto_na_camera((u0 + u1) / 2, v1, 1.0, K), translacao, quaternio)) - origem
    if direcao[2] >= 0:
        return None
    x, y, _ = origem - direcao * origem[2] / direcao[2]
    return float(x), float(y)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('config')
    parser.add_argument('--detector', choices=sorted(DETECTORES),
                        help='Substitui percepcao.detector (padrão do YAML; sem ele, nenhum)')
    parser.add_argument('--confianca-minima', type=float, help='Substitui percepcao.confianca_minima (0,5)')
    parser.add_argument('--salvar-quadros', metavar='PASTA',
                        help='Grava cada quadro processado (PNG, RGB cru) para medir detectores fora da '
                             'simulação: missao/medir_detector.py')
    args, ros_args = parser.parse_known_args()

    import cv2
    import rclpy
    from cv_bridge import CvBridge
    from message_filters import ApproximateTimeSynchronizer, Subscriber
    from rclpy.qos import QoSProfile, ReliabilityPolicy
    from rclpy.time import Time
    from sensor_msgs.msg import CameraInfo, Image
    from std_msgs.msg import String
    from tf2_ros import Buffer

    cfg = carregar_config(args.config, aceitar_provisorio=True)
    topicos = cfg.percepcao.get('topicos', {
        'rgb': 'oakd/rgb/preview/image_raw',
        'profundidade': 'oakd/stereo/image_raw',
        'camera_info': 'oakd/rgb/preview/camera_info',
    })
    minima = args.confianca_minima if args.confianca_minima is not None \
        else float(cfg.percepcao.get('confianca_minima', 0.5))
    intervalo = 1.0 / float(cfg.percepcao.get('taxa_hz', 3.0))
    # O mesmo alcance do planejador e da percepção simulada: além dele a detecção só vai para o
    # registro. No Gazebo um cilindro liso aparece a 5 m; no robô real, com 320x240, não.
    alcance = float(cfg.percepcao.get('alcance', 2.0))
    args.detector = args.detector or cfg.percepcao.get('detector', 'nenhum')
    secao = 'yoloe' if args.detector.startswith('yoloe') else 'deteccao'
    detector = DETECTORES[args.detector](cfg.catalogo, **(cfg.percepcao.get(secao) or {}))
    logs = Path(__file__).resolve().parent.parent / 'logs'
    logs.mkdir(exist_ok=True)
    registro = (logs / f'percepcao-{datetime.now():%Y%m%d-%H%M%S}.jsonl').open('w', encoding='utf-8')
    print(f'Registro: {registro.name} | detector {args.detector} | alcance {alcance:g} m | confiança mínima {minima} '
          f'| {1 / intervalo:g} quadros/s por robô', flush=True)

    rclpy.init(args=['--ros-args', *[a for a in ros_args if a != '--ros-args']])
    node = rclpy.create_node('percepcao_camera')
    pub_obs = node.create_publisher(String, '/missao/observacao', 20)
    pub_det = node.create_publisher(String, '/missao/deteccoes', 20)
    ponte = CvBridge()
    intrinsecas, ultimo = {}, {}

    pendentes = []   # (prazo, contexto) de detecções esperando o TF
    # O TF e o camera_info chegam num grupo próprio, numa segunda thread: com o detector levando
    # segundos por imagem (03/12), o TF ficava parado na fila e as detecções caíam por TF atrasado.
    from rclpy.callback_groups import ReentrantCallbackGroup
    grupo_tf = ReentrantCallbackGroup()
    puladas = {'n': 0}

    def concluir(robo, d, linha, buffer, quadro, instante, mapa_prof, forma, K, ultima=False):
        """Converte a detecção para o mapa, publica e registra. False = TF ainda não chegou
        (tentar de novo); na `ultima` tentativa registra a falha."""
        try:
            tf = transformacao_no_mapa(buffer, quadro, instante)
        except Exception as erro:
            if not ultima and 'future' in str(erro):
                return False
            linha['motivo'] = f'TF: {erro}'[:120]
        else:
            tr, q = tf.transform.translation, tf.transform.rotation
            achado = ponto_no_mapa(d.caixa, mapa_prof, forma, K, (tr.x, tr.y, tr.z),
                                   (q.x, q.y, q.z, q.w), d.mascara)
            if achado is None:
                linha['motivo'] = 'sem profundidade válida'
            else:
                (x, y, _), linha['profundidade_m'] = achado
                linha['profundidade_m'] = round(linha['profundidade_m'], 3)
                if isfinite(x) and isfinite(y):
                    linha['x'], linha['y'] = round(x, 3), round(y, 3)
                    if linha['profundidade_m'] > alcance:
                        linha['motivo'] = f'além do alcance de {alcance:g} m'
                    elif d.confianca < minima:
                        linha['motivo'] = f'confiança abaixo de {minima}'
                    else:
                        linha['publicada'] = True
        if linha['publicada']:
            pub_obs.publish(String(data=json.dumps(
                {'robo': robo, 'objeto': d.objeto, 'x': linha['x'], 'y': linha['y'],
                 'confianca': linha['confianca'], 'distancia': linha['profundidade_m']})))
        registro.write(json.dumps(linha, ensure_ascii=False) + '\n')
        registro.flush()
        pub_det.publish(String(data=json.dumps(linha, ensure_ascii=False)))
        return True

    def tentar_pendentes():
        agora = time.monotonic()
        for item in list(pendentes):
            prazo, contexto = item
            if concluir(*contexto, ultima=agora > prazo):
                pendentes.remove(item)

    node.create_timer(0.25, tentar_pendentes)

    for robo in (r.nome for r in cfg.robos):
        # TF de cada robô fica no próprio namespace (/robotN/tf), como no TurtleBot 4.
        buffer = Buffer()
        ligar_tf(node, buffer, robo, grupo_tf)
        pub_img = node.create_publisher(Image, f'/missao/{robo}/deteccoes_imagem',
                                        QoSProfile(depth=1, reliability=ReliabilityPolicy.BEST_EFFORT))
        node.create_subscription(CameraInfo, f'/{robo}/{topicos["camera_info"]}',
                                 lambda msg, r=robo: intrinsecas.__setitem__(r, np.array(msg.k).reshape(3, 3)),
                                 10, callback_group=grupo_tf)

        def processar(rgb, prof, robo=robo, buffer=buffer, pub_img=pub_img):
            K = intrinsecas.get(robo)
            t_sim = rgb.header.stamp.sec + rgb.header.stamp.nanosec * 1e-9
            if K is None or t_sim - ultimo.get(robo, -1e9) < intervalo:
                return
            if node.get_clock().now().nanoseconds * 1e-9 - t_sim > IDADE_MAXIMA:
                puladas['n'] += 1               # ficou velha na fila enquanto o detector trabalhava
                if puladas['n'] % 50 == 1:
                    print(f'{puladas["n"]} imagens puladas por atraso (detector mais lento que a câmera)', flush=True)
                return
            ultimo[robo] = t_sim
            imagem = ponte.imgmsg_to_cv2(rgb, 'rgb8')
            if args.salvar_quadros:
                Path(args.salvar_quadros).mkdir(parents=True, exist_ok=True)
                cv2.imwrite(str(Path(args.salvar_quadros) / f'{robo}-{t_sim:010.3f}.png'),
                            cv2.cvtColor(imagem, cv2.COLOR_RGB2BGR))
            mapa_prof = profundidade_em_metros(ponte.imgmsg_to_cv2(prof), prof.encoding)
            anotada = cv2.cvtColor(imagem, cv2.COLOR_RGB2BGR)
            inicio = time.perf_counter()
            achadas = detector.detectar(imagem)
            ms = round((time.perf_counter() - inicio) * 1000, 1)
            for d in achadas:
                linha = {'robo': robo, 'objeto': d.objeto, 'caixa': list(d.caixa), 'confianca': d.confianca,
                         'fracao_cor': d.fracao_cor, 'profundidade_m': None, 'x': None, 'y': None,
                         't_sim': round(t_sim, 3), 'detector': args.detector, 'ms': ms, 'publicada': False}
                contexto = (robo, d, linha, buffer, rgb.header.frame_id, Time.from_msg(rgb.header.stamp),
                            mapa_prof, imagem.shape, K)
                if not concluir(*contexto):
                    pendentes.append((time.monotonic() + ESPERA_TF, contexto))   # TF do robô ainda não chegou
                u0, v0, u1, v1 = d.caixa
                cor = (0, 200, 0) if linha['publicada'] else (0, 165, 255)
                cv2.rectangle(anotada, (u0, v0), (u1, v1), cor, 1)
                if d.mascara is not None:
                    contornos, _ = cv2.findContours(np.asarray(d.mascara, np.uint8), cv2.RETR_EXTERNAL,
                                                    cv2.CHAIN_APPROX_SIMPLE)
                    cv2.drawContours(anotada, contornos, -1, cor, 1)
                cv2.putText(anotada, f'{d.objeto} {d.confianca:.2f}', (u0, max(10, v0 - 3)),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.35, cor, 1)
            saida = ponte.cv2_to_imgmsg(anotada, 'bgr8')
            saida.header = rgb.header
            pub_img.publish(saida)

        sincronizador = ApproximateTimeSynchronizer(
            [Subscriber(node, Image, f'/{robo}/{topicos["rgb"]}'),
             Subscriber(node, Image, f'/{robo}/{topicos["profundidade"]}')], queue_size=5, slop=0.1)
        sincronizador.registerCallback(processar)
        print(f'{robo}: /{robo}/{topicos["rgb"]} + /{robo}/{topicos["profundidade"]}', flush=True)

    try:
        from rclpy.executors import MultiThreadedExecutor
        executor = MultiThreadedExecutor(num_threads=2)   # uma para o detector, outra para o TF
        executor.add_node(node)
        executor.spin()
    except KeyboardInterrupt:
        pass
    finally:
        registro.close()
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
