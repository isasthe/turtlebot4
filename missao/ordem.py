"""Interpreta ordens do operador ("robot1, vá até a geladeira", "procure também a caneca"),
sem LLM e sem ROS.

Uma ordem de movimento não pode esperar os 3 a 30 s da LLM nem depender de um modelo de 4B.
Aqui só entram frases com nome de robô, verbo de movimento e destino reconhecível. O que
não casar segue para a LLM, como antes.
"""

import re
import unicodedata
from dataclasses import dataclass


@dataclass
class Ordem:
    tipo: str                   # 'ir', 'cancelar', 'doca' ou 'parar'
    robos: tuple = ()           # nomes citados; vazio em 'cancelar', 'doca' e 'parar' significa todos
    destino: tuple = None       # ('lugar', nome), ('xy', x, y) ou ('objeto', id); None se não reconhecido
    quantidade: int = None      # robôs a mandar quando nenhum é nomeado ('todos' = TODOS)


@dataclass
class Pedido:
    """Pedido de busca feito durante a missão."""
    objetos: tuple              # ids do catálogo a acrescentar
    substituir: str = None      # id que sai da missão, se o operador indicou
    quantidade: int = None      # robôs a redirecionar; None = 1
    robos: tuple = ()           # robôs nomeados pelo operador
    lugar: str = None           # lugar cadastrado dado como pista


@dataclass
class Pergunta:
    """Pergunta de estado ("robot2, onde você está?", "quanto tempo falta?"), respondida pelo código."""
    robos: tuple = ()           # robôs citados; vazio = todos


TODOS = 99
EXECUTADO = 'já executado por ordem do operador: '   # motivo que avisa a LLM
VOLTAR = {'volte', 'voltem', 'voltar', 'retorne', 'retornem', 'retornar', 'recolha', 'recolham'}
PARAR = {'pare', 'parem', 'parar', 'pause', 'pausem', 'pausar'}
PLURAL = {'voltem', 'retornem', 'vao', 'parem', 'pausem', 'sigam', 'todos', 'todas', 'recolham'}
# Perguntas sobre o estado: o código responde na hora, com a posição e a fase reais.
ESTADO = re.compile(r'\b(onde|fazendo|falta|faltam|status|situacao|posicao|como (?:esta|estao)|'
                    r'quanto tempo|tempo restante|quais objetos|o que (?:ja )?(?:achou|acharam|encontr))')
BUSCAR = {'busque', 'busquem', 'buscar', 'procure', 'procurem', 'procurar', 'encontre', 'encontrem',
          'ache', 'achem', 'localize', 'localizem'}

VERBOS_IR = {'va', 'vai', 'ir', 'mande', 'mandar', 'leve', 'levar', 'siga', 'seguir', 'dirija',
             'dirigir', 'enviem', 'envie', 'vao', 'vamos'}
QUANTIDADES = {'um': 1, 'uma': 1, 'dois': 2, 'duas': 2, 'tres': 3, 'todos': TODOS, 'todas': TODOS}
CANCELAR = ('cancele a ordem', 'cancelar a ordem', 'cancela a ordem', 'cancele as ordens',
            'abandone a ordem', 'volte a operacao', 'volte para a operacao', 'retome a operacao',
            'retome a missao', 'volte a missao', 'volte para a missao')
NUM = r'(-?\d+(?:[.,]\d+)?)'
XY = [re.compile(rf'\bx\s*[=:]?\s*{NUM}\D+?\by\s*[=:]?\s*{NUM}'),
      re.compile(rf'\(\s*{NUM}\s*[,;]\s*{NUM}\s*\)')]


def normalizar(texto):
    texto = unicodedata.normalize('NFKD', texto.casefold())
    return ''.join(c for c in texto if not unicodedata.combining(c))


def _robos(norma, robos):
    citados = []
    for n in re.findall(r'\brobot?\s*(\d+)\b', norma):
        nome = f'robot{n}'
        if nome in robos and nome not in citados:
            citados.append(nome)
    return tuple(citados)


def _quantidade(norma, solto=True):
    """'dois robôs', 'um robô', 'todos' (e '3 robôs') sem nomear robôs. None se não houver."""
    achado = re.search(r'\b(um|uma|dois|duas|tres|todos|todas|\d+)\s+(?:os\s+)?robos?\b', norma)
    if not achado and solto:                # 'todos' sozinho só vale em ordem de ir
        achado = re.search(r'\b(todos|todas)\b', norma)
    if not achado:
        return None
    palavra = achado.group(1)
    return QUANTIDADES.get(palavra) or max(1, int(palavra))


