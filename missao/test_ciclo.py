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


def test_robo_sem_dados_sai_da_rodada_e_libera_a_vez_na_doca():
    # 17/12: robot1 congelado (sem odom no PC) segurava a vez; o vizinho esperou até o PRAZO_ACOPLAR (90 s).
    m, c, ex, relogio = montar([(0.0, 0.0, 0.0), (1.0, 0.0, 0.0)])
    ex['robot1'].resultado = (1, 'navegar', True, 4)
    ex['robot2'].resultado = (1, 'navegar', True, 4)
    c.passo()
    primeiro = next(n for n, r in m.robos.items() if r.fase == L.ACOPLANDO)
    segundo = next(n for n in m.robos if n != primeiro)
    assert m.robos[segundo].fase == L.RETORNANDO
    ex[primeiro].sem_dados_ha = lambda: 5.0          # atraso curto: nada muda
    relogio['t'] = 5.0
    c.passo()
    assert m.robos[primeiro].fase == L.ACOPLANDO
    ex[primeiro].sem_dados_ha = lambda: 16.0
    relogio['t'] = 16.0
    c.passo()
    assert m.robos[primeiro].fase == L.FALHA and ex[primeiro].ordens[-1] == 'cancelar'
    assert m.robos[segundo].fase == L.ACOPLANDO      # bem antes dos 90 s
    assert any(e['evento'] == 'fase' and e['robo'] == primeiro and 'sem dados' in e.get('motivo', '')
               for e in m.eventos)


def test_segunda_falha_de_acoplar_com_vizinho_acoplado_avisa_doca_tomada():
    # 17/12: robot2 acoplou na doca do robot3, que abortou 2 vezes; o AMCL não provou a troca.
    m, c, ex, relogio = montar([(0.0, 0.0, 0.0), (1.0, 0.0, 0.0)])
    ex['robot1'].doca_visivel = True
    r1, r2 = m.robos['robot1'], m.robos['robot2']
    r2.fase = L.ACOPLADO
    r1.fase = L.ACOPLANDO
    for tentativa in (1, 2):
        ex['robot1'].resultado = (tentativa, 'acoplar', False, 6)
        relogio['t'] += 1.0
        c.passo()
        if tentativa == 1:
            assert not any(e['evento'] == 'doca_tomada_suspeita' for e in m.eventos)
        r1.fase = L.ACOPLANDO
    assert any(e['evento'] == 'doca_tomada_suspeita' and e['vizinhos'] == ['robot2'] for e in m.eventos)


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
    r.pose = (r.aproximacao[0] - 1.0, r.aproximacao[1], 0.0)     # Nav2 deu sucesso a 1 m
    ex['robot1'].resultado = (1, 'navegar', True, 4)
    c.passo()
    assert r.fase == L.RETORNANDO and 'acoplar' not in ex['robot1'].ordens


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


def test_chegadas_falsas_esgotadas_nao_consomem_pontos_e_param_o_robo():
    from missao.ciclo import CHEGADAS_FALSAS
    from missao.test_ordem import buscando, montar as montar_missao
    m, c, ex, _, _ = montar_missao()
    r = buscando(m, c)
    for serie in range(2):
        if serie:
            r.tarefa, r.fase = m.proxima_na_area('robot1', 0.0), L.BUSCANDO
        ponto = r.tarefa.ponto
        r.pose = (30.0, 30.0, 0.0)                    # Nav2 com TF velho: "chegou" sempre daqui
        for _ in range(CHEGADAS_FALSAS + 1):
            ex['robot1'].resultado = (1, 'navegar', True, 4)
            c._resultados(0.0)
        assert not m.pontos[ponto].visitado
    assert r.fase == L.FALHA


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
    m.robos['robot1'].pose = (-0.4, 0.0, 180.0)      # recuou e girou, ainda perto das docas
    c.passo()
    r1 = m.robos['robot1']
    assert r1.fase == L.SAINDO and r1.tarefa.tipo == 'SAIR' and r1.tarefa.x == pytest.approx(-1.2)
    assert m.robos['robot2'].fase == L.NA_DOCA        # espera o robot1 se afastar
    ex['robot1'].resultado = (2, 'navegar', True, 4)
    m.robos['robot1'].pose = (-1.2, 0.0, 180.0)
    c.passo()
    assert r1.fase in (L.LIVRE, L.BUSCANDO)           # saiu da fase de saída
    assert m.robos['robot2'].fase == L.SAINDO and m.robos['robot3'].fase == L.NA_DOCA


