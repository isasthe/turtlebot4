"""Mapa de ocupação do Nav2: leitura, área livre alcançável e pontos de observação.

Sem ROS. Lê o mesmo par YAML/PGM que o map_server usa, para que os pontos da
missão e a localização dos robôs partam do mesmo arquivo.
"""

import struct
import zlib
from collections import deque
from dataclasses import dataclass
from math import atan2, ceil, cos, degrees, hypot, sin
from pathlib import Path

import numpy as np
import yaml


@dataclass
class Mapa:
    livre: np.ndarray      # True onde a célula é livre (linha 0 = topo da imagem)
    ocupado: np.ndarray    # True onde há obstáculo ou área desconhecida
    resolucao: float
    origem: tuple          # (x, y) do canto inferior esquerdo, em metros

    @property
    def altura(self):
        return self.livre.shape[0]

    def para_celula(self, x, y):
        coluna = int((x - self.origem[0]) / self.resolucao)
        linha = self.altura - 1 - int((y - self.origem[1]) / self.resolucao)
        return linha, coluna

    def para_metros(self, linha, coluna):
        x = self.origem[0] + (coluna + 0.5) * self.resolucao
        y = self.origem[1] + (self.altura - 1 - linha + 0.5) * self.resolucao
        return x, y

    def dentro(self, linha, coluna):
        return 0 <= linha < self.livre.shape[0] and 0 <= coluna < self.livre.shape[1]

    def visivel(self, a, b):
        """Linha de visada no mapa entre dois pontos (x, y), sem atravessar obstáculo."""
        (x0, y0), (x1, y1) = a, b
        passos = max(1, ceil(hypot(x1 - x0, y1 - y0) / (self.resolucao / 2)))
        for i in range(passos + 1):
            t = i / passos
            linha, coluna = self.para_celula(x0 + t * (x1 - x0), y0 + t * (y1 - y0))
            if not self.dentro(linha, coluna) or self.ocupado[linha, coluna]:
                return False
        return True


def ler_pgm(caminho):
    dados = Path(caminho).read_bytes()
    campos, posicao = [], 0
    while len(campos) < 4:
        while dados[posicao:posicao + 1].isspace():
            posicao += 1
        if dados[posicao:posicao + 1] == b'#':
            posicao = dados.index(b'\n', posicao) + 1
            continue
        fim = posicao
        while not dados[fim:fim + 1].isspace():
            fim += 1
        campos.append(dados[posicao:fim])
        posicao = fim
    formato, largura, altura, maximo = campos[0], *map(int, campos[1:])
    if formato != b'P5' or maximo > 255:
        raise ValueError(f'{caminho}: só PGM binário de 8 bits')
    pixels = np.frombuffer(dados, np.uint8, largura * altura, posicao + 1)
    return pixels.reshape(altura, largura)


def carregar(caminho_yaml):
    caminho_yaml = Path(caminho_yaml)
    meta = yaml.safe_load(caminho_yaml.read_text())
    imagem = ler_pgm(caminho_yaml.parent / meta['image'])
    ocupacao = (255 - imagem) / 255.0 if not meta.get('negate', 0) else imagem / 255.0
    livre = ocupacao < meta['free_thresh']
    return Mapa(livre, ~livre, float(meta['resolution']), tuple(meta['origin'][:2]))


def folga(mapa, raio):
    """Células livres a pelo menos `raio` metros de qualquer obstáculo."""
    celulas = int(ceil(raio / mapa.resolucao))
    bloqueio = mapa.ocupado.copy()
    for dl in range(-celulas, celulas + 1):
        for dc in range(-celulas, celulas + 1):
            if dl * dl + dc * dc > celulas * celulas:
                continue
            deslocado = np.zeros_like(mapa.ocupado)
            origem = mapa.ocupado[max(0, -dl):mapa.altura - max(0, dl),
                                  max(0, -dc):mapa.livre.shape[1] - max(0, dc)]
            deslocado[max(0, dl):max(0, dl) + origem.shape[0],
                      max(0, dc):max(0, dc) + origem.shape[1]] = origem
            bloqueio |= deslocado
    return ~bloqueio


def alcancaveis(seguro, inicios):
    """Células seguras ligadas por 4-vizinhança a pelo menos uma das células de início."""
    visto = np.zeros_like(seguro)
    fila = deque(c for c in inicios if seguro[c])
    for c in fila:
        visto[c] = True
    while fila:
        linha, coluna = fila.popleft()
        for dl, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            n = linha + dl, coluna + dc
            if 0 <= n[0] < seguro.shape[0] and 0 <= n[1] < seguro.shape[1] \
                    and seguro[n] and not visto[n]:
                visto[n] = True
                fila.append(n)
    return visto