def _destino(norma, lugares, catalogo=None):
    """Coordenadas, lugar cadastrado ou, por último, um objeto do catálogo ("vá até a mochila")."""
    for padrao in XY:
        achado = padrao.search(norma)
        if achado:
            return 'xy', *(float(v.replace(',', '.')) for v in achado.groups())
    achados = []
    for nome in lugares:
        for variante in {normalizar(nome), normalizar(nome).replace('_', ' ')}:
            if re.search(rf'(?<!\w){re.escape(variante)}(?!\w)', norma):
                achados.append((len(variante), nome))
    if not achados:
        objetos = _ids(norma, catalogo) if catalogo else []
        return ('objeto', objetos[0]) if len(objetos) == 1 else None
    maior = max(tamanho for tamanho, _ in achados)
    candidatos = {nome for tamanho, nome in achados if tamanho == maior}
    return ('lugar', candidatos.pop()) if len(candidatos) == 1 else None


def interpretar(texto, robos, lugares, catalogo=None):
    """Devolve uma `Ordem` ou None, se a frase não for uma ordem de movimento.

    `robos`: nomes dos robôs da missão. `lugares`: nomes dos lugares cadastrados. `catalogo`
    (id → descrição): permite um objeto como destino ("robot1, vá até a mochila").
    "robot2, vá para a doca" e "voltem para as docas" viram `doca`; "robot1, pare" vira `parar`.
    Sem robô citado, `doca` e `parar` só valem no plural ("voltem", "parem", "todos").
    """
    norma = normalizar(texto)
    citados = _robos(norma, robos)
    palavras = set(re.findall(r'[a-z]+', norma))
    if any(frase in norma for frase in CANCELAR):
        return Ordem('cancelar', citados)
    if re.search(r'\bdocas?\b', norma):
        if not (VERBOS_IR | VOLTAR) & palavras:
            return None
        if citados or PLURAL & palavras:
            return Ordem('doca', citados)
        return None
    if PARAR & palavras and not VERBOS_IR & palavras:
        if citados or PLURAL & palavras:
            return Ordem('parar', citados)
        return None
    if not VERBOS_IR & palavras:
        return None
    if citados:
        return Ordem('ir', citados, _destino(norma, lugares, catalogo))
    quantidade = _quantidade(norma)       # sem nomes: precisa dizer quantos robôs
    if quantidade is None:
        return None
    return Ordem('ir', (), _destino(norma, lugares, catalogo), quantidade)


def interpretar_pergunta(texto, robos):
    """`Pergunta` se a frase pergunta pelo estado (onde está, o que faz, quanto falta), senão None.
    Também casa com o trecho de pergunta de uma frase mista ("robot1, onde está? vá para a doca")."""
    norma = normalizar(texto)
    if not ESTADO.search(norma):
        return None
    if '?' not in texto and not re.match(r'\s*(robot?\s*\d+\W*)?(onde|o que|quanto|qual|quais|como|status)', norma):
        return None
    return Pergunta(_robos(norma, robos))


def _ids(texto, catalogo):
    from missao.llm import alvos_por_palavras
    return alvos_por_palavras(texto, catalogo)


def interpretar_pedido(texto, robos, lugares, catalogo):
    """Pedido de busca no meio da missão ("procure também a caneca com dois robôs", "troque a
    garrafa pela caneca"), ou None. Pergunta ("onde está a garrafa?") não é pedido."""
    norma = normalizar(texto)
    palavras = set(re.findall(r'[a-z]+', norma))
    troca = re.search(r'\b(?:troque|trocar|substitua|substituir)\s+(?:o|a|os|as)?\s*(\w+)\s+'
                      r'(?:por|pelo|pela|pelos|pelas)\s+(?:o|a|os|as)?\s*(\w+)', norma)
    no_lugar = re.search(r'\b(?:no lugar|em vez|ao inves)\s+d[aeo]s?\s+(\w+)', norma)
    if '?' in texto or not (troca or BUSCAR & palavras):
        return None
    sai, objetos = None, _ids(texto, catalogo)
    if troca:
        saidas, entradas = _ids(troca.group(1), catalogo), _ids(troca.group(2), catalogo)
        sai, objetos = (saidas or [None])[0], entradas
    elif no_lugar:
        saidas = _ids(no_lugar.group(1), catalogo)
        sai = saidas[0] if saidas else None
        objetos = [o for o in objetos if o != sai]
    if not objetos:
        return None
    destino = _destino(norma, lugares)
    return Pedido(tuple(objetos), sai, _quantidade(norma, solto=False), _robos(norma, robos),
                  destino[1] if destino and destino[0] == 'lugar' else None)
