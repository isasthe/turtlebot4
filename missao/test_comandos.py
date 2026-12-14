"""Comandos do operador depois da apresentação de 11/12 (specs/correcao-pos-apresentacao, LL1 a LL12).

As frases são as do Victor no logs/missao-20261211-210734.jsonl e variações. Sem ROS e sem LLM.
"""

from missao import logica as L
from missao import orquestrador as O
from missao.ciclo import resposta_das_acoes
from missao.config import carregar_lugares
from missao.ordem import fora_do_catalogo, interpretar, interpretar_remocao
from missao.test_ordem import ROBOS, eventos, montar

CATALOGO_LAB = {'garrafa': 'garrafa de água, garrafinha, garraf, bottle',
                'bola': 'bola de vôlei, bola de futebol, volei, ball',
                'cubo': 'cubo mágico, cube, cub, rubik',
                'urso': 'urso de pelúcia, ursinho, teddy'}


def missao_com(*objetos):
    """Missão do test_ordem.montar com estes objetos não encontrados."""
    m, c, ex, relogio, respostas = montar()
    m.objetos = {o: L.Objeto(o, c.catalogo[o]) for o in objetos}
    return m, c, ex, relogio, respostas


# ---------- interpretador ----------

def test_frases_do_victor_de_remover():
    r = interpretar_remocao('esqueca o urso e encontre so a garrafa', CATALOGO_LAB)
    assert (r.objetos, r.so) == (('urso',), ('garrafa',))
    assert interpretar_remocao('parem de procurar o urso', CATALOGO_LAB).objetos == ('urso',)
    assert interpretar_remocao('pare de buscar o urso e a bola', CATALOGO_LAB).objetos == ('urso', 'bola')
    assert interpretar_remocao('não precisa mais procurar o cubo', CATALOGO_LAB).objetos == ('cubo',)
    assert interpretar_remocao('tire o urso da busca', CATALOGO_LAB).objetos == ('urso',)


def test_nao_e_remocao():
    for frase in ('parem todos', 'robot1, pare', 'procure também a bola', 'onde está o urso?',
                  'voltem para as docas', 'agora só a garrafa'):
        assert interpretar_remocao(frase, CATALOGO_LAB) is None, frase


def test_fora_do_catalogo():
    assert fora_do_catalogo('busque o cachorrinho', CATALOGO_LAB) == ['cachorrinho']
    assert fora_do_catalogo('busque a garrafa e o cachorrinho', CATALOGO_LAB) == ['cachorrinho']
    lugares = carregar_lugares('missao/config/lab-lugares.yaml')
    for frase in ('procure também a bola de vôlei', 'busque a bola no corredor fundo', 'encontre o ursinho',
                  'qual a cor da garrafa?', 'robot1, vá até a sala leste', 'busque com dois robôs a garrafa',
                   'busquem de novo', 'procurem melhor na sala leste', 'procurem o que falta, por favor'):
        assert fora_do_catalogo(frase, CATALOGO_LAB, lugares) == [], frase


def test_apelido_de_lugar_e_os_robos():
    lugares = carregar_lugares('missao/config/lab-lugares.yaml')
    o = interpretar('mande os robos para o lab oeste', ROBOS, lugares)
    assert (o.tipo, o.destino, o.quantidade) == ('ir', ('lugar', 'sala_oeste'), 99)
    assert interpretar('robot2, vá para o fim do corredor', ROBOS, lugares).destino == ('lugar', 'corredor_fundo')


def test_apelido_repetido_recusa_o_arquivo(tmp_path):
    arquivo = tmp_path / 'lugares.yaml'
    arquivo.write_text('lugares:\n  a: {pose: [0, 0, 0], apelidos: ["lab"]}\n  b: {pose: [1, 1, 0], apelidos: ["Lab"]}\n')
    try:
        carregar_lugares(arquivo)
    except ValueError as erro:
        assert 'lab' in str(erro).casefold()
    else:
        raise AssertionError('apelido repetido deveria ser recusado')


# ---------- ciclo ----------

