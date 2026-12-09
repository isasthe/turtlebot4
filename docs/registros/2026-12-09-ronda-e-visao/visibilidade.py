"""Que parte do chão livre os pontos de observação enxergam, por alcance e modo de olhar.

Uso, no container, da raiz do repo:
    python3 docs/registros/2026-12-09-ronda-e-visao/visibilidade.py
Para cada espaçamento, gera os pontos como o gerar_pontos.py (docas medidas em 08/12) e lança
raios de cada ponto até 3 m, parando na primeira parede. Para cada célula livre, guarda a menor
distância a um ponto que a vê: com 1 vista (a direção do ponto, ±35°), 3 vistas (−60, 0 e +60°)
ou volta inteira. Não conta o que o robô vê andando entre pontos (o avaliador conta).
"""
import sys
from math import cos, sin, radians
from pathlib import Path
import cv2
import numpy as np
sys.path.insert(0, '.')
from missao.mapa import carregar, pontos_de_observacao

DOCAS = [(-21.99, -3.96), (-22.02, -3.17), (-22.12, -2.61)]   # mapas/pontos_doca.md, 08/12
MEIO_CAMPO, RMAX, RAIO = 35.0, 3.0, 0.20
MODOS = {'1 vista': [0], '3 vistas': [-60, 0, 60], 'volta': None}
SAIDA = Path(__file__).parent

mapa = carregar('mapas/lab_final_editado.yaml')
n, rot = cv2.connectedComponents(mapa.livre.astype(np.uint8), connectivity=8)
l, c = mapa.para_celula(-24.5, -3.5)
chao = rot == rot[l, c]                       # o chão livre ligado à sala (onde um objeto pode estar)
L, C = np.nonzero(chao)
print(f'chão livre: {chao.sum() * mapa.resolucao ** 2:.0f} m²')

def setor(x, y):
    if y > -7.8:
        return 'sala'
    return 'juncao' if x > -29 else 'corredor-centro' if x > -39 else 'corredor-oeste'

X = mapa.origem[0] + (C + 0.5) * mapa.resolucao
Y = mapa.origem[1] + (mapa.altura - 1 - L + 0.5) * mapa.resolucao
setores = np.array([setor(x, y) for x, y in zip(X, Y)])

def raios(px, py):
    """Distância e direção (graus) de cada célula vista a partir de (px, py), sem atravessar parede."""
    dist = np.full(mapa.livre.shape, np.inf, np.float32)
    ang = np.zeros(mapa.livre.shape, np.float32)
    passos = np.arange(1, int(RMAX / (mapa.resolucao / 2)) + 1) * mapa.resolucao / 2
    for g in np.arange(0, 360, 0.5):
        xs, ys = px + passos * cos(radians(g)), py + passos * sin(radians(g))
        ll = (mapa.altura - 1 - np.floor((ys - mapa.origem[1]) / mapa.resolucao)).astype(int)
        cc = np.floor((xs - mapa.origem[0]) / mapa.resolucao).astype(int)
        ok = (ll >= 0) & (ll < mapa.altura) & (cc >= 0) & (cc < mapa.livre.shape[1])
        bate = np.nonzero(~ok | mapa.ocupado[ll.clip(0, mapa.altura - 1), cc.clip(0, mapa.livre.shape[1] - 1)])[0]
        fim = bate[0] + 1 if len(bate) else len(passos)    # inclui a célula da parede (objeto encostado)
        ll, cc, d = ll[:fim], cc[:fim], passos[:fim]
        ok = (ll >= 0) & (ll < mapa.altura) & (cc >= 0) & (cc < mapa.livre.shape[1])
        ll, cc, d = ll[ok], cc[ok], d[ok]
        menor = d < dist[ll, cc]
        dist[ll[menor], cc[menor]] = d[menor]
        ang[ll[menor], cc[menor]] = g
    return dist, ang

linhas = []
for esp in (1.2, 1.5, 1.8):
    pontos, _ = pontos_de_observacao(mapa, DOCAS, esp, RAIO, 2.0)
    melhor = {m: np.full(len(L), np.inf, np.float32) for m in MODOS}
    for x, y, yaw in pontos:
        dist, ang = raios(x, y)
        d, a = dist[L, C], ang[L, C]
        for modo, vistas in MODOS.items():
            if vistas is None:
                ve = np.isfinite(d)
            else:
                ve = np.zeros(len(d), bool)
                for v in vistas:
                    ve |= np.abs((a - yaw - v + 180) % 360 - 180) <= MEIO_CAMPO
                ve &= np.isfinite(d)
            melhor[modo] = np.where(ve, np.minimum(melhor[modo], d), melhor[modo])
    for modo in MODOS:
        m = melhor[modo]
        cob = {r: (m <= r).mean() for r in (1.0, 1.5, 2.0)}
        pior = {s: (m[setores == s] <= 1.5).mean() for s in ('sala', 'juncao', 'corredor-centro', 'corredor-oeste')}
        p95 = np.percentile(np.where(np.isfinite(m), m, 99), 95)
        linhas.append((esp, len(pontos), modo, cob, p95, pior))
        print(f'{esp} m {len(pontos):3d} pts {modo:9s} | vê a ≤1,0 m {cob[1.0]:4.0%}  ≤1,5 m {cob[1.5]:4.0%}  ≤2,0 m {cob[2.0]:4.0%}'
              f' | 95% do chão a ≤{p95:4.1f} m | ≤1,5 m por setor: ' + ' '.join(f'{s} {v:4.0%}' for s, v in pior.items()), flush=True)
    if esp == 1.8:      # imagem: o que fica sem ver a ≤1,5 m com 3 vistas
        rgb = np.where(mapa.ocupado[..., None], 40, 205).repeat(3, 2).astype(np.uint8)
        m = melhor['3 vistas']
        rgb[L, C] = np.where((m <= 1.5)[:, None], [200, 235, 200], [60, 60, 230])
        for x, y, _ in pontos:
            ll, cc = mapa.para_celula(x, y); cv2.circle(rgb, (cc, ll), 3, (180, 100, 0), -1)
        a, b = mapa.para_celula(-49, 0.1), mapa.para_celula(-20.1, -12.5)
        cv2.imwrite(str(SAIDA / 'cegos-1.8m-3vistas-1.5m.png'),
                    cv2.resize(rgb[a[0]:b[0], a[1]:b[1]], None, fx=3, fy=3, interpolation=cv2.INTER_NEAREST))
