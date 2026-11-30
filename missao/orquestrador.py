"""Orquestrador: a LLM central lê o estado da frota e decide as ações de cada robô.

Ferramentas (ações) que a LLM pode usar, uma lista por consulta:
    buscar(robo, area)       o agente do robô percorre os pontos daquela área
    confirmar(robo, objeto)  o robô vai observar um objeto relatado por outro
    voltar(robo | todos)     volta à doca e acopla
    parar(robo | todos)      para e aguarda nova ação
    responder(texto)         resposta ao operador, sempre presente

O código valida cada ação antes de executar. Ações impossíveis (robô ou área
inexistente, confirmação pelo mesmo robô que relatou, tarefa que não cabe no
prazo) são recusadas e registradas com o motivo.
"""

import json
from dataclasses import dataclass
from itertools import permutations
from math import hypot

from missao import llm
from missao import logica as L

SISTEMA = """Você é o orquestrador de três robôs TurtleBot 4 que buscam objetos num mapa conhecido.
Regras da missão: cada objeto só é concluído quando um robô o localiza e OUTRO robô o confirma.
Os três precisam estar acoplados nas docas antes do fim do prazo; isso é obrigatório.
Você recebe o estado da frota em JSON e os motivos desta consulta (eventos ou comando do operador).
Responda com a lista de ações e uma resposta curta ao operador, em português.

Ações:
- buscar(robo, area): o robô vai para a área e olha todos os pontos dela.
- confirmar(robo, objeto): o robô vai ver um objeto localizado por outro robô.
- voltar(robo ou "todos"): volta para a doca e acopla.
- parar(robo ou "todos"): para onde está.

Como decidir bem:
- O campo "sugestao" vem de um otimizador que mede distâncias reais no mapa e pontos sem visita.
  Siga a sugestão, a menos que haja motivo da tarefa para mudar (ordem do operador, área onde o
  objeto pedido é mais provável, confirmação urgente). Se mudar, diga o motivo na resposta.
- Cada robô numa área diferente. Não deixe robô aguardando sem ação.
- Para confirmar, use o robô de "confirmacao_sugerida" ou outro que não tenha localizado o objeto.
- Só mande ações para quem precisa; robô buscando numa área com pontos restantes pode continuar.
- Ordem do operador tem prioridade: obedeça.
- Pergunta do operador (onde está, o que faz, quanto falta): responda com posição, fase, área,
  tarefa e tempo, tirados do estado, e devolva a lista de ações vazia.
- Não mude a tarefa de um robô que está confirmando, a menos que o operador mande.
- Resposta curta, no máximo duas frases."""

ACOES = ('buscar', 'confirmar', 'voltar', 'parar')


@dataclass
class Acao:
    tipo: str
    robo: str
    area: str = ''
    objeto: str = ''


def esquema(robos, areas, objetos):
    return {
        'type': 'object', 'required': ['acoes', 'resposta'], 'additionalProperties': False,
        'properties': {
            'acoes': {'type': 'array', 'maxItems': 6, 'items': {
                'type': 'object', 'required': ['tipo', 'robo'], 'additionalProperties': False,
                'properties': {
                    'tipo': {'type': 'string', 'enum': list(ACOES)},
                    'robo': {'type': 'string', 'enum': [*robos, 'todos']},
                    'area': {'type': 'string', 'enum': [*areas, '']},
                    'objeto': {'type': 'string', 'enum': [*objetos, '']},
                }}},
            'resposta': {'type': 'string', 'maxLength': 200},
        }}


LIVRES = (L.AGUARDANDO, L.LIVRE, L.SAINDO, L.NA_DOCA, L.ACOPLADO, L.PARADO)


def sugerir(m, agora, areas):
    """Otimizador: áreas distintas para os robôs sem área, minimizando o tempo até o ponto
    mais próximo e favorecendo áreas com mais pontos sem visita. É uma ferramenta da LLM."""
    if not m.pendentes():
        return {}
    sem_area = [r.nome for r in m.robos.values()
                if r.fase in LIVRES and not r.area and r.nome not in getattr(m, 'voltando', ())]
    ocupadas = {r.area for r in m.robos.values() if r.area}
    candidatas = [a for a in areas if m.restantes(a) and a not in ocupadas]
    if not sem_area or not candidatas:
        return {}

    def custo(robo, area):
        pts = m.restantes(area)
        perto = min(m.estimar(m.robos[robo].pose, (p.x, p.y)) for p in pts)
        if not m.cabe(robo, min(((p.x, p.y) for p in pts),
                                key=lambda q: m.metros(m.robos[robo].pose, q)), agora):
            return None
        return perto - 3.0 * len(pts)        # 1 ponto sem visita vale ~3 s de deslocamento

    tabela = {(r, a): custo(r, a) for r in sem_area for a in candidatas}
    melhor, melhor_custo = {}, None
    k = min(len(sem_area), len(candidatas))
    for robos in permutations(sem_area, k):
        for escolha in permutations(candidatas, k):
            valores = [tabela[(r, a)] for r, a in zip(robos, escolha)]
            if any(v is None for v in valores):
                continue
            total = sum(valores)
            if melhor_custo is None or total < melhor_custo:
                melhor, melhor_custo = dict(zip(robos, escolha)), total
    return melhor


