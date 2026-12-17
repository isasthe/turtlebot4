"""Gira um mapa do Nav2 (YAML + PGM) em torno da origem do frame map e grava outro mapa.

Uso: python3 missao/girar_mapa.py mapas/lab_20261217.yaml -16.4 mapas/lab_20261217_reto [x y [yaw] ...]
Os pontos opcionais (metros, frame do mapa de entrada) saem impressos no frame girado.

Existe porque o SLAM põe o eixo x na direção em que o robô começa: em 17/12 o robot1 partiu da doca a ~16°,
o corredor ficou na diagonal, e os setores e o `corredor.y_max` da missão são retângulos alinhados aos eixos.
Vizinho mais próximo, sem interpolação: o PGM continua só com livre (254), ocupado (0) e desconhecido (205).
"""
import sys
from math import cos, radians, sin
from pathlib import Path

import cv2
import numpy as np
import yaml


def girar_ponto(x, y, graus):
    c, s = cos(radians(graus)), sin(radians(graus))
    return x * c - y * s, x * s + y * c


def main():
    entrada, graus, saida = Path(sys.argv[1]), float(sys.argv[2]), Path(sys.argv[3])
    cfg = yaml.safe_load(entrada.read_text())
    img = cv2.imread(str(entrada.parent / cfg['image']), cv2.IMREAD_UNCHANGED)
    res, (ox, oy) = cfg['resolution'], cfg['origin'][:2]
    h, w = img.shape
    # Cantos do mapa de entrada, girados: dão o tamanho e a origem do de saída.
    cantos = [girar_ponto(ox + i * w * res, oy + j * h * res, graus) for i in (0, 1) for j in (0, 1)]
    nx0, ny0 = min(c[0] for c in cantos), min(c[1] for c in cantos)
    nw = int(np.ceil((max(c[0] for c in cantos) - nx0) / res))
    nh = int(np.ceil((max(c[1] for c in cantos) - ny0) / res))
    # Para cada célula de saída, o centro no mundo, girado de volta para o mapa de entrada.
    u, v = np.meshgrid(np.arange(nw), np.arange(nh))
    xs, ys = nx0 + (u + 0.5) * res, ny0 + (nh - 1 - v + 0.5) * res
    c, s = cos(radians(-graus)), sin(radians(-graus))
    xe, ye = xs * c - ys * s, xs * s + ys * c
    ue = np.floor((xe - ox) / res).astype(int)
    ve = h - 1 - np.floor((ye - oy) / res).astype(int)
    dentro = (ue >= 0) & (ue < w) & (ve >= 0) & (ve < h)
    nova = np.full((nh, nw), 205, dtype=img.dtype)
    nova[dentro] = img[ve[dentro], ue[dentro]]
    cv2.imwrite(str(saida.with_suffix('.pgm')), nova)
    cfg.update(image=saida.with_suffix('.pgm').name, origin=[round(nx0, 4), round(ny0, 4), 0])
    saida.with_suffix('.yaml').write_text(yaml.safe_dump(cfg, sort_keys=False))
    print(f'gravado {saida}.pgm e .yaml ({nw}x{nh}, origem {nx0:.2f}, {ny0:.2f}), girado {graus}°')
    pontos = sys.argv[4:]
    while pontos:
        x, y = float(pontos[0]), float(pontos[1])
        tem_yaw = len(pontos) >= 3 and pontos[2].startswith('yaw=')
        gx, gy = girar_ponto(x, y, graus)
        if tem_yaw:
            print(f'({x}, {y}, {pontos[2][4:]}°) -> ({gx:.3f}, {gy:.3f}, {float(pontos[2][4:]) + graus:.1f}°)')
            pontos = pontos[3:]
        else:
            print(f'({x}, {y}) -> ({gx:.3f}, {gy:.3f})')
            pontos = pontos[2:]


if __name__ == '__main__':
    main()
