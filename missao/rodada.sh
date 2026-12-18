#!/usr/bin/env bash
# Rodada completa: prepara a frota, liga a percepção, sobe um vigia por robô, roda o coordenador e
# encerra tudo no fim. Serve para a simulação (container isac-sim) e para o laboratório (isac-lab).
# Do host, ./scripts/rodada.sh escolhe o container que estiver no ar e chama este arquivo.
#
# Simulação, com a frota já aberta (./scripts/subir.sh):
#   bash missao/rodada.sh 'Encontre o hidrante vermelho, a caixa de papelão marrom, o extintor vermelho e o cone de sinalização'
#   bash missao/rodada.sh --aguardar      (espera o pedido por ./scripts/falar.sh)
#   Por padrão as observações vêm da câmera dos robôs, com o detector de percepcao.detector do YAML
#   (no maze.yaml, yoloe_hsv sobre os objetos do Fuel). Para testar cada peça separada:
#   bash missao/rodada.sh '…' --detector hsv        só cor, nas primitivas (maze-primitivas.yaml)
#   bash missao/rodada.sh '…' --detector yoloe      só a classe, sem conferir a cor
#   bash missao/rodada.sh '…' --detector yoloe_hsv  classe e cor na máscara (padrão)
#   bash missao/rodada.sh '…' --sem-visao (percepção simulada, com a posição real dos alvos)
#   Os alvos são sorteados a cada rodada (semente no log); --semente N repete um sorteio e
#   --alvos-fixos usa as posições de simulacao.alvos.
#
# Laboratório (docs/laboratorio/rodada-no-laboratorio.md), com os robôs acoplados, AMCL e Nav2 no ar:
#   bash missao/rodada.sh 'Encontre a garrafa vermelha, a bola de vôlei, o cubo mágico e o urso'
#   --visao robo (padrão): a visão roda nos robôs (visao/no_camera.py em cada um); aqui só se confere que todos publicam.
#   --visao pc: o PC roda o YOLO sobre a prévia da câmera de fábrica (visao/no_pc.py, ADR-001); nada roda nos robôs.
#     O padrão muda para pc só depois da medida M1 (specs/correcao-pos-apresentacao, VP5). ISAC_VISAO=pc também vale.
#   --sem-visao: ensaio sem câmera, com os objetos de simulacao.alvos sorteados no mapa e "vistos"
#   pela posição do AMCL; serve para testar navegação, porta, docas e tempos.
#   --robos 'robot2': rodada com parte da frota (sem um 2º robô, nenhum objeto é confirmado).
#
# Opções do coordenador vêm depois do pedido, por exemplo: --estrategia proxima --limite 240 --sem-llm
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
lab=${ISAC_LAB:-0}
((lab)) || : "${IGN_PARTITION:?Execute no container da simulação (./scripts/sim.sh) ou do laboratório (./scripts/lab.sh)}"
visao=1; onde=${ISAC_VISAO:-robo}; semente=$((RANDOM % 1000)); detector=''; config_arg=''; resto=()
while (($#)); do
  case $1 in
    --visao) visao=1; [[ ${2:-} == pc || ${2:-} == robo ]] && { onde=$2; shift; } ;;   # padrão; pc|robo no laboratório
    --sem-visao) visao=0 ;;
    --detector) detector=${2:?Informe hsv, yoloe ou yoloe_hsv}; shift ;;
    --semente) semente=${2:?Informe a semente}; shift ;;       # mesmas posições dos alvos
    --alvos-fixos) semente='' ;;                               # posições de simulacao.alvos
    --config) config_arg=${2:?Informe o YAML da missão}; shift ;; # ex.: missao/config/lab-sim.yaml
    --robos) export ISAC_ROBOS=${2:?Informe os robôs, ex.: --robos 'robot1 robot2'}; shift ;;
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
((lab)) && padrao=missao/config/lab.yaml
config=${config_arg:-${ISAC_MISSAO_CONFIG:-$padrao}}
# Na simulação todos seguem o relógio do Gazebo; no laboratório, o relógio comum.
relogio=(); ((lab)) || relogio=(--ros-args -p use_sim_time:=true)
export PYTHONDONTWRITEBYTECODE=1
marca=$(date +%Y%m%d-%H%M%S)
mkdir -p logs
sorteio=(--registro "logs/alvos-$marca.json"); [[ -n $semente ]] && sorteio+=(--sortear "$semente")

if ! curl -fsS -m 3 "${ISAC_LLM_URL:-http://127.0.0.1:8080}/health" >/dev/null 2>&1 && [[ " $* " != *' --sem-llm '* ]]; then
  echo 'LLM local fora do ar: rode ./scripts/llm.sh no host ou use --sem-llm.' >&2
  exit 1
fi
robos=$(python3 -c "import sys; sys.path.insert(0, '.'); from missao.config import carregar_config; print(' '.join(r.nome for r in carregar_config('$config', aceitar_provisorio=True).robos))")

ativos=$(mktemp); ISAC_ROBOS_ATIVOS=$ativos bash missao/preparar.sh "$config"
novos=$(<"$ativos"); rm -f "$ativos"
if [[ -n $novos && $novos != "$robos" ]]; then   # robô sem Nav2 ficou fora (preparar.sh, 18/12)
  echo "AVISO: a rodada segue só com: $novos" >&2
  export ISAC_ROBOS=$novos; robos=$novos
