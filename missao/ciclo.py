"""Ciclo de decisão da missão, independente do ROS.

O coordenador ROS e o avaliador rápido usam esta mesma classe. Ela recebe um
relógio, um executor por robô e uma função opcional de consulta à LLM.

Contrato do executor (um por robô):
    desacoplar(), acoplar(), navegar(x, y, yaw), cancelar()
    colher() -> None ou (ordem, tipo, sucesso, status), uma vez por ação terminada
"""

import json
import threading
from math import hypot

from missao import logica as L
from missao.mapa import Distancias, Geodesia, carregar, folga

ESPERA_CONFIRMACAO = 10.0     # s parado no ponto de verificação aguardando a observação
DOCAS_VIZINHAS = 2.0          # m: docas mais próximas que isso acoplam uma de cada vez
PAUSA_ACOPLAR = 5.0           # s antes de nova tentativa, para a Create 3 encerrar o comportamento
TENTATIVAS_ACOPLAR = 3


class Ciclo:
    def __init__(self, missao, executores, relogio, registro=None, pedido='', consultor=None,
                 areas=None, imprimir=True):
        self.m = missao
        self.exec = executores
        self.agora = relogio
        self.registro = registro
        self.pedido = pedido
        self.consultor = consultor          # função(pedido, resumo_areas, situacao) -> (ordem, motivo)
        self.areas = areas or {}
        self.imprimir = imprimir
        self.espera = {}
        self.na_fila = {}             # robo -> instante a partir do qual pode acoplar
        self.consulta = None
        self.resposta_llm = None
        self.encerrado = False

    # ---------- registro ----------

    def log(self, evento):
        if evento is None:
            return
        if self.registro is not None:
            self.registro.write(json.dumps(evento, ensure_ascii=False) + '\n')
            self.registro.flush()
        if self.imprimir:
            dados = ' '.join(f'{k}={v}' for k, v in evento.items() if k not in ('t', 'evento'))
            print(f'{evento["t"]:7.1f}s {evento["evento"].upper()} {dados}', flush=True)

    def evento(self, tipo, **dados):
        self.log(self.m.registrar(self.agora(), tipo, **dados))

    def fase(self, robo, fase, **dados):
        r = self.m.robos[robo]
        r.fase = fase
        self.evento('fase', robo=robo, fase=fase, pose=[round(v, 2) for v in r.pose[:2]], **dados)

    # ---------- entradas ----------

    def observacao(self, robo, objeto, x, y):
        if self.m.inicio is None or self.encerrado or robo not in self.m.robos:
            return
        evento = self.m.observar(robo, objeto, x, y, self.agora())
        self.log(evento)
        if evento and evento['evento'] == 'concluido':
            # O verificador designado, se ainda a caminho ou esperando, volta à busca.
            verificador = self.m.objetos[objeto].verificador
            r = self.m.robos.get(verificador)
            if r and r.fase == L.CONFIRMANDO and r.tarefa and r.tarefa.objeto == objeto:
                self.espera.pop(verificador, None)
                self.exec[verificador].cancelar()
                r.tarefa = None
                self.fase(verificador, L.LIVRE, motivo=f'{objeto} confirmado por {robo}')
            self.priorizar()

    # ---------- LLM ----------

    def priorizar(self):
        if self.consultor is None or self.consulta is not None:
            return
        resumo = {}
        for nome in self.areas:
            pontos = [p for p in self.m.pontos if p.area == nome]
            resumo[nome] = (f'{sum(not p.visitado for p in pontos)} de {len(pontos)} pontos sem visita; '
                            f'centro ({sum(p.x for p in pontos) / len(pontos):.1f}, '
                            f'{sum(p.y for p in pontos) / len(pontos):.1f})')
        situacao = {
            'robos': {r.nome: [round(v, 1) for v in r.pose[:2]] for r in self.m.robos.values()},
            'objetos': {o.id: o.estado for o in self.m.objetos.values()},
            'tempo_restante_s': round(self.m.restante(self.agora())),
        }

        def consultar():
            try:
                self.resposta_llm = ('ok', *self.consultor(self.pedido, resumo, situacao))
            except Exception as erro:  # a missão segue sem a LLM
                self.resposta_llm = ('erro', str(erro), '')

        self.consulta = threading.Thread(target=consultar, daemon=True)
        self.consulta.start()

    def aplicar_llm(self):
        if self.consulta is None or self.consulta.is_alive():
            return
        self.consulta = None
        estado, valor, motivo = self.resposta_llm
        if estado == 'ok':
            self.m.prioridade = valor
            self.evento('prioridade_llm', ordem=valor, motivo=motivo)
        else:
            self.evento('llm_indisponivel', erro=valor[:120])

    # ---------- ciclo ----------

    def iniciar(self):
        self.m.inicio = self.agora()
        self.evento('inicio', pedido=self.pedido, alvos=list(self.m.objetos),
                    limite=self.m.tempo['limite'], estrategia=self.m.estrategia)
        for nome, ex in self.exec.items():
            ex.desacoplar()
            self.fase(nome, L.SAINDO)
        self.priorizar()

    def voltar(self, robo, motivo):
        r = self.m.robos[robo]
        self.m.liberar_ponto(r.tarefa, False)
        if r.tarefa and r.tarefa.tipo == 'CONFIRMAR':
            self.m.confirmacao_falhou(r.tarefa.objeto, self.agora(), 'verificador voltou à doca')
        self.espera.pop(robo, None)
        ax, ay, ayaw = r.aproximacao
        r.tarefa = L.Tarefa('RETORNAR', ax, ay, ayaw, inicio=self.agora())
        self.exec[robo].navegar(ax, ay, ayaw)
        self.fase(robo, L.RETORNANDO, motivo=motivo,
                  estimativa=round(self.m.custo_retorno(robo), 1))

    def _resultados(self, agora):
        for nome, ex in self.exec.items():
            r = self.m.robos[nome]
            res = ex.colher()
            if res is None:
                continue
            _, _, ok, status = res
            if r.fase == L.SAINDO:
                if ok:
                    self.fase(nome, L.LIVRE)
                else:
                    r.falhas += 1
                    self.evento('falha', robo=nome, acao='desacoplar', status=status)
                    if r.falhas < 2:
                        ex.desacoplar()
                    else:
                        self.fase(nome, L.FALHA, motivo='desacoplamento')
            elif r.fase == L.BUSCANDO:
                if ok:
                    self.m.liberar_ponto(r.tarefa, True)
                else:
                    # Falha de busca não conta nas tentativas de desacoplar ou acoplar.
                    descartado = self.m.falhou_ponto(r.tarefa)
                    self.evento('falha', robo=nome, acao='buscar', status=status, ponto=r.tarefa.ponto,
                                descartado=descartado)
                r.tarefa = None
                r.fase = L.LIVRE
            elif r.fase == L.CONFIRMANDO:
                if ok:
                    self.espera[nome] = agora
                    self.evento('chegou_para_confirmar', robo=nome, objeto=r.tarefa.objeto)
                else:
                    self.m.confirmacao_falhou(r.tarefa.objeto, agora, f'navegação status {status}')
                    r.tarefa = None
                    self.fase(nome, L.LIVRE)
            elif r.fase == L.RETORNANDO:
                if not ok:
                    self.evento('falha', robo=nome, acao='retornar', status=status)
                # Mesmo sem chegar à aproximação, o Dock procura a doca visível.
                # A fila (abaixo) garante uma doca vizinha por vez.
                self.na_fila.setdefault(nome, agora)
            elif r.fase == L.ACOPLANDO:
                if ok:
                    r.tarefa = None
                    self.fase(nome, L.ACOPLADO, restante=round(self.m.restante(agora), 1))
                else:
                    r.tentativas_acoplar += 1
                    self.evento('falha', robo=nome, acao='acoplar', status=status,
                                tentativa=r.tentativas_acoplar)
                    if r.tentativas_acoplar < TENTATIVAS_ACOPLAR:
                        self.voltar(nome, 'nova tentativa de acoplar')
                        self.na_fila.pop(nome, None)
                        r.pausa_ate = agora + PAUSA_ACOPLAR
                    else:
                        self.fase(nome, L.FALHA, motivo='acoplamento')

    def _acoplar_em_fila(self, agora):
        """Inicia o Dock de quem chegou, um por vez entre docas vizinhas."""
        for nome, chegada in sorted(self.na_fila.items(), key=lambda i: i[1]):
            r = self.m.robos[nome]
            if r.fase != L.RETORNANDO or agora < r.pausa_ate:
                continue
            ocupada = any(o.fase == L.ACOPLANDO and o.nome != nome and
                          hypot(o.doca[0] - r.doca[0], o.doca[1] - r.doca[1]) < DOCAS_VIZINHAS
                          for o in self.m.robos.values())
            if ocupada:
                if not r.aguardando_doca:
                    r.aguardando_doca = True
                    self.evento('fila_doca', robo=nome)
                continue
            del self.na_fila[nome]
            r.aguardando_doca = False
            self.exec[nome].acoplar()
            self.fase(nome, L.ACOPLANDO, espera=round(agora - chegada, 1))

    def passo(self):
        agora = self.agora()
        self.aplicar_llm()
        self._resultados(agora)
        self._acoplar_em_fila(agora)
        todos_concluidos = not self.m.pendentes()

        # Espera no ponto de verificação.
        for nome, chegada in list(self.espera.items()):
            r = self.m.robos[nome]
            if agora - chegada > ESPERA_CONFIRMACAO:
                del self.espera[nome]
                self.m.confirmacao_falhou(r.tarefa.objeto, agora, 'sem observação no ponto')
                r.tarefa = None
                self.fase(nome, L.LIVRE)

        # Prazo: quem precisa voltar volta, independentemente da LLM.
        for nome, r in self.m.robos.items():
            if r.fase in (L.BUSCANDO, L.CONFIRMANDO, L.LIVRE) and (
                    todos_concluidos or self.m.precisa_voltar(nome, agora)):
                self.exec[nome].cancelar()
                self.voltar(nome, 'todos concluídos' if todos_concluidos else 'prazo')

        # Confirmações pendentes têm prioridade sobre a busca.
        for alvo in self.m.objetos.values():
            if alvo.estado != L.LOCALIZADO:
                continue
            escolha = self.m.escolher_verificador(alvo.id, agora)
            if escolha is None:
                continue
            nome, tarefa = escolha
            r = self.m.robos[nome]
            self.log(self.m.eventos[-1])
            if r.fase == L.BUSCANDO:
                self.m.liberar_ponto(r.tarefa, False)
            r.tarefa = tarefa
            self.exec[nome].navegar(tarefa.x, tarefa.y, tarefa.yaw)   # substitui a meta atual
            self.fase(nome, L.CONFIRMANDO, objeto=alvo.id)

        # Robôs livres recebem o próximo ponto de busca.
        for nome, r in self.m.robos.items():
            if r.fase != L.LIVRE:
                continue
            tarefa = self.m.proxima_busca(nome, agora)
            if tarefa is None:
                self.voltar(nome, 'sem ponto que caiba no prazo')
                continue
            r.tarefa = tarefa
            self.exec[nome].navegar(tarefa.x, tarefa.y, tarefa.yaw)
            r.fase = L.BUSCANDO
            ponto = self.m.pontos[tarefa.ponto]
            self.evento('busca', robo=nome, ponto=ponto.indice, area=ponto.area, x=ponto.x, y=ponto.y)

        if all(r.fase in (L.ACOPLADO, L.FALHA) for r in self.m.robos.values()):
            self.encerrado = True

    def finalizar(self):
        resumo = self.m.resumo(self.agora())
        acoplados = [r.nome for r in self.m.robos.values() if r.fase == L.ACOPLADO]
        concluidos = [o.id for o in self.m.objetos.values() if o.estado == L.CONCLUIDO]
        valido = len(acoplados) == len(self.m.robos) and resumo['restante'] >= 0
        self.evento('fim', valido=valido, concluidos=concluidos, acoplados=acoplados,
                    cobertura=resumo['cobertura'], duracao=resumo['tempo'])
        return valido, concluidos, resumo


def criar_missao(cfg, alvos, estrategia):
    """Missão com distâncias pelo mapa. Compartilhada com o avaliador rápido."""
    mapa = carregar(cfg.mapa)
    geodesia = Geodesia(mapa, folga(mapa, cfg.geracao['raio_robo']))
    distancias = Distancias(geodesia)
    areas = cfg.areas()
    m = L.Missao.criar(cfg, areas, alvos, visibilidade=mapa.visivel)
    m.distancia, m.estrategia = distancias, estrategia
    distancias.preparar([(p.x, p.y) for p in m.pontos] + [r.aproximacao[:2] for r in m.robos.values()])
    return m, areas, mapa
