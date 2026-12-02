"""Testes do ciclo de decisão com executores falsos (sem ROS)."""

from types import SimpleNamespace

import pytest

from missao import logica as L
from missao.ciclo import Ciclo, PAUSA_ACOPLAR
from missao.config import Robo


class Falso:
    def __init__(self):
        self.ordens, self.resultado = [], None

    def desacoplar(self):
        self.ordens.append('desacoplar')

    def acoplar(self):
        self.ordens.append('acoplar')

    def navegar(self, x, y, yaw):
        self.ordens.append('navegar')

    def cancelar(self):
        self.ordens.append('cancelar')

    def cancelar_acoplamento(self):
        self.ordens.append('cancelar_acoplamento')

    def colher(self):
        r, self.resultado = self.resultado, None
        return r


def montar(docas):
    cfg = SimpleNamespace(
        robos=[Robo(f'robot{i + 1}', d, 0.6) for i, d in enumerate(docas)],
        tempo={'limite': 600, 'margem': 30, 'velocidade': 0.2, 'fator_caminho': 1.0, 'acoplar': 20},
        confirmacao={'tolerancia': 0.5}, percepcao={'alcance': 2.0},
        catalogo={'garrafa': 'garrafa amarela'})
    m = L.Missao.criar(cfg, {'A1': [(5.0, 5.0, 0.0)]}, ['garrafa'])
    relogio = {'t': 0.0}
    ex = {nome: Falso() for nome in m.robos}
    c = Ciclo(m, ex, lambda: relogio['t'], imprimir=False)
    m.inicio = 0.0
    for nome in m.robos:
        c.voltar(nome, 'teste')
        m.robos[nome].pose = m.robos[nome].aproximacao     # chegou à pose de aproximação
    return m, c, ex, relogio


def test_docas_vizinhas_acoplam_uma_por_vez():
    m, c, ex, relogio = montar([(0.0, 0.0, 0.0), (1.0, 0.0, 0.0)])
    ex['robot1'].resultado = (1, 'navegar', True, 4)
    ex['robot2'].resultado = (1, 'navegar', True, 4)
    c.passo()
    fases = {n: r.fase for n, r in m.robos.items()}
    assert sorted(fases.values()) == [L.ACOPLANDO, L.RETORNANDO]
    primeiro = next(n for n, f in fases.items() if f == L.ACOPLANDO)
    segundo = next(n for n, f in fases.items() if f == L.RETORNANDO)
    ex[primeiro].resultado = (2, 'acoplar', True, 4)
    relogio['t'] = 15.0
    c.passo()
    assert m.robos[primeiro].fase == L.ACOPLADO
    assert m.robos[segundo].fase == L.ACOPLANDO


def test_docas_afastadas_acoplam_juntas():
    m, c, ex, _ = montar([(0.0, 0.0, 0.0), (5.0, 0.0, 0.0)])
    ex['robot1'].resultado = (1, 'navegar', True, 4)
    ex['robot2'].resultado = (1, 'navegar', True, 4)
    c.passo()
    assert all(r.fase == L.ACOPLANDO for r in m.robos.values())


def test_falha_de_acoplar_tenta_de_novo_depois_da_pausa():
    m, c, ex, relogio = montar([(0.0, 0.0, 0.0)])
    ex['robot1'].resultado = (1, 'navegar', True, 4)
    c.passo()
    ex['robot1'].resultado = (2, 'acoplar', False, 5)
    relogio['t'] = 20.0
    c.passo()
    assert m.robos['robot1'].fase == L.RETORNANDO
    ex['robot1'].resultado = (3, 'navegar', True, 4)
    relogio['t'] = 21.0
    c.passo()
    assert m.robos['robot1'].fase == L.RETORNANDO          # ainda na pausa
    relogio['t'] = 20.0 + PAUSA_ACOPLAR + 0.1
    c.passo()
    assert m.robos['robot1'].fase == L.ACOPLANDO
    assert ex['robot1'].ordens.count('acoplar') == 2
    assert 'cancelar_acoplamento' in ex['robot1'].ordens      # encerra o Dock que ficou rodando


