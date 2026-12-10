"""Mede a latência da LLM central: tokens de cada campo do prompt e resumo de uma avaliação.

Para comparar as técnicas de latência uma de cada vez (docs/roberto_sugestoes.md, seção 1), com o
llama-server no ar (scripts/llm.sh). Uso, no container, com --network host:
  python3 missao/medir_llm.py tokens missao/config/lab-sim.yaml
      tokens de SISTEMA, MISSAO e de cada campo do ESTADO no início de uma missão (POST /tokenize)
  python3 missao/medir_llm.py resumo logs/llm/llm-base-avaliar.json [outro.json ...]
      por arquivo do avaliar.py --json: mediana e p90 do tempo de cada decisão, tokens recalculados
      (prompt_n: o que o cache não aproveitou), objetos, cobertura e recusas por cenário
"""

import argparse
import json
import statistics
import sys
from pathlib import Path
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from missao import llm  # noqa: E402
from missao import logica as L  # noqa: E402
from missao import orquestrador as O  # noqa: E402
from missao.config import carregar_config  # noqa: E402


def contar(texto):
    pedido = Request(llm.BASE + '/tokenize', json.dumps({'content': texto}).encode(),
                     {'Content-Type': 'application/json'})
    with urlopen(pedido, timeout=30) as resposta:
        return len(json.load(resposta)['tokens'])


def tokens(config):
    cfg = carregar_config(config, aceitar_provisorio=True)
    ids = list(cfg.catalogo)[:4]
    m = L.Missao.criar(cfg, cfg.areas(), ids)
    m.pedido = 'Encontrem ' + ', '.join(cfg.catalogo[i] for i in ids) + '.'
    for r in m.robos.values():
        r.pose = r.doca
    ctx = O.contexto(m, 0.0, cfg.descricoes(), ['início da missão'], [])
    compacto = {'ensure_ascii': False, 'separators': (',', ':')}
    print(f'{"SISTEMA":<28}{contar(O.SISTEMA):>6}')
    print(f'{"MISSAO":<28}{contar(json.dumps(ctx["missao"], **compacto)):>6}')
    for campo, valor in ctx['estado'].items():
        print(f'{"ESTADO." + campo:<28}{contar(json.dumps({campo: valor}, **compacto)):>6}')
    sistema, usuario = O.mensagens(ctx)
    print(f'{"sistema + MISSAO":<28}{contar(sistema):>6}')
    print(f'{"mensagem do usuário":<28}{contar(usuario):>6}')


def percentil(valores, p):
    valores = sorted(valores)
    return valores[min(len(valores) - 1, int(round(p * (len(valores) - 1))))] if valores else float('nan')


def resumo(arquivos):
    print(f'{"arquivo":<36}{"decisões":>9}{"med s":>7}{"p90 s":>7}{"med prompt_n":>13}{"objetos":>8}'
          f'{"cobert.":>8}{"recusas":>8}')
    for arquivo in arquivos:
        lista = json.loads(Path(arquivo).read_text())['resultados'].get('llm', [])
        decisoes = [d for r in lista for d in r.get('llm', [])]
        segundos = [d['segundos'] for d in decisoes]
        prompt = [d['prompt_n'] for d in decisoes if d.get('prompt_n') is not None]
        media = lambda chave: statistics.mean(r[chave] for r in lista) if lista else float('nan')  # noqa: E731
        print(f'{Path(arquivo).name:<36}{len(decisoes):>9}{statistics.median(segundos) if segundos else 0:>7.1f}'
              f'{percentil(segundos, 0.9):>7.1f}{statistics.median(prompt) if prompt else 0:>13.0f}'
              f'{media("concluidos"):>8.2f}{media("cobertura") * 100:>7.0f}%{media("recusas"):>8.1f}')


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest='modo', required=True)
    sub.add_parser('tokens').add_argument('config')
    sub.add_parser('resumo').add_argument('arquivos', nargs='+')
    args = parser.parse_args()
    tokens(args.config) if args.modo == 'tokens' else resumo(args.arquivos)


if __name__ == '__main__':
    main()