def test_undock_mudo_com_o_robo_na_doca_fica_fora_e_a_fila_anda():
    from missao.ciclo import PRAZO_DESACOPLAR
    m, c, ex, relogio = montar_na_doca([(0.0, 0.0, 0.0), (0.0, 0.5, 0.0)])
    c.iniciar()                                       # robot1 saindo; pose segue na doca (11/12 17:40)
    relogio['t'] = PRAZO_DESACOPLAR + 1
    c.passo()
    assert m.robos['robot1'].fase == L.FALHA
    assert 'navegar' not in ex['robot1'].ordens and 'cancelar' in ex['robot1'].ordens
    assert any(e['evento'] == 'desacoplar_sem_prova' for e in m.eventos)
    c.passo()
    assert m.robos['robot2'].fase == L.SAINDO         # o vizinho em FALHA não trava a fila


def test_saida_que_nao_se_afasta_expira_e_libera_a_fila():
    from missao.ciclo import PRAZO_SAIR
    m, c, ex, relogio = montar_na_doca([(0.0, 0.0, 0.0), (0.0, 0.5, 0.0)])
    c.iniciar()
    ex['robot1'].resultado = (1, 'desacoplar', True, 4)
    c.passo()
    assert m.robos['robot1'].tarefa.tipo == 'SAIR'
    m.robos['robot1'].pose = (-0.4, 2.0, 0.0)         # parou longe da doca do robot2 (> 1 m)
    relogio['t'] = PRAZO_SAIR + 1
    c.passo()
    assert m.robos['robot1'].fase not in (L.SAINDO, L.FALHA) and 'cancelar' in ex['robot1'].ordens
    assert m.robos['robot2'].fase == L.SAINDO


def test_desacoplar_recusado_por_ja_estar_fora_segue_para_a_saida():
    m, c, ex, relogio = montar_na_doca([(0.0, 0.0, 0.0), (0.0, 0.5, 0.0)])
    c.iniciar()
    ex['robot1'].resultado = (1, 'desacoplar', False, 'rejeitada')
    c.passo()
    assert m.robos['robot1'].fase == L.SAINDO and m.robos['robot1'].tarefa.tipo == 'SAIR'
    assert any(e['evento'] == 'ja_fora_da_doca' for e in m.eventos)


def test_docas_afastadas_desacoplam_juntas():
    m, c, ex, relogio = montar_na_doca([(0.0, 0.0, 0.0), (0.0, 2.5, 0.0)])
    c.iniciar()
    assert all(r.fase == L.SAINDO for r in m.robos.values())


