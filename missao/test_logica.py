"""Testes da lógica da missão. Rode no container: python3 -m pytest -q missao"""

from types import SimpleNamespace

import pytest

from missao.config import Robo
from missao import logica as L


def missao(limite=600, pontos=None, corredor=None):
    cfg = SimpleNamespace(
        corredor=corredor or {},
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


def test_prazo_barra_o_ponto_que_nao_cabe_e_manda_voltar():
    # 09/12: os três nas docas até o limite. Ida de 10 m e volta de 10,6 m a 0,2 m/s passam de 120 s.
    m = missao(limite=120)
    m.pontos = [L.Ponto(0, 'A1', 10.0, 0.0, 0.0)]
    assert m.proxima_busca('robot1', 0) is None
    assert not m.precisa_voltar('robot1', 0) and m.precisa_voltar('robot1', 80)


def test_corredor_mais_perto_da_porta_sai_primeiro_e_vai_ao_fundo():
    # Porta abaixo de robot1; corredor é y < -1. Um robô no corredor: o de doca mais perto da porta.
    pontos = [(2.0, -3.0, 0.0), (8.0, -3.0, 0.0), (2.0, 3.0, 0.0), (3.0, 5.0, 0.0)]
    m = missao(pontos=pontos, corredor={'porta': [0.0, -1.0], 'y_max': -1.0, 'robos': 1})
    m.estrategia = 'corredor'
    assert m.ordem_saida() == ['robot1', 'robot2', 'robot3']
    t1 = m.proxima_busca('robot1', 0)
    assert (t1.x, t1.y) == (8.0, -3.0)                # o ponto do corredor mais longe da porta
    t3 = m.proxima_busca('robot3', 0)
    assert t3.y > -1.0                                # fora do corredor: fica na sala
    m.proxima_busca('robot2', 0)                      # o outro ponto da sala
    t3b = m.proxima_busca('robot3', 0)
    assert (t3b.x, t3b.y) == (2.0, -3.0)              # sala esgotada: ajuda no corredor


def test_confirmacao_exige_outro_robo_e_tolerancia():
    m = missao()
    assert m.observar('robot1', 'garrafa', 3.0, 1.0, 10)['evento'] == 'localizado'
    assert m.observar('robot1', 'garrafa', 3.0, 1.0, 11) is None          # mesmo robô
    assert m.observar('robot2', 'garrafa', 4.0, 1.0, 12)['evento'] == 'divergente'
    assert m.objetos['garrafa'].estado == L.LOCALIZADO
    assert m.observar('robot2', 'garrafa', 3.2, 1.1, 13)['evento'] == 'concluido'
    assert m.objetos['garrafa'].estado == L.CONCLUIDO
    assert m.observar('robot3', 'garrafa', 3.0, 1.0, 14) is None          # já concluído


def test_tolerancia_do_par_cresce_com_a_distancia_dos_relatos():
    m = missao()
    m.tolerancia = 1.5                                   # teto de produção
    assert m.tolerancia_do_par(1.5, 1.5) == pytest.approx(0.49, abs=0.01)
    assert m.tolerancia_do_par(3.5, 3.5) == pytest.approx(0.89, abs=0.01)
    assert m.observar('robot1', 'garrafa', 3.0, 1.0, 10, 1.5)['evento'] == 'localizado'
    ev = m.observar('robot2', 'garrafa', 3.6, 1.0, 11, 1.5)           # 0,6 m: perto demais para dois relatos de 1,5 m
    assert ev['evento'] == 'divergente' and ev['tolerancia'] == pytest.approx(0.49, abs=0.01)
    m.objetos['garrafa'].relato['distancia'] = 3.5
    ev = m.observar('robot2', 'garrafa', 3.6, 1.0, 12, 3.5)           # os mesmos 0,6 m, relatos de 3,5 m
    assert ev['evento'] == 'concluido' and ev['tolerancia'] == pytest.approx(0.89, abs=0.01)


def test_tolerancia_do_par_tem_teto():
    m = missao()
    m.tolerancia = 1.5
    assert m.tolerancia_do_par(50.0, 50.0) == 1.5
    m.observar('robot1', 'garrafa', 3.0, 1.0, 10, 50.0)
    assert m.observar('robot2', 'garrafa', 4.6, 1.0, 11, 50.0)['evento'] == 'divergente'    # 1,6 m > teto
    assert m.observar('robot2', 'garrafa', 4.4, 1.0, 12, 50.0)['evento'] == 'concluido'     # 1,4 m


def test_relato_sem_distancia_usa_o_alcance_e_o_teto_antigo():
    m = missao()                                         # teto 0,5, alcance 2,0: min(0,56, 0,5)
    assert m.tolerancia_do_par(None, None) == 0.5


def test_avistamento_so_muda_de_lugar_alem_de_0_5_m_mesmo_com_teto_maior():
    m = missao()
    m.tolerancia = 1.5
    del m.objetos['caixa']                               # no catálogo, fora do pedido
    assert m.observar('robot1', 'caixa', 1.0, 1.0, 5)['evento'] == 'avistado'
    assert m.observar('robot2', 'caixa', 1.3, 1.0, 6) is None                 # 0,3 m: mesmo lugar
    assert m.observar('robot2', 'caixa', 2.0, 1.0, 7)['evento'] == 'avistado'  # 0,7 m do último guardado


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


def test_ponto_que_falhou_fica_para_depois_e_desistido_nao_conta_como_visto():
    m = missao()
    t = m.proxima_busca('robot1', 0)
    m.falhou_ponto(t)
    outros = [m.proxima_busca('robot1', 0) for _ in range(3)]      # os outros três pontos vêm antes
    assert t.ponto not in [o.ponto for o in outros]
    for o in outros:
        m.liberar_ponto(o, True)
    de_novo = m.proxima_busca('robot2', 0)                         # sem outro livre, volta o adiado
    assert de_novo.ponto == t.ponto
    assert m.falhou_ponto(de_novo)
    assert m.resumo(10.0)['cobertura'] == 0.75 and m.resumo(10.0)['desistidos'] == 1


def test_quem_falhou_ao_confirmar_nao_e_escolhido_de_novo():
    m = missao()
    m.observar('robot1', 'garrafa', 3.0, 1.0, 10)
    nome, _ = m.escolher_verificador('garrafa', 10)
    m.confirmacao_falhou('garrafa', 30, 'navegação', excluir=nome)
    outro, _ = m.escolher_verificador('garrafa', 31)
    assert outro not in (nome, 'robot1')
    assert m.eventos[-2]['evento'] == 'reavaliacao' and m.eventos[-2]['excluido'] == nome


# ---------- relato falso: dois verificadores sem detecção (P8) ----------

def relatar(m, robo='robot1', x=5.0, y=5.0):
    m.observar(robo, 'garrafa', x, y, 1.0)
    return m.objetos['garrafa']


def falhar_verificacao(m, verificador, agora):
    """O verificador chega ao ponto, não vê o objeto e a espera expira (ciclo._passo)."""
    alvo = m.objetos['garrafa']
    alvo.estado = L.EM_CONFIRMACAO
    m.confirmacao_falhou('garrafa', agora, 'sem observação no ponto', excluir=verificador)
    return m.sem_deteccao('garrafa', verificador, agora)


def test_dois_verificadores_diferentes_sem_detectar_retiram_o_relato():
    m = missao()
    alvo = relatar(m)
    assert falhar_verificacao(m, 'robot2', 10.0) is False and alvo.estado == L.LOCALIZADO
    assert falhar_verificacao(m, 'robot3', 20.0) is True
    assert alvo.estado == L.NAO_ENCONTRADO and alvo.relato is None and not alvo.falharam
    evento = m.eventos[-1]
    assert evento['evento'] == 'retratado' and evento['robos'] == ['robot2', 'robot3']
    assert evento['relato'] == ['robot1', 5.0, 5.0]


def test_o_mesmo_verificador_duas_vezes_nao_retira():
    m = missao()
    alvo = relatar(m)
    assert falhar_verificacao(m, 'robot2', 10.0) is False
    assert falhar_verificacao(m, 'robot2', 20.0) is False
    assert alvo.estado == L.LOCALIZADO and alvo.relato is not None


def test_depois_de_retratar_uma_nova_observacao_localiza_de_novo():
    m = missao()
    relatar(m)
    falhar_verificacao(m, 'robot2', 10.0)
    falhar_verificacao(m, 'robot3', 20.0)
    evento = m.observar('robot3', 'garrafa', 9.0, 1.0, 30.0)
    assert evento['evento'] == 'localizado' and m.objetos['garrafa'].relato['robo'] == 'robot3'
    assert not m.objetos['garrafa'].sem_deteccao                    # a contagem recomeça


def test_confirmacao_interrompida_por_ordem_nao_conta_como_sem_deteccao():
    m = missao()
    alvo = relatar(m)
    alvo.estado = L.EM_CONFIRMACAO
    m.devolver_confirmacao('garrafa', 10.0, 'ordem do operador')
    assert alvo.estado == L.LOCALIZADO and not alvo.sem_deteccao and not alvo.falharam


def test_sem_confirmacao_so_no_ensaio_de_um_robo():
    m = missao()
    assert m.sem_confirmacao is False                    # o desafio continua exigindo outro robô
    m.sem_confirmacao = True                             # ensaio 1.5 (ensaio.sem_confirmacao)
    ev = m.observar('robot1', 'garrafa', 3.0, 1.0, 10)
    assert ev['evento'] == 'concluido' and ev['sem_confirmacao'] and m.objetos['garrafa'].estado == L.CONCLUIDO
    assert m.observar('robot1', 'garrafa', 3.0, 1.0, 11) is None
    assert m.observar('robot1', 'urso', 1.0, 1.0, 12) is None        # fora do catálogo do teste
    assert m.pendentes() and m.objetos['caixa'].estado == L.NAO_ENCONTRADO


def test_nova_volta_nos_pontos_so_no_ensaio_e_com_objeto_pendente():
    def visitar_todos(m):
        for p in m.pontos:
            p.visitado = True
    m = missao()
    m.repetir_pontos = False
    visitar_todos(m)
    assert m.proxima_busca('robot1', 10) is None                       # nova volta desligada: nada a fazer
    m.repetir_pontos = True
    m.pontos[3].desistido = True                                       # falhou duas vezes: fica fora
    t = m.proxima_busca('robot1', 10)
    assert t is not None and t.ponto != 3 and m.eventos[-1] == {'t': 10, 'evento': 'nova_volta', 'pontos': 3}
    m = missao()
    m.repetir_pontos = True
    for o in m.objetos.values():
        o.estado = L.CONCLUIDO
    visitar_todos(m)
    assert m.proxima_busca('robot1', 10) is None                       # nada pendente: não recomeça
    m = missao(limite=60)
    m.repetir_pontos = True
    visitar_todos(m)
    assert m.proxima_na_area('robot1', 50) is None                     # recomeça, mas o prazo não cabe


def test_verificador_que_falhou_tres_vezes_sai_da_confirmacao():
    m = missao()
    m.observar('robot2', 'garrafa', 5.0, 5.0, 1.0)
    alvo = m.objetos['garrafa']
    for robo in ('robot1', 'robot3'):
        for i in range(L.MAX_FALHAS_CONFIRMAR - 1):
            alvo.estado = L.EM_CONFIRMACAO
            m.confirmacao_falhou('garrafa', 10.0 + i, 'sem observação no ponto', excluir=robo)
    assert m.candidatos_confirmacao('garrafa') == ['robot1', 'robot3']   # ainda podem tentar
    for robo in ('robot1', 'robot3'):
        alvo.estado = L.EM_CONFIRMACAO
        m.confirmacao_falhou('garrafa', 20.0, 'sem observação no ponto', excluir=robo)
    assert m.candidatos_confirmacao('garrafa') == []
    assert m.escolher_verificador('garrafa', 30.0) is None


def test_confirmacao_fica_no_setor_do_objeto_mesmo_sem_visada():
    # 18/12: garrafa no corredor, encostada na parede da sala; a visada falhava para todos os pontos e o recuo de
    # 1 m mandou o robot3 para dentro da sala, do outro lado da parede.
    m = missao(pontos=[(1.0, 1.4, 0.0), (1.0, 0.0, 0.0)])
    m.setores = [{'nome': 'sala', 'y': [1.0, None]}, {'nome': 'corredor', 'y': [None, 1.0]}]
    m.pontos[0].area, m.pontos[1].area = 'sala', 'corredor'
    m.visibilidade = lambda a, b: False
    m.robos['robot3'].pose = (1.0, 3.0, 0.0)          # na sala, mais perto do ponto da sala
    x, y, _ = m.pose_para_ver(1.0, 0.9, 'robot3')
    assert (x, y) == (1.0, 0.0)
    m.setores = []                                     # sem setores: o comportamento antigo (recuo de 1 m)
    x, y, _ = m.pose_para_ver(1.0, 0.9, 'robot3')
    assert (x, y) == pytest.approx((1.0, 1.9))


def test_duas_garrafas_cada_observacao_vai_a_sua():
    # 18/12: "duas garrafas" viram garrafa e garrafa_2; a visão só diz "garrafa".
    m = missao()
    m.objetos = {'garrafa': L.Objeto('garrafa', 'g'), 'garrafa_2': L.Objeto('garrafa_2', 'g')}
    assert L.base('garrafa_2') == 'garrafa' and L.base('garrafa') == 'garrafa'
    m.observar('robot1', m.instancia('garrafa', 1.0, 1.0), 1.0, 1.0, 10)
    assert m.instancia('garrafa', 1.6, 1.0) == 'garrafa'          # a mesma, vista de outro ângulo
    assert m.instancia('garrafa', 5.0, 5.0) == 'garrafa_2'        # longe: a que falta achar
    m.observar('robot2', m.instancia('garrafa', 5.0, 5.0), 5.0, 5.0, 11)
    assert m.objetos['garrafa'].estado == L.LOCALIZADO and m.objetos['garrafa_2'].estado == L.LOCALIZADO
    assert m.instancia('garrafa', 5.3, 5.0) == 'garrafa_2'        # confirma a segunda, não a primeira
    m2 = missao()
    assert m2.instancia('garrafa', 9.0, 9.0) == 'garrafa'          # um só: nada muda
