"""Margem e tempo de acoplar da conta da volta, no avaliador calibrado pelo Gazebo (09/12).

Uso, no container: python3 margem.py [cenários]
O avaliador anda a 0,2 m/s e acopla em 14 s (medidos no Gazebo); o que varia é o que a MISSÃO
supõe na conta da volta (tempo.acoplar e tempo.margem). Objetos sorteados como no avaliar.py.
"""
import random
import statistics
import sys
from types import SimpleNamespace

sys.path.insert(0, '.')
from missao import avaliar as A  # noqa: E402
from missao.config import carregar_config  # noqa: E402
from missao.mapa import Distancias, Geodesia, carregar, folga  # noqa: E402
sortear_alvos = A.sortear_alvos

N = int(sys.argv[1]) if len(sys.argv) > 1 else 40
for nome, arq in (('3corr', 'missao/config/lab-sim.yaml'), ('2corr', 'missao/config/lab-sim-2corr.yaml')):
    cfg = carregar_config(arq)
    mapa = carregar(cfg.mapa)
    geo = Geodesia(mapa, folga(mapa, cfg.geracao['raio_robo']))
    w = A.Mundo(cfg, mapa, geo, Distancias(geo), SimpleNamespace(velocidade=0.2, desacoplar=11.0, acoplar=14.0, atraso_llm=0.0))
    ale = random.Random(5)
    cenarios = [sortear_alvos(geo, [r.doca for r in cfg.robos], 4, ale, list(cfg.catalogo)[:4]) for _ in range(N)]
    for acoplar, margem in ((40, 30), (20, 30), (20, 15), (15, 10)):
        cfg.tempo.update(acoplar=acoplar, margem=margem)
        res = [w.rodar(cfg.estrategia, a, 1 + i, 0.12) for i, a in enumerate(cenarios)]
        sobra = [600 - r['duracao'] for r in res if r['concluidos'] < 4]   # folga quando voltou pelo prazo
        print(f'{nome}  conta acoplar {acoplar:>2} s, margem {margem:>2} s: válidas {sum(r["valido"] for r in res):>2}/{N}'
              f'  os 4 achados {sum(r["concluidos"] == 4 for r in res):>2}/{N}  objetos {statistics.mean(r["concluidos"] for r in res):.2f}'
              f'  folga ao voltar pelo prazo {statistics.mean(sobra) if sobra else 0:4.0f} s (mín {min(sobra) if sobra else 0:.0f})', flush=True)