def test_dock_recusado_espera_mais_antes_de_tentar_de_novo():
    from missao.ciclo import PAUSA_ACOPLAR_RECUSADO
    m, c, ex, relogio = montar([(0.0, 0.0, 0.0)])
    ex['robot1'].resultado = (1, 'navegar', True, 4)
    c.passo()
    ex['robot1'].resultado = (2, 'acoplar', False, 'rejeitada')   # "docking behavior already running"
    relogio['t'] = 20.0
    c.passo()
    ex['robot1'].resultado = (3, 'navegar', True, 4)
    relogio['t'] = 20.0 + PAUSA_ACOPLAR + 0.1
    c.passo()
    assert m.robos['robot1'].fase == L.RETORNANDO
    relogio['t'] = 20.0 + PAUSA_ACOPLAR_RECUSADO + 0.1
    c.passo()
    assert m.robos['robot1'].fase == L.ACOPLANDO


def test_docas_a_2_5_m_acoplam_uma_por_vez():
    # No laboratório as docas ficam próximas; o padrão (3 m) também cobre as docas do maze (2,5 m).
    m, c, ex, relogio = montar([(0.0, 0.0, 0.0), (2.5, 0.0, 0.0)])
    ex['robot1'].resultado = (1, 'navegar', True, 4)
    ex['robot2'].resultado = (1, 'navegar', True, 4)
    c.passo()
    assert sorted(r.fase for r in m.robos.values()) == [L.ACOPLANDO, L.RETORNANDO]


def test_dock_so_comeca_perto_da_aproximacao():
    m, c, ex, relogio = montar([(0.0, 0.0, 0.0)])
    r = m.robos['robot1']
    r.pose = (r.aproximacao[0] - 0.8, r.aproximacao[1], 0.0)     # Nav2 deu sucesso a 0,8 m
    ex['robot1'].resultado = (1, 'navegar', True, 4)
    c.passo()
    assert r.fase == L.RETORNANDO and 'acoplar' not in ex['robot1'].ordens


def test_acoplado_na_doca_de_outro_robo_fica_registrado():
    m, c, ex, relogio = montar([(0.0, 0.0, 0.0)])
    ex['robot1'].resultado = (1, 'navegar', True, 4)
    c.passo()
    m.robos['robot1'].pose = (1.0, 0.0, 0.0)
    ex['robot1'].resultado = (2, 'acoplar', True, 4)
    c.passo()
    assert any(e['evento'] == 'doca_trocada' for e in m.eventos)


# ---------- sucesso falso do Nav2 (E5) ----------

def test_sucesso_do_nav2_com_o_robo_longe_nao_inicia_o_dock():
    m, c, ex, relogio = montar([(0.0, 0.0, 0.0)])
    r = m.robos['robot1']
    r.pose = (-4.7, 0.0, 0.0)                 # a 4,1 m da aproximação (-0,6; 0)
    ex['robot1'].resultado = (1, 'navegar', True, 4)
    c.passo()
    assert r.fase == L.RETORNANDO and 'robot1' not in c.na_fila and 'acoplar' not in ex['robot1'].ordens
    assert ex['robot1'].ordens.count('navegar') == 2             # a meta foi reenviada
    falso = [e for e in m.eventos if e['evento'] == 'chegada_falsa'][0]
    assert falso['sucesso'] is True and falso['distancia'] == pytest.approx(4.1, abs=0.1)


def test_depois_de_tres_reenvios_o_resultado_vale_como_veio():
    m, c, ex, relogio = montar([(0.0, 0.0, 0.0)])
    m.robos['robot1'].pose = (-4.7, 0.0, 0.0)
    for _ in range(3):
        ex['robot1'].resultado = (1, 'navegar', True, 4)
        c.passo()
        assert m.robos['robot1'].fase == L.RETORNANDO and 'robot1' not in c.na_fila
    ex['robot1'].resultado = (1, 'navegar', True, 4)
    c.passo()
    assert m.robos['robot1'].fase == L.ACOPLANDO                  # sem mais reenvios: segue o fluxo antigo


def test_chegada_de_verdade_segue_direto_para_o_dock():
    m, c, ex, relogio = montar([(0.0, 0.0, 0.0)])
    m.robos['robot1'].pose = (-0.5, 0.1, 0.0)                     # a 0,14 m da aproximação
    ex['robot1'].resultado = (1, 'navegar', True, 4)
    c.passo()
    assert m.robos['robot1'].fase == L.ACOPLANDO
    assert not [e for e in m.eventos if e['evento'] == 'chegada_falsa']