def test_docas_coladas_esperam_no_ponto_de_saida_e_acoplam_um_por_vez():
    m, c, ex, relogio = montar_na_doca([(0.0, 0.0, 0.0), (0.0, 0.5, 0.0)])
    m.inicio = 0.0
    for nome in m.robos:
        m.robos[nome].fase = L.BUSCANDO
        c.voltar(nome, 'teste')
    r1, r2 = m.robos['robot1'], m.robos['robot2']
    assert r1.tarefa.tipo == 'ESPERA_DOCA' and r1.tarefa.x == pytest.approx(-1.2)
    r1.pose, r2.pose = (-1.2, 0.0, 0.0), (-1.2, 0.5, 0.0)
    ex['robot1'].resultado = (1, 'navegar', True, 4)
    ex['robot2'].resultado = (1, 'navegar', True, 4)
    c.passo()
    # robot1 chegou primeiro à espera: vai à aproximação; robot2 espera a vez.
    assert r1.tarefa.tipo == 'RETORNAR' and r2.tarefa.tipo == 'ESPERA_DOCA'
    r1.pose = r1.aproximacao
    ex['robot1'].resultado = (2, 'navegar', True, 4)
    c.passo()
    assert r1.fase == L.ACOPLANDO and r2.fase == L.RETORNANDO
    r1.pose = (0.0, 0.45, 0.0)                      # acoplou na doca do robot2
    ex['robot1'].resultado = (3, 'acoplar', True, 4)
    c.passo()
    assert any(e['evento'] == 'doca_trocada' and e['robo'] == 'robot1' for e in m.eventos)
    # 17/12: o robot2 vai à doca livre (a do robot1), não à própria, ocupada.
    assert r1.doca == (0.0, 0.5, 0.0) and r2.doca == (0.0, 0.0, 0.0)
    assert r2.fase == L.RETORNANDO and abs(r2.tarefa.y) < 0.01


def test_falha_longe_do_ponto_de_espera_nao_entra_na_fila():
    # 17/12: robot3 falhou a 8,7 m da espera, entrou na fila e recebeu a vez de acoplar longe (260 s).
    m, c, ex, relogio = montar_na_doca([(0.0, 0.0, 0.0), (0.0, 0.5, 0.0)])
    m.inicio = 0.0
    r1 = m.robos['robot1']
    r1.fase = L.BUSCANDO
    c.voltar('robot1', 'teste')
    assert r1.tarefa.tipo == 'ESPERA_DOCA'
    r1.pose = (-9.0, 0.0, 0.0)                       # 7,8 m da espera
    ex['robot1'].resultado = (1, 'navegar', False, 6)
    c.passo()
    assert 'robot1' not in c.na_fila and ex['robot1'].ordens[-1] == 'navegar'
    r1.pose = (-2.0, 0.0, 0.0)                       # perto da espera (0,8 m): falhar aqui vale
    ex['robot1'].resultado = (2, 'navegar', False, 6)
    c.passo()
    assert 'robot1' in c.na_fila or r1.tarefa.tipo == 'RETORNAR'


def test_volta_com_docas_coladas_conta_a_espera_na_fila():
    m, *_ = montar_na_doca([(0.0, 0.0, 0.0), (0.0, 0.5, 0.0), (0.0, 1.0, 0.0)])
    sozinho, *_ = montar_na_doca([(0.0, 0.0, 0.0), (0.0, 5.0, 0.0), (0.0, 10.0, 0.0)])
    for missao in (m, sozinho):
        missao.robos['robot1'].pose = (3.0, 0.0, 0.0)
    extra = m.custo_retorno('robot1') - sozinho.custo_retorno('robot1')
    assert extra == pytest.approx(20.0)              # um vizinho colado (robot2): +1 acoplamento


def test_porta_um_robo_por_vez():
    # Porta em (0, -1); corredor abaixo de y = -1. Os dois vão a um ponto do corredor.
    m, c, ex, _ = montar_na_doca([(0.0, 3.0, 0.0), (1.0, 3.0, 0.0)])
    m.corredor = {'porta': [0.0, -1.0], 'y_max': -1.0, 'robos': 2}
    for nome, pose in (('robot1', (0.0, 0.0, -90.0)), ('robot2', (0.5, 0.2, -90.0))):
        r = m.robos[nome]
        r.fase, r.pose = L.BUSCANDO, pose
        r.tarefa = L.Tarefa('BUSCAR', 0.0, -5.0, -90.0, ponto=0, inicio=0.0)
    c._porta(0.0)
    assert c.porta_dono == 'robot1' and 'robot2' in c.porta_fila
    assert ex['robot2'].ordens == ['cancelar'] and ex['robot1'].ordens == []
    m.robos['robot1'].pose = (0.0, -2.5, -90.0)          # atravessou e se afastou
    c._porta(5.0)
    assert c.porta_dono == 'robot2' and not c.porta_fila
    assert ex['robot2'].ordens == ['cancelar', 'navegar']   # retoma a mesma meta


