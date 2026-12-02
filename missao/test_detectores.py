"""Detector por cor com imagens sintéticas montadas com as cores medidas na simulação."""

import cv2
import numpy as np
import pytest

from missao.detectores import DetectorCor, DetectorNenhum, cor_do_objeto

CATALOGO = {'garrafa': 'garrafa amarela com tampa preta', 'caixa': 'caixa vermelha de papelão',
            'mochila': 'mochila azul', 'cone': 'cone laranja de sinalização', 'bola': 'bola verde',
            'caneca': 'caneca branca', 'chave': 'chave sem cor'}
CHAO, PAREDE = (0, 0, 196), (100, 255, 44)           # HSV medidos no quadro da simulação
AMARELO, VERMELHO, AZUL, LARANJA = (25, 255, 255), (0, 226, 216), (112, 227, 229), (15, 255, 255)
# Como o Gazebo renderiza os cilindros (medido no miolo, logs/visao-quadros): mais escuros e com o matiz deslocado.
R_AMARELO, R_LARANJA, R_VERMELHO = (28, 255, 100), (22, 255, 100), (0, 163, 151)
R_AZUL, R_VERDE, R_BRANCO = (108, 166, 155), (68, 164, 84), (0, 0, 176)
BRANCO = (0, 0, 242)


def cena(blocos=(), fundo=CHAO, parede=None):
    """Imagem RGB de 320x240: chão cinza, e retângulos HSV [(h, s, v), (x, y, largura, altura)]."""
    hsv = np.zeros((240, 320, 3), np.uint8)
    hsv[:] = fundo
    if parede:
        hsv[60:150, :] = parede
    for cor, (x, y, w, h) in blocos:
        hsv[y:y + h, x:x + w] = cor
    return cv2.cvtColor(hsv, cv2.COLOR_HSV2RGB)


def deteccoes(imagem, **params):
    return {d.objeto: d for d in DetectorCor(CATALOGO, **params).detectar(imagem)}


def test_cor_do_objeto_usa_a_primeira_cor_da_descricao():
    assert cor_do_objeto('garrafa amarela com tampa preta') == 'amarel'
    assert cor_do_objeto('Caixa VERMELHA de papelão') == 'vermelh'
    assert cor_do_objeto('cone laranja de sinalização') == 'laranja'
    assert cor_do_objeto('caneca branca') == 'branc'
    assert cor_do_objeto('chave sem cor') is None


def test_cilindro_amarelo_e_detectado_so_como_garrafa():
    d = deteccoes(cena([(AMARELO, (150, 120, 18, 34))]))
    assert list(d) == ['garrafa']
    assert d['garrafa'].caixa == (150, 120, 167, 153) and d['garrafa'].confianca >= 0.5


def test_cada_cor_do_catalogo_acha_o_seu_objeto():
    imagem = cena([(AMARELO, (20, 120, 18, 34)), (VERMELHO, (80, 120, 18, 34)), (AZUL, (140, 120, 18, 34)),
                   (LARANJA, (200, 120, 18, 34)), ((65, 219, 178), (260, 120, 18, 34))])
    assert set(deteccoes(imagem)) == {'garrafa', 'caixa', 'mochila', 'cone', 'bola'}


def test_vermelho_nas_duas_pontas_do_matiz():
    for h in (0, 3, 175, 179):
        assert 'caixa' in deteccoes(cena([((h, 226, 216), (100, 100, 18, 34))]))


def test_parede_azul_escura_nao_vira_mochila_mas_o_azul_claro_sim():
    assert 'mochila' not in deteccoes(cena(parede=PAREDE))
    assert 'mochila' in deteccoes(cena([(AZUL, (150, 100, 18, 34))], parede=PAREDE))


def test_chao_e_teto_nao_viram_caneca_mas_o_branco_vivo_sim():
    assert deteccoes(cena()) == {}
    assert 'caneca' in deteccoes(cena([(BRANCO, (150, 100, 18, 34))]))


def test_distrator_de_mesma_cor_e_outra_forma_e_descartado():
    caixa_amarela = cena([(AMARELO, (150, 120, 40, 34))])             # altura/largura = 0,85
    assert deteccoes(caixa_amarela) == {}
    cilindro = cena([(AMARELO, (150, 120, 18, 34))])                  # altura/largura = 1,9
    assert 'garrafa' in deteccoes(cilindro)


def test_ruido_pequeno_e_objeto_gigante_sao_descartados():
    assert deteccoes(cena([(AMARELO, (100, 100, 3, 3))])) == {}
    assert deteccoes(cena([(AMARELO, (0, 0, 120, 230))])) == {}       # mais de 25% da imagem


def test_so_o_maior_candidato_de_cada_objeto():
    d = DetectorCor(CATALOGO).detectar(cena([(AMARELO, (20, 120, 14, 28)), (AMARELO, (200, 100, 20, 40))]))
    assert len(d) == 1 and d[0].caixa[0] == 200


def test_alvos_restringe_e_nenhum_nao_detecta():
    imagem = cena([(AMARELO, (20, 120, 18, 34)), (AZUL, (140, 120, 18, 34))])
    assert [d.objeto for d in DetectorCor(CATALOGO).detectar(imagem, alvos={'mochila'})] == ['mochila']
    assert DetectorNenhum().detectar(imagem) == []


def test_parametros_do_yaml_substituem_os_padroes():
    pequeno = cena([(AMARELO, (150, 120, 8, 14))])                    # 112 px: passa com area_minima 100
    assert 'garrafa' in deteccoes(pequeno)
    assert deteccoes(pequeno, area_minima=200) == {}
    assert deteccoes(cena([(AMARELO, (150, 120, 40, 34))]), proporcao=(0.5, 3.5))['garrafa'].confianca > 0.5


def test_cores_como_o_gazebo_renderiza_cada_uma_acha_so_o_seu_objeto():
    # O laranja renderizado (H=22) fica a 6 do amarelo (H=28): antes virava garrafa.
    esperado = {'garrafa': R_AMARELO, 'cone': R_LARANJA, 'caixa': R_VERMELHO, 'mochila': R_AZUL, 'bola': R_VERDE}
    for objeto, cor in esperado.items():
        assert list(deteccoes(cena([(cor, (150, 100, 18, 34)), ], parede=PAREDE))) == [objeto], objeto


def test_caneca_branca_renderizada_nao_e_detectavel_por_hsv():
    # Documenta o limite: V=176, mais escuro que o chão (198). Se um dia passar a detectar, o teste avisa.
    assert 'caneca' not in deteccoes(cena([(R_BRANCO, (150, 100, 18, 34))]))


def test_objeto_cortado_pela_borda_da_imagem_e_descartado():
    # Rodada de 01/12: a ponta de uma caixa amarela na lateral do quadro (13 x 18 px, h/w = 1,4)
    # virou "garrafa" e a posição saiu 1,2 m errada.
    assert deteccoes(cena([(AMARELO, (0, 114, 13, 18))])) == {}
    assert deteccoes(cena([(AMARELO, (307, 105, 13, 40))])) == {}      # lado direito
    assert deteccoes(cena([(AMARELO, (150, 0, 18, 34))])) == {}        # topo
    assert 'garrafa' in deteccoes(cena([(AMARELO, (1, 114, 18, 34))]))  # inteiro, a 1 px da borda
    assert 'garrafa' in deteccoes(cena([(AMARELO, (0, 114, 13, 18))]), descartar_borda=False)
