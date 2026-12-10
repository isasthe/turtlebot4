"""Bateria de hipóteses: divisão e ordem de saída × objetos escondidos × porta de um robô por vez.

Uso, no container, da raiz do repo:
    python3 docs/registros/2026-12-09-ronda-e-visao/hipoteses.py <cfg.yaml> <divisão> <objetos> [n]
O cfg define o espaçamento e a ORDEM dos robôs (= ordem de saída das docas).
Docas (08/12): robot1 (y −3,96) é a mais perto da porta; robot3 (y −2,61), a mais longe.

Objetos:
  ideal          espalhados; visível de todo lado, sempre detectado (o avaliador de sempre)
  cadeira        a até 0,4 m de um móvel ou parede; 180° do objeto bloqueados (barra de cadeira que o
                 mapa não mostra); 50% de chance de detectar a cada olhada (0,5 s)
  cadeira-dura   igual, com 240° bloqueados e 30% de chance
Sufixo +2v na divisão: quando os pontos acabam e ainda falta objeto, segunda volta por uma grade
deslocada meio espaçamento (olhar de outros ângulos e de outra distância).
Sufixo +rev: quando os pontos acabam e ainda falta objeto, revisita os MESMOS pontos (nova chance de
detectar; mesma geometria). Sufixos combinam: equipe+rev, equipe+2v.
Variável PRAZO=1: volta obrigatória: só aceita tarefa se ida + giro + volta à doca + margem cabem no
tempo restante; sem tarefa, volta à doca (a regra de antes de 02/12).
Porta: só um robô por vez a menos de 0,6 m da porta; quem chega espera (tempo medido).
Todos: parada com giro de 10 s em cada ponto de busca (outro valor com a variável GIRO, em s), alcance 1,5 m.
"""
import random, runpy, statistics, sys
from math import atan2, degrees, hypot
import cv2
import numpy as np
sys.path.insert(0, '.')
from missao import avaliar as A, logica as L

cfg_arq, divisao, objetos = sys.argv[1:4]
import os
SUF = divisao.split('+')[1:]
divisao = divisao.split('+')[0]
VOLTA2, REVISITA, PRAZO = '2v' in SUF, 'rev' in SUF, os.environ.get('PRAZO') == '1'
from missao import ciclo as C
if PRAZO:
    def cabe(self, robo, destino, agora):
        r = self.robos[robo]
        gasto = self.estimar(r.pose, destino) + 12 + self.custo_retorno(robo, destino)
        return gasto + self.tempo['margem'] <= self.restante(agora)
    L.Missao.cabe = cabe
    C.Ciclo._sem_pontos = lambda self, nome: self.voltar(nome, 'sem pontos que caibam no prazo')
N = int(sys.argv[4]) if len(sys.argv) > 4 else 30
sys.argv = ['ronda.py', cfg_arq, os.environ.get('GIRO', '10'), '__nenhuma__']   # GIRO=0: sem giro (10/12)
ns = runpy.run_path(__file__.replace('hipoteses.py', 'ronda.py'))
w, mapa, cfg = ns['w'], ns['mapa'], ns['cfg']
PORTA, ZONA = (-27.1, -7.8), 0.6
if VOLTA2:   # grade deslocada: corta meio espaçamento do topo e da esquerda e gera de novo
    from missao.mapa import Mapa, pontos_de_observacao
    k = int(cfg.geracao['espacamento'] / mapa.resolucao / 2)
    desl = Mapa(mapa.livre[k:, k:], mapa.ocupado[k:, k:], mapa.resolucao, (mapa.origem[0] + k * mapa.resolucao, mapa.origem[1]))
    p2, _ = pontos_de_observacao(desl, [r.doca[:2] for r in cfg.robos], cfg.geracao['espacamento'], cfg.geracao['raio_robo'], 1.5)
    w.areas['volta2'] = [tuple(float(v) for v in q) for q in p2]
    w.dist.preparar([q[:2] for q in p2])
sala = lambda x, y: y > -7.8
oeste_bancada = lambda x: x < -24.6