def alcancaveis_das_docas(mapa, seguro, inicios_xy):
    """Células seguras alcançáveis a partir das docas (a doca fica junto à parede: parte-se
    da célula segura mais próxima de cada uma)."""
    candidatos = np.argwhere(seguro)
    if not len(candidatos):
        raise ValueError('Mapa sem área livre com a folga pedida')
    inicios = []
    for x, y in inicios_xy:
        linha, coluna = mapa.para_celula(x, y)
        d = (candidatos[:, 0] - linha) ** 2 + (candidatos[:, 1] - coluna) ** 2
        inicios.append(tuple(candidatos[int(np.argmin(d))]))
    return alcancaveis(seguro, inicios)


def ponto_invalido(mapa, seguro, acessivel, x, y):
    """None se (x, y) está em célula livre, com a folga do robô e alcançável das docas;
    senão, o motivo em português."""
    linha, coluna = mapa.para_celula(x, y)
    if not mapa.dentro(linha, coluna):
        return 'fora do mapa'
    if mapa.ocupado[linha, coluna]:
        return 'em obstáculo ou área desconhecida'
    if not seguro[linha, coluna]:
        return 'perto demais de um obstáculo'
    if not acessivel[linha, coluna]:
        return 'inalcançável a partir das docas'
    return None


def sortear_objetos(mapa, seguro, docas_xy, ids, aleatorio, longe_das_docas=1.5, entre=1.0):
    """Posições sorteadas para os objetos da simulação: células alcançáveis das docas, a mais de
    `longe_das_docas` m de qualquer doca e a mais de `entre` m umas das outras."""
    celulas = np.argwhere(alcancaveis_das_docas(mapa, seguro, docas_xy))
    escolhidos = []
    for _ in range(10000):
        if len(escolhidos) == len(ids):
            break
        linha, coluna = celulas[aleatorio.randrange(len(celulas))]
        x, y = mapa.para_metros(linha, coluna)
        if min(hypot(x - d[0], y - d[1]) for d in docas_xy) < longe_das_docas:
            continue
        if any(hypot(x - a['x'], y - a['y']) < entre for a in escolhidos):
            continue
        escolhidos.append({'id': ids[len(escolhidos)], 'x': round(float(x), 2), 'y': round(float(y), 2)})
    return escolhidos


