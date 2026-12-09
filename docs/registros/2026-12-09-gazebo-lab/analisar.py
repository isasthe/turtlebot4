"""Resumo das rodadas no mundo do laboratório: saída, volta às docas, porta e resultado.

Uso (no host ou no container): python3 analisar.py rodadas.txt
rodadas.txt: uma linha por rodada, "<variante> <semente> <logs/missao-....jsonl>".
"""
import csv
import json
import statistics
from pathlib import Path
import sys
from collections import defaultdict


def resumo(caminho):
    ev = [json.loads(linha) for linha in open(caminho, encoding='utf-8')]
    fim = next((e for e in ev if e['evento'] == 'fim'), None)
    fase = lambda robo, nome: [e for e in ev if e['evento'] == 'fase' and e['robo'] == robo and e['fase'] == nome]
    robos = sorted({e['robo'] for e in ev if e.get('robo')})
    saida = [e['robo'] for e in ev if e['evento'] == 'fase' and e['fase'] == 'saindo']
    livres = [fase(r, 'livre')[0]['t'] for r in robos if fase(r, 'livre')]
    volta = {}
    for r in robos:
        ret, aco, acd = fase(r, 'retornando'), fase(r, 'acoplando'), fase(r, 'acoplado')
        if ret and acd:
            volta[r] = {'motivo': ret[-1].get('motivo'), 'estimativa': ret[-1].get('estimativa'),
                        'real': acd[-1]['t'] - ret[-1]['t'],
                        'navegar': (aco[-1]['t'] - ret[-1]['t']) if aco else None,
                        'acoplar': (acd[-1]['t'] - aco[-1]['t']) if aco else None}
    vez = {}
    espera_porta = 0.0
    for e in ev:
        if e['evento'] == 'porta_espera':
            vez[e['robo']] = e['t']
        elif e['evento'] == 'porta_vez' and e['robo'] in vez:
            espera_porta += e['t'] - vez.pop(e['robo'])
    erros = []
    amcl = Path(caminho.replace('.jsonl', '-amcl.csv'))
    if amcl.exists():
        erros = [float(l['erro_m']) for l in csv.DictReader(open(amcl))]
    return {'amcl': (statistics.mean(erros), max(erros)) if erros else None, 'valido': fim and fim['valido'], 'objetos': len(fim['concluidos']) if fim else 0,
            'duracao': fim['duracao'] if fim else None, 'saida': saida,
            'todos_fora': max(livres) if len(livres) == len(robos) else None, 'volta': volta,
            'porta_esperas': sum(e['evento'] == 'porta_espera' for e in ev), 'espera_porta': espera_porta,
            'falhas': sum(e['evento'] == 'falha' for e in ev)}


def main():
    por_variante = defaultdict(list)
    for linha in open(sys.argv[1], encoding='utf-8'):
        if linha.strip():
            variante, semente, caminho = linha.split()
            r = resumo(caminho)
            por_variante[variante].append(r)
            voltas = ', '.join(f"{n}: {v['real']:.0f} s (est. {v['estimativa']:.0f}, navegar {v['navegar'] or 0:.0f}, "
                               f"acoplar {v['acoplar'] or 0:.0f}, {v['motivo']})" for n, v in sorted(r['volta'].items()))
            print(f"{variante:<6} semente {semente:>4}: válido {r['valido']}, {r['objetos']}/4 objetos, "
                  f"fim {r['duracao']} s, saída {'-'.join(n[-1] for n in r['saida'])} (todos fora em "
                  f"{r['todos_fora'] or 0:.0f} s), porta {r['porta_esperas']} esperas / {r['espera_porta']:.0f} s, "
                  f"falhas {r['falhas']}" + (f", erro do AMCL médio {r['amcl'][0]:.2f} m, máximo {r['amcl'][1]:.2f} m"
                                             if r['amcl'] else '') + f"\n        volta: {voltas}")
    print()
    for variante, lista in por_variante.items():
        voltas = [v for r in lista for v in r['volta'].values()]
        razao = [v['real'] / v['estimativa'] for v in voltas if v['estimativa']]
        print(f"{variante}: {sum(bool(r['valido']) for r in lista)}/{len(lista)} válidas, "
              f"{statistics.mean(r['objetos'] for r in lista):.2f} objetos, fim médio "
              f"{statistics.mean(r['duracao'] or 600 for r in lista):.0f} s; volta real/estimada "
              f"{statistics.mean(razao) if razao else 0:.2f}; acoplar {statistics.mean(v['acoplar'] for v in voltas if v['acoplar']) if voltas else 0:.0f} s; "
              f"porta: {statistics.mean(r['espera_porta'] for r in lista):.0f} s de espera por rodada")


if __name__ == '__main__':
    main()