# ---------- divisões: região de cada ponto e quem varre do fundo para a porta ----------
REGRAS = {
    # equipe: robot1 corredor inteiro do fundo para a porta; robot2 e robot3 dividem a sala; quem confirma fica
    'equipe': (lambda x, y: ('robot2' if oeste_bancada(x) else 'robot3') if sala(x, y) else 'robot1', {'robot1'}, True),
    # o mais longe da porta (robot3) fica com a sala toda; robot1 fundo; robot2 junção + meio
    'longe-sala': (lambda x, y: 'robot3' if sala(x, y) else ('robot1' if x < -38 else 'robot2'), {'robot1'}, True),
    # dois no corredor, ambos do oeste para a porta: robot1 do fundo até −38, robot2 de −38 até a junção
    '2corr-fundo': (lambda x, y: 'robot3' if sala(x, y) else ('robot1' if x < -38 else 'robot2'), {'robot1', 'robot2'}, True),
    # sala + junção para robot3; corredor dividido em −41 (o que o k-means achou), robot2 do fundo
    'sala-juncao': (lambda x, y: 'robot3' if sala(x, y) or x > -29 else ('robot1' if x > -41 else 'robot2'), {'robot2'}, False),
    # maluca: os três varrem a sala primeiro, depois o corredor (sem partição: gulosa só na sala)
    'todos-sala-1o': None,
    # maluca: os três vão ao corredor primeiro, do fundo para a porta; a sala por último
    'todos-corr-1o': None,
}
fundo_primeiro, ajuda = set(), False
if divisao in REGRAS and REGRAS[divisao]:
    regra, fundo_primeiro, ajuda = REGRAS[divisao]
    def particionar(self, iteracoes=30):
        self.regiao = {p.indice: regra(p.x, p.y) for p in self.pontos}
    L.Missao.particionar = particionar

original = L.Missao.proxima_busca
def proxima_busca(self, robo, agora):
    if VOLTA2:
        if not hasattr(self, 'volta2'):
            self.volta2 = False
            for p in self.pontos:
                p.visitado = p.visitado or p.area == 'volta2'
        if not self.volta2 and all(p.visitado for p in self.pontos if p.area != 'volta2') and self.pendentes():
            self.volta2 = True
            for p in self.pontos:
                if p.area == 'volta2':
                    p.visitado = False
    if REVISITA and all(p.visitado for p in self.pontos) and self.pendentes():
        self.revisitas = getattr(self, 'revisitas', 0) + 1
        for p in self.pontos:
            p.visitado = False
    livres = [p for p in self.pontos if not p.visitado and not p.reservado]
    if divisao in ('todos-sala-1o', 'todos-corr-1o'):
        primeiro = [p for p in livres if sala(p.x, p.y) == (divisao == 'todos-sala-1o')]
        if primeiro:
            if divisao == 'todos-corr-1o':
                p = min(primeiro, key=lambda q: q.x)          # do fundo para a porta
            else:
                p = min(primeiro, key=lambda q: self.estimar(self.robos[robo].pose, (q.x, q.y))
                        + sum(10 for o in self.robos.values() if o.tarefa and hypot(q.x - o.tarefa.x, q.y - o.tarefa.y) < 2))
            p.reservado = robo
            return L.Tarefa('BUSCAR', p.x, p.y, p.yaw, ponto=p.indice, inicio=agora)
    if robo in fundo_primeiro:
        if not self.regiao:
            self.particionar()
        proprios = [p for p in livres if self.regiao.get(p.indice) == robo]
        if proprios:
            p = min(proprios, key=lambda q: q.x)
            p.reservado = robo
            return L.Tarefa('BUSCAR', p.x, p.y, p.yaw, ponto=p.indice, inicio=agora)
    return original(self, robo, agora)
L.Missao.proxima_busca = proxima_busca
# corredor (10/12): a estratégia do código (logica.proxima_busca), com a seção corredor do cfg
estrategia = 'corredor' if divisao == 'corredor' else 'gulosa' if divisao in ('gulosa', 'todos-sala-1o', 'todos-corr-1o') else 'particao'

# ---------- porta: um robô por vez ----------
mover_original = A.Virtual._mover
def _mover(self, r, destino):
    antes = r.pose
    mover_original(self, r, destino)
    dentro = lambda p: hypot(p[0] - PORTA[0], p[1] - PORTA[1]) < ZONA
    if self.acao is not None and dentro(r.pose) and not dentro(antes) and any(
            o.nome != r.nome and dentro(o.pose) for o in self.w.m.robos.values()):
        r.pose = antes                                   # porta ocupada: espera onde estava
        self.w.m.atualizar_pose(self.nome, *antes)
        Medido.espera += A.PASSO
A.Virtual._mover = _mover

# ---------- objetos escondidos ----------
BLOQUEIO, CHANCE = {'ideal': (0, 1.0), 'cadeira': (180, 0.5), 'cadeira-dura': (240, 0.3)}[objetos]
ale_det = random.Random(3)
alvos_atuais = {}
visivel_original = mapa.visivel
def visivel(a, b):
    lado = alvos_atuais.get((round(b[0], 2), round(b[1], 2)))
    if lado is not None:
        de = degrees(atan2(a[1] - b[1], a[0] - b[0]))
        if abs((de - lado + 180) % 360 - 180) < BLOQUEIO / 2:
            return False                                 # do lado da barra da cadeira
        if ale_det.random() > CHANCE:
            return False                                 # olhou e não detectou
    return visivel_original(a, b)
mapa.visivel = visivel

