"""Regras da visão comuns ao robô (no_camera.py: caixas da rede dentro da OAK-D) e ao PC (no_pc.py: YOLO no PC).

Recebe as caixas de um quadro e devolve o que vai a `visao/deteccoes` e o que vira observação em /missao/observacao:
limiar por classe, cor pedida (HSV), posição no chão e no mapa, alcance, largura do cubo, borda e quadros seguidos.
Sem ROS: as transformações chegam prontas (geometry_msgs/Transform ou None).
"""

import time
from math import hypot

import numpy as np

from missao.detectores import CORES, TRANSPARENTE, cor_do_objeto, cor_dominante, fracao_da_cor
from missao.percepcao_camera import (caixa_na_profundidade, ponto_na_camera, ponto_no_chao, profundidade_da_caixa,
                                     transformar)

FRACAO_MINIMA = 0.3  # o mesmo limiar de cor usado em missao/
# Confiança mínima por classe, medida na OAK-D (visao/visao.md). A câmera já corta em 0,10
# (confidence_threshold do .json), o menor valor daqui.
# 17/12: uma lixeira azul saiu como bottle 0.39 (logs/quadros-20261217-184937); garrafas reais deram 0,89 a 0,96.
LIMIARES = {'rubiks_cube': 0.10, 'bottle': 0.50, 'skateboard': 0.30}
LIMIAR_PADRAO = 0.25  # classes ainda não medidas
# D13 (16/12, decisão do operador): sem cor pedida, `skateboard` vale como garrafa a partir de 0,50. A garrafa de tinta
# gasta saiu como `skateboard` 0,76 e 0,53 e era recusada. Sem garrafa na cena, `skateboard` >= 0,50 só apareceu em 2 de
# 446 quadros (09/12, modelo na câmera a 640 px). ⚠️ A REVISAR: não medido na prévia de 250 px (visão no PC).
SKATEBOARD_SEM_COR = 0.50
# Classe do modelo -> id no catálogo da missão. Só os objetos da prova saem daqui.
NOMES = {'bottle': 'garrafa', 'skateboard': 'garrafa', 'sports ball': 'bola', 'rubiks_cube': 'cubo', 'teddy bear': 'urso'}
# `skateboard` é o que o modelo diz das garrafas térmicas preta, bege e vermelha (09/12): só vale com a cor pedida conferida.
# Filtro de borda: caixa que encosta na borda da imagem não vira observação. EM ANÁLISE, desligado por padrão
# (-p borda:=0); ligue com -p borda:=3. A favor: em 10/12 o piso tátil (cubo 0,75) e um móvel branco (cubo
# 0,13) do robot2 estavam no canto. Contra: um objeto real visto só de lado, no canto da imagem, deixa de
# contar. O fundo da imagem não muda nada: base cortada embaixo já fica sem posição (ponto_no_chao).
# Ligado, só na rodada de 10/12 22:31, que não teve nenhuma observação (causa não provada). O registro
# abaixo diz quantas caixas reais e falsas encostam na borda antes de decidir.
BORDA_PADRAO = 0     # px
# Registro: uma linha por objeto e motivo a cada REGISTRO_S, no log do nó.
REGISTRO_S = 2.0
# Largura física máxima (m) de cada objeto, estimada pela caixa e pela distância no chão. Mede-se: cubo 0,05 a 0,06 m (robot1 e
# robot2, 11/12); o piso tátil amarelo e vermelho que o modelo chamou de cubo 0,75 deu 0,12 a 0,14 m. `largura_cubo` 0 desliga.
LARGURA_CUBO = 0.10
# 18/12: a base de cinco pontas de uma cadeira saiu como `skateboard` 0,68 a 0,86 (garrafa, D13) com 0,54 a 0,73 m de
# largura, nos dois robôs, e foi confirmada. A garrafa real mediu 0,08 a 0,10 m em pé; 0,30 deixa passar a deitada.
LARGURA_GARRAFA = 0.30
QUADROS_SEGUIDOS = 3  # antes de avisar o coordenador. Sugestão ainda não testada no robô


