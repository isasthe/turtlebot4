"""Envia um comando em português ao orquestrador e mostra a resposta.

Uso, no container: python3 missao/falar.py 'robot1, onde você está? vá para a doca'
"""

import json
import sys
import time

import rclpy
from rclpy.qos import QoSProfile, ReliabilityPolicy
from std_msgs.msg import String


def main():
    texto = ' '.join(sys.argv[1:]).strip()
    if not texto:
        raise SystemExit("Uso: falar.py 'comando em português'")
    rclpy.init()
    node = rclpy.create_node('operador')
    respostas = []
    def receber(msg):
        try:
            dados = json.loads(msg.data)
        except ValueError:
            return
        if dados.get('para') == texto:
            respostas.append(dados.get('texto', ''))

    node.create_subscription(String, '/missao/resposta', receber,
                             QoSProfile(depth=20, reliability=ReliabilityPolicy.RELIABLE))
    pub = node.create_publisher(String, '/missao/comando', 10)
    inicio = time.monotonic()
    while pub.get_subscription_count() == 0 and time.monotonic() - inicio < 10:
        rclpy.spin_once(node, timeout_sec=0.2)
    if pub.get_subscription_count() == 0:
        raise SystemExit('Coordenador fora do ar: rode ./scripts/rodada.sh antes.')
    time.sleep(0.5)
    pub.publish(String(data=texto))
    print(f'Você: {texto}', flush=True)
    while not respostas and time.monotonic() - inicio < 90:
        rclpy.spin_once(node, timeout_sec=0.2)
    print(f'Orquestrador: {respostas[0]}' if respostas else 'Sem resposta em 90 s (veja o terminal da rodada).')
    node.destroy_node()
    rclpy.try_shutdown()


if __name__ == '__main__':
    main()
