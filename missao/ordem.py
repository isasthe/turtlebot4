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
class Remocao:
    """Pedido para deixar de buscar objetos ("esqueça o urso", "encontre só a garrafa")."""
    objetos: tuple = ()         # ids citados com um gatilho de REMOVER
    so: tuple = ()              # "só/somente/apenas X": os outros objetos não concluídos saem
    resto: str = ''             # trechos da frase que não são remoção ("e encontre a garrafa")


@dataclass
class Pergunta:
    """Pergunta de estado ("robot2, onde você está?", "quanto tempo falta?"), respondida pelo código."""
    robos: tuple = ()           # robôs citados; vazio = todos


TODOS = 99
EXECUTADO = 'já executado por ordem do operador: '   # motivo que avisa a LLM
VOLTAR = {'volte', 'voltem', 'voltar', 'volta', 'retorne', 'retornem', 'retornar', 'retorna', 'recolha', 'recolham'}
# Onde o robô acopla: "doca", e como o operador também diz (15/12: "robot2 volta pra base", "robô três, volta pra casa").
DOCA = re.compile(r'\b(docas?|base|casa)\b')
RECOLHER = {'recolha', 'recolham', 'recolher'}     # "recolham os robôs": todos à doca, sem citar a doca
NUMEROS = {'um': 1, 'dois': 2, 'tres': 3}         # "robô dois"

PARAR = {'pare', 'parem', 'parar', 'pause', 'pausem', 'pausar'}
PLURAL = {'voltem', 'retornem', 'vao', 'parem', 'pausem', 'sigam', 'todos', 'todas', 'recolham'}
# Perguntas sobre o estado: o código responde na hora, com a posição e a fase reais.
ESTADO = re.compile(r'\b(onde|fazendo|falta|faltam|status|situacao|posicao|como (?:esta|estao)|'
                    r'quanto tempo|tempo restante|quais objetos|o que (?:ja )?(?:achou|acharam|encontr)|'
                    r'qual (?:e )?a cor|que cor|cor d[aeo]s?)')
BUSCAR = {'busque', 'busquem', 'buscar', 'procure', 'procurem', 'procurar', 'encontre', 'encontrem',
          'ache', 'achem', 'localize', 'localizem'}

# Deixar de buscar (apresentação de 11/12: "esqueca o urso" virou pedido de adicionar, e "parem de
# procurar o urso" virava `parar` de todos). Conferidos antes de PARAR.
REMOVER = re.compile(r'\b(esquec[ae]m?|(?:pare|parem|deixe|deixem|para) de (?:procurar|buscar)|'
                     r'nao (?:precisa|precisam|precisa mais|precisam mais) (?:de )?(?:procurar|buscar|achar)?|'
                     r'tire[m]?|retire[m]?|remova[m]?|desista[m]? d[aeo]s?|ignore[m]?|'
                     r'cancele[m]? a busca)\b')
SO = re.compile(r'\b(so|somente|apenas)\b')
# Palavras que podem vir depois de "busque" sem ser objeto ("busquem de novo", "procurem melhor").
ARTIGOS = {'o', 'a', 'os', 'as', 'um', 'uma', 'uns', 'umas', 'tambem', 'agora', 'mais', 'ainda', 'me', 'pra', 'para',
           'de', 'do', 'da', 'novo', 'denovo', 'melhor', 'rapido', 'logo', 'la', 'aqui', 'ali', 'isso', 'isto', 'ele',
           'ela', 'eles', 'elas', 'tudo', 'todos', 'todas', 'objeto', 'objetos', 'outro', 'outra', 'mesmo', 'mesma',
           'sim', 'por', 'favor', 'so', 'somente', 'apenas', 'que', 'faltam', 'falta', 'restante', 'restantes'}

VERBOS_IR = {'va', 'vai', 'ir', 'mande', 'mandar', 'leve', 'levar', 'siga', 'seguir', 'dirija',
             'dirigir', 'enviem', 'envie', 'vao', 'vamos'}
