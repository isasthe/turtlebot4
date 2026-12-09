"""Compara divisões iniciais dos robôs (quem fica com a sala, quem vai ao corredor).

Uso, no container, da raiz do repo:
    python3 docs/registros/2026-12-09-ronda-e-visao/divisoes.py <cfg.yaml> <divisão>
Estratégia `particao` com a região de cada robô dada por regra (não k-means); ao esgotar a sua,
o robô ajuda as outras. Parada com giro de 10 s em cada ponto. O robot1 desacopla primeiro
(ordem do YAML) e tem a doca mais perto da porta. Mede tempo, objetos e a porta.
"""
import random, statistics, sys
from math import hypot
sys.path.insert(0, '.')
import runpy
from missao import avaliar as A, logica as L

PORTA = (-27.1, -7.8)
sala = lambda x, y: y > -7.8
DIVISOES = {
    'kmeans': None,   # a particao de hoje: k-means em linha reta
    '1sala-2corr-x42': lambda x, y: 'robot3' if sala(x, y) else ('robot2' if x > -42 else 'robot1'),
    '1sala-2corr-x39': lambda x, y: 'robot3' if sala(x, y) else ('robot2' if x > -39 else 'robot1'),
    '1sala-2corr-x35': lambda x, y: 'robot3' if sala(x, y) else ('robot2' if x > -35 else 'robot1'),
    '1sala-2corr-x42-inv': lambda x, y: 'robot3' if sala(x, y) else ('robot1' if x > -42 else 'robot2'),
    '2sala-1corr': lambda x, y: ('robot2' if x < -24.6 else 'robot3') if sala(x, y) else 'robot1',
    'so2-1sala-1corr': lambda x, y: 'robot2' if sala(x, y) else 'robot1',
}
cfg_arq, divisao = sys.argv[1], sys.argv[2]
sys.argv = ['ronda.py', cfg_arq, '10', '__nenhuma__']          # reaproveita o preparo do ronda.py
ns = runpy.run_path(__file__.replace('divisoes.py', 'ronda.py'))
w, cenarios, regra = ns['w'], ns['cenarios'], DIVISOES[divisao]

if regra:
    def particionar(self, iteracoes=30):
        self.regiao = {p.indice: regra(p.x, p.y) for p in self.pontos}
    L.Missao.particionar = particionar

class Medido(A.Ciclo):
    def passo(self):
        perto = [r for r in self.m.robos.values() if hypot(r.pose[0] - PORTA[0], r.pose[1] - PORTA[1]) < 1.0]
        Medido.junto += A.PASSO if len(perto) >= 2 else 0.0
        for r in self.m.robos.values():
            lado = sala(r.pose[0], r.pose[1])
            Medido.trav += Medido.lado.get(r.nome, lado) != lado
            Medido.lado[r.nome] = lado
        return super().passo()
A.Ciclo = Medido

res = []
for i, alvos in enumerate(cenarios):
    Medido.junto, Medido.trav, Medido.lado = 0.0, 0, {}
    r = w.rodar('particao', alvos, 1 + i, 0.12)
    r.update(junto=Medido.junto, trav=Medido.trav)
    res.append(r)
med = lambda k: statistics.mean(r[k] for r in res if r[k] is not None)
pior = max(r['duracao'] for r in res)
print(f'{divisao:<22} todos-4 em {sum(r["concluidos"] == 4 for r in res):2d}/20  média {med("duracao"):4.0f} s  pior {pior:4.0f} s'
      f'  no prazo (≤600 s) {sum(r["duracao"] <= 600 for r in res):2d}/20  porta: {med("trav"):.1f} travessias, {med("junto"):.1f} s com 2+')
