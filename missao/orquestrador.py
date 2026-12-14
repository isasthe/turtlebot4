"""Orquestrador: a LLM central lê o estado da frota e decide as ações de cada robô.

Ferramentas (ações) que a LLM pode usar, uma lista por consulta:
    seguir_plano(todos)      aprova o plano conjunto do planejador (rotas e confirmações)
    planejar(robo, rota)     sequência de áreas para o resto da missão; o agente segue sozinho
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
from math import hypot

from missao import llm
from missao import logica as L

SISTEMA = """Você é o orquestrador dos robôs TurtleBot 4 listados no ESTADO (de um a três), que buscam
objetos num mapa conhecido.
Regras: cada objeto só é concluído quando um robô o localiza e OUTRO robô o confirma; com um robô
só, nada é confirmado. Todos precisam estar acoplados nas docas antes do fim do prazo; isso é
obrigatório.
Você coordena a busca como um todo: cobertura do mapa, rota de cada robô e o trabalho conjunto.
Recebe MISSAO (pedido, objetos, áreas), no fim desta mensagem, e ESTADO (tempo, robôs, objetos,
plano sugerido e, no fim, os motivos da consulta). Responda com uma justificativa (uma frase curta, em português,
dizendo por que essas ações, mostrada ao operador no painel), a lista de ações e, se houver comando do operador,
uma resposta curta a ele. JSON numa linha só, sem espaços nem quebras de linha, e sem campos vazios ou no valor
padrão. Exemplo: {"justificativa":"o plano cobre as áreas sem visita dentro do prazo","acoes":[{"tipo":"seguir_plano","robo":"todos"}],"resposta":""}

Ações:
- seguir_plano("todos"): aprova o plano_sugerido inteiro (rotas dos robôs e confirmações
  sugeridas). Use na maioria das consultas. Pode vir junto de ajustes para robôs específicos.
- planejar(robo, rota, foco): sequência de áreas para o robô percorrer até o fim da missão. É a
  ação principal: o robô segue a rota sozinho, sem nova consulta. A primeira área começa agora.
  foco "fraca" (padrão): o robô prefere a rota mas aproveita pontos próximos fora dela; é o mais
  eficiente quando não se sabe onde o objeto está. foco "forte": o robô se concentra na rota;
  use só com motivo, como pista do operador ou área onde o objeto pedido é mais provável.
- buscar(robo, area): só uma área, a partir de agora.
- confirmar(robo, objeto): o robô vai ver um objeto localizado por outro robô.
- voltar(robo ou "todos"): volta para a doca e acopla.
- parar(robo ou "todos"): para onde está.

Como decidir bem:
- "plano_sugerido" vem de um planejador que mede distâncias reais no mapa e o tempo de cada área.
  Ele cobre o máximo de pontos sem visita dentro do prazo, com o menor tempo total, sem dois robôs
  na mesma área. Aprove-o com seguir_plano, a menos que haja motivo da tarefa para mudar: ordem
  do operador, pista no pedido sobre onde está um objeto, ou área cuja descrição combina com o
  objeto. Nesse caso, use seguir_plano e acrescente planejar com foco "forte" só para o robô que
  deve mudar, e diga o motivo.
- No início, planeje todos os robôs. Depois, replaneje só quem precisa: robô sem rota, rota que não
  cabe mais no prazo, ou mudança por achado ou comando.
- Para confirmar, escolha um robô de "pode_confirmar" do objeto (o primeiro é o mais próximo);
  quem localizou nunca confirma o próprio achado.
- Não mude a tarefa de um robô que está confirmando, a menos que o operador mande.
- Ordem do operador tem prioridade: obedeça só com as ações acima. Objeto fora do catálogo ou lugar
  que não existe é impossível: devolva a lista de ações vazia. Robô com "ordem_do_operador" (um lugar ou "doca")
  está cumprindo ordem: não lhe dê ações. Motivo "já executado por ordem do operador" significa
  que o código já cumpriu a ordem; só replaneje os outros robôs, se preciso.
- Pergunta do operador (onde está, o que faz, quanto falta): responda com posição, fase, área,
  rota e tempo, tirados do estado, e devolva a lista de ações vazia.
- Resposta curta, no máximo duas frases."""

# Só no ensaio de um robô (ensaio.sem_confirmacao); no desafio, o SISTEMA vai sem este aviso.
SOZINHO = """

