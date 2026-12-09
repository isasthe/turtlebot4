#!/usr/bin/env bash
# Rodada completa na simulação: prepara a frota, liga a percepção (câmera por padrão),
# roda o coordenador e encerra a percepção no fim.
# Uso, no container da simulação, com o launch da frota já aberto:
#   bash missao/rodada_sim.sh 'Encontre o hidrante vermelho, a caixa de papelão marrom, o extintor vermelho e o cone de sinalização'
#   bash missao/rodada_sim.sh --aguardar      (espera o pedido por ./scripts/falar.sh)
#   Por padrão as observações vêm da câmera dos robôs, com o detector de percepcao.detector do YAML
#   (no maze.yaml, yoloe_hsv sobre os objetos do Fuel). Para testar cada peça separada:
#   bash missao/rodada_sim.sh '…' --detector hsv        só cor, nas primitivas (maze-primitivas.yaml)
#   bash missao/rodada_sim.sh '…' --detector yoloe      só a classe, sem conferir a cor
#   bash missao/rodada_sim.sh '…' --detector yoloe_hsv  classe e cor na máscara (padrão)
#   bash missao/rodada_sim.sh '…' --sem-visao (percepção simulada, com a posição real dos alvos)
#   Os alvos são sorteados a cada rodada (semente no log); --semente N repete um sorteio e
#   --alvos-fixos usa as posições de simulacao.alvos.
# Opções do coordenador vêm depois do pedido, por exemplo: --estrategia proxima --limite 240 --sem-llm
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
: "${IGN_PARTITION:?Execute no container da simulação (./scripts/sim.sh)}"
visao=1; semente=$((RANDOM % 1000)); detector=''; config_arg=''; resto=()
while (($#)); do
  case $1 in
    --visao) visao=1 ;;                                        # padrão
    --sem-visao) visao=0 ;;
    --detector) detector=${2:?Informe hsv, yoloe ou yoloe_hsv}; shift ;;
    --semente) semente=${2:?Informe a semente}; shift ;;       # mesmas posições dos alvos
    --alvos-fixos) semente='' ;;                               # posições de simulacao.alvos
    --config) config_arg=${2:?Informe o YAML da missão}; shift ;; # ex.: missao/config/lab-sim.yaml
    *) resto+=("$1") ;;
  esac
  shift
done
set -- ${resto[@]+"${resto[@]}"}
pedido=${1:?Informe o pedido em português entre aspas, ou --aguardar}
shift
if [[ $pedido == --aguardar ]]; then inicial=(); else inicial=(--pedido "$pedido"); fi
# O modo só HSV usa as primitivas de cor lisa; os do YOLOE, os objetos do Fuel (maze.yaml).
padrao=missao/config/maze.yaml
[[ $detector == hsv || $detector == cor ]] && padrao=missao/config/maze-primitivas.yaml
config=${config_arg:-${ISAC_MISSAO_CONFIG:-$padrao}}
export PYTHONDONTWRITEBYTECODE=1
marca=$(date +%Y%m%d-%H%M%S)
sorteio=(--registro "logs/alvos-$marca.json"); [[ -n $semente ]] && sorteio+=(--sortear "$semente")

if ! curl -fsS -m 3 "${ISAC_LLM_URL:-http://127.0.0.1:8080}/health" >/dev/null 2>&1 && [[ " $* " != *' --sem-llm '* ]]; then
  echo 'LLM local fora do ar: rode ./scripts/llm.sh no host ou use --sem-llm.' >&2
  exit 1
fi

bash missao/preparar.sh "$config"
if ((visao)); then
  topicos=$(timeout 15 ros2 topic list 2>/dev/null || true)     # sem pipe: grep -q + pipefail dá falso erro
  if ! grep -q '/oakd/rgb/preview/image_raw' <<<"$topicos"; then
    echo 'Sem imagens das câmeras: suba a simulação sem --sem-visao (ou rode com --sem-visao).' >&2
    exit 1
  fi
  python3 missao/percepcao_simulada.py "$config" --gazebo --so-alvos "${sorteio[@]}"   # só cria os objetos no Gazebo
  python3 missao/percepcao_camera.py "$config" ${detector:+--detector "$detector"} --ros-args -p use_sim_time:=true \
    > "logs/missao-percepcao-$marca.log" 2>&1 &
else
  python3 missao/percepcao_simulada.py "$config" --gazebo "${sorteio[@]}" --ros-args -p use_sim_time:=true \
    > "logs/missao-percepcao-$marca.log" 2>&1 &
fi
percepcao=$!
# Um vigia por robô: se o coordenador cair, cada um traz o seu robô à doca (missao/vigia.py).
vigias=()
for robo in $(python3 -c "import sys; sys.path.insert(0, '.'); from missao.config import carregar_config; print(' '.join(r.nome for r in carregar_config('$config', aceitar_provisorio=True).robos))"); do
  # Relógio comum, não o simulado: o vigia só mede silêncio, e assinar o /clock custava ~0,2 núcleo cada.
  python3 missao/vigia.py "$config" "$robo" > "logs/vigia-$robo-$marca.log" 2>&1 &
  vigias+=($!)
done
trap 'kill "$percepcao" "${vigias[@]}" 2>/dev/null || true' EXIT
sleep 3
grep -E 'Gazebo:|Registro:|sorteados' "logs/missao-percepcao-$marca.log" || true

set -o pipefail
if python3 missao/coordenador.py "$config" "${inicial[@]}" "$@" --ros-args -p use_sim_time:=true \
  2>&1 | tee "logs/missao-rodada-$marca.log"; then
  exit 0
fi
# Coordenador caiu: os vigias assumem. Cada um termina ao acoplar o seu robô (até 10 min).
echo 'Coordenador encerrado com erro: os vigias trazem os robôs às docas.' >&2
for _ in $(seq 600); do
  vivos=0; for v in "${vigias[@]}"; do kill -0 "$v" 2>/dev/null && vivos=$((vivos + 1)); done
  ((vivos == 0)) && break
  sleep 1
done
grep -h 'vigia' logs/vigia-*-"$marca".log
exit 1