# Destino dito depois do verbo ("robot1, vá para o teatro" → "teatro"; "mande dois robôs até a sala do fundo" →
# "sala do fundo"). Só serve para nomear, na resposta, um lugar que não existe.
CITADO = re.compile(r'\b(?:' + '|'.join(sorted(VERBOS_IR)) + r')\b(?:\s+[a-z0-9]+){0,3}?\s+(?:ate|para|pra|pro|ao)\s+'
                    r'(?:(?:o|a|os|as)\s+)?([a-z0-9]+(?:\s+(?:de|do|da|dos|das)\s+[a-z0-9]+)?)')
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
    for n in re.findall(r'\brobot?\s*(\d+|um|dois|tres)\b', norma):
        nome = f'robot{NUMEROS.get(n, n)}'
        if nome in robos and nome not in citados:
            citados.append(nome)
    return tuple(citados)


def _quantidade(norma, solto=True):
    """'dois robôs', 'um robô', 'todos' (e '3 robôs') sem nomear robôs. None se não houver."""
    achado = re.search(r'\b(um|uma|dois|duas|tres|todos|todas|\d+)\s+(?:os\s+)?robos?\b', norma)
    if not achado and re.search(r'\b(?:os|as) robos\b', norma):   # "mande os robôs para…" = todos
        return TODOS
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
        apelidos = lugares[nome].get('apelidos', ()) if isinstance(lugares, dict) else ()
        for variante in {normalizar(nome), normalizar(nome).replace('_', ' '), *map(normalizar, apelidos)}:
            if re.search(rf'(?<!\w){re.escape(variante)}(?!\w)', norma):
                achados.append((len(variante), nome))
    if not achados:
        objetos = _ids(norma, catalogo) if catalogo else []
        return ('objeto', objetos[0]) if len(objetos) == 1 else None
    maior = max(tamanho for tamanho, _ in achados)
    candidatos = {nome for tamanho, nome in achados if tamanho == maior}
    return ('lugar', candidatos.pop()) if len(candidatos) == 1 else None


def lugar_inexistente(texto, lugares, catalogo=None):
    """Nome do destino de uma ordem de ir que não é lugar cadastrado, objeto nem coordenada, ou None.
    17/12: "vá para o teatro" foi à LLM, estourou 10 s, e a resposta "Não mudei nada" veio 31 s depois.
    Se alguma palavra da frase apoia um lugar (o mesmo teste que o código aplica à saída da LLM), devolve None
    e a LLM resolve ("vá para o lab" → laboratório)."""
    from missao.llm import lugar_apoiado
    norma = normalizar(texto)
    achado = CITADO.search(norma)
    if not achado or _destino(norma, lugares, catalogo) is not None:
        return None
    if any(lugar_apoiado(texto, nome, dados) for nome, dados in lugares.items()):
        return None
    return achado.group(1)


def interpretar(texto, robos, lugares, catalogo=None):
    """Devolve uma `Ordem` ou None, se a frase não for uma ordem de movimento.

    `robos`: nomes dos robôs da missão. `lugares`: nomes dos lugares cadastrados. `catalogo`
    (id → descrição): permite um objeto como destino ("robot1, vá até a mochila").
    "robot2, vá para a doca" e "voltem para as docas" viram `doca`; "robot1, pare" vira `parar`.
    Sem robô citado, `doca` e `parar` só valem no plural ("voltem", "parem", "todos"), a não ser que a missão
    tenha um robô só: aí "volte para a doca" não é ambíguo (14/12, rodada só com o robot1).
    """
    norma = normalizar(texto)
    citados = _robos(norma, robos)
    palavras = set(re.findall(r'[a-z]+', norma))
    sozinho = len(robos) == 1
    if any(frase in norma for frase in CANCELAR):
        return Ordem('cancelar', citados)
    if RECOLHER & palavras and not citados:
        return Ordem('doca', ())
    if DOCA.search(norma):
        # "todos para a doca" não tem verbo: a preposição basta quando a frase diz a quem (nome ou plural).
        if not (VERBOS_IR | VOLTAR) & palavras and not ({'para', 'pra', 'pro'} & palavras and (citados or PLURAL & palavras)):
            return None
        if citados or PLURAL & palavras or sozinho:
            return Ordem('doca', citados)
        return None
    if PARAR & palavras and not VERBOS_IR & palavras:
        if citados or PLURAL & palavras or sozinho:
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
    if '?' not in texto and not re.match(r'\s*(robot?\s*\d+\W*)?(onde|o que|quanto|qual|quais|como|status|que cor)', norma):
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
    if 'nao' in palavras:       # "não procurem mais o cubo" não é pedido de busca (15/12): fica com a LLM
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


