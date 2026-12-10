"""Percepção simulada: substitui a câmera enquanto a detecção real não está pronta.

Uso, no container:
    python3 missao/percepcao_simulada.py missao/config/maze.yaml --gazebo \
        --ros-args -p use_sim_time:=true

Lê a posição real dos alvos na seção `simulacao` da configuração. Quando um
robô tem o alvo a até `alcance` metros, dentro do campo de visão e sem parede
no caminho (pelo mapa), publica em /missao/observacao o mesmo JSON que a
percepção real vai publicar: {"robo", "objeto", "x", "y"}, com ruído na posição.
"""

import argparse
import json
import random
import subprocess
import sys
from math import atan2, degrees, hypot, radians
from pathlib import Path

import rclpy
from geometry_msgs.msg import PoseWithCovarianceStamped
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
from std_msgs.msg import String

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from missao.config import carregar_config  # noqa: E402
from missao.mapa import carregar, folga, sortear_objetos  # noqa: E402

REPETIR = 3.0   # s entre observações do mesmo par robô-alvo


def remover_do_gazebo(mundo, ident):
    subprocess.run(['ign', 'service', '-s', f'/world/{mundo}/remove', '--reqtype', 'ignition.msgs.Entity',
                    '--reptype', 'ignition.msgs.Boolean', '--timeout', '3000',
                    '--req', f'name: "alvo_{ident}" type: MODEL'], capture_output=True, text=True, timeout=10)


def ids_de_outras_configs(config):
    """Ids dos objetos simulados nas outras configurações da mesma pasta (maze.yaml, maze-primitivas.yaml).

    Ao trocar de modo na mesma simulação (primitivas ↔ modelos do Fuel), os objetos do outro modo saem.
    """
    import yaml
    ids = set()
    for outra in Path(config).resolve().parent.glob('*.yaml'):
        if outra.resolve() == Path(config).resolve():
            continue
        try:
            sim = (yaml.safe_load(outra.read_text(encoding='utf-8')) or {}).get('simulacao') or {}
        except (yaml.YAMLError, AttributeError):
            continue
        ids |= {o['id'] for o in [*sim.get('alvos', []), *sim.get('distratores', [])] if 'id' in o}
    return ids


def sdf_do_objeto(alvo):
    """SDF de um objeto: modelo do Fuel (`modelo:` com a URI) ou primitiva colorida (`forma`, `cor`)."""
    nome, x, y = f"alvo_{alvo['id']}", alvo['x'], alvo['y']
    if alvo.get('modelo'):
        # O modelo do Fuel tem a origem na base: z vem do YAML só para os que não têm. Guinada em graus.
        z, guinada = alvo.get('z', 0.0), radians(alvo.get('guinada', 0.0))
        return (f"<sdf version='1.6'><include><uri>{alvo['modelo']}</uri><name>{nome}</name>"
                f"<pose>{x} {y} {z} 0 0 {guinada:.4f}</pose><static>true</static></include></sdf>")
    r, g, b = alvo.get('cor', [0.8, 0.8, 0.8])
    return (f"<sdf version='1.6'><model name='{nome}'><static>true</static>"
            f"<pose>{x} {y} 0.15 0 0 0</pose><link name='l'><visual name='v'>"
            + ("<geometry><box><size>0.25 0.25 0.3</size></box></geometry>" if alvo.get('forma') == 'caixa' else
               "<geometry><cylinder><radius>0.08</radius><length>0.3</length></cylinder></geometry>") +
            f"<material><ambient>{r} {g} {b} 1</ambient><diffuse>{r} {g} {b} 1</diffuse></material>"
            "</visual></link></model></sdf>")


