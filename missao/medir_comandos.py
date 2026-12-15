"""Comandos do operador ponta a ponta, no Ciclo real com o mapa do lab (avaliador, sem ROS).

A missão do lab (garrafa, bola e cubo; 3 robôs) roda pelo plano até 90 s simulados; aí entra uma frase,
e o script confere o EFEITO no estado da missão (objetos, fases, ordens, docas), não o rótulo da LLM.
Caminhos:
  atual   = Ciclo sem classificador: regras do código; o resto vai ao orquestrador (LLM). Era o de 14/12.
  novo    = Ciclo com o classificador ligado (ADR-002): regras; o resto, classificar_comando + código executa.
  adr002  = o ADR-002 montado só neste script (antes de ligá-lo ao Ciclo, 15/12), para comparação.
  llm1    = LLM primeiro: classificar_comando em tudo; o código executa; regras se a LLM falhar.
Conjuntos: `ajuste` (frases vistas ao corrigir) e `controle` (escritas antes da correção e não usadas nela).
Uso no container, com a LLM no ar (scripts/llm.sh; registro em docs/registros/2026-12-15-comandos-fim-a-fim):
  python3 missao/medir_comandos.py --caminhos atual novo --conjunto ajuste controle --saida logs/comandos-fim-a-fim.json
"""
import argparse, json, random, sys, time
from types import SimpleNamespace
sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parent.parent))
from missao import logica as L, orquestrador as O, ordem as OD, llm
from missao.ciclo import Ciclo
from missao.config import carregar_config
from missao.mapa import Distancias, Geodesia, carregar, folga
from missao.avaliar import Virtual, sortear_alvos

