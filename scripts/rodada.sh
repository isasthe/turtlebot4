#!/usr/bin/env bash
# Roda uma rodada completa da missão no container que estiver no ar: a simulação aberta por
# ./scripts/subir.sh (isac-sim) ou o laboratório aberto por ./scripts/lab.sh (isac-lab, com lab.yaml).
# O que cada opção faz está em missao/rodada.sh.
# Uso: ./scripts/rodada.sh 'pedido em português' [--estrategia gulosa] [--limite 240] [--sem-llm] [--sem-visao]
#                           [--detector hsv|yoloe|yoloe_hsv]
#   Por padrão as observações vêm da câmera dos robôs: YOLOE + cor sobre os objetos do Fuel (maze.yaml).
#   --detector hsv    só cor, sobre as primitivas (maze-primitivas.yaml), como antes de 02/12
#   --detector yoloe  só a classe, sem conferir a cor (para comparar com o yoloe_hsv)
#   Antes da primeira rodada com YOLOE: ./scripts/baixar_visao.sh (modelos do Fuel e pesos)
#   --sem-visao  usa a percepção simulada (posição real dos alvos); exige ./scripts/subir.sh --sem-visao
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
# Com os dois no ar, vale o laboratório (isac-lab vem antes de isac-sim na ordem alfabética).
container=$(docker ps --format '{{.Names}}' | grep -x -e isac-lab -e isac-sim | sort | head -1 || true)
[[ -n $container ]] || {
  echo 'Nem simulação nem laboratório no ar. Rode ./scripts/subir.sh ou ./scripts/lab.sh antes.' >&2
  exit 1
}
tty=(); [[ -t 0 ]] && tty=(-it)
inicio=$(date +%Y%m%d-%H%M%S)
status=0
docker exec "${tty[@]}" "$container" /ros_entrypoint.sh bash /work/missao/rodada.sh "$@" || status=$?
# No laboratório, traz o log da visão de cada robô (o no_camera.py diz o que viu e por que descartou).
# Em logs/visao-robotN-<início>.log; robô fora da rede só gera aviso.
if [[ $container == isac-lab ]]; then
  source scripts/robos.sh
  robos=$(printf '%s\n' "$@" | grep -A1 -x -- --robos | tail -1 || true)
  [[ -n $robos && $robos != --robos ]] || robos=${!ips[*]}
  for robo in $robos; do
    scp -q -o BatchMode=yes -o ConnectTimeout=5 "ubuntu@${ips[$robo]}:isac_visao/no_camera.log" \
      "logs/visao-$robo-$inicio.log" 2>/dev/null \
      && echo "Visão do $robo: logs/visao-$robo-$inicio.log" \
      || echo "Sem o no_camera.log do $robo (${ips[$robo]})." >&2
  done
fi
exit "$status"
