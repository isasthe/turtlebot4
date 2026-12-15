"""Estado do painel reconstruído a partir dos eventos do registro (logs/missao-*.jsonl).

Puro (sem ROS nem rede): o mesmo código serve à rodada ao vivo e à reprodução de um log.
Ao vivo, /missao/estado e /robotN/amcl_pose corrigem fases, estados e poses (aplicar_resumo, aplicar_pose).
As transições de objeto seguem missao/logica.py (observar, verificar, confirmacao_falhou, sem_deteccao).
"""

import json

NAO_ENCONTRADO, LOCALIZADO, EM_CONFIRMACAO, CONCLUIDO = 'nao_encontrado', 'localizado', 'em_confirmacao', 'concluido'
SEM_TAREFA = {'na_doca', 'acoplado', 'parado', 'falha', 'aguardando', 'livre'}
VOLTANDO = {'retornando', 'acoplando'}
DECISOES = {'decisao_llm', 'llm_indisponivel', 'prioridade_llm', 'acao_recusada', 'acao_obsoleta', 'acoes_ignoradas'}
# Fases em que o robô deveria estar andando: só nelas a pose velha vira aviso (parado na doca o AMCL não publica).
MOVENDO = {'saindo', 'buscando', 'confirmando', 'retornando', 'em_ordem'}
POSE_ANTIGA = 3.0   # s sem amcl_pose; ~3 atualizações perdidas a 0,26 m/s (specs/correcao-pos-apresentacao, PA5)
AVISO_NAV2 = {'desacoplar_sem_prova', 'chegada_falsa'}   # ciclo.py: o Nav2 do robô não responde de fato
LIMITE_LISTA = 300   # itens guardados de cada lista (decisões, chat, histórico)


def _objeto():
    return {'estado': NAO_ENCONTRADO, 'achou': None, 'confirmou': None, 'verificador': None,
            'x': None, 'y': None, 'sem_confirmacao': False}


def _robo():
    return {'fase': None, 'pose': None, 'yaw': None, 'area': None, 'rota': [], 'tarefa': None, 'alvo': None,
            'falha': None, 'aviso': None}