def confirmacoes_sugeridas(m, agora):
    sugestoes = {}
    for o in m.objetos.values():
        if o.estado != L.LOCALIZADO:
            continue
        opcoes = []
        for r in m.robos.values():
            if r.nome == o.relato['robo'] or r.fase not in (L.LIVRE, L.BUSCANDO, L.AGUARDANDO, L.PARADO):
                continue
            x, y, _ = m.pose_de_verificacao(o, r.nome)
            if m.cabe(r.nome, (x, y), agora):
                opcoes.append((m.estimar(r.pose, (x, y)), r.nome))
        if opcoes:
            sugestoes[o.id] = min(opcoes)[1]
    return sugestoes


def contexto(m, agora, descricoes, motivos, eventos_recentes):
    """Estado compacto da frota para a LLM. Tempos em segundos, posições em metros no mapa."""
    robos = {}
    for r in m.robos.values():
        robos[r.nome] = {
            'fase': r.fase, 'pos': [round(r.pose[0], 1), round(r.pose[1], 1)], 'area': r.area,
            'tarefa': r.tarefa.tipo.lower() if r.tarefa else None,
            'pontos_restantes': len(m.restantes(r.area)) if r.area else 0,
            's_para_doca': round(m.custo_retorno(r.nome)),
        }
    areas = {}
    for nome, desc in descricoes.items():
        pontos = [p for p in m.pontos if p.area == nome]
        if pontos:
            areas[nome] = {'descricao': desc, 'sem_visita': len(m.restantes(nome)), 'total': len(pontos),
                           'robos': [r.nome for r in m.robos.values() if r.area == nome]}
    objetos = {}
    for o in m.objetos.values():
        item = {'descricao': o.descricao, 'estado': o.estado}
        if o.relato:
            item['localizado_por'] = o.relato['robo']
            item['pos'] = [round(o.relato['x'], 1), round(o.relato['y'], 1)]
        if o.verificador:
            item['confirmador'] = o.verificador
        objetos[o.id] = item
    return {
        'tempo_restante_s': round(m.restante(agora)) if m.inicio is not None else m.tempo['limite'],
        'motivos': motivos, 'robos': robos, 'areas': areas, 'objetos': objetos,
        'sugestao': sugerir(m, agora, descricoes),
        'confirmacao_sugerida': confirmacoes_sugeridas(m, agora),
    }


def consultar(m, agora, descricoes, motivos, eventos_recentes, url=llm.URL):
    """Chama a LLM e devolve (ações, resposta). Levanta exceção se a resposta não vier."""
    ctx = contexto(m, agora, descricoes, motivos, eventos_recentes)
    saida = llm._chamar(SISTEMA, json.dumps(ctx, ensure_ascii=False),
                        esquema(list(m.robos), list(descricoes), list(m.objetos)),
                        url=url, tempo=45, max_tokens=300)
    acoes = []
    for a in saida.get('acoes', []):
        acoes.append(Acao(a.get('tipo', ''), a.get('robo', ''), a.get('area', ''), a.get('objeto', '')))
    return acoes, str(saida.get('resposta', ''))[:300]


PERGUNTA = ('onde', 'o que', 'quanto', 'qual', 'quais', 'como', 'quem', 'está fazendo', 'status')
ORDEM = ('vá', 'va ', 'vai', 'volte', 'voltem', 'voltar', 'pare', 'parem', 'parar', 'busque', 'busquem',
         'procure', 'procurem', 'confirme', 'ache', 'encontre', 'mande', 'leve', 'siga', 'continue')


def so_pergunta(texto):
    """Comando sem ordem e com cara de pergunta: não deve mudar o plano."""
    t = ' ' + texto.casefold() + ' '
    return ('?' in t or any(p in t for p in PERGUNTA)) and not any(o in t for o in ORDEM)


def validar(m, acao, agora):
    """Devolve None se a ação pode ser executada, ou o motivo da recusa."""
    if acao.tipo not in ACOES:
        return f'ação desconhecida {acao.tipo}'
    if acao.robo != 'todos' and acao.robo not in m.robos:
        return f'robô desconhecido {acao.robo}'
    if acao.robo == 'todos' and acao.tipo not in ('voltar', 'parar'):
        return f'{acao.tipo} precisa de um robô específico'
    if acao.tipo in ('voltar', 'parar'):
        return None
    r = m.robos[acao.robo]
    if r.fase == L.FALHA:
        return f'{acao.robo} está em falha'
    if acao.tipo == 'buscar':
        if not m.pendentes():
            return 'todos os objetos já foram concluídos'
        if not m.restantes(acao.area):
            return f'área {acao.area or "vazia"} sem pontos por visitar'
        pontos = m.restantes(acao.area)
        alvo = min(pontos, key=lambda p: hypot(p.x - r.pose[0], p.y - r.pose[1]))
        if not m.cabe(acao.robo, (alvo.x, alvo.y), agora):
            return f'{acao.area} não cabe no prazo para {acao.robo}'
        return None
    alvo = m.objetos.get(acao.objeto)
    if alvo is None:
        return f'objeto desconhecido {acao.objeto}'
    if alvo.estado not in (L.LOCALIZADO, L.EM_CONFIRMACAO):
        return f'{acao.objeto} está {alvo.estado}'
    if alvo.relato['robo'] == acao.robo:
        return f'{acao.robo} localizou {acao.objeto}; a confirmação precisa de outro robô'
    x, y, _ = m.pose_de_verificacao(alvo, acao.robo)
    if not m.cabe(acao.robo, (x, y), agora):
        return f'confirmar {acao.objeto} não cabe no prazo para {acao.robo}'
    return None
