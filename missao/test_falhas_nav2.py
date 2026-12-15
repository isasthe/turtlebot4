"""E20 e E21 (achados no ensaio na simulação de 15/12): um Nav2 que recusa metas e o ponto com um robô em cima."""

from missao import logica as L
from missao.test_logica import missao
from missao.test_orquestrador import desacoplar_todos, montar, regras_padrao

RECUSA = (9, 'navegar', False, 'rejeitada')
ABORTADA = (9, 'navegar', False, 6)


def em_busca():
    """Três robôs fora das docas, buscando (orquestrador falso, como a estratégia llm)."""
    m, c, ex, relogio, _ = montar(regras_padrao)
    c.iniciar()
    desacoplar_todos(c, ex)
    for e in ex.values():
        e.resultado = (2, 'navegar', True, 4)            # afastaram-se das docas
    relogio['t'] = 5
    c.passo()
    assert all(r.fase == L.BUSCANDO for r in m.robos.values())
    return m, c, ex, relogio


def recusar(c, ex, relogio, robo):
    ex[robo].resultado = RECUSA
    relogio['t'] += 0.1
    c.passo()


def test_nav2_que_recusa_tira_o_robo_e_nao_apaga_pontos():
    """O ensaio: o Nav2 do robot2 recusava tudo, e 36 de 37 pontos saíram da busca de todos em 4 s."""
    m, c, ex, relogio = em_busca()
    recusar(c, ex, relogio, 'robot2')
    assert m.robos['robot2'].fase == L.BUSCANDO          # 1ª recusa: recebe outro ponto
    recusar(c, ex, relogio, 'robot2')
    assert m.robos['robot2'].fase == L.FALHA
    assert not any(p.falhas or p.desistido or p.adiado for p in m.pontos)
    assert not any(p.reservado == 'robot2' for p in m.pontos)
    assert any('robot2 saiu da rodada' in e.get('texto', '') for e in m.eventos if e['evento'] == 'resposta')
    for _ in range(5):                                    # fora da rodada: não recebe mais pontos
        recusar(c, ex, relogio, 'robot2')
    assert m.robos['robot2'].fase == L.FALHA
    assert m.robos['robot1'].fase == L.BUSCANDO and m.robos['robot3'].fase == L.BUSCANDO


def test_recusa_isolada_nao_tira_o_robo():
    m, c, ex, relogio = em_busca()
    recusar(c, ex, relogio, 'robot2')
    ex['robot2'].resultado = (9, 'navegar', True, 4)     # chegou ao ponto seguinte: zera a série
    m.robos['robot2'].pose = (m.robos['robot2'].tarefa.x, m.robos['robot2'].tarefa.y, 0.0)
    relogio['t'] += 0.1
    c.passo()
    recusar(c, ex, relogio, 'robot2')
    assert m.robos['robot2'].fase == L.BUSCANDO


def test_meta_abortada_segue_contando_contra_o_ponto():
    """Ponto apertado (o robô tenta e desiste): como antes, 1ª falha adia, 2ª descarta; o robô continua."""
    m, c, ex, relogio = em_busca()
    ponto = m.robos['robot2'].tarefa.ponto
    ex['robot2'].resultado = ABORTADA
    relogio['t'] += 0.1
    c.passo()
    assert m.pontos[ponto].falhas == 1 and m.pontos[ponto].adiado
    assert m.robos['robot2'].fase == L.BUSCANDO


def test_nova_volta_nao_devolve_o_ponto_com_robo_em_cima():
    """E21: um ponto só restante, com o robô parado em cima, voltava à busca a cada passo."""
    m = missao()
    m.repetir_pontos = True
    for p in m.pontos[1:]:
        p.visitado = p.desistido = True
    unico = m.pontos[0]
    unico.visitado = True
    m.robos['robot1'].pose = (unico.x, unico.y, 0.0)
    assert m.proxima_busca('robot1', 10) is None
    assert not any(e['evento'] == 'nova_volta' for e in m.eventos)
    m.robos['robot1'].pose = (unico.x + 3.0, unico.y, 0.0)   # saiu de cima: o ponto volta
    t = m.proxima_busca('robot1', 20)
    assert t is not None and t.ponto == unico.indice
    assert m.eventos[-1]['evento'] == 'nova_volta' and m.eventos[-1]['pontos'] == 1


# ---------- pendências do E20 (15/12): robô travado, confirmação, ordem, aviso repetido ----------

from missao.ciclo import PARADO_METROS, PARADO_SEGUNDOS  # noqa: E402
from missao import test_ordem as TO  # noqa: E402


def abortar_depois(c, ex, relogio, robo, segundos):
    relogio['t'] += segundos
    ex[robo].resultado = ABORTADA
    c.passo()