def test_porta_expira_se_o_dono_fica_preso():
    m, c, ex, _ = montar_na_doca([(0.0, 3.0, 0.0), (1.0, 3.0, 0.0)])
    m.corredor = {'porta': [0.0, -1.0], 'y_max': -1.0, 'robos': 2}
    for nome, pose in (('robot1', (0.0, -0.9, -90.0)), ('robot2', (0.5, 0.2, -90.0))):
        r = m.robos[nome]
        r.fase, r.pose = L.BUSCANDO, pose
        r.tarefa = L.Tarefa('BUSCAR', 0.0, -5.0, -90.0, ponto=0, inicio=0.0)
    c._porta(0.0)
    c._porta(30.0)
    assert c.porta_dono == 'robot1'                       # ainda dentro do prazo da porta
    c._porta(61.0)
    assert c.porta_dono == 'robot2'                       # robot1 preso: robot2 passa


def test_ensaio_de_um_robo_volta_a_doca_quando_acha_os_dois_pedidos():
    """Ensaio 1.5: um robô, cubo e bola pedidos, garrafa e urso no caminho. Sem outro robô para
    confirmar (ensaio.sem_confirmacao), os dois achados concluem e ele volta à doca."""
    cfg = SimpleNamespace(
        robos=[Robo('robot1', (0.0, 0.0, 0.0), 0.6)],
        tempo={'limite': 300, 'margem': 30, 'velocidade': 0.2, 'fator_caminho': 1.0, 'acoplar': 20},
        confirmacao={'tolerancia': 0.5}, percepcao={'alcance': 2.0},
        catalogo={'cubo': 'cubo mágico', 'bola': 'bola de vôlei', 'garrafa': 'garrafa', 'urso': 'urso'},
        ensaio={'sem_confirmacao': True})
    m = L.Missao.criar(cfg, {'A1': [(2.0, 0.0, 0.0), (4.0, 0.0, 0.0), (6.0, 0.0, 0.0)]}, ['cubo', 'bola'])
    relogio = {'t': 0.0}
    c = Ciclo(m, {'robot1': Falso()}, lambda: relogio['t'], imprimir=False)
    m.inicio, m.robos['robot1'].fase = 0.0, L.LIVRE
    c.passo()
    assert m.robos['robot1'].fase == L.BUSCANDO
    for t, objeto in ((10, 'garrafa'), (20, 'urso'), (30, 'cubo')):
        relogio['t'] = t
        c.observacao('robot1', objeto, 2.0, 1.0, 1.0)
    c.passo()
    assert m.robos['robot1'].fase == L.BUSCANDO                    # falta a bola
    assert set(m.avistamentos) == {'garrafa', 'urso'} and m.objetos['cubo'].estado == L.CONCLUIDO
    relogio['t'] = 40
    c.observacao('robot1', 'bola', 4.0, 1.0, 1.0)
    c.passo()
    assert m.robos['robot1'].fase == L.RETORNANDO
    assert any(e.get('motivo') == 'todos concluídos' for e in m.eventos)


def test_robo_parado_sem_pontos_refaz_a_volta_quando_ha_objeto_pendente():
    m, c, ex, relogio = montar([(0.0, 0.0, 0.0)])
    m.repetir_pontos = False
    for p in m.pontos:
        p.visitado = True
    c.fase('robot1', L.LIVRE)
    c.passo()
    assert m.robos['robot1'].fase == L.PARADO and 'robot1' in c.sem_ponto
    c.passo()                                           # segue parado, sem repetir o aviso
    assert m.robos['robot1'].fase == L.PARADO
    m.repetir_pontos = True                             # a nova volta liga: o robô volta à busca sozinho
    relogio['t'] = 5.0
    c.passo()
    assert m.robos['robot1'].fase == L.BUSCANDO and 'robot1' not in c.sem_ponto
    assert ex['robot1'].ordens[-1] == 'navegar'


