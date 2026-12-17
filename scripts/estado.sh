#!/usr/bin/env bash
# Mostra o que está no ar e a velocidade da simulação em relação ao tempo real; no laboratório, o estado da missão.
# Uso: ./scripts/estado.sh [segundos de medição, padrão 30]
set -uo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
janela=${1:-30}

for c in isac-sim isac-lab isac-llm; do
  docker ps --format '{{.Names}}' | grep -qx $c && echo "$c: no ar" || echo "$c: parado"
done
curl -fsS -m 2 http://127.0.0.1:8080/health >/dev/null 2>&1 && echo 'LLM: pronta' || echo 'LLM: sem resposta'
echo "energia: $(cat /sys/class/power_supply/BAT*/status 2>/dev/null | head -1), perfil $(powerprofilesctl get 2>/dev/null || echo '?')"
if docker ps --format '{{.Names}}' | grep -qx isac-lab; then
  docker exec isac-lab /ros_entrypoint.sh bash -c \
    "timeout 5 ros2 topic echo /missao/estado std_msgs/msg/String --once --field data 2>/dev/null | head -1 | sed 's/^/missão: /'"
fi
docker ps --format '{{.Names}}' | grep -qx isac-sim || exit 0

docker exec isac-sim /ros_entrypoint.sh bash -c "
  relogio() { timeout 5 ros2 topic echo /clock --once --field clock.sec 2>/dev/null | head -1; }
  a=\$(relogio); sleep $janela; b=\$(relogio)
  if [[ -n \$a && -n \$b ]]; then
    echo \"simulação: \$((b - a)) s simulados em $janela s, fator ≈ \$(( (b - a) * 100 / $janela ))% do tempo real\"
  else
    echo 'simulação: sem /clock (Gazebo parado ou ainda subindo)'
  fi
  timeout 5 ros2 topic echo /missao/estado std_msgs/msg/String --once --field data 2>/dev/null | head -1 | sed 's/^/missão: /'
"
