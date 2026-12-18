"""Decisões da missão, sem ROS: alocação, confirmação cruzada e prazo de retorno.

O coordenador ROS chama estes métodos com o relógio ROS e executa as tarefas
devolvidas. Assim a mesma lógica vale para simulação e robôs físicos, e pode
ser testada com pytest.
"""

from dataclasses import dataclass, field
from itertools import permutations
from math import atan2, cos, degrees, hypot, radians, sin

# Estados de um objeto, na ordem do enunciado.
NAO_ENCONTRADO = 'nao_encontrado'
LOCALIZADO = 'localizado'
EM_CONFIRMACAO = 'em_confirmacao'
CONCLUIDO = 'concluido'

# Um avistamento só vira evento novo se o objeto andou mais que isto (m).
MUDOU_DE_LUGAR = 0.5
# 18/12: dois do mesmo tipo ("duas garrafas") viram `garrafa` e `garrafa_2`. A visão diz só "garrafa"; a observação
# vai à já relatada a até MESMO_OBJETO m (a mesma garrafa vista de novo, de outro ângulo) ou, senão, à que falta achar.
MESMO_OBJETO = 1.5


def base(ident):
    """`garrafa_2` -> `garrafa`; o id do catálogo fica igual."""
    nome, _, n = ident.rpartition('_')
    return nome if nome and n.isdigit() else ident

# Fases de um robô.
NA_DOCA = 'na_doca'
SAINDO = 'saindo'
LIVRE = 'livre'
BUSCANDO = 'buscando'
CONFIRMANDO = 'confirmando'
RETORNANDO = 'retornando'
ACOPLANDO = 'acoplando'
ACOPLADO = 'acoplado'
PARADO = 'parado'              # parado por ordem, aguardando nova ação
EM_ORDEM = 'em_ordem'          # cumprindo ordem do operador (ir a um lugar); a rota fica guardada
AGUARDANDO = 'aguardando'      # área esgotada ou sem área, aguardando o orquestrador
FALHA = 'falha'
PASSAGEM = 0.5      # m: passar a menos disso de um ponto de busca cobre a vista dele

# Estratégias de busca, escolhidas na configuração ou na linha de comando.
#   proxima:  o robô livre vai ao ponto não visitado mais próximo.
#   gulosa:   como proxima, com penalidade perto dos destinos dos outros robôs.
#   llm:      o orquestrador (LLM) decide rotas de áreas, confirmações e retornos, com o
#             planejador conjunto como ferramenta; o agente do robô percorre cada área.
#   plano:    o mesmo, sem LLM: segue o planejador conjunto (linha de base da LLM).
#   particao: divide os pontos em uma região por robô no início; ao esgotar a
#             sua, o robô ajuda nas outras pela regra gulosa.
#   corredor: os `corredor.robos` robôs de doca mais perto da porta saem primeiro e varrem o
#             corredor do ponto mais longe da porta para ela; os outros ficam na sala. Quem
#             esgota a sua parte ajuda pela regra gulosa. Estudo de 09/12 (ronda e visão).
ESTRATEGIAS = ('llm', 'plano', 'proxima', 'gulosa', 'particao', 'corredor')

# Fases em que uma ordem do operador é aceita; nas demais o robô está saindo, na doca,
# voltando, acoplando ou em falha, e a ordem é recusada.
# O operador manda até em quem já volta à doca (02/12): a ordem dele é a mais importante.
ELEGIVEIS_ORDEM = (LIVRE, BUSCANDO, CONFIRMANDO, AGUARDANDO, PARADO, EM_ORDEM, RETORNANDO)

# Fases em que o sistema escolhe o robô para redirecionar a uma ordem por quantidade: quem
# confirma ou já cumpre ordem não é interrompido.
ELEGIVEIS_REDIRECIONAR = (LIVRE, BUSCANDO, AGUARDANDO, PARADO)

MAX_OBJETOS = 4               # o enunciado limita a até 4 objetos por rodada
LUGAR_DO_AVISTAMENTO = 2.0    # m: um avistamento leva o nome do lugar cadastrado mais perto, se houver


MAX_FALHAS_CONFIRMAR = 3


