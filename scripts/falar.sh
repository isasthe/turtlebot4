#!/usr/bin/env bash
# Fala com o orquestrador durante a rodada. Exemplos:
#   ./scripts/falar.sh 'encontre a mochila e a caixa'          (inicia, se a rodada aguarda o pedido)
#   ./scripts/falar.sh 'robot1, onde você está? vá para a doca'
#   ./scripts/falar.sh 'voltem para as docas'
set -euo pipefail
[[ $# -gt 0 ]] || { echo "Uso: $0 'comando em português'" >&2; exit 1; }
docker ps --format '{{.Names}}' | grep -qx isac-sim || { echo 'Simulação fora do ar.' >&2; exit 1; }
exec docker exec isac-sim /ros_entrypoint.sh python3 /work/missao/falar.py "$*"
