"""Avaliador rápido: roda o mesmo ciclo de decisão sem Gazebo, em muitos cenários.

Uso, no container:
    python3 missao/avaliar.py missao/config/maze.yaml --cenarios 30
    python3 missao/avaliar.py missao/config/maze.yaml --estrategias gulosa particao --velocidade 0.18

Cada cenário sorteia a posição dos alvos na área livre. Os robôs andam pelo
caminho mais curto do mapa a uma velocidade fixa, levam tempos fixos para
desacoplar e acoplar, e veem um alvo quando ele está ao alcance, no campo de
visão e sem parede no meio. É uma aproximação para comparar estratégias e
parâmetros; o Gazebo continua sendo a prova. Tempos em segundos simulados.
"""

import argparse
import json
import random
import statistics
import sys
from math import atan2, cos, degrees, hypot, radians, sin
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from missao import logica as L  # noqa: E402
from missao import orquestrador as O  # noqa: E402
from missao.ciclo import Ciclo  # noqa: E402
from missao.config import carregar_config  # noqa: E402
from missao.mapa import Distancias, Geodesia, carregar, folga  # noqa: E402

PASSO = 0.5


class Virtual:
    """Executor que move o robô descendo o campo de distância até o destino."""

    def __init__(self, mundo, nome):
        self.w, self.nome = mundo, nome
        self.acao = None          # (tipo, destino, fim)
        self.ordem = 0
        self.resultado = None

    def _iniciar(self, tipo, destino=None, duracao=0.0):
        self.ordem += 1
        self.acao = (tipo, destino, self.w.t + duracao)
        self.resultado = None

    def desacoplar(self):
        self._iniciar('desacoplar', duracao=self.w.desacoplar)

    def acoplar(self):
        self._iniciar('acoplar', duracao=self.w.acoplar)

    def navegar(self, x, y, yaw):
        self._iniciar('navegar', (x, y, yaw))

    def cancelar(self):
        self.ordem += 1
        self.acao = None

    def colher(self):
        r, self.resultado = self.resultado, None
        return r

    def avancar(self):
        if self.acao is None:
            return
        tipo, destino, fim = self.acao
        r = self.w.m.robos[self.nome]
        if tipo == 'desacoplar':
            if self.w.t >= fim:
                x, y, yaw = r.doca
                r.pose = (x - 0.36 * cos(radians(yaw)), y - 0.36 * sin(radians(yaw)), yaw + 180)
                self._terminar(True)
        elif tipo == 'acoplar':
            if self.w.t >= fim:
                ok = hypot(r.pose[0] - r.aproximacao[0], r.pose[1] - r.aproximacao[1]) < 1.0
                if ok:
                    r.pose = r.doca
                self._terminar(ok)
        else:
            self._mover(r, destino)

    def _terminar(self, ok):
        self.resultado = (self.ordem, self.acao[0], ok, 4 if ok else 6)
        self.acao = None

    def _mover(self, r, destino):
        x, y, _ = r.pose
        restante = self.w.velocidade * PASSO
        campo = self.w.dist._campo(destino[0], destino[1])
        g = self.w.geo
        while restante > 0:
            if hypot(destino[0] - x, destino[1] - y) <= g.passo * 1.5:
                yaw = destino[2]
                r.pose = (destino[0], destino[1], yaw)
                self.w.m.atualizar_pose(self.nome, *r.pose)
                self._terminar(True)
                return
            c = self.w.dist._celula(x, y)
            melhor = min(((c[0] + dl, c[1] + dc) for dl in (-1, 0, 1) for dc in (-1, 0, 1)
                          if (dl or dc) and 0 <= c[0] + dl < campo.shape[0] and 0 <= c[1] + dc < campo.shape[1]),
                         key=lambda n: campo[n])
            if campo[melhor] >= campo[c]:
                if campo[c] > 1e8:
                    self._terminar(False)
                    return
                melhor = None
            if melhor is None:
                nx, ny = destino[0], destino[1]
            else:
                nx, ny = g.mapa.para_metros(melhor[0] * g.fator + g.fator // 2,
                                            melhor[1] * g.fator + g.fator // 2)
            d = hypot(nx - x, ny - y)
            if d < 1e-6:
                break
            yaw = degrees(atan2(ny - y, nx - x))
            avanco = min(d, restante)
            x, y = x + (nx - x) * avanco / d, y + (ny - y) * avanco / d
            restante -= avanco
            r.pose = (x, y, yaw)
        self.w.m.atualizar_pose(self.nome, *r.pose)


class Mundo:
    def __init__(self, cfg, mapa, geo, dist, args):
        self.cfg, self.mapa, self.geo, self.dist = cfg, mapa, geo, dist
        self.velocidade, self.desacoplar, self.acoplar = args.velocidade, args.desacoplar, args.acoplar
        self.atraso_llm = args.atraso_llm
        self.alcance = float(cfg.percepcao['alcance'])
        self.meio_campo = float(cfg.percepcao['campo_visao']) / 2
        self.areas = cfg.areas()
        self.t = 0.0

    def rodar(self, estrategia, alvos, semente, ruido, pista=False):
        aleatorio = random.Random(semente)
        self.t = 0.0
        ids = [a['id'] for a in alvos]
        self.m = L.Missao.criar(self.cfg, self.areas, ids, visibilidade=self.mapa.visivel)
        self.m.distancia, self.m.estrategia = self.dist, estrategia
        for r in self.m.robos.values():
            r.pose = r.doca
        exec_ = {n: Virtual(self, n) for n in self.m.robos}
        orquestrar = {'llm': O.consultar, 'plano': O.decidir_sem_llm}.get(estrategia)
        pedido = 'Encontrem ' + ', '.join(self.cfg.catalogo[a['id']] for a in alvos) + '.'
        if pista:
            # Pista do operador: a área real do primeiro objeto (onde fica o ponto mais próximo dele).
            a0 = alvos[0]
            perto = min(self.m.pontos, key=lambda p: hypot(p.x - a0['x'], p.y - a0['y']))
            pedido += f' Dica: a {self.cfg.catalogo[a0["id"]].split()[0]} deve estar na área {perto.area}.'
        ciclo = Ciclo(self.m, exec_, lambda: self.t, imprimir=False, orquestrar=orquestrar, pedido=pedido,
                      descricoes=self.cfg.descricoes(), sincrono=True,
                      atraso_simulado=self.atraso_llm if estrategia == 'llm' else 0.0)
        self.ultimo_ciclo = ciclo
        ciclo.iniciar()
        ultima = {}
        primeiro_achado = None
        while not ciclo.encerrado and self.t < self.m.tempo['limite'] + 120:
            self.t += PASSO
            for e in exec_.values():
                e.avancar()
            for nome, r in self.m.robos.items():
                if r.fase in (L.NA_DOCA, L.ACOPLADO, L.ACOPLANDO, L.SAINDO):
                    continue
                x, y, yaw = r.pose
                for a in alvos:
                    d = hypot(a['x'] - x, a['y'] - y)
                    if d > self.alcance:
                        continue
                    desvio = abs((degrees(atan2(a['y'] - y, a['x'] - x)) - yaw + 180) % 360 - 180)
                    if desvio > self.meio_campo or self.t - ultima.get((nome, a['id']), -9) < 3:
                        continue
                    if not self.mapa.visivel((x, y), (a['x'], a['y'])):
                        continue
                    ultima[(nome, a['id'])] = self.t
                    if primeiro_achado is None:
                        primeiro_achado = self.t
                    ciclo.observacao(nome, a['id'], a['x'] + aleatorio.gauss(0, ruido),
                                     a['y'] + aleatorio.gauss(0, ruido), d)
            ciclo.passo()
        valido, concluidos, resumo = ciclo.finalizar()
        retornos = [e['restante'] for e in self.m.eventos if e['evento'] == 'fase' and e.get('fase') == 'acoplado']
        decisoes = sum(e['evento'] == 'decisao_llm' for e in self.m.eventos)
        reservas = sum(e['evento'] == 'regra_reserva' for e in self.m.eventos)
        recusas = sum(e['evento'] == 'acao_recusada' for e in self.m.eventos)
        primeiro_obj = self.m.objetos[alvos[0]['id']]
        t_obj0 = primeiro_obj.confirmacao['t'] - self.m.inicio if primeiro_obj.confirmacao else None
        return {'decisoes': decisoes, 'reservas': reservas, 'recusas': recusas, 't_objeto_da_pista': t_obj0,
                'valido': valido, 'concluidos': len(concluidos), 'duracao': resumo['tempo'],
                'cobertura': resumo['cobertura'], 'primeiro': primeiro_achado,
                'sobra': min(retornos) if len(retornos) == len(self.m.robos) else None,
                # Tempo real (s de parede) de cada consulta à LLM: a latência medida em missao/medir_llm.py.
                'llm': [{k: e.get(k) for k in ('segundos', 'prompt_n', 'prompt_ms', 'gerados', 'geracao_ms')}
                        for e in self.m.eventos if e['evento'] == 'decisao_llm']}


def sortear_alvos(geo, docas, quantidade, aleatorio, ids):
    livres = np.argwhere(geo.livre)
    alvos = []
    while len(alvos) < quantidade:
        linha, coluna = livres[aleatorio.randrange(len(livres))]
        x, y = geo.mapa.para_metros(linha * geo.fator + geo.fator // 2, coluna * geo.fator + geo.fator // 2)
        if min(hypot(x - d[0], y - d[1]) for d in docas) < 1.5:
            continue
        if any(hypot(x - a['x'], y - a['y']) < 1.0 for a in alvos):
            continue
        alvos.append({'id': ids[len(alvos)], 'x': round(x, 2), 'y': round(y, 2)})
    return alvos


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('config')
    parser.add_argument('--cenarios', type=int, default=20)
    parser.add_argument('--estrategias', nargs='+', default=['gulosa', 'plano'], choices=L.ESTRATEGIAS,
                        help='llm exige o servidor de scripts/llm.sh no ar')
    parser.add_argument('--alvos', type=int, default=4)
    parser.add_argument('--velocidade', type=float, default=0.22, help='m/s reais pelo caminho')
    parser.add_argument('--desacoplar', type=float, default=11.0)
    parser.add_argument('--acoplar', type=float, default=16.0)
    parser.add_argument('--ruido', type=float, default=0.12)
    parser.add_argument('--limite', type=float)
    parser.add_argument('--semente', type=int, default=1)
    parser.add_argument('--json', help='Grava os resultados por cenário neste arquivo')
    parser.add_argument('--pista', action='store_true',
                        help='O pedido diz a área do primeiro objeto, para medir o uso de pistas pela LLM')
    parser.add_argument('--atraso-llm', type=float, default=12.0,
                        help='s simulados entre pedir e aplicar uma decisão da LLM (latência medida)')
    args = parser.parse_args()

    cfg = carregar_config(args.config, aceitar_provisorio=True)
    if args.limite:
        cfg.tempo['limite'] = args.limite
    mapa = carregar(cfg.mapa)
    geo = Geodesia(mapa, folga(mapa, cfg.geracao['raio_robo']))
    dist = Distancias(geo)
    mundo = Mundo(cfg, mapa, geo, dist, args)
    pontos = [tuple(p[:2]) for lista in mundo.areas.values() for p in lista]
    print(f'Preparando distâncias para {len(pontos)} pontos...', flush=True)
    dist.preparar(pontos + [(r.doca[0], r.doca[1]) for r in cfg.robos])

    aleatorio = random.Random(args.semente)
    ids = list(cfg.catalogo)[:args.alvos]
    cenarios = [sortear_alvos(geo, [r.doca for r in cfg.robos], args.alvos, aleatorio, ids)
                for _ in range(args.cenarios)]
    resultados = {}
    for estrategia in args.estrategias:
        resultados[estrategia] = [mundo.rodar(estrategia, alvos, args.semente + i, args.ruido, args.pista)
                                  for i, alvos in enumerate(cenarios)]
        if args.json:
            Path(args.json).write_text(json.dumps({'cenarios': cenarios, 'resultados': resultados}, indent=1))

    print(f'\n{args.cenarios} cenários, {args.alvos} alvos, limite {cfg.tempo["limite"]:.0f} s, '
          f'{args.velocidade} m/s, alcance {cfg.percepcao["alcance"]} m\n')
    print(f'{"estratégia":<10} {"válidas":>8} {"objetos":>8} {"todos":>6} {"1º achado":>10} '
          f'{"duração":>8} {"sobra mín":>10} {"cobertura":>10}')
    for estrategia, lista in resultados.items():
        def media(chave):
            valores = [r[chave] for r in lista if r[chave] is not None]
            return statistics.mean(valores) if valores else float('nan')
        validas = sum(r['valido'] for r in lista)
        todos = sum(r['concluidos'] == args.alvos for r in lista)
        sobras = [r['sobra'] for r in lista if r['sobra'] is not None]
        print(f'{estrategia:<10} {validas:>5}/{len(lista):<2} {media("concluidos"):>8.2f} {todos:>6} '
              f'{media("primeiro"):>9.0f}s {media("duracao"):>7.0f}s '
              f'{(min(sobras) if sobras else float("nan")):>9.0f}s {media("cobertura") * 100:>9.0f}%'
              f'  decisões {media("decisoes"):.0f}, reservas {media("reservas"):.1f}, recusas {media("recusas"):.1f}'
              f', 1º objeto concluído em {media("t_objeto_da_pista"):.0f}s')
    if args.json:
        Path(args.json).write_text(json.dumps({'cenarios': cenarios, 'resultados': resultados}, indent=1))


if __name__ == '__main__':
    main()
