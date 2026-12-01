"""Geometria da percepção pela câmera (sem ROS, sem câmera)."""

from math import sqrt

import numpy as np
import pytest

from missao.percepcao_camera import profundidade_da_caixa, ponto_na_camera, transformar

K = [[200.0, 0.0, 125.0], [0.0, 200.0, 125.0], [0.0, 0.0, 1.0]]


def test_pixel_central_fica_no_eixo_optico():
    assert ponto_na_camera(125, 125, 2.0, K) == pytest.approx((0.0, 0.0, 2.0))


def test_pixel_a_direita_tem_x_positivo():
    x, y, z = ponto_na_camera(225, 125, 2.0, K)      # 100 px à direita, fx = 200
    assert (x, y, z) == pytest.approx((1.0, 0.0, 2.0))


def test_profundidade_ignora_zeros_e_usa_o_miolo():
    prof = np.zeros((100, 100), dtype=np.uint16)
    prof[40:60, 40:60] = 1500                         # 1,5 m no miolo
    prof[20:25, 20:25] = 9000                         # borda da caixa, fora do miolo
    assert profundidade_da_caixa(prof, (20, 20, 80, 80)) == pytest.approx(1.5)
    assert profundidade_da_caixa(np.zeros((10, 10)), (0, 0, 9, 9)) is None


def test_transformacao_do_frame_optico_para_o_mapa():
    # Câmera em (1, 2, 0.3) no mapa, olhando para +x do mapa. Frame óptico: z à frente,
    # x à direita, y para baixo. Quatérnio do óptico para o mapa: (-0.5, 0.5, -0.5, 0.5).
    q = (-0.5, 0.5, -0.5, 0.5)
    x, y, z = transformar((0.0, 0.0, 2.0), (1.0, 2.0, 0.3), q)   # 2 m à frente
    assert (x, y, z) == pytest.approx((3.0, 2.0, 0.3))
    x, y, _ = transformar((1.0, 0.0, 2.0), (1.0, 2.0, 0.3), q)   # 1 m à direita da câmera
    assert (x, y) == pytest.approx((3.0, 1.0))
    assert sqrt(sum(c * c for c in q)) == pytest.approx(1.0)
