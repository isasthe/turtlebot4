"""Câmeras falsas para medir a carga do painel sem robô: o mesmo tópico e o mesmo tamanho da OAK-D.

Publica, para cada robô, /robotN/oakd/nn/passthrough/image_raw/compressed (JPEG 640x640, como o
passthrough da rede) a `--fps` quadros por segundo, e /robotN/visao/deteccoes com uma caixa que anda.
Os quadros são fotos JPEG de uma pasta (ex.: as do ensaio 1.5), redimensionadas para 640x640.
Uso, num container com ROS:  python3 painel/simular_cameras.py logs/fotos-ensaio-1-5 --robos 'robot1 robot2 robot3'
"""
import argparse
import json
import math
from pathlib import Path

import cv2
import rclpy
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import CompressedImage
from std_msgs.msg import String


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('pasta', help='Pasta com fotos .jpg')
    parser.add_argument('--robos', default='robot1 robot2 robot3')
    parser.add_argument('--fps', type=float, default=4.0)   # ~4 fps chegam ao PC pelo Wi-Fi (rede-e-docas-da-frota.md)
    parser.add_argument('--qualidade', type=int, default=95)   # padrão do compressed_image_transport
    args = parser.parse_args()

    quadros = []
    for foto in sorted(Path(args.pasta).glob('*.jpg')):
        imagem = cv2.resize(cv2.imread(str(foto)), (640, 640))
        quadros.append(cv2.imencode('.jpg', imagem, [cv2.IMWRITE_JPEG_QUALITY, args.qualidade])[1].tobytes())
    if not quadros:
        raise SystemExit(f'Nenhuma foto .jpg em {args.pasta}')
    print(f'{len(quadros)} quadros, {sum(map(len, quadros)) / len(quadros) / 1024:.0f} KB em média', flush=True)

    rclpy.init()
    no = rclpy.create_node('simular_cameras')
    robos = args.robos.split()
    imagens = {r: no.create_publisher(CompressedImage, f'/{r}/oakd/nn/passthrough/image_raw/compressed',
                                       qos_profile_sensor_data) for r in robos}
    caixas = {r: no.create_publisher(String, f'/{r}/visao/deteccoes', 10) for r in robos}
    contagem = [0]

    def publicar():
        n = contagem[0]
        contagem[0] += 1
        for i, r in enumerate(robos):
            msg = CompressedImage(format='jpeg', data=quadros[(n + i) % len(quadros)])
            msg.header.stamp = no.get_clock().now().to_msg()
            msg.header.frame_id = 'oakd_rgb_camera_optical_frame'
            imagens[r].publish(msg)
            u = int(220 + 150 * math.sin(n / 10 + i))
            caixa = {'classe': 'sports ball', 'confianca': 0.42, 'caixa': [u, 300, u + 120, 420],
                     'x': 1.2, 'y': 0.1, 'x_mapa': None, 'y_mapa': None}
            caixas[r].publish(String(data=json.dumps([caixa])))

    no.create_timer(1.0 / args.fps, publicar)
    try:
        rclpy.spin(no)
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()
