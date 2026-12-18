#!/usr/bin/env bash
# Roda uma rodada completa da missão no container que estiver no ar: a simulação aberta por
# ./scripts/subir.sh (isac-sim) ou o laboratório preparado por ./scripts/subir.sh --lab (isac-lab, com lab.yaml).
# O que cada opção faz está em missao/rodada.sh.
# Uso: ./scripts/rodada.sh 'pedido em português' [--estrategia gulosa] [--limite 240] [--sem-llm] [--sem-visao]
#                           [--visao pc|robo] [--robos 'robot1 robot2'] [--detector hsv|yoloe|yoloe_hsv]
#      ./scripts/rodada.sh --acompanhar     volta a mostrar a rodada em andamento (ou a última)
#   A rodada roda destacada no container (CM7): este terminal só mostra o log (logs/rodada-<início>.out).
#   Ctrl+C aqui NÃO para a rodada (11/12: o Ctrl+C deixava o coordenador e os vigias meio vivos).
#   Parar: ./scripts/descer.sh --rodada (robôs param onde estão; peça antes "voltem para as docas").
#   Simulação: --detector hsv (primitivas), yoloe (só classe) ou yoloe_hsv (padrão); --sem-visao usa a percepção
#   simulada e exige ./scripts/subir.sh --sem-visao. Antes da 1ª rodada com YOLOE: ./scripts/baixar_visao.sh
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
# Com os dois no ar, vale o laboratório (isac-lab vem antes de isac-sim na ordem alfabética).
container=$(docker ps --format '{{.Names}}' | grep -x -e isac-lab -e isac-sim | sort | head -1 || true)
[[ -n $container ]] || {
  echo 'Nem simulação nem laboratório no ar. Rode ./scripts/subir.sh (simulação) ou ./scripts/subir.sh --lab <robôs>.' >&2
  exit 1
}
em_andamento() { docker exec "$container" pgrep -f '[m]issao/rodada.sh' >/dev/null 2>&1; }

# Mostra o log até a rodada terminar; Ctrl+C só sai daqui. Devolve o código de saída da rodada.
acompanhar() {
  local saida=$1 status=${1%.out}.status
  trap 'echo; echo "A rodada continua. Acompanhar: ./scripts/rodada.sh --acompanhar · Falar: ./scripts/falar.sh \"…\" · Parar: ./scripts/descer.sh --rodada"; exit 0' INT
  tail -n +1 -F "$saida" 2>/dev/null &
  local seguidor=$!
  until [[ -s $status ]]; do
    sleep 1
    docker ps -q -f "name=^$container$" | grep -q . || { echo "O container $container saiu." >&2; break; }
  done
  sleep 1; kill "$seguidor" 2>/dev/null; wait "$seguidor" 2>/dev/null || true
  trap - INT
  return "$(cat "$status" 2>/dev/null || echo 1)"
}

if [[ ${1:-} == --acompanhar ]]; then
  ultima=$(ls -t logs/rodada-*.out 2>/dev/null | head -1)
  [[ -n $ultima ]] || { echo 'Nenhuma rodada em logs/rodada-*.out.' >&2; exit 1; }
  em_andamento || echo "Nenhuma rodada em andamento; mostrando a última ($ultima)."
  acompanhar "$ultima"; exit $?
fi
if em_andamento; then
  echo 'Já há uma rodada em andamento: ./scripts/rodada.sh --acompanhar, ou pare com ./scripts/descer.sh --rodada.' >&2
  exit 1
fi

inicio=$(date +%Y%m%d-%H%M%S)
mkdir -p logs
saida=logs/rodada-$inicio.out
argumentos=$(printf '%q ' "$@")
docker exec -d -w /work "$container" bash -c \
  "/ros_entrypoint.sh bash /work/missao/rodada.sh $argumentos > $saida 2>&1; echo \$? > logs/rodada-$inicio.status"
echo "Rodada destacada no $container (log: $saida). Ctrl+C só para de mostrar."
status=0
acompanhar "$saida" || status=$?

# No laboratório com a visão no robô, traz o log de cada no_camera.py (o que viu e por que descartou).
if [[ $container == isac-lab && ( " $* " == *' --visao robo '* || ( ${ISAC_VISAO:-pc} == robo && " $* " != *' --visao pc '* ) ) ]]; then
  source scripts/robos.sh
  robos=$(printf '%s\n' "$@" | grep -A1 -x -- --robos | tail -1 || true)
  [[ -n $robos && $robos != --robos ]] || robos=${!ips[*]}
  for robo in $robos; do
    timeout 30 scp -q -o BatchMode=yes -o ConnectTimeout=5 "ubuntu@${ips[$robo]}:isac_visao/no_camera.log" \
      "logs/visao-$robo-$inicio.log" 2>/dev/null \
      && echo "Visão do $robo: logs/visao-$robo-$inicio.log" \
      || echo "Sem o no_camera.log do $robo (${ips[$robo]})." >&2
  done
fi
exit "$status"
