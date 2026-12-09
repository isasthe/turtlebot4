"""Divisões dos robôs × onde estão os objetos, com parada e giro de 10 s em cada ponto.

Uso, no container, da raiz do repo:
    python3 docs/registros/2026-12-09-ronda-e-visao/cenarios.py <cfg.yaml> <divisão> <objetos> [n]
Divisões (o robot1 sai primeiro e tem a doca mais perto da porta):
  kmeans           a particao de hoje (deu: robot3 sala + junção, robot1 corredor do meio, robot2 fundo)
  sala-juncao      a mesma divisão, por regra: sala + junção / corredor até x −41 / fundo
  corr1-proximo    robot1 todo o lado do corredor, do ponto mais perto; robot2 e robot3 dividem a sala
  corr1-fundo      igual, mas o robot1 vai direto ao fundo e volta varrendo em direção à porta
  corr1-fundo-ajuda  igual, e quem sai da sala para confirmar no corredor fica ajudando ali (o outro
                   robô da sala herda os pontos que ele deixou)
Objetos: espalhados (como o avaliador), cantos (a até 0,3 m de parede ou móvel), sala (3 na sala e
1 no corredor), corredor (1 na sala e 3 no corredor).
"""
import random, runpy, statistics, sys
from math import hypot
import cv2
import numpy as np
sys.path.insert(0, '.')
from missao import avaliar as A, logica as L

cfg_arq, divisao, objetos = sys.argv[1:4]
N = int(sys.argv[4]) if len(sys.argv) > 4 else 30
sys.argv = ['ronda.py', cfg_arq, '10', '__nenhuma__']
ns = runpy.run_path(__file__.replace('cenarios.py', 'ronda.py'))
w, mapa, cfg = ns['w'], ns['mapa'], ns['cfg']
PORTA = (-27.1, -7.8)
sala = lambda x, y: y > -7.8
lado_sala = lambda x: 'robot2' if x < -24.6 else 'robot3'
REGRAS = {
    'sala-juncao': lambda x, y: 'robot3' if sala(x, y) or x > -29 else ('robot1' if x > -41 else 'robot2'),
    'corr1-proximo': lambda x, y: lado_sala(x) if sala(x, y) else 'robot1',
}
REGRAS['corr1-fundo'] = REGRAS['corr1-fundo-ajuda'] = REGRAS['corr1-proximo']

# ---------- divisão ----------
if divisao in REGRAS:
    def particionar(self, iteracoes=30):
        self.regiao = {p.indice: REGRAS[divisao](p.x, p.y) for p in self.pontos}
    L.Missao.particionar = particionar

if divisao.startswith('corr1-fundo'):
    original = L.Missao.proxima_busca
    def proxima_busca(self, robo, agora):
        """robot1: o ponto próprio mais a oeste (vai ao fundo e volta varrendo)."""
        if robo == 'robot1':
            if not self.regiao:
                self.particionar()
            proprios = [p for p in self.pontos if not p.visitado and not p.reservado and self.regiao.get(p.indice) == robo]
            if proprios:
                p = min(proprios, key=lambda q: q.x)
                p.reservado = robo
                return L.Tarefa('BUSCAR', p.x, p.y, p.yaw, ponto=p.indice, inicio=agora)
        return original(self, robo, agora)
    L.Missao.proxima_busca = proxima_busca

