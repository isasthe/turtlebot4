#!/usr/bin/env bash
# Roda uma rodada completa da missão na simulação já aberta por ./scripts/subir.sh.
# Uso: ./scripts/rodada.sh 'pedido em português' [--estrategia gulosa] [--limite 240] [--sem-llm] [--visao]
#   --visao  observações pela câmera dos robôs (detector por cor); exige ./scripts/subir.sh --visao
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
docker ps --format '{{.Names}}' | grep -qx isac-sim || {
  echo 'Simulação fora do ar. Rode ./scripts/subir.sh antes.' >&2
  exit 1
}
tty=(); [[ -t 0 ]] && tty=(-it)
exec docker exec "${tty[@]}" isac-sim /ros_entrypoint.sh bash /work/missao/rodada_sim.sh "$@"
