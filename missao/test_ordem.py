"""Testes da ordem do operador ("robotN, vá até X"): interpretador e ciclo com executores falsos."""

from types import SimpleNamespace

from missao import logica as L
from missao import orquestrador as O
from missao.ciclo import Ciclo
from missao.config import Robo
from missao.ordem import EXECUTADO, Ordem, interpretar
from missao.test_ciclo import Falso

ROBOS = ['robot1', 'robot2', 'robot3']
LUGARES = {'ponto_leste': {}, 'geladeira': {}, 'ponto_noroeste': {}}


# ---------- interpretador ----------

def test_ir_a_lugar_cadastrado():
    o = interpretar('robot1, pare tudo e vá até a geladeira', ROBOS, LUGARES)
    assert (o.tipo, o.robos, o.destino) == ('ir', ('robot1',), ('lugar', 'geladeira'))


def test_lugar_com_espaco_e_sem_acento():
    o = interpretar('Mande o robot2 para o PONTO LESTE', ROBOS, LUGARES)
    assert o.destino == ('lugar', 'ponto_leste')


def test_coordenadas_nas_duas_formas():
    assert interpretar('robot1 vá até x=3 y=5', ROBOS, LUGARES).destino == ('xy', 3.0, 5.0)
    assert interpretar('robot3, leve para (-2,5; 4)', ROBOS, LUGARES).destino == ('xy', -2.5, 4.0) \
        or interpretar('robot3, leve para (-2.5, 4)', ROBOS, LUGARES).destino == ('xy', -2.5, 4.0)


def test_varios_robos_nomeados():
    o = interpretar('robot1 e robot3 vão para a geladeira', ROBOS, LUGARES)
    assert o.robos == ('robot1', 'robot3')


def test_cancelar_ordem():
    o = interpretar('robot1, cancele a ordem', ROBOS, LUGARES)
    assert (o.tipo, o.robos) == ('cancelar', ('robot1',))
    assert interpretar('volte à operação', ROBOS, LUGARES).robos == ()


def test_destino_desconhecido_vira_ordem_sem_destino():
    o = interpretar('robot1, vá até a lua', ROBOS, LUGARES)
    assert (o.tipo, o.destino) == ('ir', None)


def test_frases_que_ficam_com_a_llm():
    assert interpretar('volte para a doca', ROBOS, LUGARES) is None           # sem robô nem plural
    assert interpretar('robot1, onde você está?', ROBOS, LUGARES) is None
    assert interpretar('vá até a geladeira', ROBOS, LUGARES) is None          # sem robô
    assert interpretar('robot9, vá até a geladeira', ROBOS, LUGARES) is None  # robô inexistente
    assert interpretar('encontre a garrafa amarela', ROBOS, LUGARES) is None


# ---------- ciclo ----------

def montar(tolerancia=0.5, tres=False):
    cfg = SimpleNamespace(
        robos=[Robo('robot1', (0.0, 0.0, 0.0), 0.6), Robo('robot2', (0.0, 3.0, 0.0), 0.6),
               *([Robo('robot3', (0.0, 6.0, 0.0), 0.6)] if tres else [])],
        tempo={'limite': 600, 'margem': 30, 'velocidade': 0.2, 'fator_caminho': 1.0, 'acoplar': 20},
        confirmacao={'tolerancia': tolerancia}, percepcao={'alcance': 2.0},
        catalogo={'garrafa': 'garrafa amarela', 'caneca': 'caneca branca', 'bola': 'bola verde',
                  'caixa': 'caixa vermelha', 'cone': 'cone laranja', 'mochila': 'mochila azul'},
        lugares={'ponto_leste': {'descricao': 'leste', 'pose': (10.0, 0.0, 0.0)},
                 'longe': {'descricao': 'longe demais', 'pose': (500.0, 0.0, 0.0)}})
    m = L.Missao.criar(cfg, {'A1': [(2.0, 0.0, 0.0), (4.0, 0.0, 0.0)], 'A2': [(2.0, 6.0, 0.0)],
                           'A3': [(8.0, 0.0, 0.0)]}, ['garrafa'])
    m.inicio, m.estrategia = 0.0, 'llm'
    for r in m.robos.values():
        r.fase = L.LIVRE
    relogio, respostas = {'t': 0.0}, []
    ex = {nome: Falso() for nome in m.robos}
    c = Ciclo(m, ex, lambda: relogio['t'], imprimir=False, sincrono=True, catalogo=cfg.catalogo,
              orquestrar=lambda *a: ([], ''), ao_responder=lambda texto, para=None: respostas.append(texto))
    return m, c, ex, relogio, respostas


