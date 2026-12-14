"""Banco de testes da LLM central. Compara modelos com as mesmas perguntas.

Uso, com o servidor de scripts/llm.sh no ar:
    python3 missao/testar_llm.py missao/config/maze.yaml
    python3 missao/testar_llm.py --comandos [missao/config/banco-comandos.yaml] [--repeticoes 3]
      comandos do operador nos dois modos do ADR-002: codigo-primeiro (regras; o que elas não entendem vai à LLM)
      e llm-primeiro (a LLM classifica tudo; o código verifica e é a segunda opção). Critério: LL11 e LL13.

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


# Campos do gabarito que valem para cada intenção (banco-comandos.yaml).
CAMPOS = {'adicionar': ('objetos',), 'remover': ('objetos', 'manter'), 'trocar': ('objetos', 'sai'),
          'ir': ('robos', 'lugar'), 'parar': ('robos',), 'doca': ('robos',), 'cancelar': ('robos',)}


def confere(caso, obtido):
    """O comando classificado bate com o gabarito em todos os campos que valem para a intenção esperada."""
    if not obtido or obtido.get('intencao') != caso['intencao']:
        return False
    for campo in CAMPOS.get(caso['intencao'], ()):
        esperado, veio = caso.get(campo, [] if campo != 'lugar' and campo != 'sai' else ''), obtido.get(campo)
        if (set(esperado) != set(veio or [])) if isinstance(esperado, list) else (esperado != (veio or '')):
            return False
    return True


def comandos(caminho, repeticoes, saida=None, modos=('codigo-primeiro', 'llm-primeiro')):
    import yaml
    from missao import ordem
    banco = yaml.safe_load(Path(caminho).read_text())
    cfg = carregar_config(banco['config'], aceitar_provisorio=True)
    robos = [r.nome for r in cfg.robos]
    modelo = nome_do_modelo()
    llm.classificar_comando('procure a bola', cfg.catalogo, robos, cfg.lugares)    # aquecimento (cache do prompt)
    resultado = {}
    for modo in modos:
        acertos, tempos, so_llm, casos = 0, [], [0, 0], []
        for caso in banco['casos']:
            for _ in range(repeticoes):
                t = time.monotonic()
                origem = 'codigo'
                obtido = ordem.classificar(caso['texto'], robos, cfg.lugares, cfg.catalogo) if modo == 'codigo-primeiro' else None
                if obtido is None:
                    try:
                        obtido, origem = llm.classificar_comando(caso['texto'], cfg.catalogo, robos, cfg.lugares), 'llm'
                        so_llm[0] += confere(caso, obtido)
                    except Exception as erro:   # llm-primeiro: o código é a segunda opção
                        obtido, origem = None, f'falha: {str(erro)[:40]}'
                    so_llm[1] += 1
                    if obtido is None and modo == 'llm-primeiro':
                        obtido, origem = ordem.classificar(caso['texto'], robos, cfg.lugares, cfg.catalogo), 'codigo (2ª opção)'
                tempos.append(time.monotonic() - t)
                ok = confere(caso, obtido)
                acertos += ok
            casos.append({'texto': caso['texto'], 'ok': ok, 'origem': origem, 'obtido': obtido})
            if not ok:
                print(f'  {modo} ERRO ({origem}) {caso["texto"]!r}: {obtido}', flush=True)
        total = len(banco['casos']) * repeticoes
        resultado[modo] = {'acerto': f'{acertos}/{total}', 'acerto_pct': round(100 * acertos / total, 1),
                           'mediana_s': round(statistics.median(tempos), 3), 'p90_s': round(sorted(tempos)[int(0.9 * len(tempos))], 3),
                           'so_llm': f'{so_llm[0]}/{so_llm[1]}'}
        print(json.dumps({'modelo': modelo, 'modo': modo, **resultado[modo]}, ensure_ascii=False), flush=True)
        resultado[modo]['casos'] = casos
    if saida:
        Path(saida).write_text(json.dumps({'modelo': modelo, **resultado}, ensure_ascii=False, indent=1))


def nome_do_modelo():
    with urlopen(llm.BASE + '/v1/models', timeout=10) as r:
        modelo = json.load(r)['data'][0].get('id', '?')
    try:
        with urlopen(llm.BASE + '/props', timeout=10) as r:
            modelo = Path(json.load(r).get('model_path', modelo)).name
    except OSError:
        pass
    return modelo


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('config', nargs='?', default='missao/config/maze.yaml')
    parser.add_argument('--saida', help='Grava o resultado em JSON')
    parser.add_argument('--comandos', nargs='?', const='missao/config/banco-comandos.yaml',
                        help='Banco de comandos do operador (passo 2b)')
    parser.add_argument('--repeticoes', type=int, default=3)
    parser.add_argument('--modos', default='codigo-primeiro,llm-primeiro')
    args = parser.parse_args()
    if args.comandos:
        return comandos(args.comandos, args.repeticoes, args.saida, args.modos.split(','))
    cfg = carregar_config(args.config, aceitar_provisorio=True)
    modelo = nome_do_modelo()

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
