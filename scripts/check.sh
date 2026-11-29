#!/usr/bin/env bash
set -euo pipefail

image=isac-tb4:humble
docker info --format 'Docker Engine {{.ServerVersion}}'
docker image inspect "$image" --format 'Imagem {{.Id}}' || {
  echo 'Construa a imagem com ./scripts/build.sh.' >&2
  exit 1
}

exec docker run --rm --user "$(id -u):$(id -g)" "$image" bash -ec '
  . /etc/os-release
  test "$VERSION_ID" = 22.04
  test "$ROS_DISTRO" = humble
  printf "%s · ROS %s · usuário %s\n" "$PRETTY_NAME" "$ROS_DISTRO" "$(id -un)"
  test "$(id -un)" = isac || { echo "Imagem construída para outro UID. Execute ./scripts/build.sh." >&2; exit 1; }
  ign gazebo --versions
  sim=$(ros2 pkg prefix --share turtlebot4_ignition_bringup)
  nav=$(ros2 pkg prefix --share turtlebot4_navigation)
  ros2 pkg prefix rviz2
  python3 -c "from nav2_msgs.action import NavigateToPose; from irobot_create_msgs.msg import DockStatus; from sensor_msgs.msg import BatteryState"
  for world in maze warehouse; do
    test -r "$sim/worlds/$world.sdf"
    test -r "$nav/maps/$world.yaml"
    test -r "$nav/maps/$world.pgm"
    printf "Mundo e mapa disponíveis: %s\n" "$world"
  done
'
