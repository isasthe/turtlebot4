"""Detector por cor com imagens sintéticas montadas com as cores medidas na simulação."""

import cv2
import numpy as np
import pytest

from missao.detectores import DetectorCor, DetectorNenhum, TRANSPARENTE, cor_do_objeto, cores_no_pedido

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


# --- YOLOE (classe) e YOLOE + HSV na máscara, com um modelo falso: sem PyTorch nem pesos ---------------

from missao.detectores import DETECTORES, DetectorSoYoloe, DetectorYoloe, fracao_da_cor  # noqa: E402

REAIS = {'mochila': 'mochila vermelha', 'caixa': 'caixa de papelão marrom',
         'extintor': 'extintor de incêndio vermelho', 'cone': 'cone laranja de sinalização'}
CLASSES = {'mochila': 'backpack', 'caixa': 'cardboard box', 'extintor': 'fire extinguisher', 'cone': 'traffic cone'}
MARROM = (15, 120, 170)              # papelão: laranja escuro e pouco saturado (provisório, ver CORES)


class ModeloFalso:
    """Devolve as detecções dadas, como o ModeloYoloe: (classe, confiança, caixa, máscara bool)."""

    def __init__(self, *achados):
        self.achados = achados

    def __call__(self, imagem):
        saida = []
        for classe, conf, (x, y, w, h) in self.achados:
            mascara = np.zeros(imagem.shape[:2], bool)
            mascara[y:y + h, x:x + w] = True
            saida.append((classe, conf, (x, y, x + w - 1, y + h - 1), mascara))
        return saida


def yoloe(imagem, *achados, cor=True, **params):
    classe = DetectorYoloe if cor else DetectorSoYoloe
    detector = classe(REAIS, classes=CLASSES, modelo=ModeloFalso(*achados), **params)
    return {d.objeto: d for d in detector.detectar(imagem)}


def test_fracao_da_cor_conta_so_os_pixels_da_mascara():
    imagem = cv2.cvtColor(cena([(VERMELHO, (100, 100, 10, 20))]), cv2.COLOR_RGB2HSV)
    mascara = np.zeros((240, 320), bool)
    mascara[100:120, 100:120] = True                                   # metade vermelha, metade chão
    assert fracao_da_cor(imagem, mascara, 'vermelh') == pytest.approx(0.5)
    assert fracao_da_cor(imagem, np.zeros((240, 320), bool), 'vermelh') == 0.0


def test_yoloe_hsv_aceita_mochila_vermelha_e_descarta_a_azul():
    imagem = cena([(VERMELHO, (60, 100, 30, 40)), (AZUL, (200, 100, 30, 40))])
    d = yoloe(imagem, ('backpack', 0.8, (60, 100, 30, 40)), ('backpack', 0.9, (200, 100, 30, 40)))
    assert list(d) == ['mochila']
    assert d['mochila'].caixa == (60, 100, 89, 139) and d['mochila'].fracao_cor == 1.0
    assert d['mochila'].confianca == pytest.approx(0.8) and d['mochila'].mascara is not None


def test_so_yoloe_nao_confere_a_cor_e_fica_com_a_mais_confiante():
    imagem = cena([(VERMELHO, (60, 100, 30, 40)), (AZUL, (200, 100, 30, 40))])
    d = yoloe(imagem, ('backpack', 0.8, (60, 100, 30, 40)), ('backpack', 0.9, (200, 100, 30, 40)), cor=False)
    assert list(d) == ['mochila'] and d['mochila'].caixa[0] == 200     # a azul: o erro que o modo mostra
    assert d['mochila'].fracao_cor == 0.0                               # registrada, mas sem filtrar


def test_classe_fora_do_pedido_e_ignorada_mesmo_com_a_cor_certa():
    # Hidrante vermelho: o YOLOE só procura as classes do catálogo; se vier outra classe, não vira alvo.
    assert yoloe(cena([(VERMELHO, (60, 100, 30, 40))]), ('fire hydrant', 0.9, (60, 100, 30, 40))) == {}


def test_caixa_marrom_e_cone_laranja_nao_se_confundem():
    imagem = cena([(MARROM, (40, 100, 40, 30)), (R_LARANJA, (200, 100, 20, 40))])
    d = yoloe(imagem, ('cardboard box', 0.7, (40, 100, 40, 30)), ('traffic cone', 0.7, (200, 100, 20, 40)))
    assert set(d) == {'caixa', 'cone'}
    assert yoloe(cena([(R_LARANJA, (40, 100, 40, 30))]), ('cardboard box', 0.7, (40, 100, 40, 30))) == {}
    assert yoloe(cena([(MARROM, (40, 100, 20, 40))]), ('traffic cone', 0.7, (40, 100, 20, 40))) == {}


def test_cor_parcial_reduz_a_confianca_e_abaixo_da_minima_descarta():
    meio = cena([(VERMELHO, (60, 100, 30, 16))])                        # 40% da máscara (30x40) vermelha
    d = yoloe(meio, ('backpack', 0.8, (60, 100, 30, 40)))
    assert d['mochila'].fracao_cor == pytest.approx(0.4)
    assert d['mochila'].confianca == pytest.approx(0.8 * 0.4 / 0.6, abs=0.01)
    assert yoloe(meio, ('backpack', 0.8, (60, 100, 30, 40)), fracao_cor_minima=0.5) == {}


