"""Activate the remaining Nav2 nodes after a partial startup in simulation."""

import argparse
from time import sleep

import rclpy
from lifecycle_msgs.msg import Transition
from lifecycle_msgs.srv import ChangeState, GetState


NODES = {
    'localizacao': ('map_server', 'amcl'),
    'navegacao': ('controller_server', 'smoother_server', 'planner_server',
                  'behavior_server', 'bt_navigator', 'waypoint_follower', 'velocity_smoother'),
}


def call(node, client, request):
    for _ in range(5):
        if client.wait_for_service(timeout_sec=3):
            future = client.call_async(request)
            rclpy.spin_until_future_complete(node, future, timeout_sec=6)
            if future.done() and future.result() is not None:
                return future.result()
            future.cancel()
        sleep(0.5)
    raise RuntimeError(f'Sem resposta de {client.srv_name}')


def activate(node, name):
    get = node.create_client(GetState, f'{name}/get_state')
    change = node.create_client(ChangeState, f'{name}/change_state')
    state = call(node, get, GetState.Request()).current_state.label
    for before, step in [('unconfigured', Transition.TRANSITION_CONFIGURE),
                         ('inactive', Transition.TRANSITION_ACTIVATE)]:
        if state == before:
            request = ChangeState.Request()
            request.transition.id = step
            call(node, change, request)
            state = call(node, get, GetState.Request()).current_state.label
    print(f'{name} {state}', flush=True)
    if state != 'active':
        raise RuntimeError(f'{name} ficou em {state}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('robo', choices=['robot1', 'robot2', 'robot3'])
    parser.add_argument('fase', choices=NODES)
    args = parser.parse_args()
    rclpy.init(args=[])
    node = rclpy.create_node(f'retomar_{args.robo}_{args.fase}')
    try:
        for name in NODES[args.fase]:
            activate(node, f'/{args.robo}/{name}')
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
