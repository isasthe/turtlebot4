"""Bancada da fase 0: cada objeto do maze.yaml a 1, 1,5 e 2 m de um robô parado, quadros com a verdade no nome.

Uso, no container da simulação (frota no ar, objetos baixados por scripts/baixar_visao.sh):
    python3 docs/registros/2026-12-02-visao-objetos-testes/bancada.py capturar logs/fase0
    python3 docs/registros/2026-12-02-visao-objetos-testes/bancada.py avaliar logs/fase0 > tabela.md

`capturar` põe os 3 robôs em corredores que não se enxergam (escolhidos com missao/mapa.py), de frente
para o leste, e em cada cena um objeto diferente na frente de cada um. Grava QUADROS imagens por robô e
cena: <cena>-<robo>-<objeto>-<distancia>-<n>.png. Teletransporta os robôs: suba a frota de novo antes
de uma rodada da missão.

`avaliar` roda os detectores yoloe e yoloe_hsv sobre os quadros e compara com a verdade do nome:
um alvo deve sair com o seu id; um distrator não deve sair como nada (no yoloe, a confusão é o que se mede).
Só serve a este teste; o código da missão não depende dele.
"""

import sys
import time
from collections import defaultdict
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(RAIZ))
from missao.config import carregar_config  # noqa: E402

CONFIG = RAIZ / 'missao' / 'config' / 'maze.yaml'
FAIXAS = {'robot1': (-8.5, -5.0), 'robot2': (-8.5, 6.0), 'robot3': (-4.0, 0.5)}   # de frente para +x
DISTANCIAS = (1.0, 1.5, 2.0)
QUADROS = 5


def objetos():
    sim = carregar_config(CONFIG, aceitar_provisorio=True).simulacao
    return [*sim['alvos'], *sim['distratores']]


def capturar(pasta):
    import subprocess

    import cv2
    import rclpy
    from cv_bridge import CvBridge
    from rclpy.qos import qos_profile_sensor_data
    from sensor_msgs.msg import Image

    from missao.percepcao_simulada import criar_no_gazebo, remover_do_gazebo

    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    for robo, (x, y) in FAIXAS.items():
        r = subprocess.run(['ign', 'service', '-s', '/world/maze/set_pose', '--reqtype', 'ignition.msgs.Pose',
                            '--reptype', 'ignition.msgs.Boolean', '--timeout', '6000', '--req',
                            f'name: "{robo}/turtlebot4", position: {{x: {x}, y: {y}, z: 0.01}}, '
                            'orientation: {z: 0, w: 1}'], capture_output=True, text=True, timeout=15)
        print(f'{robo} em ({x}, {y}): {"ok" if "data: true" in r.stdout else "FALHOU " + r.stdout + r.stderr}',
              flush=True)

    lista = objetos()
    pares = [(o, d) for d in DISTANCIAS for o in lista]           # cada objeto em cada distância
    cenas = [pares[i:i + len(FAIXAS)] for i in range(0, len(pares), len(FAIXAS))]

    rclpy.init()
    node = rclpy.create_node('bancada_visao')
    ponte, ultimo = CvBridge(), {}
    for robo in FAIXAS:
        node.create_subscription(Image, f'/{robo}/oakd/rgb/preview/image_raw',
                                 lambda m, r=robo: ultimo.__setitem__(r, m), qos_profile_sensor_data)

    def esperar(segundos):
        fim = time.time() + segundos
        while time.time() < fim:
            rclpy.spin_once(node, timeout_sec=0.05)

    for n, cena in enumerate(cenas):
        for o in lista:
            remover_do_gazebo('maze', o['id'])
        for robo, (o, d) in zip(FAIXAS, cena):
            x, y = FAIXAS[robo]
            ok = criar_no_gazebo('maze', {**o, 'x': x + d, 'y': y, 'guinada': o.get('guinada', 0.0)})
            print(f'cena {n:02d}: {robo} vê {o["id"]} a {d} m ({"criado" if ok else "NÃO criado"})', flush=True)
        esperar(3.0)                                               # renderização e quadros novos
        for i in range(QUADROS):
            ultimo.clear()
            esperar(0.4)
            for robo, (o, d) in zip(FAIXAS, cena):
                if robo in ultimo:
                    imagem = ponte.imgmsg_to_cv2(ultimo[robo], 'bgr8')
                    cv2.imwrite(str(pasta / f'{n:02d}-{robo}-{o["id"]}-{d}-{i}.png'), imagem)
    for o in lista:
        remover_do_gazebo('maze', o['id'])
    node.destroy_node()
    rclpy.try_shutdown()
    print(f'{len(list(pasta.glob("*.png")))} quadros em {pasta}', flush=True)