def test_undock_sem_resposta_segue_depois_do_prazo():
    from missao.ciclo import PRAZO_DESACOPLAR
    m, c, ex, relogio = montar([(0.0, 0.0, 0.0)])
    c.fase('robot1', L.SAINDO)
    relogio['t'] = PRAZO_DESACOPLAR - 1
    c.passo()
    assert m.robos['robot1'].fase == L.SAINDO
    relogio['t'] = PRAZO_DESACOPLAR + 1
    c.passo()
    assert m.robos['robot1'].fase != L.SAINDO or m.robos['robot1'].tarefa.tipo == 'SAIR'
    assert any(e['evento'] == 'desacoplar_sem_resposta' for e in m.eventos)


def test_no_ponto_de_verificacao_o_robo_vira_para_os_lados_e_segue_esperando():
    from missao.ciclo import VARREDURA
    m, c, ex, relogio = montar([(0.0, 0.0, 0.0), (5.0, 0.0, 0.0)])
    m.observar('robot2', 'garrafa', 5.0, 5.0, 0.0)
    r = m.robos['robot1']
    r.tarefa = L.Tarefa('CONFIRMAR', 4.0, 5.0, 0.0, objeto='garrafa', inicio=0.0)
    m.objetos['garrafa'].estado, m.objetos['garrafa'].verificador = L.EM_CONFIRMACAO, 'robot1'
    c.fase('robot1', L.CONFIRMANDO, objeto='garrafa')
    r.pose = (4.0, 5.0, 0.0)
    ex['robot1'].resultado = (1, 'navegar', True, 4)
    c.passo()
    assert 'robot1' in c.espera
    antes = ex['robot1'].ordens.count('navegar')
    for t, _ in VARREDURA:
        relogio['t'] = t + 0.1
        ex['robot1'].resultado = (2, 'navegar', True, 4)     # o giro anterior terminou
        c.passo()
        assert r.fase == L.CONFIRMANDO and 'robot1' in c.espera
    assert ex['robot1'].ordens.count('navegar') == antes + len(VARREDURA)


def test_dock_status_fora_da_doca_conclui_a_saida_sem_a_resposta_do_undock():
    m, c, ex, relogio = montar([(0.0, 0.0, 0.0)])
    c.fase('robot1', L.SAINDO)
    ex['robot1'].acoplado = True                       # ainda nos contatos
    relogio['t'] = 2.0
    c.passo()
    assert m.robos['robot1'].fase == L.SAINDO
    ex['robot1'].acoplado = False                      # saiu, e a resposta do Undock não veio
    relogio['t'] = 6.0
    c.passo()
    assert m.robos['robot1'].fase != L.SAINDO or m.robos['robot1'].tarefa.tipo == 'SAIR'
    e = [e for e in m.eventos if e['evento'] == 'desacoplar_sem_resposta']
    assert e and e[0]['por'] == 'dock_status'


def test_dock_status_acoplado_conclui_o_acoplamento_sem_a_resposta_do_dock():
    m, c, ex, relogio = montar([(0.0, 0.0, 0.0)])
    ex['robot1'].resultado = (1, 'navegar', True, 4)
    c.passo()
    assert m.robos['robot1'].fase == L.ACOPLANDO
    ex['robot1'].acoplado = True
    relogio['t'] = 25.0
    c.passo()
    assert m.robos['robot1'].fase == L.ACOPLADO


