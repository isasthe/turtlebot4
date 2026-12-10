"""Ligações ROS do painel (só no modo ao vivo): câmeras e caixas dos robôs.

No laboratório o JPEG da OAK-D (nn/passthrough, comprimido) é repassado sem decodificar, e as caixas
vêm do visao/no_camera.py; o navegador desenha as caixas. Na simulação, a imagem já anotada pelo
missao/percepcao_camera.py é comprimida aqui (cv2), porque não há tópico comprimido.
"""
import json
import threading

import rclpy
from rclpy.executors import SingleThreadedExecutor
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import CompressedImage, Image
from std_msgs.msg import String


class PonteRos:
    def __init__(self, robos, cameras):
        rclpy.init()
        self.no = rclpy.create_node('painel_missao')
        self.cameras = cameras
        for r in robos:
            self.no.create_subscription(
                CompressedImage, f'/{r}/oakd/nn/passthrough/image_raw/compressed',
                lambda msg, r=r: cameras.quadro(r, msg.data), qos_profile_sensor_data)
            self.no.create_subscription(
                String, f'/{r}/visao/deteccoes', lambda msg, r=r: self._caixas(r, msg), 10)
            self.no.create_subscription(
                Image, f'/missao/{r}/deteccoes_imagem', lambda msg, r=r: self._imagem_crua(r, msg),
                qos_profile_sensor_data)
        self.executor = SingleThreadedExecutor()
        self.executor.add_node(self.no)
        threading.Thread(target=self.executor.spin, daemon=True).start()

    def _caixas(self, robo, msg):
        try:
            self.cameras.deteccoes(robo, json.loads(msg.data))
        except ValueError:
            pass

    def _imagem_crua(self, robo, msg):
        import cv2
        import numpy as np
        imagem = np.frombuffer(msg.data, np.uint8).reshape(msg.height, msg.width, -1)
        if msg.encoding == 'rgb8':
            imagem = cv2.cvtColor(imagem, cv2.COLOR_RGB2BGR)
        ok, jpeg = cv2.imencode('.jpg', imagem, [cv2.IMWRITE_JPEG_QUALITY, 80])
        if ok:
            self.cameras.quadro(robo, jpeg.tobytes())

    def fechar(self):
        self.executor.shutdown()
        self.no.destroy_node()
        rclpy.try_shutdown()
