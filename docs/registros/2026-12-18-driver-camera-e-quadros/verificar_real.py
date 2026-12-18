# Mensagens reais do robot1 -> código novo (no_pc.profundidade_do_compressed, Visao.quadro). Pose da câmera fixa.
import glob, sys, os
from types import SimpleNamespace
import cv2, numpy as np
sys.path.insert(0, '/w')
from visao import no_pc
from visao.comum import Visao
from ultralytics import YOLO
from visao.test_no_pc import CAMERA, NA_ORIGEM
prev = sorted(glob.glob('/o/msgs/p*.bin')); prof = sorted(glob.glob('/o/msgs/d*.bin'))
d = no_pc.profundidade_do_compressed(SimpleNamespace(data=open(prof[0], 'rb').read()), 0.051)
print('profundidade', d.shape, d.dtype, f'válidos {np.mean(d > 0):.0%}', f'mediana {np.median(d[d > 0]):.2f} m')
img = cv2.imdecode(np.frombuffer(open(prev[0], 'rb').read(), np.uint8), cv2.IMREAD_COLOR)
cv2.imwrite('/o/msgs/previa.jpg', img)
m = YOLO('/w/treino_visao/pesos/fase1_ep30.pt')
caixas = no_pc.caixas_do_yolo(m.predict(img, imgsz=640, conf=0.10, verbose=False)[0])
h, w = img.shape[:2]
v = Visao('robot1', no_pc.k_na_escala(326, w, h), print)
hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
for p in (d, None):
    lista, _ = v.quadro(caixas, hsv, w, h, CAMERA, NA_ORIGEM, {}, p)
    for it in lista:
        print(f"  {it['classe']} {it['confianca']} fonte={it.get('fonte')} x={it['x']} y={it['y']}")