def buscando(m, c, nome='robot1'):
    """Põe o robô em busca num ponto de A1, com a rota A1 → A2 decidida."""
    r = m.robos[nome]
    r.area, r.fila, r.foco = 'A1', ['A2'], 'forte'
    r.tarefa = m.proxima_na_area(nome, 0.0)
    r.fase = L.BUSCANDO
    return r


def eventos(m, tipo):
    return [e for e in m.eventos if e['evento'] == tipo]


def test_ordem_aceita_guarda_a_rota_e_solta_o_ponto():
    m, c, ex, _, respostas = montar()
    r = buscando(m, c)
    ponto = r.tarefa.ponto
    c.comando('robot1, pare tudo e vá até o ponto_leste')
    assert r.fase == L.EM_ORDEM and r.tarefa.tipo == 'ORDEM' and (r.tarefa.x, r.tarefa.y) == (10.0, 0.0)
    assert r.suspenso == {'area': 'A1', 'fila': ['A2'], 'foco': 'forte'}
    assert m.pontos[ponto].reservado is None
    assert ex['robot1'].ordens == ['cancelar', 'navegar']
    assert eventos(m, 'ordem_aceita') and 'robot1 vai para ponto_leste' in respostas[-1]


def test_chegada_devolve_o_robo_a_mesma_rota():
    m, c, ex, _, respostas = montar()
    r = buscando(m, c)
    c.comando('robot1, vá até o ponto_leste')
    r.pose = (10.0, 0.0, 0.0)                         # chegou de verdade ao ponto_leste
    ex['robot1'].resultado = (1, 'navegar', True, 4)
    c.passo()
    assert eventos(m, 'ordem_concluida')
    assert r.suspenso is None and r.ordem is None
    assert (r.area, r.fila, r.foco) == ('A1', ['A2'], 'forte')
    assert r.fase == L.BUSCANDO                      # o agente já pegou o próximo ponto da área
    assert 'chegou ao destino' in respostas[-1]


def test_cancelar_volta_a_rota_guardada():
    m, c, ex, _, _ = montar()
    r = buscando(m, c)
    c.comando('robot1, vá até x=6 y=0')
    c.comando('robot1, cancele a ordem')
    assert eventos(m, 'ordem_cancelada')
    assert r.fase == L.LIVRE and r.area == 'A1' and r.fila == ['A2']
    assert ex['robot1'].ordens[-1] == 'cancelar'


def test_falha_da_navegacao_volta_a_operacao_e_informa():
    m, c, ex, _, respostas = montar()
    r = buscando(m, c)
    c.comando('robot1, vá até o ponto_leste')
    ex['robot1'].resultado = (1, 'navegar', False, 6)
    c.passo()
    assert eventos(m, 'ordem_falhou')[0]['status'] == 6
    assert r.area == 'A1' and 'não chegou' in respostas[-1]


def test_ordem_que_passa_do_tempo_maximo_expira():
    m, c, ex, relogio, _ = montar()
    r = buscando(m, c)
    c.comando('robot1, vá até o ponto_leste')
    limite = r.ordem['limite']
    relogio['t'] = limite - 1
    c.passo()
    assert r.fase == L.EM_ORDEM
    relogio['t'] = limite + 1
    c.passo()
    assert eventos(m, 'ordem_expirada') and r.fase != L.EM_ORDEM and r.area == 'A1'


