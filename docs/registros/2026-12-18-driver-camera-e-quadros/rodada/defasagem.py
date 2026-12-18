# No container isac-lab: para cada prévia que chega, defasagem até a última profundidade chegada e latências de chegada.
import time, statistics as st, rclpy
from rclpy.qos import qos_profile_sensor_data
from rclpy.time import Time
from sensor_msgs.msg import CompressedImage
rclpy.init(); no = rclpy.create_node('isac_defasagem'); ult = {'d': None}; defs, lat_p, lat_d, tam_d = [], [], [], []
agora = lambda: no.get_clock().now().nanoseconds
def prof(m):
    ult['d'] = m; lat_d.append((agora() - Time.from_msg(m.header.stamp).nanoseconds) / 1e6); tam_d.append(len(m.data))
def prev(m):
    lat_p.append((agora() - Time.from_msg(m.header.stamp).nanoseconds) / 1e6)
    if ult['d'] is not None:
        defs.append((Time.from_msg(m.header.stamp).nanoseconds - Time.from_msg(ult['d'].header.stamp).nanoseconds) / 1e6)
no.create_subscription(CompressedImage, '/robot1/oakd/rgb/preview/image_raw/compressed', prev, qos_profile_sensor_data)
no.create_subscription(CompressedImage, '/robot1/oakd/stereo/image_raw/compressedDepth', prof, qos_profile_sensor_data)
fim = time.monotonic() + 25
while time.monotonic() < fim: rclpy.spin_once(no, timeout_sec=0.2)
q = lambda x: f'n={len(x)} mediana={st.median(x):.0f} p90={sorted(x)[int(.9*len(x))-1]:.0f} max={max(x):.0f}' if x else 'n=0'
print('defasagem prévia - última profundidade (ms):', q(defs), f'| > 150 ms: {sum(d > 150 for d in defs)}/{len(defs)}')
print('latência de chegada prévia (ms):', q(lat_p)); print('latência de chegada profundidade (ms):', q(lat_d))
print('tamanho profundidade (KB): mediana', st.median(tam_d) / 1e3 if tam_d else 0)
