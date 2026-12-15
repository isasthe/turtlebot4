"""Histórico da conversa e nova subida pelo terminal (pendências do painel de 14/12, feitas em 15/12). Sem ROS."""
import json
import sys
import threading
import time
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from estado import Conversa  # noqa: E402
from painel import Painel, acompanhar_ambiente, criar_handler, decidir_rodada  # noqa: E402


# ---------- conversa ----------

def test_resposta_diz_quem_entendeu_e_o_arquivo_guarda_tudo(tmp_path):
    arquivo = tmp_path / 'conversa.jsonl'
    c = Conversa(arquivo)
    c.evento({'t': 5.0, 'evento': 'comando', 'texto': 'deixa o cubo pra lá'}, '10:00:01')
    c.evento({'t': 5.0, 'evento': 'comando_interpretado', 'texto': 'deixa o cubo pra lá', 'intencao': 'remover',
              'origem': 'llm'}, '10:00:03')
    c.evento({'t': 5.0, 'evento': 'resposta', 'texto': 'Removido da busca: cubo.', 'para': 'deixa o cubo pra lá'},
             '10:00:03')
    c.evento({'t': 9.0, 'evento': 'resposta', 'texto': 'robot1 localizou a bola.', 'para': None}, '10:00:07')
    assert [(m['de'], m.get('origem')) for m in c.itens] == [('operador', None), ('sistema', 'LLM'), ('sistema', None)]
    assert c.itens[1]['intencao'] == 'remover'
    linhas = [json.loads(l) for l in arquivo.read_text().splitlines()]
    assert [m['texto'] for m in linhas] == [m['texto'] for m in c.itens]


def test_nao_entregue_fica_na_conversa_com_o_motivo():
    c = Conversa()
    c.nao_entregue('encontre a garrafa', 'Coordenador fora do ar: nada ouve /missao/comando.', '09:59:00')
    assert c.itens[0] == {'de': 'operador', 'texto': 'encontre a garrafa', 'hora': '09:59:00', 'entregue': False}
    assert c.itens[1]['de'] == 'painel' and 'Coordenador fora do ar' in c.itens[1]['texto']


def test_conversa_sobrevive_a_nova_rodada_com_um_separador():
    p = Painel(['robot1'], None, 'ao vivo')
    p.novo_registro('missao-1.jsonl')                       # a primeira não põe separador
    p.evento({'t': 1.0, 'evento': 'comando', 'texto': 'encontre a garrafa'})
    p.evento({'t': 1.0, 'evento': 'resposta', 'texto': 'Missão iniciada.', 'para': 'encontre a garrafa'})
    p.novo_registro('missao-2.jsonl')
    p.evento({'t': 0.5, 'evento': 'comando', 'texto': 'encontre o cubo'})
    chat = p.instantaneo()['chat']
    assert [m['texto'] for m in chat] == ['encontre a garrafa', 'Missão iniciada.', 'Nova rodada (missao-2.jsonl)',
                                         'encontre o cubo']
    assert chat[2]['separador'] and p.estado.chat[-1]['texto'] == 'encontre o cubo'   # o estado recomeçou; a conversa não


def test_pedido_recusado_pelo_servidor_fica_na_conversa(tmp_path):
    p = Painel(['robot1'], None, 'ao vivo', conversa=tmp_path / 'c.jsonl')
    p.comandos = lambda acao, corpo: {'ok': False, 'erro': 'Coordenador fora do ar: nada ouve /missao/comando.'}
    servidor = ThreadingHTTPServer(('127.0.0.1', 0), criar_handler(p))
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    try:
        pedido = urllib.request.Request(f'http://127.0.0.1:{servidor.server_port}/comando', method='POST',
                                        data=json.dumps({'texto': 'encontre a garrafa'}).encode(),
                                        headers={'Content-Type': 'application/json'})
        with urllib.request.urlopen(pedido, timeout=5) as r:
            assert json.load(r)['ok'] is False
    finally:
        servidor.shutdown()
    assert [(m['de'], m.get('entregue')) for m in p.conversa.itens] == [('operador', False), ('painel', None)]
    assert len((tmp_path / 'c.jsonl').read_text().splitlines()) == 2


# ---------- nova subida pelo terminal ----------

def test_decidir_rodada():
    pronto = {'pronto': True, 'robos': ['robot1', 'robot3']}
    assert decidir_rodada(pronto, False, [], False, False) == ('iniciar', ['robot1', 'robot3'])
    assert decidir_rodada(pronto, True, ['robot1'], False, False) == ('reiniciar', ['robot1', 'robot3'])
    assert decidir_rodada(pronto, True, ['robot3', 'robot1'], False, False) == ('manter', None)
    acao, texto = decidir_rodada(pronto, True, ['robot1'], True, False)       # missão em andamento: não mexe
    assert acao == 'manter' and 'próxima rodada' in texto
    assert decidir_rodada(pronto, False, ['robot1'], True, True)[0] == 'iniciar'   # a anterior acabou
    falhou = {'pronto': False, 'robos': [], 'detalhe': 'Nav2'}
    assert decidir_rodada(falhou, False, [], False, False) == ('falhou', 'Ambiente não ficou pronto: Nav2')
    assert decidir_rodada(falhou, True, ['robot1'], False, False)[0] == 'manter'


class PainelFalso:
    def __init__(self):
        self.vivo = {}

    def atualizar_vivo(self, **dados):
        self.vivo.update(dados)


def esperar(condicao, prazo=5.0):
    fim = time.monotonic() + prazo
    while time.monotonic() < fim:
        if condicao():
            return True
        time.sleep(0.02)
    return False


def test_segue_a_subida_mais_nova_e_entrega_cada_desfecho(tmp_path):
    linha = lambda **d: json.dumps(d) + '\n'
    primeiro = tmp_path / 'ambiente-20261215-100000.jsonl'
    primeiro.write_text(linha(passo='nav2', robo='robot1', ok=False, detalhe='120 s')
                        + linha(pronto=True, robos=['robot3']))
    antigo = tmp_path / 'ambiente-20261214-090000.jsonl'     # de ontem: ignorado
    antigo.write_text(linha(pronto=True, robos=['robot2']))
    painel, desfechos, parar = PainelFalso(), [], threading.Event()
    t = threading.Thread(target=acompanhar_ambiente, args=(painel, primeiro, desfechos.append, tmp_path,
                                                           time.time() - 1, parar, 0.02), daemon=True)
    import os
    os.utime(antigo, (0, 0))
    t.start()
    try:
        assert esperar(lambda: len(desfechos) == 1)
        assert painel.vivo['ambiente'] == [{'item': 'nav2: robot1', 'ok': False, 'detalhe': '120 s'}]
        # Outro subir.sh --lab, pelo terminal: arquivo novo, com outra marca.
        novo = tmp_path / 'ambiente-20261215-101500.jsonl'
        novo.write_text(linha(passo='nav2', robo='robot1', ok=True, detalhe=''))
        assert esperar(lambda: painel.vivo.get('ambiente_arquivo') == novo.name
                       and painel.vivo['ambiente'] == [{'item': 'nav2: robot1', 'ok': True, 'detalhe': ''}])
        with novo.open('a') as f:
            f.write(linha(pronto=True, robos=['robot1', 'robot3']))
        assert esperar(lambda: len(desfechos) == 2)
        assert desfechos == [{'pronto': True, 'robos': ['robot3']}, {'pronto': True, 'robos': ['robot1', 'robot3']}]
    finally:
        parar.set()
        t.join(2)