ENSAIO COM UM ROBÔ SÓ: esta rodada tem um único robô e não há quem confirme. Para esta rodada, a
regra de confirmação acima não vale: um objeto pedido que o robô vê já fica concluído. Nunca peça
confirmação. Com todos os objetos pedidos concluídos, o código manda o robô voltar à doca."""

ACOES = ('seguir_plano', 'planejar', 'buscar', 'confirmar', 'voltar', 'parar')


@dataclass
class Acao:
    tipo: str
    robo: str
    area: str = ''
    objeto: str = ''
    rota: tuple = ()
    foco: str = ''


PREFIXO_COMANDO = 'comando do operador: '


def esquema(m, areas, motivos=(), agora=None):
    """Esquema JSON da resposta, restrito pelo estado atual da missão.

    Um modelo pequeno repete ações impossíveis (confirmar objeto já concluído, buscar em área
    esgotada) e erra leituras de tempo (mandou todos voltarem com 323 s restantes). Restringir a
    gramática impede que ele gere essas ações:
    - só entram objetos confirmáveis agora e áreas com pontos por visitar;
    - voltar e parar só com ordem do operador ou todos os objetos concluídos (desde 02/12 não há
      volta por prazo);
    - foco forte só no início (o pedido pode trazer pistas) ou com comando do operador.
    """
    robos = list(m.robos)
    # Só objeto sem confirmador: em 03/12 a LLM tirou a confirmação do hidrante de um robô a 1,5 m do
    # ponto e a deu a outro a 15 m. Quem já confirma termina; se falhar, o objeto volta a localizado.
    # E só objeto que algum robô pode confirmar agora (não o que localizou): no laboratório (10/12),
    # com um robô só, a LLM pediu 9 vezes que ele confirmasse o próprio achado, e todas foram recusadas.
    podem = quem_pode_confirmar(m, agora if agora is not None else 0.0)
    confirmaveis = [o.id for o in m.objetos.values() if o.estado == L.LOCALIZADO and podem.get(o.id)]
    com_pontos = [a for a in areas if m.restantes(a)] if m.pendentes() else []
    comando = any(mo.startswith(PREFIXO_COMANDO) for mo in motivos)
    inicio = any(mo.startswith('início') for mo in motivos)
    # Sem volta por prazo (02/12): a LLM só manda voltar ou parar por comando ou com tudo concluído.
    acoes = ['voltar', 'parar'] if (comando or not m.pendentes()) else []
    if com_pontos:
        acoes = ['planejar', 'buscar', *acoes]
    if com_pontos or confirmaveis:
        acoes.insert(0, 'seguir_plano')
    if confirmaveis:
        acoes.insert(0, 'confirmar')
    # Sem nenhuma ação possível (pontos todos visitados, nada a confirmar, sem comando), o enum vazio
    # fazia o llama-server devolver erro 500 (10/12, 10 vezes seguidas). seguir_plano não muda nada.
    acoes = acoes or ['seguir_plano']
    return {
        'type': 'object', 'required': ['justificativa', 'acoes', 'resposta'], 'additionalProperties': False,
        'properties': {
            # Primeiro campo: a LLM diz o porquê antes das ações. Mostrada no painel (bloco F);
            # custa ~20 tokens por decisão (~2 s a 10 tokens/s no PC do lab), aceito em 10/12.
            'justificativa': {'type': 'string', 'maxLength': 100},
            # Uma ação por robô, mais o seguir_plano. Com 6, a LLM repetia a mesma ação até o limite
            # (10/12, um robô: 5 vezes buscar na mesma área, 107 tokens e ~11 s).
            'acoes': {'type': 'array', 'maxItems': len(robos) + 1, 'items': {
                'type': 'object', 'required': ['tipo', 'robo'], 'additionalProperties': False,
                'properties': {
                    'tipo': {'type': 'string', 'enum': acoes},
                    'robo': {'type': 'string', 'enum': [*robos, 'todos']},
                    'area': {'type': 'string', 'enum': [*com_pontos, '']},
                    'objeto': {'type': 'string', 'enum': [*confirmaveis, '']},
                    'rota': {'type': 'array', 'maxItems': max(1, len(com_pontos)),
                             'items': {'type': 'string', 'enum': com_pontos or ['']}},
                    'foco': {'type': 'string', 'enum': ['fraca', 'forte', ''] if (comando or inicio)
                             else ['fraca', '']},
                }}},
            # Sem comando do operador ninguém lê a resposta: texto vazio poupa ~30 tokens de saída.
            'resposta': {'type': 'string', 'maxLength': 200 if comando else 0},
        }}


def quem_pode_confirmar(m, agora):
    """objeto localizado -> robôs que podem confirmá-lo agora (não o que localizou, disponível e
    cabendo no prazo), do mais perto ao mais longe."""
    opcoes_por_objeto = {}
    for o in m.objetos.values():
        if o.estado != L.LOCALIZADO:
            continue
        opcoes = []
        for r in m.robos.values():
            if r.nome not in m.candidatos_confirmacao(o.id) or r.fase not in (L.LIVRE, L.BUSCANDO, L.AGUARDANDO, L.PARADO):
                continue
            x, y, _ = m.pose_de_verificacao(o, r.nome)
            if m.cabe(r.nome, (x, y), agora):
                opcoes.append((m.estimar(r.pose, (x, y)), r.nome))
        if opcoes:
            opcoes_por_objeto[o.id] = [nome for _, nome in sorted(opcoes)]
    return opcoes_por_objeto


def confirmacoes_sugeridas(m, agora):
    return {o: robos[0] for o, robos in quem_pode_confirmar(m, agora).items()}


PARTICIPAM = (L.NA_DOCA, L.SAINDO, L.LIVRE, L.BUSCANDO, L.AGUARDANDO, L.PARADO, L.CONFIRMANDO,
              L.ACOPLADO)


def planejar_rotas(m, agora, areas):
    """Planejador conjunto: rotas de áreas para todos os robôs.

    Cobre o máximo de pontos sem visita que cabem no prazo (ida, áreas, volta e acoplamento,
    com margem) e, entre planos que cobrem o mesmo, escolhe o de menor tempo total (o robô
    que termina por último). Um robô que já está numa área termina essa área primeiro.
    Devolve {robo: {'rota', 'tempo_s', 'pontos'}} e um resumo. É uma ferramenta da LLM.
    """
    if not m.pendentes():
        return {}, {}
    por_ponto = float(m.tempo.get('por_ponto', 10.0))
    restante = m.restante(agora) if m.inicio is not None else m.tempo['limite']
    folga = restante - m.tempo['margem']
    voltando = getattr(m, 'voltando', set())
    robos = [r for r in m.robos.values() if r.fase in PARTICIPAM and r.nome not in voltando]
    if not robos:
        return {}, {}

    def representante(area):
        pts = m.restantes(area)
        cx, cy = sum(p.x for p in pts) / len(pts), sum(p.y for p in pts) / len(pts)
        p = min(pts, key=lambda q: hypot(q.x - cx, q.y - cy))
        return (p.x, p.y)

    com_pontos = [a for a in areas if m.restantes(a)]
    rep = {a: representante(a) for a in com_pontos}
    n = {a: len(m.restantes(a)) for a in com_pontos}
    fixas = {r.nome: r.area for r in robos if r.area in rep and r.fase in (L.BUSCANDO, L.LIVRE)}
    livres = [a for a in com_pontos if a not in fixas.values()]

    inicio, base = {}, {}
    for r in robos:
        atraso = 15.0 if r.fase in (L.NA_DOCA, L.ACOPLADO, L.SAINDO) else 0.0
        atraso += 20.0 if r.fase == L.CONFIRMANDO else 0.0
        if r.nome in fixas:
            a = fixas[r.nome]
            base[r.nome] = atraso + m.estimar(r.pose, rep[a]) + n[a] * por_ponto
            inicio[r.nome] = a
        else:
            base[r.nome] = atraso
            inicio[r.nome] = None
    viagem = {}
    for a in com_pontos:
        for b in com_pontos:
            viagem[a, b] = m.estimar(rep[a], rep[b]) if a != b else 0.0
    ida = {(r.nome, a): m.estimar(r.pose, rep[a]) for r in robos for a in livres}
    volta = {(r.nome, a): m.custo_retorno(r.nome, rep[a]) for r in robos for a in com_pontos}
    volta_atual = {r.nome: m.custo_retorno(r.nome) for r in robos}

    def avaliar(nome, conjunto):
        """Ordena por vizinho mais próximo e devolve (rota, tempo) ou None se não couber."""
        rota, t, atual = [], base[nome], inicio[nome]
        pendentes = list(conjunto)
        while pendentes:
            prox = min(pendentes, key=lambda a: viagem[atual, a] if atual else ida[nome, a])
            t += (viagem[atual, prox] if atual else ida[nome, prox]) + n[prox] * por_ponto
            atual = prox
            rota.append(prox)
            pendentes.remove(prox)
        t += volta[nome, atual] if atual else volta_atual[nome]
        return (rota, t) if t <= folga else None

    nomes = [r.nome for r in robos]
    melhor, chave_melhor = None, None
    k = len(nomes)
    for codigo in range((k + 1) ** len(livres)):
        grupos, c = {nome: [] for nome in nomes}, codigo
        for a in livres:
            c, dono = divmod(c, k + 1)
            if dono < k:
                grupos[nomes[dono]].append(a)
        plano, cobertos, fim = {}, 0, 0.0
        for nome in nomes:
            res = avaliar(nome, grupos[nome])
            if res is None:
                break
            rota, t = res
            plano[nome] = (rota, t)
            cobertos += sum(n[a] for a in rota)
            fim = max(fim, t)
        else:
            chave = (-cobertos, fim)
            if chave_melhor is None or chave < chave_melhor:
                melhor, chave_melhor = plano, chave
    if melhor is None:
        return {}, {'aviso': 'nenhum plano cabe no prazo; os robôs devem voltar'}
    saida = {}
    for nome, (rota, t) in melhor.items():
        completa = ([inicio[nome]] if inicio[nome] else []) + rota
        saida[nome] = {'rota': completa, 'tempo_s': round(t),
                       'pontos': sum(n[a] for a in completa)}
    total = sum(n.values())
    resumo = {'pontos_cobertos': -chave_melhor[0] + sum(n[a] for a in fixas.values()),
              'pontos_sem_visita': total, 'termina_em_s': round(chave_melhor[1]),
              'prazo_s': round(restante)}
    return saida, resumo


def contexto(m, agora, descricoes, motivos, eventos_recentes):
    """Estado da frota para a LLM em duas partes: `missao` (muda raramente: pedido, descrições,
    tamanho das áreas) e `estado` (o resto). Tempos em segundos, posições em metros no mapa.
    Campos nulos ou no valor padrão ficam de fora: cada token de entrada custa tempo na CPU."""
    robos = {}
    for r in m.robos.values():
        restam = len(m.restantes(r.area)) if r.area else 0
        item = {'fase': r.fase, 'pos': [round(r.pose[0], 1), round(r.pose[1], 1)]}
        if r.ordem:
            item['ordem_do_operador'] = r.ordem.get('destino')
        elif r.nome in getattr(m, 'doca_por_operador', ()):
            item['ordem_do_operador'] = 'doca'
        rota = ([r.area] if r.area else []) + list(r.fila)
        if rota:
            item['rota'] = rota
            item['s_para_terminar_area'] = round(restam * float(m.tempo.get('por_ponto', 10.0)))
        if r.foco != 'fraca':
            item['foco'] = r.foco
        if r.tarefa and r.tarefa.tipo == 'CONFIRMAR':
            item['confirmando'] = r.tarefa.objeto
        item['s_para_doca'] = round(m.custo_retorno(r.nome))
        if m.inicio is not None and r.fase in (L.LIVRE, L.BUSCANDO, L.AGUARDANDO, L.PARADO):
            # Perto do fim, nem toda área cabe no prazo: a LLM errava mandando a uma que não cabe.
            com_pontos = [a for a in descricoes if m.restantes(a)]
            cabem = [a for a in com_pontos if m.cabe(r.nome, min(
                ((q.x, q.y) for q in m.restantes(a)), key=lambda xy: hypot(xy[0] - r.pose[0], xy[1] - r.pose[1])), agora)]
            if len(cabem) < len(com_pontos):
                item['areas_que_cabem'] = cabem
        robos[r.nome] = item
    fixo_areas, sem_visita = {}, {}
    for nome, desc in descricoes.items():
        total = sum(p.area == nome for p in m.pontos)
        if total:
            fixo_areas[nome] = {'descricao': desc, 'pontos': total}
            sem_visita[nome] = len(m.restantes(nome))
    objetos, podem = {}, quem_pode_confirmar(m, agora)
    for o in m.objetos.values():
        item = {'estado': o.estado}
        if o.relato:
            item['localizado_por'] = o.relato['robo']
            item['pos'] = [round(o.relato['x'], 1), round(o.relato['y'], 1)]
        if o.id in m.cores_vistas:
            item['cor_vista'] = m.cores_vistas[o.id]
        if o.verificador:
            item['confirmador'] = o.verificador
        if o.falharam:
            item['nao_conseguiram_confirmar'] = sorted(o.falharam)
        if o.id in podem:
            item['pode_confirmar'] = podem[o.id]     # a LLM errava pedindo ao próprio localizador
        objetos[o.id] = item
    plano, resumo = planejar_rotas(m, agora, list(descricoes))
    estado = {
        'tempo_restante_s': round(m.restante(agora)) if m.inicio is not None else m.tempo['limite'],
        'pontos_vistos': f'{sum(p.visitado for p in m.pontos)} de {len(m.pontos)}',
        'robos': robos, 'areas_sem_visita': sem_visita, 'objetos': objetos,
        'plano_sugerido': plano, 'resumo_do_plano': resumo,
    }
    if m.avistamentos:
        estado['avistados_fora_do_pedido'] = {
            o: {'pos': [round(a['x'], 1), round(a['y'], 1)], 'lugar': a['lugar'], 'robo': a['robo']}
            for o, a in m.avistamentos.items()}
    estado['motivos'] = motivos
    return {
        'missao': {'pedido_do_operador': getattr(m, 'pedido', ''), 'prazo_s': m.tempo['limite'],
                   'objetos': {o.id: o.descricao for o in m.objetos.values()}, 'areas': fixo_areas},
        'estado': estado,
    }


def mensagens(ctx, sozinho=False):
    """(sistema, usuário). Com sozinho (ensaio.sem_confirmacao), o aviso SOZINHO entra depois do SISTEMA.
    A MISSAO, fixa durante a rodada, vai no fim da mensagem de sistema: com o
    Qwen3.5 (híbrido, com camadas recorrentes) o llama-server só reaproveita o cache até o início da
    mensagem do usuário (medido em 10/12: mudando só o fim, recalculou 516 de 522 tokens; com a
    MISSAO no sistema, 25). Na mensagem do usuário fica só o ESTADO."""
    compacto = {'ensure_ascii': False, 'separators': (',', ':')}
    return (SISTEMA + (SOZINHO if sozinho else '') + '\nMISSAO ' + json.dumps(ctx['missao'], **compacto),
            'ESTADO ' + json.dumps(ctx['estado'], **compacto))


def aquecer(m, descricoes, url=llm.URL):
    """Põe SISTEMA e MISSAO no cache do llama-server antes do início (~1 100 tokens, medido em 10/12):
    no laboratório a 1ª decisão levou 25 s, contra 8 s das seguintes. Devolve os tokens lidos."""
    sistema, _ = mensagens(contexto(m, 0.0, descricoes, [], []), m.sem_confirmacao)
    return llm.aquecer(sistema, 'ESTADO {}', url)


def consultar(m, agora, descricoes, motivos, eventos_recentes, url=llm.URL):
    """Chama a LLM e devolve (ações, resposta, justificativa). Levanta exceção se a resposta não vier."""
    ctx = contexto(m, agora, descricoes, motivos, eventos_recentes)
    saida = llm._chamar(*mensagens(ctx, m.sem_confirmacao),
                        esquema(m, list(descricoes), motivos, agora),
                        url=url, tempo=60, max_tokens=400)
    acoes = []
    for a in saida.get('acoes', []):
        acoes.append(Acao(a.get('tipo', ''), a.get('robo', ''), a.get('area', ''), a.get('objeto', ''),
                          tuple(a.get('rota', [])), a.get('foco', '')))
    return acoes, str(saida.get('resposta', ''))[:300], str(saida.get('justificativa', ''))[:150]


PERGUNTA = ('onde', 'o que', 'quanto', 'qual', 'quais', 'como', 'quem', 'está fazendo', 'status')
ORDEM = ('vá', 'va ', 'vai', 'volte', 'voltem', 'voltar', 'pare', 'parem', 'parar', 'busque', 'busquem',
         'procure', 'procurem', 'confirme', 'ache', 'encontre', 'mande', 'leve', 'siga', 'continue')


def so_pergunta(texto):
    """Comando sem ordem e com cara de pergunta: não deve mudar o plano."""
    t = ' ' + texto.casefold() + ' '
    return ('?' in t or any(p in t for p in PERGUNTA)) and not any(o in t for o in ORDEM)


def decidir_sem_llm(m, agora, descricoes, motivos, eventos_recentes):
    """Orquestrador determinístico (estratégia plano): segue o planejador e as confirmações
    sugeridas. Linha de base para medir o que a LLM acrescenta."""
    acoes = []
    for objeto, robo in confirmacoes_sugeridas(m, agora).items():
        acoes.append(Acao('confirmar', robo, objeto=objeto))
    confirmando = {a.robo for a in acoes}
    plano, _ = planejar_rotas(m, agora, list(descricoes))
    for nome, p in plano.items():
        r = m.robos[nome]
        precisa = r.fase in (L.AGUARDANDO, L.NA_DOCA, L.SAINDO, L.PARADO) or (not r.area and not r.fila)
        if nome not in confirmando and precisa and p['rota']:
            acoes.append(Acao('planejar', nome, rota=tuple(p['rota'])))
    return acoes, ''


def validar(m, acao, agora):
    """Devolve None se a ação pode ser executada, ou o motivo da recusa."""
    if acao.tipo not in ACOES:
        return f'ação desconhecida {acao.tipo}'
    if acao.robo != 'todos' and acao.robo not in m.robos:
        return f'robô desconhecido {acao.robo}'
    if acao.tipo == 'seguir_plano':
        return None
    if acao.robo == 'todos' and acao.tipo not in ('voltar', 'parar'):
        return f'{acao.tipo} precisa de um robô específico'
    if acao.tipo in ('voltar', 'parar'):
        return None                     # o esquema só oferece estas ações quando cabem
    r = m.robos[acao.robo]
    if r.fase == L.FALHA:
        return f'{acao.robo} está em falha'
    if r.fase == L.EM_ORDEM or r.retido:
        return f'{acao.robo} está cumprindo ordem do operador'
    if acao.robo in getattr(m, 'doca_por_operador', ()):
        return f'{acao.robo} voltou à doca por ordem do operador'
    if acao.tipo == 'planejar':
        if not m.pendentes():
            return 'todos os objetos já foram concluídos'
        rota = [a for a in acao.rota if m.restantes(a)]
        if not rota:
            return 'rota sem áreas com pontos por visitar'
        primeira = min(m.restantes(rota[0]), key=lambda p: hypot(p.x - r.pose[0], p.y - r.pose[1]))
        if not m.cabe(acao.robo, (primeira.x, primeira.y), agora):
            return f'{rota[0]} não cabe no prazo para {acao.robo}'
        return None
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
    if alvo.estado == L.EM_CONFIRMACAO and alvo.verificador and alvo.verificador != acao.robo:
        return f'{acao.objeto} já está sendo confirmado por {alvo.verificador}'
    if alvo.estado not in (L.LOCALIZADO, L.EM_CONFIRMACAO):
        return f'{acao.objeto} está {alvo.estado}'
    if alvo.relato['robo'] == acao.robo:
        return f'{acao.robo} localizou {acao.objeto}; a confirmação precisa de outro robô'
    if acao.robo not in m.candidatos_confirmacao(acao.objeto):
        return f'{acao.robo} já foi {L.MAX_FALHAS_CONFIRMAR} vezes ao ponto de {acao.objeto} sem vê-lo'
    if r.fase == L.CONFIRMANDO and r.tarefa and r.tarefa.objeto != acao.objeto and r.tarefa.inicio == agora:
        return f'{acao.robo} já vai confirmar {r.tarefa.objeto} (uma confirmação por robô em cada decisão)'
    x, y, _ = m.pose_de_verificacao(alvo, acao.robo)
    if not m.cabe(acao.robo, (x, y), agora):
        return f'confirmar {acao.objeto} não cabe no prazo para {acao.robo}'
    return None
