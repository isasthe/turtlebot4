#!/usr/bin/env bash
# Roda DENTRO do robô (ssh ubuntu@<ip> bash -s < este_arquivo). Mede scan_time e intervalo dos carimbos do /scan (150 scans) e imprime vcgencmd get_throttled. Só leitura.
source /etc/turtlebot4/setup.bash; export ROS_SUPER_CLIENT=True
N=$(grep -oP 'ROBOT_NAMESPACE="\K[^"]+' /etc/turtlebot4/setup.bash)
python3 - <<PY
import rclpy, statistics as s, time
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import LaserScan
rclpy.init(); n=Node('st'); L=[]
n.create_subscription(LaserScan,'$N/scan',lambda m:L.append((m.scan_time,m.header.stamp.sec+m.header.stamp.nanosec*1e-9)),qos_profile_sensor_data)
t=time.time()
while time.time()-t<25 and len(L)<150: rclpy.spin_once(n,timeout_sec=0.5)
st=[a for a,_ in L]; ts=[b for _,b in L]; dt=[ts[i+1]-ts[i] for i in range(len(ts)-1)]
print('$N n=%d scan_time med=%.4f min=%.4f max=%.4f sd=%.4f (=%.2f Hz) | dt stamps med=%.4f max=%.4f sd=%.4f'%(len(L),s.median(st),min(st),max(st),s.pstdev(st),1/s.median(st),s.median(dt),max(dt),s.pstdev(dt)))
PY
vcgencmd get_throttled
