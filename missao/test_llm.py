"""Validação das respostas da LLM, sem servidor."""

from pathlib import Path

from missao import llm
from missao.config import carregar_config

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


def test_qualquer_nome_do_objeto_vale_no_pedido():
    catalogo = carregar_config(Path(__file__).parent / 'config/lab.yaml', aceitar_provisorio=True).catalogo
    for pedido, alvo in (('ache o cube', 'cubo'), ('procure o cub', 'cubo'), ('cadê o rubik', 'cubo'),
                         ('ache a bottle', 'garrafa'), ('uma garraf', 'garrafa'), ('a bola de futebol', 'bola'),
                         ('bola de vôlei', 'bola'), ('o ursinho', 'urso')):
        assert llm.alvos_por_palavras(pedido, catalogo) == [alvo], pedido
        assert llm.apoiado(pedido, alvo, catalogo[alvo]), pedido
    assert llm.alvos_por_palavras('um copo de água', catalogo) == []
