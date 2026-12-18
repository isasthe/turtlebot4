# Para cada profundidade que chega: |dt| até a prévia de carimbo mais próximo entre as 12 últimas (como no no_pc.py).
import time, statistics as st, rclpy
from collections import deque
from rclpy.qos import qos_profile_sensor_data
from rclpy.time import Time
from sensor_msgs.msg import CompressedImage
rclpy.init(); no = rclpy.create_node('isac_par'); prev = deque(maxlen=12); dts = []
ns = lambda m: Time.from_msg(m.header.stamp).nanoseconds
def prof(m):
    if prev: dts.append(min(abs(ns(p) - ns(m)) for p in prev) / 1e6)
no.create_subscription(CompressedImage, '/robot1/oakd/rgb/preview/image_raw/compressed', prev.append, qos_profile_sensor_data)
no.create_subscription(CompressedImage, '/robot1/oakd/stereo/image_raw/compressedDepth', prof, qos_profile_sensor_data)
fim = time.monotonic() + 25
while time.monotonic() < fim: rclpy.spin_once(no, timeout_sec=0.2)
print(f'profundidades n={len(dts)} |dt| até a prévia mais próxima (ms): mediana {st.median(dts):.0f}, max {max(dts):.0f}, <= 60 ms: {sum(d <= 60 for d in dts)}/{len(dts)}')
