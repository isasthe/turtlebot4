"""Interpreta ordens do operador de movimento ("robot1, vá até a geladeira"), sem LLM e sem ROS.

Uma ordem de movimento não pode esperar os 3 a 30 s da LLM nem depender de um modelo de 4B.
Aqui só entram frases com nome de robô, verbo de movimento e destino reconhecível. O que
não casar segue para a LLM, como antes.
"""

import re
import unicodedata
from dataclasses import dataclass


@dataclass
class Ordem:
    tipo: str                   # 'ir' ou 'cancelar'
    robos: tuple = ()           # nomes citados; vazio em 'cancelar' significa todos em ordem
    destino: tuple = None       # ('lugar', nome) ou ('xy', x, y); None se não reconhecido
    quantidade: int = None      # robôs a mandar quando nenhum é nomeado ('todos' = TODOS)


TODOS = 99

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


def _quantidade(norma):
    """'dois robôs', 'um robô', 'todos' (e '3 robôs') sem nomear robôs. None se não houver."""
    achado = re.search(r'\b(um|uma|dois|duas|tres|todos|todas|\d+)\s+(?:os\s+)?robos?\b', norma)
    if not achado:
        achado = re.search(r'\b(todos|todas)\b', norma)
    if not achado:
        return None
    palavra = achado.group(1)
    return QUANTIDADES.get(palavra) or max(1, int(palavra))


def _destino(norma, lugares):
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
        return None
    maior = max(tamanho for tamanho, _ in achados)
    candidatos = {nome for tamanho, nome in achados if tamanho == maior}
    return ('lugar', candidatos.pop()) if len(candidatos) == 1 else None


def interpretar(texto, robos, lugares):
    """Devolve uma `Ordem` ou None, se a frase não for uma ordem de movimento.

    `robos`: nomes dos robôs da missão. `lugares`: nomes dos lugares cadastrados.
    Frases sobre a doca ("vá para a doca") ficam com a LLM, que já trata voltar e acoplar.
    """
    norma = normalizar(texto)
    citados = _robos(norma, robos)
    if any(frase in norma for frase in CANCELAR):
        return Ordem('cancelar', citados)
    if re.search(r'\bdoca', norma) or not VERBOS_IR & set(re.findall(r'[a-z]+', norma)):
        return None
    if citados:
        return Ordem('ir', citados, _destino(norma, lugares))
    quantidade = _quantidade(norma)       # sem nomes: precisa dizer quantos robôs
    if quantidade is None:
        return None
    return Ordem('ir', (), _destino(norma, lugares), quantidade)