def test_robo_travado_sai_da_rodada_sem_apagar_pontos():
    """O robot1 de 14/12: metas abortadas depois de tentar, sem sair do lugar (~20 cm em 6 min)."""
    m, c, ex, relogio = em_busca()
    abortar_depois(c, ex, relogio, 'robot2', PARADO_SEGUNDOS + 2)      # pose parada: a das docas
    assert m.robos['robot2'].fase == L.BUSCANDO and c.falhas_do_robo['robot2'] == 1
    abortar_depois(c, ex, relogio, 'robot2', PARADO_SEGUNDOS + 2)
    assert m.robos['robot2'].fase == L.FALHA
    assert not any(p.falhas or p.desistido or p.adiado for p in m.pontos)
    resposta = [e['texto'] for e in m.eventos if e['evento'] == 'resposta'][-1]
    assert resposta == 'robot2 saiu da rodada: ele não sai do lugar. Os outros robôs seguem a busca.'
    falha = [e for e in m.eventos if e['evento'] == 'falha'][-1]
    assert falha['andou'] == 0.0 and falha['segundos'] >= PARADO_SEGUNDOS and falha['descartado'] is False


def test_abortada_depois_de_andar_e_do_ponto():
    m, c, ex, relogio = em_busca()
    r = m.robos['robot2']
    ponto = r.tarefa.ponto
    r.pose = (r.pose[0] + PARADO_METROS + 1.0, r.pose[1], 0.0)          # andou: tentou chegar e desistiu
    abortar_depois(c, ex, relogio, 'robot2', PARADO_SEGUNDOS + 2)
    assert m.pontos[ponto].falhas == 1 and 'robot2' not in c.falhas_do_robo
    assert r.fase == L.BUSCANDO


def test_abortada_rapida_parada_e_do_ponto():
    """Planejador sem caminho: desiste em ~0,1 s sem sair do lugar. Nos registros, sempre isolada."""
    m, c, ex, relogio = em_busca()
    ponto = m.robos['robot2'].tarefa.ponto
    abortar_depois(c, ex, relogio, 'robot2', 0.1)
    assert m.pontos[ponto].falhas == 1 and 'robot2' not in c.falhas_do_robo


def test_falha_do_destino_zera_a_serie_do_robo():
    m, c, ex, relogio = em_busca()
    recusar(c, ex, relogio, 'robot2')                                   # 1 falha do robô
    abortar_depois(c, ex, relogio, 'robot2', 0.1)                       # do ponto: zera
    recusar(c, ex, relogio, 'robot2')                                   # 1 de novo, não 2
    assert m.robos['robot2'].fase == L.BUSCANDO


def test_nav2_que_recusa_ao_confirmar_tira_o_robo_e_devolve_o_objeto():
    m, c, ex, relogio, respostas = TO.montar()
    alvo = m.objetos['garrafa']
    alvo.estado, alvo.relato = L.LOCALIZADO, {'robo': 'robot1', 'x': 5.0, 'y': 1.0, 't': 0.0}
    c._designar_confirmacao('robot2', 'garrafa', 0.0)
    c._registrar_partida()
    ex['robot2'].resultado = RECUSA
    c.passo()
    assert alvo.estado != L.EM_CONFIRMACAO or alvo.verificador != 'robot2'
    assert c.falhas_do_robo['robot2'] == 1 and m.robos['robot2'].fase != L.FALHA
    r2 = m.robos['robot2']
    if r2.tarefa is None:                                               # sem tarefa nova: dá uma de busca
        r2.tarefa, r2.fase = m.proxima_na_area('robot2', relogio['t']), L.BUSCANDO
        c._registrar_partida()
    ex['robot2'].resultado = RECUSA
    c.passo()
    assert m.robos['robot2'].fase == L.FALHA
    assert alvo.verificador != 'robot2'
    assert respostas[-1].startswith('robot2 saiu da rodada: o Nav2 dele não aceita metas')


def test_nav2_que_recusa_a_ordem_tira_o_robo_na_segunda():
    m, c, ex, relogio, respostas = TO.montar()
    TO.buscando(m, c)
    c.comando('robot1, vá até o ponto_leste')
    c._registrar_partida()
    ex['robot1'].resultado = RECUSA
    c.passo()
    assert any('não chegou ao destino' in t for t in respostas)
    assert c.falhas_do_robo['robot1'] == 1 and m.robos['robot1'].fase != L.FALHA
    c.comando('robot1, vá até o ponto_leste')
    c._registrar_partida()
    ex['robot1'].resultado = RECUSA
    c.passo()
    assert m.robos['robot1'].fase == L.FALHA
    assert respostas[-1].startswith('robot1 saiu da rodada')


def test_aviso_sem_pontos_sai_uma_vez_ate_o_robo_ter_ponto():
    """No ensaio, o orquestrador dava rota ao robô parado (fase livre) e o aviso saiu 7 vezes."""
    m, c, ex, relogio, respostas = TO.montar()
    m.repetir_pontos = False
    for p in m.pontos:
        p.visitado = True
    c.passo()
    sem = lambda: sum('robot1 não tem mais pontos' in t for t in respostas)
    assert sem() == 1
    for _ in range(3):
        c.fase('robot1', L.LIVRE)                                       # rota nova do orquestrador
        relogio['t'] += 1
        c.passo()
    assert sem() == 1
    m.pontos[0].visitado = False                                        # apareceu ponto: recebe
    c.passo()
    assert m.robos['robot1'].fase == L.BUSCANDO and 'robot1' not in c.avisou_sem_ponto
