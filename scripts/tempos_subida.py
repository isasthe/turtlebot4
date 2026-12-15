#!/usr/bin/env python3
"""Quanto levou cada passo da subida (scripts/ambiente_lab.sh), lido do logs/ambiente-<data>.jsonl.

Para atacar a subida lenta (meta SB1: 60 s) pelo passo que mais pesa, com números e não de memória.
Uso, no host, na raiz de Isac:
  python3 scripts/tempos_subida.py                      a subida mais nova
  python3 scripts/tempos_subida.py logs/ambiente-X.jsonl [logs/ambiente-Y.jsonl ...]
  python3 scripts/tempos_subida.py --ultimas 3          as 3 mais novas, uma depois da outra
Cada linha do .jsonl tem {t (relógio), passo, robo, ok, detalhe, segundos}; ok null = passo começou.
"""
import argparse
import json
import sys
from pathlib import Path

LOGS = Path(__file__).resolve().parent.parent / 'logs'


def ler(arquivo):
    linhas = []
    for texto in Path(arquivo).read_text(encoding='utf-8').splitlines():
        try:
            linhas.append(json.loads(texto))
        except ValueError:
            pass
    return linhas


def resumir(linhas):
    """Passos terminados (ok true/false), com início e fim relativos à primeira linha, e o desfecho."""
    tempos = [d['t'] for d in linhas if d.get('t') is not None]
    t0 = min(tempos) if tempos else None
    inicio, passos, desfecho = {}, [], None
    for d in linhas:
        if 'pronto' in d:
            desfecho = d
            continue
        chave = (d.get('passo'), d.get('robo'))
        if d.get('ok') is None:
            inicio[chave] = d.get('t')
            continue
        fim = d.get('t')
        seg = d.get('segundos')
        comeco = inicio.get(chave) if inicio.get(chave) is not None else (fim - seg if fim is not None and seg is not None else None)
        passos.append({'passo': chave[0], 'robo': chave[1], 'ok': d['ok'], 'segundos': seg, 'detalhe': d.get('detalhe', ''),
                       'de': None if comeco is None or t0 is None else round(comeco - t0, 1),
                       'ate': None if fim is None or t0 is None else round(fim - t0, 1)})
    total = round(max(tempos) - t0, 1) if tempos else None
    return passos, total, desfecho


def mostrar(arquivo):
    passos, total, desfecho = resumir(ler(arquivo))
    print(f'== {Path(arquivo).name}')
    if not passos:
        print('   (nenhum passo terminado)')
        return
    print(f'   {"passo":<12} {"robô":<8} {"ok":<3} {"s":>5}  {"de → até (s desde o início)":<26} detalhe')
    for p in passos:
        janela = f'{p["de"]} → {p["ate"]}' if p['de'] is not None else '—'
        seg = '—' if p['segundos'] is None else p['segundos']
        print(f'   {p["passo"]:<12} {p["robo"] or "":<8} {"✅" if p["ok"] else "❌":<3}{seg:>5}  {janela:<26} {p["detalhe"][:70]}')
    maiores = sorted((p for p in passos if p['segundos']), key=lambda p: -p['segundos'])[:3]
    print(f'   total (primeira → última linha): {total} s · meta SB1: 60 s')
    print('   maiores: ' + '; '.join(f'{p["passo"]}{" " + p["robo"] if p["robo"] else ""} {p["segundos"]} s' for p in maiores))
    if desfecho is not None:
        print(f'   desfecho: {"pronto" if desfecho.get("pronto") else "NÃO pronto"}, aprovados: {", ".join(desfecho.get("robos") or []) or "nenhum"}')
    else:
        print('   desfecho: ainda não veio (subida em andamento ou interrompida)')


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('arquivos', nargs='*', type=Path)
    parser.add_argument('--ultimas', type=int, default=1, help='Sem arquivos: quantas subidas mais novas mostrar')
    args = parser.parse_args()
    arquivos = args.arquivos or sorted(LOGS.glob('ambiente-2*.jsonl'), key=lambda p: p.name)[-args.ultimas:]
    if not arquivos:
        sys.exit(f'Nenhum logs/ambiente-*.jsonl em {LOGS}: rode ./scripts/subir.sh --lab <robôs> primeiro.')
    for arquivo in arquivos:
        mostrar(arquivo)


if __name__ == '__main__':
    main()
