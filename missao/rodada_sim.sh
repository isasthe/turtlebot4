#!/usr/bin/env bash
# Rodada completa na simulação: prepara a frota, liga a percepção simulada,
# roda o coordenador e encerra a percepção no fim.
# Uso, no container da simulação, com o launch da frota já aberto:
#   bash missao/rodada_sim.sh 'Encontre a garrafa amarela, a caixa vermelha, a mochila azul e o cone laranja'
#   bash missao/rodada_sim.sh --aguardar      (espera o pedido por ./scripts/falar.sh)
#   bash missao/rodada_sim.sh '…' --visao     (observações pela câmera, detector por cor; a simulação
#                                              precisa ter subido com ./scripts/subir.sh --visao)
# Opções do coordenador vêm depois do pedido, por exemplo: --estrategia proxima --limite 240 --sem-llm
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
: "${IGN_PARTITION:?Execute no container da simulação (./scripts/sim.sh)}"
visao=0; resto=()
for argumento in "$@"; do
  if [[ $argumento == --visao ]]; then visao=1; else resto+=("$argumento"); fi
done
set -- ${resto[@]+"${resto[@]}"}
pedido=${1:?Informe o pedido em português entre aspas, ou --aguardar}
shift
if [[ $pedido == --aguardar ]]; then inicial=(); else inicial=(--pedido "$pedido"); fi
config=${ISAC_MISSAO_CONFIG:-missao/config/maze.yaml}
export PYTHONDONTWRITEBYTECODE=1
marca=$(date +%Y%m%d-%H%M%S)

if ! curl -fsS -m 3 "${ISAC_LLM_URL:-http://127.0.0.1:8080}/health" >/dev/null 2>&1 && [[ " $* " != *' --sem-llm '* ]]; then
  echo 'LLM local fora do ar: rode ./scripts/llm.sh no host ou use --sem-llm.' >&2
  exit 1
fi

bash missao/preparar.sh "$config"
if ((visao)); then
  topicos=$(timeout 15 ros2 topic list 2>/dev/null || true)     # sem pipe: grep -q + pipefail dá falso erro
  if ! grep -q '/oakd/rgb/preview/image_raw' <<<"$topicos"; then
    echo 'Sem imagens das câmeras: suba a simulação com ./scripts/subir.sh --visao.' >&2
    exit 1
  fi
  python3 missao/percepcao_simulada.py "$config" --gazebo --so-alvos   # só cria os objetos no Gazebo
  python3 missao/percepcao_camera.py "$config" --detector cor --ros-args -p use_sim_time:=true \
    > "logs/missao-percepcao-$marca.log" 2>&1 &
else
  python3 missao/percepcao_simulada.py "$config" --gazebo --ros-args -p use_sim_time:=true \
    > "logs/missao-percepcao-$marca.log" 2>&1 &
fi
percepcao=$!
trap 'kill "$percepcao" 2>/dev/null || true' EXIT
sleep 3
grep -E 'Gazebo:|Registro:' "logs/missao-percepcao-$marca.log" || true

set -o pipefail
python3 missao/coordenador.py "$config" "${inicial[@]}" "$@" --ros-args -p use_sim_time:=true \
  2>&1 | tee "logs/missao-rodada-$marca.log"
