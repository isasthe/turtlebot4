"""Decisão do vigia (sem ROS)."""

from missao.vigia import CHECAGENS, SILENCIO, precisa_agir

TEMPO = {'velocidade': 0.22, 'fator_caminho': 1.1, 'acoplar': 20, 'margem': 30}


def test_coordenador_vivo_ou_missao_parada_nao_age():
    assert precisa_agir(100.0, None, 500.0, 'buscando', 5.0, TEMPO) is None          # não começou
    assert precisa_agir(100.0, 99.0, 500.0, 'buscando', 5.0, TEMPO) is None          # estado recente
    assert precisa_agir(100.0, 50.0, 500.0, 'acoplado', 5.0, TEMPO) is None          # já na doca


def test_silencio_do_coordenador_faz_o_vigia_assumir_so_na_segunda_checagem():
    assert CHECAGENS == 2
    assert precisa_agir(100.0, 100.0 - SILENCIO - 1, 500.0, 'buscando', 5.0, TEMPO) is None   # 1ª checagem
    motivo = precisa_agir(100.0, 100.0 - 2 * SILENCIO - 1, 500.0, 'buscando', 5.0, TEMPO)
    assert motivo.startswith('coordenador sem responder')


def test_prazo_encostando_tem_prioridade():
    motivo = precisa_agir(100.0, 80.0, 60.0, 'buscando', 8.0, TEMPO)
    assert motivo.startswith('prazo')