def test_recusa_se_nao_cabe_no_prazo_e_nao_mexe_no_robo():
    m, c, ex, _, respostas = montar()
    r = buscando(m, c)
    tarefa = r.tarefa
    c.comando('robot1, vá até longe')
    assert r.fase == L.BUSCANDO and r.tarefa is tarefa and 'não cabem no prazo' in respostas[-1]
    assert ex['robot1'].ordens == [] and eventos(m, 'ordem_recusada')


def test_recusa_se_o_robo_esta_acoplado_ou_voltando():
    m, c, ex, _, respostas = montar()
    for fase in (L.ACOPLADO, L.RETORNANDO, L.SAINDO):
        m.robos['robot1'].fase = fase
        c.comando('robot1, vá até o ponto_leste')
        assert m.robos['robot1'].fase == fase and f'está {fase}' in respostas[-1]
    assert ex['robot1'].ordens == []


def test_destino_desconhecido_lista_os_lugares_e_nao_move():
    m, c, ex, _, respostas = montar()
    r = buscando(m, c)
    c.comando('robot1, vá até a lua')
    assert r.fase == L.BUSCANDO and 'ponto_leste' in respostas[-1] and ex['robot1'].ordens == []


def test_coordenadas_so_valem_em_area_livre():
    m, c, ex, _, respostas = montar()
    r = buscando(m, c)
    m.ponto_invalido = lambda x, y: 'perto demais de um obstáculo' if x > 5 else None
    c.comando('robot1, vá até x=8 y=0')
    assert r.fase == L.BUSCANDO and 'perto demais de um obstáculo' in respostas[-1]
    c.comando('robot1, vá até x=3 y=0')
    assert r.fase == L.EM_ORDEM and r.ordem['destino'] == '(3, 0)'


def test_antes_da_missao_recusa():
    m, c, ex, _, respostas = montar()
    m.inicio = None
    c.comando('robot1, vá até o ponto_leste')
    assert 'ainda não começou' in respostas[-1] and ex['robot1'].ordens == []


def test_ordem_nova_nao_sobrescreve_a_rota_guardada():
    m, c, ex, _, _ = montar()
    r = buscando(m, c)
    c.comando('robot1, vá até o ponto_leste')
    c.comando('robot1, vá até x=3 y=0')
    assert r.suspenso == {'area': 'A1', 'fila': ['A2'], 'foco': 'forte'}
    assert r.ordem['destino'] == '(3, 0)'


def test_ordem_interrompe_confirmacao_sem_penalizar_o_verificador():
    m, c, ex, _, _ = montar()
    alvo = m.objetos['garrafa']
    alvo.estado, alvo.relato = L.LOCALIZADO, {'robo': 'robot1', 'x': 5.0, 'y': 1.0, 't': 0.0}
    r = m.robos['robot2']
    c._designar_confirmacao('robot2', 'garrafa', 0.0)
    assert alvo.estado == L.EM_CONFIRMACAO and r.fase == L.CONFIRMANDO
    c.comando('robot2, vá até o ponto_leste')
    assert alvo.estado == L.LOCALIZADO and alvo.verificador is None and 'robot2' not in alvo.falharam
    assert eventos(m, 'confirmacao_devolvida') and r.fase == L.EM_ORDEM


def test_prazo_manda_o_robo_em_ordem_para_a_doca():
    m, c, ex, relogio, respostas = montar()
    r = buscando(m, c)
    c.comando('robot1, vá até o ponto_leste')
    relogio['t'] = 560.0
    c.passo()
    assert eventos(m, 'ordem_abandonada') and r.fase == L.RETORNANDO
    assert r.suspenso is None and r.ordem is None