def avaliar(pasta):
    import cv2
    import numpy as np

    from missao.detectores import DETECTORES

    cfg = carregar_config(CONFIG, aceitar_provisorio=True)
    alvos = {o['id'] for o in cfg.simulacao['alvos']}
    quadros = sorted(Path(pasta).glob('*.png'))
    print(f'# Fase 0: {len(quadros)} quadros de {pasta}\n')
    for modo in ('yoloe', 'yoloe_hsv'):
        detector = DETECTORES[modo](cfg.catalogo, **cfg.percepcao['yoloe'])
        tabela, fracoes, tempos = defaultdict(lambda: [0, 0, []]), defaultdict(list), []
        for caminho in quadros:
            _, _, objeto, dist, _ = caminho.stem.split('-')
            imagem = cv2.cvtColor(cv2.imread(str(caminho)), cv2.COLOR_BGR2RGB)
            inicio = time.perf_counter()
            achadas = detector.detectar(imagem)
            tempos.append((time.perf_counter() - inicio) * 1000)
            ids = [d.objeto for d in achadas]
            certo = ids == [objeto] if objeto in alvos else ids == []
            linha = tabela[(objeto, dist)]
            linha[0] += certo
            linha[1] += 1
            linha[2] += [f'{d.objeto} {d.confianca:.2f}' for d in achadas]
            fracoes[objeto] += [d.fracao_cor for d in achadas if d.fracao_cor is not None]
        p50, p90 = np.percentile(tempos[1:] or tempos, [50, 90])
        print(f'## {modo} (latência p50 {p50:.0f} ms, p90 {p90:.0f} ms)\n')
        print('| objeto | papel | distância | certos | detecções (id e confiança) |\n| --- | --- | --- | --- | --- |')
        for (objeto, dist), (certos, total, achados) in sorted(tabela.items()):
            papel = 'alvo' if objeto in alvos else 'distrator'
            resumo = ', '.join(sorted(set(achados))[:4]) or '-'
            print(f'| {objeto} | {papel} | {dist} m | {certos}/{total} | {resumo} |')
        print('\nFração da cor do catálogo nas máscaras (mín / mediana / máx):\n')
        for objeto, valores in sorted(fracoes.items()):
            if valores:
                print(f'- {objeto}: {min(valores):.2f} / {float(np.median(valores)):.2f} / {max(valores):.2f}')
        print()


MOCHILAS = {
    'subt': 'https://fuel.gazebosim.org/1.0/OpenRobotics/models/Backpack',
    'birdie': 'https://fuel.gazebosim.org/1.0/GoogleResearch/models/Olive_Kids_Birdie_Sidekick_Backpack',
    'trains': 'https://fuel.gazebosim.org/1.0/GoogleResearch/models/Olive_Kids_Trains_Planes_Trucks_Bogo_Backpack',
    'jansport_azul': 'https://fuel.gazebosim.org/1.0/GoogleResearch/models/Jansport_School_Backpack_Blue_Streak',
}


def mochilas(pasta):
    """Cada mochila candidata a 1, 1,5 e 2 m dos 3 robôs (já nas faixas): <pasta>/<nome>/*.png."""
    import subprocess

    import cv2
    import rclpy
    from cv_bridge import CvBridge
    from rclpy.qos import qos_profile_sensor_data
    from sensor_msgs.msg import Image

    from missao.percepcao_simulada import criar_no_gazebo, remover_do_gazebo

    for o in objetos():
        remover_do_gazebo('maze', o['id'])
    rclpy.init()
    node = rclpy.create_node('bancada_mochilas')
    ponte, ultimo = CvBridge(), {}
    for robo in FAIXAS:
        node.create_subscription(Image, f'/{robo}/oakd/rgb/preview/image_raw',
                                 lambda m, r=robo: ultimo.__setitem__(r, m), qos_profile_sensor_data)

    def esperar(segundos):
        fim = time.time() + segundos
        while time.time() < fim:
            rclpy.spin_once(node, timeout_sec=0.05)

    for n, (nome, uri) in enumerate(MOCHILAS.items()):
        r = subprocess.run(['ign', 'fuel', 'download', '-u', uri], capture_output=True, text=True)
        print(f'{nome}: download {"ok" if r.returncode == 0 else "FALHOU"}', flush=True)
        destino = Path(pasta) / nome
        destino.mkdir(parents=True, exist_ok=True)
        for k, (robo, d) in enumerate(zip(FAIXAS, DISTANCIAS)):
            x, y = FAIXAS[robo]
            criar_no_gazebo('maze', {'id': f'mochila_teste{k}', 'x': x + d, 'y': y, 'modelo': uri})
        esperar(3.0)
        for i in range(QUADROS):
            ultimo.clear()
            esperar(0.4)
            for robo, d in zip(FAIXAS, DISTANCIAS):
                if robo in ultimo:
                    cv2.imwrite(str(destino / f'{n:02d}-{robo}-mochila-{d}-{i}.png'),
                                ponte.imgmsg_to_cv2(ultimo[robo], 'bgr8'))
        for k in range(len(FAIXAS)):
            remover_do_gazebo('maze', f'mochila_teste{k}')
    node.destroy_node()
    rclpy.try_shutdown()