def test_acoplando_sem_resposta_nem_dock_status_conta_falha_depois_do_prazo():
    from missao.ciclo import PRAZO_ACOPLAR
    m, c, ex, relogio = montar([(0.0, 0.0, 0.0)])
    ex['robot1'].resultado = (1, 'navegar', True, 4)
    c.passo()
    relogio['t'] = PRAZO_ACOPLAR - 1
    c.passo()
    assert m.robos['robot1'].fase == L.ACOPLANDO
    relogio['t'] = PRAZO_ACOPLAR + 1
    c.passo()
    assert m.robos['robot1'].tentativas_acoplar == 1 and m.robos['robot1'].fase == L.RETORNANDO
    assert 'cancelar_acoplamento' in ex['robot1'].ordens


def montar_pista():
    """robot1 buscando em (0, 0) rumo a (2, 0); robot2 parado. Guarda os destinos de navegar."""
    from missao.test_ordem import buscando, montar as montar_missao
    m, c, ex, relogio, _ = montar_missao()
    r = buscando(m, c)
    r.pose = (0.0, 0.0, 0.0)
    metas = []
    ex['robot1'].navegar = lambda x, y, yaw: metas.append((x, y, round(yaw)))
    return m, c, ex, relogio, r, metas


def test_pista_vira_o_robo_olha_parado_e_retoma_o_ponto():
    # 16/12: o cubo apareceu num quadro só, a 1,6 m, e o robot1 seguiu adiante (C6).
    from missao.ciclo import OLHAR_PARADO
    m, c, ex, relogio, r, metas = montar_pista()
    tarefa = r.tarefa
    c.pista('robot1', 'garrafa', 0.0, 1.5)
    assert metas == [(0.0, 0.0, 90)]                     # vira no lugar, de frente para a pista
    ex['robot1'].resultado = (1, 'navegar', True, 4)     # fim do giro: não é a chegada ao ponto
    relogio['t'] = 1.0
    c.passo()
    assert r.fase == L.BUSCANDO and r.tarefa is tarefa and not m.pontos[tarefa.ponto].visitado
    relogio['t'] = 1.0 + OLHAR_PARADO
    c.passo()
    assert metas[-1] == (tarefa.x, tarefa.y, round(tarefa.yaw)) and 'robot1' not in c.olhando
    assert [e['achado'] for e in m.eventos if e['evento'] == 'pista_olhada'] == [False]


def test_observacao_durante_a_olhada_retoma_na_hora():
    m, c, ex, relogio, r, metas = montar_pista()
    c.pista('robot1', 'garrafa', 0.0, 1.5)
    c.observacao('robot1', 'garrafa', 0.0, 1.5)          # os 3 quadros chegaram antes do fim do giro
    c.passo()
    assert len(metas) == 2 and 'robot1' not in c.olhando
    assert [e['achado'] for e in m.eventos if e['evento'] == 'pista_olhada'] == [True]


def test_sem_resultado_do_giro_retoma_no_prazo():
    from missao.ciclo import OLHAR_MAXIMO
    m, c, ex, relogio, r, metas = montar_pista()
    c.pista('robot1', 'garrafa', 0.0, 1.5)
    relogio['t'] = OLHAR_MAXIMO + 0.1
    c.passo()
    assert len(metas) == 2 and 'robot1' not in c.olhando


def test_pista_ignorada_fora_da_busca_repetida_ou_de_objeto_ja_achado():
    m, c, ex, relogio, r, metas = montar_pista()
    c.pista('robot1', 'urso', 0.0, 1.5)                  # fora do pedido
    c.pista('robot2', 'garrafa', 0.0, 1.5)               # robot2 não está buscando
    assert metas == [] and not c.olhando
    c.pista('robot1', 'garrafa', 0.0, 1.5)
    c.passo()
    relogio['t'] = 10.0
    c.passo()
    c.pista('robot1', 'garrafa', 0.3, 1.6)               # a 0,3 m da que já foi olhada
    assert len(metas) == 2 and not c.olhando
    m.objetos['garrafa'].estado = L.LOCALIZADO
    c.pista('robot1', 'garrafa', 3.0, 3.0)
    assert len(metas) == 2


