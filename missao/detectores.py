"""Detectores de objetos por imagem para a percepção pela câmera (sem ROS).

Interface comum: `detectar(imagem_rgb, alvos) -> [Deteccao]`, uma detecção por objeto do catálogo.
Três modos, para testar cada peça separada (`percepcao.detector` no YAML ou `--detector`):
  hsv (ou cor)  procura a cor dita na descrição do catálogo ("garrafa amarela com tampa preta" →
                amarelo) por segmentação HSV e filtra tamanho e proporção. Objetos simples de cor
                lisa (as primitivas do maze-primitivas.yaml).
  yoloe         só a classe: YOLOE com a classe de cada objeto como texto ("backpack"). Não confere
                a cor; uma mochila azul vira "mochila vermelha".
  yoloe_hsv     classe pelo YOLOE e cor por HSV só nos pixels da máscara do objeto.
"""

import re
import unicodedata
from dataclasses import dataclass

import cv2
import numpy as np

from missao.llm import nucleos


@dataclass
class Deteccao:
    objeto: str              # id do catálogo
    caixa: tuple             # (u_min, v_min, u_max, v_max) em pixels da imagem RGB
    confianca: float
    mascara: object = None   # bool, do tamanho da imagem RGB (só o YOLOE), ou None
    fracao_cor: object = None  # fração da máscara na cor do catálogo (só o YOLOE), ou None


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
    # V a partir de 25: os modelos do Fuel renderizam vermelho escuro (02/12, nas máscaras do YOLOE:
    # hidrante V 37-69, extintor V 9-37, mochila V 45-62). Chão, paredes e sombras não têm S nem H vermelhos.
    'vermelh': [((0, 100, 25), (7, 255, 255)), ((172, 100, 25), (179, 255, 255))],
    'laranja': [((8, 150, 50), (24, 255, 255))],
    'amarel': [((25, 150, 50), (36, 255, 255))],
    'verde': [((40, 80, 50), (85, 255, 255))],
    'azul': [((100, 100, 90), (130, 255, 255))],
    'branc': [((0, 0, 230), (179, 30, 255))],
    # Marrom: laranja escuro e menos saturado. A caixa de papelão do Fuel mede H 19, S 157, V 69-78 na máscara
    # (02/12): fração 0,95. Não entra na faixa do laranja renderizado das primitivas (S 255) nem do chão (S 0).
    'marrom': [((5, 60, 40), (22, 200, 200))],
    # Roxo e preto medidos na OAK-D do robot3 (07/12, 5-95% dos pixels): garrafa lilás H 137-144, S 83-101,
    # V 154-166; garrafa preta V 25-46, com matiz sem sentido (por isso o preto vale só pelo brilho baixo).
    'rox': [((131, 50, 50), (155, 255, 255))],
    'lilas': [((131, 50, 50), (155, 255, 255))],
    'pret': [((0, 0, 0), (179, 255, 55))],
    # Bege medido na OAK-D (09/12), garrafa térmica com adesivos, dos robots 1 e 3: H 14, S 42-46, V 183-190 (mediana).
    # Pega 70% da garrafa e no máximo 2% de chão, parede, vermelha, preta e transparente. Uma garrafa só: refazer com outra.
    'beg': [((8, 20, 120), (28, 90, 255))],
    # Rosa NÃO calibrado (sem objeto rosa nas fotos): matiz entre o roxo e o vermelho, mais o vermelho claro.
    # Ciano NÃO calibrado: preenche a lacuna entre o verde (até 85) e o azul (desde 100).
    'cian': [((86, 80, 60), (99, 255, 255))],
    'rosa': [((156, 50, 80), (171, 255, 255)), ((172, 40, 150), (179, 99, 255))],
}
# "Sem cor" (garrafa transparente): não é faixa HSV, então fica fora de CORES. Vale pelo formato, e a caixa não pode
# ser dominada por nenhuma cor da tabela (visao/no_camera.py). Sem isso, a cor de um pedido anterior continuava valendo.
TRANSPARENTE = 'transparent'
PADRAO = {'area_minima': 100, 'area_maxima': 0.25, 'proporcao': (1.3, 3.5), 'confianca_cheia': 400,
          'descartar_borda': True}


PADROES_COR = {**{radical: radical for radical in CORES}, TRANSPARENTE: r'transparent|incolor'}


def _sem_acento(texto):
    return ''.join(c for c in unicodedata.normalize('NFKD', texto.casefold()) if not unicodedata.combining(c))


def cor_do_objeto(descricao):
    """Radical da primeira cor citada na descrição (a do corpo; `TRANSPARENTE` para \"sem cor\"), ou None."""
    texto = _sem_acento(descricao)
    achados = [(m.start(), nome) for nome, padrao in PADROES_COR.items() for m in [re.search(rf'\b(?:{padrao})', texto)] if m]
    return min(achados)[1] if achados else None


