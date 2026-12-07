#!/usr/bin/env python3
"""Mostra a câmera de um robô ao vivo e salva fotos rotuladas no notebook.

Serve para avaliar o detector com imagens reais da OAK-D, vendo o enquadramento antes de salvar.
Roda dentro do container aberto por scripts/camera.sh: python3 fotos.py robot3
"""
import pathlib
import sys
import time

import cv2
import numpy as np
import rclpy
from rclpy.qos import QoSProfile, ReliabilityPolicy
from sensor_msgs.msg import CompressedImage, Image

OBJETOS = {'1': 'cubo', '2': 'bola', '3': 'garrafa', '4': 'urso', 't': 'todos', 'v': 'vazio'}
DISTANCIAS = {'q': '05m', 'w': '1m', 'e': '2m'}

robo = sys.argv[1]
pasta = pathlib.Path(__file__).resolve().parent.parent / 'treino_visao' / 'dados' / f'oakd_{robo}'
pasta.mkdir(parents=True, exist_ok=True)

rclpy.init()
no = rclpy.create_node('fotos_oakd')
# A OAK-D chega comprimida pelo Wi-Fi; o quadro aberto é republicado só no PC, para o RViz.
pub = no.create_publisher(Image, '/camera/imagem', 1)
novo = []
no.create_subscription(CompressedImage, f'/{robo}/oakd/rgb/preview/image_raw/compressed',
                       lambda m: novo.__setitem__(slice(None), [m]),
                       QoSProfile(depth=1, reliability=ReliabilityPolicy.BEST_EFFORT))

objeto, distancia, salvas = 'cubo', '1m', 0
quadro = jpeg = None
recebido = 0.0
janela = f'camera {robo}'
cv2.namedWindow(janela)
print('1 cubo  2 bola  3 garrafa  4 urso  t todos  v vazio | q 0,5m  w 1m  e 2m | espaço salva | Esc sai')
try:
    while rclpy.ok():
        rclpy.spin_once(no, timeout_sec=0.02)
        if novo:
            msg = novo.pop()
            jpeg, recebido = bytes(msg.data), time.time()
            primeiro = quadro is None
            quadro = cv2.imdecode(np.frombuffer(jpeg, np.uint8), cv2.IMREAD_COLOR)
            altura, largura = quadro.shape[:2]
            if primeiro:
                print(f'primeiro quadro: {largura}x{altura}', flush=True)
            pub.publish(Image(header=msg.header, height=altura, width=largura, encoding='bgr8',
                              step=3 * largura, data=quadro.tobytes()))
        rotulo = objeto if objeto == 'vazio' else f'{objeto}_{distancia}'
        parado = time.time() - recebido > 2   # pelo Wi-Fi há pausas de ~1 s
        tela = np.zeros((480, 640, 3), np.uint8) if quadro is None else quadro.copy()
        texto = f'{rotulo}  salvas: {salvas}' + ('  SEM IMAGEM NOVA' if parado else '')
        cv2.putText(tela, texto, (8, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
        cv2.imshow(janela, tela)
        tecla = cv2.waitKey(1) & 0xFF
        if tecla == 27 or cv2.getWindowProperty(janela, cv2.WND_PROP_AUTOSIZE) < 0:
            break
        objeto = OBJETOS.get(chr(tecla), objeto)
        distancia = DISTANCIAS.get(chr(tecla), distancia)
        if tecla == ord(' ') and not parado:
            arquivo = pasta / f'{rotulo}_{int(time.time() * 1000)}.jpg'
            arquivo.write_bytes(jpeg)   # o JPEG da câmera, sem recomprimir
            salvas += 1
            print('salvo', arquivo.name, flush=True)
except KeyboardInterrupt:
    pass