PROMPTS = {   # id -> frase; '_' = classe de descarte, só absorve distratores
    'curto': {'mochila': 'backpack', 'caixa': 'cardboard box', 'extintor': 'fire extinguisher', 'cone': 'traffic cone'},
    'curto+neg': {'mochila': 'backpack', 'caixa': 'cardboard box', 'extintor': 'fire extinguisher',
                  'cone': 'traffic cone', '_1': 'fire hydrant', '_2': 'chair'},
    'longo': {'mochila': 'red backpack', 'caixa': 'brown cardboard box', 'extintor': 'red fire extinguisher',
              'cone': 'orange and white traffic cone', '_1': 'fire hydrant', '_2': 'chair'},
}


def grade(pasta):
    """Modelo × entrada × frases, direto no YOLOE (sem cor nem borda): quanto o modelo enxerga sozinho."""
    import os

    import cv2
    import numpy as np
    from ultralytics import YOLOE

    alvos = {o['id'] for o in carregar_config(CONFIG, aceitar_provisorio=True).simulacao['alvos']}
    quadros = sorted(Path(pasta).resolve().glob('*.png'))
    os.chdir(RAIZ / '.cache' / 'visao' / 'pesos')
    print(f'# Grade: {len(quadros)} quadros. Alvo: confiança da classe certa (mediana, e % de quadros >= 0,10 e '
          '>= 0,25). Distrator: maior confiança dada a uma classe de alvo (mediana e máx).\n')
    for pesos in ('yoloe-11s-seg.pt', 'yoloe-11l-seg.pt'):
        modelo = YOLOE(pesos)
        for nome, prompts in PROMPTS.items():
            ids, frases = list(prompts), list(prompts.values())
            modelo.set_classes(frases)
            for imgsz in (320, 640):
                certo, falso, tempos = defaultdict(list), defaultdict(list), []
                for caminho in quadros:
                    _, _, objeto, _, _ = caminho.stem.split('-')
                    inicio = time.perf_counter()
                    r = modelo.predict(cv2.imread(str(caminho)), imgsz=imgsz, conf=0.01, verbose=False)[0]
                    tempos.append((time.perf_counter() - inicio) * 1000)
                    por_id = defaultdict(float)
                    for p, c in zip(r.boxes.conf.tolist(), r.boxes.cls.int().tolist()):
                        por_id[ids[c]] = max(por_id[ids[c]], p)
                    if objeto in alvos:
                        certo[objeto].append(por_id[objeto])
                    else:
                        falso[objeto].append(max([por_id[i] for i in alvos] + [0.0]))
                p50 = np.percentile(tempos[1:], 50)
                celulas = [f'{o} {np.median(v):.2f} ({np.mean(np.array(v) >= 0.1):.0%}/{np.mean(np.array(v) >= 0.25):.0%})'
                           for o, v in sorted(certo.items())]
                fp = [f'{o} {np.median(v):.2f}/{max(v):.2f}' for o, v in sorted(falso.items())]
                print(f'- **{pesos[6:9]} {nome} {imgsz}** ({p50:.0f} ms): alvos: {"; ".join(celulas)}. '
                      f'Distratores: {"; ".join(fp)}', flush=True)


if __name__ == '__main__':
    {'capturar': capturar, 'avaliar': avaliar, 'grade': grade, 'mochilas': mochilas}[sys.argv[1]](sys.argv[2])
