"""Mede, por classe, o que a OAK-D detecta numa cena parada (D3: garrafa; D4: alcance).

Na Raspberry, depois do carregar_modelo.sh: python3 visao/medir.py <rótulo> [segundos=20] [cor]
Grava ~/isac_visao/medicoes/<robô>_<rótulo>.json (caixas quadro a quadro, com a fração de cada cor de CORES) e .png
do último quadro; imprime por classe: quadros, confiança mediana e máxima, fração da cor pedida e distância no chão.
Existe porque o limiar por classe e o
alcance vêm de medida, não de palpite; veio do limiar.py avulso de 07/12.
"""
import json
import os
import sys
import time
from pathlib import Path
from statistics import median

import cv2
import numpy as np
import rclpy
from message_filters import ApproximateTimeSynchronizer, Subscriber
from rclpy.qos import qos_profile_sensor_data
from rclpy.time import Time
from sensor_msgs.msg import Image
from tf2_ros import Buffer, TransformException
from vision_msgs.msg import Detection2DArray

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from missao.detectores import CORES, fracao_da_cor  # noqa: E402
from missao.percepcao_camera import HORIZONTE, com_horizonte, ligar_tf, ponto_no_chao  # noqa: E402

rotulo, segundos = sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 20.0
cor = sys.argv[3] if len(sys.argv) > 3 else None   # radical de CORES, ex. 'vermelh'
robo = os.environ['ROBOT_NAMESPACE'].strip('/')
K = com_horizonte(float(os.environ.get('HORIZONTE', HORIZONTE)))   # HORIZONTE=270 python3 visao/medir.py ... (robot2)
pasta = Path.home() / 'isac_visao'
nomes = json.load(open(pasta / f"{os.environ.get('MODELO', 'ep30')}.json"))['mappings']['labels']
rclpy.init()
no = rclpy.create_node('isac_medir')
tf, quadros, ultimo = Buffer(), [], []
ligar_tf(no, tf, robo)


def chegou(deteccoes, quadro):
    imagem = np.frombuffer(quadro.data, np.uint8).reshape(quadro.height, quadro.width, 3)
    ultimo[:] = [imagem if quadro.encoding == 'bgr8' else cv2.cvtColor(imagem, cv2.COLOR_RGB2BGR)]
    hsv = cv2.cvtColor(imagem, cv2.COLOR_BGR2HSV if quadro.encoding == 'bgr8' else cv2.COLOR_RGB2HSV)
    try:
        pose = tf.lookup_transform('base_footprint', quadro.header.frame_id, Time()).transform
    except TransformException:
        pose = None
    achados = []
    for d in deteccoes.detections:
        h, b = d.results[0].hypothesis, d.bbox
        u0, u1 = (int(max(0, b.center.position.x + s * b.size_x / 2)) for s in (-1, 1))
        v0, v1 = (int(max(0, b.center.position.y + s * b.size_y / 2)) for s in (-1, 1))
        item = {'classe': nomes[int(h.class_id)], 'confianca': round(h.score, 3), 'caixa': [u0, v0, u1, v1]}
        caixa = hsv[v0:v1, u0:u1]   # só a caixa: 13 cores na imagem inteira deixavam a Raspberry a 2 quadros/s
        todos = np.ones(caixa.shape[:2], bool)
        item['cores'] = {c: round(fracao_da_cor(caixa, todos, c), 2) if caixa.size else 0.0 for c in CORES}
        chao = pose and ponto_no_chao(item['caixa'], tuple(getattr(pose.translation, k) for k in 'xyz'),
                                      tuple(getattr(pose.rotation, k) for k in 'xyzw'), K, altura_imagem=quadro.height)
        if chao:
            item['dist'] = round(float(np.hypot(*chao)), 2)
        achados.append(item)
    quadros.append(achados)


entradas = [Subscriber(no, tipo, f'/{robo}/oakd/nn/{topico}', qos_profile=qos_profile_sensor_data)
            for tipo, topico in ((Detection2DArray, 'detections'), (Image, 'passthrough/image_raw'))]
ApproximateTimeSynchronizer(entradas, queue_size=10, slop=0.05).registerCallback(chegou)
inicio = time.time()
while not quadros and time.time() - inicio < 25:   # o primeiro quadro demora a chegar
    rclpy.spin_once(no, timeout_sec=0.5)
quadros.clear()
inicio = time.time()
while time.time() - inicio < segundos:
    rclpy.spin_once(no, timeout_sec=0.2)
(pasta / 'medicoes').mkdir(exist_ok=True)
json.dump(quadros, open(pasta / 'medicoes' / f'{robo}_{rotulo}.json', 'w'))
cv2.imwrite(str(pasta / 'medicoes' / f'{robo}_{rotulo}.png'), ultimo[0])
print(f'{robo} {rotulo}: {len(quadros)} quadros em {segundos:.0f} s')
for classe in sorted({i['classe'] for q in quadros for i in q}):
    itens = [i for q in quadros for i in q if i['classe'] == classe]
    com = sum(any(i['classe'] == classe for i in q) for q in quadros)
    extra = ''.join(f'  {nome} {median(v):.2f}' for nome, v in
                    (('cor', [i['cores'][cor] for i in itens] if cor else []), ('dist', [i['dist'] for i in itens if 'dist' in i])) if v)
    print(f"{classe:14} quadros {com}/{len(quadros)}  conf mediana {median(i['confianca'] for i in itens):.2f}"
          f" máx {max(i['confianca'] for i in itens):.2f}{extra}")
