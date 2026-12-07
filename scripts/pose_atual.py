"""Lê uma vez a pose do robô no mapa (amcl_pose) e a imprime no formato de `doca` do lab.yaml.

Uso, no container do laboratório (scripts/lab.sh), com a localização no ar:
    python3 scripts/pose_atual.py            # usa o namespace de TB4_NS
    python3 scripts/pose_atual.py /robot2
"""

import math
import os
import sys

import rclpy
from geometry_msgs.msg import PoseWithCovarianceStamped
from rclpy.qos import DurabilityPolicy, QoSProfile

ns = sys.argv[1] if len(sys.argv) > 1 else os.environ.get('TB4_NS', '')
rclpy.init()
no = rclpy.create_node('pose_atual')
pose = []
qos = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)
no.create_subscription(PoseWithCovarianceStamped, f'{ns}/amcl_pose',
                       lambda m: pose.append(m.pose), qos)
fim = no.get_clock().now().nanoseconds + 15e9
while not pose and no.get_clock().now().nanoseconds < fim:
    rclpy.spin_once(no, timeout_sec=0.5)
if not pose:
    sys.exit(f'Sem {ns}/amcl_pose em 15 s: a localização está no ar e com pose inicial?')
p, q = pose[0].pose.position, pose[0].pose.orientation
yaw = math.degrees(math.atan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y ** 2 + q.z ** 2)))
incerteza = math.sqrt(pose[0].covariance[0] + pose[0].covariance[7])
print(f'[{p.x:.2f}, {p.y:.2f}, {yaw:.1f}]   # incerteza da posição ~{incerteza:.2f} m')