def test_esqueca_remove_e_nao_para_ninguem():
    m, c, ex, _, respostas = missao_com('garrafa', 'bola', 'caneca')
    fases = {n: r.fase for n, r in m.robos.items()}
    c.comando('parem de procurar a bola')
    assert 'bola' not in m.objetos and set(m.objetos) == {'garrafa', 'caneca'}
    assert {n: r.fase for n, r in m.robos.items()} == fases and all(e.ordens == [] for e in ex.values())
    assert 'Removido da busca: bola' in respostas[-1] and eventos(m, 'alvo_removido')
    assert eventos(m, 'comando_interpretado')[-1]['intencao'] == 'remover'


def test_so_a_garrafa_tira_os_outros_nao_concluidos():
    m, c, ex, _, respostas = missao_com('garrafa', 'bola', 'caneca')
    m.objetos['caneca'].estado = L.CONCLUIDO
    c.comando('esqueca a bola e encontre só a garrafa')
    assert set(m.objetos) == {'garrafa', 'caneca'}                   # concluído fica (LL6)
    assert 'caneca já foi encontrado' in respostas[-1] and 'seguem na busca: garrafa' in respostas[-1]


def test_remover_objeto_em_confirmacao_devolve_o_robo_a_busca():
    m, c, ex, _, respostas = missao_com('garrafa', 'bola')
    r = m.robos['robot2']
    m.objetos['bola'].estado, m.objetos['bola'].verificador = L.EM_CONFIRMACAO, 'robot2'
    m.objetos['bola'].relato = {'robo': 'robot1', 'x': 2.0, 'y': 0.0, 't': 0.0}
    r.tarefa, r.fase = L.Tarefa('CONFIRMAR', 2.0, 0.0, 0.0, objeto='bola'), L.CONFIRMANDO
    c.comando('esqueça a bola')
    assert 'bola' not in m.objetos and r.tarefa is None and r.fase == L.LIVRE
    assert ex['robot2'].ordens == ['cancelar'] and ex['robot1'].ordens == []


def test_cachorrinho_e_recusado_pelo_codigo_sem_mudar_nada():
    m, c, ex, _, respostas = missao_com('garrafa')
    chamadas = []
    c.orquestrar = lambda *a: chamadas.append(a) or ([], 'o robô 3 busca o cachorrinho')
    c.comando('busque o cachorrinho')
    assert 'Não consigo detectar cachorrinho' in respostas[-1] and 'garrafa' in respostas[-1]
    assert set(m.objetos) == {'garrafa'} and all(e.ordens == [] for e in ex.values())
    assert not c.motivos and chamadas == []                          # a LLM nem foi chamada
    assert eventos(m, 'comando_interpretado')[-1]['intencao'] == 'fora_do_escopo'


def test_objeto_do_catalogo_e_outro_fora_aplica_um_e_recusa_o_outro():
    m, c, ex, _, respostas = missao_com('garrafa')
    c.comando('procure também a bola e o cachorrinho')
    assert 'bola' in m.objetos
    assert 'Não consigo detectar cachorrinho' in respostas[-1] and 'bola entrou na busca' in respostas[-1]


def test_resposta_das_acoes_nao_afirma_acao_recusada():
    recusadas = [(O.Acao('buscar', 'robot1', area='corredor_fundo'), 'corredor_fundo não cabe no prazo para robot1')]
    texto = resposta_das_acoes([], recusadas)
    assert texto.startswith('Não fiz:') and 'não cabe no prazo' in texto
    texto = resposta_das_acoes([O.Acao('confirmar', 'robot2', objeto='bola')], recusadas)
    assert texto.startswith('Feito: robot2 confirma bola') and 'Não fiz:' in texto
    assert resposta_das_acoes([], [], plano=True).startswith('Não mudei nada')


def test_ordem_ao_orquestrador_responde_pelo_codigo():
    m, c, ex, relogio, respostas = missao_com('garrafa')
    c.orquestrar = lambda *a: ([O.Acao('buscar', 'robot1', area='nao_existe')], 'robot1 agora no lab oeste')
    c.comando('mudem a estratégia e cubram melhor a sala')
    relogio['t'] += 1
    c.passo()
    c.passo()
    assert respostas[-1].startswith('Não fiz:') and 'lab oeste' not in respostas[-1]


# ---------- reincluir objeto removido; cor vista (pedidos de 14/12) ----------

def test_reincluir_objeto_removido():
    m, c, ex, _, respostas = missao_com('garrafa', 'bola', 'caneca', 'caixa')     # 4 = máximo de objetos
    c.comando('tire a caixa da busca')
    c.comando('procure a caixa de novo')
    assert set(m.objetos) == {'garrafa', 'bola', 'caneca', 'caixa'} and 'caixa entrou na busca' in respostas[-1]