geo = w.geo
seguro = np.argwhere(geo.livre)
n, rot = cv2.connectedComponents(mapa.livre.astype(np.uint8), connectivity=8)
l0, c0 = mapa.para_celula(-24.5, -3.5)
dist_parede = cv2.distanceTransform(mapa.livre.astype(np.uint8), cv2.DIST_L2, 5) * mapa.resolucao
perto_movel = np.argwhere((rot == rot[l0, c0]) & (dist_parede >= 0.08) & (dist_parede <= 0.4))
docas = [r.doca for r in cfg.robos]

def sortear(ale):
    alvos, ids = [], list(cfg.catalogo)[:4]
    while len(alvos) < 4:
        if objetos == 'ideal':
            l, c = seguro[ale.randrange(len(seguro))]
            x, y = mapa.para_metros(l * geo.fator + geo.fator // 2, c * geo.fator + geo.fator // 2)
        else:
            x, y = mapa.para_metros(*perto_movel[ale.randrange(len(perto_movel))])
        if min(hypot(x - d[0], y - d[1]) for d in docas) < 1.5 or any(hypot(x - a['x'], y - a['y']) < 1.0 for a in alvos):
            continue
        alvos.append({'id': ids[len(alvos)], 'x': round(float(x), 2), 'y': round(float(y), 2), 'lado': ale.uniform(-180, 180)})
    return alvos

# ---------- medição ----------
class Medido(A.Ciclo):
    def passo(self):
        m = self.m
        for r in m.robos.values():
            lado = sala(r.pose[0], r.pose[1])
            Medido.trav += int(Medido.lado.get(r.nome, lado) != lado)
            Medido.lado[r.nome] = lado
        if PRAZO:   # quem está buscando, confirmando ou parado e não cabe mais volta já
            agora = self.agora()
            for nome, r in m.robos.items():
                if r.fase in (L.BUSCANDO, L.CONFIRMANDO, L.PARADO) and \
                        m.custo_retorno(nome) + m.tempo['margem'] >= m.restante(agora):
                    self.voltar(nome, 'prazo')
        if ajuda:
            for e in m.eventos[Medido.lidos:]:
                x = e.get('robo') if e['evento'] == 'concluido' else None
                corredor = [n for n in m.robos if any(m.regiao.get(p.indice) == n and not sala(p.x, p.y) for p in m.pontos)]
                if x and x not in corredor and not sala(*m.robos[x].pose[:2]) and x not in Medido.ajudando and corredor:
                    Medido.ajudando.add(x)
                    dono = min(corredor, key=lambda n: hypot(m.robos[n].pose[0] - m.robos[x].pose[0], m.robos[n].pose[1] - m.robos[x].pose[1]))
                    meio = (m.robos[dono].pose[0] + m.robos[x].pose[0]) / 2
                    colegas = [n for n in m.robos if n not in corredor and n != x and n not in Medido.ajudando]
                    for p in m.pontos:
                        if p.visitado or p.reservado:
                            continue
                        if m.regiao.get(p.indice) == x and colegas:
                            m.regiao[p.indice] = colegas[0]       # a parte da sala fica com o colega
                        elif m.regiao.get(p.indice) == dono and p.x > meio:
                            m.regiao[p.indice] = x                # o trecho do corredor mais perto da porta
            Medido.lidos = len(m.eventos)
        return super().passo()
A.Ciclo = Medido

ale = random.Random(7)
res = []
for i in range(N):
    alvos = sortear(ale)
    alvos_atuais.clear()
    alvos_atuais.update({(a['x'], a['y']): a['lado'] for a in alvos})
    Medido.trav, Medido.lado, Medido.lidos, Medido.ajudando, Medido.espera = 0, {}, 0, set(), 0.0
    r = w.rodar(estrategia, [{k: a[k] for k in ('id', 'x', 'y')} for a in alvos], 1 + i, 0.12)
    r.update(trav=Medido.trav, espera=Medido.espera,
             docado600=r.get('valido'), ate480=sum(e['evento'] == 'concluido' and e['t'] <= 480 for e in w.m.eventos))
    res.append(r)
med = lambda k: statistics.mean(float(r[k]) for r in res if r[k] is not None)
ordem = ''.join(r.nome[-1] for r in cfg.robos)
print(f'{cfg.geracao["espacamento"]} {objetos:<12} {"+".join([divisao] + SUF) + (" PRAZO" if PRAZO else ""):<23} saída {ordem}  no prazo {sum(r["duracao"] <= 600 for r in res):2d}/{N}'
      f'  todos-4 {sum(r["concluidos"] == 4 for r in res):2d}/{N}  objetos {med("concluidos"):.2f}  até 480 s {med("ate480"):.2f}  docados até 600 s {sum(bool(r["valido"]) for r in res):2d}/{N}  média {med("duracao"):4.0f} s'
      f'  porta: espera {med("espera"):4.1f} s, {med("trav"):.1f} travessias', flush=True)
