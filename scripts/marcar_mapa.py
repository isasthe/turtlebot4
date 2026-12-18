"""Mostra um mapa do Nav2 (YAML + PGM) com as cores certas e grava cliques no referencial map.

Uso, no container:  python3 scripts/marcar_mapa.py mapas/lab_20261217_editado.yaml [--escala 2]
Clique esquerdo: grava "x y" (metros, frame map) em logs/cliques-mapa.txt e desenha o ponto.
Tecla z: desfaz o último clique.  q ou Esc: sai.
Pontos já gravados no arquivo aparecem ao abrir.
"""

import argparse
from pathlib import Path

import cv2
import yaml

p = argparse.ArgumentParser()
p.add_argument('mapa')
p.add_argument('--escala', type=int, default=2)
p.add_argument('--saida', default='logs/cliques-mapa.txt')
a = p.parse_args()

info = yaml.safe_load(Path(a.mapa).read_text())
img = cv2.imread(str(Path(a.mapa).parent / info['image']), cv2.IMREAD_GRAYSCALE)
res, (ox, oy, _) = info['resolution'], info['origin']
h = img.shape[0]
base = cv2.resize(cv2.cvtColor(img, cv2.COLOR_GRAY2BGR), None, fx=a.escala, fy=a.escala,
                  interpolation=cv2.INTER_NEAREST)
saida = Path(a.saida)
pontos = [tuple(map(float, l.split())) for l in saida.read_text().splitlines() if l.strip()] \
    if saida.exists() else []


def para_px(x, y):
    return int((x - ox) / res * a.escala), int((h - (y - oy) / res) * a.escala)


def desenhar():
    tela = base.copy()
    for i, (x, y) in enumerate(pontos):
        cv2.circle(tela, para_px(x, y), 5, (0, 0, 255), -1)
        cv2.putText(tela, str(i + 1), para_px(x + 0.2, y + 0.2), cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                    (0, 0, 255), 1)
    cv2.imshow('mapa (clique = ponto, z = desfaz, q = sai)', tela)


def clique(evento, u, v, *_):
    if evento == cv2.EVENT_LBUTTONDOWN:
        x, y = ox + u / a.escala * res, oy + (h - v / a.escala) * res
        pontos.append((round(x, 2), round(y, 2)))
        print(f'ponto {len(pontos)}: x={x:.2f} y={y:.2f}', flush=True)
        salvar()
        desenhar()


def salvar():
    saida.write_text(''.join(f'{x} {y}\n' for x, y in pontos))


desenhar()
cv2.setMouseCallback('mapa (clique = ponto, z = desfaz, q = sai)', clique)
while True:
    tecla = cv2.waitKey(50) & 0xFF
    if tecla in (ord('q'), 27):
        break
    if tecla == ord('z') and pontos:
        pontos.pop()
        salvar()
        desenhar()