def test_reincluir_objeto_ja_localizado_volta_localizado():
    m, c, ex, _, respostas = missao_com('garrafa', 'caneca')
    m.objetos['caneca'].estado = L.LOCALIZADO
    m.objetos['caneca'].relato = {'robo': 'robot1', 'x': 10.0, 'y': 0.0, 't': 0.0}
    c.comando('esqueça a caneca')
    c.comando('busque a caneca')
    assert m.objetos['caneca'].estado == L.LOCALIZADO and m.objetos['caneca'].relato['robo'] == 'robot1'
    assert 'entrou como localizado' in respostas[-1] and 'ponto_leste' in respostas[-1]


def test_cor_vista_sem_cor_pedida_aparece_na_resposta():
    m, c, ex, _, respostas = missao_com('garrafa', 'bola')
    c.observacao('robot1', 'garrafa', 4.0, 0.0, 1.0, 'vermelh')
    assert eventos(m, 'localizado')[-1]['cor'] == 'vermelh'
    c.comando('qual a cor da garrafa?')
    assert 'garrafa localizado (cor vista: vermelho)' in respostas[-1] and 'bola nao encontrado' in respostas[-1]
    c.comando('o que acharam?')
    assert 'cor vista: vermelho' in respostas[-1]
    ctx = O.contexto(m, 0.0, {'A1': 'área 1'}, [], [])     # a LLM também recebe a cor, para pergunta livre
    assert 'vermelh' in str(ctx)


def test_cor_dominante():
    import numpy as np
    from missao.detectores import cor_dominante
    vermelho = np.zeros((10, 10, 3), np.uint8)
    vermelho[...] = (2, 200, 150)                  # H, S, V do OpenCV
    assert cor_dominante(vermelho, np.ones((10, 10), bool)) == 'vermelh'
    cinza = np.zeros((10, 10, 3), np.uint8)
    cinza[...] = (0, 0, 120)                       # sem cor da tabela
    assert cor_dominante(cinza, np.ones((10, 10), bool)) is None


# ---------- formato comum código × LLM (passo 2b) ----------

def test_classificar_frases_do_victor():
    from missao.ordem import classificar
    lugares = carregar_lugares('missao/config/lab-lugares.yaml')
    c = classificar('esqueca o urso e encontre so a garrafa', ROBOS, lugares, CATALOGO_LAB)
    assert (c['intencao'], c['objetos'], c['manter']) == ('remover', ['urso'], ['garrafa'])
    assert classificar('busque o cachorrinho', ROBOS, lugares, CATALOGO_LAB)['intencao'] == 'fora_do_escopo'
    c = classificar('mande os robos para o lab oeste', ROBOS, lugares, CATALOGO_LAB)
    assert (c['intencao'], c['lugar']) == ('ir', 'sala_oeste')
    assert classificar('o cubo não importa mais', ROBOS, lugares, CATALOGO_LAB) is None   # vai à LLM


def test_confere_so_os_campos_da_intencao():
    from missao.testar_llm import confere
    caso = {'texto': 'robot1, pare', 'intencao': 'parar', 'robos': ['robot1']}
    assert confere(caso, {'intencao': 'parar', 'robos': ['robot1'], 'lugar': 'x', 'objetos': ['bola']})
    assert not confere(caso, {'intencao': 'parar', 'robos': []})
    assert not confere(caso, None)
    caso = {'texto': '…', 'intencao': 'remover', 'objetos': [], 'manter': ['bola']}
    assert confere(caso, {'intencao': 'remover', 'objetos': [], 'manter': ['bola']})
    assert not confere(caso, {'intencao': 'remover', 'objetos': ['bola'], 'manter': []})


def test_volte_para_a_doca_no_singular_vale_com_um_robo_so():
    """14/12: "volte para a doca" com só o robot1 foi para a LLM e voltou `outro`."""
    assert interpretar('volte para a doca', ('robot1',), {}).tipo == 'doca'
    assert interpretar('pare', ('robot1',), {}).tipo == 'parar'
    assert interpretar('volte para a doca', ROBOS, {}) is None      # com vários robôs, segue ambíguo
