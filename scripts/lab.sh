#!/usr/bin/env bash
# Terminal no container do laboratório, já configurado para um robô físico.
# Uso: ./scripts/lab.sh robot1|robot2|robot3
#   1ª vez: abre o container isac-lab (scripts/sim.sh --lab) com domínio, namespace e Discovery Server.
#   Depois: cada nova chamada abre mais um terminal no mesmo container.
# Os IPs vêm de DHCP: se mudarem, use ISAC_IP=<ip> ./scripts/lab.sh robot2 (o IP aparece na tela do robô).
# Sem a GPU no RViz: ISAC_RENDER=software ./scripts/lab.sh robot2 (o mapa pode perder as cores).
set -euo pipefail
uso='Uso: ./scripts/lab.sh robot1|robot2|robot3'
robo=${1:?$uso}
# O número do robô é o ID do Discovery Server dele, que é a posição na lista. IPs de 07/12/2026.
case $robo in
  robot1) posicao=';';   ip=192.168.68.57 ;;
  robot2) posicao=';;';  ip=192.168.68.56 ;;
  robot3) posicao=';;;'; ip=192.168.68.53 ;;
  *) echo "$uso" >&2; exit 1 ;;
esac

if docker ps --format '{{.Names}}' | grep -Fxq isac-lab; then
  atual=$(docker exec isac-lab printenv TB4_NS)
  if [[ $atual != "/$robo" ]]; then
    echo "O isac-lab já está aberto para $atual. Feche antes com: docker stop isac-lab" >&2
    exit 1
  fi
  exec docker exec -it isac-lab /ros_entrypoint.sh bash
fi

export ROS_DOMAIN_ID=0 TB4_NS="/$robo" RMW_IMPLEMENTATION=rmw_fastrtps_cpp ROS_SUPER_CLIENT=True
export ROS_DISCOVERY_SERVER="$posicao${ISAC_IP:-$ip}:11811;"
echo "Container isac-lab para $robo (${ISAC_IP:-$ip}). Outros terminais: ./scripts/lab.sh $robo"
exec "$(dirname -- "${BASH_SOURCE[0]}")/sim.sh" --lab
