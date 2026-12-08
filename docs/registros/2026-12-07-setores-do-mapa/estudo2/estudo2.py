"""Estudo 2 (07/12): docas lado a lado na sala; quantos setores vale ter.

Uso: python3 estudo2.py <config-base.yaml> <variante> [estratégias...]
Gera os pontos (1,8 m), agrupa pela variante de setores, roda o avaliador e mede a porta.
"""
import sys, json, random, statistics
from math import hypot
from pathlib import Path
import yaml
sys.path.insert(0, '.')
from missao import avaliar as A
from missao import logica as L
from missao.config import carregar_config
from missao.mapa import carregar, folga, Geodesia, Distancias, pontos_de_observacao

PORTA = (-27.1, -7.8)

def sala(x, y): return y > -7.8

VARIANTES = {
    # 3 setores: sala | junção + corredor centro | corredor oeste
    'k3': lambda x, y: 'sala' if sala(x, y) else ('corredor-leste' if x > -39 else 'corredor-oeste'),
    # 5 setores: sala em 2 (bancada), junção, corredor em 2
    'k5': lambda x, y: (('sala-oeste' if x < -24.6 else 'sala-leste') if sala(x, y) else
                        'juncao' if x > -29 else 'corredor-centro' if x > -39 else 'corredor-oeste'),
    # 8 setores: sala em 3, junção, corredor em 4 trechos de ~5 m
    'k8': lambda x, y: (('sala-oeste' if x < -24.6 else 'sala-leste-norte' if y > -4.0 else 'sala-leste-sul')
                        if sala(x, y) else 'juncao' if x > -29 else
                        f'corredor-{[-34, -39, -44, -99].index(next(c for c in (-34, -39, -44, -99) if x > c)) + 1}'),
    # 11 setores: sala em 4, junção em 2, corredor em 5 trechos de ~4 m
    'k11': lambda x, y: (('sala-' + ('oeste' if x < -24.6 else 'leste') + ('-norte' if y > -4.0 else '-sul'))
                         if sala(x, y) else ('juncao-leste' if x > -25.5 else 'juncao-oeste') if x > -29 else
                         f'corredor-{[-33, -37, -41, -45, -99].index(next(c for c in (-33, -37, -41, -45, -99) if x > c)) + 1}'),
}

PISTA = "--pista" in sys.argv; sys.argv = [a for a in sys.argv if a != "--pista"]
cfg_base, variante = sys.argv[1], sys.argv[2]
estrategias = sys.argv[3:] or ['plano', 'gulosa', 'particao']
pasta = Path(cfg_base).parent
cfg = carregar_config(cfg_base, aceitar_provisorio=True)
mapa = carregar(cfg.mapa)
pontos, _ = pontos_de_observacao(mapa, [r.doca[:2] for r in cfg.robos], cfg.geracao['espacamento'],
                                 cfg.geracao['raio_robo'], cfg.percepcao['alcance'])
areas = {}
for p in pontos:
    areas.setdefault(VARIANTES[variante](p[0], p[1]), []).append([float(v) for v in p])
arq = pasta / f'pontos-{variante}.yaml'
arq.write_text(yaml.safe_dump({'mapa': Path(cfg.mapa).name, 'gerado_por': 'estudo2.py', 'areas': {
    n: {'descricao': n, 'centro': [round(sum(p[0] for p in v) / len(v), 2), round(sum(p[1] for p in v) / len(v), 2)],
        'pontos': v} for n, v in areas.items()}}, sort_keys=False, allow_unicode=True))
cfg.pontos = str(arq)

geo = Geodesia(mapa, folga(mapa, cfg.geracao['raio_robo'])); dist = Distancias(geo)
args = type('a', (), dict(velocidade=0.2, desacoplar=11.0, acoplar=40.0, atraso_llm=12.0))
w = A.Mundo(cfg, mapa, geo, dist, args)
dist.preparar([tuple(p[:2]) for p in pontos] + [r.doca[:2] for r in cfg.robos])

class Medido(A.Ciclo):
    def passo(self):
        perto = [r for r in self.m.robos.values() if hypot(r.pose[0] - PORTA[0], r.pose[1] - PORTA[1]) < 1.0]
        Medido.conflito += A.PASSO if len(perto) >= 2 else 0.0
        for r in self.m.robos.values():
            lado = sala(r.pose[0], r.pose[1])
            if Medido.lado.get(r.nome, lado) != lado:
                Medido.travessias += 1
            Medido.lado[r.nome] = lado
        return super().passo()
A.Ciclo = Medido

ale = random.Random(1); ids = list(cfg.catalogo)[:4]
cenarios = [A.sortear_alvos(geo, [r.doca for r in cfg.robos], 4, ale, ids) for _ in range(20)]
saida = {}
for e in estrategias:
    linhas = []
    for i, alvos in enumerate(cenarios):
        Medido.conflito, Medido.travessias, Medido.lado = 0.0, 0, {}
        r = w.rodar(e, alvos, 1 + i, 0.12, PISTA)
        r.update(conflito_porta=Medido.conflito, travessias=Medido.travessias)
        linhas.append(r)
    saida[e] = linhas
    med = lambda k: statistics.mean(x[k] for x in linhas if x[k] is not None)
    print(f'{variante:<4} {len(areas):>2} setores {e:<9} objetos {med("concluidos"):.2f}  todos-4 em {med("duracao"):4.0f} s  '
          f'cobertura {med("cobertura"):.0%}  porta: {med("conflito_porta"):4.1f} s com 2+ robôs, '
          f'{med("travessias"):.1f} travessias  decisões {med("decisoes"):.1f}  objeto da pista em {med("t_objeto_da_pista"):4.0f} s', flush=True)
(pasta / f'aval-{variante}{"-pista" if PISTA else ""}.json').write_text(json.dumps(saida, indent=1))
