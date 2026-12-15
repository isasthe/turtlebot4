"""Confere, num só nó, o que chega ao PC de cada robô: odom, dock_status e o TF do corpo.

Uso, no container do laboratório (só leitura; não move robô):
    python3 missao/conferir.py robot1 [robot2 ...] [--prazo 20]

Sai assim que todos os itens de todos os robôs chegaram, ou no prazo. Uma linha por robô,
no formato que o ambiente_lab.sh lê: 'robotN ok' ou 'robotN FALHOU: odom dock_status TF_do_corpo'.
Código de saída 0 se todos passaram. Um nó só no lugar de um `ros2 topic echo` por item: cada
`ros2` de linha de comando é um participante DDS novo que vive segundos (B6).
"""

import argparse
import sys
import time

import rclpy
from irobot_create_msgs.msg import DockStatus
from nav_msgs.msg import Odometry
from rclpy.duration import Duration
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy, qos_profile_sensor_data
from tf2_msgs.msg import TFMessage
from tf2_ros import Buffer

CORPO = ('base_link', 'oakd_rgb_camera_optical_frame')   # o mesmo par do tf2_echo antigo
QOS_TF = QoSProfile(depth=100, reliability=ReliabilityPolicy.RELIABLE)
QOS_TF_ESTATICO = QoSProfile(depth=100, reliability=ReliabilityPolicy.RELIABLE,
                             durability=DurabilityPolicy.TRANSIENT_LOCAL)


class Conferencia:
    def __init__(self, no, robos):
        self.no = no
        self.visto = {robo: set() for robo in robos}
        self.tf = {robo: Buffer(cache_time=Duration(seconds=30)) for robo in robos}
        for robo in robos:
            no.create_subscription(Odometry, f'/{robo}/odom', lambda _m, r=robo: self.visto[r].add('odom'),
                                   qos_profile_sensor_data)
            no.create_subscription(DockStatus, f'/{robo}/dock_status',
                                   lambda _m, r=robo: self.visto[r].add('dock_status'), qos_profile_sensor_data)
            no.create_subscription(TFMessage, f'/{robo}/tf', lambda m, r=robo: self._tf(r, m, False), QOS_TF)
            no.create_subscription(TFMessage, f'/{robo}/tf_static', lambda m, r=robo: self._tf(r, m, True),
                                   QOS_TF_ESTATICO)

    def _tf(self, robo, msg, estatico):
        for t in msg.transforms:
            try:
                (self.tf[robo].set_transform_static if estatico else self.tf[robo].set_transform)(t, 'conferir')
            except Exception:  # noqa: BLE001 - transformação malformada não derruba a conferência
                pass
        if self.tf[robo].can_transform(*CORPO, rclpy.time.Time()):
            self.visto[robo].add('TF_do_corpo')

    def faltando(self, robo):
        return [i for i in ('odom', 'dock_status', 'TF_do_corpo') if i not in self.visto[robo]]


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('robos', nargs='+')
    p.add_argument('--prazo', type=float, default=20, help='segundos até desistir (padrão 20)')
    args = p.parse_args(argv)
    rclpy.init()
    no = rclpy.create_node('conferir')
    conf = Conferencia(no, args.robos)
    fim = time.monotonic() + args.prazo
    while time.monotonic() < fim and any(conf.faltando(r) for r in args.robos):
        rclpy.spin_once(no, timeout_sec=0.2)
    ok = True
    for robo in args.robos:
        falta = conf.faltando(robo)
        print(f'{robo} ok' if not falta else f'{robo} FALHOU: {" ".join(falta)}')
        ok = ok and not falta
    no.destroy_node()
    rclpy.shutdown()
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
