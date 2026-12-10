"""Orquestração pela LLM com uma LLM falsa (sem servidor e sem ROS)."""

from types import SimpleNamespace

from missao import logica as L
from missao import orquestrador as O
from missao.ciclo import ESPERA_ORQUESTRADOR, Ciclo
from missao.config import Robo
from missao.ordem import EXECUTADO
from missao.test_ciclo import Falso

AREAS = {'oeste': [(-4.0, 0.0, 0.0), (-5.0, 0.0, 0.0)], 'leste': [(4.0, 0.0, 0.0)],
         'norte': [(0.0, 4.0, 0.0), (0.0, 5.0, 0.0)]}


def montar(regras, catalogo=None, alvos=('garrafa',)):
    """regras: função(motivos) -> (ações, resposta), no lugar da LLM."""
    cfg = SimpleNamespace(
        robos=[Robo('robot1', (0.0, 0.0, 0.0), 0.6), Robo('robot2', (0.0, -2.0, 0.0), 0.6),
               Robo('robot3', (0.0, 2.0, 0.0), 0.6)],
        tempo={'limite': 600, 'margem': 30, 'velocidade': 0.2, 'fator_caminho': 1.0, 'acoplar': 20,
               'por_ponto': 10},
        confirmacao={'tolerancia': 0.5}, percepcao={'alcance': 2.0},
        catalogo=catalogo or {'garrafa': 'garrafa amarela', 'mochila': 'mochila azul'})
    m = L.Missao.criar(cfg, AREAS, list(alvos))
    m.estrategia = 'llm'
    relogio = {'t': 0.0}
    chamadas = []

    def orquestrar(missao, agora, descricoes, motivos, eventos):
        chamadas.append(motivos)
        return regras(motivos) if regras else ([], '')

    ex = {n: Falso() for n in m.robos}
    c = Ciclo(m, ex, lambda: relogio['t'], imprimir=False, orquestrar=orquestrar,
              descricoes={a: a for a in AREAS}, sincrono=True, catalogo=cfg.catalogo)
    return m, c, ex, relogio, chamadas


PLANO = [O.Acao('buscar', n, a) for n, a in (('robot1', 'oeste'), ('robot2', 'leste'), ('robot3', 'norte'))]


def regras_padrao(motivos):
    texto = ' | '.join(motivos)
    if 'voltem' in texto:
        return [O.Acao('voltar', 'todos')], 'Todos voltando.'
    if 'início' in texto:
        return PLANO, 'Distribuí os três.'
    if 'robot2 está terminando a área leste' in texto or 'robot2 terminou a área leste' in texto:
        return [O.Acao('buscar', 'robot2', 'norte')], 'robot2 segue para o norte.'
    return [], ''


def desacoplar_todos(c, ex):
    for e in ex.values():
        e.resultado = (1, 'desacoplar', True, 4)
    c.passo()


def test_validacao_recusa_acoes_impossiveis():
    m, *_ = montar(None)
    m.inicio = 0.0
    for r in m.robos.values():
        r.fase = L.LIVRE
    assert O.validar(m, O.Acao('buscar', 'robot9', 'oeste'), 0).startswith('robô desconhecido')
    assert 'sem pontos' in O.validar(m, O.Acao('buscar', 'robot1', 'sul'), 0)
    assert O.validar(m, O.Acao('buscar', 'todos', 'oeste'), 0)
    m.observar('robot1', 'garrafa', 1.0, 1.0, 5)
    assert 'outro robô' in O.validar(m, O.Acao('confirmar', 'robot1', objeto='garrafa'), 5)
    assert O.validar(m, O.Acao('confirmar', 'robot2', objeto='garrafa'), 5) is None
    assert O.validar(m, O.Acao('voltar', 'todos'), 5) is None


def test_inicio_distribui_os_robos_pela_llm():
    m, c, ex, _, chamadas = montar(regras_padrao)
    c.iniciar()
    assert chamadas and 'início' in chamadas[0][0]
    c.passo()                           # aplica o plano enquanto desacoplam
    assert {r.area for r in m.robos.values()} == {'oeste', 'leste', 'norte'}
    desacoplar_todos(c, ex)
    assert all(r.fase == L.BUSCANDO for r in m.robos.values())
    assert m.robos['robot1'].tarefa.x in (-4.0, -5.0)


def chegar(m, ex, nome):
    """O robô chega de verdade ao destino da tarefa e o Nav2 informa o sucesso (a chegada falsa,
    com o robô longe do destino, é reenviada: ver ciclo._chegada_falsa)."""
    r = m.robos[nome]
    r.pose = (r.tarefa.x, r.tarefa.y, 0.0)
    ex[nome].resultado = (9, 'navegar', True, 4)


