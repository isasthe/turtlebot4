"""Validação das respostas da LLM, sem servidor."""

from missao import llm

CATALOGO = {'garrafa': 'garrafa amarela com tampa preta', 'mochila': 'mochila azul',
            'cone': 'cone laranja de sinalização', 'bola': 'bola verde'}


def test_apoio_por_atributo_ou_nome():
    assert llm.apoiado('aquela de tampa preta', 'garrafa', CATALOGO['garrafa'])
    assert llm.apoiado('procurem os cones', 'cone', CATALOGO['cone'])
    assert not llm.apoiado('Ache o guarda-chuva', 'mochila', CATALOGO['mochila'])


def test_regra_por_palavras():
    assert llm.alvos_por_palavras('Encontre a garrafa e a bola', CATALOGO) == ['garrafa', 'bola']
    assert llm.alvos_por_palavras('Ache o guarda-chuva', CATALOGO) == []


def test_sem_servidor_cai_na_regra():
    alvos, origem = llm.interpretar_pedido('Encontre a mochila', CATALOGO, url='http://127.0.0.1:9/x')
    assert alvos == ['mochila'] and origem.startswith('regra')
