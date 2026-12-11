"""Executor do coordenador com clientes de ação falsos (precisa do ROS no ambiente)."""

import pytest

coordenador = pytest.importorskip('missao.coordenador')


class Cliente:
    def __init__(self):
        self.enviadas, self.canceladas = 0, []

    def enviar(self, meta, ao_aceitar, ao_terminar):
        self.enviadas += 1
        return f'meta{self.enviadas}'

    def cancelar(self, goal_id):
        self.canceladas.append(goal_id)


def executor():
    ex = coordenador.Executor.__new__(coordenador.Executor)
    ex.nav, ex.undock, ex.dock = Cliente(), Cliente(), Cliente()
    ex.ordem, ex.ativa, ex.cancelar_pendente, ex.resultado = 0, None, None, None
    return ex


def test_navegar_cancela_o_undock_ainda_ativo():
    ex = executor()
    ex.desacoplar()
    ex.navegar(1.0, 2.0, 0.0)
    assert ex.undock.canceladas == ['meta1'] and ex.ativa == (ex.nav, 'meta1')


def test_meta_nova_no_nav2_substitui_sem_cancelar():
    ex = executor()
    ex.navegar(1.0, 2.0, 0.0)
    ex.navegar(3.0, 4.0, 0.0)
    assert ex.nav.canceladas == []
