"""Gera os pontos de observação e as áreas de busca a partir do mapa da missão.

Uso, no container:
    python3 missao/gerar_pontos.py missao/config/maze.yaml

Grava o arquivo indicado em `pontos` na configuração e uma imagem PNG ao lado,
com área alcançável em cinza, pontos em azul, docas em verde e alvos simulados
em vermelho. Confira a imagem antes de usar os pontos.
"""

import argparse
import sys
from pathlib import Path

import numpy as np
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from missao.config import carregar_config  # noqa: E402
from missao.mapa import carregar, pontos_de_observacao, salvar_png  # noqa: E402

CORES = [(31, 119, 180), (255, 127, 14), (44, 160, 44), (148, 103, 189),
         (140, 86, 75), (227, 119, 194), (127, 127, 127), (188, 189, 34)]


def agrupar(pontos, quantidade, iteracoes=50):
    """k-means determinístico sobre (x, y), para nomear áreas de busca."""
    xy = np.array([(x, y) for x, y, _ in pontos])
    quantidade = min(quantidade, len(xy))
    centros = xy[np.linspace(0, len(xy) - 1, quantidade).astype(int)]
    for _ in range(iteracoes):
        rotulo = np.argmin(((xy[:, None] - centros[None]) ** 2).sum(-1), axis=1)
        novos = np.array([xy[rotulo == k].mean(0) if np.any(rotulo == k) else centros[k]
                          for k in range(quantidade)])
        if np.allclose(novos, centros):
            break
        centros = novos
    return rotulo, centros


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('config')
    args = parser.parse_args()
    cfg = carregar_config(args.config, aceitar_provisorio=True)
    mapa = carregar(cfg.mapa)
    docas = [(r.doca[0], r.doca[1]) for r in cfg.robos]
    pontos, acessivel = pontos_de_observacao(
        mapa, docas, cfg.geracao['espacamento'], cfg.geracao['raio_robo'], cfg.percepcao['alcance'])
    rotulo, centros = agrupar(pontos, cfg.geracao['areas'])

    areas = {}
    for (x, y, yaw), k in zip(pontos, rotulo):
        areas.setdefault(f'A{k + 1}', []).append([float(x), float(y), float(yaw)])
    saida = {
        'mapa': str(Path(cfg.mapa).name),
        'gerado_por': 'missao/gerar_pontos.py',
        'areas': {nome: {'centro': [round(float(c), 2) for c in centros[int(nome[1:]) - 1]],
                         'pontos': lista}
                  for nome, lista in sorted(areas.items(), key=lambda i: int(i[0][1:]))},
    }
    Path(cfg.pontos).write_text(yaml.safe_dump(saida, sort_keys=False, allow_unicode=True))

    rgb = np.where(mapa.ocupado[..., None], 40, 255).repeat(3, axis=2).astype(np.uint8)
    rgb[acessivel & mapa.livre] = (225, 225, 225)

    def marcar(x, y, cor, raio=4):
        linha, coluna = mapa.para_celula(x, y)
        rgb[max(0, linha - raio):linha + raio + 1, max(0, coluna - raio):coluna + raio + 1] = cor

    for (x, y, _), k in zip(pontos, rotulo):
        marcar(x, y, CORES[k % len(CORES)])
    for x, y in docas:
        marcar(x, y, (0, 200, 0), 6)
    for alvo in cfg.simulacao.get('alvos', []):
        marcar(alvo['x'], alvo['y'], (220, 0, 0), 5)
    imagem = Path(cfg.pontos).with_suffix('.png')
    salvar_png(imagem, rgb)
    print(f'{len(pontos)} pontos em {len(areas)} áreas -> {cfg.pontos} e {imagem}')


if __name__ == '__main__':
    main()