class Estado:
    def __init__(self, robos=()):
        self.missao = {'pedido': '', 'alvos': [], 'limite': None, 'estrategia': None, 'config': None,
                       'iniciada': False, 'inicio_t': None, 't': 0.0, 'restante': None, 'fim': None}
        self.robos = {r: _robo() for r in robos}
        self.objetos = {}
        self.avistados = {}      # objetos do catálogo vistos fora do pedido
        self.buscados = []       # pontos para onde algum robô foi mandado buscar
        self.decisoes = []
        self.chat = []
        self.historico = []
        self.pose_t = {}         # robo -> relógio (time.time) da última amcl_pose; só ao vivo

    # ---------- eventos do registro ----------

    def aplicar(self, e):
        t, tipo = e.get('t', 0.0), e.get('evento')
        self.missao['t'] = max(self.missao['t'], t)
        robo = self._robo(e['robo']) if isinstance(e.get('robo'), str) else None
        obj = self.objetos.get(e.get('objeto'))

        if tipo == 'inicio':
            self.missao.update(pedido=e.get('pedido', ''), alvos=list(e.get('alvos', [])), limite=e.get('limite'),
                               estrategia=e.get('estrategia'), config=e.get('config'), iniciada=True, inicio_t=t)
            for a in self.missao['alvos']:
                self.objetos.setdefault(a, _objeto())
        elif tipo == 'fase' and robo is not None:
            robo['fase'] = e['fase']
            robo['falha'] = e.get('motivo') if e['fase'] == 'falha' else None
            if e['fase'] != 'falha':
                robo['aviso'] = None
            if e.get('pose'):
                robo['pose'] = list(e['pose'][:2])
            for chave in ('area', 'rota'):
                if e.get(chave):
                    robo[chave] = e[chave]
            if e['fase'] in VOLTANDO:
                robo['tarefa'], robo['alvo'] = 'voltar à doca', None
            elif e['fase'] in SEM_TAREFA:
                robo['tarefa'], robo['alvo'] = None, None
        elif tipo in AVISO_NAV2 and robo is not None:
            robo['aviso'] = 'reinicie o Nav2 dele'
        elif tipo == 'busca' and robo is not None:
            # O ciclo despacha a busca trocando a fase sem evento `fase` (ciclo._passo_agentes): deduz aqui.
            robo.update(fase='buscando', tarefa=f'buscar ponto {e["ponto"]}', alvo=[e['x'], e['y']],
                        area=e.get('area'))
            self.buscados.append({'area': e.get('area'), 'ponto': e['ponto'], 'x': e['x'], 'y': e['y']})
        elif tipo == 'rota' and robo is not None:
            robo['rota'] = e.get('rota', [])
        elif tipo == 'ordem_aceita' and robo is not None:
            robo['tarefa'], robo['alvo'] = f'ordem: {e.get("destino")}', None
        elif tipo == 'localizado' and obj is not None:
            obj.update(estado=LOCALIZADO, achou=e['robo'], x=e['x'], y=e['y'])
        elif tipo == 'verificacao' and obj is not None:
            obj.update(estado=EM_CONFIRMACAO, verificador=e['robo'])
            if robo is not None:
                robo['tarefa'], robo['alvo'] = f'confirmar {e["objeto"]}', [e['x'], e['y']]
        elif tipo == 'concluido' and obj is not None:
            if e.get('sem_confirmacao'):
                obj.update(achou=e['robo'], confirmou=None, sem_confirmacao=True)
            else:
                obj.update(achou=e.get('relato') or obj['achou'], confirmou=e['robo'])
            if 'x' in e:
                obj.update(x=e['x'], y=e['y'])
            obj.update(estado=CONCLUIDO, verificador=None)
        elif tipo in ('reavaliacao', 'confirmacao_devolvida') and obj is not None:
            if obj['estado'] == EM_CONFIRMACAO:
                obj.update(estado=LOCALIZADO, verificador=None)
        elif tipo == 'retratado' and obj is not None:
            obj.update(_objeto())
        elif tipo == 'avistado':
            self.avistados[e['objeto']] = {k: e.get(k) for k in ('robo', 'x', 'y', 'lugar')}
        elif tipo == 'pedido_acrescentado':
            novo = _objeto()
            visto = self.avistados.pop(e['objeto'], None)
            if e.get('origem') == 'avistamento' and visto:
                novo.update(estado=LOCALIZADO, achou=visto['robo'], x=visto['x'], y=visto['y'])
            self.objetos[e['objeto']] = novo
            self.missao['alvos'] = list(self.objetos)
        elif tipo == 'objeto_substituido':
            self.objetos.pop(e['objeto'], None)
            self.missao['alvos'] = list(self.objetos)
        elif tipo == 'fim':
            self.missao['fim'] = {k: e.get(k) for k in ('valido', 'concluidos', 'acoplados', 'cobertura', 'duracao')}

        if tipo in DECISOES:
            self._decisao(t, e)
        elif tipo == 'comando':
            self._guardar(self.chat, {'t': t, 'de': 'operador', 'texto': e.get('texto', '')})
        elif tipo == 'resposta':
            self._guardar(self.chat, {'t': t, 'de': 'sistema', 'texto': e.get('texto', ''), 'para': e.get('para')})
        if tipo not in ('busca', 'comando', 'resposta'):
            self._guardar(self.historico, {'t': t, 'texto': texto_evento(e)})
        self._restante()

    def _decisao(self, t, e):
        tipo = e['evento']
        if tipo in ('acao_recusada', 'acao_obsoleta'):
            recusa = {'acao': e.get('acao'), 'robo': e.get('robo'), 'motivo': e.get('motivo'),
                      'obsoleta': tipo == 'acao_obsoleta'}
            ultima = self.decisoes[-1] if self.decisoes else None
            # Recusas saem no mesmo instante da decisão que as gerou (ciclo._aplicar_orquestrador).
            if ultima and ultima['tipo'] == 'llm' and t - ultima['t'] < 1.0:
                ultima['recusas'].append(recusa)
                return
            self._guardar(self.decisoes, {'t': t, 'tipo': 'recusa', 'recusas': [recusa]})
            return
        item = {'t': t, 'tipo': {'decisao_llm': 'llm', 'llm_indisponivel': 'erro', 'prioridade_llm': 'prioridade',
                                  'acoes_ignoradas': 'ignoradas'}[tipo],
                'segundos': e.get('segundos'), 'motivos': e.get('motivos') or [], 'acoes': e.get('acoes') or [],
                'justificativa': e.get('justificativa') or e.get('motivo'), 'erro': e.get('erro'),
                'ordem': e.get('ordem'), 'recusas': []}
        self._guardar(self.decisoes, item)

    def _robo(self, nome):
        return self.robos.setdefault(nome, _robo())

    @staticmethod
    def _guardar(lista, item):
        lista.append(item)
        del lista[:-LIMITE_LISTA]

    def _restante(self):
        m = self.missao
        if m['limite'] is not None and m['inicio_t'] is not None and m['fim'] is None:
            m['restante'] = round(max(0.0, m['limite'] - (m['t'] - m['inicio_t'])), 1)
        elif m['fim'] is not None:
            m['restante'] = m['restante'] if m['restante'] is not None else 0.0

    # ---------- ao vivo (ROS) ----------

    def aplicar_resumo(self, resumo):
        """/missao/estado (logica.Missao.resumo): a palavra final sobre fases, estados e tempo."""
        for nome, fase in (resumo.get('robos') or {}).items():
            self._robo(nome)['fase'] = fase
        for nome, estado in (resumo.get('objetos') or {}).items():
            self.objetos.setdefault(nome, _objeto())['estado'] = estado
        if self.missao['iniciada'] and self.missao['fim'] is None and resumo.get('restante') is not None:
            self.missao['restante'] = resumo['restante']

    def aplicar_pose(self, robo, x, y, yaw, agora=None):
        r = self._robo(robo)
        r['pose'], r['yaw'] = [round(x, 2), round(y, 2)], round(yaw, 1)
        if agora is not None:
            self.pose_t[robo] = agora

    def idade_das_poses(self, agora):
        """Por robô: segundos desde a última amcl_pose e se isso é um aviso (só em fase de movimento)."""
        saida = {}
        for nome, r in self.robos.items():
            t = self.pose_t.get(nome)
            idade = None if t is None or agora is None else round(agora - t, 1)
            saida[nome] = {'idade': idade,
                           'pose_antiga': idade is not None and idade > POSE_ANTIGA and r['fase'] in MOVENDO}
        return saida

    def instantaneo(self, agora=None):
        concluidos = sum(o['estado'] == CONCLUIDO for o in self.objetos.values())
        idades = self.idade_das_poses(agora)
        return {'missao': {**self.missao, 'concluidos': concluidos, 'total': len(self.objetos)},
                'robos': {n: {**r, **idades[n]} for n, r in self.robos.items()}, 'objetos': self.objetos, 'avistados': self.avistados,
                'buscados': self.buscados, 'decisoes': self.decisoes, 'chat': self.chat,
                'historico': self.historico[-60:]}


