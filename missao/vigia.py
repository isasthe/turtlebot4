"""Vigia de um robô: traz o robô de volta à doca se o coordenador parar de responder.

Um processo por robô, independente do coordenador e da LLM. O rodada.sh sobe um por robô no PC,
na simulação e, por enquanto, no laboratório; rodar cada um no próprio robô é a pendência E8. Enquanto o coordenador publica
/missao/estado (1 Hz), o vigia só observa. Se o estado sumir em CHECAGENS checagens seguidas de
SILENCIO segundos (2 × 15 s) durante a missão, ou se o prazo encostar depois da 1ª, ele:
  1. cancela o que o robô fazia e vai ao ponto de espera (1,2 m da doca, com docas coladas) ou à
     aproximação;
  2. com docas coladas, espera os vizinhos de nome menor acoplarem (no máximo ESPERA_MAXIMA s);
  3. vai à aproximação e manda o Dock, com até 3 tentativas.
Se o coordenador voltar antes de o vigia agir, nada acontece; depois de agir, o vigia termina a
volta (a validade da rodada exige os três acoplados).

Uso: python3 missao/vigia.py missao/config/maze.yaml robot1
Roda no relógio comum (o silêncio é medido em segundos de parede; o tempo restante vem do
/missao/estado). Na simulação, isso evita assinar o /clock, que custava ~0,2 núcleo por vigia.
"""

import argparse
import json
import sys
from math import cos, hypot, radians, sin
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from missao.config import carregar_config  # noqa: E402

SILENCIO = 15.0        # s sem /missao/estado por checagem
CHECAGENS = 2          # checagens seguidas em silêncio = coordenador caído (10/12: 1 × 15 s era pouco no Wi-Fi)
ESPERA_MAXIMA = 60.0   # s esperando vizinhos acoplarem antes de tentar mesmo assim
SAIDA = 1.2            # m da doca: ponto de espera com docas coladas (igual a ciclo.SAIDA)
FIM = ('acoplado', 'acoplando', 'na_doca')


