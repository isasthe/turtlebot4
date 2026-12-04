"""Geometria da percepção pela câmera (sem ROS, sem câmera)."""

from math import sqrt

import numpy as np
import pytest

from missao.percepcao_camera import (ponto_na_camera, ponto_no_mapa, profundidade_da_caixa,
                                     profundidade_em_metros, topicos_tf, transformar)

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


def test_mesma_distancia_em_32fc1_e_16uc1_da_a_mesma_posicao():
    metros = np.full((100, 100), 1.5, dtype=np.float32)               # simulação: float, em metros
    milimetros = np.full((100, 100), 1500, dtype=np.uint16)           # OAK-D real: inteiro, em mm
    caixa = (20, 20, 80, 80)
    z_sim = profundidade_da_caixa(profundidade_em_metros(metros, '32FC1'), caixa, escala=1.0)
    z_real = profundidade_da_caixa(profundidade_em_metros(milimetros, '16UC1'), caixa, escala=1.0)
    assert z_sim == pytest.approx(z_real, abs=1e-3)
    assert ponto_na_camera(150, 100, z_sim, K) == pytest.approx(ponto_na_camera(150, 100, z_real, K), abs=1e-3)


def test_profundidade_ignora_sem_retorno_e_rejeita_codificacao_desconhecida():
    prof = np.full((100, 100), np.inf, dtype=np.float32)              # a simulação marca inf sem retorno
    prof[40:60, 40:60] = 2.0
    prof[45, 45] = np.nan
    metros = profundidade_em_metros(prof, '32FC1')
    assert profundidade_da_caixa(metros, (20, 20, 80, 80), escala=1.0) == pytest.approx(2.0)
    assert profundidade_da_caixa(profundidade_em_metros(np.zeros((10, 10), np.uint16), '16UC1'),
                                 (0, 0, 9, 9), escala=1.0) is None
    with pytest.raises(ValueError):
        profundidade_em_metros(prof, 'rgb8')


def test_tf_vem_do_namespace_do_proprio_robo():
    assert topicos_tf('robot2') == ('/robot2/tf', '/robot2/tf_static')


def test_caixa_na_imagem_vira_posicao_no_mapa_com_profundidade_de_outra_resolucao():
    # RGB 250x250 (K acima); profundidade em 125x125, metade da resolução. Objeto a 2 m,
    # no centro da imagem; câmera em (1, 2, 0.3) olhando para +x do mapa.
    prof = np.full((125, 125), np.nan, dtype=np.float32)
    prof[50:75, 55:70] = 2.0
    q = (-0.5, 0.5, -0.5, 0.5)
    (x, y, _), z = ponto_no_mapa((105, 100, 145, 150), prof, (250, 250), K, (1.0, 2.0, 0.3), q)
    assert z == pytest.approx(2.0)
    assert (x, y) == pytest.approx((3.0, 2.0), abs=0.05)
    assert ponto_no_mapa((10, 10, 30, 40), prof, (250, 250), K, (1.0, 2.0, 0.3), q) is None


def test_profundidade_da_mascara_ignora_a_borda_e_o_fundo():
    from missao.percepcao_camera import profundidade_da_mascara
    prof = np.full((100, 100), 5.0, dtype=np.float32)               # fundo a 5 m
    prof[30:70, 30:70] = 2.0                                         # objeto a 2 m
    mascara = np.zeros((100, 100), bool)
    mascara[29:71, 29:71] = True                                     # 1 px a mais: borda pega o fundo
    assert profundidade_da_mascara(prof, mascara) == pytest.approx(2.0)
    meia = np.full((50, 50), 2.0, dtype=np.float32)                  # profundidade na metade da resolução
    assert profundidade_da_mascara(meia, mascara) == pytest.approx(2.0)
    assert profundidade_da_mascara(np.full((100, 100), np.nan, np.float32), mascara) is None


def test_com_mascara_a_posicao_vem_do_centroide_e_nao_do_centro_da_caixa():
    # Objeto em L: a caixa vai de 105 a 145, mas a massa do objeto fica à esquerda (centróide ~115).
    prof = np.full((250, 250), 2.0, dtype=np.float32)
    mascara = np.zeros((250, 250), bool)
    mascara[100:150, 105:125] = True
    mascara[140:150, 125:146] = True
    q = (-0.5, 0.5, -0.5, 0.5)
    (_, y_caixa, _), _ = ponto_no_mapa((105, 100, 145, 149), prof, (250, 250), K, (1.0, 2.0, 0.3), q)
    (_, y_masc, _), z = ponto_no_mapa((105, 100, 145, 149), prof, (250, 250), K, (1.0, 2.0, 0.3), q, mascara)
    assert z == pytest.approx(2.0)
    assert y_masc > y_caixa                                          # mais à esquerda da câmera = +y no mapa


def test_tf_atrasado_ancora_no_odom():
    """Com o map → odom atrasado (CPU cheia, 03/12), a busca exata falha e a ancorada no odom serve."""
    from missao.percepcao_camera import transformacao_no_mapa

    class Buffer:
        def lookup_transform(self, alvo, quadro, instante):
            raise RuntimeError('Lookup would require extrapolation into the future')

        def lookup_transform_full(self, alvo, t_alvo, quadro, instante, fixo):
            assert (alvo, quadro, fixo) == ('map', 'camera', 'odom')
            return 'ancorada'

    assert transformacao_no_mapa(Buffer(), 'camera', 0) == 'ancorada'
