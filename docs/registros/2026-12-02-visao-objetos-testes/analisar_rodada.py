"""Resume uma rodada da missão contra a verdade do Gazebo (T4 dos testes da visão com objetos reais).

Uso: python3 docs/registros/2026-12-02-visao-objetos-testes/analisar_rodada.py <config.yaml> \
         logs/alvos-<marca>.json logs/missao-<marca>.jsonl logs/percepcao-<marca>.jsonl

Para cada alvo: se foi localizado e concluído, o erro do relato contra a posição real, e se algum relato
ficou perto de um distrator (falso positivo). Da percepção: detecções publicadas por objeto, quantas a mais
de 1 m da posição real e a latência do detector (p50, p90).
"""

import json
import sys
from math import hypot
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from missao.config import carregar_config  # noqa: E402


def main(config, alvos_json, missao_jsonl, percepcao_jsonl):
    reais = {a['id']: (a['x'], a['y']) for a in json.loads(Path(alvos_json).read_text())['alvos']}
    distratores = {d['id']: (d['x'], d['y']) for d in carregar_config(config, aceitar_provisorio=True)
                   .simulacao.get('distratores', [])}
    eventos = [json.loads(linha) for linha in Path(missao_jsonl).read_text().splitlines() if linha.strip()]
    percepcao = [json.loads(linha) for linha in Path(percepcao_jsonl).read_text().splitlines() if linha.strip()]

    def perto_de_distrator(x, y):
        nome, (dx, dy) = min(distratores.items(), key=lambda d: hypot(d[1][0] - x, d[1][1] - y))
        return nome if hypot(dx - x, dy - y) < 0.6 else None

    fim = max((e['t'] for e in eventos), default=0)
    print(f'Duração do registro: {fim:.0f} s\n')
    print('| alvo | localizado (t, robô) | erro do relato | concluído (t) | relato perto de distrator |')
    print('| --- | --- | --- | --- | --- |')
    for alvo, (rx, ry) in reais.items():
        loc = [e for e in eventos if e.get('evento') == 'localizado' and e.get('objeto') == alvo]
        con = [e for e in eventos if e.get('evento') == 'concluido' and e.get('objeto') == alvo]
        erro = f'{hypot(loc[0]["x"] - rx, loc[0]["y"] - ry):.2f} m' if loc else '-'
        falso = sorted({d for e in loc if (d := perto_de_distrator(e['x'], e['y']))})
        quando = f'{loc[0]["t"]:.0f} s, {loc[0]["robo"]}' if loc else 'não'
        concluido = f'{con[0]["t"]:.0f} s' if con else 'não'
        print(f'| {alvo} | {quando} | {erro} | {concluido} | {", ".join(falso) or "-"} |')
    outros = sorted({e['objeto'] for e in eventos if e.get('evento') in ('localizado', 'avistado')} - set(reais))
    print(f'\nLocalizados ou avistados fora do pedido: {", ".join(outros) or "nenhum"}')
    print(f'Retratados: {sum(e.get("evento") == "retratado" for e in eventos)}\n')

    publicadas = [p for p in percepcao if p.get('publicada')]
    print('| objeto | detecções publicadas | a mais de 1 m da posição real | mais perto de um distrator |')
    print('| --- | --- | --- | --- |')
    for objeto in sorted({p['objeto'] for p in publicadas}):
        ps = [p for p in publicadas if p['objeto'] == objeto]
        real = reais.get(objeto)
        longe = [p for p in ps if real is None or hypot(p['x'] - real[0], p['y'] - real[1]) > 1.0]
        dist = sorted({d for p in longe if (d := perto_de_distrator(p['x'], p['y']))})
        print(f'| {objeto} | {len(ps)} | {len(longe)} | {", ".join(dist) or "-"} |')
    ms = [p['ms'] for p in percepcao if p.get('ms') is not None]
    if ms:
        print(f'\nLatência do detector (quadros com detecção): p50 {np.percentile(ms, 50):.0f} ms, '
              f'p90 {np.percentile(ms, 90):.0f} ms, máx {max(ms):.0f} ms ({len(ms)} detecções)')


if __name__ == '__main__':
    main(*sys.argv[1:5])