def test_navegacao_abortada_longe_da_doca_tenta_de_novo_antes_do_dock():
    m, c, ex, relogio = montar([(0.0, 0.0, 0.0)])
    m.robos['robot1'].pose = (-4.7, 0.0, 0.0)
    ex['robot1'].resultado = (1, 'navegar', False, 6)
    c.passo()
    assert m.robos['robot1'].fase == L.RETORNANDO and ex['robot1'].ordens.count('navegar') == 2
    m.robos['robot1'].pose = (-1.0, 0.0, 0.0)                     # perto o bastante (0,4 m)
    ex['robot1'].resultado = (1, 'navegar', False, 6)
    c.passo()
    assert m.robos['robot1'].fase == L.ACOPLANDO                  # abortou, mas já está junto da doca


def test_busca_dada_como_cumprida_longe_do_ponto_e_reenviada_sem_marcar_visitado():
    from missao.test_ordem import buscando, montar as montar_missao
    m, c, ex, _, _ = montar_missao()
    r = buscando(m, c)
    ponto = r.tarefa.ponto
    r.pose = (30.0, 30.0, 0.0)
    ex['robot1'].resultado = (1, 'navegar', True, 4)
    c.passo()
    assert r.fase == L.BUSCANDO and not m.pontos[ponto].visitado
    assert 'chegada_falsa' in [e['evento'] for e in m.eventos]


# ---------- docas coladas (laboratório: ~0,5 m) ----------

def montar_na_doca(docas):
    cfg = SimpleNamespace(
        robos=[Robo(f'robot{i + 1}', d, 0.6) for i, d in enumerate(docas)],
        tempo={'limite': 600, 'margem': 30, 'velocidade': 0.2, 'fator_caminho': 1.0, 'acoplar': 20},
        confirmacao={'tolerancia': 0.5}, percepcao={'alcance': 2.0},
        catalogo={'garrafa': 'garrafa amarela'})
    m = L.Missao.criar(cfg, {'A1': [(5.0, 5.0, 0.0)]}, ['garrafa'])
    relogio = {'t': 0.0}
    ex = {nome: Falso() for nome in m.robos}
    c = Ciclo(m, ex, lambda: relogio['t'], imprimir=False)
    for r in m.robos.values():
        r.fase, r.pose = L.NA_DOCA, r.doca
    return m, c, ex, relogio


def test_docas_coladas_desacoplam_uma_por_vez():
    m, c, ex, relogio = montar_na_doca([(0.0, 0.0, 0.0), (0.0, 0.5, 0.0), (0.0, 1.0, 0.0)])
    c.iniciar()
    assert [r.fase for r in m.robos.values()] == [L.SAINDO, L.NA_DOCA, L.NA_DOCA]
    ex['robot1'].resultado = (1, 'desacoplar', True, 4)
    m.robos['robot1'].pose = (0.4, 0.0, 180.0)       # recuou e girou, ainda perto das docas
    c.passo()
    assert m.robos['robot2'].fase == L.NA_DOCA        # espera o robot1 se afastar 1 m
    m.robos['robot1'].pose = (2.0, 0.0, 0.0)
    c.passo()
    assert m.robos['robot2'].fase == L.SAINDO and m.robos['robot3'].fase == L.NA_DOCA


def test_docas_afastadas_desacoplam_juntas():
    m, c, ex, relogio = montar_na_doca([(0.0, 0.0, 0.0), (0.0, 2.5, 0.0)])
    c.iniciar()
    assert all(r.fase == L.SAINDO for r in m.robos.values())


def test_doca_trocada_com_docas_a_meio_metro():
    m, c, ex, relogio = montar([(0.0, 0.0, 0.0), (0.0, 0.5, 0.0)])
    ex['robot1'].resultado = (1, 'navegar', True, 4)
    c.passo()
    m.robos['robot1'].pose = (0.0, 0.45, 0.0)       # acoplou na doca do robot2
    ex['robot1'].resultado = (2, 'acoplar', True, 4)
    c.passo()
    assert any(e['evento'] == 'doca_trocada' and e['robo'] == 'robot1' for e in m.eventos)
