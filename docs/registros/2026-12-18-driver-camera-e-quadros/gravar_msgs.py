# No robô: grava 3 compressedDepth (bytes crus) e 3 prévias comprimidas, com o carimbo, em /tmp/msgs/.
import os, time, rclpy
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import CompressedImage
os.makedirs('/tmp/msgs', exist_ok=True); ns = os.environ['ROBOT_NAMESPACE']
rclpy.init(); no = rclpy.create_node('isac_gravar'); n = {'p': 0, 'd': 0}
def g(tipo, m):
    if n[tipo] < 3:
        st = m.header.stamp.sec + m.header.stamp.nanosec / 1e9
        open(f'/tmp/msgs/{tipo}{n[tipo]}_{st:.3f}_{m.format.replace(" ", "").replace(";", "-")}.bin', 'wb').write(bytes(m.data)); n[tipo] += 1
no.create_subscription(CompressedImage, f'{ns}/oakd/rgb/preview/image_raw/compressed', lambda m: g('p', m), qos_profile_sensor_data)
no.create_subscription(CompressedImage, f'{ns}/oakd/stereo/image_raw/compressedDepth', lambda m: g('d', m), qos_profile_sensor_data)
fim = time.monotonic() + 20
while time.monotonic() < fim and (n['p'] < 3 or n['d'] < 3): rclpy.spin_once(no, timeout_sec=0.5)
print(sorted(os.listdir('/tmp/msgs')))
