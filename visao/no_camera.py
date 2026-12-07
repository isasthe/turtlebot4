"""Junta cada detecção feita dentro da OAK-D com a fração de uma cor na caixa e publica em JSON.

Roda na Raspberry, com detectores.py ao lado, depois do carregar_modelo.sh:
  python3 no_camera.py --ros-args -r __ns:=/robot3 -p modelo:=$HOME/isac_visao/ep30.json -p cor:="garrafa vermelha"
"""

import json

import cv2
import numpy as np
import rclpy
from message_filters import ApproximateTimeSynchronizer, Subscriber
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Image
from std_msgs.msg import String
from vision_msgs.msg import Detection2DArray

from detectores import cor_do_objeto, fracao_da_cor

FRACAO_MINIMA = 0.3  # o mesmo limiar de cor usado em missao/
# Confiança mínima por classe, medida na OAK-D (docs/sistema/visao.md). A câmera já corta em 0,10
# (confidence_threshold do .json), o menor valor daqui.
LIMIARES = {'rubiks_cube': 0.10, 'bottle': 0.20}
LIMIAR_PADRAO = 0.25  # classes ainda não medidas


def main():
    """Sobe o nó; existe porque a câmera dá classe e caixa, mas não diz a cor pedida na busca."""
    rclpy.init()
    no = rclpy.create_node('visao_cor')
    modelo = no.declare_parameter('modelo', '').value
    cor = cor_do_objeto(no.declare_parameter('cor', '').value)
    with open(modelo) as arquivo:
        nomes = json.load(arquivo)['mappings']['labels']
    saida = no.create_publisher(String, 'visao/deteccoes', 10)

    def chegou(deteccoes, quadro):
        imagem = np.frombuffer(quadro.data, np.uint8).reshape(quadro.height, quadro.width, 3)
        hsv = cv2.cvtColor(imagem, cv2.COLOR_BGR2HSV if quadro.encoding == 'bgr8' else cv2.COLOR_RGB2HSV)
        lista = []
        for d in deteccoes.detections:
            hipotese, caixa = d.results[0].hypothesis, d.bbox
            classe = nomes[int(hipotese.class_id)]
            if hipotese.score < LIMIARES.get(classe, LIMIAR_PADRAO):
                continue
            cx, cy = caixa.center.position.x, caixa.center.position.y
            u0, u1 = (int(max(0, cx + s * caixa.size_x / 2)) for s in (-1, 1))
            v0, v1 = (int(max(0, cy + s * caixa.size_y / 2)) for s in (-1, 1))
            item = {'classe': classe, 'confianca': round(hipotese.score, 2),
                    'caixa': [u0, v0, u1, v1]}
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
