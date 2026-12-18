#!/usr/bin/env bash
# Localização (AMCL) e Nav2 no PC para cada robô físico, com os launches oficiais do TurtleBot 4,
# os mesmos dos guias de um robô (docs/laboratorio/um-robo-no-laboratorio.md), um log por launch.
# Uso, no container do laboratório (./scripts/lab.sh robot1 robot2 robot3):
#   bash missao/subir_lab.sh robot1 robot2 robot3
# Fica em primeiro plano: Ctrl+C derruba todos. A pose inicial de cada AMCL quem dá é o
# missao/preparar.sh, chamado pelo rodada.sh (com o robô na doca, a pose é a da doca).
# Se o trio decidir rodar o Nav2 dentro do robô (pendência B1), este script deixa de ser usado.
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
: "${ISAC_LAB:?Execute no container do laboratório (./scripts/lab.sh robot1 robot2 robot3)}"
(($# > 0)) || { echo 'Uso: bash missao/subir_lab.sh robot1 [robot2 robot3]' >&2; exit 1; }
mapa=$(python3 -c "import sys; sys.path.insert(0, '.'); from missao.config import carregar_config; print(carregar_config('${ISAC_MISSAO_CONFIG:-missao/config/lab.yaml}').mapa)")
marca=$(date +%Y%m%d-%H%M%S)
mkdir -p logs
trap 'kill $(jobs -p) 2>/dev/null || true' EXIT
for robo in "$@"; do
  # Os launches oficiais, com /parameter_events só entre os nós do PC (ver o launch).
  # ROS_SUPER_CLIENT=False: cliente comum só recebe da descoberta os tópicos que usa; o super cliente do
  # container (lab.sh, para o ros2 de inspeção) recebe tudo. Com os 33 processos do Nav2 de 3 robôs como
  # super clientes, a descoberta era ~92 % do Wi-Fi: 31 a 44 Mbit/s por robô e ping até 157 ms. Como
  # clientes: 2,3 a 3,1 Mbit/s e ping de 2 a 5 ms (11/12, captura no robot3).
  # Bond de 20 s (o nav2_bringup da imagem lê ISAC_SIM_BOND_TIMEOUT; padrão 4 s, e o sim usa 25 com 3 robôs).
  # 18/12: o Nav2 do 2º ou 3º robô a subir caiu em todas as subidas por "map_server was unable to be reached
  # after 4.00s by bond" e a localização nunca ativava.
  ISAC_SIM_BOND_TIMEOUT=${ISAC_SIM_BOND_TIMEOUT:-20.0} ROS_SUPER_CLIENT=False ros2 launch missao/nav2_lab.launch.py namespace:="/$robo" map:="$mapa" \
    > "logs/lab-$robo-nav2-$marca.log" 2>&1 &
  # Um robô de cada vez: os servidores do mapa e os costmaps sobem mais rápido sem disputar a CPU.
  sleep 10
  echo "$robo: localização e Nav2 subindo (logs/lab-$robo-nav2-$marca.log)"
done
echo 'Confira com: ros2 lifecycle get /robotN/amcl e ros2 lifecycle get /robotN/bt_navigator (active [3]).'
echo 'Ctrl+C encerra tudo.'
wait