R1, R2, R3 = 'robot1', 'robot2', 'robot3'
SALA = {'sala_leste', 'sala_oeste'}
CORR = {'corredor_perto', 'corredor_meio', 'corredor_fundo'}
# (frase, efeito esperado). Missão começa com garrafa, bola e cubo (urso fora). (V) = Victor 11/12.
CASOS = [
    # remover
    ('esqueça o cubo', ('remover', {'cubo'})),
    ('esquece o cubo', ('remover', {'cubo'})),
    ('pode esquecer o cubo', ('remover', {'cubo'})),
    ('parem de procurar o cubo', ('remover', {'cubo'})),
    ('não procurem mais o cubo', ('remover', {'cubo'})),
    ('deixa o cubo pra lá', ('remover', {'cubo'})),
    ('o cubo não importa mais', ('remover', {'cubo'})),
    ('cancela o cubo', ('remover', {'cubo'})),
    ('tira o cubo da busca', ('remover', {'cubo'})),
    ('esqueçam a bola e o cubo', ('remover', {'bola', 'cubo'})),
    ('esqueca o urso e encontre so a garrafa', ('manter', {'garrafa'})),              # (V)
    ('encontre só a garrafa', ('manter', {'garrafa'})),
    ('agora só a garrafa', ('manter', {'garrafa'})),
    ('foquem só na bola', ('manter', {'bola'})),
    # adicionar / trocar
    ('procure também o urso', ('adicionar', {'urso'})),
    ('quero que achem o ursinho de pelúcia', ('adicionar', {'urso'})),
    ('acrescenta o urso na lista', ('adicionar', {'urso'})),
    ('troque a garrafa pelo urso', ('trocar', 'urso', 'garrafa')),
    ('procure o urso no lugar do cubo', ('trocar', 'urso', 'cubo')),
    # fora do catálogo
    ('busque o cachorrinho', ('recusa',)),                                                  # (V)
    ('busque um lêmure', ('recusa',)),
    ('procurem meu celular', ('recusa',)),
    ('ache um cachorro', ('recusa',)),
    ('vão atrás do gato que entrou na sala', ('recusa',)),
    ('agora quero que encontrem uma cadeira', ('recusa',)),
    ('busquem o lêmure e o urso', ('adicionar', {'urso'})),
    # ir
    ('mande os robos para o lab oeste', ('ir', 'todos', {'sala_oeste'})),                  # (V)
    ('robot2, vá até a sala leste', ('ir', [R2], {'sala_leste'})),
    ('robot1 vai para o fim do corredor', ('ir', [R1], {'corredor_fundo'})),
    ('robot3, segue pra junção', ('ir', [R3], {'juncao'})),
    ('robot1, vá para o lab', ('ir', [R1], SALA)),
    ('robot2, vá para o laboratório', ('ir', [R2], SALA)),
    ('robot3, vai pra sala', ('ir', [R3], SALA)),
    ('robot1, vá até a porta', ('ir', [R1], {'juncao'})),
    ('robot3, vá para o corredor', ('ir', [R3], CORR)),
    ('robot2, vai pro meio do corredor', ('ir', [R2], {'corredor_meio'})),
    ('leve o robot1 e o robot2 para o meio do corredor', ('ir', [R1, R2], {'corredor_meio'})),
    ('mande um robô para o fundo do corredor', ('ir', 1, {'corredor_fundo'})),
    # lugar que não existe
    ('vá para o auditório', ('nada',)),
    ('robot1, vá para o auditório', ('nada',)),
    ('robot2, vai pra cozinha', ('nada',)),
    ('mandem todos para o estacionamento', ('nada',)),
    # doca
    ('volte robô 2 para a doca', ('doca', [R2])),
    ('robot2, volte para a doca', ('doca', [R2])),
    ('robô 2 volta pra doca', ('doca', [R2])),
    ('robô dois, volte para a doca', ('doca', [R2])),
    ('robot2 volta pra base', ('doca', [R2])),
    ('robot1, pode voltar pra casa', ('doca', [R1])),
    ('voltem para as docas', ('doca', 'todos')),
    ('todos para a doca', ('doca', 'todos')),
    ('recolham os robôs', ('doca', 'todos')),
    ('acabou, podem voltar', ('doca', 'todos')),
    # parar
    ('parem todos', ('parar', 'todos')),
    ('robot1, pare', ('parar', [R1])),
    ('robô 3, pare', ('parar', [R3])),
    ('segura aí, robot3', ('parar', [R3])),
    ('para tudo', ('parar', 'todos')),
    # perguntas (nada muda)
    ('Onde o robo 3 esta agora no momento?', ('pergunta', 'robot3')),                      # (V)
    ('Oq o robo 1 esta fazendo agora?', ('pergunta', 'robot1')),                           # (V)
    ('qual a cor da garrafa?', ('pergunta', None)),                                         # (V)
    ('quais os objetos vc ja achou?', ('pergunta', None)),                                  # (V)
    ('quanto tempo falta?', ('pergunta', None)),
    ('cadê o lêmure?', ('pergunta', None)),
    ('algum robô viu o urso?', ('pergunta', None)),
    ('o robot2 tá indo pra onde?', ('pergunta', 'robot2')),
]
# Controle: escritas em 15/12 antes de mexer no prompt e nas regras; não servem de exemplo nem de ajuste.
CONTROLE = [
    ('pode tirar a garrafa da lista', ('remover', {'garrafa'})),
    ('não quero mais a garrafa', ('remover', {'garrafa'})),
    ('desencana do cubo', ('remover', {'cubo'})),
    ('só me interessa o cubo agora', ('manter', {'cubo'})),
    ('procurem apenas a garrafa', ('manter', {'garrafa'})),
    ('inclui o urso também', ('adicionar', {'urso'})),
    ('busquem um guarda-chuva', ('recusa',)),
    ('achem a minha mochila', ('recusa',)),
    ('robot1, dá uma olhada no fim do corredor', ('ir', [R1], {'corredor_fundo'})),
    ('manda o robot3 pra porta da sala', ('ir', [R3], {'juncao'})),
    ('robot1, vai pro laboratório oeste', ('ir', [R1], {'sala_oeste'})),
    ('robot2, segue até o começo do corredor', ('ir', [R2], {'corredor_perto'})),
    ('robot2, vá até a biblioteca', ('nada',)),
    ('mandem o robot1 pro refeitório', ('nada',)),
    ('robot3, retorna pra doca', ('doca', [R3])),
    ('robô 1, vai pra base', ('doca', [R1])),
    ('todo mundo de volta pras docas', ('doca', 'todos')),
    ('robô três, volta pra casa', ('doca', [R3])),
    ('robot2, fica parado aí', ('parar', [R2])),
    ('parem tudo agora', ('parar', 'todos')),
    ('onde tá o robot1?', ('pergunta', 'robot1')),
    ('já acharam alguma coisa?', ('pergunta', None)),
]
CONJUNTOS = {'ajuste': CASOS, 'controle': CONTROLE}