fi
percepcao=''
if ((visao && lab)) && [[ $onde == pc ]]; then
  # Visão no PC: um processo para todos os robôs. Se um no_camera.py ainda roda num robô, as observações sairiam
  # em dobro: avisa e para (o robô religado volta ao driver de fábrica e não roda nada nosso).
  publicam=$(timeout 15 ros2 topic info /missao/observacao 2>/dev/null | sed -n 's/^Publisher count: //p' || true)
  if ((${publicam:-0} > 0)); then
    echo "Há ${publicam} publicador(es) em /missao/observacao (no_camera.py nos robôs?). Com --visao pc, pare-os" >&2
    echo 'antes (religar o robô basta) ou use --visao robo.' >&2
    exit 1
  fi
  source scripts/robos.sh
  hor=''; for robo in $robos; do [[ -n ${horizontes[$robo]:-} ]] && hor+="$robo=${horizontes[$robo]} "; done
  prof=''; for robo in $robos; do [[ -n ${profundidades[$robo]:-} ]] && prof+="$robo=${profundidades[$robo]} "; done
  # Parâmetro vazio (-p horizontes:=) derruba o rclpy na partida (14/12, robot1 sem horizonte próprio).
  # Um quadro por segundo e robô em logs/quadros-<marca>/ (17/12: ver o que o verificador via no ponto).
  args=(-p robos:="$robos" -p quadros:="logs/quadros-$marca"); [[ -n $hor ]] && args+=(-p horizontes:="${hor% }")
  [[ -n $prof ]] && args+=(-p profundidades:="${prof% }")
  ROS_SUPER_CLIENT=False python3 visao/no_pc.py --ros-args "${args[@]}" > "logs/visao-pc-$marca.log" 2>&1 &
  percepcao=$!
  # Espera o "visão no PC pronta" (YOLO carregado). Na doca o power_saver desliga a câmera: quadro não se espera
  # aqui (antes eram 20 s por robô, um depois do outro); o log avisa robô sem quadro depois de sair.
  for _ in $(seq 40); do
    grep -q 'visão no PC pronta' "logs/visao-pc-$marca.log" 2>/dev/null && break
    kill -0 "$percepcao" 2>/dev/null || { echo "A visão no PC parou na partida:" >&2; tail -3 "logs/visao-pc-$marca.log" >&2; exit 1; }
    sleep 1
  done
  grep -q 'visão no PC pronta' "logs/visao-pc-$marca.log" || { echo "Visão no PC sem resposta em 40 s (logs/visao-pc-$marca.log)." >&2; exit 1; }
  echo "Visão no PC pronta para $robos (log: logs/visao-pc-$marca.log)." 
elif ((visao && lab)); then
  # Cada robô roda o próprio visao/no_camera.py e publica em /missao/observacao: sem isso a rodada não vê nada.
  publicam=$(timeout 15 ros2 topic info /missao/observacao 2>/dev/null | sed -n 's/^Publisher count: //p' || true)
  if ((${publicam:-0} < $(wc -w <<<"$robos"))); then
    echo "Só ${publicam:-0} publicador(es) em /missao/observacao para os robôs $robos." >&2
    echo 'Suba o visao/no_camera.py em cada robô (comando no fim do ./scripts/implantar_visao.sh) ou use --sem-visao.' >&2
    exit 1
  fi
  # O nó pode existir com a câmera muda (10/12: o robot1 rodou duas rodadas cego, o modelo não carregou
  # e o no_camera.py nunca recebeu um quadro). Ele publica visao/deteccoes a cada quadro, até vazio.
  for robo in $robos; do
    if ! timeout 25 ros2 topic echo "/$robo/visao/deteccoes" std_msgs/msg/String --once --spin-time 10 >/dev/null 2>&1; then
      echo "Câmera do $robo sem quadros em /$robo/visao/deteccoes. Rode de novo ./scripts/implantar_visao.sh $robo ep30." >&2
      exit 1
    fi
    echo "$robo: câmera entregando quadros."
  done
elif ((visao)); then
  topicos=$(timeout 15 ros2 topic list 2>/dev/null || true)     # sem pipe: grep -q + pipefail dá falso erro
  if ! grep -q '/oakd/rgb/preview/image_raw' <<<"$topicos"; then
    echo 'Sem imagens das câmeras: suba a simulação sem --sem-visao (ou rode com --sem-visao).' >&2
    exit 1
  fi
  python3 missao/percepcao_simulada.py "$config" --gazebo --so-alvos "${sorteio[@]}"   # só cria os objetos no Gazebo
  python3 missao/percepcao_camera.py "$config" ${detector:+--detector "$detector"} "${relogio[@]}" \
    > "logs/missao-percepcao-$marca.log" 2>&1 &
  percepcao=$!
else
  gazebo=(); ((lab)) || gazebo=(--gazebo)
  python3 missao/percepcao_simulada.py "$config" "${gazebo[@]}" "${sorteio[@]}" "${relogio[@]}" \
    > "logs/missao-percepcao-$marca.log" 2>&1 &
  percepcao=$!
fi
# Um vigia por robô: se o coordenador cair, cada um traz o seu robô à doca (missao/vigia.py).
vigias=()
for robo in $robos; do
  # Relógio comum, não o simulado: o vigia só mede silêncio, e assinar o /clock custava ~0,2 núcleo cada.
  python3 missao/vigia.py "$config" "$robo" > "logs/vigia-$robo-$marca.log" 2>&1 &
  vigias+=($!)
done
trap 'kill $percepcao "${vigias[@]}" 2>/dev/null || true' EXIT
sleep 3
[[ -n $percepcao && -f logs/missao-percepcao-$marca.log ]] && { grep -E 'Gazebo:|Registro:|sorteados' "logs/missao-percepcao-$marca.log" || true; }

set -o pipefail
camera=(); ((visao && lab)) && camera=(--esperar-camera)   # câmera real: 1º ponto só depois do 1º quadro (18/12)
if python3 missao/coordenador.py "$config" "${inicial[@]}" "${camera[@]}" "$@" "${relogio[@]}" \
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
