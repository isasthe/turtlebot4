#!/usr/bin/env bash
# IP de cada robô físico, lido (source) por lab.sh e implantar_visao.sh. Vêm de DHCP e mudam:
# confira na tela do robô ou com `ssh ubuntu@<ip> grep ROBOT_NAMESPACE /etc/turtlebot4/setup.bash`.
# Para acrescentar o robot4 (ou mais): junte [robot4]=<ip real> na tabela ips abaixo (o número do robô é o ID do
# Discovery Server) e, se precisar, [robot4]=<linha> em horizontes. Nada mais muda em lab.sh/painel.sh.
# Última conferência: 16/12/2026, Wi-Fi Robotica_Deco (voltou a funcionar): robot1 .54, robot2 .60, robot3 .57 (namespaces lidos por ssh).
# Para um uso pontual, ISAC_IP=<ip> (camera, implantar) ou ISAC_IP_robotN (lab).
declare -A ips=([robot1]=192.168.68.54 [robot2]=192.168.68.60 [robot3]=192.168.68.57)
# Linha do horizonte na imagem 640x640, por robô (padrão 313, calibrado no robot1). O robot2 tem a câmera mais inclinada
# para cima que o TF diz: 270, ajustado em 09/12 com 10 pontos de trena (1,08 a 2,14 m; era 266 só com os 3 primeiros). Medir os outros com a trena.
# 17/12, urso com trena a 1 e 2 m da lente: robot2 225 (a câmera inclinou desde 09/12, quando era 270;
# com 270 um objeto a 2 m saía a 3,9 m); robot1 e robot3 deram 316, dentro de 1 px do padrão.
declare -A horizontes=([robot2]=225)
