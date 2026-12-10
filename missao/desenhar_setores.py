"""Desenha o mapa da missão com setores, pontos de busca e docas, para conferência humana.

O lab-pontos.png do gerar_pontos.py é do tamanho do mapa e sem nomes; este fica ampliado, com o nome
de cada setor, o número de cada ponto (a ordem em lab-pontos.yaml, a mesma do `ponto=N` do log
quando a busca é uma área só) e as docas. Com --log, desenha também uma rodada: a ordem dos pontos
buscados, as poses registradas e os objetos localizados.

Uso, no container:
  python3 missao/desenhar_setores.py missao/config/lab.yaml           -> mapas/<mapa>-setores.png
  python3 missao/desenhar_setores.py missao/config/lab-docas.yaml --log logs/missao-<data>.jsonl
                                                                      -> logs/missao-<data>.png
"""

import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from missao.config import carregar_config  # noqa: E402
from missao.gerar_pontos import CORES  # noqa: E402
from missao.mapa import carregar, ler_pgm  # noqa: E402

ESCALA = 4      # pixels da imagem por célula do mapa
MARGEM = 1.0    # m em volta da área livre


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('config')
    parser.add_argument('--log', help='registro JSONL de uma rodada (logs/missao-<data>.jsonl)')
    parser.add_argument('--saida', help='PNG de saída (padrão: ao lado do mapa ou do log)')
    args = parser.parse_args()
    cfg = carregar_config(args.config)
    mapa = carregar(cfg.mapa)
    # A imagem original (desconhecido em cinza), não a máscara livre/ocupado do Mapa.
    cinza = ler_pgm(Path(cfg.mapa).parent / yaml.safe_load(Path(cfg.mapa).read_text())['image'])

    # Recorte na área livre, para a sala e o corredor ocuparem a imagem.
    linhas, colunas = np.nonzero(mapa.livre)
    m = int(MARGEM / mapa.resolucao)
    l0, l1 = max(0, linhas.min() - m), min(cinza.shape[0], linhas.max() + m)
    c0, c1 = max(0, colunas.min() - m), min(cinza.shape[1], colunas.max() + m)
    img = cv2.resize(cv2.cvtColor(cinza[l0:l1, c0:c1].astype(np.uint8), cv2.COLOR_GRAY2BGR), None,
                     fx=ESCALA, fy=ESCALA, interpolation=cv2.INTER_NEAREST)

    def px(x, y):
        linha, coluna = mapa.para_celula(x, y)
        return (coluna - c0) * ESCALA + ESCALA // 2, (linha - l0) * ESCALA + ESCALA // 2

    def texto(t, ponto, cor, tamanho=0.5, grossura=1):
        cv2.putText(img, t, ponto, cv2.FONT_HERSHEY_SIMPLEX, tamanho, (255, 255, 255), grossura + 3, cv2.LINE_AA)
        cv2.putText(img, t, ponto, cv2.FONT_HERSHEY_SIMPLEX, tamanho, cor, grossura, cv2.LINE_AA)

    bgr = lambda k: tuple(int(v) for v in CORES[k % len(CORES)][::-1])  # noqa: E731
    setores = cfg.geracao.get('setores') or []
    # Lado sem limite (null) do setor: 1 m além do ponto mais extremo dele (a área livre vazaria para o corredor).
    pontos = yaml.safe_load(Path(cfg.pontos).read_text())['areas']
    for k, s in enumerate(setores):
        (xa, xb), (ya, yb) = s.get('x') or [None, None], s.get('y') or [None, None]
        seus = np.array([p[:2] for p in pontos.get(s['nome'], {}).get('pontos', [])] or [[0.0, 0.0]])
        xa = xa if xa is not None else seus[:, 0].min() - 1.0
        xb = xb if xb is not None else seus[:, 0].max() + 1.0
        ya = ya if ya is not None else seus[:, 1].min() - 1.0
        yb = yb if yb is not None else seus[:, 1].max() + 1.0
        cv2.rectangle(img, px(xa, yb), px(xb, ya), bgr(k), 2)
        canto = px(xa, yb)
        texto(s['nome'], (canto[0] + 6, canto[1] + 18), bgr(k), 0.55, 2)

    ordem = [s['nome'] for s in setores] or list(pontos)
    na_busca = {(nome, tuple(p)) for nome, lista in cfg.areas().items() for p in lista}
    for nome, area in pontos.items():
        k = ordem.index(nome) if nome in ordem else len(ordem)
        for i, (x, y, yaw) in enumerate(area['pontos']):
            # Fora da busca desta config (areas_busca, ensaio.pontos_fora): X cinza, mesmo número.
            fora = (nome, (x, y, yaw)) not in na_busca
            cor = (150, 150, 150) if fora else bgr(k)
            if fora:
                cv2.drawMarker(img, px(x, y), cor, cv2.MARKER_TILTED_CROSS, 14, 2)
            else:
                cv2.circle(img, px(x, y), 6, cor, -1)
            texto(str(i), (px(x, y)[0] + 7, px(x, y)[1] - 5), cor, 0.45)
    for r in cfg.robos:
        cv2.drawMarker(img, px(*r.doca[:2]), (0, 140, 0), cv2.MARKER_SQUARE, 12, 3)
        texto(r.nome, (px(*r.doca[:2])[0] + 9, px(*r.doca[:2])[1] + 14), (0, 120, 0), 0.45)

    saida = Path(cfg.mapa).with_name(Path(cfg.mapa).stem + '-setores.png')
    if args.log:
        eventos = [json.loads(linha) for linha in Path(args.log).read_text().splitlines() if linha.strip()]
        for e in eventos:   # só nas trocas de fase: pontos soltos, não o caminho (uma linha cortaria paredes)
            if e.get('pose'):
                cv2.circle(img, px(*e['pose']), 4, (0, 0, 200), -1)
        for n, e in enumerate(e for e in eventos if e['evento'] == 'busca'):
            texto(f'#{n + 1}', (px(e['x'], e['y'])[0] - 14, px(e['x'], e['y'])[1] + 22), (0, 0, 200), 0.5, 2)
        for e in eventos:
            # concluido com x: achado sem confirmação (ensaio de um robô, ensaio.sem_confirmacao).
            if e['evento'] in ('localizado', 'avistado', 'concluido') and 'x' in e:
                cv2.drawMarker(img, px(e['x'], e['y']), (0, 0, 255), cv2.MARKER_STAR, 18, 2)
                texto(e['objeto'], (px(e['x'], e['y'])[0] + 10, px(e['x'], e['y'])[1] + 4), (0, 0, 255), 0.5)
        saida = Path(args.log).with_suffix('.png')
    saida = Path(args.saida) if args.saida else saida

    # Legenda e escala de 1 m.
    altura = img.shape[0]
    um_metro = int(1.0 / mapa.resolucao * ESCALA)
    cv2.line(img, (20, altura - 20), (20 + um_metro, altura - 20), (0, 0, 0), 3)
    texto('1 m', (20, altura - 28), (0, 0, 0))
    legenda = 'pontos: numero = ordem no arquivo de pontos | quadrado verde: doca | X cinza: fora da busca desta config'
    if args.log:
        legenda += ' | vermelho: #N ordem da busca, bolinha: pose numa troca de fase, estrela: objeto'
    texto(legenda, (20 + um_metro + 20, altura - 16), (0, 0, 0), 0.5)
    cv2.imwrite(str(saida), img)
    print(f'{saida} ({img.shape[1]}x{img.shape[0]})')


if __name__ == '__main__':
    main()
