#!/usr/bin/env bash
# Informa a pose de cada robô acoplado ao AMCL e confirma o Nav2 ativo.
# Uso, no container: bash missao/preparar.sh missao/config/maze.yaml
# Serve para simulação e laboratório: com o robô na doca, a pose é a da doca.
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
config=${1:?Informe a configuração da missão, por exemplo missao/config/maze.yaml}
cov='[0.05,0,0,0,0,0, 0,0.05,0,0,0,0, 0,0,0,0,0,0, 0,0,0,0,0,0, 0,0,0,0,0,0, 0,0,0,0,0,0.05]'

mapfile -t robos < <(python3 - "$config" <<'PY'
import sys
from math import cos, sin, radians
sys.path.insert(0, '.')
from missao.config import carregar_config
for r in carregar_config(sys.argv[1]).robos:
    x, y, yaw = r.doca
    print(r.nome, x, y, sin(radians(yaw) / 2), cos(radians(yaw) / 2))
PY
)

# Um robô por processo, todos ao mesmo tempo (SB5): em 11/12, um por vez, a pose levava até ~2,5 min.
preparar_robo() {
  local robo x y z w acoplado tentativa
  read -r robo x y z w <<< "$1"
  if [[ -n ${IGN_PARTITION:-} ]]; then
    python3 sim/esperar_robo.py "$robo"
  fi
  # Logo depois da subida, a descoberta do ROS pode não conhecer o tópico ainda: até 3 tentativas.
  # Sem o tópico, o echo escreve um aviso na saída e termina com erro; o grep fica só com True/False
  # e o `|| true` evita que o pipefail encerre o script em silêncio (visto em 10/12, sem robôs).
  for _ in 1 2 3 4 5; do
    acoplado=$(timeout 40 ros2 topic echo "/$robo/dock_status" irobot_create_msgs/msg/DockStatus --once --field is_docked --spin-time 15 \
      --qos-reliability best_effort 2>/dev/null | grep -m1 -ixE 'true|false' || true)
    [[ -n $acoplado ]] && break
    sleep 3
  done
  if [[ -z $acoplado ]]; then
    echo "Sem /$robo/dock_status: o PC não vê o $robo (robô desligado, rede ou Discovery Server)." >&2
    return 1
  fi
  if [[ ${acoplado,,} != true ]]; then
    echo "$robo não está acoplado. Leve-o à doca antes de iniciar a missão." >&2
    return 1
  fi
  # No laboratório, a resposta do AMCL ao lifecycle_manager às vezes se perde dentro do PC e a
  # localização fica parada (ensaio de 10/12). Ativa map_server e amcl se ainda não estiverem ativos.
  python3 sim/retomar_nav2.py "$robo" localizacao > /dev/null
  # Logo após a subida o serviço pode demorar a responder; tente três vezes.
  for tentativa in 1 2 3; do
    if timeout 20 ros2 service call "/$robo/set_initial_pose" nav2_msgs/srv/SetInitialPose \
        "{pose: {header: {frame_id: map}, pose: {pose: {position: {x: $x, y: $y}, orientation: {z: $z, w: $w}}, covariance: $cov}}}" \
        > /dev/null 2>&1; then
      break
    fi
    # A resposta do serviço pode se perder mesmo com a pose aplicada (11/12: o AMCL registrou
    # "Setting pose" e "failed to send response"). Confere a pose publicada pelo AMCL (até 0,3 m).
    if timeout 30 ros2 topic echo "/$robo/amcl_pose" geometry_msgs/msg/PoseWithCovarianceStamped --once --field pose.pose.position --spin-time 10 \
        --qos-durability transient_local --qos-reliability reliable 2>/dev/null \
        | awk -v x="$x" -v y="$y" '/^x:/{px=$2} /^y:/{py=$2} END{exit !(px!="" && (px-x)^2+(py-y)^2 < 0.09)}'; then
      break
    fi
    if [[ $tentativa == 3 ]]; then
      echo "Sem resposta à pose inicial de $robo após três tentativas." >&2
      return 1
    fi
    echo "Pose inicial de $robo sem resposta; nova tentativa."
  done
  echo "$robo acoplado, pose inicial em ($x, $y)."
}
pids=(); falhas=0
for linha in "${robos[@]}"; do preparar_robo "$linha" & pids+=($!); done
for pid in "${pids[@]}"; do wait "$pid" || falhas=$((falhas + 1)); done
((falhas == 0)) || { echo "$falhas robô(s) sem pose inicial: a rodada não começa." >&2; exit 1; }


# 18/12: o planner_server de um robô não respondeu e a rodada inteira caía (o painel a relançava em laço).
# Agora o robô sem Nav2 ativo fica fora (acoplado) e a rodada segue com os outros.
ok=()
for linha in "${robos[@]}"; do
  read -r robo _ <<< "$linha"
  if timeout 90 python3 sim/retomar_nav2.py "$robo" navegacao > /dev/null 2>&1; then
    echo "$robo com Nav2 ativo."; ok+=("$robo")
  else
    echo "AVISO: $robo sem Nav2 ativo: fica fora da rodada (segue acoplado)." >&2
  fi
done
((${#ok[@]})) || { echo 'Nenhum robô com Nav2 ativo: a rodada não começa.' >&2; exit 1; }
[[ -n ${ISAC_ROBOS_ATIVOS:-} ]] && echo "${ok[*]}" > "$ISAC_ROBOS_ATIVOS"
echo "Frota pronta para a missão: ${ok[*]}."
