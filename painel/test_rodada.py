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
    assert Rodada('c', ['robot1'], []).visao == 'robo'          # o padrão do missao/rodada.sh
    assert Rodada('c', ['robot1'], ['--sem-visao']).visao is None


def test_visao_no_robo_so_com_o_passo_ok_de_cada_robo():
    ponte = types.SimpleNamespace(robos=['robot1', 'robot2'], robos_aprovados=None, painel=types.SimpleNamespace(
        vivo={'ambiente': [{'item': 'visao: robot1', 'ok': True}, {'item': 'visao: robot2', 'ok': False}]}))
    assert not PonteRos.visao_no_robo_pronta(ponte)
    ponte.robos_aprovados = ['robot1']
    assert PonteRos.visao_no_robo_pronta(ponte)
    ponte.painel.vivo = {'ambiente': [{'item': 'visao', 'ok': True}]}   # --visao pc: um passo só, sem robô
    assert not PonteRos.visao_no_robo_pronta(ponte)
