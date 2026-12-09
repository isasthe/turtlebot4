"""Avaliador com parada nos pontos de busca: o robô gira 360° em GIRO segundos ao chegar.

Uso, no container, da raiz do repo:
    python3 docs/registros/2026-12-09-ronda-e-visao/ronda.py <cfg.yaml> <giro_s> [estratégias...]
Com giro 0, é o avaliador de sempre (o robô segue direto para o próximo ponto). Os pontos são
os do gerar_pontos.py, agrupados em 5 setores à mão (sala em 2, junção, corredor em 2).
"""
import random, statistics, sys
from pathlib import Path
import yaml
sys.path.insert(0, '.')
from missao import avaliar as A, logica as L
from missao.config import carregar_config
from missao.mapa import carregar, folga, Geodesia, Distancias, pontos_de_observacao

cfg_arq, GIRO = sys.argv[1], float(sys.argv[2])
estrategias = sys.argv[3:] or ['particao', 'plano']

def setor(x, y):
    if y > -7.8:
        return 'sala-oeste' if x < -24.6 else 'sala-leste'
    return 'juncao' if x > -29 else 'corredor-centro' if x > -39 else 'corredor-oeste'

cfg = carregar_config(cfg_arq, aceitar_provisorio=True)
mapa = carregar(cfg.mapa)
pontos, _ = pontos_de_observacao(mapa, [r.doca[:2] for r in cfg.robos], cfg.geracao['espacamento'],
                                 cfg.geracao['raio_robo'], cfg.percepcao['alcance'])
areas = {}
for p in pontos:
    areas.setdefault(setor(p[0], p[1]), []).append([float(v) for v in p])
arq = Path(cfg_arq).parent / 'pontos-k5.yaml'
arq.write_text(yaml.safe_dump({'areas': {n: {'descricao': n, 'pontos': v} for n, v in areas.items()}}))
cfg.pontos = str(arq)

terminar_original = A.Virtual._terminar
avancar_original = A.Virtual.avancar

def _terminar(self, ok):
    r = self.w.m.robos[self.nome]
    if GIRO > 0 and ok and self.acao and self.acao[0] == 'navegar' and r.fase == L.BUSCANDO:
        self.acao = ('girar', self.acao[1], self.w.t + GIRO)       # chegou ao ponto: gira antes de terminar
        return
    terminar_original(self, ok)

def avancar(self):
    if self.acao and self.acao[0] == 'girar':
        r = self.w.m.robos[self.nome]
        x, y, yaw = r.pose
        r.pose = (x, y, yaw + 360.0 / GIRO * A.PASSO)
        if self.w.t >= self.acao[2]:
            terminar_original(self, True)
        return
    avancar_original(self)

A.Virtual._terminar, A.Virtual.avancar = _terminar, avancar

geo = Geodesia(mapa, folga(mapa, cfg.geracao['raio_robo'])); dist = Distancias(geo)
args = type('a', (), dict(velocidade=cfg.tempo['velocidade'], desacoplar=11.0, acoplar=40.0, atraso_llm=12.0))
w = A.Mundo(cfg, mapa, geo, dist, args)
dist.preparar([tuple(p[:2]) for p in pontos] + [r.doca[:2] for r in cfg.robos])
ale = random.Random(1)
cenarios = [A.sortear_alvos(geo, [r.doca for r in cfg.robos], 4, ale, list(cfg.catalogo)[:4]) for _ in range(20)]
for e in [e for e in estrategias if e != '__nenhuma__']:
    res = [w.rodar(e, alvos, 1 + i, 0.12) for i, alvos in enumerate(cenarios)]
    med = lambda k: statistics.mean(r[k] for r in res if r[k] is not None)
    todos = sum(r['concluidos'] == 4 for r in res)
    print(f'{Path(cfg_arq).parent.name:<16} giro {GIRO:>2.0f}s {len(pontos):3d} pts {e:<9} objetos {med("concluidos"):.2f}'
          f'  todos-4 em {todos:2d}/20  duração {med("duracao"):4.0f} s  1º achado {med("primeiro"):4.0f} s', flush=True)
