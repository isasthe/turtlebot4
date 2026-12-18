"""Ciclo de decisão da missão, independente do ROS.

O coordenador ROS e o avaliador rápido usam esta mesma classe. Ela recebe um
relógio, um executor por robô e uma função opcional de consulta à LLM.

Contrato do executor (um por robô):
    desacoplar(), acoplar(), navegar(x, y, yaw), cancelar()
    colher() -> None ou (ordem, tipo, sucesso, status), uma vez por ação terminada
"""

import json
import threading
from math import atan2, cos, degrees, hypot, radians, sin
from time import monotonic

from missao import llm
from missao import logica as L
from missao import orquestrador as O
from missao import ordem as OD
from missao.ordem import TODOS
from missao.mapa import Distancias, Geodesia, alcancaveis_das_docas, carregar, folga, ponto_invalido

ESPERA_CONFIRMACAO = 14.0     # s no ponto de verificação aguardando a observação (10 até 10/12; agora com a varredura)
# No ponto de verificação, o robô olha de frente e depois vira para os dois lados (graus, a partir do instante de chegada).
# 10/12: o robot1 chegou a 1,6 m do urso e não o viu (obstrução ou orientação); girando, cobre ~100°.
VARREDURA = ((4.0, 35.0), (8.0, -35.0), (12.0, 0.0))
# Pista (C6, 16/12): objeto visto num quadro só. Quem busca vira para ela, olha parado e retoma o ponto.
OLHAR_PARADO = 2.0            # s de frente para a pista depois do giro: ~10 quadros a 5 Hz
OLHAR_MAXIMO = 8.0            # s desde a pista, mesmo sem o resultado do giro
PISTA_REPETIDA = 0.7          # m: pista perto de uma que o MESMO robô já olhou não o para de novo
PAUSA_ACOPLAR = 5.0           # s antes de nova tentativa, para a Create 3 encerrar o comportamento
PAUSA_ACOPLAR_RECUSADO = 15.0 # s quando a Create 3 recusou o Dock por já haver um em andamento
APROXIMACAO_MAXIMA = 0.75     # m: o Dock só começa a até isso da aproximação (o amcl_pose atrasa ~0,25 m)
TENTATIVAS_ACOPLAR = 3
ESPERA_ORQUESTRADOR = 25.0    # s sem decisão da LLM antes da regra de reserva (20 até 10/12: a 1ª decisão no lab levou 25 s)
TEMPO_EXTRA_ORDEM = 30.0      # s somados a 2x a estimativa para dar a ordem por expirada
CHEGADA_MAXIMA = 1.0          # m: sucesso do Nav2 com o robô mais longe que isso do destino é falso
CHEGADAS_FALSAS = 3           # quantas vezes reenviar a meta antes de aceitar o resultado
# E20 (15/12): falha de navegação que aponta para o robô, não para o destino. Recusa do Nav2, ou meta
# abortada depois de PARADO_SEGUNDOS com o robô a menos de PARADO_METROS de onde começou (travado, como o
# robot1 em 14/12: ~20 cm em 6 min). Desistência rápida (planejador sem caminho, ~0,1 s, isolada nos
# registros) e falha depois de andar seguem sendo do destino. FALHAS_DO_ROBO_FORA seguidas: sai da rodada.
FALHAS_DO_ROBO_FORA = 2
# Robô cujos dados (odom, ~20 Hz) param de chegar ao PC: fora da rodada, sem segurar ponto, porta nem doca.
# 17/12: o robot1 congelou no fim do corredor (TF "too old", pose parada por 800 s), ficou em RETORNANDO
# com a vez da doca, e robot2 e robot3 esperaram 177 s e 151 s até o PRAZO_ACOPLAR liberar a fila.
SEM_DADOS_S = 15.0
ESPERA_CAMERA = 30.0          # s, fora da doca, esperando o 1º quadro antes do 1º ponto (18/12: chegou em ~14 s)
PARADO_SEGUNDOS = 10.0
PARADO_METROS = 0.3
# Resultado das ações Undock e Dock da Create 3: em 10/12 a resposta se perdeu 4 vezes (o robô já tinha
# saído ou acoplado e o coordenador seguia esperando: 40 s na saída, 143 s no acoplamento). O
# /robotN/dock_status decide antes; os prazos abaixo só valem se nem ele chegar.
PRAZO_DESACOPLAR = 40.0       # s sem resposta do undock nem dock_status: segue como fora da doca
SAIDA_PROVADA = 0.3           # m da doca pela pose: sem dock_status, só isso prova a saída no prazo
PRAZO_SAIR = 30.0             # s para se afastar das docas (15:41 de 11/12: ~10 s); depois a fila anda
PRAZO_ACOPLAR = 90.0         # s acoplando sem resposta nem dock_status: conta como falha e tenta de novo
SAIDA = 1.2                   # m: com docas coladas, o robô se afasta isso da doca antes de buscar
# Porta de um robô por vez (corredor.porta no YAML): quem vai atravessar pede a vez a PORTA_PERTO
# da porta; quem passou a libera ao se afastar PORTA_LIVRE. No laboratório a porta tem ~0,70 m.
PORTA_PERTO = 1.5
PORTA_LIVRE = 1.0
PORTA_MAX = 60.0      # s: quem segura a porta mais que isso (preso nela) a perde para o próximo
ESPERA_LONGE = 3.0            # m do ponto de espera da doca: falha de navegação mais longe que isso tenta de novo
RETORNO_LONGE = 1.5           # m da pose de aproximação além dos quais o Dock não deve começar
REVISAO_PERIODICA = 60.0      # s entre revisões do plano sem eventos


def _descrever(acao):
    alvo = acao.area or acao.objeto
    return {'buscar': f'{acao.robo} busca em {alvo}', 'planejar': f'{acao.robo} recebe nova rota',
            'confirmar': f'{acao.robo} confirma {alvo}', 'voltar': f'{acao.robo} volta à doca',
            'parar': f'{acao.robo} para'}.get(acao.tipo, f'{acao.tipo}({acao.robo})')


def resposta_das_acoes(feitas, recusadas, plano=False):
    """Resposta ao operador montada das ações validadas (LL7, LL8): o que foi feito, o que não foi e por quê."""
    partes = []
    if recusadas and not feitas:
        partes.append('Não fiz: ' + '; '.join(f'{_descrever(a)} ({motivo})' for a, motivo in recusadas))
    else:
        if feitas:
            partes.append('Feito: ' + '; '.join(_descrever(a) for a in feitas))
        if recusadas:
            partes.append('Não fiz: ' + '; '.join(f'{_descrever(a)} ({motivo})' for a, motivo in recusadas))
    if not partes:
        partes.append('Não mudei nada: os robôs seguem o plano' if plano else 'Não entendi a ordem; nada mudou')
    return '. '.join(partes) + '.'


def _estourou(erro):
    """Tempo da LLM estourado: no meio da resposta (TimeoutError) ou na conexão (URLError com reason)."""
    return isinstance(erro, TimeoutError) or isinstance(getattr(erro, 'reason', None), TimeoutError)


