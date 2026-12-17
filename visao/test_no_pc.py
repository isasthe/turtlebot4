"""Teste de bancada do visao/no_pc.py e do visao/comum.py, sem câmera nem robô."""
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

pytest.importorskip('rclpy')
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from visao import no_pc  # noqa: E402
from visao.comum import QUADROS_SEGUIDOS, Visao  # noqa: E402


def transform(z=0.0, rot=(0.0, 0.0, 0.0, 1.0)):
    return SimpleNamespace(translation=SimpleNamespace(x=0.0, y=0.0, z=z),
                           rotation=SimpleNamespace(x=rot[0], y=rot[1], z=rot[2], w=rot[3]))


CAMERA = transform(0.24, (-0.5, 0.5, -0.5, 0.5))   # óptico olhando para a frente, a 0,24 m do chão
NA_ORIGEM = transform()


def test_k_na_escala_da_previa_de_250():
    K = no_pc.k_na_escala(313, 250)
    assert K[0][0] == pytest.approx(894 * 250 / 640) and K[1][2] == pytest.approx(322 * 250 / 640)
    assert no_pc.k_na_escala(270, 640)[1][2] == pytest.approx(322 - 43)


def test_k_na_escala_da_previa_16_9_escala_pela_altura():
    # 17/12: a prévia chegou em 640x360 e a escala pela largura punha o horizonte na linha 313 de 360.
    K = no_pc.k_na_escala(313, 640, 360)
    s = 360 / 640
    assert K[0][0] == pytest.approx(894 * s) and K[1][2] == pytest.approx(322 * s)
    assert K[0][2] == pytest.approx(320 + (321 - 320) * s)
    for nova, antes in zip(no_pc.k_na_escala(313, 250, 250), no_pc.k_na_escala(313, 250)):   # quadrada: igual
        assert nova == pytest.approx(antes)


def test_cubo_da_rodada_de_17_12_em_640x360_tem_posicao():
    # Caixa da linha 45 de logs/visao-pc-20261217-151140.log (robot2, horizonte 270): era "sem posição no chão".
    v = Visao('robot2', no_pc.k_na_escala(270, 640, 360), lambda t: None)
    hsv = np.zeros((360, 640, 3), np.uint8)
    lista, _ = v.quadro([('rubiks_cube', 0.87, (203.0, 173.0, 223.0, 192.0))], hsv, 640, 360, CAMERA, NA_ORIGEM, {})
    assert lista and lista[0].get('x') is not None


def test_horizontes_do_texto():
    assert no_pc.horizontes_do_texto('robot2=270  robot3=300') == {'robot2': 270, 'robot3': 300}
    assert no_pc.horizontes_do_texto('') == {}


def test_caixas_do_yolo():
    r = SimpleNamespace(names={0: 'bottle', 1: 'teddy bear'},
                        boxes=SimpleNamespace(cls=[1.0], conf=[0.8], xyxy=[[10.0, 20.0, 30.0, 40.0]]))
    assert no_pc.caixas_do_yolo(r) == [('teddy bear', 0.8, (10.0, 20.0, 30.0, 40.0))]


def test_urso_na_previa_de_250_vira_observacao_com_posicao():
    linhas = []
    v = Visao('robot1', no_pc.k_na_escala(313, 250), linhas.append)
    hsv = np.zeros((250, 250, 3), np.uint8)
    hsv[..., 2] = 120                        # cinza: nenhuma cor da tabela domina
    caixa = [('teddy bear', 0.9, (110.0, 120.0, 140.0, 160.0))]       # base na linha 160: abaixo do horizonte (122)
    for _ in range(QUADROS_SEGUIDOS):
        lista, publicar = v.quadro(caixa, hsv, 250, 250, CAMERA, NA_ORIGEM, {})
    assert len(publicar) == 1
    msg = publicar[0][2]
    assert msg['robo'] == 'robot1' and msg['objeto'] == 'urso' and 0.5 < msg['x'] < 2.5 and msg['cor'] is None
    assert any('OBSERVAÇÃO publicada' in linha for linha in linhas)


def test_primeiro_quadro_de_uma_candidata_vira_pista():
    # C6, 16/12: o cubo apareceu num quadro só; a pista faz o coordenador virar o robô para ele.
    v = Visao('robot1', no_pc.k_na_escala(313, 250), lambda t: None)
    hsv = np.zeros((250, 250, 3), np.uint8)
    hsv[..., 2] = 120
    caixa = [('teddy bear', 0.9, (110.0, 120.0, 140.0, 160.0))]
    pistas = [[m.get('pista', False) for _, _, m in v.quadro(caixa, hsv, 250, 250, CAMERA, NA_ORIGEM, {})[1]]
              for _ in range(QUADROS_SEGUIDOS)]
    assert pistas[0] == [True] and pistas[-1] == [False] and all(p == [] for p in pistas[1:-1])


def test_skateboard_sem_cor_pedida_vale_como_garrafa_so_com_confianca_alta():
    # D13, 16/12: a garrafa de tinta gasta saiu como skateboard 0,76 e era recusada sem cor pedida.
    from visao.comum import SKATEBOARD_SEM_COR
    hsv = np.zeros((250, 250, 3), np.uint8)
    hsv[..., 2] = 120
    for confianca, vale in ((0.76, True), (SKATEBOARD_SEM_COR - 0.01, False)):
        linhas = []
        v = Visao('robot1', no_pc.k_na_escala(313, 250), linhas.append)
        caixa = [('skateboard', confianca, (110.0, 120.0, 140.0, 160.0))]
        for _ in range(QUADROS_SEGUIDOS):
            _, publicar = v.quadro(caixa, hsv, 250, 250, CAMERA, NA_ORIGEM, {})
        assert [m['objeto'] for _, _, m in publicar] == (['garrafa'] if vale else [])
        assert vale or any('sem cor pedida: skateboard abaixo' in t for t in linhas)


def test_quadro_sem_tf_nao_conta():
    v = Visao('robot1', no_pc.k_na_escala(313, 250), lambda t: None)
    hsv = np.zeros((250, 250, 3), np.uint8)
    caixa = [('teddy bear', 0.9, (110.0, 120.0, 140.0, 160.0))]
    for _ in range(QUADROS_SEGUIDOS + 1):
        _, publicar = v.quadro(caixa, hsv, 250, 250, CAMERA, None, {})
        assert publicar == []