def test_pista_olhada_por_um_robo_ainda_para_outro_robo():
    # 17/12: o robot1 olhou o cubo atrás de uma cadeira e não viu; a vista do robot3, a 0,67 m, era descartada.
    from missao.test_ordem import buscando
    m, c, ex, relogio, r, metas = montar_pista()
    c.pista('robot1', 'garrafa', 0.0, 1.5)
    r2 = buscando(m, c, 'robot2')
    r2.pose = (0.0, 3.0, 0.0)
    metas2 = []
    ex['robot2'].navegar = lambda x, y, yaw: metas2.append((x, y, round(yaw)))
    c.pista('robot2', 'garrafa', 0.6, 1.5)               # a 0,6 m da pista do robot1, vista por outro robô
    assert metas2 == [(0.0, 3.0, -68)] and 'robot2' in c.olhando


def test_ordem_durante_a_olhada_cancela_a_olhada_sem_retomar_o_ponto():
    m, c, ex, relogio, r, metas = montar_pista()
    c.pista('robot1', 'garrafa', 0.0, 1.5)
    c.comando('robot1, pare tudo e vá até o ponto_leste')
    c.passo()
    assert r.fase == L.EM_ORDEM and 'robot1' not in c.olhando and metas[-1][:2] == (10.0, 0.0)


def test_primeiro_ponto_espera_o_primeiro_quadro_da_camera():
    # 18/12: a câmera só entrega o 1º quadro ~14 s depois do undock; o robot3 passou pelo urso sem imagem.
    from missao.ciclo import ESPERA_CAMERA
    m, c, ex, relogio = montar([(0.0, 0.0, 0.0)])
    pronta = {'v': False}
    ex['robot1'].camera_pronta = lambda: pronta['v']
    m.robos['robot1'].fase, m.robos['robot1'].tarefa = L.LIVRE, None
    ex['robot1'].ordens.clear()
    c.passo()
    assert 'navegar' not in ex['robot1'].ordens and m.robos['robot1'].fase == L.LIVRE
    relogio['t'] = 5.0
    pronta['v'] = True
    c.passo()
    assert ex['robot1'].ordens[-1] == 'navegar'
    assert [e['evento'] for e in m.eventos if 'camera' in e['evento']] == ['esperando_camera', 'camera_pronta']
    # Sem quadro nenhum: vai depois de ESPERA_CAMERA, com o evento.
    m, c, ex, relogio = montar([(0.0, 0.0, 0.0)])
    ex['robot1'].camera_pronta = lambda: False
    m.robos['robot1'].fase, m.robos['robot1'].tarefa = L.LIVRE, None
    c.passo()
    relogio['t'] = ESPERA_CAMERA + 1
    c.passo()
    assert ex['robot1'].ordens[-1] == 'navegar'
    assert any(e['evento'] == 'camera_sem_quadro' for e in m.eventos)


def test_pedido_de_duas_garrafas():
    from missao import llm
    from missao.detectores import cores_no_pedido
    cat = {'garrafa': 'garrafa de água, garrafinha, garraf, bottle', 'cubo': 'cubo mágico, cube, cub, rubik',
           'urso': 'urso de pelúcia, ursinho, teddy'}
    assert llm.com_repetidos(['garrafa', 'cubo'], 'Encontre duas garrafas e o cubo', cat) == ['garrafa', 'garrafa_2', 'cubo']
    assert llm.com_repetidos(['garrafa'], 'a garrafa preta e a garrafa amarela', cat) == ['garrafa', 'garrafa_2']
    assert llm.com_repetidos(['garrafa', 'cubo', 'urso'], 'Encontre o cubo, a garrafa e o urso de pelúcia', cat) \
        == ['garrafa', 'cubo', 'urso']
    assert cores_no_pedido('a garrafa preta e a garrafa amarela', cat)['garrafa'] is None   # cores diferentes
    assert cores_no_pedido('a garrafa preta e o cubo', cat)['garrafa'] == 'pret'