def setor_de(x, y, setores):
    """Primeiro setor (retângulo `x: [mín, máx]`, `y: [mín, máx]`; null = sem limite) que contém o ponto."""
    dentro = lambda v, faixa: (faixa[0] is None or v >= faixa[0]) and (faixa[1] is None or v < faixa[1])
    for s in setores:
        if dentro(x, s.get('x', [None, None])) and dentro(y, s.get('y', [None, None])):
            return s['nome']
    return None


@dataclass
class Ponto:
    indice: int
    area: str
    x: float
    y: float
    yaw: float
    visitado: bool = False
    reservado: str = None
    falhas: int = 0               # metas abortadas; com 2, o ponto é descartado
    adiado: bool = False          # falhou uma vez: só volta à busca quando não houver outro livre
    desistido: bool = False       # falhou duas vezes: fora da busca e fora da cobertura


@dataclass
class Objeto:
    id: str
    descricao: str
    estado: str = NAO_ENCONTRADO
    relato: dict = None          # robo, x, y, t do primeiro achado
    verificador: str = None
    confirmacao: dict = None
    tentativas: int = 0
    falharam: set = field(default_factory=set)   # robôs que não conseguiram confirmar
    falhas: dict = field(default_factory=dict)   # robô -> vezes que chegou ao ponto e não viu o objeto
    sem_deteccao: set = field(default_factory=set)   # robôs que chegaram ao ponto e não viram o objeto


@dataclass
class Tarefa:
    tipo: str                    # BUSCAR, CONFIRMAR, RETORNAR, ORDEM
    x: float
    y: float
    yaw: float
    ponto: int = None
    objeto: str = None
    inicio: float = 0.0
    chegadas_falsas: int = 0     # metas dadas como cumpridas com o robô longe do destino


@dataclass
class EstadoRobo:
    nome: str
    doca: tuple
    aproximacao: tuple
    fase: str = NA_DOCA
    pose: tuple = None           # (x, y, yaw em graus)
    tarefa: Tarefa = None
    falhas: int = 0               # tentativas de desacoplar
    tentativas_acoplar: int = 0
    pausa_ate: float = 0.0        # não inicia o Dock antes deste instante
    aguardando_doca: bool = False
    area: str = None              # área atribuída pelo orquestrador
    fila: list = field(default_factory=list)   # próximas áreas da rota decidida
    foco: str = 'fraca'           # força da preferência pela rota: fraca ou forte
    suspenso: dict = None         # rota guardada durante uma ordem: area, fila, foco
    ordem: dict = None            # ordem em curso: destino (rótulo) e limite de tempo (s)
    retido: bool = False          # segurado pelo operador (ordem ou "pare"): só outra ordem dele o tira