def test_outro_robo_nao_e_tocado_pela_ordem():
    m, c, ex, _, _ = montar()
    outro = buscando(m, c, 'robot2')
    tarefa = outro.tarefa
    buscando(m, c, 'robot1')
    c.comando('robot1, vá até o ponto_leste')
    assert outro.fase == L.BUSCANDO and outro.tarefa is tarefa and ex['robot2'].ordens == []


def test_orquestrador_nao_mexe_em_robo_em_ordem():
    m, c, ex, _, _ = montar()
    buscando(m, c)
    c.comando('robot1, vá até o ponto_leste')
    acao = O.Acao('planejar', 'robot1', rota=('A2',))
    assert 'cumprindo ordem' in O.validar(m, acao, 0.0)


# ---------- ordem por quantidade (O14) ----------

def test_quantidade_sem_nomear_robos():
    o = interpretar('mande dois robôs para a geladeira', ROBOS, LUGARES)
    assert (o.robos, o.quantidade, o.destino) == ((), 2, ('lugar', 'geladeira'))
    assert interpretar('Mande um robô até x=1 y=2', ROBOS, LUGARES).quantidade == 1
    assert interpretar('enviem todos os robôs ao ponto_leste', ROBOS, LUGARES).quantidade == 99
    assert interpretar('mande todos para a geladeira', ROBOS, LUGARES).quantidade == 99
    assert interpretar('mande 3 robôs para a geladeira', ROBOS, LUGARES).quantidade == 3


def test_sem_quantidade_nem_nome_fica_com_a_llm():
    assert interpretar('mande alguém até a geladeira', ROBOS, LUGARES) is None
    assert interpretar('pare', ROBOS, LUGARES) is None


def test_doca_e_parar_sao_ordens():
    o = interpretar('mande robô 2 para a doca', ROBOS, LUGARES)
    assert (o.tipo, o.robos) == ('doca', ('robot2',))
    assert interpretar('robot1, onde você está? vá para a doca', ROBOS, LUGARES).tipo == 'doca'
    assert interpretar('voltem para as docas', ROBOS, LUGARES) == Ordem('doca', ())
    assert interpretar('parem todos', ROBOS, LUGARES) == Ordem('parar', ())
    assert interpretar('robot3, pare', ROBOS, LUGARES) == Ordem('parar', ('robot3',))
    assert interpretar('robot1, pare tudo e vá até o ponto_leste', ROBOS, LUGARES).tipo == 'ir'


def test_perguntas_de_estado():
    from missao.ordem import interpretar_pergunta
    assert interpretar_pergunta('robot2, onde você está?', ROBOS).robos == ('robot2',)
    assert interpretar_pergunta('quanto tempo falta?', ROBOS).robos == ()
    assert interpretar_pergunta('o que o robô 3 está fazendo?', ROBOS).robos == ('robot3',)
    assert interpretar_pergunta('por que o robot2 mudou de área?', ROBOS) is None
    assert interpretar_pergunta('encontre a garrafa', ROBOS) is None


def test_mandar_a_doca_no_meio_da_busca():
    m, c, ex, relogio, respostas = montar(tres=True)
    r = buscando(m, c, 'robot2')
    c.comando('mande robô 2 para a doca')
    assert r.fase == L.RETORNANDO and 'robot2' in m.doca_por_operador
    assert r.area is None and r.fila == []
    assert 'robot2 voltando à doca' in respostas[-1]
    assert any(mo.startswith(EXECUTADO) for mo in c.motivos)        # a LLM fica sabendo
    from missao.orquestrador import Acao, validar
    assert validar(m, Acao('buscar', 'robot2', 'A3'), 0.0) == 'robot2 voltou à doca por ordem do operador'


def test_mandar_a_doca_quem_confirma_devolve_o_objeto_sem_penalidade():
    m, c, ex, relogio, respostas = montar(tres=True)
    g = m.objetos['garrafa']
    g.estado, g.relato = L.LOCALIZADO, {'robo': 'robot1', 'x': 4.0, 'y': 0.0, 't': 0.0}
    c._designar_confirmacao('robot2', 'garrafa', 0.0)
    c.comando('robot2, volte para a doca')
    assert g.estado == L.LOCALIZADO and 'robot2' not in g.falharam
    assert m.robos['robot2'].fase == L.RETORNANDO


