"""LLM central: interpreta o pedido e prioriza áreas de busca.

Usa o llama-server local (scripts/llm.sh) com saída presa a um esquema JSON.
Toda resposta é validada aqui. Se a LLM falhar, a missão segue com a regra
determinística e registra o motivo. A LLM não comanda movimento nem prazo.
"""

import json
import os
import re
import unicodedata
from urllib.error import URLError
from urllib.request import Request, urlopen

# No host: 127.0.0.1:8080. No container da simulação, sim.sh define http://isac-llm:8080.
BASE = os.environ.get('ISAC_LLM_URL', 'http://127.0.0.1:8080').rstrip('/')
URL = BASE + '/v1/chat/completions'
# `timings` da última resposta do llama-server: prompt_n é quanto do prompt foi recalculado (o resto
# veio do cache); prompt_ms e predicted_ms separam leitura e geração. Medido por missao/medir_llm.py.
ULTIMOS_TEMPOS = {}


def _normalizar(texto):
    texto = unicodedata.normalize('NFKD', texto.casefold())
    return ''.join(c for c in texto if not unicodedata.combining(c))


def _chamar(sistema, usuario, esquema, url=URL, tempo=30, max_tokens=200):
    dados = {
        'model': 'isac', 'temperature': 0, 'max_tokens': max_tokens,
        # Modelos com raciocínio (Qwen3, Qwen3.5) respondem direto; os demais ignoram.
        'chat_template_kwargs': {'enable_thinking': False},
        'messages': [{'role': 'system', 'content': sistema}, {'role': 'user', 'content': usuario}],
        'response_format': {'type': 'json_schema', 'schema': esquema},
    }
    pedido = Request(url, json.dumps(dados).encode(), {'Content-Type': 'application/json'})
    with urlopen(pedido, timeout=tempo) as resposta:
        corpo = json.load(resposta)
    ULTIMOS_TEMPOS.clear()
    ULTIMOS_TEMPOS.update(corpo.get('timings') or {})
    return json.loads(corpo['choices'][0]['message']['content'])


def aquecer(sistema, prefixo, url=URL, tempo=60):
    """Lê `sistema` e o início fixo da mensagem do usuário sem gerar quase nada, para o llama-server
    guardar esse prefixo no cache: a 1ª decisão da missão paga só a parte que muda."""
    dados = {'model': 'isac', 'max_tokens': 1, 'chat_template_kwargs': {'enable_thinking': False},
             'messages': [{'role': 'system', 'content': sistema}, {'role': 'user', 'content': prefixo}]}
    pedido = Request(url, json.dumps(dados).encode(), {'Content-Type': 'application/json'})
    with urlopen(pedido, timeout=tempo) as resposta:
        return (json.load(resposta).get('timings') or {}).get('prompt_n')


def nucleos(descricao):
    """Primeira palavra de cada nome do objeto (separados por vírgula na descrição), para o pedido
    ser reconhecido por qualquer um deles."""
    return [parte.split()[0] for parte in _normalizar(descricao).split(',') if parte.strip()]


def apoiado(texto, ident, descricao):
    """O pedido cita o id, um dos nomes do objeto ou alguma palavra de 4+ letras da descrição."""
    frase = set(re.findall(r'\w+', _normalizar(texto)))
    palavras = {ident, *nucleos(descricao)} | {p for p in re.findall(r'\w+', _normalizar(descricao)) if len(p) >= 4}
    return any(p in frase or p + 's' in frase for p in palavras)


def alvos_por_palavras(texto, catalogo):
    """Regra determinística: um objeto entra se o nome ou a descrição aparecem no pedido."""
    frase = _normalizar(texto)
    escolhidos = []
    for ident, descricao in catalogo.items():
        nomes = '|'.join(re.escape(n) for n in (_normalizar(ident), *nucleos(descricao)))
        if re.search(rf'\b({nomes})s?\b', frase):
            escolhidos.append(ident)
    return escolhidos[:4]


def interpretar_pedido(texto, catalogo, url=URL):
    """Devolve (ids dos alvos, origem). Origem é 'llm' ou 'regra: <motivo>'."""
    ids = list(catalogo)
    sistema = (
        'Você converte o pedido de busca em uma lista de objetos do catálogo. '
        'Catálogo (id: descrição): ' + '; '.join(f'{k}: {v}' for k, v in catalogo.items()) + '. '
        'Inclua só objetos pedidos, no máximo 4, sem repetir. Se nenhum for pedido, lista vazia. '
        'Retorne JSON com a chave alvos.'
    )
    esquema = {'type': 'object', 'required': ['alvos'], 'additionalProperties': False,
               'properties': {'alvos': {'type': 'array', 'maxItems': 4,
                                        'items': {'type': 'string', 'enum': ids}}}}
    try:
        saida = _chamar(sistema, texto, esquema, url)
        alvos = saida['alvos']
        if not isinstance(alvos, list) or any(a not in catalogo for a in alvos):
            raise ValueError('id fora do catálogo')
        alvos = list(dict.fromkeys(alvos))[:4]
        # Um modelo pequeno tende a escolher algo mesmo sem pedido. Descarte o que o texto não cita.
        sem_apoio = [a for a in alvos if not apoiado(texto, a, catalogo[a])]
        alvos = [a for a in alvos if a not in sem_apoio]
        if not alvos:
            raise ValueError(f'nenhum alvo citado no pedido (LLM sugeriu {sem_apoio})')
        return alvos, 'llm'
    except (URLError, TimeoutError, OSError, ValueError, KeyError, IndexError, TypeError) as erro:
        return alvos_por_palavras(texto, catalogo), f'regra: {erro}'


