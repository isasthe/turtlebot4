#!/usr/bin/env bash
# Terminal no container do laboratório, já configurado para um ou mais robôs físicos.
# Uso: ./scripts/lab.sh robot2                    um robô
#      ./scripts/lab.sh robot1 robot2 robot3      a frota: o PC vê os três ao mesmo tempo
#   1ª vez: abre o container isac-lab (scripts/sim.sh --lab) com domínio e Discovery Server de cada robô.
#   Depois: cada nova chamada, com os mesmos robôs, abre mais um terminal no mesmo container.
#   TB4_NS fica com o primeiro robô da lista (padrão dos comandos que usam um robô só).
# Os IPs vêm de DHCP (aparecem na tela do robô): ISAC_IP_robot2=<ip> ./scripts/lab.sh robot2.
# Sem a GPU no RViz: ISAC_RENDER=software ./scripts/lab.sh ... (o mapa pode perder as cores).
set -euo pipefail
uso='Uso: ./scripts/lab.sh robot1|robot2|robot3 [mais robôs]'
(($# > 0)) || { echo "$uso" >&2; exit 1; }

# O número do robô é o ID do Discovery Server dele, que é a posição na lista. IPs de 07/12/2026.
declare -A ips=([robot1]=192.168.68.57 [robot2]=192.168.68.56 [robot3]=192.168.68.53)
servidores=('' '' '' '')
for robo in "$@"; do
  [[ -n ${ips[$robo]:-} ]] || { echo "$uso" >&2; exit 1; }
  ip_var=ISAC_IP_$robo
  servidores[${robo#robot}]="${!ip_var:-${ips[$robo]}}:11811"
done
lista=$(IFS=';'; echo "${servidores[*]}")
lista="${lista%%;}"; lista="${lista%%;}"; lista="${lista%%;}"   # sem posições vazias no fim
discovery="$lista;"

if docker ps --format '{{.Names}}' | grep -Fxq isac-lab; then
  atual=$(docker exec isac-lab printenv ROS_DISCOVERY_SERVER)
  if [[ $atual != "$discovery" ]]; then
    echo "O isac-lab já está aberto para outros robôs ($atual). Feche antes com: docker stop isac-lab" >&2
    exit 1
  fi
  exec docker exec -it isac-lab /ros_entrypoint.sh bash
fi

export ROS_DOMAIN_ID=0 TB4_NS="/$1" RMW_IMPLEMENTATION=rmw_fastrtps_cpp ROS_SUPER_CLIENT=True
export ROS_DISCOVERY_SERVER="$discovery"
echo "Container isac-lab para $* (ROS_DISCOVERY_SERVER=$discovery). Outros terminais: ./scripts/lab.sh $*"
exec "$(dirname -- "${BASH_SOURCE[0]}")/sim.sh" --lab
