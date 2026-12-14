"""Testes do estado do painel: os registros reais e eventos que ainda não aparecem em nenhum registro."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from estado import CONCLUIDO, EM_CONFIRMACAO, LOCALIZADO, NAO_ENCONTRADO, Estado  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
ENSAIO_1_5 = RAIZ / 'docs/registros/2026-12-10-ensaio-1-5/missao-20261210-190500.jsonl'
REGISTROS = sorted(RAIZ.glob('logs/missao-*.jsonl')) + [ENSAIO_1_5]


def reconstruir(caminho, robos=()):
    estado = Estado(robos)
    for linha in caminho.read_text(encoding='utf-8').splitlines():
        if linha.strip():
            estado.aplicar(json.loads(linha))
    return estado


@pytest.mark.parametrize('caminho', REGISTROS, ids=lambda p: p.name)
def test_todo_registro_reconstroi_e_vira_json(caminho):
    if '"evento": "inicio"' not in caminho.read_text(encoding='utf-8'):
        pytest.skip('rodada encerrada antes do início (ex.: ações do robô não encontradas)')
    estado = reconstruir(caminho)
    json.dumps(estado.instantaneo())
    assert estado.missao['iniciada']


def test_ensaio_1_5_um_robo_sem_confirmacao():
    estado = reconstruir(ENSAIO_1_5, ['robot1'])
    objetos = estado.objetos
    assert set(objetos) == {'cubo', 'bola'}
    for nome in ('cubo', 'bola'):
        assert objetos[nome]['estado'] == CONCLUIDO
        assert objetos[nome]['sem_confirmacao'] and objetos[nome]['achou'] == 'robot1'
        assert objetos[nome]['confirmou'] is None
    assert objetos['bola']['x'] == pytest.approx(-20.22)
    assert set(estado.avistados) == {'garrafa'}            # vista, fora do pedido, nunca concluída
    recusas = [r for d in estado.decisoes for r in d['recusas']]
    assert len(recusas) == 6 and all('concluídos' in r['motivo'] for r in recusas)
    fim = estado.missao['fim']
    assert fim['valido'] and fim['duracao'] == pytest.approx(228.0)
    assert estado.robos['robot1']['fase'] == 'acoplado'
    assert estado.instantaneo()['missao']['concluidos'] == 2


def eventos(estado, *lista):
    for e in lista:
        estado.aplicar(e)
    return estado


INICIO = {'t': 0.0, 'evento': 'inicio', 'pedido': 'ache a garrafa', 'alvos': ['garrafa'], 'limite': 600.0,
          'estrategia': 'llm'}


def test_confirmacao_por_outro_robo_e_reavaliacao():
    estado = eventos(Estado(['robot1', 'robot2']), INICIO,
                     {'t': 5.0, 'evento': 'localizado', 'objeto': 'garrafa', 'robo': 'robot1', 'x': 1.0, 'y': 2.0},
                     {'t': 6.0, 'evento': 'verificacao', 'objeto': 'garrafa', 'robo': 'robot2', 'x': 1.5, 'y': 2.0})
    garrafa = estado.objetos['garrafa']
    assert garrafa['estado'] == EM_CONFIRMACAO and garrafa['verificador'] == 'robot2'
    assert estado.robos['robot2']['tarefa'] == 'confirmar garrafa'
    eventos(estado, {'t': 9.0, 'evento': 'reavaliacao', 'objeto': 'garrafa', 'motivo': 'falhou'})
    assert garrafa['estado'] == LOCALIZADO and garrafa['verificador'] is None
    eventos(estado, {'t': 12.0, 'evento': 'concluido', 'objeto': 'garrafa', 'robo': 'robot2', 'relato': 'robot1',
                     'distancia': 0.3})
    assert garrafa['estado'] == CONCLUIDO and garrafa['achou'] == 'robot1' and garrafa['confirmou'] == 'robot2'
    assert garrafa['x'] == 1.0                              # a posição do relato continua


def test_retratado_volta_a_nao_encontrado():
    estado = eventos(Estado(), INICIO,
                     {'t': 5.0, 'evento': 'localizado', 'objeto': 'garrafa', 'robo': 'robot1', 'x': 1.0, 'y': 2.0},
                     {'t': 30.0, 'evento': 'retratado', 'objeto': 'garrafa', 'robos': ['robot2', 'robot3'],
                      'relato': ['robot1', 1.0, 2.0]})
    assert estado.objetos['garrafa']['estado'] == NAO_ENCONTRADO
    assert estado.objetos['garrafa']['achou'] is None


def test_pedido_acrescentado_a_partir_de_avistamento():
    estado = eventos(Estado(), INICIO,
                     {'t': 3.0, 'evento': 'avistado', 'objeto': 'bola', 'robo': 'robot3', 'x': 4.0, 'y': 1.0,
                      'lugar': None},
                     {'t': 8.0, 'evento': 'pedido_acrescentado', 'objeto': 'bola', 'origem': 'avistamento',
                      'robo': 'robot3', 'lugar': None})
    assert estado.objetos['bola']['estado'] == LOCALIZADO and estado.objetos['bola']['achou'] == 'robot3'
    assert 'bola' not in estado.avistados and estado.missao['alvos'] == ['garrafa', 'bola']


def test_chat_restante_e_ao_vivo():
    estado = eventos(Estado(['robot1']),
                     {'t': 0.0, 'evento': 'comando', 'texto': 'ache a garrafa'},
                     INICIO,
                     {'t': 0.1, 'evento': 'resposta', 'texto': 'Missão iniciada.', 'para': 'ache a garrafa'},
                     {'t': 100.0, 'evento': 'fase', 'robo': 'robot1', 'fase': 'buscando', 'pose': [1.0, 1.0]})
    assert [m['de'] for m in estado.chat] == ['operador', 'sistema']
    assert estado.missao['restante'] == 500.0
    estado.aplicar({'t': 101.0, 'evento': 'busca', 'robo': 'robot1', 'ponto': 7, 'area': 'sala', 'x': 3.0, 'y': 1.0})
    assert estado.robos['robot1']['fase'] == 'buscando' and estado.robos['robot1']['alvo'] == [3.0, 1.0]
    estado.aplicar_resumo({'restante': 480.0, 'robos': {'robot1': 'confirmando'}, 'objetos': {'garrafa': 'localizado'}})
    estado.aplicar_pose('robot1', 2.345, 1.0, 90.0)
    assert estado.missao['restante'] == 480.0
    assert estado.robos['robot1']['fase'] == 'confirmando' and estado.robos['robot1']['pose'] == [2.35, 1.0]
    assert estado.objetos['garrafa']['estado'] == 'localizado'


def test_falha_do_robo_com_motivo_e_aviso_nav2():
    from estado import itens_ambiente  # noqa: F401
    e = Estado(['robot1'])
    e.aplicar({'t': 1, 'evento': 'desacoplar_sem_prova', 'robo': 'robot1'})
    e.aplicar({'t': 2, 'evento': 'fase', 'robo': 'robot1', 'fase': 'falha', 'motivo': 'saída sem prova'})
    r = e.instantaneo()['robos']['robot1']
    assert (r['fase'], r['falha'], r['aviso']) == ('falha', 'saída sem prova', 'reinicie o Nav2 dele')
    e.aplicar({'t': 3, 'evento': 'fase', 'robo': 'robot1', 'fase': 'buscando'})
    assert e.robos['robot1']['falha'] is None and e.robos['robot1']['aviso'] is None


def test_itens_ambiente_ultima_linha_vale_e_desfecho():
    from estado import itens_ambiente
    linhas = [{'passo': 'nav2', 'robo': 'robot2', 'ok': None, 'detalhe': 'subindo'},
              {'passo': 'nav2', 'robo': 'robot2', 'ok': False, 'detalhe': 'sem /navigate'},
              {'passo': 'llm', 'robo': None, 'ok': True, 'detalhe': ''}]
    itens, fim = itens_ambiente(linhas)
    assert itens == [{'item': 'nav2: robot2', 'ok': False, 'detalhe': 'sem /navigate'},
                     {'item': 'llm', 'ok': True, 'detalhe': ''}] and fim is None
    assert itens_ambiente(linhas + [{'pronto': True, 'robos': ['robot1']}])[1]['robos'] == ['robot1']


def test_pose_antiga_so_em_fase_de_movimento():
    """PA5 (specs/correcao-pos-apresentacao): mais de 3 s sem amcl_pose só vira aviso com o robô em movimento."""
    e = Estado(['robot1', 'robot2'])
    e.aplicar_pose('robot1', 1.0, 2.0, 0.0, agora=100.0)
    e.aplicar_pose('robot2', 3.0, 4.0, 0.0, agora=100.0)
    e.robos['robot1']['fase'] = 'buscando'
    e.robos['robot2']['fase'] = 'acoplado'      # na doca o AMCL não publica: não é aviso
    r = e.instantaneo(agora=104.5)['robos']
    assert (r['robot1']['idade'], r['robot1']['pose_antiga']) == (4.5, True)
    assert (r['robot2']['idade'], r['robot2']['pose_antiga']) == (4.5, False)
    assert e.instantaneo(agora=102.0)['robos']['robot1']['pose_antiga'] is False


def test_sem_pose_ao_vivo_nao_tem_idade():
    """Reprodução (pose dos eventos `fase`, sem relógio da amcl_pose): sem idade e sem aviso."""
    e = Estado(['robot1'])
    e.aplicar({'t': 1, 'evento': 'fase', 'robo': 'robot1', 'fase': 'buscando', 'pose': [1, 2]})
    r = e.instantaneo(agora=999.0)['robos']['robot1']
    assert r['idade'] is None and r['pose_antiga'] is False and r['pose'] == [1, 2]
    json.dumps(e.instantaneo())