def priorizar_areas(pedido, areas, situacao, url=URL):
    """Ordena as áreas de busca. `areas` é {nome: texto curto}; devolve lista ou levanta erro."""
    nomes = list(areas)
    sistema = (
        'Você coordena três robôs que buscam objetos num mapa conhecido. '
        'Ordene as áreas da mais para a menos promissora, considerando o pedido, '
        'o que já foi visitado e onde os robôs estão. Use cada nome uma vez. '
        'Retorne JSON com as chaves ordem e motivo (uma frase).'
    )
    usuario = json.dumps({'pedido': pedido, 'areas': areas, 'situacao': situacao}, ensure_ascii=False)
    esquema = {'type': 'object', 'required': ['ordem', 'motivo'], 'additionalProperties': False,
               'properties': {'ordem': {'type': 'array', 'minItems': 1, 'maxItems': len(nomes),
                                        'items': {'type': 'string', 'enum': nomes}},
                              'motivo': {'type': 'string', 'maxLength': 200}}}
    saida = _chamar(sistema, usuario, esquema, url)
    ordem = list(dict.fromkeys(a for a in saida['ordem'] if a in areas))
    if not ordem:
        raise ValueError('ordem vazia')
    return ordem, str(saida['motivo'])[:200]


def classificar_comando(texto, catalogo, robos, lugares, url=URL, tempo=20):
    """Comando do operador no formato de ordem.classificar (passo 2b): a LLM só classifica; o código verifica e age.
    `lugares`: nome -> {'descricao', 'apelidos'}. Levanta erro se a saída não servir (quem chama cai nas regras)."""
    from missao.ordem import INTENCOES
    nomes_lugar = list(lugares)
    sistema = (
        'Você classifica um comando do operador de uma busca de objetos com robôs. Não execute nada.\n'
        'Catálogo (id: nomes): ' + '; '.join(f'{k}: {v}' for k, v in catalogo.items()) + '.\n'
        'Robôs: ' + ', '.join(robos) + '.\n'
        'Lugares (id: descrição e apelidos): ' + '; '.join(
            f"{n}: {d.get('descricao', n)}" + (f" ({', '.join(d.get('apelidos', ()))})" if d.get('apelidos') else '')
            for n, d in lugares.items()) + '.\n'
        'Intenções:\n'
        '- adicionar: buscar objetos do catálogo (objetos).\n'
        '- remover: deixar de buscar objetos (objetos). "Só X" ou "apenas X": X vai em manter, o resto sai.\n'
        '- trocar: buscar um objeto no lugar de outro (objetos = o novo, sai = o antigo).\n'
        '- ir: robôs vão a um lugar (robos, lugar). robos vazio = todos ou não nomeados.\n'
        '- parar: robôs param onde estão. doca: voltam para a doca/base. cancelar: cancelam a ordem dada.\n'
        '- pergunta: pergunta sobre estado, posição, tempo, cor ou o que foi achado.\n'
        '- fora_do_escopo: pede para buscar algo que não está no catálogo (desconhecido = o nome).\n'
        '- outro: nenhuma das anteriores.\n'
        '"Parar de procurar X" é remover, não parar. Inclua só intencao e os campos dessa intenção; omita os outros.\n'
        'Exemplos: "procure a bola" -> {"intencao":"adicionar","objetos":["bola"]}; '
        '"robot1, vá para a sala leste" -> {"intencao":"ir","robos":["robot1"],"lugar":"sala_leste"}; '
        '"busque o gato" -> {"intencao":"fora_do_escopo","desconhecido":"gato"}.')
    esquema = {'type': 'object', 'additionalProperties': False,
               'required': ['intencao'],      # o resto é opcional: menos tokens gerados (16 tokens/s no 2B, 14/12)
               'properties': {
                   'intencao': {'type': 'string', 'enum': list(INTENCOES)},
                   'objetos': {'type': 'array', 'maxItems': 4, 'items': {'type': 'string', 'enum': list(catalogo)}},
                   'manter': {'type': 'array', 'maxItems': 4, 'items': {'type': 'string', 'enum': list(catalogo)}},
                   'sai': {'type': 'string', 'enum': ['', *catalogo]},
                   'robos': {'type': 'array', 'maxItems': len(robos), 'items': {'type': 'string', 'enum': list(robos)}},
                   'lugar': {'type': 'string', 'enum': ['', *nomes_lugar]},
                   'desconhecido': {'type': 'string', 'maxLength': 30}}}
    c = {'objetos': [], 'manter': [], 'sai': '', 'robos': [], 'lugar': '', 'desconhecido': '',
         **_chamar(sistema, texto, esquema, url, tempo=tempo, max_tokens=120)}
    if c.get('intencao') not in INTENCOES:
        raise ValueError(f"intenção inválida: {c.get('intencao')}")
    if set(c['robos']) >= set(robos):       # todos os robôs = nenhum nomeado (mesma convenção do ordem.classificar)
        c['robos'] = []
    # Verificação do código (ADR-002): objeto sem apoio no texto sai (modelo pequeno inventa); robô e lugar já vêm do enum.
    for campo in ('objetos', 'manter'):
        c[campo] = [o for o in dict.fromkeys(c.get(campo) or []) if apoiado(texto, o, catalogo[o])]
    if c.get('sai') and not apoiado(texto, c['sai'], catalogo[c['sai']]):
        c['sai'] = ''
    if c['intencao'] == 'fora_do_escopo' and alvos_por_palavras(texto, catalogo) and not c.get('desconhecido'):
        raise ValueError('fora_do_escopo com objeto do catálogo citado')
    return c
