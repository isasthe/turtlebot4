"""Percepção pela câmera de cada robô: o mesmo contrato da percepção simulada.

Uso, no container (robôs físicos ou simulação com câmeras):
    python3 missao/percepcao_camera.py missao/config/lab.yaml --detector nenhum

Entrada, por robô (nomes em `percepcao.topicos` na configuração; confirme com
`ros2 topic list` no robô, pois variam entre TurtleBot 4 e TurtleBot 4 Lite):
    imagem RGB, profundidade alinhada e camera_info da OAK-D, e o TF do robô.
Saída:
    /missao/observacao  JSON {"robo", "objeto", "x", "y", "confianca"} no referencial map
    /missao/deteccoes   JSON com todas as detecções, para depuração

O detector é plugável (`--detector`). Hoje só existe `nenhum`, que não detecta
nada: serve para testar o encanamento com o robô. O modelo de visão (YOLO-World,
YOLOE ou um VLM sobre recortes) entra como uma classe com o método `detectar`.
"""

import argparse
import json
import sys
from dataclasses import dataclass
from math import isfinite
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from missao.config import carregar_config  # noqa: E402


@dataclass
class Deteccao:
    objeto: str              # id do catálogo
    caixa: tuple             # (u_min, v_min, u_max, v_max) em pixels da imagem RGB
    confianca: float


class DetectorNenhum:
    """Não detecta nada. Para validar tópicos, TF e o fluxo até o coordenador."""

    def detectar(self, imagem_rgb, alvos):
        return []


DETECTORES = {'nenhum': DetectorNenhum}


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


def ligar_tf(node, buffer, robo):
    """Alimenta o `buffer` com o TF do próprio robô (o TransformListener padrão assina /tf)."""
    from rclpy.qos import DurabilityPolicy, QoSProfile
    from tf2_msgs.msg import TFMessage
    tf, estatico = topicos_tf(robo)
    node.create_subscription(
        TFMessage, tf, lambda m: [buffer.set_transform(x, 'percepcao') for x in m.transforms],
        QoSProfile(depth=100))
    node.create_subscription(
        TFMessage, estatico, lambda m: [buffer.set_transform_static(x, 'percepcao') for x in m.transforms],
        QoSProfile(depth=100, durability=DurabilityPolicy.TRANSIENT_LOCAL))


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


def transformar(ponto, translacao, quaternio):
    """Aplica a transformação (translação, quatérnio x,y,z,w) a um ponto 3D."""
    x, y, z, w = quaternio
    R = np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
    ])
    return tuple(R @ np.array(ponto, dtype=float) + np.array(translacao, dtype=float))


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('config')
    parser.add_argument('--detector', default='nenhum', choices=sorted(DETECTORES))
    parser.add_argument('--confianca-minima', type=float, default=0.5)
    args, ros_args = parser.parse_known_args()

    import rclpy
    from cv_bridge import CvBridge
    from message_filters import ApproximateTimeSynchronizer, Subscriber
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
    alvos = dict(cfg.catalogo)
    detector = DETECTORES[args.detector]()
    rclpy.init(args=['--ros-args', *[a for a in ros_args if a != '--ros-args']])
    node = rclpy.create_node('percepcao_camera')
    pub_obs = node.create_publisher(String, '/missao/observacao', 20)
    pub_det = node.create_publisher(String, '/missao/deteccoes', 20)
    ponte = CvBridge()
    intrinsecas = {}

    for robo in (r.nome for r in cfg.robos):
        # TF de cada robô fica no próprio namespace (/robotN/tf), como no TurtleBot 4.
        buffer = Buffer()
        ligar_tf(node, buffer, robo)
        node.create_subscription(CameraInfo, f'/{robo}/{topicos["camera_info"]}',
                                 lambda msg, r=robo: intrinsecas.__setitem__(r, np.array(msg.k).reshape(3, 3)),
                                 10)

        def processar(rgb, prof, robo=robo, buffer=buffer):
            K = intrinsecas.get(robo)
            if K is None:
                return
            imagem = ponte.imgmsg_to_cv2(rgb, 'rgb8')
            mapa_prof = profundidade_em_metros(ponte.imgmsg_to_cv2(prof), prof.encoding)
            # Profundidade e RGB podem ter resoluções diferentes (preview da OAK-D).
            fu, fv = mapa_prof.shape[1] / imagem.shape[1], mapa_prof.shape[0] / imagem.shape[0]
            for d in detector.detectar(imagem, alvos):
                caixa_prof = (d.caixa[0] * fu, d.caixa[1] * fv, d.caixa[2] * fu, d.caixa[3] * fv)
                z = profundidade_da_caixa(mapa_prof, caixa_prof, escala=1.0)
                registro = {'robo': robo, 'objeto': d.objeto, 'confianca': round(d.confianca, 2),
                            'caixa': [round(c) for c in d.caixa], 'profundidade': z}
                if z is not None and d.confianca >= args.confianca_minima:
                    u, v = (d.caixa[0] + d.caixa[2]) / 2, (d.caixa[1] + d.caixa[3]) / 2
                    p_cam = ponto_na_camera(u, v, z, K)
                    try:
                        tf = buffer.lookup_transform('map', rgb.header.frame_id, Time.from_msg(rgb.header.stamp))
                    except Exception as erro:  # TF ausente ou atrasado: registra e descarta
                        registro['erro'] = f'TF: {erro}'[:120]
                    else:
                        t, q = tf.transform.translation, tf.transform.rotation
                        x, y, _ = transformar(p_cam, (t.x, t.y, t.z), (q.x, q.y, q.z, q.w))
                        if isfinite(x) and isfinite(y):
                            registro.update(x=round(x, 3), y=round(y, 3))
                            pub_obs.publish(String(data=json.dumps(
                                {'robo': robo, 'objeto': d.objeto, 'x': registro['x'], 'y': registro['y'],
                                 'confianca': registro['confianca']})))
                pub_det.publish(String(data=json.dumps(registro)))

        sincronizador = ApproximateTimeSynchronizer(
            [Subscriber(node, Image, f'/{robo}/{topicos["rgb"]}'),
             Subscriber(node, Image, f'/{robo}/{topicos["profundidade"]}')], queue_size=5, slop=0.1)
        sincronizador.registerCallback(processar)
        print(f'{robo}: /{robo}/{topicos["rgb"]} + /{robo}/{topicos["profundidade"]}', flush=True)

    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