def test_pergunta_de_estado_responde_sem_llm():
    m, c, ex, relogio, respostas = montar(tres=True)
    buscando(m, c, 'robot1')
    c.comando('robot1, onde você está?')
    assert respostas[-1].startswith('robot1: buscando em (') and 'rota A1 → A2' in respostas[-1]
    assert not c.motivos
    c.comando('robot1, onde está você? vá para a doca')
    assert respostas[-1].startswith('robot1: buscando') and 'robot1 voltando à doca' in respostas[-1]


def test_parar_um_robo():
    m, c, ex, relogio, respostas = montar(tres=True)
    r = buscando(m, c, 'robot3')
    c.comando('robot3, pare')
    assert r.fase == L.PARADO and 'robot3 parado' in respostas[-1]


def montar3():
    m, c, ex, relogio, respostas = montar()
    return m, c, ex, relogio, respostas


def test_quantidade_escolhe_os_de_menor_custo_e_nao_toca_nos_outros():
    m, c, ex, _, respostas = montar()
    # robot1 está na doca (0, 0): mais perto do ponto_leste (10, 0) que robot2 (0, 3), mas
    # robot2 recebe uma pose perto do destino e vira o mais barato.
    m.robos['robot2'].pose = (9.0, 0.0, 0.0)
    r1 = buscando(m, c, 'robot1')
    tarefa1 = r1.tarefa
    c.comando('mande um robô para o ponto_leste')
    assert m.robos['robot2'].fase == L.EM_ORDEM
    assert r1.fase == L.BUSCANDO and r1.tarefa is tarefa1 and ex['robot1'].ordens == []
    assert 'robot2 vai para ponto_leste' in respostas[-1]


def test_quantidade_sem_numero_usa_todos_os_elegiveis_e_avisa_se_faltar():
    m, c, ex, _, respostas = montar()
    c.comando('mande 3 robôs para o ponto_leste')                 # só há 2 robôs
    assert {r.fase for r in m.robos.values()} == {L.EM_ORDEM}
    assert 'pediu 3, só 2 disponível' in respostas[-1]


def test_quantidade_nao_move_quem_confirma():
    m, c, ex, _, respostas = montar()
    alvo = m.objetos['garrafa']
    alvo.estado, alvo.relato = L.LOCALIZADO, {'robo': 'robot1', 'x': 5.0, 'y': 1.0, 't': 0.0}
    c._designar_confirmacao('robot2', 'garrafa', 0.0)
    c.comando('mande todos para o ponto_leste')
    assert m.robos['robot1'].fase == L.EM_ORDEM
    assert m.robos['robot2'].fase == L.CONFIRMANDO and alvo.estado == L.EM_CONFIRMACAO


def test_quantidade_sem_robo_disponivel_recusa():
    m, c, ex, _, respostas = montar()
    for r in m.robos.values():
        r.fase = L.ACOPLADO
    c.comando('mande dois robôs para o ponto_leste')
    assert 'nenhum robô disponível' in respostas[-1] and eventos(m, 'ordem_recusada')
    assert all(e.ordens == [] for e in ex.values())


def test_varios_robos_nomeados_aceita_os_elegiveis_e_recusa_os_demais():
    m, c, ex, _, respostas = montar()
    m.robos['robot2'].fase = L.ACOPLADO
    c.comando('robot1 e robot2, vão até o ponto_leste')
    assert m.robos['robot1'].fase == L.EM_ORDEM and m.robos['robot2'].fase == L.ACOPLADO
    assert 'robot1 vai para ponto_leste' in respostas[-1] and 'robot2: está acoplado' in respostas[-1]