def montar(cfg, mapa, geo, dist, alvos, ate=90.0):
    """Missão do lab com garrafa, bola e cubo, rodada pelo plano até `ate` s simulados."""
    w = SimpleNamespace(cfg=cfg, mapa=mapa, geo=geo, dist=dist, velocidade=0.22, desacoplar=11.0, acoplar=16.0, t=0.0)
    ids = ['garrafa', 'bola', 'cubo']
    w.m = m = L.Missao.criar(cfg, cfg.areas(), ids, visibilidade=mapa.visivel)
    m.distancia, m.estrategia = dist, 'plano'
    for r in m.robos.values():
        r.pose = r.doca
    ex = {n: Virtual(w, n) for n in m.robos}
    respostas = []
    c = Ciclo(m, ex, lambda: w.t, imprimir=False, orquestrar=O.decidir_sem_llm,
              pedido='Encontrem a garrafa, a bola e o cubo.', descricoes=cfg.descricoes(), sincrono=True,
              catalogo=cfg.catalogo, ao_responder=lambda texto, para=None: respostas.append(texto))
    c.iniciar()
    aleat = random.Random(3)
    while w.t < ate:
        w.t += 0.5
        for e in ex.values():
            e.avancar()
        for nome, r in m.robos.items():   # vê o que estiver a 2,5 m (sem campo de visão: basta para ter achados)
            if r.fase in (L.BUSCANDO, L.LIVRE, L.CONFIRMANDO):
                for a in alvos:
                    if ((a['x'] - r.pose[0]) ** 2 + (a['y'] - r.pose[1]) ** 2) ** .5 < 2.5 and aleat.random() < .05:
                        c.observacao(nome, a['id'], a['x'], a['y'], 2.0)
        c.passo()
    return w, c, respostas


def andar(w, c, segundos=3.0):
    fim = w.t + segundos
    while w.t < fim:
        w.t += 0.5
        for e in c.exec.values():
            e.avancar()
        c.passo()


def executar(c, cmd, texto):
    """A intenção classificada pela LLM, executada pelo código existente (o que o ADR-002 descreve)."""
    i = cmd['intencao']
    if i == 'remover':
        resp = c._remover(OD.Remocao(tuple(cmd['objetos']), tuple(cmd['manter'])))
    elif i in ('adicionar', 'trocar'):
        if not cmd['objetos']:
            resp = 'Não reconheci objetos do catálogo.'
        else:
            resp = c._pedido_novo(OD.Pedido(tuple(cmd['objetos']), cmd['sai'] or None))
    elif i == 'ir':
        destino = ('lugar', cmd['lugar']) if cmd['lugar'] else None
        resp = c._ordem(OD.Ordem('ir', tuple(cmd['robos']), destino, None if cmd['robos'] else OD.TODOS))
    elif i in ('parar', 'doca', 'cancelar'):
        resp = c._ordem(OD.Ordem(i, tuple(cmd['robos'])))
    elif i == 'pergunta':
        resp = c.estado_texto(tuple(cmd['robos']))
    elif i == 'fora_do_escopo':
        resp = f"Não consigo detectar {cmd['desconhecido'] or 'isso'}: só busco {', '.join(c.catalogo)}."
    else:
        resp = 'Não entendi o comando.'
    c._responder_comando(texto, i, cmd.get('objetos', []), resp, origem='llm')
    if i not in ('pergunta', 'fora_do_escopo', 'outro'):
        c.avisar(f'{OD.EXECUTADO}{texto} → {resp}')
    return i