class Ciclo:
    def __init__(self, missao, executores, relogio, registro=None, pedido='', consultor=None,
                 areas=None, imprimir=True, orquestrar=None, descricoes=None, sincrono=False,
                 ao_responder=None, catalogo=None, atraso_simulado=0.0, config=None, classificar=None):
        self.m = missao
        self.config = config            # caminho do YAML, só para o registro (o painel acha o mapa por ele)
        self.exec = executores
        self.agora = relogio
        self.registro = registro
        self.pedido = pedido
        self.consultor = consultor          # estratégias antigas: ordem das áreas
        self.areas = areas or {}
        self.imprimir = imprimir
        # Orquestração pela LLM (estratégia llm): função(m, agora, descricoes, motivos, eventos)
        self.orquestrar = orquestrar
        # Comando que as regras não resolvem (ADR-002): função(texto) -> dict de ordem.classificar, feita pela LLM.
        # None (sem LLM, testes antigos): a frase vai ao orquestrador, como antes de 15/12.
        self.classificar = classificar
        self.classificando = []             # comandos à espera da LLM, na ordem em que chegaram
        self.descricoes = descricoes or {a: a for a in self.areas}
        self.sincrono = sincrono            # avaliador: consulta sem thread, com o tempo parado
        self.atraso_simulado = atraso_simulado
        self.pronto_em = 0.0
        self.ao_responder = ao_responder or (lambda texto, para=None: None)
        self.catalogo = catalogo or {}
        self.cores = {}                     # objeto -> cor pedida; vai aos nós da câmera por /missao/estado
        self._atualizar_cores(pedido)
        self.motivos = []                   # eventos e comandos ainda não levados à LLM
        self.ultima_revisao = None
        self.esperando = {}                 # robo -> instante em que ficou sem tarefa
        self.varredura = {}                 # robo -> passos da varredura já feitos no ponto de verificação
        self.olhando = {}                   # robo -> pista que ele olha: objeto, tarefa suspensa, inicio, virou
        self.pistas_olhadas = {}            # robo -> [(x, y)] das pistas que ele já olhou
        self.desde = {}                     # robo -> instante em que entrou na fase atual
        self.incoerente = {}                # robo -> séries de chegadas falsas esgotadas seguidas
        self.falhas_do_robo = {}            # robo -> falhas de navegação seguidas que apontam para ele (E20)
        self.partida = {}                   # robo -> (tarefa, pose, hora) em que a tarefa atual começou (E20)
        self.avisou_sem_ponto = set()       # já avisados de "sem pontos"; de novo só depois de receber um ponto
        self.sem_ponto = set()              # parados por falta de ponto: voltam à busca quando houver (nova volta)
        self.esperando_camera = {}          # robô -> instante em que, livre, começou a esperar o 1º quadro
        self.quase = set()                  # áreas já anunciadas como quase concluídas
        self.voltar_ordenado = set()
        self.m.voltando = self.voltar_ordenado   # o otimizador não sugere busca a esses robôs
        self.espera = {}
        self.na_fila = {}             # robo -> instante a partir do qual pode acoplar
        self.fila_saida = []          # docas coladas: robôs que esperam a vez de desacoplar
        self.porta_dono = None        # robô que atravessa a porta agora
        self.porta_desde = 0.0
        self.porta_fila = {}          # robo -> tarefa suspensa à espera da porta, em ordem de chegada
        self.consulta = None
        self.resposta_llm = None
        self.latencia_llm = 0.0
        self.encerrado = False
        self._gravados = 0

    # ---------- registro ----------

    def log(self, _evento=None):
        """Grava e mostra todos os eventos da missão ainda não gravados.

        Eventos criados dentro de logica.py (reavaliacao, verificacao) também entram,
        pois todos passam por Missao.registrar.
        """
        novos = self.m.eventos[self._gravados:]
        self._gravados = len(self.m.eventos)
        for evento in novos:
            if self.registro is not None:
                self.registro.write(json.dumps(evento, ensure_ascii=False) + '\n')
            if self.imprimir:
                dados = ' '.join(f'{k}={v}' for k, v in evento.items() if k not in ('t', 'evento'))
                print(f'{evento["t"]:7.1f}s {evento["evento"].upper()} {dados}', flush=True)
        if novos and self.registro is not None:
            self.registro.flush()

    def evento(self, tipo, **dados):
        self.log(self.m.registrar(self.agora(), tipo, **dados))

    def fase(self, robo, fase, **dados):
        r = self.m.robos[robo]
        if r.fase != fase or robo not in self.desde:
            self.desde[robo] = self.agora()
        r.fase = fase
        self.sem_ponto.discard(robo)
        self.evento('fase', robo=robo, fase=fase, pose=[round(v, 2) for v in r.pose[:2]], **dados)

    # ---------- entradas ----------

    def observacao(self, robo, objeto, x, y, distancia=None, cor=None):
        if self.m.inicio is None or self.encerrado or robo not in self.m.robos:
            return
        objeto = self.m.instancia(objeto, x, y)
        if cor:
            self.m.cores_vistas[objeto] = cor
        evento = self.m.observar(robo, objeto, x, y, self.agora(), distancia)
        if evento and cor and evento['evento'] in ('localizado', 'concluido', 'avistado'):
            evento['cor'] = cor
        self.log(evento)
        if evento and evento['evento'] in ('localizado', 'concluido'):
            self.avisar(f'{objeto} {evento["evento"]} por {robo}{self._cor_vista(objeto)}')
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

    def pista(self, robo, objeto, x, y):
        """Objeto visto num quadro só (a observação pede 3 seguidos): quem busca vira para ele e olha.
        16/12: o cubo apareceu a 1,6 m, com 0,15, e o robot1 seguiu para o próximo ponto (C6).
        A repetição vale por robô (18/12): em 17/12 o robot1 olhou o cubo atrás de uma cadeira e não viu; a vista
        nítida do robot3, a 0,67 m dali, foi descartada porque a lista era da frota."""
        if self.m.inicio is None or self.encerrado or robo not in self.m.robos:
            return
        objeto = self.m.instancia(objeto, x, y)
        r, alvo = self.m.robos[robo], self.m.objetos.get(objeto)
        if (alvo is None or alvo.estado != L.NAO_ENCONTRADO or r.fase != L.BUSCANDO or r.tarefa is None
                or robo in self.olhando or robo in self.porta_fila
                or any(hypot(x - px, y - py) < PISTA_REPETIDA for px, py in self.pistas_olhadas.get(robo, ()))):
            return
        self.pistas_olhadas.setdefault(robo, []).append((x, y))
        self.olhando[robo] = {'objeto': objeto, 'tarefa': r.tarefa, 'inicio': self.agora(), 'virou': None}
        self.exec[robo].navegar(r.pose[0], r.pose[1], degrees(atan2(y - r.pose[1], x - r.pose[0])))
        self.evento('olhar_pista', robo=robo, objeto=objeto, x=round(x, 2), y=round(y, 2))

    def _olhar(self, agora):
        """Encerra a olhada para a pista (achado, tempo parado cumprido ou prazo) e retoma o ponto de busca."""
        for nome, o in list(self.olhando.items()):
            r = self.m.robos[nome]
            if r.fase != L.BUSCANDO or r.tarefa is not o['tarefa']:
                del self.olhando[nome]          # outra ação tomou o robô (ordem, volta, confirmação)
                continue
            achado = self.m.objetos[o['objeto']].estado != L.NAO_ENCONTRADO
            parado = o['virou'] is not None and agora - o['virou'] >= OLHAR_PARADO
            if not (achado or parado or agora - o['inicio'] > OLHAR_MAXIMO):
                continue
            del self.olhando[nome]
            t = r.tarefa
            self.partida[nome] = (t, r.pose, agora)     # E20: o tempo olhando não conta como robô travado
            self.exec[nome].navegar(t.x, t.y, t.yaw)
            self.evento('pista_olhada', robo=nome, objeto=o['objeto'], achado=achado,
                        segundos=round(agora - o['inicio'], 1))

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
        return self.m.estrategia in ('llm', 'plano') and self.orquestrar is not None

    def avisar(self, motivo):
        if self.por_llm:
            self.motivos.append(motivo)

    def _atualizar_cores(self, texto):
        """Cor pedida por objeto (o cubo não tem cor única). Objeto citado sem cor limpa a anterior;
        objeto não citado a mantém, para uma frase como "vá para a doca" não apagar nada."""
        if not texto:
            return
        from missao.detectores import cores_no_pedido   # só aqui: importar o ciclo não exige OpenCV
        self.cores.update({o: c for o, c in cores_no_pedido(texto, self.catalogo).items() if o != 'cubo'})

    def comando(self, texto):
        """Comando do operador em português, a qualquer momento."""
        texto = texto.strip()
        if not texto:
            return
        self.evento('comando', texto=texto)
        self._atualizar_cores(texto)
        robos = list(self.m.robos)
        catalogo = self.catalogo or self.m.catalogo
        # Antes de tudo (11/12): deixar de buscar não é parar ("parem de procurar o urso"), e objeto fora do
        # catálogo é recusado pelo código, sem passar pela LLM ("busque o cachorrinho").
        fora = OD.fora_do_catalogo(texto, catalogo, self.m.lugares)
        recusa = (f'Não consigo detectar {", ".join(fora)}: só busco {", ".join(catalogo)}.' if fora else '')
        if self.m.inicio is not None:
            remocao = OD.interpretar_remocao(texto, catalogo)
            if remocao:
                resposta = ' '.join(filter(None, [recusa, self._remover(remocao)]))
                return self._responder_comando(texto, 'remover', list(remocao.objetos) + list(remocao.so), resposta)
            if fora and not OD._ids(texto, catalogo):
                return self._responder_comando(texto, 'fora_do_escopo', [], recusa)
        ordem = OD.interpretar(texto, robos, self.m.lugares, catalogo)
        if ordem and ordem.tipo == 'ir' and ordem.destino is None and self.classificar and self.m.inicio is not None:
            ordem = None        # "robot1, vá para o lab": a regra viu "ir", não o destino; a LLM resolve (15/12)
        if (ordem is None or ordem.tipo == 'ir') and self.m.inicio is not None:
            inexistente = OD.lugar_inexistente(texto, self.m.lugares, catalogo)
            if inexistente:     # 18/12: o código responde, sem esperar a LLM
                conhecidos = ', '.join(self.m.lugares) or 'nenhum cadastrado'
                return self._responder_comando(texto, 'ir', [], f'Não há lugar chamado "{inexistente}". '
                                               f'Lugares conhecidos: {conhecidos}; ou diga x=<m> y=<m>.')
        pergunta = OD.interpretar_pergunta(texto, robos)
        if ordem:
            # Sem LLM: a ordem não espera o modelo. A pergunta junto ("onde está? vá para a doca")
            # é respondida antes, com o estado de antes da ordem.
            antes = self.estado_texto(pergunta.robos) + ' ' if pergunta else ''
            resposta = self._ordem(ordem)
            self._responder_comando(texto, ordem.tipo, [], antes + resposta)
            if self.m.inicio is not None:
                # A LLM fica sabendo para replanejar os outros robôs, sem desfazer a ordem.
                self.avisar(f'{OD.EXECUTADO}{texto} → {resposta}')
            return
        if pergunta:   # pergunta de estado: o código sabe
            return self._responder_comando(texto, 'pergunta', [], self.estado_texto(pergunta.robos))
        if self.m.inicio is not None:
            pedido = OD.interpretar_pedido(texto, list(self.m.robos), self.m.lugares,
                                           self.catalogo or self.m.catalogo)
            if pedido:
                resposta = ' '.join(filter(None, [recusa, self._pedido_novo(pedido)]))
                return self._responder_comando(texto, 'trocar' if pedido.substituir else 'adicionar',
                                               list(pedido.objetos), resposta)
        if self.m.inicio is None:
            alvos, origem = llm.interpretar_pedido(texto, self.catalogo) if self.catalogo else ([], '')
            alvos = llm.com_repetidos(alvos, texto, self.catalogo)
            if not alvos:
                exemplo = next(iter(self.catalogo or {'mochila': ''}))
                return self._responder_comando(texto, 'fora_do_escopo' if fora else 'falha', [], recusa or
                                               f'Não reconheci objetos do catálogo no pedido. Diga, por exemplo: encontre a {exemplo}.')
            self.m.objetos = {a: L.Objeto(a, self.catalogo[L.base(a)]) for a in alvos}
            self.pedido = texto
            self.evento('interpretacao', origem=origem, alvos=alvos)
            self._responder_comando(texto, 'adicionar', alvos,
                                    ' '.join(filter(None, [f'Missão iniciada. Alvos: {", ".join(alvos)}.', recusa])),
                                    origem='llm' if origem == 'llm' else 'codigo')
            self.iniciar()
            return
        if self.classificar:
            return self._classificar(texto)
        if not self.por_llm:   # E19: sem classificador nem orquestrador (lab-sim, `corredor`), a frase ficava sem resposta
            return self._responder_comando(texto, 'nao_entendi', [], 'Não entendi. Tente, por exemplo: "esqueça o cubo", '
                                           '"robot2, vá até a junção", "onde está o robot1?" ou "volte para a doca".')
        self.motivos.insert(0, f'comando do operador: {texto}')
        self._consultar()

    # ---------- comando classificado pela LLM (ADR-002) ----------

    def _classificar(self, texto):
        """A LLM classifica numa thread (até ~3 s no PC do lab); o código executa no próximo passo."""
        item = {'texto': texto, 'saida': None, 'inicio': monotonic(), 'thread': None}

        def rodar():
            try:
                item['saida'] = self.classificar(texto)
            except Exception as erro:  # a frase segue para o orquestrador
                item['saida'] = erro

        self.classificando.append(item)
        if self.sincrono:
            rodar()
            self._aplicar_classificacoes()
        else:
            item['thread'] = threading.Thread(target=rodar, daemon=True)
            item['thread'].start()

    def _aplicar_classificacoes(self):
        while self.classificando and not (self.classificando[0]['thread'] and self.classificando[0]['thread'].is_alive()):
            item = self.classificando.pop(0)
            self._executar_classificado(item['texto'], item['saida'], monotonic() - item['inicio'])

    def _executar_classificado(self, texto, cmd, segundos):
        """Executa a intenção com o código de sempre (remover, pedido, ordem, estado). Erro da LLM ou `outro`
        (pista, pedido de estratégia): o orquestrador decide, como antes. LLM que estourou o tempo: responde na hora,
        porque o orquestrador também usa a LLM (17/12: "Não mudei nada" 31 s depois da frase)."""
        if _estourou(cmd):
            self.evento('comando_classificado', texto=texto, segundos=round(segundos, 2), intencao=None,
                        erro=str(cmd)[:120])
            return self._responder_comando(texto, 'nao_entendi', [], f'A LLM não respondeu em {segundos:.0f} s e nada '
                                           'mudou. Repita a frase, ou use uma ordem direta, como "robot1, vá até a junção".')
        if isinstance(cmd, Exception) or cmd.get('intencao') not in OD.INTENCOES or cmd['intencao'] == 'outro':
            self.evento('comando_classificado', texto=texto, segundos=round(segundos, 2),
                        intencao='outro' if isinstance(cmd, dict) else None,
                        erro=str(cmd)[:120] if isinstance(cmd, Exception) else None)
            self.motivos.insert(0, f'comando do operador: {texto}')
            self._consultar()
            return
        self.evento('comando_classificado', texto=texto, segundos=round(segundos, 2), **cmd)
        i, robos = cmd['intencao'], tuple(cmd['robos'])
        if i == 'remover':
            resposta = self._remover(OD.Remocao(tuple(cmd['objetos']), tuple(cmd['manter'])))
        elif i in ('adicionar', 'trocar'):
            resposta = (self._pedido_novo(OD.Pedido(tuple(cmd['objetos']), cmd['sai'] or None)) if cmd['objetos']
                        else 'Não reconheci objetos do catálogo no comando.')
        elif i == 'ir':
            destino = ('lugar', cmd['lugar']) if cmd['lugar'] else None
            quantidade = None if robos else (OD._quantidade(OD.normalizar(texto)) or TODOS)
            resposta = self._ordem(OD.Ordem('ir', robos, destino, quantidade))
        elif i in ('parar', 'doca', 'cancelar'):
            resposta = self._ordem(OD.Ordem(i, robos))
        elif i == 'pergunta':
            resposta = self.estado_texto(robos)
        else:   # fora_do_escopo
            resposta = (f'Não consigo detectar {cmd["desconhecido"] or "isso"}: '
                        f'só busco {", ".join(self.catalogo or self.m.catalogo)}.')
        self._responder_comando(texto, i, list(cmd['objetos']) + list(cmd['manter']), resposta, origem='llm')
        if i in ('ir', 'parar', 'doca', 'cancelar'):
            self.avisar(f'{OD.EXECUTADO}{texto} → {resposta}')   # a LLM replaneja os outros, sem desfazer a ordem

    def _responder_comando(self, texto, intencao, objetos, resposta, origem='codigo'):
        """Responde e registra como o comando foi entendido (LL12 da spec pós-apresentação)."""
        self.evento('comando_interpretado', texto=texto, intencao=intencao, objetos=objetos, origem=origem,
                    resposta=resposta)
        self.responder(resposta, texto)

    def _remover(self, rem):
        """Tira objetos da busca sem parar ninguém (E14). Concluído fica concluído; quem confirmava um objeto
        removido volta a buscar os outros. "Só X": os outros objetos não concluídos saem. Devolve a resposta."""
        m, agora = self.m, self.agora()
        saem = list(rem.objetos) + [o for o in m.objetos if rem.so and o not in rem.so and o not in rem.objetos]
        removidos, partes = [], []
        for o in saem:
            alvo = m.objetos.get(o)
            if alvo is None:
                partes.append(f'{o} não estava na busca')
                continue
            if alvo.estado == L.CONCLUIDO:
                partes.append(f'{o} já foi encontrado e confirmado; continua concluído')
                continue
            for nome, r in m.robos.items():
                if r.tarefa and r.tarefa.tipo == 'CONFIRMAR' and r.tarefa.objeto == o:
                    self._largar_para_ordem(nome, agora)
                    self.fase(nome, L.LIVRE, motivo=f'{o} saiu da busca')
            if alvo.relato:
                x, y = alvo.relato['x'], alvo.relato['y']
                m.avistamentos[o] = {'robo': alvo.relato['robo'], 'x': x, 'y': y, 't': alvo.relato['t'],
                                     'lugar': m.lugar_proximo(x, y), 'distancia': alvo.relato.get('distancia')}
            del m.objetos[o]
            self.evento('alvo_removido', objeto=o, estado=alvo.estado)
            removidos.append(o)
        if removidos:
            partes.insert(0, f'Removido da busca: {", ".join(removidos)}')
            self.avisar(f'operador removeu da busca: {", ".join(removidos)}')
        novos = [o for o in rem.so if o not in m.objetos]
        if novos:
            partes.append(self._pedido_novo(OD.Pedido(tuple(novos))).rstrip('.'))
        seguem = [o for o, a in m.objetos.items() if a.estado != L.CONCLUIDO]
        partes.append(f'seguem na busca: {", ".join(seguem)}' if seguem else 'nenhum objeto por buscar')
        self.log()
        return '; '.join(partes) + '.'

    # ---------- pedido novo durante a missão ----------

    def _pedido_novo(self, p):
        """Acrescenta objetos à missão sem reiniciá-la. Devolve a resposta ao operador."""
        m, agora = self.m, self.agora()
        respostas, aceitos = [], []
        novos = [o for o in p.objetos if o not in m.objetos]
        for o in p.objetos:
            if o in m.objetos:                                                      # Q2
                respostas.append(f'{o} já está na missão ({m.objetos[o].estado})')
        sai = p.substituir
        if sai and not m.substituivel(sai):                                         # Q4
            motivo = (f'{sai} não está na missão' if sai not in m.objetos
                      else f'{sai} já está {m.objetos[sai].estado}; só troco objeto ainda não encontrado')
            return self._recusar_pedido(novos or list(p.objetos), motivo)
        vagas = max(0, L.MAX_OBJETOS - len(m.objetos) + (1 if sai else 0))
        aceitos, sem_vaga = novos[:vagas], novos[vagas:]
        if sem_vaga:                                                                # Q3
            trocaveis = [o.id for o in m.objetos.values() if o.estado == L.NAO_ENCONTRADO]
            motivo = (f'a missão já tem {L.MAX_OBJETOS} objetos; para incluir {", ".join(sem_vaga)}, diga qual '
                      f'troco: {", ".join(trocaveis) or "nenhum pode ser trocado, todos já foram localizados"}')
            respostas.append(self._recusar_pedido(sem_vaga, motivo))
        # Q9: um objeto sem avistamento precisa de robô elegível a quem o prazo permita buscar.
        busca = [o for o in aceitos if o not in m.avistamentos]
        pares = self._robos_para_busca(p, agora) if busca else []
        if busca and not pares:
            respostas.append(self._recusar_pedido(busca, 'nenhum robô elegível consegue buscar dentro do prazo'))
            aceitos = [o for o in aceitos if o not in busca]
        if not aceitos:
            return '; '.join(respostas) + '.'
        if sai:
            m.substituir(sai, agora)
            respostas.append(f'{sai} saiu da missão')
        for objeto in aceitos:
            visto = m.avistamentos.get(objeto)
            m.acrescentar(objeto, agora)
            if visto:                                                               # Q6
                onde = f' perto de {visto["lugar"]}' if visto['lugar'] else ''
                respostas.append(f'{objeto} entrou como localizado (avistado por {visto["robo"]}{onde}); '
                                 'outro robô vai confirmar')
            else:
                respostas.append(f'{objeto} entrou na busca')
        self.log()
        if busca and pares:                                                         # Q7, Q8
            for nome, area in pares:
                r = m.robos[nome]
                antigo = ([r.area] if r.area else []) + list(r.fila)
                r.foco = 'forte'
                self._seguir_rota(nome, [area] + [a for a in antigo if a != area and m.restantes(a)], 'pedido')
            self.evento('busca_redirecionada', objetos=busca, robos=[n for n, _ in pares],
                        areas=[a for _, a in pares], lugar=p.lugar)
            respostas.append('redirecionados: ' + ', '.join(f'{n} → {a}' for n, a in pares))
        self.avisar(f'pedido acrescentado: {", ".join(aceitos)}')
        return '; '.join(respostas) + '.'

    def _recusar_pedido(self, objetos, motivo):
        for objeto in objetos:
            self.evento('pedido_recusado', objeto=objeto, motivo=motivo)
        return motivo[0].upper() + motivo[1:]

    def _robos_para_busca(self, p, agora):
        """[(robô, área)] para buscar o objeto novo: N robôs elegíveis de menor custo (N dito pelo
        operador, senão 1), cada um indo à área com pontos sem visita que alcança mais cedo ou,
        com pista de lugar, à área mais perto dele. Quem não é escolhido não muda de tarefa."""
        m = self.m
        restantes = {a: [q for q in m.pontos if q.area == a and not q.visitado] for a in
                     dict.fromkeys(q.area for q in m.pontos)}
        restantes = {a: pts for a, pts in restantes.items() if pts}
        nomes = p.robos or list(m.robos)
        custos = {}                 # (robô, área) -> segundos até o ponto mais próximo da área
        for nome in nomes:
            r = m.robos[nome]
            if r.fase not in L.ELEGIVEIS_REDIRECIONAR:
                continue
            for area, pts in restantes.items():
                ponto = min(pts, key=lambda q: m.estimar(r.pose, (q.x, q.y)))
                if m.cabe(nome, (ponto.x, ponto.y), agora):
                    custos[nome, area] = m.estimar(r.pose, (ponto.x, ponto.y))
        validos = sorted({nome for nome, _ in custos})
        if not validos:
            return []
        quantos = len(validos) if (p.quantidade or 1) >= TODOS else (p.quantidade or 1)
        usadas, pares = set(), []
        if p.lugar:
            xy = m.lugares[p.lugar]['pose'][:2]
            ordem_areas = sorted(restantes, key=lambda a: min(m.metros(xy, (q.x, q.y)) for q in restantes[a]))
            escolhidos = sorted(validos, key=lambda n: m.estimar(m.robos[n].pose, xy))[:quantos]
            for nome in escolhidos:
                opcoes = [a for a in ordem_areas if (nome, a) in custos]
                area = next((a for a in opcoes if a not in usadas), opcoes[0])
                usadas.add(area)
                pares.append((nome, area))
        else:
            melhor = {n: min(c for (nn, _), c in custos.items() if nn == n) for n in validos}
            for nome in sorted(validos, key=melhor.get)[:quantos]:
                opcoes = sorted((c, a) for (n, a), c in custos.items() if n == nome)
                area = next((a for _, a in opcoes if a not in usadas), opcoes[0][1])
                usadas.add(area)
                pares.append((nome, area))
        return pares

    # ---------- ordens do operador (sem LLM) ----------

    def _ordem(self, ordem):
        """Executa uma ordem de movimento do operador. Devolve a resposta a ele."""
        agora = self.agora()
        if self.m.inicio is None:
            return 'A missão ainda não começou: dê primeiro o pedido de busca.'
        if ordem.tipo == 'doca':
            return self._ordem_doca(ordem.robos or list(self.m.robos), agora)
        if ordem.tipo == 'parar':
            return self._ordem_parar(ordem.robos or list(self.m.robos), agora)
        if ordem.tipo == 'cancelar':
            alvos = [n for n in (ordem.robos or self.m.robos) if self.m.robos[n].fase == L.EM_ORDEM]
            if not alvos:
                return 'Nenhum robô está cumprindo ordem.'
            for nome in alvos:
                self._retomar(nome, 'cancelada')
                self.exec[nome].cancelar()
            return f'Ordem cancelada; voltaram à operação: {", ".join(alvos)}.'
        destino = self._destino_da_ordem(ordem.destino)
        if isinstance(destino, str):
            for nome in ordem.robos or [None]:
                self.evento('ordem_recebida', robo=nome, destino=None)
                self.evento('ordem_recusada', robo=nome, destino=None, motivo=destino)
            return destino
        robos, aviso = ordem.robos, ''
        if not robos:                 # por quantidade: os de menor custo de ida (O14)
            robos = self.m.escolher_robos(ordem.quantidade, destino[:2], agora)
            if not robos:
                motivo = 'nenhum robô disponível cabe no prazo (quem confirma ou cumpre ordem não é movido)'
                self.evento('ordem_recebida', robo=None, destino=destino[3])
                self.evento('ordem_recusada', robo=None, destino=destino[3], motivo=motivo)
                return motivo
            if ordem.quantidade != TODOS and len(robos) < ordem.quantidade:
                aviso = f' (pediu {ordem.quantidade}, só {len(robos)} disponível)'
        respostas = []
        for nome in robos:
            motivo = self._aceitar_ordem(nome, destino, agora)
            respostas.append(f'{nome}: {motivo}' if motivo else f'{nome} vai para {destino[3]}')
        return '; '.join(respostas) + aviso + '.'

    def _ordem_doca(self, nomes, agora):
        """O operador manda robôs à doca, em qualquer fase de trabalho. Quem confirmava devolve o
        objeto sem penalidade; a LLM não pode mandá-los de volta à busca (validar)."""
        respostas = []
        for nome in nomes:
            r = self.m.robos[nome]
            self.evento('ordem_recebida', robo=nome, destino='doca')
            if r.fase in (L.RETORNANDO, L.ACOPLANDO):
                self.m.doca_por_operador.add(nome)
                respostas.append(f'{nome} já está voltando à doca')
            elif r.fase in (L.ACOPLADO, L.NA_DOCA):
                respostas.append(f'{nome} já está na doca')
            elif r.fase == L.FALHA:
                self.evento('ordem_recusada', robo=nome, destino='doca', motivo='em falha')
                respostas.append(f'{nome} está em falha e não consegue voltar sozinho')
            else:
                self._largar_para_ordem(nome, agora)
                r.suspenso, r.ordem, r.area, r.fila, r.retido = None, None, None, [], False
                self.voltar_ordenado.add(nome)
                self.m.doca_por_operador.add(nome)
                self.evento('ordem_aceita', robo=nome, destino='doca')
                if r.fase == L.SAINDO:
                    respostas.append(f'{nome} termina de sair da doca e volta em seguida')
                else:
                    self.voltar(nome, 'ordem do operador')
                    respostas.append(f'{nome} voltando à doca, ~{round(self.m.custo_retorno(nome))} s')
        return '; '.join(respostas) + '.'

    def _ordem_parar(self, nomes, agora):
        respostas = []
        for nome in nomes:
            r = self.m.robos[nome]
            self.evento('ordem_recebida', robo=nome, destino='parar')
            if r.fase in (L.BUSCANDO, L.CONFIRMANDO, L.LIVRE, L.AGUARDANDO, L.EM_ORDEM, L.RETORNANDO, L.PARADO):
                self._largar_para_ordem(nome, agora)
                r.suspenso, r.ordem, r.area, r.fila, r.retido = None, None, None, [], True
                self.m.doca_por_operador.discard(nome)
                self.fase(nome, L.PARADO, motivo='ordem do operador')
                self.evento('ordem_aceita', robo=nome, destino='parar')
                respostas.append(f'{nome} parado em ({r.pose[0]:.1f}; {r.pose[1]:.1f})')
            else:
                self.evento('ordem_recusada', robo=nome, destino='parar', motivo=f'está {r.fase}')
                respostas.append(f'{nome} não para: está {r.fase}')
        return '; '.join(respostas) + '.'

    def estado_texto(self, nomes=()):
        """Resposta de estado montada pelo código: posição, fase, rota e tempos reais."""
        m, agora = self.m, self.agora()
        partes = []
        for nome in nomes or list(m.robos):
            r = m.robos[nome]
            texto = f'{nome}: {r.fase.replace("_", " ")} em ({r.pose[0]:.1f}; {r.pose[1]:.1f})'
            if r.ordem:
                texto += f', ordem do operador: ir a {r.ordem["destino"]}'
            elif nome in m.doca_por_operador and r.fase not in (L.ACOPLADO, L.NA_DOCA):
                texto += ', voltando à doca por ordem do operador'
            if r.tarefa and r.tarefa.tipo == 'CONFIRMAR':
                texto += f', confirmando {r.tarefa.objeto}'
            rota = ([r.area] if r.area else []) + list(r.fila)
            if rota:
                texto += ', rota ' + ' → '.join(rota)
            if r.fase not in (L.ACOPLADO, L.NA_DOCA):
                texto += f', ~{round(m.custo_retorno(nome))} s até a doca'
            partes.append(texto)
        if m.inicio is None:
            partes.append('missão ainda não começou')
        elif not nomes:
            objetos = ', '.join(f'{o.id} {o.estado.replace("_", " ")}{self._cor_vista(o.id)}' for o in m.objetos.values())
            partes.append(f'faltam {round(m.restante(agora))} s; {objetos}')
        return '; '.join(partes) + '.'

    def _cor_vista(self, objeto):
        """' (cor vista: vermelho)' se a câmera mediu a cor do objeto; '' se não."""
        from missao.detectores import NOME_COR
        cor = self.m.cores_vistas.get(objeto)
        return f' (cor vista: {NOME_COR.get(cor, cor)})' if cor else ''

    def _destino_da_ordem(self, destino):
        """(x, y, yaw, rótulo) ou, se não servir, o texto da recusa."""
        conhecidos = ', '.join(self.m.lugares) or 'nenhum cadastrado'
        if destino is None:
            return f'Não reconheci o destino. Lugares conhecidos: {conhecidos}; ou diga x=<m> y=<m>.'
        if destino[0] == 'lugar':
            x, y, yaw = self.m.lugares[destino[1]]['pose']
            return x, y, yaw, destino[1]
        if destino[0] == 'objeto':
            # Objeto já encontrado (relatado, em confirmação, concluído) ou só avistado. yaw None: o
            # ponto de onde vê-lo é escolhido por robô (_aceitar_ordem), porque o objeto é obstáculo.
            objeto = destino[1]
            alvo = self.m.objetos.get(objeto)
            onde = alvo.relato if alvo and alvo.relato else self.m.avistamentos.get(objeto)
            if not onde:
                return f'{objeto} ainda não foi encontrado: não sei onde está.'
            return onde['x'], onde['y'], None, objeto
        x, y = destino[1:]
        motivo = self.m.ponto_invalido(x, y) if self.m.ponto_invalido else None
        if motivo:
            return f'({x:g}, {y:g}) não serve: {motivo}. Lugares conhecidos: {conhecidos}.'
        return x, y, 0.0, f'({x:g}, {y:g})'

    def _aceitar_ordem(self, nome, destino, agora):
        """Aceita a ordem e devolve None, ou recusa e devolve o motivo."""
        x, y, yaw, rotulo = destino
        r = self.m.robos[nome]
        self.evento('ordem_recebida', robo=nome, destino=rotulo)
        if r.fase not in L.ELEGIVEIS_ORDEM:       # acoplado, acoplando, saindo ou em falha
            motivo = f'está {r.fase}'
            self.evento('ordem_recusada', robo=nome, destino=rotulo, motivo=motivo)
            return motivo
        if yaw is None:                           # objeto: vai a um ponto de onde vê-lo
            x, y, yaw = self.m.pose_para_ver(x, y, nome)
        if r.fase == L.RETORNANDO:                # desiste da volta; não há rota a retomar
            r.suspenso = None
        elif r.fase not in (L.EM_ORDEM, L.PARADO):  # uma ordem nova não sobrescreve a rota guardada
            r.suspenso = {'area': r.area, 'fila': list(r.fila), 'foco': r.foco}
        r.retido = True
        self.m.doca_por_operador.discard(nome)
        self._largar_para_ordem(nome, agora)
        r.area, r.fila = None, []
        limite = 2 * self.m.estimar(r.pose, (x, y)) + TEMPO_EXTRA_ORDEM
        r.tarefa = L.Tarefa('ORDEM', x, y, yaw, inicio=agora)
        r.ordem = {'destino': rotulo, 'limite': limite}
        self.exec[nome].navegar(x, y, yaw)
        self.evento('ordem_aceita', robo=nome, destino=rotulo, limite=round(limite))
        self.fase(nome, L.EM_ORDEM, destino=rotulo)
        return None

    def _largar_para_ordem(self, nome, agora):
        """Solta o que o robô fazia, sem penalizá-lo: a busca volta ao ponto, a confirmação
        volta a ficar disponível para outro robô."""
        r = self.m.robos[nome]
        tarefa = r.tarefa
        if tarefa and tarefa.tipo == 'BUSCAR':
            self.m.liberar_ponto(tarefa, False)
        elif tarefa and tarefa.tipo == 'CONFIRMAR':
            self.m.devolver_confirmacao(tarefa.objeto, agora, f'ordem do operador a {nome}')
        r.tarefa = None
        if r.fase in (L.BUSCANDO, L.CONFIRMANDO, L.EM_ORDEM, L.RETORNANDO):
            self.exec[nome].cancelar()
        for pendente in (self.espera, self.esperando, self.na_fila):
            pendente.pop(nome, None)
        self.voltar_ordenado.discard(nome)

    def _retomar(self, nome, motivo, **dados):
        """Fim da ordem (concluida, cancelada, falhou, expirada): o robô volta à rota guardada."""
        r = self.m.robos[nome]
        destino = (r.ordem or {}).get('destino')
        guardado = r.suspenso or {}
        r.area, r.fila = guardado.get('area'), list(guardado.get('fila', []))
        r.foco = guardado.get('foco', 'fraca')
        r.suspenso, r.ordem, r.tarefa = None, None, None
        self.evento(f'ordem_{motivo}', robo=nome, destino=destino, **dados)
        if motivo == 'concluida' and not self.m.pendentes():
            # Tudo concluído: quem o operador mandou a algum lugar fica lá até a próxima ordem dele.
            self.fase(nome, L.PARADO, motivo='ordem concluida; aguardando o operador')
            self.responder(f'{nome} chegou a {destino} e aguarda nova ordem (todos os objetos já concluídos).')
            return
        r.retido = False
        self.fase(nome, L.LIVRE, motivo=f'ordem {motivo}')
        self.avisar(f'{nome} voltou à operação (ordem {motivo})')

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
            inicio = monotonic()
            try:
                saida = self.orquestrar(self.m, agora, self.descricoes, motivos, recentes)
                # (ações, resposta[, justificativa]): o planejador sem LLM não justifica.
                self.resposta_llm = ('ok', motivos, *(*saida, '')[:3])
            except Exception as erro:  # a missão segue com a regra de reserva
                self.resposta_llm = ('erro', motivos, str(erro), '', '')
            self.latencia_llm = monotonic() - inicio
            self.tempos_llm = dict(llm.ULTIMOS_TEMPOS)

        if self.sincrono:
            # Avaliador: consulta já, mas a decisão só vale após a latência simulada.
            consultar()
            self.pronto_em = agora + self.atraso_simulado
            self.consulta = threading.Thread(target=lambda: None)
            self.consulta.start()
            self.consulta.join()
        else:
            self.consulta = threading.Thread(target=consultar, daemon=True)
            self.consulta.start()

    def _aplicar_orquestrador(self, agora):
        if self.consulta is None or self.consulta.is_alive():
            return
        if self.sincrono and agora < self.pronto_em:
            return
        self.consulta = None
        estado, motivos, acoes, resposta, justificativa = self.resposta_llm
        if estado != 'ok':
            self.evento('llm_indisponivel', erro=str(acoes)[:120], motivos=motivos,
                        segundos=round(self.latencia_llm, 1))
            # Os motivos voltam para a fila; comandos do operador vêm primeiro.
            self.motivos = [mo for mo in motivos if mo not in self.motivos] + self.motivos
            return
        prefixo = 'comando do operador: '
        if motivos and all(mo.startswith(prefixo) and O.so_pergunta(mo[len(prefixo):]) for mo in motivos):
            if acoes:
                self.evento('acoes_ignoradas', motivo='pergunta do operador não muda o plano',
                            acoes=[f'{a.tipo}({a.robo})' for a in acoes])
            acoes = []
        tempos = getattr(self, 'tempos_llm', {})
        self.evento('decisao_llm', segundos=round(self.latencia_llm, 1), motivos=motivos, justificativa=justificativa,
                    prompt_n=tempos.get('prompt_n'), prompt_ms=tempos.get('prompt_ms'),
                    gerados=tempos.get('predicted_n'), geracao_ms=tempos.get('predicted_ms'),
                    acoes=[f'{a.tipo}({a.robo}{", " + a.area if a.area else ""}'
                           f'{", " + a.objeto if a.objeto else ""})' for a in acoes])
        # seguir_plano vira as ações do planejador, antes dos ajustes da própria LLM.
        expandidas = []
        for acao in acoes:
            if acao.tipo == 'seguir_plano':
                ajustados = {a.robo for a in acoes if a.tipo != 'seguir_plano'}
                plano, _ = O.decidir_sem_llm(self.m, agora, self.descricoes, motivos, [])
                expandidas += [a for a in plano if a.robo not in ajustados]
            else:
                expandidas.append(acao)
        proprias = [a for a in acoes if a.tipo != 'seguir_plano']   # o que a LLM decidiu além do plano
        seguiu_plano = len(proprias) < len(acoes)
        acoes = expandidas
        feitas, recusadas = [], []
        for acao in acoes:
            recusa = O.validar(self.m, acao, agora)
            if recusa:
                # Decisão que envelheceu durante a consulta (objeto concluído, área esgotada) não é
                # erro da LLM: registra à parte, para medir só os erros de verdade.
                obsoleta = recusa.endswith(L.CONCLUIDO) or 'sem pontos por visitar' in recusa
                self.evento('acao_obsoleta' if obsoleta else 'acao_recusada', acao=acao.tipo, robo=acao.robo,
                            motivo=recusa)
                if acao in proprias:
                    recusadas.append((acao, recusa))
                continue
            self._executar(acao, agora)
            if acao in proprias:
                feitas.append(acao)
        prefixo = 'comando do operador: '
        comandos = [mo[len(prefixo):] for mo in motivos if mo.startswith(prefixo)]
        if comandos and not all(O.so_pergunta(c) for c in comandos):
            # Ordem do operador: a resposta vem do que foi feito, não do texto livre da LLM (11/12: ela disse
            # "robot1 e robot3 agora no corredor fundo" com as 3 ações recusadas).
            resposta = resposta_das_acoes(feitas, recusadas, plano=seguiu_plano)
        if comandos:
            self.evento('comando_interpretado', texto=comandos[0],
                        intencao='pergunta' if O.so_pergunta(comandos[0]) else 'outro', objetos=[],
                        origem='llm', resposta=resposta)
        self.responder(resposta, comandos[0] if comandos else None)

    def _executar(self, acao, agora):
        alvos = list(self.m.robos) if acao.robo == 'todos' else [acao.robo]
        for nome in alvos:
            r = self.m.robos[nome]
            if (r.retido or nome in self.m.doca_por_operador) and acao.tipo in ('voltar', 'parar'):
                # O que o operador mandou (ficar, ir, voltar à doca) a LLM não desfaz. Em 02/12 um
                # parar(todos) parou o robot3 no meio da volta que o operador tinha mandado.
                self.evento('acao_recusada', acao=acao.tipo, robo=nome, motivo='ordem do operador')
                continue
            if acao.tipo == 'voltar':
                self.voltar_ordenado.add(nome)
                r.suspenso, r.ordem = None, None
                r.area, r.fila = None, []
                if r.fase not in (L.RETORNANDO, L.ACOPLANDO, L.ACOPLADO, L.NA_DOCA, L.FALHA):
                    self.exec[nome].cancelar()
                    self.voltar(nome, 'ordem do orquestrador')
            elif acao.tipo == 'parar':
                if r.fase in (L.BUSCANDO, L.CONFIRMANDO, L.LIVRE, L.AGUARDANDO, L.RETORNANDO, L.EM_ORDEM):
                    self._largar_tarefa(nome)
                    self.exec[nome].cancelar()
                    r.suspenso, r.ordem = None, None
                    r.area, r.fila = None, []
                    self.fase(nome, L.PARADO, motivo='ordem do orquestrador')
            elif acao.tipo in ('buscar', 'planejar'):
                self.voltar_ordenado.discard(nome)
                rota = [a for a in (acao.rota if acao.tipo == 'planejar' else (acao.area,))
                        if self.m.restantes(a)]
                r.foco = 'forte' if acao.foco == 'forte' else 'fraca'
                self._seguir_rota(nome, rota, acao.tipo)
            elif acao.tipo == 'confirmar':
                if r.fase in (L.ACOPLADO, L.NA_DOCA, L.SAINDO, L.ACOPLANDO):
                    self.evento('acao_recusada', acao='confirmar', robo=nome, motivo=f'{nome} está {r.fase}')
                    continue
                self._designar_confirmacao(nome, acao.objeto, agora)

    def _seguir_rota(self, nome, rota, origem):
        """Aplica uma rota de áreas ao agente do robô, sem desperdiçar o que já está em curso."""
        r = self.m.robos[nome]
        if not rota:
            return
        if nome in self.fila_saida:
            r.area, r.fila = rota[0], rota[1:]       # desacopla na sua vez (_desacoplar_em_fila)
        elif r.fase in (L.ACOPLADO, L.NA_DOCA):
            r.area, r.fila = rota[0], rota[1:]
            r.tentativas_acoplar = 0
            self.exec[nome].desacoplar()
            self.fase(nome, L.SAINDO, rota=rota)
        elif r.fase in (L.SAINDO, L.CONFIRMANDO):
            # Termina o que está fazendo (desacoplar ou confirmar) e depois segue a rota.
            if r.fase == L.SAINDO:
                r.area, r.fila = rota[0], rota[1:]
            else:
                r.area, r.fila = None, rota
            self.evento('rota', robo=nome, rota=rota, origem=origem)
        elif r.fase == L.BUSCANDO and r.area and (
                r.area == rota[0] or len(self.m.restantes(r.area)) <= 2):
            # Mesma área, ou a atual está quase no fim: termina-a e segue a rota.
            r.fila = [a for a in rota if a != r.area]
            self.evento('rota', robo=nome, rota=[r.area, *r.fila], origem=origem)
        else:
            self._largar_tarefa(nome)
            if r.fase in (L.BUSCANDO, L.RETORNANDO, L.ACOPLANDO):
                self.exec[nome].cancelar()
            self.na_fila.pop(nome, None)
            r.area, r.fila = rota[0], rota[1:]
            self.esperando.pop(nome, None)
            self.fase(nome, L.LIVRE, rota=rota)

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
            plano, _ = O.planejar_rotas(self.m, agora, list(self.descricoes))
            del self.esperando[nome]
            rota = plano.get(nome, {}).get('rota', [])
            if not rota:
                self._sem_pontos(nome)
            else:
                self.evento('regra_reserva', robo=nome, rota=rota)
                self._seguir_rota(nome, rota, 'regra_reserva')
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
        self.m.pedido = self.pedido          # a LLM vê o pedido original, com eventuais pistas
        if self.orquestrar is O.consultar:
            # Antes de marcar o início: a leitura do prompt fixo não conta no prazo da missão.
            antes = monotonic()
            try:
                lidos = O.aquecer(self.m, self.descricoes)
                self.evento('llm_aquecida', segundos=round(monotonic() - antes, 1), prompt_n=lidos)
            except Exception as erro:   # sem LLM, a 1ª decisão só fica mais lenta
                self.evento('llm_aquecida', erro=str(erro)[:120])
        self.m.inicio = self.agora()
        self.evento('inicio', pedido=self.pedido, alvos=list(self.m.objetos),
                    limite=self.m.tempo['limite'], estrategia=self.m.estrategia, config=self.config)
        saindo = []
        for nome in self.m.ordem_saida():
            ex = self.exec[nome]
            # Docas coladas (laboratório, ~0,5 m): um robô desacopla por vez, para não se tocarem.
            if any(hypot(*(a - b for a, b in zip(self.m.robos[nome].doca[:2], self.m.robos[o].doca[:2])))
                   < self.m.docas_coladas
                   for o in saindo + self.fila_saida):     # em cadeia: colada a quem sai ou espera
                self.fila_saida.append(nome)
                continue
            ex.desacoplar()
            self.fase(nome, L.SAINDO)
            saindo.append(nome)
        if self.fila_saida:
            self.evento('fila_saida', robos=list(self.fila_saida))
        if self.por_llm:
            # A primeira decisão sai enquanto os robôs desacoplam.
            self.avisar('início da missão: distribua os robôs pelas áreas')
            self._consultar()
        else:
            self.priorizar()

    def _sem_pontos(self, nome):
        """Sem ponto por visitar e objetos pendentes: o robô para onde está e espera o operador
        (ou um objeto a confirmar). Antes de 02/12 ele voltava à doca."""
        if nome in self.sem_ponto:     # já parado assim: a nova checagem não repete o aviso
            return
        self.fase(nome, L.PARADO, motivo='sem pontos por visitar')
        self.sem_ponto.add(nome)
        # O orquestrador pode dar rota nova ao robô parado (fase LIVRE tira do sem_ponto) sem haver ponto:
        # no ensaio de 15/12 o aviso saiu 7 vezes. Avisa de novo só depois de o robô receber um ponto.
        if nome not in self.avisou_sem_ponto:
            self.avisou_sem_ponto.add(nome)
            self.responder(f'{nome} não tem mais pontos por visitar; aguardando ordem.')

    def voltar(self, robo, motivo):
        r = self.m.robos[robo]
        self.m.liberar_ponto(r.tarefa, False)
        if r.tarefa and r.tarefa.tipo == 'CONFIRMAR':
            self.m.confirmacao_falhou(r.tarefa.objeto, self.agora(), 'verificador voltou à doca')
        self.espera.pop(robo, None)
        ax, ay, ayaw = r.aproximacao
        if self._docas_coladas(robo):
            # Docas coladas: espera a vez no ponto de saída (1,2 m), longe da manobra dos vizinhos;
            # vai à aproximação só quando a fila libera (_acoplar_em_fila).
            x, y, yaw = r.doca
            ax, ay = x - SAIDA * cos(radians(yaw)), y - SAIDA * sin(radians(yaw))
            r.tarefa = L.Tarefa('ESPERA_DOCA', ax, ay, ayaw, inicio=self.agora())
        else:
            r.tarefa = L.Tarefa('RETORNAR', ax, ay, ayaw, inicio=self.agora())
        self.exec[robo].navegar(ax, ay, ayaw)
        self.fase(robo, L.RETORNANDO, motivo=motivo,
                  estimativa=round(self.m.custo_retorno(robo), 1))

    def _trocar_docas(self, nome, dono):
        """Acoplou na doca de `dono`: se ele ainda não acoplou, fica com a doca livre (17/12: o robot3 tentou
        260 vezes planejar até a própria doca, ocupada pelo robot2, e ficou no corredor)."""
        r, o = self.m.robos[nome], self.m.robos[dono]
        if o.fase == L.ACOPLADO:
            return
        r.doca, o.doca = o.doca, r.doca
        r.aproximacao, o.aproximacao = o.aproximacao, r.aproximacao
        self.avisar(f'{nome} acoplou na doca do {dono}; {dono} vai à doca do {nome}. '
                    'Antes da próxima rodada, recoloque cada um na sua doca.')
        if o.fase == L.RETORNANDO:
            self.exec[dono].cancelar()
            self.na_fila.pop(dono, None)
            self.voltar(dono, 'doca trocada')

    def _resultados(self, agora):
        for nome, ex in self.exec.items():
            r = self.m.robos[nome]
            res = ex.colher()
            if res is None:
                res = self._sem_resposta_da_doca(nome, r, ex, agora)
            if res is None:
                continue
            _, tipo, ok, status = res
            o = self.olhando.get(nome)
            if o and r.fase == L.BUSCANDO and r.tarefa is o['tarefa']:
                o['virou'] = o['virou'] or agora    # fim do giro para a pista (ok ou não): agora olha parado
                continue
            if self._chegada_falsa(nome, r, ok, agora):
                continue
            if r.fase == L.SAINDO and tipo == 'desacoplar' and (ok or status == 'rejeitada') \
                    and self._docas_coladas(nome):
                # Docas coladas: antes de buscar, o robô se afasta pelo lado da aproximação. Indo
                # direto, o robot1 passou rente às docas (baixas, fora do lidar) e empurrou o robot2
                # para fora da sua (02/12). Recusa aqui = Create 3 diz que já está fora da doca.
                if not ok:
                    self.evento('ja_fora_da_doca', robo=nome)
                x, y, yaw = r.doca
                sx, sy = x - SAIDA * cos(radians(yaw)), y - SAIDA * sin(radians(yaw))
                r.tarefa = L.Tarefa('SAIR', sx, sy, yaw + 180.0, inicio=agora)
                ex.navegar(sx, sy, yaw + 180.0)
                continue
            if r.fase == L.SAINDO and tipo == 'navegar' and r.tarefa and r.tarefa.tipo == 'SAIR':
                r.tarefa = None
                self.fase(nome, L.LIVRE, motivo='afastou-se das docas' if ok else f'saída status {status}')
                if nome in self.m.doca_por_operador:
                    self.voltar(nome, 'ordem do operador')
                continue
            if r.fase == L.SAINDO:
                if ok and nome in self.m.doca_por_operador:
                    self.fase(nome, L.LIVRE)
                    self.voltar(nome, 'ordem do operador')
                elif ok:
                    self.fase(nome, L.LIVRE)
                else:
                    r.falhas += 1
                    self.evento('falha', robo=nome, acao='desacoplar', status=status)
                    if r.falhas < 2:
                        ex.desacoplar()
                    else:
                        self.fase(nome, L.FALHA, motivo='desacoplamento')
            elif r.fase == L.BUSCANDO:
                if ok and r.tarefa and hypot(r.pose[0] - r.tarefa.x, r.pose[1] - r.tarefa.y) > CHEGADA_MAXIMA:
                    # Reenvios esgotados e o Nav2 segue dando "chegou" longe (TF velho: robô religado
                    # sem reiniciar o Nav2, 11/12 17:19, 16 pontos queimados em 20 s). Não consome o ponto.
                    self.m.liberar_ponto(r.tarefa, False)
                    self.incoerente[nome] = self.incoerente.get(nome, 0) + 1
                    r.tarefa = None
                    if self.incoerente[nome] >= 2:
                        ex.cancelar()
                        self.fase(nome, L.FALHA, motivo='Nav2 incoerente')
                        self.avisar(f'{nome}: Nav2 dá chegada falsa; reinicie o Nav2 dele')
                    else:
                        r.fase = L.LIVRE
                    continue
                if ok:
                    self.falhas_do_robo.pop(nome, None)
                    self.incoerente.pop(nome, None)
                    self.m.liberar_ponto(r.tarefa, True)
                else:
                    # Falha de busca não conta nas tentativas de desacoplar ou acoplar.
                    do_robo, andou, segundos = self._falha_do_robo(nome, r, status, agora)
                    if do_robo:
                        # E20: o ponto volta livre, sem falha, para os outros. No ensaio de 15/12, contar
                        # as recusas como falha do ponto apagou 36 de 37 pontos da busca dos três em 4 s.
                        self.m.liberar_ponto(r.tarefa, False)
                        descartado = False
                    else:
                        self.falhas_do_robo.pop(nome, None)
                        descartado = self.m.falhou_ponto(r.tarefa)
                    self.evento('falha', robo=nome, acao='buscar', status=status, ponto=r.tarefa.ponto,
                                descartado=descartado, andou=andou, segundos=segundos)
                    r.tarefa = None
                    if do_robo and self._contar_falha_do_robo(nome, 'buscar', status, andou, segundos):
                        continue
                r.tarefa = None
                r.fase = L.LIVRE
            elif r.fase == L.CONFIRMANDO:
                if nome in self.espera:
                    continue                  # resultado de um giro da varredura: a espera segue
                if ok:
                    self.falhas_do_robo.pop(nome, None)
                    self.espera[nome] = agora
                    self.varredura[nome] = 0
                    self.evento('chegou_para_confirmar', robo=nome, objeto=r.tarefa.objeto)
                else:
                    do_robo, andou, segundos = self._falha_do_robo(nome, r, status, agora)
                    self.m.confirmacao_falhou(r.tarefa.objeto, agora, f'navegação status {status}', excluir=nome)
                    r.tarefa = None
                    if not do_robo:
                        self.falhas_do_robo.pop(nome, None)
                    if not (do_robo and self._contar_falha_do_robo(nome, 'confirmar', status, andou, segundos)):
                        self.fase(nome, L.LIVRE)
            elif r.fase == L.EM_ORDEM:
                if ok:
                    self.falhas_do_robo.pop(nome, None)
                    self._retomar(nome, 'concluida')
                    if r.fase == L.LIVRE:          # com tudo concluído, _retomar já respondeu
                        self.responder(f'{nome} chegou ao destino da ordem e voltou à operação.')
                else:
                    do_robo, andou, segundos = self._falha_do_robo(nome, r, status, agora)
                    self._retomar(nome, 'falhou', status=status)
                    if not do_robo:
                        self.falhas_do_robo.pop(nome, None)
                    if not (do_robo and self._contar_falha_do_robo(nome, 'ordem', status, andou, segundos)):
                        self.responder(f'{nome} não chegou ao destino (navegação falhou, status {status}) '
                                       'e voltou à operação.')
            elif r.fase == L.RETORNANDO:
                if not ok:
                    self.evento('falha', robo=nome, acao='retornar', status=status)
                if r.tarefa and r.tarefa.tipo == 'RETORNAR' and self._docas_coladas(nome):
                    # Chegou à aproximação na sua vez: acopla já (a fila foi decidida antes).
                    self.exec[nome].acoplar()
                    self.fase(nome, L.ACOPLANDO, espera=0.0,
                              dock_visible=getattr(self.exec[nome], 'doca_visivel', None))
                else:
                    # Mesmo sem chegar à aproximação, o Dock procura a doca visível.
                    # A fila (abaixo) garante uma doca vizinha por vez.
                    self.na_fila.setdefault(nome, agora)
            elif r.fase == L.ACOPLANDO:
                if ok:
                    r.tarefa = None
                    # Doca trocada: acoplado mais perto da doca de outro robô que da própria. Distância
                    # absoluta não serve: o AMCL erra ~0,3 m ao longo da doca (visto em 02/12).
                    propria = hypot(r.pose[0] - r.doca[0], r.pose[1] - r.doca[1])
                    outra = min(((hypot(r.pose[0] - o.doca[0], r.pose[1] - o.doca[1]), o.nome)
                                 for o in self.m.robos.values() if o.nome != nome), default=(1e9, None))
                    if outra[0] < propria:
                        self.evento('doca_trocada', robo=nome, doca_de=outra[1], distancia=round(propria, 2))
                        self.fase(nome, L.ACOPLADO, restante=round(self.m.restante(agora), 1))
                        self._trocar_docas(nome, outra[1])
                    else:
                        self.fase(nome, L.ACOPLADO, restante=round(self.m.restante(agora), 1))
                else:
                    r.tentativas_acoplar += 1
                    self.evento('falha', robo=nome, acao='acoplar', status=status,
                                tentativa=r.tentativas_acoplar)
                    # Um Dock anterior pode seguir rodando na Create 3 e recusar o próximo.
                    cancelar = getattr(ex, 'cancelar_acoplamento', None)
                    if cancelar:
                        cancelar()
                    self._doca_tomada(nome, r)
                    if r.tentativas_acoplar < TENTATIVAS_ACOPLAR:
                        self.voltar(nome, 'nova tentativa de acoplar')
                        self.na_fila.pop(nome, None)
                        r.pausa_ate = agora + (PAUSA_ACOPLAR_RECUSADO if status == 'rejeitada' else PAUSA_ACOPLAR)
                    else:
                        self.fase(nome, L.FALHA, motivo='acoplamento')

    def _doca_tomada(self, nome, r):
        """17/12: o robot2 acoplou na doca do robot3 e o robot3 abortou 2 vezes; o AMCL (erro ~0,3 m) não
        disparou o doca_trocada. Na 2ª falha com um vizinho acoplado ao lado, avisa o operador para conferir."""
        if r.tentativas_acoplar != 2:
            return
        vizinhos = [o.nome for o in self.m.robos.values() if o.nome != nome and o.fase == L.ACOPLADO
                    and hypot(o.doca[0] - r.doca[0], o.doca[1] - r.doca[1]) < self.m.docas_vizinhas]
        if vizinhos:
            self.evento('doca_tomada_suspeita', robo=nome, vizinhos=vizinhos)
            self.avisar(f'{nome} não acopla: confira se {" ou ".join(vizinhos)} acoplou na doca dele')

    def _sem_resposta_da_doca(self, nome, r, ex, agora):
        """Resultado de Undock ou Dock que a ação não entregou, tirado do dock_status ou do prazo."""
        acoplado = getattr(ex, 'acoplado', None)          # None: executor sem dock_status (testes, Gazebo antigo)
        tempo = agora - self.desde.get(nome, agora)
        if r.fase == L.SAINDO and r.tarefa and r.tarefa.tipo == 'SAIR':
            if agora - r.tarefa.inicio > PRAZO_SAIR:
                ex.cancelar()                               # não conseguiu se afastar: a fila anda
                return (None, 'navegar', False, 'prazo')
        elif r.fase == L.SAINDO:
            afastado = hypot(r.pose[0] - r.doca[0], r.pose[1] - r.doca[1])
            if acoplado is False or (tempo > PRAZO_DESACOPLAR and acoplado is None and afastado > SAIDA_PROVADA):
                self.evento('desacoplar_sem_resposta', robo=nome, segundos=round(tempo, 1),
                            por='dock_status' if acoplado is False else 'pose')
                return (None, 'desacoplar', True, 'sem resposta')
            if tempo > PRAZO_DESACOPLAR:
                # Sem prova de que saiu: navegar daqui empurra a doca (robot1, 11/12 17:40). Fica fora.
                ex.cancelar()
                self.evento('desacoplar_sem_prova', robo=nome, segundos=round(tempo, 1),
                            distancia=round(afastado, 2), acoplado=acoplado)
                self.fase(nome, L.FALHA, motivo='saída sem prova (Undock e dock_status mudos)')
                self.avisar(f'{nome} não saiu da doca: fica fora da rodada')
        elif r.fase == L.ACOPLANDO:
            if acoplado is True:
                # Sem cancelar: o Dock pode ainda estar assentando nos contatos. Uma resposta atrasada
                # chega com o robô já em ACOPLADO, fase que ignora resultados.
                self.evento('acoplar_sem_resposta', robo=nome, segundos=round(tempo, 1), por='dock_status')
                return (None, 'acoplar', True, 'sem resposta')
            if tempo > PRAZO_ACOPLAR:
                # Vale como falha: o caminho de falha cancela o Dock na Create 3 e tenta de novo.
                self.evento('acoplar_sem_resposta', robo=nome, segundos=round(tempo, 1), por='prazo')
                return (None, 'acoplar', False, 'sem resposta')
        return None

    def _registrar_partida(self):
        """Pose e hora em que cada tarefa começou, para medir quanto o robô andou até a meta falhar (E20)."""
        for nome, r in self.m.robos.items():
            if r.tarefa is not None and self.partida.get(nome, (None,))[0] is not r.tarefa:
                self.partida[nome] = (r.tarefa, r.pose, self.agora())

    def _falha_do_robo(self, nome, r, status, agora):
        """E20: a falha de navegação aponta para o robô, não para o destino? Ver PARADO_SEGUNDOS.
        Devolve (do_robo, andou em m, segundos tentando); andou e segundos são None sem a partida."""
        tarefa, pose, inicio = self.partida.get(nome, (None, None, None))
        andou = segundos = None
        if tarefa is r.tarefa and pose is not None and r.pose is not None:
            andou = round(hypot(r.pose[0] - pose[0], r.pose[1] - pose[1]), 2)
            segundos = round(agora - inicio, 1)
        travado = andou is not None and segundos >= PARADO_SEGUNDOS and andou < PARADO_METROS
        return status == 'rejeitada' or travado, andou, segundos

    def _contar_falha_do_robo(self, nome, acao, status, andou, segundos):
        """Mais uma falha seguida do robô; na FALHAS_DO_ROBO_FORA-ésima ele sai da rodada (devolve True).
        Na rodada ninguém reinicia o robô (decisão de 15/12): ele fica parado e os outros seguem."""
        seguidas = self.falhas_do_robo[nome] = self.falhas_do_robo.get(nome, 0) + 1
        self.evento('falha_do_robo', robo=nome, acao=acao, status=status, andou=andou, segundos=segundos,
                    seguidas=seguidas)
        if seguidas < FALHAS_DO_ROBO_FORA:
            return False
        causa = 'o Nav2 dele não aceita metas' if status == 'rejeitada' else 'ele não sai do lugar'
        self.fase(nome, L.FALHA, motivo=f'Nav2: {causa}')
        self.responder(f'{nome} saiu da rodada: {causa}. Os outros robôs seguem a busca.')
        self.avisar(f'{nome} fora da rodada: {causa}')
        return True

    def _chegada_falsa(self, nome, r, ok, agora):
        """Reenvia a meta se o Nav2 deu a navegação por cumprida (ou, no retorno, abortada) com o
        robô longe do destino. Devolve True se reenviou.

        Em 01/12 o `robot2` recebeu "Goal succeeded" 0,16 s depois de a meta de retorno preemptar a
        anterior, a 4,7 m da doca: o Dock partiu de longe, travou na Create 3 e recusou as tentativas
        seguintes (o E5). Depois de CHEGADAS_FALSAS reenvios o resultado vale como veio.
        """
        t = r.tarefa
        if t is None or r.fase not in (L.BUSCANDO, L.CONFIRMANDO, L.RETORNANDO, L.EM_ORDEM):
            return False
        distancia = hypot(r.pose[0] - t.x, r.pose[1] - t.y)
        if r.fase == L.RETORNANDO and t.tipo == 'ESPERA_DOCA':
            # Ponto de espera: precisão não importa, mas falhar longe não é chegar. 17/12: o robot3 falhou a 8,7 m,
            # entrou na fila e recebeu a vez de acoplar longe, segurando os outros por 260 s.
            limite = CHEGADA_MAXIMA if ok else ESPERA_LONGE
        elif r.fase == L.RETORNANDO:
            limite = APROXIMACAO_MAXIMA if ok else RETORNO_LONGE
        else:
            limite = CHEGADA_MAXIMA if ok else float('inf')
        if distancia <= limite or t.chegadas_falsas >= CHEGADAS_FALSAS:
            return False
        t.chegadas_falsas += 1
        self.evento('chegada_falsa', robo=nome, fase=r.fase, distancia=round(distancia, 1),
                    sucesso=ok, tentativa=t.chegadas_falsas)
        self.exec[nome].navegar(t.x, t.y, t.yaw)
        return True

    def _docas_coladas(self, nome):
        r = self.m.robos[nome]
        return any(hypot(r.doca[0] - o.doca[0], r.doca[1] - o.doca[1]) < self.m.docas_coladas
                   for o in self.m.robos.values() if o.nome != nome)

    def _porta(self, agora):
        """Porta de um robô por vez. Quem vai atravessar (lado da meta diferente do seu) e chega perto
        com a porta ocupada para (a meta é cancelada) e retoma a mesma tarefa na sua vez."""
        c = self.m.corredor
        if not c:
            return
        px, py = c['porta']
        lado = lambda y: y < c['y_max']
        for nome, r in self.m.robos.items():
            t = r.tarefa
            if nome in self.porta_fila and self.porta_fila[nome] is not t:
                del self.porta_fila[nome]                   # tarefa trocada (prazo, ordem): sai da fila
            perto = hypot(r.pose[0] - px, r.pose[1] - py)
            atravessa = t is not None and t.tipo != 'SAIR' and lado(r.pose[1]) != lado(t.y) and r.fase in (
                L.BUSCANDO, L.CONFIRMANDO, L.RETORNANDO, L.EM_ORDEM)
            if self.porta_dono == nome:
                if not atravessa and perto > PORTA_LIVRE:
                    self.porta_dono = None
                    self.evento('porta_livre', robo=nome)
                elif agora - self.porta_desde > PORTA_MAX and self.porta_fila:
                    self.porta_dono = None                  # preso na porta: não trava os outros
                    self.evento('porta_expirou', robo=nome)
                continue
            if not atravessa or perto > PORTA_PERTO or nome in self.porta_fila:
                continue
            if self.porta_dono is None and not self.porta_fila:
                self.porta_dono, self.porta_desde = nome, agora
                self.evento('porta_vez', robo=nome)
            else:
                self.exec[nome].cancelar()                  # para antes da porta
                self.porta_fila[nome] = t
                self.evento('porta_espera', robo=nome, dono=self.porta_dono)
        if self.porta_dono is None and self.porta_fila:
            nome, t = next(iter(self.porta_fila.items()))
            del self.porta_fila[nome]
            self.porta_dono, self.porta_desde = nome, agora
            self.exec[nome].navegar(t.x, t.y, t.yaw)
            self.evento('porta_vez', robo=nome)

    def _desacoplar_em_fila(self):
        """Docas coladas: o próximo da fila desacopla quando nenhum vizinho está saindo e ninguém
        em movimento está a menos de 1 m da sua doca."""
        if not self.fila_saida:
            return
        nome = self.fila_saida[0]
        r = self.m.robos[nome]
        if nome in self.m.doca_por_operador:         # mandado à doca antes de sair: fica
            self.fila_saida.pop(0)
            self.fase(nome, L.ACOPLADO, motivo='ordem do operador antes de sair')
            return
        for o in self.m.robos.values():
            if o.nome == nome or o.fase in (L.NA_DOCA, L.ACOPLADO, L.FALHA):   # FALHA: parado, fora da rodada
                continue
            if o.fase == L.SAINDO or hypot(o.pose[0] - r.doca[0], o.pose[1] - r.doca[1]) < 1.0:
                return
        self.fila_saida.pop(0)
        self.exec[nome].desacoplar()
        self.fase(nome, L.SAINDO, motivo='vez de desacoplar')

    def _acoplar_em_fila(self, agora):
        """Inicia o Dock de quem chegou, um por vez entre docas vizinhas."""
        for nome, chegada in sorted(self.na_fila.items(), key=lambda i: i[1]):
            r = self.m.robos[nome]
            if r.fase != L.RETORNANDO or agora < r.pausa_ate:
                continue
            ocupada = any((o.fase == L.ACOPLANDO or self._aproximando(o.nome)) and o.nome != nome and
                          hypot(o.doca[0] - r.doca[0], o.doca[1] - r.doca[1]) < self.m.docas_vizinhas
                          for o in self.m.robos.values())
            if ocupada:
                if not r.aguardando_doca:
                    r.aguardando_doca = True
                    self.evento('fila_doca', robo=nome)
                continue
            del self.na_fila[nome]
            r.aguardando_doca = False
            if r.tarefa and r.tarefa.tipo == 'ESPERA_DOCA':
                ax, ay, ayaw = r.aproximacao        # sua vez: do ponto de espera à aproximação
                r.tarefa = L.Tarefa('RETORNAR', ax, ay, ayaw, inicio=agora)
                self.exec[nome].navegar(ax, ay, ayaw)
                self.evento('vez_de_acoplar', robo=nome, espera=round(agora - chegada, 1))
                continue
            self.exec[nome].acoplar()
            self.fase(nome, L.ACOPLANDO, espera=round(agora - chegada, 1),
                      dock_visible=getattr(self.exec[nome], 'doca_visivel', None))

    def _sem_dados(self):
        """Robô sem odom no PC há SEM_DADOS_S sai da rodada e solta ponto, porta e vez na doca (17/12)."""
        for nome, r in self.m.robos.items():
            ha = getattr(self.exec[nome], 'sem_dados_ha', lambda: None)()
            if ha is None or ha < SEM_DADOS_S or r.fase in (L.FALHA, L.ACOPLADO, L.NA_DOCA):
                continue
            self.m.liberar_ponto(r.tarefa, False)
            r.tarefa = None
            for fila in (self.na_fila, self.espera, self.porta_fila):
                fila.pop(nome, None)
            if self.porta_dono == nome:
                self.porta_dono = None
            self.exec[nome].cancelar()
            self.fase(nome, L.FALHA, motivo=f'sem dados do robô há {ha:.0f} s (odom)')
            self.responder(f'{nome} saiu da rodada: o PC não recebe os dados dele há {ha:.0f} s. '
                           'Os outros robôs seguem.')
            self.avisar(f'{nome} sem dados há {ha:.0f} s: fora da rodada')

    def _aproximando(self, nome):
        """Docas coladas: robô que saiu da espera e vai à aproximação ocupa a vez na fila."""
        r = self.m.robos[nome]
        return (r.fase == L.RETORNANDO and r.tarefa is not None and r.tarefa.tipo == 'RETORNAR'
                and nome not in self.na_fila and self._docas_coladas(nome))

    def passo(self):
        self._passo()
        self._registrar_partida()
        for ex in self.exec.values():
            processar = getattr(ex, 'processar', None)
            if processar:
                processar()          # cancelamentos adiados que nenhuma meta nova substituiu
        self.log()

    def _passo(self):
        agora = self.agora()
        self._aplicar_classificacoes()
        if self.por_llm:
            self._aplicar_orquestrador(agora)
        else:
            self.aplicar_llm()
        self._resultados(agora)
        self._olhar(agora)
        self._porta(agora)
        self._sem_dados()
        self._desacoplar_em_fila()
        self._acoplar_em_fila(agora)
        todos_concluidos = not self.m.pendentes()

        # Espera no ponto de verificação.
        for nome, chegada in list(self.espera.items()):
            r = self.m.robos[nome]
            passo = self.varredura.get(nome, 0)
            if passo < len(VARREDURA) and agora - chegada >= VARREDURA[passo][0] and r.tarefa:
                self.varredura[nome] = passo + 1
                t = r.tarefa
                self.exec[nome].navegar(t.x, t.y, t.yaw + VARREDURA[passo][1])
            if agora - chegada > ESPERA_CONFIRMACAO:
                del self.espera[nome]
                self.m.confirmacao_falhou(r.tarefa.objeto, agora, 'sem observação no ponto', excluir=nome)
                if self.m.sem_deteccao(r.tarefa.objeto, nome, agora):
                    self.avisar(f'{r.tarefa.objeto} retratado: dois robôs não o viram no ponto relatado')
                r.tarefa = None
                self.fase(nome, L.LIVRE)

        # Volta à doca: com tudo concluído (exceto quem o operador segura) ou por prazo. O prazo
        # vale até sobre a ordem do operador: os três têm de estar nas docas no limite (09/12).
        for nome, r in self.m.robos.items():
            prazo = r.fase in (L.BUSCANDO, L.CONFIRMANDO, L.LIVRE, L.AGUARDANDO, L.PARADO, L.EM_ORDEM) \
                and self.m.precisa_voltar(nome, agora)
            if prazo or (todos_concluidos and not r.retido and r.fase in (
                    L.BUSCANDO, L.CONFIRMANDO, L.LIVRE, L.AGUARDANDO, L.PARADO)):
                if r.fase == L.EM_ORDEM:
                    self.evento('ordem_abandonada', robo=nome, destino=r.ordem['destino'], motivo='prazo')
                    self.responder(f'{nome} abandonou a ordem: hora de voltar à doca.')
                    r.suspenso, r.ordem, r.retido = None, None, False
                self.exec[nome].cancelar()
                self.esperando.pop(nome, None)
                r.area, r.fila = None, []
                self.voltar(nome, 'prazo' if prazo else 'todos concluídos')

        # Ordem que passou do tempo máximo: o robô volta à rota guardada.
        for nome, r in self.m.robos.items():
            if r.fase == L.EM_ORDEM and agora - r.tarefa.inicio > r.ordem['limite']:
                self.exec[nome].cancelar()
                self._retomar(nome, 'expirada', limite=round(r.ordem['limite']))
                self.responder(f'A ordem de {nome} passou do tempo máximo; ele voltou à operação.')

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
            if r.fase != L.LIVRE and nome not in self.sem_ponto:
                continue
            if not self._camera_ok(nome, agora):
                continue
            tarefa = self.m.proxima_busca(nome, agora)
            if tarefa is None:
                self._sem_pontos(nome)
                continue
            r.tarefa = tarefa
            self.exec[nome].navegar(tarefa.x, tarefa.y, tarefa.yaw)
            r.fase = L.BUSCANDO
            self.sem_ponto.discard(nome)
            self.avisou_sem_ponto.discard(nome)
            ponto = self.m.pontos[tarefa.ponto]
            self.evento('busca', robo=nome, ponto=ponto.indice, area=ponto.area, x=ponto.x, y=ponto.y)

        if all(r.fase in (L.ACOPLADO, L.FALHA) for r in self.m.robos.values()):
            self.encerrado = True

    def _camera_ok(self, nome, agora):
        """Antes do 1º ponto de busca, espera o 1º quadro da câmera (até ESPERA_CAMERA), nos dois despachos."""
        pronta = getattr(self.exec[nome], 'camera_pronta', None)   # None: executor sem câmera (testes, Gazebo)
        if not pronta or self.esperando_camera.get(nome) == 'feito':
            return True
        if nome not in self.esperando_camera:
            self.esperando_camera[nome] = agora
            if not pronta():
                self.evento('esperando_camera', robo=nome)
        desde = self.esperando_camera[nome]
        if not pronta() and agora - desde < ESPERA_CAMERA:
            return False
        self.evento('camera_pronta' if pronta() else 'camera_sem_quadro', robo=nome, segundos=round(agora - desde, 1))
        self.esperando_camera[nome] = 'feito'
        return True

    def _passo_agentes(self, agora):
        """Agentes dos robôs seguem a área designada; o orquestrador decide o resto."""
        for nome, r in self.m.robos.items():
            if r.fase != L.LIVRE and nome not in self.sem_ponto:
                continue
            if not self._camera_ok(nome, agora):
                continue
            # Áreas da rota já esgotadas saem da frente.
            while r.area and not self.m.restantes(r.area) and r.fila:
                proxima = r.fila.pop(0)
                self.evento('area_seguinte', robo=nome, de=r.area, para=proxima)
                r.area = proxima
            if r.area and not self.m.restantes(r.area) and not r.fila:
                self.avisar(f'{nome} terminou a rota ({r.area}); segue ajudando nos pontos mais próximos')
                r.area = None
            tarefa = self.m.proxima_na_area(nome, agora)
            if tarefa is None:
                r.area, r.fila = None, []
                self._sem_pontos(nome)
                continue
            r.tarefa = tarefa
            self.exec[nome].navegar(tarefa.x, tarefa.y, tarefa.yaw)
            r.fase = L.BUSCANDO
            self.sem_ponto.discard(nome)
            self.avisou_sem_ponto.discard(nome)
            ponto = self.m.pontos[tarefa.ponto]
            self.evento('busca', robo=nome, ponto=ponto.indice, area=ponto.area, x=ponto.x, y=ponto.y)
            if r.area and not r.fila and len(self.m.restantes(r.area)) <= 2 and r.area not in self.quase:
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
    seguro = folga(mapa, cfg.geracao['raio_robo'])
    geodesia = Geodesia(mapa, seguro)
    distancias = Distancias(geodesia)
    areas = cfg.areas()
    m = L.Missao.criar(cfg, areas, alvos, visibilidade=mapa.visivel)
    m.distancia, m.estrategia = distancias, estrategia
    # R1: os lugares e as coordenadas ditas pelo operador precisam estar em área livre,
    # com a folga do robô e alcançável a partir das docas.
    acessivel = alcancaveis_das_docas(mapa, seguro, [r.aproximacao[:2] for r in m.robos.values()])
    m.ponto_invalido = lambda x, y: ponto_invalido(mapa, seguro, acessivel, x, y)
    ruins = {n: m.ponto_invalido(*l['pose'][:2]) for n, l in m.lugares.items()}
    ruins = {n: motivo for n, motivo in ruins.items() if motivo}
    if ruins:
        raise ValueError('Lugares inválidos: ' + '; '.join(f'{n} ({motivo})' for n, motivo in ruins.items()))
    distancias.preparar([(p.x, p.y) for p in m.pontos] + [r.aproximacao[:2] for r in m.robos.values()]
                        + [l['pose'][:2] for l in m.lugares.values()])
    return m, areas, mapa