def test_pedido_antecipado_entra_na_fila():
    m, c, ex, relogio, chamadas = montar(regras_padrao)
    c.iniciar()
    c.passo()
    desacoplar_todos(c, ex)             # robot2 vai ao único ponto do leste e avisa que está terminando
    c.passo()                           # aplica a decisão: norte fica como próxima área
    r = m.robos['robot2']
    assert r.area == 'leste' and r.fila == ['norte'] and r.fase == L.BUSCANDO
    chegar(m, ex, 'robot2')
    relogio['t'] = 30.0
    c.passo()                           # leste acabou: segue direto para o norte
    assert r.area == 'norte' and r.fase == L.BUSCANDO
    assert any(e['evento'] == 'area_seguinte' for e in m.eventos)


def test_comando_do_operador_tem_prioridade():
    m, c, ex, relogio, chamadas = montar(regras_padrao)
    respostas = []
    c.ao_responder = lambda texto, para=None: respostas.append((texto, para))
    c.iniciar()
    c.passo()
    desacoplar_todos(c, ex)
    relogio['t'] = 40.0
    c.comando('voltem para as docas')
    c.passo()
    c.passo()
    # A ordem é cumprida pelo código na hora; a LLM só fica sabendo, para replanejar.
    assert all(r.fase == L.RETORNANDO for r in m.robos.values())
    assert any(para == 'voltem para as docas' and 'robot1 voltando à doca' in texto for texto, para in respostas)
    assert any(mo and mo[0].startswith(EXECUTADO + 'voltem para as docas') for mo in chamadas)


def test_missao_comeca_pelo_comando():
    m, c, ex, _, chamadas = montar(regras_padrao, alvos=())
    import missao.llm as llm
    original = llm.interpretar_pedido
    llm.interpretar_pedido = lambda texto, cat, url=None: (['mochila'], 'regra: teste')
    try:
        c.comando('ache a mochila')
    finally:
        llm.interpretar_pedido = original
    assert m.inicio is not None and list(m.objetos) == ['mochila']
    assert all(r.fase == L.SAINDO for r in m.robos.values())


def test_sem_resposta_da_llm_os_robos_nao_ficam_parados():
    m, c, ex, relogio, _ = montar(None)
    c.iniciar()
    desacoplar_todos(c, ex)
    assert all(r.fase == L.BUSCANDO for r in m.robos.values())
    alvos = {(r.tarefa.x, r.tarefa.y) for r in m.robos.values()}
    assert len(alvos) == 3                       # cada robô num ponto diferente


def test_pergunta_do_operador_nao_muda_o_plano():
    def regras(motivos):
        if any('?' in mo for mo in motivos):
            return [O.Acao('buscar', 'robot2', 'norte')], 'robot2 está em (0, -2), buscando no leste.'
        return regras_padrao(motivos)
    m, c, ex, relogio, chamadas = montar(regras)
    c.iniciar()
    c.passo()
    desacoplar_todos(c, ex)
    relogio['t'] = 20.0
    antes = len(chamadas)
    c.comando('robot2, onde você está e o que está fazendo?')     # respondida pelo código
    c.passo()
    c.passo()
    assert m.robos['robot2'].area == 'leste' and len(chamadas) == antes
    # Pergunta que não é de estado vai à LLM, e as ações dela são descartadas.
    c.comando('robot2, por que você está aí?')
    c.passo()
    c.passo()
    assert m.robos['robot2'].area == 'leste'
    assert any(e['evento'] == 'acoes_ignoradas' for e in m.eventos)
    assert O.so_pergunta('robot1, onde está você?') and not O.so_pergunta('robot1, onde está? vá para a doca')


def test_planejador_cobre_tudo_sem_repetir_area():
    m, *_ = montar(None)
    m.inicio = 0.0
    plano, resumo = O.planejar_rotas(m, 0.0, list(AREAS))
    rotas = [a for p in plano.values() for a in p['rota']]
    assert sorted(rotas) == sorted(AREAS)                   # cada área uma vez
    assert resumo['pontos_cobertos'] == resumo['pontos_sem_visita'] == 5
    assert all(p['tempo_s'] <= 600 - 30 for p in plano.values())


def test_planejador_respeita_o_prazo():
    m, *_ = montar(None)
    m.inicio = 0.0
    plano, resumo = O.planejar_rotas(m, 520.0, list(AREAS))   # 80 s restantes
    cobertos = sum(p['pontos'] for p in plano.values())
    assert cobertos < 5
    assert all(p['tempo_s'] <= 80 - 30 for p in plano.values())


