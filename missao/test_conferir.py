"""QD3: bateria baixa reprova (com o motivo); bateria ausente ou NaN não reprova."""
import math
from types import SimpleNamespace

from missao.conferir import Conferencia, bateria_baixa


def test_limite_de_30_por_cento():
    assert bateria_baixa(0.18)
    assert bateria_baixa(0.2999)
    assert not bateria_baixa(0.30)
    assert not bateria_baixa(1.0)


def test_sem_bateria_nao_reprova():
    assert not bateria_baixa(None)


class NoFalso:
    def create_subscription(self, *_a, **_k):
        pass


def conferencia_com_tudo(robo='robot3'):
    conf = Conferencia(NoFalso(), [robo])
    conf.visto[robo] |= {'odom', 'dock_status', 'TF_do_corpo'}
    return conf


def test_reprova_com_o_motivo():
    conf = conferencia_com_tudo()
    conf._bateria('robot3', SimpleNamespace(percentage=0.18))
    assert conf.reprovas('robot3') == ['bateria_18%']
    assert conf.faltando('robot3') == []   # o laço de espera não fica preso por bateria baixa


def test_nan_conta_como_nao_chegou():
    conf = conferencia_com_tudo()
    conf._bateria('robot3', SimpleNamespace(percentage=math.nan))
    assert conf.bateria['robot3'] is None
    assert conf.reprovas('robot3') == []