def _oracoes(norma):
    """Divide a frase em orações por vírgula, ponto e vírgula, " e " e " mas ". Oração sem verbo próprio
    ("esqueça o urso e a bola") herda o tipo da anterior: devolve [(tipo, texto)], tipo 'remover' ou 'outro'."""
    saida, tipo = [], 'outro'
    for parte in re.split(r'[,;.]|\s+e\s+|\s+mas\s+', norma):
        parte = parte.strip()
        if not parte:
            continue
        palavras = set(re.findall(r'[a-z]+', parte))
        if REMOVER.search(parte):
            tipo = 'remover'
        elif (BUSCAR | VERBOS_IR | PARAR | VOLTAR) & palavras:
            tipo = 'outro'
        saida.append((tipo, parte))
    return saida


def interpretar_remocao(texto, catalogo):
    """`Remocao` se a frase pede para deixar de buscar objetos do catálogo, senão None.
    "parem de procurar o urso" remove o urso (não para os robôs); "encontre só a garrafa" mantém só a garrafa."""
    norma = normalizar(texto)
    if '?' in texto:
        return None
    remover, so, resto = [], [], []
    for tipo, parte in _oracoes(norma):
        ids = _ids(parte, catalogo)
        if tipo == 'remover' and ids:
            remover += [i for i in ids if i not in remover]
        else:
            if SO.search(parte) and BUSCAR & set(re.findall(r'[a-z]+', parte)) and ids:
                so += [i for i in ids if i not in so]
            resto.append(parte)
    if not remover and not so:
        return None
    return Remocao(tuple(remover), tuple(so), ' e '.join(resto))


def fora_do_catalogo(texto, catalogo, lugares=()):
    """Termos pedidos para busca que não casam com o catálogo ("busque o cachorrinho" → ['cachorrinho']).
    Só olha o que vem depois de um verbo de BUSCAR; lugares e robôs citados não contam."""
    norma = normalizar(texto)
    achado = re.search(r'\b(?:' + '|'.join(sorted(BUSCAR)) + r')\b(.*)', norma)
    if not achado or '?' in texto:
        return []
    trecho = re.split(r'\b(?:no|na|nos|nas|perto|com|em|pelo|pela|ate)\b', achado.group(1))[0]
    desconhecidos = []
    for parte in re.split(r',|\s+e\s+', trecho):
        palavras = [p for p in re.findall(r'[a-z]+', parte) if p not in ARTIGOS]
        if not palavras or _ids(parte, catalogo) or palavras[0] in ('robot', 'robo', 'robos'):
            continue
        if _destino(parte, lugares) is not None:
            continue
        desconhecidos.append(palavras[0])
    return desconhecidos


INTENCOES = ('adicionar', 'remover', 'trocar', 'ir', 'parar', 'doca', 'cancelar', 'pergunta', 'fora_do_escopo', 'outro')


def classificar(texto, robos, lugares, catalogo):
    """O comando no formato comum ao código e à LLM (passo 2b; LL12), ou None se as regras não entendem:
    {intencao, objetos, manter, sai, robos, lugar, desconhecido}. Mesma ordem do Ciclo.comando durante a rodada."""
    c = {'intencao': None, 'objetos': [], 'manter': [], 'sai': '', 'robos': [], 'lugar': '', 'desconhecido': ''}
    fora = fora_do_catalogo(texto, catalogo, lugares)
    rem = interpretar_remocao(texto, catalogo)
    if rem:
        return {**c, 'intencao': 'remover', 'objetos': list(rem.objetos), 'manter': list(rem.so)}
    if fora and not _ids(texto, catalogo):
        return {**c, 'intencao': 'fora_do_escopo', 'desconhecido': fora[0]}
    ordem = interpretar(texto, robos, lugares, catalogo)
    if ordem and ordem.tipo == 'ir' and ordem.destino is None:
        return None             # a regra viu "ir", mas não o destino ("vá para o lab"): fica com a LLM (15/12)
    if ordem:
        lugar = ordem.destino[1] if ordem.destino and ordem.destino[0] == 'lugar' else ''
        return {**c, 'intencao': ordem.tipo, 'robos': list(ordem.robos), 'lugar': lugar}
    if interpretar_pergunta(texto, robos):
        return {**c, 'intencao': 'pergunta'}
    pedido = interpretar_pedido(texto, robos, lugares, catalogo)
    if pedido:
        return {**c, 'intencao': 'trocar' if pedido.substituir else 'adicionar', 'objetos': list(pedido.objetos),
                'sai': pedido.substituir or ''}
    return None
