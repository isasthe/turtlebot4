"""Resume o no_camera.log: um trecho por pausa de mais de 6 s sem detecção, com a distância e o destino de cada objeto.

Uso (medição parada, um trecho por posição do objeto):
    ssh ubuntu@192.168.68.59 'cat ~/isac_visao/no_camera.log' | python3 visao/resumir_log.py
    python3 visao/resumir_log.py logs/visao-robot1-<data>.log
"""
import re
import sys
from collections import defaultdict
from statistics import median

LINHA = re.compile(r'\[(\d+)\.\d+\].*?\]: (\w+) \((.+?) ([\d.]+)\) caixa \[(\d+), (\d+), (\d+), (\d+)\] '
                   r'(?:([\d.]+) m|sem distância) mapa \(.*?\)(?: larg ([\d.]+) m)?: (.*)$')
PAUSA = 6


def main():
    texto = open(sys.argv[1], encoding='utf-8', errors='replace') if len(sys.argv) > 1 else sys.stdin
    trechos, atual, ultimo = [], [], None
    for linha in texto:
        m = LINHA.search(linha)
        if not m:
            continue
        t = int(m.group(1))
        if ultimo is not None and t - ultimo > PAUSA:
            trechos.append(atual)
            atual = []
        ultimo = t
        atual.append(m.groups())
    if atual:
        trechos.append(atual)
    for i, trecho in enumerate(trechos, 1):
        print(f'--- trecho {i} ({len(trecho)} linhas)')
        grupos = defaultdict(list)
        for _, objeto, classe, conf, u0, v0, u1, v1, dist, larg, motivo in trecho:
            motivo = motivo.split(' (')[0] if motivo.startswith('OBSERV') else motivo
            grupos[(objeto, classe, motivo)].append((float(conf), float(dist) if dist else None,
                                                     (int(u0), int(v0), int(u1), int(v1)), float(larg) if larg else None))
        for (objeto, classe, motivo), itens in sorted(grupos.items()):
            confs = [c for c, _, _, _ in itens]
            dists = [d for _, d, _, _ in itens if d is not None]
            largs = [w for _, _, _, w in itens if w is not None]
            d = f'dist {min(dists):.2f}-{max(dists):.2f} m (mediana {median(dists):.2f})' if dists else 'sem distância'
            borda = sum(1 for _, _, (u0, v0, u1, v1), _ in itens if min(u0, v0) <= 3 or max(u1, v1) >= 637)
            nota = f'  [{borda} com a caixa na borda da imagem]' if borda else ''
            if largs:
                nota += f'  larg {min(largs):.2f}-{max(largs):.2f} m'
            print(f'  {objeto:7} {classe:12} conf {min(confs):.2f}-{max(confs):.2f}  {d}  x{len(itens)}  {motivo}{nota}')
            print(f'          caixa de exemplo {itens[0][2]}')


if __name__ == '__main__':
    main()