def cores_no_pedido(texto, catalogo):
    """{objeto: cor ou None} dos objetos do catálogo citados no pedido. A cor de um objeto é a primeira
    cor depois dele e antes do próximo objeto citado (na mesma frase), com ou sem vírgula: "bola azul
    urso vermelho". Objeto citado sem cor dá None; objeto não citado fica fora."""
    resultado = {}
    for frase in re.split(r'[.;!?]', _sem_acento(texto)):
        objetos = sorted((m.start(), objeto) for objeto, descricao in catalogo.items()
                         for m in re.finditer(rf"\b({'|'.join(re.escape(n) for n in nucleos(descricao))})s?\b", frase))
        cores = sorted((m.start(), nome) for nome, padrao in PADROES_COR.items()
                       for m in re.finditer(rf'\b(?:{padrao})', frase))
        for i, (inicio, objeto) in enumerate(objetos):
            fim = objetos[i + 1][0] if i + 1 < len(objetos) else len(frase)
            cor = next((nome for posicao, nome in cores if inicio < posicao < fim), None)
            # 18/12: "garrafa preta e garrafa amarela" (dois do mesmo tipo): com cores diferentes, nenhuma filtra.
            antes = resultado.get(objeto)
            resultado[objeto] = None if antes and cor and antes != cor else (cor or antes)
    return resultado


def mascara_da_cor(hsv, cor):
    """Máscara uint8 (0/255) dos pixels na faixa HSV da cor."""
    mascara = np.zeros(hsv.shape[:2], np.uint8)
    for baixo, alto in CORES[cor]:
        mascara |= cv2.inRange(hsv, np.array(baixo, np.uint8), np.array(alto, np.uint8))
    return mascara


# Nome da cor para o operador, por radical (o objeto não diz o gênero: vai no masculino, "garrafa: vermelho").
NOME_COR = {'vermelh': 'vermelho', 'amarel': 'amarelo', 'branc': 'branco', 'rox': 'roxo', 'pret': 'preto',
            'beg': 'bege', 'cian': 'ciano', TRANSPARENTE: 'transparente'}


def cor_dominante(hsv, mascara_objeto, minimo=0.3):
    """Radical da cor com maior fração dentro da máscara, se passar de `minimo` (o FRACAO_MINIMA da visão); senão None.
    'lilas' fica de fora por repetir a faixa do roxo."""
    fracoes = {cor: fracao_da_cor(hsv, mascara_objeto, cor) for cor in CORES if cor != 'lilas'}
    cor = max(fracoes, key=fracoes.get)
    return cor if fracoes[cor] >= minimo else None


def fracao_da_cor(hsv, mascara_objeto, cor):
    """Fração dos pixels da máscara do objeto que caem na faixa da cor (0 sem pixels)."""
    dentro = np.asarray(mascara_objeto, bool)
    total = int(dentro.sum())
    if total == 0:
        return 0.0
    return float((mascara_da_cor(hsv, cor)[dentro] > 0).sum()) / total


def toca_a_lateral(caixa, largura):
    """Cortado na esquerda ou na direita. Corte em cima ou embaixo não importa ao YOLOE: a posição no chão
    vem da coluna da máscara e da profundidade, e um hidrante a 1 m sempre passa do topo da imagem."""
    return caixa[0] <= 0 or caixa[2] >= largura - 1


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
            mascara = cv2.morphologyEx(mascara_da_cor(hsv, cor), cv2.MORPH_OPEN, self.nucleo)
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


