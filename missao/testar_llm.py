"""Banco de testes da LLM central. Compara modelos com as mesmas perguntas.

Uso, com o servidor de scripts/llm.sh no ar:
    python3 missao/testar_llm.py missao/config/maze.yaml

Mede acerto na interpretação de pedidos (lista exata de alvos), validade da
ordenação de áreas e latência. A validação de missao/llm.py continua ativa,
então o resultado mostra o que a missão receberia de fato.
"""

import argparse
import json
import statistics
import sys
import time
from pathlib import Path
from urllib.request import urlopen

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from missao import llm  # noqa: E402
from missao.config import carregar_config  # noqa: E402

PEDIDOS = [
    ('Encontre a garrafa amarela, a caixa vermelha, a mochila azul e o cone laranja',
     {'garrafa', 'caixa', 'mochila', 'cone'}),
    ('Procurem a bola verde e a caneca', {'bola', 'caneca'}),
    ('quero que achem aquela garrafa de tampa preta', {'garrafa'}),
    ('Ache o guarda-chuva', set()),
    ('Busque a mochila e depois a caixa; ignore o cone', {'mochila', 'caixa'}),
    ('Localizem o objeto vermelho de papelão e o laranja de sinalização', {'caixa', 'cone'}),
    ('Preciso da caneca branca, da bola e da garrafa', {'caneca', 'bola', 'garrafa'}),
    ('Não procurem nada agora', set()),
    ('Encontrem tudo que for azul ou verde', {'mochila', 'bola'}),
    ('cadê a garrafa? e a mochila também', {'garrafa', 'mochila'}),
]

SITUACAO = {'robos': {'robot1': [-4.0, 2.0], 'robot2': [5.0, -2.0], 'robot3': [0.5, 0.5]},
            'objetos': {'garrafa': 'localizado', 'caixa': 'nao_encontrado'},
            'tempo_restante_s': 410}


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('config')
    parser.add_argument('--saida', help='Grava o resultado em JSON')
    args = parser.parse_args()
    cfg = carregar_config(args.config, aceitar_provisorio=True)
    with urlopen('http://127.0.0.1:8080/v1/models', timeout=10) as r:
        modelo = json.load(r)['data'][0].get('id', '?')
    try:
        with urlopen('http://127.0.0.1:8080/props', timeout=10) as r:
            modelo = Path(json.load(r).get('model_path', modelo)).name
    except OSError:
        pass

    acertos, tempos, linhas = 0, [], []
    llm.interpretar_pedido('Encontre a bola', cfg.catalogo)   # aquecimento
    for texto, esperado in PEDIDOS:
        t = time.monotonic()
        alvos, origem = llm.interpretar_pedido(texto, cfg.catalogo)
        tempos.append(time.monotonic() - t)
        ok = set(alvos) == esperado
        acertos += ok
        linhas.append({'pedido': texto, 'esperado': sorted(esperado), 'obtido': alvos, 'origem': origem, 'ok': ok})
        print(f'{"OK " if ok else "ERRO"} {tempos[-1]:4.1f}s {alvos} ({origem[:40]}) | {texto}', flush=True)

    areas = {nome: f'{len(p)} pontos' for nome, p in cfg.areas().items()}
    validas, t_areas = 0, []
    for _ in range(3):
        t = time.monotonic()
        try:
            ordem, motivo = llm.priorizar_areas(PEDIDOS[0][0], areas, SITUACAO)
            validas += set(ordem) <= set(areas) and len(ordem) > 0
            print(f'áreas {time.monotonic() - t:4.1f}s {ordem} | {motivo[:90]}', flush=True)
        except Exception as erro:
            print(f'áreas ERRO {erro}', flush=True)
        t_areas.append(time.monotonic() - t)

    resumo = {'modelo': modelo, 'interpretacao': f'{acertos}/{len(PEDIDOS)}',
              'latencia_mediana_s': round(statistics.median(tempos), 2),
              'areas_validas': f'{validas}/3', 'latencia_areas_s': round(statistics.median(t_areas), 2)}
    print(json.dumps(resumo, ensure_ascii=False))
    if args.saida:
        Path(args.saida).write_text(json.dumps({'resumo': resumo, 'casos': linhas}, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