class Visao:
    """Regras de um robô: guarda a contagem de quadros seguidos e o último registro por motivo."""

    def __init__(self, robo, K, log, cor_fixa=None, alcance=2.5, borda=BORDA_PADRAO, largura_cubo=LARGURA_CUBO):
        self.robo, self.K, self.log = robo, K, log
        self.cor_fixa, self.alcance, self.borda, self.largura_cubo = cor_fixa, alcance, borda, largura_cubo
        self.contagem = {}     # objeto -> quadros seguidos em que apareceu
        self.registrado = {}   # (objeto, motivo) -> instante da última linha no log

    def registrar(self, item, objeto, motivo):
        """Toda detecção de objeto da prova vai ao log com o destino, para saber por que não virou observação."""
        agora = time.monotonic()
        if agora - self.registrado.get((objeto, motivo), 0.0) < REGISTRO_S:
            return
        self.registrado[(objeto, motivo)] = agora
        d = 'sem distância'
        if item.get('x') is not None:
            d = f"{hypot(item['x'], item['y']):.2f} m ({item.get('fonte')})"
        larg = f" larg {item['largura']:.2f} m" if item.get('largura') is not None else ''
        self.log(f"{objeto} ({item['classe']} {item['confianca']:.2f}) caixa {item['caixa']} {d} "
                 f"mapa ({item.get('x_mapa')}, {item.get('y_mapa')}){larg}: {motivo}")

    def quadro(self, caixas, hsv, largura, altura, pose, no_mapa, cores, profundidade=None):
        """Um quadro. `caixas`: [(classe, confianca, (u0, v0, u1, v1))] em pixels da imagem de `largura` × `altura`;
        `pose`: base_footprint → câmera; `no_mapa`: map → base_footprint no instante do quadro; `cores`: objeto → cor
        pedida (/missao/estado); `profundidade`: imagem alinhada, em metros e já corrigida (0 = sem leitura), ou None.
        A posição vem da profundidade no miolo da caixa; sem leitura, do chão (horizonte).
        Devolve (itens para visao/deteccoes, [(objeto, item, mensagem da observação)]);
        no 1º quadro de uma candidata a mensagem é uma pista (`"pista": true`)."""
        lista, melhores = [], {}
        for classe, confianca, (u0, v0, u1, v1) in caixas:
            if classe not in NOMES:
                continue
            u0, v0, u1, v1 = (int(max(0, c)) for c in (u0, v0, u1, v1))
            item = {'classe': classe, 'confianca': round(float(confianca), 2),
                    'caixa': [u0, v0, u1, v1], 'x': None, 'y': None, 'x_mapa': None, 'y_mapa': None}
            limiar = LIMIARES.get(classe, LIMIAR_PADRAO)
            if confianca < limiar:
                self.registrar(item, NOMES[classe], f'confiança abaixo de {limiar}')
                continue
            if pose:
                tr, q = pose.translation, pose.rotation
                chao, z = None, None
                if profundidade is not None:   # 18/12: com trena, calibrada por robô, erro <= 3,5 cm a 1,5–2,5 m
                    z = profundidade_da_caixa(profundidade, caixa_na_profundidade(
                        (u0, v0, u1, v1), largura, altura, profundidade.shape), escala=1.0)
                if z:
                    ponto = ponto_na_camera((u0 + u1) / 2, (v0 + v1) / 2, z, self.K)
                    chao = transformar(ponto, (tr.x, tr.y, tr.z), (q.x, q.y, q.z, q.w))[:2]
                    item['fonte'] = 'profundidade'
                else:
                    chao = ponto_no_chao((u0, v0, u1, v1), (tr.x, tr.y, tr.z), (q.x, q.y, q.z, q.w), self.K,
                                         altura_imagem=altura)
                    item['fonte'] = 'chão'
                if chao:
                    item.update(x=round(float(chao[0]), 2), y=round(float(chao[1]), 2))
                if chao and no_mapa:
                    tr, q = no_mapa.translation, no_mapa.rotation
                    x, y, _ = transformar((*chao, 0.0), (tr.x, tr.y, tr.z), (q.x, q.y, q.z, q.w))
                    item.update(x_mapa=round(float(x), 2), y_mapa=round(float(y), 2))
            objeto = NOMES[classe]
            cor = cor_do_objeto(cores.get(objeto) or '') or (self.cor_fixa if objeto == 'garrafa' else None)
            if cor == TRANSPARENTE and objeto == 'garrafa':
                # Sem cor: vale o formato (só `bottle`) e nenhuma cor da tabela pode dominar a caixa (medido em 09/12:
                # transparente até 0,09 em cada cor; vermelha, preta e bege 0,53 a 0,75).
                caixa_hsv = hsv[v0:v1, u0:u1]
                fracao = max(fracao_da_cor(caixa_hsv, np.ones(caixa_hsv.shape[:2], bool), c) for c in CORES)
                item.update(cor=cor, fracao_cor=round(fracao, 2), confere=classe == 'bottle' and fracao < FRACAO_MINIMA)
            elif objeto == 'garrafa' and classe != 'bottle' and cor is None:
                if confianca < SKATEBOARD_SEM_COR:
                    item.update(confere=False, cor=f'sem cor pedida: {classe} abaixo de {SKATEBOARD_SEM_COR}')
            elif objeto != 'cubo' and (cor not in (None, TRANSPARENTE) or (objeto == 'garrafa' and classe != 'bottle')):
                dentro = np.zeros(hsv.shape[:2], bool)
                dentro[v0:v1, u0:u1] = True
                fracao = fracao_da_cor(hsv, dentro, cor) if cor else 0.0
                item.update(cor=cor, fracao_cor=round(fracao, 2), confere=fracao >= FRACAO_MINIMA)
            lista.append(item)
            margem = max(self.borda, 3)    # mede sempre (3 px), mesmo com o filtro desligado
            item['na_borda'] = u0 <= margem or v0 <= margem or u1 >= largura - margem or v1 >= altura - margem
            if item['x'] is not None:
                item['largura'] = round((u1 - u0) * hypot(item['x'], item['y']) / self.K[0][0], 3)
            if item['x'] is None:
                motivo = 'sem posição no chão (sem TF da câmera ou caixa acima do horizonte)'
            elif item['x_mapa'] is None:
                motivo = 'sem posição no mapa'
            elif hypot(item['x'], item['y']) > self.alcance:
                motivo = f'além do alcance de {self.alcance} m'
            elif objeto == 'cubo' and self.largura_cubo and item['largura'] > self.largura_cubo:
                motivo = f"largura {item['largura']} m maior que a de um cubo ({self.largura_cubo} m)"
            elif objeto == 'garrafa' and item['largura'] > LARGURA_GARRAFA:
                motivo = f"largura {item['largura']} m maior que a de uma garrafa ({LARGURA_GARRAFA} m)"
            elif not item.get('confere', True):
                motivo = f"cor não confere ({item.get('cor')}, fração {item.get('fracao_cor')})"
            elif self.borda and item['na_borda']:
                motivo = 'na borda da imagem (filtro ligado)'
            else:
                motivo = 'candidata' + (' (na borda; filtro desligado)' if item['na_borda'] else '')
                if item['confianca'] > melhores.get(objeto, {}).get('confianca', 0):
                    melhores[objeto] = item
            self.registrar(item, objeto, motivo)
        if not (pose and no_mapa):
            return lista, []        # quadro sem TF não conta nem zera a sequência
        seguidos = {objeto: self.contagem.get(objeto, 0) + 1 for objeto in melhores}
        self.contagem.clear()
        self.contagem.update(seguidos)
        publicar = []
        for objeto, item in melhores.items():
            if self.contagem[objeto] == 1 < QUADROS_SEGUIDOS:
                # Pista (C6, 16/12): o cubo apareceu num quadro só, a 1,6 m, e o robô seguiu adiante. O coordenador
                # vira o robô para ela; a observação continua pedindo QUADROS_SEGUIDOS.
                publicar.append((objeto, item, {
                    'robo': self.robo, 'objeto': objeto, 'x': item['x_mapa'], 'y': item['y_mapa'], 'pista': True,
                    'confianca': item['confianca'], 'distancia': round(hypot(item['x'], item['y']), 2)}))
            if self.contagem[objeto] < QUADROS_SEGUIDOS:
                continue
            self.registrar(item, objeto, f'OBSERVAÇÃO publicada ({self.contagem[objeto]} quadros seguidos)')
            # Cor vista, para o operador saber qual achou mesmo sem ter dito a cor: a pedida, se conferiu;
            # senão a dominante na caixa. O cubo mágico tem várias cores: fica sem.
            vista = item.get('cor') if item.get('confere') else None
            if vista is None and objeto != 'cubo':
                u0, v0, u1, v1 = item['caixa']
                caixa_hsv = hsv[v0:v1, u0:u1]
                vista = cor_dominante(caixa_hsv, np.ones(caixa_hsv.shape[:2], bool), FRACAO_MINIMA)
            publicar.append((objeto, item, {
                'robo': self.robo, 'objeto': objeto, 'x': item['x_mapa'], 'y': item['y_mapa'],
                'confianca': item['confianca'], 'distancia': round(hypot(item['x'], item['y']), 2), 'cor': vista}))
        return lista, publicar