def test_yoloe_descarta_so_a_lateral_e_respeita_os_alvos():
    imagem = cena([(VERMELHO, (0, 100, 30, 40)), (MARROM, (150, 100, 40, 30))])
    achados = (('backpack', 0.9, (0, 100, 30, 40)), ('cardboard box', 0.9, (150, 100, 40, 30)))
    assert list(yoloe(imagem, *achados)) == ['caixa']
    assert 'mochila' in yoloe(imagem, *achados, descartar_borda=False)
    topo = cena([(VERMELHO, (100, 0, 30, 60))])                        # hidrante a 1 m passa do topo
    assert 'mochila' in yoloe(topo, ('backpack', 0.9, (100, 0, 30, 60)))
    detector = DetectorYoloe(REAIS, classes=CLASSES, modelo=ModeloFalso(*achados), descartar_borda=False)
    assert [d.objeto for d in detector.detectar(imagem, alvos={'mochila'})] == ['mochila']


def test_yoloe_sem_classes_avisa_e_os_modos_estao_registrados():
    with pytest.raises(ValueError):
        DetectorYoloe(REAIS, classes={}, modelo=ModeloFalso())
    assert {'hsv', 'cor', 'yoloe', 'yoloe_hsv', 'nenhum'} <= set(DETECTORES)
    assert DETECTORES['hsv'] is DetectorCor


def test_cores_medidas_na_oakd_roxo_preto_e_rosa():
    assert cor_do_objeto('garrafa lilás') == 'lilas' and cor_do_objeto('garrafa roxa') == 'rox'
    assert cor_do_objeto('garrafa preta com tampa rosa') == 'pret' and cor_do_objeto('urso rosa') == 'rosa'
    # medianas (H, S, V) das três garrafas nas fotos do robot3: cada cor só pega a sua
    medidas = {'lilas': (141, 94, 162), 'pret': (30, 13, 37), 'vermelh': (177, 193, 152)}
    for dona, hsv in medidas.items():
        pixel = np.array([[hsv]], np.uint8)
        for cor in ('lilas', 'pret', 'vermelh', 'rosa'):
            assert fracao_da_cor(pixel, np.ones((1, 1)), cor) == (1.0 if cor == dona else 0.0), (dona, cor)


CATALOGO_PEDIDO = {'garrafa': 'garrafa de água, garrafinha, bottle', 'bola': 'bola de vôlei, bola de futebol, ball',
            'cubo': 'cubo mágico, cube', 'urso': 'urso de pelúcia, ursinho, teddy'}


def test_cada_objeto_fica_com_a_primeira_cor_depois_dele():
    assert cores_no_pedido('Encontre o urso marrom e a garrafa azul', CATALOGO_PEDIDO) == {'urso': 'marrom', 'garrafa': 'azul'}
    assert cores_no_pedido('A garrafinha é vermelha, o cubo está na sala', CATALOGO_PEDIDO) == {'garrafa': 'vermelh', 'cubo': None}
    assert cores_no_pedido('Procurem a garrafa lilás.', CATALOGO_PEDIDO) == {'garrafa': 'lilas'}
    assert cores_no_pedido('ache a garrafa e o ursinho ciano', CATALOGO_PEDIDO) == {'garrafa': None, 'urso': 'cian'}
    assert cores_no_pedido('ache o urso marrom', CATALOGO_PEDIDO) == {'urso': 'marrom'}   # a garrafa não foi citada


def test_pares_objeto_cor_sem_separador():
    assert cores_no_pedido('bola azul urso vermelho', CATALOGO_PEDIDO) == {'bola': 'azul', 'urso': 'vermelh'}
    assert cores_no_pedido('garrafa azul, bola vermelha e urso marrom', CATALOGO_PEDIDO) == {
        'garrafa': 'azul', 'bola': 'vermelh', 'urso': 'marrom'}
    assert cores_no_pedido('garrafa azul e cubo vermelho', CATALOGO_PEDIDO) == {'garrafa': 'azul', 'cubo': 'vermelh'}
    assert cores_no_pedido('garrafa azul com tampa preta', CATALOGO_PEDIDO) == {'garrafa': 'azul'}   # a primeira cor
    assert cores_no_pedido('a bola azul. o urso', CATALOGO_PEDIDO) == {'bola': 'azul', 'urso': None}   # o ponto corta


def test_garrafa_transparente_e_sem_cor_e_nao_herda_a_cor_do_pedido_anterior():
    assert cores_no_pedido('Procurem a garrafa transparente.', CATALOGO_PEDIDO) == {'garrafa': TRANSPARENTE}
    assert cores_no_pedido('ache a garrafa incolor e o cubo azul', CATALOGO_PEDIDO)['garrafa'] == TRANSPARENTE
    assert cores_no_pedido('ache o cubo azul e a garrafa transparente', CATALOGO_PEDIDO)['garrafa'] == TRANSPARENTE
    assert cores_no_pedido('ache a garrafa vermelha', CATALOGO_PEDIDO)['garrafa'] == 'vermelh'
    assert cor_do_objeto('garrafa transparente com tampa azul') == TRANSPARENTE
