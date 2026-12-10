"""Herança entre configurações (`base:`), usada pelos modos do maze."""

from pathlib import Path

import pytest

from missao.config import carregar_config, ler_yaml

CONFIG = Path(__file__).resolve().parent / 'config'


def test_variante_herda_e_troca_so_o_que_declara(tmp_path):
    (tmp_path / 'pai.yaml').write_text('a: 1\npercepcao: {alcance: 2.0, detector: yoloe_hsv}\ncatalogo: {x: um}\n')
    (tmp_path / 'filho.yaml').write_text('base: pai.yaml\npercepcao: {detector: hsv}\ncatalogo: {y: dois}\n')
    dados = ler_yaml(tmp_path / 'filho.yaml')
    assert dados == {'a': 1, 'percepcao': {'alcance': 2.0, 'detector': 'hsv'}, 'catalogo': {'y': 'dois'}}


def test_os_dois_modos_do_maze_carregam_com_as_mesmas_docas():
    real, primitivas = carregar_config(CONFIG / 'maze.yaml'), carregar_config(CONFIG / 'maze-primitivas.yaml')
    assert real.robos == primitivas.robos and real.percepcao['alcance'] == primitivas.percepcao['alcance']
    assert real.percepcao['detector'] == 'yoloe_hsv' and primitivas.percepcao['detector'] == 'hsv'
    assert set(real.percepcao['yoloe']['classes']) == set(real.catalogo)
    assert 'garrafa' in primitivas.catalogo and 'garrafa' not in real.catalogo
    assert all(a.get('modelo') for a in real.simulacao['alvos'])


def test_setor_de_primeiro_retangulo_que_contem():
    from missao.gerar_pontos import setor_de
    setores = [{'nome': 'sala', 'y': [-7.8, None]}, {'nome': 'juncao', 'x': [-29.0, None]}, {'nome': 'corredor'}]
    assert setor_de(-25.0, -3.0, setores) == 'sala'
    assert setor_de(-26.0, -9.0, setores) == 'juncao'
    assert setor_de(-40.0, -9.0, setores) == 'corredor'
    assert setor_de(-40.0, -9.0, setores[:2]) is None


def test_isac_robos_deixa_so_parte_da_frota(monkeypatch):
    monkeypatch.setenv('ISAC_ROBOS', 'robot2')
    assert [r.nome for r in carregar_config(CONFIG / 'lab.yaml').robos] == ['robot2']
    monkeypatch.setenv('ISAC_ROBOS', 'robot9')
    with pytest.raises(ValueError):
        carregar_config(CONFIG / 'lab.yaml')


def test_areas_busca_limita_as_areas_e_recusa_nome_desconhecido():
    from dataclasses import replace
    docas = carregar_config(CONFIG / 'lab-docas.yaml')
    assert list(docas.areas()) == ['sala_leste'] and list(docas.descricoes()) == ['sala_leste']
    assert len(docas.areas()['sala_leste']) == 7 and docas.robos == carregar_config(CONFIG / 'lab.yaml').robos
    with pytest.raises(ValueError, match='cozinha'):
        replace(docas, areas_busca=['cozinha']).areas()


def test_excluir_pontos_pula_os_numerados_e_recusa_numero_inexistente():
    from dataclasses import replace
    sala = carregar_config(CONFIG / 'lab-sala.yaml')
    areas = sala.areas()
    assert list(areas) == ['sala_leste', 'sala_oeste'] and len(areas['sala_leste']) == 5
    assert (-24.42, -5.38, 105.0) not in areas['sala_leste'] and (-23.87, -6.52, 0.0) not in areas['sala_leste']
    with pytest.raises(ValueError, match='excluir_pontos'):
        replace(sala, excluir_pontos={'sala_leste': [9]}).areas()


def test_ensaio_1_5_tira_os_pontos_3_e_5_e_o_desafio_fica_igual():
    ensaio = carregar_config(CONFIG / 'ensaio-1-5.yaml')
    todos = carregar_config(CONFIG / 'lab-docas.yaml').areas()['sala_leste']
    assert ensaio.areas()['sala_leste'] == [p for i, p in enumerate(todos) if i not in (3, 5)]
    assert ensaio.ensaio['sem_confirmacao'] is True
    assert ensaio.ensaio['repetir_pontos'] is True
    assert carregar_config(CONFIG / 'lab.yaml').ensaio == {}
