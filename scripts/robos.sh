#!/usr/bin/env bash
# IP de cada robô físico, lido (source) por lab.sh, camera.sh e implantar_visao.sh. Vêm de DHCP e mudam:
# confira na tela do robô ou com `ssh ubuntu@<ip> grep ROBOT_NAMESPACE /etc/turtlebot4/setup.bash`.
# Última conferência: 09/12/2026. Para um uso pontual, ISAC_IP=<ip> (camera, implantar) ou ISAC_IP_robotN (lab).
declare -A ips=([robot1]=192.168.68.59 [robot2]=192.168.68.60 [robot3]=192.168.68.57)
