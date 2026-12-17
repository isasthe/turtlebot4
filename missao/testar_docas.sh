#!/usr/bin/env bash
# Ciclos de undock -> pose de aproximação -> dock para cada robô, com tempos.
# Uso, no container (simulação ou laboratório), com os robôs acoplados e o Nav2 ativo:
#   bash missao/testar_docas.sh missao/config/maze.yaml [ciclos=3] [robôs...]
# Na simulação os robôs rodam em paralelo; no laboratório, passe um robô por vez.
set -uo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
config=${1:?Informe a configuração da missão}
ciclos=${2:-3}
shift $(( $# >= 2 ? 2 : 1 ))
marca=$(date +%Y%m%d-%H%M%S)
saida=logs/docas-$marca.log

mapfile -t linhas < <(PYTHONDONTWRITEBYTECODE=1 python3 - "$config" "$@" <<'PY'
import sys
from math import cos, sin, radians
sys.path.insert(0, '.')
from missao.config import carregar_config
pedidos = set(sys.argv[2:])
for r in carregar_config(sys.argv[1], aceitar_provisorio=True).robos:
    if pedidos and r.nome not in pedidos:
        continue
    x, y, yaw = r.doca
    ax, ay = x - r.aproximacao * cos(radians(yaw)), y - r.aproximacao * sin(radians(yaw))
    print(r.nome, round(ax, 3), round(ay, 3), round(sin(radians(yaw) / 2), 4), round(cos(radians(yaw) / 2), 4))
PY
)

acao() {  # acao <tipo> <robô> [meta] -> imprime "<status> <segundos>"
  local inicio fim status
  inicio=$(date +%s.%N)
  case $1 in
    undock) status=$(timeout 90 ros2 action send_goal "/$2/undock" irobot_create_msgs/action/Undock '{}' 2>&1) ;;
    dock) status=$(timeout 120 ros2 action send_goal "/$2/dock" irobot_create_msgs/action/Dock '{}' 2>&1) ;;
    nav) status=$(timeout 120 ros2 action send_goal "/$2/navigate_to_pose" nav2_msgs/action/NavigateToPose "$3" 2>&1) ;;
  esac
  fim=$(date +%s.%N)
  if grep -q 'rejected' <<< "$status"; then status=REJEITADA
  else status=$(grep -oE 'status: [A-Z]+' <<< "$status" | tail -1 | cut -d' ' -f2); fi
  printf '%s %s\n' "${status:-SEM_RESPOSTA}" "$(awk -v a="$inicio" -v b="$fim" 'BEGIN { printf "%.1fs", b - a }')"
}

ciclo_robo() {
  local robo=$1 ax=$2 ay=$3 z=$4 w=$5 n r1 r2 r3 docado
  local meta="{pose: {header: {frame_id: map}, pose: {position: {x: $ax, y: $ay}, orientation: {z: $z, w: $w}}}}"
  for n in $(seq "$ciclos"); do
    r1=$(acao undock "$robo"); r2=$(acao nav "$robo" "$meta"); r3=$(acao dock "$robo")
    docado=$(timeout 8 ros2 topic echo "/$robo/dock_status" irobot_create_msgs/msg/DockStatus --once --field is_docked \
      --qos-reliability best_effort 2>/dev/null | head -1)
    echo "$robo ciclo $n | undock $r1 | aproximação $r2 | dock $r3 | acoplado=${docado:-?}"
    if [[ ${docado,,} != true ]]; then
      echo "$robo ficou fora da doca; ciclos interrompidos para este robô."
      return 1
    fi
  done
}

echo "Teste de docas, $ciclos ciclo(s). ISAC_CREATE3_HZ=${ISAC_CREATE3_HZ:-oficial} ISAC_LIDAR_HZ=${ISAC_LIDAR_HZ:-oficial}" | tee "$saida"
for linha in "${linhas[@]}"; do
  read -r robo ax ay z w <<< "$linha"
  ciclo_robo "$robo" "$ax" "$ay" "$z" "$w" 2>&1 | tee -a "$saida" &
done
wait
echo "Registro: $saida"
