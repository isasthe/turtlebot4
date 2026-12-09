"""Erro de localização na simulação: a cada 2 s, pose do AMCL contra a pose real do Gazebo.

Uso, no container da simulação: python3 sim/erro_amcl.py lab saida.csv robot1 robot2 robot3
Grava "t_sim,robo,erro_m,x_real,y_real,x_amcl,y_amcl,idade_s" (idade: s desde a última pose do AMCL) até ser encerrado (Ctrl+C ou kill).
"""
import re
import subprocess
import sys
from math import hypot

import rclpy
from geometry_msgs.msg import PoseWithCovarianceStamped
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy


def pose_real(mundo, robo):
    saida = subprocess.run(['ign', 'model', '-m', f'{robo}/turtlebot4', '-p'], capture_output=True,
                           text=True, timeout=5).stdout
    achado = re.search(r'Pose \[ XYZ \(m\) \] \[ RPY \(rad\) \]:\s*\[([-\d.e]+) ([-\d.e]+)', saida)
    return (float(achado.group(1)), float(achado.group(2))) if achado else None


def main():
    mundo, arquivo, robos = sys.argv[1], sys.argv[2], sys.argv[3:]
    rclpy.init(args=['--ros-args', '-p', 'use_sim_time:=true'])
    node = rclpy.create_node('erro_amcl')
    amcl = {}
    qos = QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE, durability=DurabilityPolicy.TRANSIENT_LOCAL)
    for robo in robos:
        node.create_subscription(PoseWithCovarianceStamped, f'/{robo}/amcl_pose',
                                 lambda m, r=robo: amcl.__setitem__(r, (m.pose.pose.position.x, m.pose.pose.position.y,
                                 node.get_clock().now().nanoseconds / 1e9)), qos)
    saida = open(arquivo, 'w', buffering=1)
    saida.write('t_sim,robo,erro_m,x_real,y_real,x_amcl,y_amcl,idade_s\n')

    def medir():
        t = node.get_clock().now().nanoseconds / 1e9
        for robo in robos:
            real = pose_real(mundo, robo)
            if real and robo in amcl:
                erro = hypot(real[0] - amcl[robo][0], real[1] - amcl[robo][1])
                x, y, quando = amcl[robo]
                saida.write(f'{t:.1f},{robo},{erro:.3f},{real[0]:.2f},{real[1]:.2f},{x:.2f},{y:.2f},{t - quando:.1f}\n')

    node.create_timer(2.0, medir)
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()
