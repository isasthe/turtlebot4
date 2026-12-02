"""Mede os detectores sobre quadros gravados (fase 0 da visão com objetos reais), sem simulação.

Uso, no container:
    python3 missao/medir_detector.py missao/config/maze.yaml logs/quadros-fuel [--detectores yoloe yoloe_hsv]

Os quadros vêm de `percepcao_camera.py --salvar-quadros PASTA`. Para cada detector, mostra o que achou
em cada quadro (objeto, confiança, fração da cor) e a latência por quadro (p50, p90). Com
`--anotar`, grava ao lado os quadros com as caixas, para conferir à mão acertos e confusões.
"""

import argparse
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from missao.config import carregar_config  # noqa: E402
from missao.detectores import DETECTORES  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('config')
    parser.add_argument('pasta')
    parser.add_argument('--detectores', nargs='+', default=['yoloe', 'yoloe_hsv'], choices=sorted(DETECTORES))
    parser.add_argument('--anotar', action='store_true', help='Grava <pasta>/<detector>/ com as caixas')
    args = parser.parse_args()

    import time
    cfg = carregar_config(args.config, aceitar_provisorio=True)
    quadros = sorted(Path(args.pasta).glob('*.png'))
    if not quadros:
        sys.exit(f'Nenhum PNG em {args.pasta}')
    for nome in args.detectores:
        secao = 'yoloe' if nome.startswith('yoloe') else 'deteccao'
        detector = DETECTORES[nome](cfg.catalogo, **(cfg.percepcao.get(secao) or {}))
        detector.detectar(cv2.cvtColor(cv2.imread(str(quadros[0])), cv2.COLOR_BGR2RGB))   # aquece
        tempos, contagem = [], {}
        print(f'\n== {nome} ({len(quadros)} quadros)')
        for caminho in quadros:
            imagem = cv2.cvtColor(cv2.imread(str(caminho)), cv2.COLOR_BGR2RGB)
            inicio = time.perf_counter()
            achadas = detector.detectar(imagem)
            tempos.append((time.perf_counter() - inicio) * 1000)
            for d in achadas:
                contagem[d.objeto] = contagem.get(d.objeto, 0) + 1
            print(f'{caminho.name}: ' + (', '.join(
                f'{d.objeto} {d.confianca:.2f}' + (f' cor {d.fracao_cor:.2f}' if d.fracao_cor is not None else '')
                for d in achadas) or '-'))
            if args.anotar:
                saida = cv2.cvtColor(imagem, cv2.COLOR_RGB2BGR)
                for d in achadas:
                    cv2.rectangle(saida, d.caixa[:2], d.caixa[2:], (0, 200, 0), 1)
                    cv2.putText(saida, f'{d.objeto} {d.confianca:.2f}', (d.caixa[0], max(10, d.caixa[1] - 3)),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.35, (0, 200, 0), 1)
                destino = Path(args.pasta) / nome
                destino.mkdir(exist_ok=True)
                cv2.imwrite(str(destino / caminho.name), saida)
        p50, p90 = np.percentile(tempos, [50, 90])
        print(f'-- {nome}: latência p50 {p50:.0f} ms, p90 {p90:.0f} ms | quadros com cada objeto: {contagem}')


if __name__ == '__main__':
    main()