@dataclass
class Missao:
    robos: dict
    pontos: list
    objetos: dict
    tempo: dict
    tolerancia: float             # teto (m) da tolerância de confirmação de um par de relatos
    alcance: float
    inicio: float = None
    erro_base: float = 0.10       # m: erro da projeção a distância zero
    erro_por_m2: float = 0.02     # m por m² de distância: envelope dos erros medidos (E7)
    folga_amcl: float = 0.10      # m por robô: erro de localização, ainda não medido andando
    prioridade: list = field(default_factory=list)   # áreas preferidas, em ordem
    eventos: list = field(default_factory=list)
    visibilidade: object = None   # função (a, b) -> bool; None aceita qualquer ponto
    distancia: object = None      # função (a, b) -> metros pelo caminho; None usa linha reta
    estrategia: str = 'gulosa'
    regiao: dict = field(default_factory=dict)       # índice do ponto -> robô (particao)
    lugares: dict = field(default_factory=dict)      # nome -> {'descricao', 'pose': (x, y, yaw)}
    ponto_invalido: object = None  # função (x, y) -> motivo ou None; valida coordenadas do operador
    catalogo: dict = field(default_factory=dict)     # id -> descrição de todos os objetos possíveis
    avistamentos: dict = field(default_factory=dict) # id fora do pedido -> {robo, x, y, t, lugar}
    cores_vistas: dict = field(default_factory=dict) # id -> radical da última cor vista pela câmera (detectores.CORES)
    doca_por_operador: set = field(default_factory=set)  # robôs que o operador mandou à doca
    docas_vizinhas: float = 3.0   # m: docas mais próximas que isso acoplam uma de cada vez
    docas_coladas: float = 1.0    # m: docas mais próximas que isso também desacoplam uma de cada vez
    corredor: dict = field(default_factory=dict)     # porta: [x, y], y_max (corredor abaixo), robos
    sem_confirmacao: bool = False  # só em ensaio de um robô (ensaio.sem_confirmacao): achado já conclui
    setores: list = field(default_factory=list)      # geracao.setores: a confirmação fica no setor do objeto
    repetir_pontos: bool = False   # com a config: ligado, salvo ensaio.repetir_pontos: false; sem achar tudo, nova volta nos pontos

    # ---------- construção ----------

    @classmethod
    def criar(cls, cfg, areas, alvos, visibilidade=None):
        robos = {}
        for r in cfg.robos:
            x, y, yaw = r.doca
            ax = x - r.aproximacao * cos(radians(yaw))
            ay = y - r.aproximacao * sin(radians(yaw))
            robos[r.nome] = EstadoRobo(r.nome, r.doca, (ax, ay, yaw), pose=r.doca)
        pontos = [Ponto(i, area, *p) for i, (area, p) in
                  enumerate((a, p) for a, lista in areas.items() for p in lista)]
        objetos = {a: Objeto(a, cfg.catalogo[base(a)]) for a in alvos}
        return cls(robos, pontos, objetos, dict(cfg.tempo),
                   float(cfg.confirmacao['tolerancia']), float(cfg.percepcao['alcance']),
                   erro_base=float(cfg.confirmacao.get('erro_base', 0.10)),
                   erro_por_m2=float(cfg.confirmacao.get('erro_por_m2', 0.02)),
                   folga_amcl=float(cfg.confirmacao.get('folga_amcl', 0.10)),
                   visibilidade=visibilidade, lugares=dict(getattr(cfg, 'lugares', None) or {}),
                   catalogo=dict(cfg.catalogo),
                   docas_vizinhas=float((getattr(cfg, 'acoplamento', None) or {}).get('docas_vizinhas', 3.0)),
                   docas_coladas=float((getattr(cfg, 'acoplamento', None) or {}).get('docas_coladas', 1.0)),
                   corredor=dict(getattr(cfg, 'corredor', None) or {}),
                   sem_confirmacao=bool((getattr(cfg, 'ensaio', None) or {}).get('sem_confirmacao')),
                   repetir_pontos=bool((getattr(cfg, 'ensaio', None) or {}).get('repetir_pontos', True)),
                   setores=list((getattr(cfg, 'geracao', None) or {}).get('setores') or []))

    def registrar(self, agora, tipo, **dados):
        inicio = agora if self.inicio is None else self.inicio
        evento = {'t': round(agora - inicio, 2), 'evento': tipo, **dados}
        self.eventos.append(evento)
        return evento

    # ---------- tempo ----------

    def restante(self, agora):
        return self.tempo['limite'] - (agora - self.inicio)

    def metros(self, a, b):
        if self.distancia is not None:
            return self.distancia(a[:2], b[:2])
        return hypot(b[0] - a[0], b[1] - a[1])

    def estimar(self, a, b):
        """Segundos de navegação entre dois pontos (x, y)."""
        return self.metros(a, b) * self.tempo['fator_caminho'] / self.tempo['velocidade']

    def particionar(self, iteracoes=30):
        """Uma região contígua por robô (k-means nos pontos), ligada ao robô de doca mais próxima."""
        nomes = list(self.robos)
        k = len(nomes)
        pts = [(p.x, p.y) for p in self.pontos]
        centros = [pts[int(i * (len(pts) - 1) / max(1, k - 1))] for i in range(k)]
        for _ in range(iteracoes):
            grupos = [[] for _ in range(k)]
            for i, (x, y) in enumerate(pts):
                grupos[min(range(k), key=lambda j: hypot(x - centros[j][0], y - centros[j][1]))].append(i)
            novos = [(sum(pts[i][0] for i in g) / len(g), sum(pts[i][1] for i in g) / len(g)) if g
                     else centros[j] for j, g in enumerate(grupos)]
            if novos == centros:
                break
            centros = novos
        # Associa regiões a robôs minimizando a soma das distâncias doca → centro.
        melhor = min(permutations(range(k)), key=lambda perm: sum(
            self.metros(self.robos[nomes[j]].doca, centros[perm[j]]) for j in range(k)))
        self.regiao = {i: nomes[j] for j in range(k) for i in grupos[melhor[j]]}

    def custo_retorno(self, robo, de=None):
        """Ida à aproximação e acoplamento. Com docas coladas, soma a espera pelos vizinhos, que
        acoplam um de cada vez (em 02/12 um robô acoplou 22 s depois do prazo esperando a vez)."""
        r = self.robos[robo]
        coladas = sum(hypot(r.doca[0] - o.doca[0], r.doca[1] - o.doca[1]) < self.docas_coladas
                      for o in self.robos.values() if o.nome != robo)
        return self.estimar(de or r.pose, r.aproximacao) + self.tempo['acoplar'] * (1 + coladas)

    def cabe(self, robo, destino, agora):
        """A tarefa até `destino` e a volta à doca cabem no tempo restante, com margem. Religada em
        09/12: os três têm de estar nas docas até o limite, tenham ou não terminado a busca."""
        r = self.robos[robo]
        gasto = self.estimar(r.pose, destino) + self.custo_retorno(robo, destino)
        return gasto + self.tempo['margem'] <= self.restante(agora)

    def precisa_voltar(self, robo, agora):
        return self.custo_retorno(robo) + self.tempo['margem'] >= self.restante(agora)

    def ordem_saida(self):
        """Robôs na ordem de desacoplar: com `corredor`, o de doca mais perto da porta primeiro."""
        if not self.corredor:
            return list(self.robos)
        porta = tuple(self.corredor['porta'])
        return sorted(self.robos, key=lambda n: self.metros(self.robos[n].doca, porta))

    def no_corredor(self, p):
        return p.y < self.corredor['y_max']

    # ---------- alocação ----------

    def _livre(self, p):
        return not (p.visitado or p.reservado or p.adiado)

    def _readmitir_adiados(self):
        """Sem outro ponto livre, os adiados voltam à busca (2ª tentativa, de quem estiver mais perto)."""
        if not any(self._livre(p) for p in self.pontos):
            for p in self.pontos:
                p.adiado = False

    def _nova_volta(self, agora):
        """Com repetir_pontos (padrão da config): todos os pontos visitados e objeto pedido ainda pendente,
        os pontos voltam à busca (menos os desistidos). O prazo continua mandando voltar à doca.

        E21 (15/12): um ponto com um robô em cima não volta. Ele contaria como visto de novo no passo
        seguinte (atualizar_pose) e voltaria em laço: no ensaio, 2.393 metas iguais com um ponto só."""
        if not self.repetir_pontos or not self.pendentes() or any(self._livre(p) or p.reservado for p in self.pontos):
            return
        voltam = [p for p in self.pontos if not p.desistido and not self._robo_em_cima(p)]
        if not voltam:
            return
        for p in voltam:
            p.visitado = False
        self.registrar(agora, 'nova_volta', pontos=len(voltam))

    def _robo_em_cima(self, p):
        return any(r.pose and hypot(p.x - r.pose[0], p.y - r.pose[1]) < PASSAGEM for r in self.robos.values())

    def proxima_busca(self, robo, agora):
        """Ponto de observação de menor custo que ainda cabe no prazo, ou None."""
        self._readmitir_adiados()
        self._nova_volta(agora)
        r = self.robos[robo]
        outros = [o.tarefa for o in self.robos.values() if o.nome != robo and o.tarefa]
        if self.estrategia == 'particao' and not self.regiao:
            self.particionar()
        propria = self.estrategia == 'particao' and any(
            self._livre(p) and self.regiao.get(p.indice) == robo for p in self.pontos)
        lado = None                    # corredor: True/False limita ao corredor ou à sala
        if self.estrategia == 'corredor':
            livres = [p for p in self.pontos if self._livre(p) and self.cabe(robo, (p.x, p.y), agora)]
            no_corredor = robo in self.ordem_saida()[:int(self.corredor['robos'])]
            if no_corredor and any(self.no_corredor(p) for p in livres):
                porta = tuple(self.corredor['porta'])
                melhor = max((p for p in livres if self.no_corredor(p)),
                             key=lambda p: self.metros(porta, (p.x, p.y)))
                melhor.reservado = robo
                return Tarefa('BUSCAR', melhor.x, melhor.y, melhor.yaw, ponto=melhor.indice, inicio=agora)
            if not no_corredor and any(not self.no_corredor(p) for p in livres):
                lado = False
        melhor, custo_melhor = None, None
        for p in self.pontos:
            if not self._livre(p):
                continue
            if propria and self.regiao.get(p.indice) != robo:
                continue
            if lado is not None and self.no_corredor(p) != lado:
                continue
            custo = self.estimar(r.pose, (p.x, p.y))
            # Afastar dos destinos dos outros robôs reduz cobertura repetida.
            if self.estrategia != 'proxima':
                for t in outros:
                    d = hypot(p.x - t.x, p.y - t.y)
                    if d < 2 * self.alcance:
                        custo += (2 * self.alcance - d) * 10
            if p.area in self.prioridade:
                custo *= 0.5 + 0.1 * self.prioridade.index(p.area)
            if custo_melhor is None or custo < custo_melhor:
                if self.cabe(robo, (p.x, p.y), agora):
                    melhor, custo_melhor = p, custo
        if melhor is None:
            return None
        melhor.reservado = robo
        return Tarefa('BUSCAR', melhor.x, melhor.y, melhor.yaw, ponto=melhor.indice, inicio=agora)

    def restantes(self, area):
        return [p for p in self.pontos if p.area == area and not p.visitado]

    # Penalidades do agente (s equivalentes) para pontos fora da área atual. A rota do
    # orquestrador é preferência, não cerca: fora dela o robô ajuda em vez de ficar parado.
    # No avaliador (maze, alvos sorteados), preferência forte reduziu objetos concluídos
    # (3,60 contra 3,83); por isso o padrão é fraco e o foco forte fica para quando a LLM
    # tem motivo semântico (pista do operador, área provável do objeto).
    PREFERENCIA = {'fraca': (0.0, 10.0), 'forte': (25.0, 90.0)}   # (por posição na fila, fora)

    def proxima_na_area(self, robo, agora):
        """Agente do robô: próximo ponto, preferindo a área atual e depois a fila da rota.

        Custo = tempo até o ponto + penalidade da área (PREFERENCIA, conforme o foco dado pelo
        orquestrador) + afastamento dos destinos dos outros robôs. Só aceita pontos
        cuja ida e volta caibam no prazo.
        """
        self._readmitir_adiados()
        self._nova_volta(agora)
        r = self.robos[robo]
        rota = ([r.area] if r.area else []) + list(r.fila)
        por_fila, fora = self.PREFERENCIA[r.foco]
        outros = [o.tarefa for o in self.robos.values() if o.nome != robo and o.tarefa]
        melhor, custo_melhor = None, None
        for p in self.pontos:
            if not self._livre(p):
                continue
            if p.area in rota:
                custo = por_fila * rota.index(p.area)
            else:
                custo = fora if rota else 0.0
            custo += self.estimar(r.pose, (p.x, p.y))
            for t in outros:
                d = hypot(p.x - t.x, p.y - t.y)
                if d < 2 * self.alcance:
                    custo += (2 * self.alcance - d) * 10
            if (custo_melhor is None or custo < custo_melhor) and self.cabe(robo, (p.x, p.y), agora):
                melhor, custo_melhor = p, custo
        if melhor is None:
            return None
        melhor.reservado = robo
        return Tarefa('BUSCAR', melhor.x, melhor.y, melhor.yaw, ponto=melhor.indice, inicio=agora)

    def atualizar_pose(self, robo, x, y, yaw):
        self.robos[robo].pose = (x, y, yaw)
        # Passar perto de um ponto também cobre a vista dele.
        for p in self.pontos:
            if not p.visitado and hypot(p.x - x, p.y - y) < PASSAGEM:
                p.visitado = True

    def liberar_ponto(self, tarefa, visitado):
        if tarefa and tarefa.ponto is not None:
            p = self.pontos[tarefa.ponto]
            p.reservado = None
            p.visitado = p.visitado or visitado

    def falhou_ponto(self, tarefa):
        """Registra uma meta abortada. Devolve True quando o ponto é descartado.

        1ª falha: o ponto fica para depois dos outros livres, para o robô não insistir nele em seguida.
        2ª falha: sai da busca como inalcançável e não conta como visto na cobertura."""
        p = self.pontos[tarefa.ponto]
        p.reservado = None
        p.falhas += 1
        if p.falhas >= 2:
            p.visitado = p.desistido = True
            p.adiado = False
            return True
        p.adiado = True
        return False

    # ---------- observações e confirmação ----------

    def erro_estimado(self, distancia):
        """Erro (m) esperado na posição projetada de um objeto visto a `distancia` m do robô.
        Sem distância, vale o pior caso: o alcance da percepção."""
        d = self.alcance if distancia is None else distancia
        return self.erro_base + self.erro_por_m2 * d * d

    def tolerancia_do_par(self, distancia_a, distancia_b):
        """Distância máxima (m) entre dois relatos para confirmar: a soma dos erros estimados de
        cada um mais a folga do AMCL dos dois robôs, limitada ao teto `tolerancia`."""
        soma = self.erro_estimado(distancia_a) + self.erro_estimado(distancia_b) + 2 * self.folga_amcl
        return min(soma, self.tolerancia)

    def instancia(self, objeto, x, y):
        """Qual dos objetos do tipo `objeto` (id do catálogo, como a visão manda) foi visto em (x, y)."""
        mesmos = [o for o in self.objetos.values() if base(o.id) == objeto]
        if len(mesmos) < 2:
            return objeto
        relatados = [(hypot(x - o.relato['x'], y - o.relato['y']), o.id) for o in mesmos if o.relato]
        perto = [r for r in relatados if r[0] <= MESMO_OBJETO]
        if perto:
            return min(perto)[1]
        livre = next((o.id for o in mesmos if o.estado == NAO_ENCONTRADO), None)
        return livre or min(relatados)[1]

    def observar(self, robo, objeto, x, y, agora, distancia=None):
        """Processa uma observação; `distancia` (m, robô até o objeto) dá o erro do relato.
        Devolve o evento gerado, ou None se ignorada."""
        alvo = self.objetos.get(objeto)
        if alvo is None and objeto in self.catalogo:
            return self.avistar(robo, objeto, x, y, agora, distancia)
        if alvo is None or alvo.estado == CONCLUIDO:
            return None
        if alvo.estado == NAO_ENCONTRADO:
            alvo.estado = LOCALIZADO
            alvo.relato = {'robo': robo, 'x': x, 'y': y, 't': agora, 'distancia': distancia}
            if self.sem_confirmacao:
                # Ensaio de um robô só: não há outro para confirmar, o próprio achado conclui.
                alvo.estado = CONCLUIDO
                alvo.confirmacao = dict(alvo.relato)
                return self.registrar(agora, 'concluido', objeto=objeto, robo=robo, x=round(x, 2), y=round(y, 2),
                                      relato=robo, sem_confirmacao=True)
            return self.registrar(agora, 'localizado', objeto=objeto, robo=robo, x=round(x, 2), y=round(y, 2))
        if robo == alvo.relato['robo']:
            return None
        tolerancia = self.tolerancia_do_par(alvo.relato.get('distancia'), distancia)
        distancia_pontos = hypot(x - alvo.relato['x'], y - alvo.relato['y'])
        if distancia_pontos > tolerancia:
            return self.registrar(agora, 'divergente', objeto=objeto, robo=robo,
                                  distancia=round(distancia_pontos, 2), tolerancia=round(tolerancia, 2))
        alvo.estado = CONCLUIDO
        alvo.confirmacao = {'robo': robo, 'x': x, 'y': y, 't': agora}
        return self.registrar(agora, 'concluido', objeto=objeto, robo=robo, distancia=round(distancia_pontos, 2),
                              tolerancia=round(tolerancia, 2), relato=alvo.relato['robo'])

    def lugar_proximo(self, x, y):
        """Nome do lugar cadastrado mais perto de (x, y), a até LUGAR_DO_AVISTAMENTO m, ou None."""
        perto = [(hypot(l['pose'][0] - x, l['pose'][1] - y), nome) for nome, l in self.lugares.items()]
        perto = [(d, nome) for d, nome in perto if d <= LUGAR_DO_AVISTAMENTO]
        return min(perto)[1] if perto else None

    def avistar(self, robo, objeto, x, y, agora, distancia=None):
        """Guarda a observação de um objeto do catálogo que não está no pedido (sem mudar o
        estado de nenhum objeto da missão). Só gera evento quando é novo ou mudou de lugar."""
        antes = self.avistamentos.get(objeto)
        lugar = self.lugar_proximo(x, y)
        mudou = antes is None or hypot(x - antes['x'], y - antes['y']) > MUDOU_DE_LUGAR
        self.avistamentos[objeto] = {'robo': robo, 'x': x, 'y': y, 't': agora, 'lugar': lugar, 'distancia': distancia}
        if not mudou:
            return None
        return self.registrar(agora, 'avistado', objeto=objeto, robo=robo, x=round(x, 2), y=round(y, 2),
                              lugar=lugar)

    def acrescentar(self, objeto, agora):
        """Põe um objeto do catálogo na missão. Com avistamento guardado, ele entra `localizado`
        (origem: avistamento) e a confirmação segue a regra de sempre, por outro robô."""
        novo = Objeto(objeto, self.catalogo[base(objeto)])
        self.objetos[objeto] = novo
        visto = self.avistamentos.pop(objeto, None)
        if visto:
            novo.estado = LOCALIZADO
            novo.relato = {'robo': visto['robo'], 'x': visto['x'], 'y': visto['y'], 't': visto['t'],
                           'distancia': visto.get('distancia'), 'origem': 'avistamento'}
        self.registrar(agora, 'pedido_acrescentado', objeto=objeto, origem='avistamento' if visto else 'busca',
                       robo=visto['robo'] if visto else None, lugar=visto['lugar'] if visto else None)
        return novo

    def substituivel(self, objeto):
        """Só um objeto ainda não encontrado pode sair da missão."""
        alvo = self.objetos.get(objeto)
        return alvo is not None and alvo.estado == NAO_ENCONTRADO

    def substituir(self, sai, agora):
        del self.objetos[sai]
        self.registrar(agora, 'objeto_substituido', objeto=sai)

    def pose_de_verificacao(self, alvo, robo):
        """Ponto de observação ao alcance e com visada para o alvo, mais perto do verificador."""
        return self.pose_para_ver(alvo.relato['x'], alvo.relato['y'], robo)

    def pose_para_ver(self, ox, oy, robo):
        """Ponto de observação ao alcance e com visada para (ox, oy), mais perto de `robo`, de frente
        para ele. Serve à confirmação e à ordem "vá até a mochila" (o objeto é obstáculo).

        Só pontos do setor do objeto (geracao.setores), se ele cair num. 18/12: a garrafa no corredor, encostada
        na parede da sala, caía numa célula ocupada; a visada falhava para todos os pontos e o recuo de 1 m pôs o
        robot3 dentro da sala, do outro lado da parede, 3 vezes. Objeto na parede: no setor, mesmo sem visada."""
        r = self.robos[robo]
        setor = setor_de(ox, oy, self.setores)
        perto = [p for p in self.pontos if (setor is None or p.area == setor)
                 and 0.5 <= hypot(p.x - ox, p.y - oy) <= 0.8 * self.alcance]
        candidatos = [(self.estimar(r.pose, (p.x, p.y)), p) for p in perto
                      if self.visibilidade is None or self.visibilidade((p.x, p.y), (ox, oy))]
        if not candidatos and setor is not None:
            candidatos = [(self.estimar(r.pose, (p.x, p.y)), p) for p in perto]
        if candidatos:
            p = min(candidatos, key=lambda c: c[0])[1]
            x, y = p.x, p.y
        else:
            # Sem ponto adequado: recuar 1 m na direção do verificador.
            ang = atan2(r.pose[1] - oy, r.pose[0] - ox)
            x, y = ox + cos(ang), oy + sin(ang)
        return x, y, degrees(atan2(oy - y, ox - x))

    def escolher_verificador(self, objeto, agora):
        """Robô diferente do que relatou, disponível e com tempo para ir e voltar."""
        alvo = self.objetos[objeto]
        opcoes = []
        for r in self.robos.values():
            if r.nome not in self.candidatos_confirmacao(objeto) or r.fase not in (LIVRE, BUSCANDO, AGUARDANDO):
                continue
            x, y, yaw = self.pose_de_verificacao(alvo, r.nome)
            if self.cabe(r.nome, (x, y), agora):
                opcoes.append((self.estimar(r.pose, (x, y)), r.nome, (x, y, yaw)))
        if not opcoes:
            return None
        _, nome, (x, y, yaw) = min(opcoes)
        alvo.estado, alvo.verificador = EM_CONFIRMACAO, nome
        alvo.tentativas += 1
        self.registrar(agora, 'verificacao', objeto=objeto, robo=nome, x=round(x, 2), y=round(y, 2))
        return nome, Tarefa('CONFIRMAR', x, y, yaw, objeto=objeto, inicio=agora)

    def confirmacao_falhou(self, objeto, agora, motivo, excluir=None):
        """Volta o objeto a localizado. `excluir`: robô que não conseguiu confirmar e não deve
        ser escolhido de novo para este objeto enquanto houver outro disponível."""
        alvo = self.objetos[objeto]
        if alvo.estado == EM_CONFIRMACAO:
            alvo.estado, alvo.verificador = LOCALIZADO, None
            if excluir:
                alvo.falharam.add(excluir)
                alvo.falhas[excluir] = alvo.falhas.get(excluir, 0) + 1
            self.registrar(agora, 'reavaliacao', objeto=objeto, motivo=motivo, tentativas=alvo.tentativas,
                           excluido=excluir)

    def escolher_robos(self, n, destino, agora, excluir=()):
        """Os `n` robôs elegíveis de menor custo de ida a `destino` (x, y), cuja ida, volta à doca
        e acoplamento cabem no prazo. Os não escolhidos não mudam de tarefa."""
        opcoes = sorted((self.estimar(r.pose, destino), r.nome) for r in self.robos.values()
                        if r.fase in ELEGIVEIS_REDIRECIONAR and r.nome not in excluir
                        and self.cabe(r.nome, destino, agora))
        return [nome for _, nome in opcoes[:n]]

    def sem_deteccao(self, objeto, robo, agora):
        """`robo` chegou ao ponto de verificação e não viu o objeto. Com dois robôs diferentes nessa
        situação, o relato era falso: o objeto volta a `nao_encontrado`. Devolve True se retirou."""
        alvo = self.objetos[objeto]
        alvo.sem_deteccao.add(robo)
        if len(alvo.sem_deteccao) < 2 or alvo.estado == CONCLUIDO:
            return False
        antigo = alvo.relato
        robos = sorted(alvo.sem_deteccao)
        alvo.estado, alvo.relato, alvo.verificador = NAO_ENCONTRADO, None, None
        alvo.falharam, alvo.sem_deteccao, alvo.tentativas, alvo.falhas = set(), set(), 0, {}
        self.registrar(agora, 'retratado', objeto=objeto, robos=robos,
                       relato=[antigo['robo'], round(antigo['x'], 2), round(antigo['y'], 2)] if antigo else None)
        return True

    def devolver_confirmacao(self, objeto, agora, motivo):
        """Volta o objeto a localizado sem penalizar o verificador (a confirmação foi
        interrompida por ordem do operador, não falhou)."""
        alvo = self.objetos[objeto]
        if alvo.estado == EM_CONFIRMACAO:
            alvo.estado, alvo.verificador = LOCALIZADO, None
            self.registrar(agora, 'confirmacao_devolvida', objeto=objeto, motivo=motivo)

    def candidatos_confirmacao(self, objeto):
        """Robôs que podem confirmar: não o que localizou; evita os que já falharam, se houver outros.
        Quem falhou MAX_FALHAS_CONFIRMAR vezes sai de vez: repetir a visita ao mesmo ponto não muda o
        resultado (10/12: o robot1 voltou 13 vezes ao mesmo ponto, parado, e o objeto ficou sem confirmar)."""
        alvo = self.objetos[objeto]
        todos = [r.nome for r in self.robos.values() if r.nome != alvo.relato['robo']
                 and alvo.falhas.get(r.nome, 0) < MAX_FALHAS_CONFIRMAR]
        preferidos = [n for n in todos if n not in alvo.falharam]
        return preferidos or todos

    # ---------- resumo ----------

    def pendentes(self):
        return [o for o in self.objetos.values() if o.estado != CONCLUIDO]

    def resumo(self, agora):
        return {
            'tempo': round(agora - self.inicio, 1) if self.inicio is not None else 0.0,
            'restante': round(self.restante(agora), 1) if self.inicio is not None else self.tempo['limite'],
            'objetos': {o.id: o.estado for o in self.objetos.values()},
            'robos': {r.nome: r.fase for r in self.robos.values()},
            'cobertura': round(sum(p.visitado and not p.desistido for p in self.pontos) / max(1, len(self.pontos)), 3),
            'desistidos': sum(p.desistido for p in self.pontos),
        }