def pontos_de_observacao(mapa, inicios_xy, espacamento=1.5, raio_robo=0.35, alcance=2.0, folga_pontos=None,
                         longe_das_docas=0.0):
    """Amostra pontos alcançáveis em grade e orienta cada um para a área livre mais aberta.

    O alcance é a distância em que a percepção conta uma observação. `raio_robo` define por onde o
    robô passa (a porta do laboratório só abre com 0,20 m); `folga_pontos`, maior, afasta os pontos
    de paredes e pés de móveis, onde o Nav2 se encurralava no Gazebo (09/12). `longe_das_docas`
    tira os pontos do meio dos robôs acoplados, que o mapa não mostra. Os pontos são
    candidatos; confira a imagem gerada antes de usá-los no robô físico.
    """
    seguro = folga(mapa, raio_robo)
    acessivel = alcancaveis_das_docas(mapa, seguro, inicios_xy)
    candidatos = acessivel & folga(mapa, folga_pontos) if folga_pontos else acessivel.copy()
    if longe_das_docas:
        linhas, colunas = np.indices(mapa.livre.shape)
        for x, y in inicios_xy:
            l, c = mapa.para_celula(x, y)
            candidatos &= np.hypot(linhas - l, colunas - c) * mapa.resolucao >= longe_das_docas
    passo = max(1, int(espacamento / mapa.resolucao))
    pontos = []
    for linha in range(passo // 2, mapa.altura, passo):
        for coluna in range(passo // 2, mapa.livre.shape[1], passo):
            bloco = np.argwhere(candidatos[linha:linha + passo, coluna:coluna + passo])
            if not len(bloco):
                continue
            centro = bloco.mean(axis=0)
            escolhido = bloco[int(np.argmin(((bloco - centro) ** 2).sum(axis=1)))]
            x, y = mapa.para_metros(linha + escolhido[0], coluna + escolhido[1])
            pontos.append((round(x, 2), round(y, 2), round(_yaw_aberto(mapa, x, y, alcance), 0)))
    return pontos, acessivel


class Geodesia:
    """Distâncias pelo caminho livre, numa grade reduzida da área segura do mapa.

    Cada campo de distância parte de uma origem e propaga em 8 direções até
    estabilizar. Serve para estimar custos de navegação sem atravessar paredes.
    """

    def __init__(self, mapa, seguro, passo=0.1):
        self.mapa = mapa
        self.fator = max(1, round(passo / mapa.resolucao))
        f = self.fator
        altura, largura = (seguro.shape[0] // f) * f, (seguro.shape[1] // f) * f
        blocos = seguro[:altura, :largura].reshape(altura // f, f, largura // f, f)
        self.livre = blocos.all(axis=(1, 3))
        self.passo = mapa.resolucao * f

    def celula(self, x, y):
        linha, coluna = self.mapa.para_celula(x, y)
        return linha // self.fator, coluna // self.fator

    def ajustar(self, x, y):
        """Célula livre mais próxima de (x, y), para origens junto a paredes ou na doca."""
        alvo = np.array(self.celula(x, y))
        livres = np.argwhere(self.livre)
        return tuple(livres[int(np.argmin(((livres - alvo) ** 2).sum(axis=1)))])

    def campo(self, x, y):
        inf = np.float32(1e9)
        d = np.full(self.livre.shape, inf, np.float32)
        d[self.ajustar(x, y)] = 0.0
        vizinhos = [(dl, dc, np.float32(hypot(dl, dc) * self.passo))
                    for dl in (-1, 0, 1) for dc in (-1, 0, 1) if dl or dc]
        while True:
            novo = d.copy()
            for dl, dc, custo in vizinhos:
                deslocado = np.full_like(d, inf)
                deslocado[max(0, dl):d.shape[0] + min(0, dl), max(0, dc):d.shape[1] + min(0, dc)] = \
                    d[max(0, -dl):d.shape[0] + min(0, -dl), max(0, -dc):d.shape[1] + min(0, -dc)]
                np.minimum(novo, deslocado + custo, out=novo)
            novo[~self.livre] = inf
            if np.array_equal(novo, d):
                return d
            d = novo

    def matriz(self, pontos):
        """Distâncias entre todos os pares de pontos (x, y). Infinito onde não há caminho."""
        celulas = [self.ajustar(x, y) for x, y in pontos]
        saida = np.zeros((len(pontos), len(pontos)), np.float32)
        for i, (x, y) in enumerate(pontos):
            campo = self.campo(x, y)
            saida[i] = [campo[c] for c in celulas]
        return saida


class Distancias:
    """Função (a, b) -> metros pelo caminho livre, com um campo guardado por destino."""

    SEM_CAMINHO = 1e6

    def __init__(self, geodesia):
        self.g = geodesia
        self.campos = {}

    def _celula(self, x, y):
        c = self.g.celula(x, y)
        if 0 <= c[0] < self.g.livre.shape[0] and 0 <= c[1] < self.g.livre.shape[1] and self.g.livre[c]:
            return c
        return self.g.ajustar(x, y)

    def preparar(self, destinos):
        for x, y in destinos:
            self._campo(x, y)

    def _campo(self, x, y):
        chave = self._celula(x, y)
        if chave not in self.campos:
            cx, cy = self.g.mapa.para_metros(chave[0] * self.g.fator, chave[1] * self.g.fator)
            self.campos[chave] = self.g.campo(cx, cy)
        return self.campos[chave]

    def __call__(self, a, b):
        valor = float(self._campo(*b)[self._celula(*a)])
        return valor if valor < 1e8 else self.SEM_CAMINHO


def _yaw_aberto(mapa, x, y, alcance):
    melhor, yaw = -1.0, 0.0
    for graus in range(0, 360, 15):
        r = 0.0
        while r < alcance:
            r += mapa.resolucao
            linha, coluna = mapa.para_celula(x + r * cos(np.radians(graus)),
                                             y + r * sin(np.radians(graus)))
            if not mapa.dentro(linha, coluna) or mapa.ocupado[linha, coluna]:
                break
        if r > melhor:
            melhor, yaw = r, graus
    return degrees(atan2(sin(np.radians(yaw)), cos(np.radians(yaw))))


def salvar_png(caminho, rgb):
    """PNG RGB sem dependências externas, para conferir pontos e regiões."""
    altura, largura, _ = rgb.shape
    linhas = b''.join(b'\x00' + rgb[i].astype(np.uint8).tobytes() for i in range(altura))

    def bloco(tipo, dados):
        corpo = tipo + dados
        return struct.pack('>I', len(dados)) + corpo + struct.pack('>I', zlib.crc32(corpo))

    Path(caminho).write_bytes(
        b'\x89PNG\r\n\x1a\n'
        + bloco(b'IHDR', struct.pack('>IIBBBBB', largura, altura, 8, 2, 0, 0, 0))
        + bloco(b'IDAT', zlib.compress(linhas, 6))
        + bloco(b'IEND', b''))
