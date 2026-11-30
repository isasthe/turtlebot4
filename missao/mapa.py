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


def pontos_de_observacao(mapa, inicios_xy, espacamento=1.5, raio_robo=0.35, alcance=2.0):
    """Amostra pontos alcançáveis em grade e orienta cada um para a área livre mais aberta.

    O alcance é a distância em que a percepção conta uma observação. Os pontos são
    candidatos; confira a imagem gerada antes de usá-los no robô físico.
    """
    seguro = folga(mapa, raio_robo)
    inicios = []
    for x, y in inicios_xy:
        linha, coluna = mapa.para_celula(x, y)
        # A doca fica junto à parede; procure a célula segura mais próxima.
        candidatos = np.argwhere(seguro)
        if not len(candidatos):
            raise ValueError('Mapa sem área livre com a folga pedida')
        d = (candidatos[:, 0] - linha) ** 2 + (candidatos[:, 1] - coluna) ** 2
        inicios.append(tuple(candidatos[int(np.argmin(d))]))
    acessivel = alcancaveis(seguro, inicios)
    passo = max(1, int(espacamento / mapa.resolucao))
    pontos = []
    for linha in range(passo // 2, mapa.altura, passo):
        for coluna in range(passo // 2, mapa.livre.shape[1], passo):
            bloco = np.argwhere(acessivel[linha:linha + passo, coluna:coluna + passo])
            if not len(bloco):
                continue
            centro = bloco.mean(axis=0)
            escolhido = bloco[int(np.argmin(((bloco - centro) ** 2).sum(axis=1)))]
            x, y = mapa.para_metros(linha + escolhido[0], coluna + escolhido[1])
            pontos.append((round(x, 2), round(y, 2), round(_yaw_aberto(mapa, x, y, alcance), 0)))
    return pontos, acessivel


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
