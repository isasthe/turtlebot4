"""18/12: frases sem acento e sem vírgula, como o operador pode digitar no teste final, e o lugar que não existe.

As regras do código (sem LLM) têm de entender a frase igual com e sem acento e vírgula. O caminho da LLM não é
testado aqui (precisa do servidor no ar).
"""

import unicodedata

from missao import ordem as OD
from missao.config import carregar_lugares
from missao.medir_comandos import CASOS, CONTROLE
from missao.test_comandos import CATALOGO_LAB
from missao.test_ordem import buscando, montar

ROBOS = ['robot1', 'robot2', 'robot3']


def simples(frase):
    """Sem acento e sem vírgula."""
    sem = ''.join(c for c in unicodedata.normalize('NFKD', frase) if not unicodedata.combining(c))
    return sem.replace(',', '')


def regras(frase, lugares):
    return (OD.interpretar(frase, ROBOS, lugares, CATALOGO_LAB), OD.interpretar_remocao(frase, CATALOGO_LAB),
            OD.interpretar_pergunta(frase, ROBOS), OD.interpretar_pedido(frase, ROBOS, lugares, CATALOGO_LAB),
            OD.fora_do_catalogo(frase, CATALOGO_LAB, lugares), OD.lugar_inexistente(frase, lugares, CATALOGO_LAB))


def test_sem_acento_e_sem_virgula_as_regras_entendem_igual():
    lugares = carregar_lugares('missao/config/lab-lugares.yaml')
    diferentes = [f for f, _ in CASOS + CONTROLE if regras(f, lugares) != regras(simples(f), lugares)]
    assert diferentes == []


def test_lugar_inexistente_so_para_destino_que_nao_existe():
    lugares = carregar_lugares('missao/config/lab-lugares.yaml')
    assert OD.lugar_inexistente('vá para o teatro', lugares) == 'teatro'
    assert OD.lugar_inexistente('robot1, vá para o teatro', lugares) == 'teatro'
    assert OD.lugar_inexistente('robot2 vai pra cozinha', lugares) == 'cozinha'
    assert OD.lugar_inexistente('robot2, vá até a biblioteca', lugares) == 'biblioteca'
    assert OD.lugar_inexistente('mande dois robôs para o ginásio de esportes', lugares) == 'ginasio de esportes'
    assert OD.lugar_inexistente('robot1, vá para a sala de jogos', lugares) is None    # "sala" apoia um lugar: a LLM
    # Lugar, apelido, prefixo ou objeto: não é inexistente (a regra ou a LLM resolve).
    for frase, esperado in CASOS + CONTROLE:
        if esperado[0] == 'ir':
            assert OD.lugar_inexistente(frase, lugares, CATALOGO_LAB) is None, frase
    assert OD.lugar_inexistente('robot1, vá até a garrafa', lugares, CATALOGO_LAB) is None
    assert OD.lugar_inexistente('robot1, vá para x=1 y=2', lugares, CATALOGO_LAB) is None


def test_lugar_inexistente_responde_sem_chamar_a_llm():
    m, c, ex, relogio, respostas = montar()
    buscando(m, c)
    chamadas = []
    c.classificar = lambda texto: chamadas.append(texto)
    c.comando('robot1, vá para o teatro')
    c.comando('vá para o teatro')
    assert chamadas == []
    assert respostas == ['Não há lugar chamado "teatro". Lugares conhecidos: ponto_leste, longe; '
                         'ou diga x=<m> y=<m>.'] * 2


def test_llm_que_estoura_o_tempo_responde_na_hora_sem_o_orquestrador():
    m, c, ex, relogio, respostas = montar()
    buscando(m, c)
    consultas = []
    c.orquestrar = lambda *a: consultas.append(a) or ([], '')

    def lenta(texto):
        raise TimeoutError('timed out')

    c.classificar = lenta
    c.comando('robot1, dá uma olhada lá no ponto_leste')
    assert consultas == []
    assert respostas[-1].startswith('A LLM não respondeu em')