def precisa_agir(agora, ultimo_estado, restante, fase, distancia_doca, tempo):
    """Motivo para o vigia assumir a volta, ou None. Puro, para testar sem ROS.

    `ultimo_estado`: instante do último /missao/estado (None = missão não começou).
    `restante`: tempo restante no último estado. `tempo`: seção tempo do YAML.
    """
    if ultimo_estado is None or fase in FIM:
        return None
    silencio = agora - ultimo_estado
    if silencio < SILENCIO:
        return None
    volta = distancia_doca * float(tempo['fator_caminho']) * 1.5 / float(tempo['velocidade']) \
        + float(tempo['acoplar']) + float(tempo['margem'])
    if restante - silencio < volta:
        return f'prazo: {restante - silencio:.0f} s restantes, volta estimada {volta:.0f} s'
    if silencio < SILENCIO * CHECAGENS:
        return None
    return f'coordenador sem responder há {silencio:.0f} s'


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('config')
    parser.add_argument('robo')
    args, ros_args = parser.parse_known_args()

    import rclpy
    from rclpy.executors import ExternalShutdownException
    from geometry_msgs.msg import PoseWithCovarianceStamped
    from irobot_create_msgs.action import Dock
    from irobot_create_msgs.msg import DockStatus
    from nav2_msgs.action import NavigateToPose
    from rclpy.action import ActionClient
    from rclpy.qos import qos_profile_sensor_data
    from std_msgs.msg import String

    cfg = carregar_config(args.config, aceitar_provisorio=True)
    robos = {r.nome: r for r in cfg.robos}
    eu = robos[args.robo]
    x, y, yaw = eu.doca
    coladas = float((cfg.acoplamento or {}).get('docas_coladas', 1.0))
    vizinhos = sorted(n for n, r in robos.items() if n < eu.nome
                      and hypot(r.doca[0] - x, r.doca[1] - y) < coladas)   # acoplam antes de mim
    aproximacao = (x - eu.aproximacao * cos(radians(yaw)), y - eu.aproximacao * sin(radians(yaw)), yaw)
    espera = (x - SAIDA * cos(radians(yaw)), y - SAIDA * sin(radians(yaw)), yaw) if any(
        hypot(r.doca[0] - x, r.doca[1] - y) < coladas for n, r in robos.items() if n != eu.nome) else aproximacao

    rclpy.init(args=['--ros-args', *[a for a in ros_args if a != '--ros-args']])
    node = rclpy.create_node(f'vigia_{eu.nome}')
    agora = lambda: node.get_clock().now().nanoseconds / 1e9  # noqa: E731
    s = {'ultimo': None, 'restante': 0.0, 'fase': 'na_doca', 'pose': (x, y), 'acoplados': {},
         'etapa': None, 'desde': 0.0, 'tentativas': 0, 'meta': None, 'agiu': False}
    nav = ActionClient(node, NavigateToPose, f'/{eu.nome}/navigate_to_pose')
    dock = ActionClient(node, Dock, f'/{eu.nome}/dock')

    def log(texto):
        node.get_logger().info(texto)
        print(f'[vigia {eu.nome}] {texto}', flush=True)

    def estado(msg):
        d = json.loads(msg.data)
        s['ultimo'], s['restante'] = agora(), float(d.get('restante', 0.0))
        s['fase'] = d.get('robos', {}).get(eu.nome, s['fase'])

    node.create_subscription(String, '/missao/estado', estado, 10)
    node.create_subscription(PoseWithCovarianceStamped, f'/{eu.nome}/amcl_pose',
                             lambda m: s.__setitem__('pose', (m.pose.pose.position.x, m.pose.pose.position.y)), 10)
    for nome in [eu.nome, *vizinhos]:
        node.create_subscription(DockStatus, f'/{nome}/dock_status',
                                 lambda m, n=nome: s['acoplados'].__setitem__(n, m.is_docked), qos_profile_sensor_data)

    def ir(pose, etapa):
        meta = NavigateToPose.Goal()
        meta.pose.header.frame_id = 'map'
        meta.pose.pose.position.x, meta.pose.pose.position.y = float(pose[0]), float(pose[1])
        meta.pose.pose.orientation.z, meta.pose.pose.orientation.w = sin(radians(pose[2]) / 2), cos(radians(pose[2]) / 2)
        s['etapa'], s['desde'], s['meta'] = etapa, agora(), nav.send_goal_async(meta)

    def acoplar():
        s['etapa'], s['desde'], s['meta'] = 'acoplando', agora(), dock.send_goal_async(Dock.Goal())

    def terminou():
        """True quando a meta da etapa terminou (com sucesso ou não)."""
        futuro = s['meta']
        if futuro is None or not futuro.done():
            return False
        handle = futuro.result()
        if not handle.accepted:
            return True
        if 'resultado' not in s or s.get('handle') is not handle:
            s['handle'], s['resultado'] = handle, handle.get_result_async()
        return s['resultado'].done()

    def passo():
        t = agora()
        if s['acoplados'].get(eu.nome) and s['etapa'] not in (None, 'pronto'):
            log('acoplado.')
            s['etapa'] = 'pronto'
            return
        if s['etapa'] == 'pronto':
            return
        if s['etapa'] is None and s['ultimo'] is not None and t - s['ultimo'] > SILENCIO and s['fase'] in FIM:
            log('coordenador em silêncio e o robô já está na doca: nada a fazer.')
            s['agiu'], s['etapa'] = True, 'pronto'
            return
        if s['etapa'] is None and s['ultimo'] is not None and s['fase'] not in FIM:
            checagem = int((t - s['ultimo']) // SILENCIO)     # 0 enquanto o coordenador responde
            if 0 < checagem < CHECAGENS and checagem != s.get('avisou'):
                log(f'coordenador sem responder há {t - s["ultimo"]:.0f} s; checagem {checagem} de {CHECAGENS}, '
                    f'confere de novo em {SILENCIO:.0f} s.')
            s['avisou'] = checagem
        if s['etapa'] is None:
            motivo = precisa_agir(t, s['ultimo'], s['restante'], s['fase'],
                                  hypot(s['pose'][0] - aproximacao[0], s['pose'][1] - aproximacao[1]),
                                  cfg.tempo)
            if motivo:
                log(f'assumindo a volta à doca ({motivo}).')
                s['agiu'] = True
                ir(espera, 'indo_esperar')
        elif s['etapa'] == 'indo_esperar' and terminou():
            s['etapa'], s['desde'] = 'esperando', t
        elif s['etapa'] == 'esperando':
            faltam = [n for n in vizinhos if not s['acoplados'].get(n)]
            if not faltam or t - s['desde'] > ESPERA_MAXIMA:
                ir(aproximacao, 'aproximando')
        elif s['etapa'] == 'aproximando' and terminou():
            acoplar()
        elif s['etapa'] == 'acoplando' and terminou() and not s['acoplados'].get(eu.nome):
            s['tentativas'] += 1
            if s['tentativas'] < 3:
                log(f'Dock falhou; tentativa {s["tentativas"] + 1}.')
                ir(aproximacao, 'aproximando')
            else:
                log('Dock falhou 3 vezes; robô fora da doca.')
                s['etapa'] = 'pronto'

    node.create_timer(1.0, passo)
    log(f'observando /missao/estado (espera em {espera[0]:.2f}, {espera[1]:.2f}; acopla depois de {vizinhos or "ninguém"}).')
    try:
        while not (s['agiu'] and s['etapa'] == 'pronto'):    # termina depois de assumir e acoplar
            rclpy.spin_once(node, timeout_sec=0.5)
    except (KeyboardInterrupt, ExternalShutdownException):   # Ctrl+C ou o Parar do painel (17/12)
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