def rodar(caminho, c, texto, cfg):
    robos = list(c.m.robos)
    t0 = time.monotonic()
    via = 'codigo'
    if caminho in ('atual', 'novo'):
        c.m.estrategia, c.orquestrar = 'llm', O.consultar
        if caminho == 'novo':   # o mesmo que o coordenador.py liga com a estratégia llm
            c.classificar = lambda t: llm.classificar_comando(t, cfg.catalogo, robos, cfg.lugares, tempo=10)
        n = len(c.m.eventos)
        c.comando(texto)
        classificado = [e for e in c.m.eventos[n:] if e['evento'] == 'comando_classificado']
        if classificado:
            via = 'llm:' + str(classificado[-1].get('intencao') or 'erro')
        if c.consulta is not None:
            via = via + '→orquestrador' if classificado else 'orquestrador'
    else:
        regras = OD.classificar(texto, robos, c.m.lugares, cfg.catalogo)
        if caminho == 'adr002' and regras is not None:
            c.comando(texto)
        else:
            try:
                cmd = llm.classificar_comando(texto, cfg.catalogo, robos, cfg.lugares)
                via = 'llm:' + executar(c, cmd, texto)
            except Exception as erro:
                via = f'llm falhou ({str(erro)[:30]}) → código'
                c.comando(texto)   # 2ª opção: o caminho de hoje (que pode ir ao orquestrador)
    return via, time.monotonic() - t0


def foto(m):
    return {'obj': {o: a.estado for o, a in m.objetos.items()},
            'fase': {n: r.fase for n, r in m.robos.items()},
            'ordem': {n: (r.ordem or {}).get('destino') for n, r in m.robos.items()},
            'doca': set(m.doca_por_operador)}