# ---------- pedido novo, avistamentos e substituição (Q1 a Q10) ----------

def test_pedido_novo_interpretado():
    from missao.ordem import interpretar_pedido
    cat = {'garrafa': 'garrafa amarela', 'caneca': 'caneca branca', 'bola': 'bola verde'}
    p = interpretar_pedido('busque a caneca e a bola com dois robôs', ROBOS, LUGARES, cat)
    assert (set(p.objetos), p.quantidade) == ({'caneca', 'bola'}, 2)
    assert interpretar_pedido('onde está a caneca?', ROBOS, LUGARES, cat) is None
    assert interpretar_pedido('robot1, vá até a geladeira', ROBOS, LUGARES, cat) is None
    p = interpretar_pedido('procure a caneca em todos os cantos', ROBOS, LUGARES, cat)
    assert p.quantidade is None                       # 'todos' solto não conta como quantidade
    p = interpretar_pedido('procure a caneca no lugar da garrafa', ROBOS, LUGARES, cat)
    assert (p.objetos, p.substituir) == (('caneca',), 'garrafa')
    p = interpretar_pedido('troque a garrafa pela caneca', ROBOS, LUGARES, cat)
    assert (p.objetos, p.substituir) == (('caneca',), 'garrafa')


def test_avistamento_de_objeto_fora_do_pedido_so_guarda():
    m, c, ex, _, _ = montar()
    c.observacao('robot1', 'caneca', 10.5, 0.5)
    assert 'caneca' not in m.objetos and m.objetos['garrafa'].estado == L.NAO_ENCONTRADO
    assert m.avistamentos['caneca']['lugar'] == 'ponto_leste' and eventos(m, 'avistado')
    c.observacao('robot2', 'caneca', 10.6, 0.5)                   # mesmo lugar: sem novo evento
    assert len(eventos(m, 'avistado')) == 1 and m.avistamentos['caneca']['robo'] == 'robot2'
    c.observacao('robot1', 'objeto_inexistente', 1.0, 1.0)         # fora do catálogo: ignorado
    assert len(eventos(m, 'avistado')) == 1


def test_pedido_com_avistamento_entra_localizado_e_outro_robo_confirma():
    m, c, ex, relogio, respostas = montar()
    c.observacao('robot1', 'caneca', 5.0, 1.0)
    c.comando('procure também a caneca')
    alvo = m.objetos['caneca']
    assert alvo.estado == L.LOCALIZADO and alvo.relato['origem'] == 'avistamento'
    assert 'avistado por robot1' in respostas[-1] and 'caneca' not in m.avistamentos
    relogio['t'] = 25.0                                   # a regra de reserva designa o verificador
    c.passo()
    assert alvo.estado == L.EM_CONFIRMACAO and alvo.verificador == 'robot2'


def test_pedido_sem_avistamento_redireciona_so_um_robo_de_menor_custo():
    m, c, ex, _, respostas = montar()
    c.comando('procure a caneca')
    assert m.objetos['caneca'].estado == L.NAO_ENCONTRADO
    r1, r2 = m.robos['robot1'], m.robos['robot2']
    assert (r1.area, r1.foco) == ('A1', 'forte') and r1.fase == L.LIVRE
    assert r2.area is None and ex['robot2'].ordens == []   # o outro não muda de tarefa (Q8)
    assert eventos(m, 'busca_redirecionada')[0]['robos'] == ['robot1']


def test_pedido_com_dois_robos_usa_areas_diferentes_e_preserva_a_rota_antiga():
    m, c, ex, _, _ = montar()
    r2 = m.robos['robot2']
    r2.area, r2.fila = 'A3', ['A2']
    c.comando('busque a caneca com dois robôs')
    areas = {m.robos[n].area for n in ('robot1', 'robot2')}
    assert len(areas) == 2
    assert 'A2' in m.robos['robot2'].fila or m.robos['robot2'].area == 'A2' or 'A3' in m.robos['robot2'].fila


