"""Aplica um YAML de edições (ex.: missao/config/lab-edicoes-20261217.yaml) a uma cópia do mapa: apaga polígonos e desenha paredes.

Uso, no container:  python3 missao/editar_mapa.py missao/config/lab-edicoes-20261217.yaml
Grava <saida>.pgm, <saida>.yaml e <saida>-conferir.png (edições destacadas) e não altera o mapa de origem.
"""

import sys
from pathlib import Path

import cv2
import numpy as np
import yaml

LIVRE, DESCONHECIDO, OCUPADO = 254, 205, 0

cfg_path = Path(sys.argv[1])
cfg = yaml.safe_load(cfg_path.read_text())
mapa_yaml = (cfg_path.parent / cfg['mapa']).resolve()
info = yaml.safe_load(mapa_yaml.read_text())
img = cv2.imread(str(mapa_yaml.parent / info['image']), cv2.IMREAD_GRAYSCALE)
res, (ox, oy, _) = info['resolution'], info['origin']
h = img.shape[0]


def px(x, y):
    return [round((x - ox) / res), round(h - 1 - (y - oy) / res)]


saida = img.copy()
for area in cfg.get('apagar', []):
    mascara = np.zeros_like(img)
    cv2.fillPoly(mascara, [np.array([px(*p) for p in area['pontos']], np.int32)], 255)
    alvo = mascara > 0 if area.get('tudo') else (mascara > 0) & (saida != OCUPADO)
    saida[alvo] = DESCONHECIDO
    print(f"apagar  {area['nome']}: {int(alvo.sum())} células")

conferir = cv2.cvtColor(saida, cv2.COLOR_GRAY2BGR)
for parede in cfg.get('paredes', []):
    (x0, y0), (x1, y1) = parede['pontos']
    d = np.hypot(x1 - x0, y1 - y0)
    e = parede.get('prolongar', 0.0) / d
    a = px(x0 - e * (x1 - x0), y0 - e * (y1 - y0))
    b = px(x1 + e * (x1 - x0), y1 + e * (y1 - y0))
    cv2.line(saida, a, b, OCUPADO, 2)
    cv2.line(conferir, a, b, (0, 0, 255), 2)
    print(f"parede  {parede['nome']}: {d:.2f} m + {parede.get('prolongar', 0.0)} m em cada ponta")

destino = (cfg_path.parent / cfg['saida']).resolve()
cv2.imwrite(str(destino.with_suffix('.pgm')), saida)
cv2.imwrite(str(destino.parent / (destino.name + '-conferir.png')), conferir)
info['image'] = destino.name + '.pgm'
destino.with_suffix('.yaml').write_text(yaml.safe_dump(info, sort_keys=False))
print(f'gravado {destino}.pgm e .yaml; confira {destino.name}-conferir.png')