def criar_no_gazebo(mundo, alvo):
    # Rodadas seguidas na mesma simulação sorteiam outras posições: remove o modelo anterior.
    remover_do_gazebo(mundo, alvo['id'])
    pedido = 'sdf: "' + sdf_do_objeto(alvo).replace('"', '\\"') + '"'
    # Um modelo do Fuel fora do cache é baixado pelo Gazebo durante o pedido (scripts/baixar_visao.sh evita).
    saida = subprocess.run(
        ['ign', 'service', '-s', f'/world/{mundo}/create', '--reqtype', 'ignition.msgs.EntityFactory',
         '--reptype', 'ignition.msgs.Boolean', '--timeout', '30000' if alvo.get('modelo') else '5000',
         '--req', pedido],
        capture_output=True, text=True, timeout=40)
    return 'data: true' in saida.stdout


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('config')
    parser.add_argument('--gazebo', action='store_true', help='Cria os alvos e os distratores no Gazebo')
    parser.add_argument('--so-alvos', action='store_true',
                        help='Só cria os objetos no Gazebo e sai (com a percepção por câmera, rodada.sh, padrão)')
    parser.add_argument('--mundo', help='Mundo do Gazebo (padrão: simulacao.mundo da configuração, ou maze)')
    parser.add_argument('--semente', type=int, default=7, help='Ruído das observações simuladas')
    parser.add_argument('--sortear', type=int, metavar='SEMENTE',
                        help='Sorteia as posições dos alvos (mesma semente, mesmas posições); sem a opção, '
                             'usa as posições fixas de simulacao.alvos')
    parser.add_argument('--registro', help='Grava aqui as posições usadas (JSON), para conferir o erro depois')
    args, ros_args = parser.parse_known_args()

    cfg = carregar_config(args.config)
    mapa = carregar(cfg.mapa)
    alvos = cfg.simulacao['alvos']
    if args.sortear is not None:
        seguro = folga(mapa, cfg.geracao['raio_robo'])
        sorteio = sortear_objetos(mapa, seguro, [r.doca[:2] for r in cfg.robos], [a['id'] for a in alvos],
                                  random.Random(args.sortear))
        alvos = [{**a, **s} for a, s in zip(alvos, sorteio)]
        print(f'Alvos sorteados (semente {args.sortear}): '
              + ', '.join(f'{a["id"]} ({a["x"]}, {a["y"]})' for a in alvos), flush=True)
    if args.registro:
        Path(args.registro).write_text(json.dumps({'semente': args.sortear, 'alvos': alvos}, ensure_ascii=False))
    alcance = float(cfg.percepcao['alcance'])
    meio_campo = float(cfg.percepcao['campo_visao']) / 2
    ruido = float(cfg.simulacao.get('ruido', 0.1))
    args.mundo = args.mundo or cfg.simulacao.get('mundo', 'maze')
    aleatorio = random.Random(args.semente)

    if args.gazebo:
        # Distratores: objetos parecidos com os alvos (mesma cor e outra forma, ou outra cor), que a
        # percepção simulada ignora e a câmera precisa saber descartar.
        meus = {o['id'] for o in [*alvos, *cfg.simulacao.get('distratores', [])]}
        for ident in sorted(ids_de_outras_configs(args.config) - meus):
            remover_do_gazebo(args.mundo, ident)
        for alvo in [*alvos, *cfg.simulacao.get('distratores', [])]:
            ok = criar_no_gazebo(args.mundo, alvo)
            print(f'Gazebo: alvo_{alvo["id"]} {"criado" if ok else "NÃO criado"}', flush=True)
    if args.so_alvos:
        return

    rclpy.init(args=['--ros-args', *[a for a in ros_args if a != '--ros-args']])
    node = rclpy.create_node('percepcao_simulada')
    pub = node.create_publisher(String, '/missao/observacao', 20)
    poses, ultima = {}, {}
    qos = QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE,
                     durability=DurabilityPolicy.TRANSIENT_LOCAL)

    def receber(robo, msg):
        p, q = msg.pose.pose.position, msg.pose.pose.orientation
        yaw = degrees(atan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y * q.y + q.z * q.z)))
        poses[robo] = (p.x, p.y, yaw)

    for r in cfg.robos:
        node.create_subscription(PoseWithCovarianceStamped, f'/{r.nome}/amcl_pose',
                                 lambda msg, n=r.nome: receber(n, msg), qos)

    def olhar():
        agora = node.get_clock().now().nanoseconds / 1e9
        for robo, (x, y, yaw) in poses.items():
            for alvo in alvos:
                d = hypot(alvo['x'] - x, alvo['y'] - y)
                rumo = degrees(atan2(alvo['y'] - y, alvo['x'] - x))
                desvio = abs((rumo - yaw + 180) % 360 - 180)
                if d > alcance or desvio > meio_campo or not mapa.visivel((x, y), (alvo['x'], alvo['y'])):
                    continue
                chave = (robo, alvo['id'])
                if agora - ultima.get(chave, -1e9) < REPETIR:
                    continue
                ultima[chave] = agora
                dados = {'robo': robo, 'objeto': alvo['id'],
                         'x': round(alvo['x'] + aleatorio.gauss(0, ruido), 3),
                         'y': round(alvo['y'] + aleatorio.gauss(0, ruido), 3), 'distancia': round(d, 2)}
                pub.publish(String(data=json.dumps(dados)))
                print(f'{robo} vê {alvo["id"]} a {d:.1f} m', flush=True)

    node.create_timer(0.5, olhar)
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
