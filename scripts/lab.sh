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
uso='Uso: ./scripts/lab.sh robotN [mais robôs]'
(($# > 0)) || { echo "$uso" >&2; exit 1; }

# O número do robô é o ID do Discovery Server dele, que é a posição na lista.
source "$(dirname -- "${BASH_SOURCE[0]}")/robos.sh"   # tabela de IPs (ips)
servidores=(); maior=0
for robo in "$@"; do
  [[ -n ${ips[$robo]:-} ]] || { echo "$uso" >&2; exit 1; }
  ip_var=ISAC_IP_$robo; n=$((10#${robo#robot}))
  servidores[n]="${!ip_var:-${ips[$robo]}}:11811"
  ((n > maior)) && maior=$n
done
for ((i = 0; i <= maior; i++)); do servidores[i]=${servidores[i]:-}; done   # posições vazias ficam ';;'
lista=$(IFS=';'; echo "${servidores[*]}")   # vai até o maior robô: sem posições vazias no fim
discovery="$lista;"
# ISAC_DESCOBERTA=pc (14/12, a testar com robôs): os processos do container usam um Discovery Server no próprio PC
# (ID 0, 127.0.0.1), que o ambiente_lab.sh liga aos servidores dos robôs. Os nós do PC (Nav2, coordenador) se
# descobrem sem passar pelo Wi-Fi, e cada robô vê um servidor do PC, não cada processo (B6). A frota vai em
# ISAC_FROTA, para conferir os robôs e gerar o XML: robot=ip, na ordem.
frota=''; for robo in "$@"; do ip_var=ISAC_IP_$robo; frota+="$robo=${!ip_var:-${ips[$robo]}} "; done; frota=${frota% }
[[ ${ISAC_DESCOBERTA:-robo} == pc ]] && discovery='127.0.0.1:11811;'

if docker ps --format '{{.Names}}' | grep -Fxq isac-lab; then
  atual="$(docker exec isac-lab printenv ROS_DISCOVERY_SERVER) $(docker exec isac-lab printenv ISAC_FROTA)"
  if [[ $atual != "$discovery $frota" ]]; then
    echo "O isac-lab já está aberto para outros robôs ou outra descoberta ($atual). Feche antes com: docker stop isac-lab" >&2
    exit 1
  fi
  [[ ${ISAC_DESTACADO:-0} == 1 ]] && { echo 'O isac-lab já está aberto.'; exit 0; }
  exec docker exec -it -e ROS_SUPER_CLIENT=True isac-lab /ros_entrypoint.sh bash   # terminal: super cliente
fi

export ROS_DOMAIN_ID=0 TB4_NS="/$1" RMW_IMPLEMENTATION=rmw_fastrtps_cpp ROS_SUPER_CLIENT=False
# ROS_SUPER_CLIENT como no configure_discovery.sh oficial (turtlebot4_setup): True só em terminal interativo.
# Processos sem terminal (Nav2, coordenador, painel, visão, scripts) são clientes comuns e só recebem da
# descoberta o que assinam; o super cliente recebe tudo de todos os servidores (spec robos-caindo-na-subida, S3).
# Sem super cliente, `ros2 topic echo` precisa do tipo na linha de comando.
export ROS_DISCOVERY_SERVER="$discovery" ISAC_FROTA="$frota" ISAC_DESCOBERTA=${ISAC_DESCOBERTA:-robo}
echo "Container isac-lab para $* (ROS_DISCOVERY_SERVER=$discovery). Outros terminais: ./scripts/lab.sh $*"
# ISAC_DESTACADO=1: container em segundo plano, para scripts usarem com docker exec. Sem um comando
# que fique rodando, o bash sem terminal terminaria na hora e o container fecharia junto.
comando=(); [[ ${ISAC_DESTACADO:-0} == 1 ]] && comando=(sleep infinity)
exec "$(dirname -- "${BASH_SOURCE[0]}")/sim.sh" --lab "${comando[@]}"
