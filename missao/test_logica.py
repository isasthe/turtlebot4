"""Testes da lógica da missão. Rode no container: python3 -m pytest -q missao"""

from types import SimpleNamespace

import pytest

from missao.config import Robo
from missao import logica as L


def missao(limite=600, pontos=None):
    cfg = SimpleNamespace(
        robos=[Robo('robot1', (0.0, 0.0, 0.0), 0.6), Robo('robot2', (0.0, 2.0, 0.0), 0.6),
               Robo('robot3', (0.0, 4.0, 0.0), 0.6)],
        tempo={'limite': limite, 'margem': 30, 'velocidade': 0.2, 'fator_caminho': 1.0, 'acoplar': 20},
        confirmacao={'tolerancia': 0.5}, percepcao={'alcance': 2.0},
        catalogo={'garrafa': 'garrafa amarela', 'caixa': 'caixa vermelha'},
    )
    areas = {'A1': pontos or [(2.0, 0.0, 0.0), (6.0, 0.0, 0.0), (2.0, 4.0, 0.0), (10.0, 2.0, 0.0)]}
    m = L.Missao.criar(cfg, areas, ['garrafa', 'caixa'])
    m.inicio = 0.0
    for r in m.robos.values():
        r.fase = L.LIVRE
    return m


def test_cada_robo_recebe_ponto_diferente_e_proximo():
    m = missao()
    t1 = m.proxima_busca('robot1', 0)
    t3 = m.proxima_busca('robot3', 0)
    assert (t1.x, t1.y) == (2.0, 0.0)
    assert (t3.x, t3.y) == (2.0, 4.0)
    m.robos['robot1'].tarefa = t1
    m.robos['robot3'].tarefa = t3
    t2 = m.proxima_busca('robot2', 0)
    assert t2.ponto not in (t1.ponto, t3.ponto)


def test_nao_atribui_ponto_que_nao_cabe_no_prazo():
    m = missao(limite=120)
    # Ida de 10 m e volta de 10,6 m a 0,2 m/s não cabem em 120 s.
    m.pontos = [L.Ponto(0, 'A1', 10.0, 0.0, 0.0)]
    assert m.proxima_busca('robot1', 0) is None


def test_precisa_voltar_quando_o_retorno_encosta_no_prazo():
    m = missao(limite=600)
    m.robos['robot1'].pose = (8.6, 0.0, 0.0)   # 9,2 m da aproximação: 46 s + 20 s de acoplar
    assert not m.precisa_voltar('robot1', 400)
    assert m.precisa_voltar('robot1', 510)


def test_confirmacao_exige_outro_robo_e_tolerancia():
    m = missao()
    assert m.observar('robot1', 'garrafa', 3.0, 1.0, 10)['evento'] == 'localizado'
    assert m.observar('robot1', 'garrafa', 3.0, 1.0, 11) is None          # mesmo robô
    assert m.observar('robot2', 'garrafa', 4.0, 1.0, 12)['evento'] == 'divergente'
    assert m.objetos['garrafa'].estado == L.LOCALIZADO
    assert m.observar('robot2', 'garrafa', 3.2, 1.1, 13)['evento'] == 'concluido'
    assert m.objetos['garrafa'].estado == L.CONCLUIDO
    assert m.observar('robot3', 'garrafa', 3.0, 1.0, 14) is None          # já concluído


def test_objeto_fora_do_pedido_e_ignorado():
    m = missao()
    assert m.observar('robot1', 'mochila', 1.0, 1.0, 5) is None


def test_verificador_e_outro_robo_e_mira_o_objeto():
    m = missao(pontos=[(2.0, 0.0, 0.0), (3.0, 2.0, 0.0), (6.0, 0.0, 0.0)])
    m.observar('robot1', 'garrafa', 3.0, 1.0, 10)
    nome, tarefa = m.escolher_verificador('garrafa', 10)
    assert nome != 'robot1'
    assert tarefa.tipo == 'CONFIRMAR'
    assert m.objetos['garrafa'].estado == L.EM_CONFIRMACAO
    # A orientação aponta do ponto escolhido para o objeto.
    from math import atan2, degrees
    assert tarefa.yaw == pytest.approx(degrees(atan2(1.0 - tarefa.y, 3.0 - tarefa.x)))


def test_sem_verificador_disponivel_o_objeto_espera():
    m = missao()
    for r in ('robot2', 'robot3'):
        m.robos[r].fase = L.RETORNANDO
    m.observar('robot1', 'garrafa', 3.0, 1.0, 10)
    assert m.escolher_verificador('garrafa', 10) is None
    assert m.objetos['garrafa'].estado == L.LOCALIZADO


def test_reavaliacao_volta_a_localizado():
    m = missao()
    m.observar('robot1', 'garrafa', 3.0, 1.0, 10)
    m.escolher_verificador('garrafa', 10)
    m.confirmacao_falhou('garrafa', 50, 'sem observação na chegada')
    assert m.objetos['garrafa'].estado == L.LOCALIZADO
    assert m.objetos['garrafa'].verificador is None


def test_passar_perto_cobre_o_ponto():
    m = missao()
    m.atualizar_pose('robot1', 1.8, 0.1, 0.0)
    assert m.pontos[0].visitado
    assert m.proxima_busca('robot1', 0).ponto != 0


def test_relogio_que_comeca_em_zero():
    m = missao()
    m.inicio = 0.0
    assert m.registrar(12.5, 'teste')['t'] == 12.5
    assert m.resumo(100.0)['restante'] == 500.0


def test_ponto_que_falha_duas_vezes_sai_da_busca():
    m = missao()
    t = m.proxima_busca('robot1', 0)
    assert not m.falhou_ponto(t)
    assert not m.pontos[t.ponto].visitado and m.pontos[t.ponto].reservado is None
    assert m.falhou_ponto(t)
    assert m.pontos[t.ponto].visitado
    assert m.robos['robot1'].falhas == 0


def test_quem_falhou_ao_confirmar_nao_e_escolhido_de_novo():
    m = missao()
    m.observar('robot1', 'garrafa', 3.0, 1.0, 10)
    nome, _ = m.escolher_verificador('garrafa', 10)
    m.confirmacao_falhou('garrafa', 30, 'navegação', excluir=nome)
    outro, _ = m.escolher_verificador('garrafa', 31)
    assert outro not in (nome, 'robot1')
    assert m.eventos[-2]['evento'] == 'reavaliacao' and m.eventos[-2]['excluido'] == nome
