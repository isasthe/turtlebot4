#!/usr/bin/env bash
# IP de cada robô físico, lido (source) por lab.sh, camera.sh e implantar_visao.sh. Vêm de DHCP e mudam:
# confira na tela do robô ou com `ssh ubuntu@<ip> grep ROBOT_NAMESPACE /etc/turtlebot4/setup.bash`.
# Última conferência: 09/12/2026. Para um uso pontual, ISAC_IP=<ip> (camera, implantar) ou ISAC_IP_robotN (lab).
declare -A ips=([robot1]=192.168.68.59 [robot2]=192.168.68.60 [robot3]=192.168.68.57)
# Linha do horizonte na imagem 640x640, por robô (padrão 313, calibrado no robot1). O robot2 tem a câmera mais inclinada
# para cima que o TF diz: 266, ajustado em 09/12 com cubo, bola e urso a 1,31, 1,82 e 2,14 m. Medir os outros com a trena.
declare -A horizontes=([robot2]=266)
