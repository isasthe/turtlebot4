"""Objetos atrás de cadeira: de quantos pontos de busca dá para ver, pelo lado livre?

Uso: python3 vistas_cadeira.py <mapa.yaml> <docas x,y;x,y;...>
Para cada espaçamento da grade e cada alcance, sorteia 400 objetos a até 0,4 m de móvel ou parede,
cada um com metade dos lados bloqueada (barra da cadeira que o mapa não mostra), e conta os pontos
de busca com visada livre, dentro do alcance e do lado aberto.
"""
import random, sys
from math import atan2, degrees, hypot
import cv2
import numpy as np
sys.path.insert(0, '.')
from missao.mapa import carregar, pontos_de_observacao

mapa = carregar(sys.argv[1])
docas = [tuple(map(float, d.split(','))) for d in sys.argv[2].split(';')]
n, rot = cv2.connectedComponents(mapa.livre.astype(np.uint8), connectivity=8)
l0, c0 = mapa.para_celula(-24.5, -3.5)
dist = cv2.distanceTransform(mapa.livre.astype(np.uint8), cv2.DIST_L2, 5) * mapa.resolucao
cand = np.argwhere((rot == rot[l0, c0]) & (dist >= 0.08) & (dist <= 0.4))
ale = random.Random(11)
objs = []
while len(objs) < 400:
    x, y = mapa.para_metros(*cand[ale.randrange(len(cand))])
    if min(hypot(x - d[0], y - d[1]) for d in docas) >= 1.5:
        objs.append((float(x), float(y), ale.uniform(-180, 180)))

print('espaç  pts  alcance | sem nenhuma vista | 1 vista | 2+ vistas | vistas (média)')
for esp in (1.8, 1.5, 1.2):
    pts, _ = pontos_de_observacao(mapa, docas, esp, 0.20, 1.5)
    for alc in (1.0, 1.5, 2.0, 2.5):
        cont = []
        for x, y, lado in objs:
            k = 0
            for p in pts:
                d = hypot(p[0] - x, p[1] - y)
                de = degrees(atan2(p[1] - y, p[0] - x))
                if d <= alc and abs((de - lado + 180) % 360 - 180) >= 90 and mapa.visivel((p[0], p[1]), (x, y)):
                    k += 1
            cont.append(k)
        c = np.array(cont)
        print(f'{esp:4}  {len(pts):4}  {alc:4} m  | {np.mean(c == 0):6.0%}            | {np.mean(c == 1):5.0%}   | {np.mean(c >= 2):6.0%}    | {c.mean():.1f}')
