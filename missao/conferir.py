"""Confere, num só nó, o que chega ao PC de cada robô: odom, dock_status, o TF do corpo e a bateria.

Uso, no container do laboratório (só leitura; não move robô):
    python3 missao/conferir.py robot1 [robot2 ...] [--prazo 20]

Sai assim que todos os itens de todos os robôs chegaram, ou no prazo. Uma linha por robô,
no formato que o ambiente_lab.sh lê: 'robotN ok' ou 'robotN FALHOU: odom dock_status TF_do_corpo'.
Bateria abaixo de 30 % reprova ('bateria_18%', QD3); bateria que não chega só gera 'AVISO robotN: ...'.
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
from sensor_msgs.msg import BatteryState
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy, qos_profile_sensor_data
from tf2_msgs.msg import TFMessage
from tf2_ros import Buffer

BATERIA_MINIMA = 0.30   # o robot3 desligou e voltou com 18 % (07/12); uma rodada de 10 min precisa de folga
ESPERA_BATERIA = 3     # s extras pela bateria depois dos outros itens: ela chega devagar
CORPO = ('base_link', 'oakd_rgb_camera_optical_frame')   # o mesmo par do tf2_echo antigo
QOS_TF = QoSProfile(depth=100, reliability=ReliabilityPolicy.RELIABLE)
QOS_TF_ESTATICO = QoSProfile(depth=100, reliability=ReliabilityPolicy.RELIABLE,
                             durability=DurabilityPolicy.TRANSIENT_LOCAL)


def bateria_baixa(percentual):
    """percentage vai de 0 a 1 (NaN = não medido); sem valor, não reprova."""
    return percentual is not None and percentual < BATERIA_MINIMA


class Conferencia:
    def __init__(self, no, robos):
        self.no = no
        self.visto = {robo: set() for robo in robos}
        self.bateria = {robo: None for robo in robos}
        self.tf = {robo: Buffer(cache_time=Duration(seconds=30)) for robo in robos}
        for robo in robos:
            no.create_subscription(Odometry, f'/{robo}/odom', lambda _m, r=robo: self.visto[r].add('odom'),
                                   qos_profile_sensor_data)
            no.create_subscription(DockStatus, f'/{robo}/dock_status',
                                   lambda _m, r=robo: self.visto[r].add('dock_status'), qos_profile_sensor_data)
            no.create_subscription(BatteryState, f'/{robo}/battery_state',
                                   lambda m, r=robo: self._bateria(r, m), qos_profile_sensor_data)
            no.create_subscription(TFMessage, f'/{robo}/tf', lambda m, r=robo: self._tf(r, m, False), QOS_TF)
            no.create_subscription(TFMessage, f'/{robo}/tf_static', lambda m, r=robo: self._tf(r, m, True),
                                   QOS_TF_ESTATICO)

    def _bateria(self, robo, msg):
        if msg.percentage == msg.percentage:   # NaN não conta
            self.bateria[robo] = msg.percentage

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

    def reprovas(self, robo):
        baixa = [f'bateria_{round(self.bateria[robo] * 100)}%'] if bateria_baixa(self.bateria[robo]) else []
        return self.faltando(robo) + baixa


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
    fim = min(fim, time.monotonic() + ESPERA_BATERIA)
    while time.monotonic() < fim and any(conf.bateria[r] is None for r in args.robos):
        rclpy.spin_once(no, timeout_sec=0.2)
    ok = True
    for robo in args.robos:
        falta = conf.reprovas(robo)
        print(f'{robo} ok' if not falta else f'{robo} FALHOU: {" ".join(falta)}')
        if conf.bateria[robo] is None:
            print(f'AVISO {robo}: bateria não chegou (não reprova)')
        ok = ok and not falta
    no.destroy_node()
    rclpy.shutdown()
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
