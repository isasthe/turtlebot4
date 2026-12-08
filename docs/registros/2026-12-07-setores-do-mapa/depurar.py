"""Roda 1 cenário do avaliador e mostra os eventos de cada objeto."""
import sys, random, json
from types import SimpleNamespace
sys.path.insert(0, '.')
from missao import avaliar as A
from missao.config import carregar_config
from missao.mapa import carregar, folga, Geodesia, Distancias
cfg = carregar_config(sys.argv[1], aceitar_provisorio=True)
mapa = carregar(cfg.mapa); geo = Geodesia(mapa, folga(mapa, cfg.geracao['raio_robo'])); dist = Distancias(geo)
args = SimpleNamespace(velocidade=0.2, desacoplar=11.0, acoplar=40.0, atraso_llm=12.0)
w = A.Mundo(cfg, mapa, geo, dist, args)
pts = [tuple(p[:2]) for l in w.areas.values() for p in l]
dist.preparar(pts + [(r.doca[0], r.doca[1]) for r in cfg.robos])
ale = random.Random(1); ids = list(cfg.catalogo)[:4]
alvos = A.sortear_alvos(geo, [r.doca for r in cfg.robos], 4, ale, ids)
print(alvos)
res = w.rodar(sys.argv[2], alvos, 1, 0.12)
print(res)
from collections import Counter
print(Counter(e['evento'] for e in w.m.eventos))
for e in w.m.eventos:
    if e['evento'] not in ('fase', 'ponto_visitado', 'navegar', 'tarefa', 'decisao_llm', 'area_seguinte'):
        print({k: v for k, v in e.items() if k not in ('pose',)})
