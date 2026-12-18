#!/usr/bin/env bash
# Roda DENTRO do robot3 (ssh ubuntu@192.168.68.57 bash -s < este_arquivo). Alterna stop_motor/start_motor do lidar 5 vezes, mede o /scan, liga a OAK-D e imprime get_throttled a cada etapa. O robô fica parado; o turtlebot4_node volta a parar o lidar sozinho (auto standby).
source /etc/turtlebot4/setup.bash; export ROS_SUPER_CLIENT=True
t(){ echo "$1 -> $(vcgencmd get_throttled)"; }
echo "uptime: $(uptime -p)"; t "boot limpo"
for i in 1 2 3 4 5; do
  ros2 service call /robot3/stop_motor std_srvs/srv/Empty >/dev/null 2>&1; sleep 4
  ros2 service call /robot3/start_motor std_srvs/srv/Empty >/dev/null 2>&1; sleep 4
  t "ciclo $i (motor parou e partiu)"
done
timeout 15 ros2 topic hz /robot3/scan 2>&1 | grep "average rate" | tail -1
t "scan rodando 15 s"
ros2 service call /robot3/oakd/start_camera std_srvs/srv/Trigger '{}' 2>&1 | grep -o "success=[A-Za-z]*"; sleep 15
t "camera ligada 15 s"
timeout 10 ros2 topic hz /robot3/scan 2>&1 | grep "average rate" | tail -1
journalctl -k -b --no-pager | grep -i -E "voltage|throttl" | tail -5
echo "tensao Create3/bateria:"; timeout 8 ros2 topic echo /robot3/battery_state --once --field percentage 2>&1 | head -2; timeout 8 ros2 topic echo /robot3/battery_state --once --field voltage 2>&1 | head -2
