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

from missao import llm
from missao import logica as L
from missao import orquestrador as O
from missao.mapa import Distancias, Geodesia, carregar, folga

ESPERA_CONFIRMACAO = 10.0     # s parado no ponto de verificação aguardando a observação
DOCAS_VIZINHAS = 2.0          # m: docas mais próximas que isso acoplam uma de cada vez
PAUSA_ACOPLAR = 5.0           # s antes de nova tentativa, para a Create 3 encerrar o comportamento
TENTATIVAS_ACOPLAR = 3
ESPERA_ORQUESTRADOR = 20.0    # s sem decisão da LLM antes da regra de reserva
REVISAO_PERIODICA = 60.0      # s entre revisões do plano sem eventos


class Ciclo:
    def __init__(self, missao, executores, relogio, registro=None, pedido='', consultor=None,
                 areas=None, imprimir=True, orquestrar=None, descricoes=None, sincrono=False,
                 ao_responder=None, catalogo=None):
        self.m = missao
        self.exec = executores
        self.agora = relogio
        self.registro = registro
        self.pedido = pedido
        self.consultor = consultor          # estratégias antigas: ordem das áreas
        self.areas = areas or {}
        self.imprimir = imprimir
        # Orquestração pela LLM (estratégia llm): função(m, agora, descricoes, motivos, eventos)
        self.orquestrar = orquestrar
        self.descricoes = descricoes or {a: a for a in self.areas}
        self.sincrono = sincrono            # avaliador: consulta sem thread, com o tempo parado
        self.ao_responder = ao_responder or (lambda texto, para=None: None)
        self.catalogo = catalogo or {}
        self.motivos = []                   # eventos e comandos ainda não levados à LLM
        self.ultima_revisao = None
        self.esperando = {}                 # robo -> instante em que ficou sem tarefa
        self.quase = set()                  # áreas já anunciadas como quase concluídas
        self.voltar_ordenado = set()
        self.m.voltando = self.voltar_ordenado   # o otimizador não sugere busca a esses robôs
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
        if evento and evento['evento'] in ('localizado', 'concluido'):
            self.avisar(f'{objeto} {evento["evento"]} por {robo}')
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

    # ---------- orquestrador ----------

    @property
    def por_llm(self):
        return self.m.estrategia == 'llm' and self.orquestrar is not None

    def avisar(self, motivo):
        if self.por_llm:
            self.motivos.append(motivo)

    def comando(self, texto):
        """Comando do operador em português, a qualquer momento."""
        texto = texto.strip()
        if not texto:
            return
        self.log({'t': round(self.agora() - self.m.inicio, 2) if self.m.inicio is not None else 0.0,
                  'evento': 'comando', 'texto': texto})
        if self.m.inicio is None:
            alvos, origem = llm.interpretar_pedido(texto, self.catalogo) if self.catalogo else ([], '')
            if not alvos:
                self.responder('Não reconheci objetos do catálogo no pedido. Diga, por exemplo: encontre a mochila.', texto)
                return
            self.m.objetos = {a: L.Objeto(a, self.catalogo[a]) for a in alvos}
            self.pedido = texto
            self.evento('interpretacao', origem=origem, alvos=alvos)
            self.responder(f'Missão iniciada. Alvos: {", ".join(alvos)}.', texto)
            self.iniciar()
            return
        self.motivos.insert(0, f'comando do operador: {texto}')
        self._consultar()

    def responder(self, texto, para=None):
        """Resposta ao operador; `para` é o comando a que ela responde, se houver."""
        if texto:
            self.evento('resposta', texto=texto, para=para)
            self.ao_responder(texto, para)

    def _consultar(self):
        if not self.por_llm or not self.motivos or self.consulta is not None:
            return
        motivos, self.motivos = self.motivos[:], []
        agora = self.agora()
        self.ultima_revisao = agora
        recentes = [{k: v for k, v in e.items() if k in ('t', 'evento', 'robo', 'objeto', 'fase', 'area')}
                    for e in self.m.eventos if e['evento'] not in ('busca', 'resposta')][-6:]

        def consultar():
            try:
                self.resposta_llm = ('ok', motivos, *self.orquestrar(self.m, agora, self.descricoes,
                                                                      motivos, recentes))
            except Exception as erro:  # a missão segue com a regra de reserva
                self.resposta_llm = ('erro', motivos, str(erro), '')

        if self.sincrono:
            consultar()
            self.consulta = threading.Thread(target=lambda: None)
            self.consulta.start()
            self.consulta.join()
        else:
            self.consulta = threading.Thread(target=consultar, daemon=True)
            self.consulta.start()

    def _aplicar_orquestrador(self, agora):
        if self.consulta is None or self.consulta.is_alive():
            return
        self.consulta = None
        estado, motivos, acoes, resposta = self.resposta_llm
        if estado != 'ok':
            self.evento('llm_indisponivel', erro=str(acoes)[:120], motivos=motivos)
            return
        prefixo = 'comando do operador: '
        if motivos and all(mo.startswith(prefixo) and O.so_pergunta(mo[len(prefixo):]) for mo in motivos):
            if acoes:
                self.evento('acoes_ignoradas', motivo='pergunta do operador não muda o plano',
                            acoes=[f'{a.tipo}({a.robo})' for a in acoes])
            acoes = []
        self.evento('decisao_llm', motivos=motivos,
                    acoes=[f'{a.tipo}({a.robo}{", " + a.area if a.area else ""}'
                           f'{", " + a.objeto if a.objeto else ""})' for a in acoes])
        for acao in acoes:
            recusa = O.validar(self.m, acao, agora)
            if recusa:
                self.evento('acao_recusada', acao=acao.tipo, robo=acao.robo, motivo=recusa)
                continue
            self._executar(acao, agora)
        prefixo = 'comando do operador: '
        comandos = [mo[len(prefixo):] for mo in motivos if mo.startswith(prefixo)]
        self.responder(resposta, comandos[0] if comandos else None)

    def _executar(self, acao, agora):
        alvos = list(self.m.robos) if acao.robo == 'todos' else [acao.robo]
        for nome in alvos:
            r = self.m.robos[nome]
            if acao.tipo == 'voltar':
                self.voltar_ordenado.add(nome)
                r.area = None
                if r.fase not in (L.RETORNANDO, L.ACOPLANDO, L.ACOPLADO, L.NA_DOCA, L.FALHA):
                    self.exec[nome].cancelar()
                    self.voltar(nome, 'ordem do orquestrador')
            elif acao.tipo == 'parar':
                if r.fase in (L.BUSCANDO, L.CONFIRMANDO, L.LIVRE, L.AGUARDANDO, L.RETORNANDO):
                    self._largar_tarefa(nome)
                    self.exec[nome].cancelar()
                    r.area = None
                    self.fase(nome, L.PARADO, motivo='ordem do orquestrador')
            elif acao.tipo == 'buscar':
                self.voltar_ordenado.discard(nome)
                if r.fase in (L.ACOPLADO, L.NA_DOCA):
                    r.area = acao.area
                    r.tentativas_acoplar = 0
                    self.exec[nome].desacoplar()
                    self.fase(nome, L.SAINDO, area=acao.area)
                elif r.fase == L.SAINDO:
                    r.area = acao.area
                elif (r.fase == L.BUSCANDO and r.area and r.area != acao.area
                      and r.area in self.quase and len(self.m.restantes(r.area)) <= 2):
                    # Pedido antecipado: termina a área atual e segue direto para a próxima.
                    r.proxima_area = acao.area
                    self.evento('proxima_area', robo=nome, area=acao.area)
                else:
                    self._largar_tarefa(nome)
                    if r.fase in (L.BUSCANDO, L.CONFIRMANDO, L.RETORNANDO, L.ACOPLANDO):
                        self.exec[nome].cancelar()
                    self.na_fila.pop(nome, None)
                    r.area = acao.area
                    self.esperando.pop(nome, None)
                    self.fase(nome, L.LIVRE, area=acao.area)
            elif acao.tipo == 'confirmar':
                if r.fase in (L.ACOPLADO, L.NA_DOCA, L.SAINDO, L.ACOPLANDO):
                    self.evento('acao_recusada', acao='confirmar', robo=nome, motivo=f'{nome} está {r.fase}')
                    continue
                self._designar_confirmacao(nome, acao.objeto, agora)

    def _largar_tarefa(self, nome):
        r = self.m.robos[nome]
        if r.tarefa and r.tarefa.tipo == 'BUSCAR':
            self.m.liberar_ponto(r.tarefa, False)
        elif r.tarefa and r.tarefa.tipo == 'CONFIRMAR':
            self.espera.pop(nome, None)
            self.m.confirmacao_falhou(r.tarefa.objeto, self.agora(), f'{nome} recebeu outra ação')
        r.tarefa = None

    def _designar_confirmacao(self, nome, objeto, agora):
        alvo = self.m.objetos[objeto]
        anterior = alvo.verificador
        if anterior and anterior != nome and self.m.robos[anterior].fase == L.CONFIRMANDO:
            self._largar_tarefa(anterior)
            self.exec[anterior].cancelar()
            self.fase(anterior, L.LIVRE, motivo=f'{objeto} passou para {nome}')
        self._largar_tarefa(nome)
        x, y, yaw = self.m.pose_de_verificacao(alvo, nome)
        alvo.estado, alvo.verificador = L.EM_CONFIRMACAO, nome
        alvo.tentativas += 1
        r = self.m.robos[nome]
        r.tarefa = L.Tarefa('CONFIRMAR', x, y, yaw, objeto=objeto, inicio=agora)
        self.esperando.pop(nome, None)
        self.exec[nome].navegar(x, y, yaw)
        self.evento('verificacao', objeto=objeto, robo=nome, x=round(x, 2), y=round(y, 2))
        self.fase(nome, L.CONFIRMANDO, objeto=objeto)

    def _reserva(self, agora):
        """Regra de reserva, só quando a LLM não decide a tempo."""
        for nome, desde in list(self.esperando.items()):
            r = self.m.robos[nome]
            if r.fase != L.AGUARDANDO or agora - desde < ESPERA_ORQUESTRADOR:
                continue
            ocupadas = {o.area for o in self.m.robos.values() if o.nome != nome}
            opcoes = []
            for area in self.descricoes:
                pts = self.m.restantes(area)
                if pts:
                    perto = min(self.m.metros(r.pose, (p.x, p.y)) for p in pts)
                    opcoes.append((area in ocupadas, perto, area))
            opcoes.sort()
            escolha = next((a for _, _, a in opcoes
                            if O.validar(self.m, O.Acao('buscar', nome, a), agora) is None), None)
            del self.esperando[nome]
            if escolha is None:
                self.voltar(nome, 'regra de reserva: nenhuma área cabe no prazo')
            else:
                r.area = escolha
                self.evento('regra_reserva', robo=nome, area=escolha)
                self.fase(nome, L.LIVRE, area=escolha)
        for alvo in self.m.objetos.values():
            if alvo.estado == L.LOCALIZADO and agora - alvo.relato['t'] > ESPERA_ORQUESTRADOR:
                escolha = self.m.escolher_verificador(alvo.id, agora)
                if escolha:
                    nome, _ = escolha
                    alvo.estado, alvo.verificador = L.LOCALIZADO, None
                    alvo.tentativas -= 1
                    self.evento('regra_reserva', robo=nome, objeto=alvo.id)
                    self._designar_confirmacao(nome, alvo.id, agora)

    # ---------- ciclo ----------

    def iniciar(self):
        self.m.inicio = self.agora()
        self.evento('inicio', pedido=self.pedido, alvos=list(self.m.objetos),
                    limite=self.m.tempo['limite'], estrategia=self.m.estrategia)
        for nome, ex in self.exec.items():
            ex.desacoplar()
            self.fase(nome, L.SAINDO)
        if self.por_llm:
            # A primeira decisão sai enquanto os robôs desacoplam.
            self.avisar('início da missão: distribua os três robôs pelas áreas')
            self._consultar()
        else:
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
        if self.por_llm:
            self._aplicar_orquestrador(agora)
        else:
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
            if r.fase in (L.BUSCANDO, L.CONFIRMANDO, L.LIVRE, L.AGUARDANDO, L.PARADO) and (
                    todos_concluidos or self.m.precisa_voltar(nome, agora)):
                self.exec[nome].cancelar()
                self.esperando.pop(nome, None)
                r.area = None
                self.voltar(nome, 'todos concluídos' if todos_concluidos else 'prazo')

        if self.por_llm:
            self._passo_agentes(agora)
            if all(r.fase in (L.ACOPLADO, L.FALHA) for r in self.m.robos.values()):
                self.encerrado = True
            return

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

    def _passo_agentes(self, agora):
        """Agentes dos robôs seguem a área designada; o orquestrador decide o resto."""
        for nome, r in self.m.robos.items():
            if r.fase != L.LIVRE:
                continue
            tarefa = self.m.proxima_na_area(nome, agora) if r.area else None
            if tarefa is None and r.proxima_area:
                self.evento('area_seguinte', robo=nome, de=r.area, para=r.proxima_area)
                r.area, r.proxima_area = r.proxima_area, None
                tarefa = self.m.proxima_na_area(nome, agora)
            if tarefa is None:
                if r.area:
                    self.avisar(f'{nome} terminou a área {r.area}')
                else:
                    self.avisar(f'{nome} está sem tarefa')
                r.area = None
                self.esperando[nome] = agora
                self.fase(nome, L.AGUARDANDO)
                continue
            r.tarefa = tarefa
            self.exec[nome].navegar(tarefa.x, tarefa.y, tarefa.yaw)
            r.fase = L.BUSCANDO
            ponto = self.m.pontos[tarefa.ponto]
            self.evento('busca', robo=nome, ponto=ponto.indice, area=ponto.area, x=ponto.x, y=ponto.y)
            if len(self.m.restantes(r.area)) <= 2 and r.area not in self.quase:
                # Pede o próximo destino antes de a área acabar, para o robô não ficar parado.
                self.quase.add(r.area)
                self.avisar(f'{nome} está terminando a área {r.area}')
        if self.ultima_revisao is not None and agora - self.ultima_revisao > REVISAO_PERIODICA:
            self.avisar('revisão periódica do plano')
        self._reserva(agora)
        self._consultar()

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
