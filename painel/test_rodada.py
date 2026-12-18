"""PA8: a visão escolhida no painel vai à rodada seguinte; `robo` só com o passo visao ✅."""
import sys
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ponte_ros import PonteRos  # noqa: E402
from rodada import Rodada  # noqa: E402


def test_visao_sai_das_opcoes_fixas_e_tem_padrao():
    r = Rodada('missao/config/lab.yaml', ['robot1'], ['--sem-llm', '--visao', 'pc'])
    assert r.visao == 'pc' and '--visao' not in r.comando and '--sem-llm' in r.comando
    assert Rodada('c', ['robot1'], []).visao == 'pc'            # o padrão do missao/rodada.sh
    assert Rodada('c', ['robot1'], ['--sem-visao']).visao is None


def test_visao_no_robo_so_com_o_passo_ok_de_cada_robo():
    ponte = types.SimpleNamespace(robos=['robot1', 'robot2'], robos_aprovados=None, painel=types.SimpleNamespace(
        vivo={'ambiente': [{'item': 'visao: robot1', 'ok': True}, {'item': 'visao: robot2', 'ok': False}]}))
    assert not PonteRos.visao_no_robo_pronta(ponte)
    ponte.robos_aprovados = ['robot1']
    assert PonteRos.visao_no_robo_pronta(ponte)
    ponte.painel.vivo = {'ambiente': [{'item': 'visao', 'ok': True}]}   # --visao pc: um passo só, sem robô
    assert not PonteRos.visao_no_robo_pronta(ponte)


def test_parar_encerra_a_rodada_e_sem_rodada_recusa():
    # 17/12: "parem todos" o prazo desfazia em 0,2 s; o botão Parar agora encerra a rodada.
    fechadas = []
    rodada = types.SimpleNamespace(rodando=lambda: True, fechar=lambda: fechadas.append(1))
    ponte = types.SimpleNamespace(rodada=rodada)
    assert PonteRos.comandos(ponte, 'parar', {})['ok'] and fechadas == [1]
    rodada.rodando = lambda: False
    assert not PonteRos.comandos(ponte, 'parar', {})['ok'] and fechadas == [1]
    ponte.rodada = None
    assert not PonteRos.comandos(ponte, 'parar', {})['ok']


def test_desligar_fecha_a_rodada_e_encerra_o_container(monkeypatch):
    import ponte_ros
    chamados, fechadas = [], []
    monkeypatch.setattr(ponte_ros.subprocess, 'run', lambda cmd: chamados.append(cmd))
    monkeypatch.setattr(ponte_ros.threading, 'Timer', lambda t, f: types.SimpleNamespace(start=f))
    ponte = types.SimpleNamespace(rodada=types.SimpleNamespace(rodando=lambda: True, fechar=lambda: fechadas.append(1)))
    assert PonteRos.comandos(ponte, 'desligar', {})['ok'] and fechadas == [1]
    assert chamados == [['pkill', '-TERM', '-f', '^sleep infinity$']]
