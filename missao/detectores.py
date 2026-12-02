"""Detectores de objetos por imagem para a percepção pela câmera (sem ROS).

Interface comum: `detectar(imagem_rgb, alvos) -> [Deteccao]`, uma detecção por objeto do catálogo.
O detector `cor` procura a cor dita na descrição do catálogo ("garrafa amarela com tampa preta"
→ amarelo) por segmentação HSV, e descarta o que não tem o tamanho e a proporção de um objeto.
Serve aos alvos de cor lisa da simulação; objetos reais e atributos compostos pedem outro modelo.
"""

import re
import unicodedata
from dataclasses import dataclass

import cv2
import numpy as np


@dataclass
class Deteccao:
    objeto: str              # id do catálogo
    caixa: tuple             # (u_min, v_min, u_max, v_max) em pixels da imagem RGB
    confianca: float


class DetectorNenhum:
    """Não detecta nada. Para validar tópicos, TF e o fluxo até o coordenador."""

    def __init__(self, catalogo=None, **_):
        pass

    def detectar(self, imagem_rgb, alvos=None):
        return []


# Faixas HSV do OpenCV (H de 0 a 179; S e V de 0 a 255), por radical da cor em português.
# Calibradas em quadros do Gazebo (01/12/2026, logs/visao-quadros): a renderização escurece e
# desloca o matiz em relação à cor do YAML. Medido no miolo dos cilindros (H, S, V):
#   amarelo 28, 255, 100-130 | laranja 22, 255, 100-130 | vermelho 0, 163, 151-170
#   azul 108, 166, 155-174 | verde 68, 164, 84 | parede do maze 109, 255, 42 (por isso V >= 90 no azul)
# O branco NÃO é detectável por HSV aqui: a caneca branca renderiza em V 159-178, mais escura que
# o chão (V 198) e o teto (V 218), ambos sem saturação. A faixa abaixo só pega branco vivo (V >= 230).
CORES = {
    'vermelh': [((0, 100, 60), (7, 255, 255)), ((172, 100, 60), (179, 255, 255))],
    'laranja': [((8, 150, 50), (24, 255, 255))],
    'amarel': [((25, 150, 50), (36, 255, 255))],
    'verde': [((40, 80, 50), (85, 255, 255))],
    'azul': [((100, 100, 90), (130, 255, 255))],
    'branc': [((0, 0, 230), (179, 30, 255))],
}
PADRAO = {'area_minima': 100, 'area_maxima': 0.25, 'proporcao': (1.3, 3.5), 'confianca_cheia': 400,
          'descartar_borda': True}


def cor_do_objeto(descricao):
    """Radical da primeira cor citada na descrição (a do corpo), ou None."""
    texto = unicodedata.normalize('NFKD', descricao.casefold())
    texto = ''.join(c for c in texto if not unicodedata.combining(c))
    achados = [(m.start(), radical) for radical in CORES for m in [re.search(rf'\b{radical}', texto)] if m]
    return min(achados)[1] if achados else None


class DetectorCor:
    """Segmentação HSV da cor de cada objeto, com filtro de área e de proporção (altura/largura).

    `params` (todos opcionais, em `percepcao.deteccao` do YAML): area_minima (px), area_maxima
    (fração da imagem), proporcao (mín, máx de altura/largura), confianca_cheia (área em px que
    dá a confiança máxima de tamanho) e descartar_borda (ignora o que toca a borda da imagem).

    O que toca a borda está cortado: a ponta de uma caixa amarela, visível na lateral do quadro, tem
    a largura de um cilindro e foi aceita como garrafa na rodada de 01/12 (posição 1,2 m errada).
    """

    def __init__(self, catalogo, **params):
        self.p = {**PADRAO, **params}
        self.cores = {obj: cor_do_objeto(desc) for obj, desc in catalogo.items()}
        self.cores = {obj: cor for obj, cor in self.cores.items() if cor}
        self.nucleo = np.ones((3, 3), np.uint8)

    def detectar(self, imagem_rgb, alvos=None):
        hsv = cv2.cvtColor(imagem_rgb, cv2.COLOR_RGB2HSV)
        altura, largura = hsv.shape[:2]
        area_max = self.p['area_maxima'] * altura * largura
        achadas = []
        for objeto, cor in self.cores.items():
            if alvos is not None and objeto not in alvos:
                continue
            mascara = np.zeros((altura, largura), np.uint8)
            for baixo, alto in CORES[cor]:
                mascara |= cv2.inRange(hsv, np.array(baixo, np.uint8), np.array(alto, np.uint8))
            mascara = cv2.morphologyEx(mascara, cv2.MORPH_OPEN, self.nucleo)
            n, _, estatisticas, _ = cv2.connectedComponentsWithStats(mascara, connectivity=8)
            melhor = None
            for i in range(1, n):
                x, y, w, h, area = estatisticas[i]
                if not self.p['area_minima'] <= area <= area_max:
                    continue
                if not self.p['proporcao'][0] <= h / w <= self.p['proporcao'][1]:
                    continue
                if self.p['descartar_borda'] and (x <= 0 or y <= 0 or x + w >= largura or y + h >= altura):
                    continue
                confianca = 0.5 * min(1.0, area / self.p['confianca_cheia']) + 0.5 * area / (w * h)
                if melhor is None or confianca > melhor.confianca:
                    melhor = Deteccao(objeto, (int(x), int(y), int(x + w - 1), int(y + h - 1)),
                                      round(float(confianca), 2))
            if melhor:
                achadas.append(melhor)
        return achadas


DETECTORES = {'nenhum': DetectorNenhum, 'cor': DetectorCor}