class Medido(A.Ciclo):
    def passo(self):
        m = self.m
        perto = [r for r in m.robos.values() if hypot(r.pose[0] - PORTA[0], r.pose[1] - PORTA[1]) < 1.0]
        Medido.junto += A.PASSO if len(perto) >= 2 else 0.0
        for r in m.robos.values():
            lado = sala(r.pose[0], r.pose[1])
            Medido.trav += Medido.lado.get(r.nome, lado) != lado
            Medido.lado[r.nome] = lado
        if divisao == 'corr1-fundo-ajuda':
            for e in m.eventos[Medido.lidos:]:
                x = e['robo'] if e['evento'] == 'concluido' else None
                if x in ('robot2', 'robot3') and not sala(*m.robos[x].pose[:2]) and x not in Medido.ajudando:
                    Medido.ajudando.add(x)
                    outro = 'robot3' if x == 'robot2' else 'robot2'
                    meio = (m.robos['robot1'].pose[0] + m.robos[x].pose[0]) / 2
                    for p in m.pontos:
                        if p.visitado or p.reservado:
                            continue
                        if m.regiao.get(p.indice) == x and outro not in Medido.ajudando:
                            m.regiao[p.indice] = outro                 # a parte da sala fica com o outro
                        elif m.regiao.get(p.indice) == 'robot1' and p.x > meio:
                            m.regiao[p.indice] = x                     # o trecho do corredor mais perto da porta
            Medido.lidos = len(m.eventos)
        return super().passo()
A.Ciclo = Medido

# ---------- onde estão os objetos ----------
geo = w.geo
seguro = np.argwhere(geo.livre)
n, rot = cv2.connectedComponents(mapa.livre.astype(np.uint8), connectivity=8)
l0, c0 = mapa.para_celula(-24.5, -3.5)
dist_parede = cv2.distanceTransform(mapa.livre.astype(np.uint8), cv2.DIST_L2, 5) * mapa.resolucao
cantos = np.argwhere((rot == rot[l0, c0]) & (dist_parede >= 0.08) & (dist_parede <= 0.3))
docas = [r.doca for r in cfg.robos]

def em_metros(cel, grade):
    l, c = cel
    if grade == 'seguro':
        return mapa.para_metros(l * geo.fator + geo.fator // 2, c * geo.fator + geo.fator // 2)
    return mapa.para_metros(l, c)

def sortear(ale):
    quer_sala = {'sala': [True, True, True, False], 'corredor': [True, False, False, False]}.get(objetos)
    alvos, ids = [], list(cfg.catalogo)[:4]
    while len(alvos) < 4:
        grade = 'cantos' if objetos == 'cantos' else 'seguro'
        celulas = cantos if grade == 'cantos' else seguro
        x, y = em_metros(celulas[ale.randrange(len(celulas))], grade)
        if quer_sala and sala(x, y) != quer_sala[len(alvos)]:
            continue
        if min(hypot(x - d[0], y - d[1]) for d in docas) < 1.5 or any(hypot(x - a['x'], y - a['y']) < 1.0 for a in alvos):
            continue
        alvos.append({'id': ids[len(alvos)], 'x': round(float(x), 2), 'y': round(float(y), 2)})
    return alvos

ale = random.Random(7)
res = []
for i in range(N):
    alvos = sortear(ale)
    Medido.junto, Medido.trav, Medido.lado, Medido.lidos, Medido.ajudando = 0.0, 0, {}, 0, set()
    r = w.rodar('particao', alvos, 1 + i, 0.12)
    primeiro = next(e['x'] for e in w.m.eventos if e['evento'] == 'busca' and e['robo'] == 'robot1')
    r.update(junto=Medido.junto, trav=Medido.trav, ajuda=len(Medido.ajudando), x1=primeiro)
    res.append(r)
med = lambda k: statistics.mean(r[k] for r in res if r[k] is not None)
print(f'{objetos:<10} {divisao:<18} todos-4 {sum(r["concluidos"] == 4 for r in res):2d}/{N}  objetos {med("concluidos"):.2f}'
      f'  média {med("duracao"):4.0f} s  mediana {statistics.median(r["duracao"] for r in res):4.0f} s'
      f'  no prazo {sum(r["duracao"] <= 600 for r in res):2d}/{N}  porta {med("trav"):.1f} trav ({min(r["trav"] for r in res)}–{max(r["trav"] for r in res)}), {med("junto"):.1f} s com 2+  ajudas {med("ajuda"):.1f}  1º ponto do robot1 x {med("x1"):.1f}', flush=True)
