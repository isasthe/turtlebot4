"""Wait for localization and wheel control before adding another simulated robot."""

import sys
from time import monotonic

import rclpy
from controller_manager_msgs.srv import ListControllers
from lifecycle_msgs.msg import State
from lifecycle_msgs.srv import GetState


def main(robot):
    rclpy.init(args=[])
    node = rclpy.create_node(f'esperar_{robot}')
    amcl = node.create_client(GetState, f'/{robot}/amcl/get_state')
    controllers = node.create_client(ListControllers, f'/{robot}/controller_manager/list_controllers')
    deadline = monotonic() + 90
    try:
        while monotonic() < deadline:
            if not amcl.wait_for_service(timeout_sec=1) or not controllers.wait_for_service(timeout_sec=1):
                continue
            pose_state = amcl.call_async(GetState.Request())
            wheel_state = controllers.call_async(ListControllers.Request())
            rclpy.spin_until_future_complete(node, pose_state, timeout_sec=1)
            rclpy.spin_until_future_complete(node, wheel_state, timeout_sec=1)
            if not pose_state.done() or not wheel_state.done():
                continue
            if pose_state.result().current_state.id != State.PRIMARY_STATE_ACTIVE:
                continue
            if any(c.name == 'diffdrive_controller' and c.state == 'active'
                   for c in wheel_state.result().controller):
                print(f'{robot} com AMCL e controlador de rodas ativos.', flush=True)
                return 0
        print(f'{robot} sem AMCL ou controlador de rodas ativo após 90 s.', file=sys.stderr)
        return 1
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    sys.exit(main(sys.argv[1]))