def test_pista_de_lugar_leva_a_area_mais_perto_dele():
    m, c, ex, _, _ = montar()
    c.comando('procure a caneca no ponto_leste')
    assert [r.area for r in m.robos.values() if r.area] == ['A3']


def test_pedido_repetido_nao_duplica():
    m, c, ex, _, respostas = montar()
    c.comando('procure a garrafa')
    assert list(m.objetos) == ['garrafa'] and 'já está na missão' in respostas[-1]


def test_limite_de_quatro_exige_dizer_qual_objeto_sai():
    m, c, ex, _, respostas = montar()
    for o in ('caixa', 'cone', 'bola'):
        m.objetos[o] = L.Objeto(o, o)
    c.comando('procure a caneca')
    assert 'caneca' not in m.objetos and 'a missão já tem 4 objetos' in respostas[-1].lower()
    assert 'garrafa' in respostas[-1] and eventos(m, 'pedido_recusado')


def test_substitui_objeto_ainda_nao_encontrado():
    m, c, ex, _, _ = montar()
    for o in ('caixa', 'cone', 'bola'):
        m.objetos[o] = L.Objeto(o, o)
    c.comando('troque a garrafa pela caneca')
    assert 'garrafa' not in m.objetos and 'caneca' in m.objetos and len(m.objetos) == 4
    assert eventos(m, 'objeto_substituido')[0]['objeto'] == 'garrafa'


def test_nao_substitui_objeto_ja_localizado():
    m, c, ex, _, respostas = montar()
    for o in ('caixa', 'cone', 'bola'):
        m.objetos[o] = L.Objeto(o, o)
    m.objetos['garrafa'].estado = L.LOCALIZADO
    m.objetos['garrafa'].relato = {'robo': 'robot1', 'x': 1.0, 'y': 1.0, 't': 0.0}
    c.comando('procure a caneca no lugar da garrafa')
    assert 'garrafa' in m.objetos and 'caneca' not in m.objetos and 'já está localizado' in respostas[-1]


def test_sem_robo_elegivel_recusa_e_nao_altera_a_missao():
    m, c, ex, _, respostas = montar()
    for r in m.robos.values():
        r.fase = L.ACOPLADO
    c.comando('procure a caneca')
    assert 'caneca' not in m.objetos and 'nenhum robô elegível' in respostas[-1].lower()


def test_pedido_nao_cancela_quem_esta_confirmando():
    m, c, ex, _, _ = montar()
    alvo = m.objetos['garrafa']
    alvo.estado, alvo.relato = L.LOCALIZADO, {'robo': 'robot1', 'x': 5.0, 'y': 1.0, 't': 0.0}
    c._designar_confirmacao('robot2', 'garrafa', 0.0)
    c.comando('procure a caneca com dois robôs')
    assert m.robos['robot2'].fase == L.CONFIRMANDO and alvo.estado == L.EM_CONFIRMACAO
    assert [r.nome for r in m.robos.values() if r.area] == ['robot1']


def test_relato_falso_e_retirado_quando_dois_robos_nao_veem_o_objeto():
    m, c, ex, relogio, respostas = montar(tres=True)
    alvo = m.objetos['garrafa']
    c.observacao('robot1', 'garrafa', 5.0, 1.0)                   # relato (falso) de robot1
    assert alvo.estado == L.LOCALIZADO
    for verificador, agora in (('robot2', 11.0), ('robot3', 25.0)):
        c._designar_confirmacao(verificador, 'garrafa', agora - 11.0)
        c.espera[verificador] = agora - 11.0                       # chegou ao ponto e ficou esperando
        relogio['t'] = agora
        c.passo()
        assert m.robos[verificador].fase != L.CONFIRMANDO
    assert alvo.estado == L.NAO_ENCONTRADO and alvo.relato is None
    assert eventos(m, 'retratado')[0]['robos'] == ['robot2', 'robot3']
