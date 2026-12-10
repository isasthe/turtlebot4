"""Desenha no PC as detecções que o robô físico publica, para acompanhar no RViz como na simulação.

No laboratório o YOLO roda dentro da OAK-D e o visao/no_camera.py só publica as caixas em JSON
(/robotN/visao/deteccoes); a imagem anotada da simulação (/missao/robotN/deteccoes_imagem) vinha
do missao/percepcao_camera.py, que detecta no PC. Aqui usa-se a imagem que a rede vê
(nn/passthrough, comprimida para poupar o Wi-Fi) e a última lista de caixas: serve para ver, não para medir.
Uso, no isac-lab: python3 visao/ver_deteccoes.py robot2
"""
import json
import sys
import time

import cv2
import numpy as np
import rclpy
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import CompressedImage, Image
from std_msgs.msg import String


def main():
    robo = sys.argv[1] if len(sys.argv) > 1 else 'robot2'
    rclpy.init()
    no = rclpy.create_node('ver_deteccoes', namespace=robo)
    saida = no.create_publisher(Image, f'/missao/{robo}/deteccoes_imagem', 1)
    ultimas = {'lista': [], 'quando': 0.0}

    def deteccoes(msg):
        ultimas.update(lista=json.loads(msg.data), quando=time.time())

    def quadro(msg):
        imagem = cv2.imdecode(np.frombuffer(msg.data, np.uint8), cv2.IMREAD_COLOR)
        if imagem is None:
            return
        lista = ultimas['lista'] if time.time() - ultimas['quando'] < 1.0 else []
        for d in lista:
            u0, v0, u1, v1 = d['caixa']
            vale = d.get('confere', True) and d.get('x_mapa') is not None
            cor = (0, 255, 0) if vale else (0, 200, 255)   # verde: entra na missão; laranja: só detectado
            cv2.rectangle(imagem, (u0, v0), (u1, v1), cor, 2)
            texto = f"{d['classe']} {d['confianca']:.2f}"
            if d.get('x') is not None:
                texto += f" {np.hypot(d['x'], d['y']):.1f}m"
            cv2.putText(imagem, texto, (u0, max(12, v0 - 4)), cv2.FONT_HERSHEY_SIMPLEX, 0.45, cor, 1)
        saida_msg = Image(header=msg.header, height=imagem.shape[0], width=imagem.shape[1],
                          encoding='bgr8', step=imagem.shape[1] * 3, data=imagem.tobytes())
        saida.publish(saida_msg)

    no.create_subscription(String, 'visao/deteccoes', deteccoes, 10)
    no.create_subscription(CompressedImage, 'oakd/nn/passthrough/image_raw/compressed', quadro,
                           qos_profile_sensor_data)
    rclpy.spin(no)


if __name__ == '__main__':
    main()
