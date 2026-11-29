#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
: "${IGN_PARTITION:?Execute no container da simulação}"
mkdir -p logs
cov='[0.05,0,0,0,0,0, 0,0.05,0,0,0,0, 0,0,0,0,0,0, 0,0,0,0,0,0, 0,0,0,0,0,0, 0,0,0,0,0,0.05]'

for pose in 'robot1 -2.55 0.25 -0.70710678 0.70710678' 'robot2 -4.3 0.27 0 1' 'robot3 4.9 -2.75 0 1'; do
  read -r robo x y z w <<< "$pose"
  python3 sim/esperar_robo.py "$robo"
  resposta=$(ign service -s /world/maze/set_pose \
    --reqtype ignition.msgs.Pose --reptype ignition.msgs.Boolean --timeout 6000 \
    --req "name: \"$robo/turtlebot4\", position: {x: $x, y: $y, z: 0.01}, orientation: {z: $z, w: $w}")
  if [[ $resposta != *'data: true'* ]]; then
    echo "O Gazebo não confirmou a pose de $robo. $resposta" >&2
    exit 1
  fi
  timeout 20 ros2 service call "/$robo/set_initial_pose" nav2_msgs/srv/SetInitialPose \
    "{pose: {header: {frame_id: map}, pose: {pose: {position: {x: $x, y: $y}, orientation: {z: $z, w: $w}}, covariance: $cov}}}" \
    > "logs/dia4-pose-$robo.log" || {
      echo "Sem resposta à pose inicial de $robo. Veja logs/dia4-pose-$robo.log." >&2
      exit 1
    }
  echo "$robo recebeu a pose inicial em ($x, $y)."
done

for robo in robot1 robot2 robot3; do
  python3 sim/retomar_nav2.py "$robo" navegacao
  timeout 12 ros2 topic echo "/$robo/odom" nav_msgs/msg/Odometry --once --field header --qos-reliability best_effort
  timeout 12 ros2 topic echo "/$robo/dock_status" --once --field is_docked --qos-reliability best_effort | grep -ix false
done

echo 'Três robôs prontos. Confira as setas no RViz antes de iniciar o coordenador.'
