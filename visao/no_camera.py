"""Completa cada detecção feita dentro da OAK-D com nome, cor e posição no chão, e publica em JSON.

Roda na Raspberry, depois do carregar_modelo.sh, com a pasta missao/ ao lado de visao/ (como no repo):
  python3 visao/no_camera.py --ros-args -r __ns:=/robot1 -p modelo:=$HOME/isac_visao/ep30.json -p cor:=preta
Saída em <ns>/visao/deteccoes. x, y: metros a partir de base_footprint (centro do robô no chão), x à frente
e y à esquerda; null quando a base da caixa está cortada ou não aponta para o chão. Calibração: robot1.
"""

import json
import sys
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
from missao.detectores import cor_do_objeto, fracao_da_cor  # noqa: E402
from missao.percepcao_camera import ligar_tf, ponto_no_chao  # noqa: E402

FRACAO_MINIMA = 0.3  # o mesmo limiar de cor usado em missao/
# Confiança mínima por classe, medida na OAK-D (visao/visao.md). A câmera já corta em 0,10
# (confidence_threshold do .json), o menor valor daqui.
LIMIARES = {'rubiks_cube': 0.10, 'bottle': 0.20}
LIMIAR_PADRAO = 0.25  # classes ainda não medidas
# Só os objetos da prova saem daqui: os outros só trariam falsos positivos ao coordenador.
CLASSES_DA_PROVA = {'bottle', 'sports ball', 'teddy bear', 'rubiks_cube'}


def main():
    """Sobe o nó; existe porque a câmera dá classe e caixa, mas não a cor pedida nem onde o objeto está."""
    rclpy.init()
    no = rclpy.create_node('visao_cor')
    modelo = no.declare_parameter('modelo', '').value
    cor = cor_do_objeto(no.declare_parameter('cor', '').value)
    with open(modelo) as arquivo:
        nomes = json.load(arquivo)['mappings']['labels']
    saida = no.create_publisher(String, 'visao/deteccoes', 10)
    tf = Buffer()
    ligar_tf(no, tf, no.get_namespace().strip('/'))

    def chegou(deteccoes, quadro):
        imagem = np.frombuffer(quadro.data, np.uint8).reshape(quadro.height, quadro.width, 3)
        hsv = cv2.cvtColor(imagem, cv2.COLOR_BGR2HSV if quadro.encoding == 'bgr8' else cv2.COLOR_RGB2HSV)
        try:   # a ligação base → câmera é fixa: vale a última recebida
            pose = tf.lookup_transform('base_footprint', quadro.header.frame_id, Time()).transform
        except TransformException as erro:
            pose = None
            no.get_logger().warn(f'sem TF da câmera: {erro}', throttle_duration_sec=5.0)
        lista = []
        for d in deteccoes.detections:
            hipotese, caixa = d.results[0].hypothesis, d.bbox
            classe = nomes[int(hipotese.class_id)]
            if classe not in CLASSES_DA_PROVA or hipotese.score < LIMIARES.get(classe, LIMIAR_PADRAO):
                continue
            cx, cy = caixa.center.position.x, caixa.center.position.y
            u0, u1 = (int(max(0, cx + s * caixa.size_x / 2)) for s in (-1, 1))
            v0, v1 = (int(max(0, cy + s * caixa.size_y / 2)) for s in (-1, 1))
            item = {'classe': classe, 'confianca': round(hipotese.score, 2),
                    'caixa': [u0, v0, u1, v1], 'x': None, 'y': None}
            if pose:
                tr, q = pose.translation, pose.rotation
                chao = ponto_no_chao((u0, v0, u1, v1), (tr.x, tr.y, tr.z), (q.x, q.y, q.z, q.w),
                                     altura_imagem=quadro.height)
                if chao:
                    item.update(x=round(chao[0], 2), y=round(chao[1], 2))
            if cor:
                dentro = np.zeros(hsv.shape[:2], bool)
                dentro[v0:v1, u0:u1] = True
                fracao = fracao_da_cor(hsv, dentro, cor)
                item.update(cor=cor, fracao_cor=round(fracao, 2), confere=fracao >= FRACAO_MINIMA)
            lista.append(item)
        saida.publish(String(data=json.dumps(lista, ensure_ascii=False)))

    entradas = [Subscriber(no, tipo, topico, qos_profile=qos_profile_sensor_data)
                for tipo, topico in ((Detection2DArray, 'oakd/nn/detections'),
                                     (Image, 'oakd/nn/passthrough/image_raw'))]
    ApproximateTimeSynchronizer(entradas, queue_size=10, slop=0.05).registerCallback(chegou)
    rclpy.spin(no)


if __name__ == '__main__':
    main()
