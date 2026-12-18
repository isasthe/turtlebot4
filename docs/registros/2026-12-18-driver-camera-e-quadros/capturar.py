# Uso no robô: python3 capturar.py <pasta> [n=30] [intervalo_s=0.2] [n_prof=5]
# Grava os JPEG da prévia como chegam (sem recomprimir), os camera_info da prévia e da profundidade (K, tamanho)
# e, se houver RGBD, n_prof quadros da profundidade crua (16UC1, mm) em .npz. A profundidade não sai do robô pelo ROS:
# só os arquivos vão ao PC por scp.
import json, os, sys, time
import numpy as np
import rclpy
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import CameraInfo, CompressedImage, Image

pasta = sys.argv[1]
n = int(sys.argv[2]) if len(sys.argv) > 2 else 30
dt = float(sys.argv[3]) if len(sys.argv) > 3 else 0.2
n_prof = int(sys.argv[4]) if len(sys.argv) > 4 else 5
os.makedirs(pasta, exist_ok=True)
ns = os.environ['ROBOT_NAMESPACE']
rclpy.init()
no = rclpy.create_node('isac_captura')
e = {'n': 0, 't': 0.0, 'np': 0, 'tp': 0.0, 'info': {}}


def imagem(m):
    agora = time.monotonic()
    if e['n'] < n and agora - e['t'] >= dt:
        open(f"{pasta}/{e['n']:03d}.jpg", 'wb').write(bytes(m.data))
        e['n'] += 1
        e['t'] = agora


def profundidade(m):
    agora = time.monotonic()
    if e['np'] < n_prof and agora - e['tp'] >= dt and m.encoding == '16UC1':
        d = np.frombuffer(bytes(m.data), np.uint16).reshape(m.height, m.step // 2)[:, :m.width]
        np.savez_compressed(f"{pasta}/prof_{e['np']:02d}.npz", mm=d)
        e['np'] += 1
        e['tp'] = agora


def info(nome):
    return lambda m: e['info'].__setitem__(nome, {'w': m.width, 'h': m.height, 'K': list(m.k), 'frame': m.header.frame_id})


no.create_subscription(CompressedImage, f'{ns}/oakd/rgb/preview/image_raw/compressed', imagem, qos_profile_sensor_data)
no.create_subscription(CameraInfo, f'{ns}/oakd/rgb/preview/camera_info', info('previa'), qos_profile_sensor_data)
no.create_subscription(Image, f'{ns}/oakd/stereo/image_raw', profundidade, qos_profile_sensor_data)
no.create_subscription(CameraInfo, f'{ns}/oakd/stereo/camera_info', info('profundidade'), qos_profile_sensor_data)
fim = time.monotonic() + 60
while time.monotonic() < fim and (e['n'] < n or e['np'] < n_prof):   # sem RGBD, espera os 60 s
    rclpy.spin_once(no, timeout_sec=0.5)
json.dump(e['info'], open(f'{pasta}/info.json', 'w'))
print(f"{pasta}: {e['n']} quadros, {e['np']} de profundidade, "
      + ', '.join(f"{k} {v['w']}x{v['h']}" for k, v in e['info'].items()))
