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