class ModeloYoloe:
    """YOLOE da Ultralytics com vocabulário fixado por texto. Chamado com a imagem RGB, devolve
    [(classe, confiança, caixa, máscara bool do tamanho da imagem)].

    Os pesos e o codificador de texto (mobileclip_blt.ts) ficam em `.cache/visao/pesos`, baixados na
    primeira vez. A Ultralytics baixa ambos com o nome puro na pasta atual, por isso a carga roda de
    dentro dela. Só é importado aqui: os outros modos não dependem do PyTorch.
    """

    def __init__(self, pesos, nomes, imgsz=320, conf=0.25, dispositivo='cpu', threads=None):
        import os
        from pathlib import Path

        import torch
        from ultralytics import YOLOE
        if threads:
            # O padrão do PyTorch (16 threads nesta máquina) ocupa ~14 núcleos por quadro e briga com o
            # Gazebo e a LLM: medido em 02/12, 253 ms por quadro com 16 threads e 209 ms com 4.
            torch.set_num_threads(int(threads))
        pasta = Path(__file__).resolve().parent.parent / '.cache' / 'visao' / 'pesos'
        pasta.mkdir(parents=True, exist_ok=True)
        antes = os.getcwd()
        os.chdir(pasta)
        try:
            self.modelo = YOLOE(str(pesos))
            self.modelo.set_classes(list(nomes))      # calcula os embeddings de texto das classes
        finally:
            os.chdir(antes)
        self.nomes, self.imgsz, self.conf, self.dispositivo = list(nomes), imgsz, conf, dispositivo

    def __call__(self, imagem_rgb):
        bgr = np.ascontiguousarray(imagem_rgb[:, :, ::-1])
        r = self.modelo.predict(bgr, imgsz=self.imgsz, conf=self.conf, device=self.dispositivo,
                                retina_masks=True, verbose=False)[0]
        if r.boxes is None or len(r.boxes) == 0 or r.masks is None:
            return []
        classes = r.boxes.cls.int().tolist()
        confs = r.boxes.conf.tolist()
        caixas = r.boxes.xyxy.round().int().tolist()
        mascaras = r.masks.data.cpu().numpy() > 0.5
        return [(self.nomes[c], float(p), tuple(b), m) for c, p, b, m in zip(classes, confs, caixas, mascaras)]


class DetectorYoloe:
    """Classe pelo YOLOE e, com `verificar_cor`, cor por HSV dentro da máscara do objeto.

    `classes` (id do catálogo → classe em inglês, `percepcao.yoloe.classes`) diz o que procurar; um
    objeto do catálogo sem classe fica fora. Com a cor, cada máscara vai para o objeto daquela classe
    com mais pixels na sua cor, se a fração passar de `fracao_cor_minima`; a confiança é a do YOLOE
    vezes min(1, fração / fracao_cor_cheia). Sem a cor, vale a classe e a confiança do YOLOE.
    `modelo`: qualquer chamável como o `ModeloYoloe` (os testes passam um falso).
    """

    def __init__(self, catalogo, classes=None, pesos='yoloe-11s-seg.pt', imgsz=320, conf_classe=0.25,
                 fracao_cor_minima=0.3, fracao_cor_cheia=0.6, descartar_borda=True, verificar_cor=True,
                 dispositivo='cpu', threads=None, modelo=None, **_):
        self.classe = {obj: str(c) for obj, c in (classes or {}).items() if obj in catalogo}
        if not self.classe:
            raise ValueError('YOLOE sem classes: preencha percepcao.yoloe.classes (id do catálogo → classe)')
        self.cor = {obj: cor_do_objeto(catalogo[obj]) for obj in self.classe}
        self.minima, self.cheia = float(fracao_cor_minima), float(fracao_cor_cheia)
        self.descartar_borda, self.verificar_cor = descartar_borda, verificar_cor
        nomes = sorted(set(self.classe.values()))
        self.modelo = modelo or ModeloYoloe(pesos, nomes, imgsz, conf_classe, dispositivo, threads)

    def detectar(self, imagem_rgb, alvos=None):
        hsv = cv2.cvtColor(imagem_rgb, cv2.COLOR_RGB2HSV)
        largura = hsv.shape[1]
        melhores = {}
        for classe, conf, caixa, mascara in self.modelo(imagem_rgb):
            if self.descartar_borda and toca_a_lateral(caixa, largura):
                continue
            candidatos = []
            for obj, c in self.classe.items():
                if c != classe or (alvos is not None and obj not in alvos):
                    continue
                cor = self.cor[obj]
                fracao = round(fracao_da_cor(hsv, mascara, cor), 2) if cor else None
                if not self.verificar_cor:
                    confianca = conf
                elif cor is None:            # nada a conferir: vale a classe
                    confianca = conf
                elif fracao < self.minima:
                    continue
                else:
                    confianca = conf * min(1.0, fracao / self.cheia)
                candidatos.append((fracao or 0.0, Deteccao(obj, tuple(int(v) for v in caixa),
                                                           round(float(confianca), 2), mascara, fracao)))
            if self.verificar_cor and candidatos:
                candidatos = [max(candidatos, key=lambda c: c[0])]   # a máscara é de um objeto só
            for _, d in candidatos:
                if d.objeto not in melhores or d.confianca > melhores[d.objeto].confianca:
                    melhores[d.objeto] = d
        return list(melhores.values())


class DetectorSoYoloe(DetectorYoloe):
    def __init__(self, catalogo, **params):
        super().__init__(catalogo, **{**params, 'verificar_cor': False})


DETECTORES = {'nenhum': DetectorNenhum, 'cor': DetectorCor, 'hsv': DetectorCor,
              'yoloe': DetectorSoYoloe, 'yoloe_hsv': DetectorYoloe}
