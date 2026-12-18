"""Herança entre configurações (`base:`), usada pelos modos do maze."""

from pathlib import Path

import pytest
import yaml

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
    from missao.logica import setor_de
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


def test_robo_sem_doca_pega_doca_extra_ou_recusa(monkeypatch):
    monkeypatch.setenv('ISAC_ROBOS', 'robot1 robot4')
    with pytest.raises(ValueError, match='robot4 sem doca'):
        carregar_config(CONFIG / 'lab.yaml')
    variante = CONFIG / 'teste-extras.yaml'     # junto do lab.yaml: os caminhos do mapa são relativos a ele
    variante.write_text('base: lab.yaml\ndocas_extras: [[-20.0, -1.5, 5.0]]\n')
    try:
        robos = {r.nome: r.doca for r in carregar_config(variante).robos}
    finally:
        variante.unlink()
    assert robos['robot4'] == (-20.0, -1.5, 5.0) and set(robos) == {'robot1', 'robot4'}


def test_areas_busca_limita_as_areas_e_recusa_nome_desconhecido():
    from dataclasses import replace
    lab = carregar_config(CONFIG / 'lab.yaml')
    docas = replace(lab, areas_busca=['sala_leste'])
    assert list(docas.areas()) == ['sala_leste'] and list(docas.descricoes()) == ['sala_leste']
    assert docas.areas()['sala_leste'] == lab.areas()['sala_leste'] and docas.robos == lab.robos
    with pytest.raises(ValueError, match='cozinha'):
        replace(docas, areas_busca=['cozinha']).areas()



def test_limites_setores_fecham_lado_sem_limite():
    """Lado null do setor: 1 m além do ponto extremo dele (como o desenhar_setores.py desenhava)."""
    cfg = carregar_config(Path(__file__).parent / 'config' / 'lab.yaml')
    setores = {nome: (x, y) for nome, x, y in cfg.limites_setores()}
    pontos = yaml.safe_load(Path(cfg.pontos).read_text())['areas']['sala_oeste']['pontos']
    (x0, x1), (y0, y1) = setores['sala_oeste']          # x: [null, -1.65], y: [-0.6, null] (mapa de 17/12)
    assert x0 == min(p[0] for p in pontos) - 1.0 and x1 == -1.65
    assert y0 == -0.6 and y1 == max(p[1] for p in pontos) + 1.0
