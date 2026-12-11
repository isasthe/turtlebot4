"""Teste de bancada do no_camera.py, sem câmera nem robô: detecções sintéticas e TF fixo.

Roda no container (precisa de rclpy, vision_msgs e message_filters):
    python3 -m pytest visao/test_no_camera.py -q
"""
import json
import sys
from pathlib import Path

import pytest

rclpy = pytest.importorskip('rclpy')
pytest.importorskip('vision_msgs')
pytest.importorskip('message_filters')

from geometry_msgs.msg import TransformStamped  # noqa: E402
from sensor_msgs.msg import Image  # noqa: E402
from vision_msgs.msg import Detection2D, Detection2DArray, ObjectHypothesisWithPose  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import visao.no_camera as nc  # noqa: E402

CLASSES = ['person', 'teddy bear', 'rubiks_cube']


class Captura(Exception):
    pass


def montar(tmp_path, monkeypatch, parametros=()):
    """Roda o main() do nó até o spin e devolve (chegou, publicadas, linhas_do_log, buffer)."""
    modelo = tmp_path / 'modelo.json'
    modelo.write_text(json.dumps({'mappings': {'labels': CLASSES}}))
    argv = ['no_camera', '--ros-args', '-r', '__ns:=/robot1', '-p', f'modelo:={modelo}',
            *[a for p in parametros for a in ('-p', p)]]
    estado = {}

    class Sincronizador:
        def __init__(self, *a, **k):
            pass

        def registerCallback(self, cb):
            estado['chegou'] = cb

    class BufferGuardado(nc.Buffer):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            estado['tf'] = self

    def parar(no):
        estado['no'] = no
        raise Captura

    monkeypatch.setattr(sys, 'argv', argv)
    monkeypatch.setattr(nc, 'ApproximateTimeSynchronizer', Sincronizador)
    monkeypatch.setattr(nc, 'Buffer', BufferGuardado)
    monkeypatch.setattr(nc.rclpy, 'spin', parar)
    orig_init = nc.rclpy.init
    monkeypatch.setattr(nc.rclpy, 'init', lambda *a, **k: orig_init(args=argv))
    with pytest.raises(Captura):
        nc.main()
    no = estado['no']
    publicadas, linhas = [], []
    for pub in no.publishers:
        if pub.topic_name == '/missao/observacao':
            pub.publish = lambda m: publicadas.append(json.loads(m.data))
    no.get_logger().info = lambda texto, **k: linhas.append(texto)
    return estado, publicadas, linhas


def tf_fixo(buffer):
    """Câmera a 0,24 m do chão olhando para a frente; robô na origem do mapa."""
    from builtin_interfaces.msg import Time as TimeMsg
    for pai, filho, z in (('base_footprint', 'oakd_rgb_camera_optical_frame', 0.24),
                          ('map', 'base_footprint', 0.0)):
        t = TransformStamped()
        t.header.frame_id, t.child_frame_id = pai, filho
        t.header.stamp = TimeMsg(sec=0, nanosec=0)
        t.transform.translation.z = z
        if filho == 'oakd_rgb_camera_optical_frame':
            # óptico: z para a frente, x para a direita, y para baixo
            t.transform.rotation.x, t.transform.rotation.y = -0.5, 0.5
            t.transform.rotation.z, t.transform.rotation.w = -0.5, 0.5
        else:
            t.transform.rotation.w = 1.0
        buffer.set_transform_static(t, 'teste')


def quadro():
    q = Image()
    q.header.frame_id = 'oakd_rgb_camera_optical_frame'
    q.height = q.width = 640
    q.encoding = 'rgb8'
    q.step = 640 * 3
    q.data = bytes(640 * 640 * 3)
    return q


def deteccao(classe, score, caixa):
    u0, v0, u1, v1 = caixa
    d = Detection2D()
    h = ObjectHypothesisWithPose()
    h.hypothesis.class_id, h.hypothesis.score = str(CLASSES.index(classe)), float(score)
    d.results.append(h)
    d.bbox.center.position.x, d.bbox.center.position.y = (u0 + u1) / 2, (v0 + v1) / 2
    d.bbox.size_x, d.bbox.size_y = float(u1 - u0), float(v1 - v0)
    m = Detection2DArray()
    m.detections.append(d)
    return m


@pytest.fixture
def ros():
    yield
    if rclpy.ok():
        rclpy.shutdown()


def rodar(estado, msg, vezes=3):
    for _ in range(vezes):
        estado['chegou'](msg, quadro())


def test_urso_no_meio_da_imagem_vira_observacao_e_vai_ao_log(tmp_path, monkeypatch, ros):
    estado, publicadas, linhas = montar(tmp_path, monkeypatch)
    tf_fixo(estado['tf'])
    rodar(estado, deteccao('teddy bear', 0.89, (290, 350, 431, 586)))     # caixa da foto de 10/12, a ~1 m
    assert publicadas and publicadas[0]['objeto'] == 'urso'
    assert any('candidata' in t for t in linhas) and any('OBSERVAÇÃO' in t for t in linhas)


def test_filtro_de_borda_desligado_por_padrao_mas_registra_a_borda(tmp_path, monkeypatch, ros):
    estado, publicadas, linhas = montar(tmp_path, monkeypatch)
    tf_fixo(estado['tf'])
    rodar(estado, deteccao('teddy bear', 0.73, (601, 347, 640, 485)))     # urso cortado ao meio, medido em 11/12
    assert publicadas                                                       # sem filtro, passa
    assert any('na borda; filtro desligado' in t for t in linhas)


def test_filtro_de_borda_ligado_descarta_a_caixa_no_canto(tmp_path, monkeypatch, ros):
    estado, publicadas, linhas = montar(tmp_path, monkeypatch, ['borda:=3'])
    tf_fixo(estado['tf'])
    rodar(estado, deteccao('teddy bear', 0.73, (601, 347, 640, 485)))
    assert not publicadas and any('filtro ligado' in t for t in linhas)


def test_confianca_baixa_e_sem_tf_aparecem_no_log(tmp_path, monkeypatch, ros):
    estado, publicadas, linhas = montar(tmp_path, monkeypatch)
    rodar(estado, deteccao('teddy bear', 0.10, (290, 350, 431, 586)), vezes=1)
    rodar(estado, deteccao('teddy bear', 0.89, (290, 350, 431, 586)), vezes=1)   # sem TF nenhum
    assert any('confiança abaixo' in t for t in linhas)
    assert any('sem posição no chão' in t for t in linhas)
    assert not publicadas


def test_piso_tatil_largo_demais_nao_vira_cubo_mas_o_cubo_real_sim(tmp_path, monkeypatch, ros):
    estado, publicadas, linhas = montar(tmp_path, monkeypatch)
    tf_fixo(estado['tf'])
    rodar(estado, deteccao('rubiks_cube', 0.75, (485, 385, 639, 610)))    # piso tátil de 10/12: ~0,12 m de largura
    assert not publicadas and any('largura' in t and 'cubo' in t for t in linhas)
    rodar(estado, deteccao('rubiks_cube', 0.48, (271, 471, 321, 527)))    # cubo real a ~1 m: ~0,05 m
    assert publicadas and publicadas[0]['objeto'] == 'cubo'


def test_largura_do_cubo_pode_ser_desligada(tmp_path, monkeypatch, ros):
    estado, publicadas, _ = montar(tmp_path, monkeypatch, ['largura_cubo:=0.0'])
    tf_fixo(estado['tf'])
    rodar(estado, deteccao('rubiks_cube', 0.75, (485, 385, 639, 610)))
    assert publicadas