def test_planejar_da_rota_inteira_ao_robo():
    def regras(motivos):
        if any('início' in mo for mo in motivos):
            return [O.Acao('planejar', 'robot1', rota=('oeste', 'norte')),
                    O.Acao('planejar', 'robot2', rota=('leste',))], 'Plano feito.'
        return [], ''
    m, c, ex, relogio, chamadas = montar(regras)
    c.iniciar()
    c.passo()
    r1 = m.robos['robot1']
    assert r1.area == 'oeste' and r1.fila == ['norte']
    desacoplar_todos(c, ex)
    for _ in range(2):                       # dois pontos do oeste
        chegar(m, ex, 'robot1')
        relogio['t'] += 10
        c.passo()
    assert r1.area == 'norte' and r1.fase == L.BUSCANDO
    assert any(e['evento'] == 'area_seguinte' for e in m.eventos)


def test_esquema_so_permite_acoes_possiveis():
    m, *_ = montar(None)
    m.inicio = 0.0
    e = O.esquema(m, list(AREAS), [], 0.0)['properties']['acoes']['items']['properties']
    assert 'confirmar' not in e['tipo']['enum']               # nada localizado ainda
    assert 'voltar' not in e['tipo']['enum'] and 'forte' not in e['foco']['enum']
    assert e['objeto']['enum'] == ['']
    assert O.esquema(m, list(AREAS), [], 0.0)['properties']['acoes']['maxItems'] == 4   # 3 robôs + seguir_plano
    m.observar('robot1', 'garrafa', 1.0, 1.0, 5)
    for p in m.pontos:
        if p.area == 'leste':
            p.visitado = True
    so_robot1 = O.esquema(m, list(AREAS), [], 5.0)['properties']['acoes']['items']['properties']
    assert 'confirmar' not in so_robot1['tipo']['enum']       # ninguém livre além de quem localizou
    for r in m.robos.values():
        r.fase = L.LIVRE
    e = O.esquema(m, list(AREAS), ['comando do operador: voltem'], 5.0)['properties']['acoes']['items']['properties']
    assert 'voltar' in e['tipo']['enum'] and 'forte' in e['foco']['enum']
    assert 'confirmar' in e['tipo']['enum'] and e['objeto']['enum'] == ['garrafa', '']
    assert 'leste' not in e['area']['enum'] and 'leste' not in e['rota']['items']['enum']


def test_seguir_plano_aplica_o_planejador_com_ajustes():
    def regras(motivos):
        if any('início' in mo for mo in motivos):
            return [O.Acao('seguir_plano', 'todos'),
                    O.Acao('planejar', 'robot3', rota=('leste',), foco='forte')], 'Plano aprovado.'
        return [], ''
    m, c, ex, _, _ = montar(regras)
    c.iniciar()
    c.passo()
    assert all(r.area for r in m.robos.values())             # todos receberam rota
    assert m.robos['robot3'].area == 'leste' and m.robos['robot3'].foco == 'forte'


def test_llm_nao_tira_confirmacao_de_quem_ja_confirma():
    """03/12: a LLM passou o hidrante de um robô a 1,5 m do ponto para outro a 15 m."""
    m, c, ex, relogio, _ = montar(None)
    m.inicio = 0.0
    g = m.objetos['garrafa']
    g.estado, g.relato = L.LOCALIZADO, {'robo': 'robot3', 'x': -4.0, 'y': 0.0, 't': 0.0}
    for r in m.robos.values():
        r.fase = L.LIVRE
    assert O.validar(m, O.Acao('confirmar', 'robot1', objeto='garrafa'), 0.0) is None
    c._executar(O.Acao('confirmar', 'robot1', objeto='garrafa'), 0.0)
    assert g.verificador == 'robot1'
    assert O.validar(m, O.Acao('confirmar', 'robot2', objeto='garrafa'), 0.0) == 'garrafa já está sendo confirmado por robot1'
    assert 'garrafa' not in str(O.esquema(m, list(AREAS), [], 0.0)['properties']['acoes']['items']['properties']['objeto']['enum'])


def test_aquecer_manda_o_mesmo_sistema_da_decisao(monkeypatch):
    m, c, *_ = montar(None)
    m.pedido = 'Encontrem a garrafa amarela.'
    enviado = {}
    monkeypatch.setattr(O.llm, 'aquecer', lambda sistema, prefixo, url: enviado.update(s=sistema, p=prefixo) or 7)
    assert O.aquecer(m, {a: a for a in AREAS}) == 7
    sistema, usuario = O.mensagens(O.contexto(m, 0.0, {a: a for a in AREAS}, ['início da missão'], []))
    assert enviado['s'] == sistema and sistema.startswith(O.SISTEMA) and '\nMISSAO {' in sistema
    assert enviado['p'] == 'ESTADO {}' and usuario.startswith('ESTADO {')