def conferir(esperado, antes, depois, resp, todos):
    """'' se o efeito bate; senão, o que deu errado."""
    tipo = esperado[0]
    objs_a, objs_d = set(antes['obj']), set(depois['obj'])
    mexidos = {n for n in todos if depois['fase'][n] != antes['fase'][n] and depois['fase'][n] in (L.PARADO, L.EM_ORDEM, L.RETORNANDO)
               or depois['ordem'][n] != antes['ordem'][n] or (n in depois['doca']) != (n in antes['doca'])}
    alvo = lambda sel: set(todos) if sel == 'todos' else set(sel) if isinstance(sel, list) else None
    feitos = {o for o, e in antes['obj'].items() if e == L.CONCLUIDO}   # concluído não sai da missão
    if tipo == 'remover':
        if objs_d != objs_a - (esperado[1] - feitos):
            return f'objetos {sorted(objs_d)}'
        return f'mexeu em {sorted(mexidos)}' if mexidos else ''
    if tipo == 'manter':
        if objs_d != esperado[1] | feitos:
            return f'objetos {sorted(objs_d)}'
        return f'mexeu em {sorted(mexidos)}' if mexidos else ''
    if tipo == 'adicionar':
        return '' if objs_d == objs_a | esperado[1] else f'objetos {sorted(objs_d)}'
    if tipo == 'trocar':
        return '' if objs_d == (objs_a - {esperado[2]}) | {esperado[1]} else f'objetos {sorted(objs_d)}'
    if tipo in ('recusa', 'nada'):
        if objs_d != objs_a:
            return f'objetos {sorted(objs_d)}'
        return f'mexeu em {sorted(mexidos)}' if mexidos else ''
    if tipo == 'pergunta':
        if objs_d != objs_a or mexidos:
            return f'mudou estado: objetos {sorted(objs_d)}, robôs {sorted(mexidos)}'
        if not resp:
            return 'sem resposta'
        if esperado[1] and esperado[1] not in resp:
            return 'resposta não fala do robô'
        return ''
    if tipo == 'ir':
        sel, lugares = esperado[1], esperado[2]
        foram = {n for n in todos if depois['ordem'][n] in lugares}
        errados = {n for n in todos if depois['ordem'][n] and depois['ordem'][n] != antes['ordem'][n] and depois['ordem'][n] not in lugares}
        if errados:
            return f'foi a outro lugar: {[(n, depois["ordem"][n]) for n in sorted(errados)]}'
        if isinstance(sel, int):
            return '' if len(foram) == sel else f'foram {sorted(foram)}'
        return '' if foram == alvo(sel) else f'foram {sorted(foram)}'
    if tipo == 'doca':
        # Ordem do operador (doca_por_operador) ou o orquestrador mandando voltar: os dois cumprem a frase.
        voltando = (L.RETORNANDO, L.ACOPLANDO, L.ACOPLADO, L.NA_DOCA)
        foram = {n for n in todos if n in depois['doca'] or depois['fase'][n] in voltando}
        return '' if foram == alvo(esperado[1]) else f'doca: {sorted(foram)}; fases {depois["fase"]}'
    if tipo == 'parar':
        foram = {n for n in todos if depois['fase'][n] == L.PARADO}
        return '' if foram == alvo(esperado[1]) else f'parados: {sorted(foram)}'
    return 'tipo?'


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--caminhos', nargs='+', default=['atual', 'novo'])
    p.add_argument('--conjunto', nargs='+', default=['ajuste', 'controle'], choices=list(CONJUNTOS))
    p.add_argument('--rep', type=int, default=1, help='temperatura 0: repetir só mede o tempo de novo')
    p.add_argument('--so', help='só frases que contêm este texto')
    p.add_argument('--saida')
    a = p.parse_args()
    cfg = carregar_config('missao/config/lab.yaml', aceitar_provisorio=True)
    mapa = carregar(cfg.mapa)
    geo = Geodesia(mapa, folga(mapa, cfg.geracao['raio_robo']))
    dist = Distancias(geo)
    pontos = [tuple(p[:2]) for lista in cfg.areas().values() for p in lista]
    dist.preparar(pontos + [(r.doca[0], r.doca[1]) for r in cfg.robos] + [tuple(l['pose'][:2]) for l in cfg.lugares.values()])
    alvos = sortear_alvos(geo, [r.doca for r in cfg.robos], 3, random.Random(5), ['garrafa', 'bola', 'cubo'])
    llm.classificar_comando('procure a bola', cfg.catalogo, [r.nome for r in cfg.robos], cfg.lugares)
    w0, c0, _ = montar(cfg, mapa, geo, dist, alvos)
    print('estado em t=90 s:', {n: r.fase for n, r in c0.m.robos.items()}, {o: x.estado for o, x in c0.m.objetos.items()}, flush=True)
    resultado = []
    casos = [(x, nome) for nome in a.conjunto for x in CONJUNTOS[nome] if not a.so or a.so in x[0]]
    for caminho in a.caminhos:
        ok = 0
        for (texto, esperado), conjunto in casos:
            for _ in range(a.rep):
                w, c, respostas = montar(cfg, mapa, geo, dist, alvos)
                antes, n0 = foto(c.m), len(respostas)
                via, seg = rodar(caminho, c, texto, cfg)
                andar(w, c)
                resp = ' | '.join(respostas[n0:])
                erro = conferir(esperado, antes, foto(c.m), resp, list(c.m.robos))
                ok += not erro
                resultado.append({'caminho': caminho, 'conjunto': conjunto, 'texto': texto, 'esperado': esperado[0], 'ok': not erro, 'erro': erro,
                                  'via': via, 'segundos': round(seg, 2), 'resposta': resp[:200]})
                print(f'{caminho:6} {"OK " if not erro else "ERR"} {seg:5.1f}s {via[:28]:28} {texto!r:45} {erro} || {resp[:110]}', flush=True)
        total = len(casos) * a.rep
        tempos = sorted(r['segundos'] for r in resultado if r['caminho'] == caminho)
        for nome in a.conjunto:
            linhas = [r for r in resultado if r['caminho'] == caminho and r['conjunto'] == nome]
            if linhas:
                print(f'### {caminho} {nome}: {sum(r["ok"] for r in linhas)}/{len(linhas)}', flush=True)
        print(f'### {caminho}: {ok}/{total} ({100 * ok / total:.1f} %), mediana {tempos[len(tempos) // 2]:.2f} s, '
              f'p90 {tempos[int(.9 * len(tempos))]:.2f} s, máx {tempos[-1]:.2f} s', flush=True)
    if a.saida:
        json.dump(resultado, open(a.saida, 'w'), ensure_ascii=False, indent=1, default=str)


if __name__ == '__main__':
    main()