def texto_evento(e):
    """Uma linha em português para o histórico; eventos sem regra própria mostram os campos."""
    tipo = e.get('evento', '?')
    dados = {k: v for k, v in e.items() if k not in ('t', 'evento', 'pose')}
    robo = dados.pop('robo', None)
    if tipo == 'fase':
        motivo = f' ({dados["motivo"]})' if dados.get('motivo') else ''
        return f'{robo}: {dados.get("fase")}{motivo}'
    if tipo in ('localizado', 'concluido', 'avistado', 'verificacao'):
        return f'{tipo}: {dados.get("objeto")} por {robo}'
    resto = ', '.join(f'{k}={v}' for k, v in dados.items() if v not in (None, [], ''))
    return f'{tipo}{" " + robo if robo else ""}{": " + resto if resto else ""}'


def itens_ambiente(linhas):
    """Linhas do --ambiente (passo, robo, ok, detalhe) em itens de prontidão; a última de cada (passo, robo) vale.
    Devolve (itens, desfecho): desfecho é a linha {"pronto": ...} se já veio, senão None."""
    ultimas, desfecho = {}, None
    for d in linhas:
        if 'pronto' in d:
            desfecho = d
        elif d.get('passo'):
            ultimas[(d['passo'], d.get('robo'))] = d
    itens = [{'item': f'{p}{": " + r if r else ""}', 'ok': d.get('ok'), 'detalhe': d.get('detalhe') or ''}
             for (p, r), d in ultimas.items()]
    return itens, desfecho


ORIGEM = {'codigo': 'código', 'llm': 'LLM'}


class Conversa:
    """Histórico da conversa do painel (15/12): sobrevive às rodadas e guarda o que não chegou ao coordenador.

    O `Estado` recomeça a cada registro (nova rodada); a conversa não: uma linha separa as rodadas. As mensagens
    vêm dos eventos `comando` e `resposta` do registro e, as recusadas antes de chegar (coordenador fora do ar),
    do próprio painel. Cada item também vai a `arquivo` (logs/painel-conversa-<data>.jsonl), se houver.
    Item: {de: operador|sistema|painel, texto, hora, t?, entregue?, origem?, intencao?, separador?}.
    """

    def __init__(self, arquivo=None):
        self.itens = []
        self.arquivo = arquivo
        self._interpretado = None     # último comando_interpretado: diz quem entendeu a frase (código ou LLM)

    def _anotar(self, item):
        Estado._guardar(self.itens, item)
        if self.arquivo is not None:
            with open(self.arquivo, 'a', encoding='utf-8') as f:
                f.write(json.dumps(item, ensure_ascii=False) + '\n')

    def evento(self, e, hora):
        tipo = e.get('evento')
        if tipo == 'comando':
            self._anotar({'de': 'operador', 'texto': e.get('texto', ''), 'hora': hora, 't': e.get('t')})
        elif tipo == 'comando_interpretado':
            self._interpretado = e
        elif tipo == 'resposta':
            item = {'de': 'sistema', 'texto': e.get('texto', ''), 'hora': hora, 't': e.get('t')}
            i = self._interpretado
            if i and e.get('para') is not None and i.get('texto') == e.get('para'):
                item.update(origem=ORIGEM.get(i.get('origem'), i.get('origem')), intencao=i.get('intencao'))
                self._interpretado = None
            self._anotar(item)

    def nao_entregue(self, texto, motivo, hora):
        """Mensagem que o painel não conseguiu entregar: fica na conversa, com o motivo."""
        self._anotar({'de': 'operador', 'texto': texto, 'hora': hora, 'entregue': False})
        self._anotar({'de': 'painel', 'texto': f'Não entregue: {motivo}', 'hora': hora})

    def nova_rodada(self, nome, hora):
        if self.itens:
            self._anotar({'de': 'painel', 'texto': f'Nova rodada ({nome})', 'hora': hora, 'separador': True})