def test_aviso_de_robo_sozinho_so_entra_no_ensaio(monkeypatch):
    from missao import orquestrador as O
    sistemas = []
    monkeypatch.setattr(O.llm, '_chamar', lambda sistema, *a, **k: sistemas.append(sistema) or {'acoes': []})
    monkeypatch.setattr(O, 'contexto', lambda *a, **k: {'missao': {}, 'estado': {}})
    monkeypatch.setattr(O, 'esquema', lambda *a, **k: {})
    for sozinho in (False, True):
        O.consultar(type('M', (), {'sem_confirmacao': sozinho})(), 0, {}, [], [])
    assert sistemas == [O.SISTEMA + '\nMISSAO {}', O.SISTEMA + O.SOZINHO + '\nMISSAO {}']


def test_justificativa_vem_primeiro_e_volta_do_consultar(monkeypatch):
    """O painel mostra o porquê de cada decisão (bloco F): campo obrigatório, antes das ações."""
    from missao import orquestrador as O
    m, *_ = montar(None)
    m.inicio = 0.0
    e = O.esquema(m, list(AREAS), [], 0.0)
    assert list(e['properties'])[0] == 'justificativa' and 'justificativa' in e['required']
    assert e['properties']['justificativa']['maxLength'] == 100
    monkeypatch.setattr(O.llm, '_chamar', lambda *a, **k: {
        'justificativa': 'o plano cobre o mapa no prazo', 'acoes': [{'tipo': 'seguir_plano', 'robo': 'todos'}],
        'resposta': ''})
    monkeypatch.setattr(O, 'contexto', lambda *a, **k: {'missao': {}, 'estado': {}})
    monkeypatch.setattr(O, 'esquema', lambda *a, **k: {})
    acoes, resposta, justificativa = O.consultar(type('M', (), {'sem_confirmacao': False})(), 0, {}, [], [])
    assert [a.tipo for a in acoes] == ['seguir_plano'] and justificativa == 'o plano cobre o mapa no prazo'


def test_decisao_registra_a_justificativa_e_aceita_orquestrador_sem_ela():
    m, c, *_ = montar(lambda motivos: (PLANO, '', 'cada robô numa área'))
    c.iniciar()
    c.passo()
    decisao = next(e for e in m.eventos if e['evento'] == 'decisao_llm')
    assert decisao['justificativa'] == 'cada robô numa área'
    m, c, *_ = montar(regras_padrao)        # (ações, resposta), como o decidir_sem_llm
    c.iniciar()
    c.passo()
    assert next(e for e in m.eventos if e['evento'] == 'decisao_llm')['justificativa'] == ''


def test_confirmar_recusa_quem_ja_falhou_demais_e_segunda_confirmacao_na_mesma_decisao():
    from missao.test_ordem import montar
    m, c, ex, _, _ = montar(tres=True)
    m.observar('robot2', 'garrafa', 2.0, 0.0, 0.0)
    m.objetos['caneca'] = L.Objeto('caneca', 'caneca branca')
    m.observar('robot2', 'caneca', 4.0, 0.0, 0.0)
    assert O.validar(m, O.Acao('confirmar', 'robot1', objeto='garrafa'), 1.0) is None
    c._executar(O.Acao('confirmar', 'robot1', objeto='garrafa'), 1.0)
    assert 'uma confirmação por robô' in O.validar(m, O.Acao('confirmar', 'robot1', objeto='caneca'), 1.0)
    alvo = m.objetos['caneca']
    for i in range(L.MAX_FALHAS_CONFIRMAR):
        alvo.estado = L.EM_CONFIRMACAO
        m.confirmacao_falhou('caneca', 2.0 + i, 'sem observação no ponto', excluir='robot3')
    assert 'sem vê-lo' in O.validar(m, O.Acao('confirmar', 'robot3', objeto='caneca'), 9.0)


def test_esquema_nunca_tem_lista_de_acoes_vazia():
    from missao.test_ordem import montar
    m, c, ex, _, _ = montar()
    for p in m.pontos:
        p.visitado = True
    tipos = O.esquema(m, ['A1', 'A2', 'A3'], ['revisão periódica do plano'], 0.0)
    assert tipos['properties']['acoes']['items']['properties']['tipo']['enum'] == ['seguir_plano']
