"""E20 (15/12): falhas de busca seguidas de cada robô e o tempo da meta à falha, nos registros de rodada.

Uso: python3 falhas_seguidas.py <logs/missao-*.jsonl ou .jsonl.gz> ...
Os registros da 1ª bateria de 09/12, removidos do repositório, saem com
  git show 35dfab5^:docs/registros/2026-12-09-gazebo-lab/dados-v1/<nome>.jsonl
Não há evento de "chegou ao ponto": a meta deu certo quando o robô recebe a seguinte sem uma falha no meio.
"""
import gzip
import json
import statistics
import sys


def eventos(arquivo):
    abrir = gzip.open if arquivo.endswith('.gz') else open
    with abrir(arquivo, 'rt') as f:
        for linha in f:
            try:
                yield json.loads(linha)
            except ValueError:
                pass


duracoes, status = [], {}
for arquivo in sys.argv[1:]:
    ev = list(eventos(arquivo))
    seguidas, inicio_meta = {}, {}

    def fechar(robo, como, t):
        s = seguidas.pop(robo, None)
        if s and len(s['pontos']) >= 2:
            print(f"{arquivo.split('/')[-1][:30]:30} {robo}: {len(s['pontos'])} seguidas, pontos {s['pontos']}, "
                  f"{s['t0']:.0f}-{t:.0f} s, fim: {como}")

    for e in ev:
        robo, t = e.get('robo'), e.get('t', 0)
        if e['evento'] == 'busca':
            inicio_meta[robo] = t
            if robo in seguidas:
                if seguidas[robo]['tentando']:
                    fechar(robo, 'alcançou o ponto seguinte', t)
                else:
                    seguidas[robo]['tentando'] = True
        elif e['evento'] == 'falha' and e.get('acao') == 'buscar':
            s = seguidas.setdefault(robo, {'pontos': [], 't0': t})
            s['pontos'].append(e.get('ponto'))
            s['tentando'] = False
            status[e.get('status')] = status.get(e.get('status'), 0) + 1
            if robo in inicio_meta:
                duracoes.append(t - inicio_meta[robo])
        elif e['evento'] in ('localizado', 'concluido', 'chegou_para_confirmar') and robo in seguidas:
            fechar(robo, e['evento'], t)
        elif e['evento'] == 'fase' and robo in seguidas and e.get('fase') in ('retornando', 'falha', 'parado'):
            fechar(robo, f"fase {e['fase']} ({e.get('motivo', '')[:40]})", t)
    for robo in list(seguidas):
        fechar(robo, 'rodada acabou', ev[-1].get('t', 0) if ev else 0)

if duracoes:
    duracoes.sort()
    print(f'{len(duracoes)} falhas de busca, status {status}; da meta à falha: mín {duracoes[0]:.1f} s, '
          f'mediana {statistics.median(duracoes):.1f} s, máx {duracoes[-1]:.1f} s; abaixo de 2 s: '
          f'{sum(d < 2 for d in duracoes)}')
