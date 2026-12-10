"""Mesmos cenários no avaliador e no Gazebo: o avaliador serve para repetir os testes?

Uso, no container: python3 comparar_avaliador.py rodadas.txt [velocidade] [acoplar]
Para cada rodada do Gazebo (rodadas.txt), lê os objetos sorteados do log da rodada
(logs/gazebo-lab/lab-<variante>-<semente>.log) e roda o avaliador com a mesma configuração e os mesmos objetos.
"""
import json
import re
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, '.')
from missao import avaliar as A  # noqa: E402
from missao.config import carregar_config  # noqa: E402
from missao.mapa import Distancias, Geodesia, carregar, folga  # noqa: E402

CFG = {'3corr': 'missao/config/lab-sim.yaml', '2corr': 'missao/config/lab-sim-2corr.yaml'}
velocidade = float(sys.argv[2]) if len(sys.argv) > 2 else 0.2
acoplar = float(sys.argv[3]) if len(sys.argv) > 3 else 14.0


def gazebo(caminho):
    ev = [json.loads(l) for l in open(caminho, encoding='utf-8')]
    fim = next(e for e in ev if e['evento'] == 'fim')
    achados = sorted(e['t'] for e in ev if e['evento'] == 'concluido')
    return fim['valido'], len(fim['concluidos']), fim['duracao'], achados


mundos = {}
print(f'velocidade {velocidade} m/s, acoplar {acoplar} s\n')
print(f'{"rodada":<12} {"":>9} {"válida":>7} {"objetos":>8} {"fim (s)":>8}  objetos concluídos em (s)')
for linha in open(sys.argv[1], encoding='utf-8'):
    variante, semente, caminho = linha.split()
    texto = Path(f'logs/gazebo-lab/lab-{variante}-{semente}.log').read_text()
    alvos = [{'id': i, 'x': float(x), 'y': float(y)}
             for i, x, y in re.findall(r'(\w+) \((-?[\d.]+), (-?[\d.]+)\)', texto.split('Alvos sorteados')[1].splitlines()[0])]
    if variante not in mundos:
        cfg = carregar_config(CFG[variante])
        mapa = carregar(cfg.mapa)
        geo = Geodesia(mapa, folga(mapa, cfg.geracao['raio_robo']))
        dist = Distancias(geo)
        args = SimpleNamespace(velocidade=velocidade, desacoplar=11.0, acoplar=acoplar, atraso_llm=0.0)
        mundos[variante] = A.Mundo(cfg, mapa, geo, dist, args)
    w = mundos[variante]
    r = w.rodar(w.cfg.estrategia, alvos, 1, 0.12)
    achados = sorted(e['t'] for e in w.m.eventos if e['evento'] == 'concluido')
    g = gazebo(caminho)
    fmt = lambda v: ' '.join(f'{t:.0f}' for t in v)
    print(f'{variante}-{semente:<6} {"Gazebo":>9} {str(g[0]):>7} {g[1]:>8} {g[2]:>8.0f}  {fmt(g[3])}')
    print(f'{"":<12} {"avaliador":>9} {str(r["valido"]):>7} {r["concluidos"]:>8} {r["duracao"]:>8.0f}  {fmt(achados)}')
