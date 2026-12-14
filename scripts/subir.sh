#!/usr/bin/env bash
# Sobe a frota simulada em segundo plano e espera os três robôs prontos. Com --lab, prepara o laboratório real.
# Uso: ./scripts/subir.sh [--config missao/config/lab-sim.yaml] [--tempo-real 2] [--lidar-hz 10] [--create3-hz 10] [--sem-visao] [--camera-hz 10] [--sem-janela] [--passo 0.006] [--sem-llm]
#   --lidar-hz N  taxa do lidar simulado (oficial 62 Hz; o RPLIDAR A1 real gira a 5,5-10 Hz)
#   --create3-hz N  taxa dos sensores de desnível e infravermelho da base (oficial 62 Hz)
#   --config F    YAML da missão (padrão missao/config/maze.yaml): dele saem as docas, o mapa e o mundo
#                 (simulacao.mundo). Mundo que não é oficial (lab) roda sempre sem a janela do Gazebo
#   --tempo-real F  fator de tempo real máximo (padrão 1); acima de 1 corre mais rápido se o PC aguentar
#   --sem-janela  Gazebo só com o servidor (mais rápido; o RViz continua)
#   --passo S     passo da física em segundos (o maze usa 0.003)
#   --sem-llm     não sobe o servidor da LLM
#   --sem-visao   desliga as câmeras RGB-D dos robôs (por padrão ficam ligadas, com as imagens no RViz);
#                 a rodada então precisa de ./scripts/rodada.sh --sem-visao (percepção simulada)
#   --camera-hz N taxa das câmeras (oficial 30 Hz)
# Depois: ./scripts/rodada.sh 'pedido'  ·  ./scripts/estado.sh  ·  ./scripts/descer.sh
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
# Laboratório: ./scripts/subir.sh --lab robot1 robot2 robot3 [--visao pc|robo] ... prepara o ambiente real
# (container, LLM, Nav2, visão e conferência), idempotente. Opções em scripts/ambiente_lab.sh.
if [[ ${1:-} == --lab ]]; then shift; exec ./scripts/ambiente_lab.sh "$@"; fi

config=missao/config/maze.yaml tempo_real=1.0 gui=true passo='' llm=1 lidar='' create3='' cameras=true camera_hz='' rviz_config=/work/sim/frota-visao.rviz
while (($#)); do
  case $1 in
    --config) config=${2:?Informe o YAML da missão}; shift ;;
    --tempo-real) tempo_real=${2:?Informe o fator}; shift ;;
    --sem-janela) gui=false ;;
    --passo) passo=${2:?Informe o passo em segundos}; shift ;;
    --sem-llm) llm=0 ;;
    --lidar-hz) lidar=${2:?Informe a taxa em Hz}; shift ;;
    --create3-hz) create3=${2:?Informe a taxa em Hz}; shift ;;
    --sem-visao) cameras=false; rviz_config=/work/sim/frota.rviz ;;
    --visao) ;;                                   # padrão; mantida por compatibilidade
    --camera-hz) camera_hz=${2:?Informe a taxa em Hz}; shift ;;
    *) echo "Opção desconhecida: $1" >&2; exit 1 ;;
  esac
  shift
done

if docker ps --format '{{.Names}}' | grep -qx isac-sim; then
  echo 'A simulação já está no ar. Use ./scripts/descer.sh antes de subir de novo.' >&2
  exit 1
fi
if ((llm)) && ! docker ps --format '{{.Names}}' | grep -qx isac-llm; then
  echo '[1/3] LLM local...'
  ISAC_DESTACADO=1 ./scripts/llm.sh >/dev/null
fi

# Docas: lidas do YAML da missão (linhas "- {nome: robotN, doca: [x, y, yaw]}"), para o
# Gazebo e o coordenador não divergirem. Para ensaiar outro arranjo, mude só o YAML.
mundo=$(sed -nE 's/^ *mundo: *([A-Za-z0-9_]+).*/\1/p' "$config" | head -1); mundo=${mundo:-maze}
mapa=''
if [[ $mundo != maze ]]; then
  # O launch oficial com janela fixa o caminho dos mundos e não acha os gerados (sim/mundos).
  gui=false
  rel=$(sed -nE 's/^mapa: *([^ #]+).*/\1/p' "$config")
  mapa="map:=/work/$(realpath --relative-to=. "$(dirname "$config")/$rel")"
  [[ -f sim/mundos/$mundo.sdf ]] || { echo "Gere o mundo: ./scripts/sim.sh python3 /work/sim/mapa_para_mundo.py /work/${mapa#map:=/work/} /work/sim/mundos/$mundo.sdf" >&2; exit 1; }
fi
docas=''
for n in 1 2 3; do
  linha=$(grep -E "nome: robot$n, doca: \[" "$config") || { echo "robot$n sem doca em $config" >&2; exit 1; }
  read -r x y yaw < <(sed -E 's/.*doca: \[ *([-0-9.]+) *, *([-0-9.]+) *, *([-0-9.]+).*/\1 \2 \3/' <<<"$linha")
  docas+=" x$n:=$x y$n:=$y yaw$n:=$(LC_ALL=C awk -v g="$yaw" 'BEGIN {printf "%.4f", g * 3.14159265 / 180}')"   # YAML em graus
done

marca=$(date +%Y%m%d-%H%M%S)
log=logs/sim-$marca.log
echo "[2/3] Gazebo e frota (mundo $mundo, tempo real até ${tempo_real}x, janela do Gazebo: $gui${passo:+, passo $passo s}${lidar:+, lidar $lidar Hz}${create3:+, Create 3 $create3 Hz}, câmeras: $cameras${camera_hz:+ a $camera_hz Hz}). Log: $log"
ISAC_LIDAR_HZ=$lidar ISAC_CREATE3_HZ=$create3 ISAC_CAMERA_HZ=$camera_hz ISAC_DESTACADO=1 ./scripts/sim.sh bash -c "ros2 launch /work/sim/sim.launch.py world:=$mundo $mapa robos:=3 tempo_real:=$tempo_real \
  model:=lite cameras:=$cameras rviz_config:=$rviz_config $docas gazebo_gui:=$gui \
  ${passo:+passo_fisica:=$passo} > /work/$log 2>&1" >/dev/null

echo '[3/3] Esperando os três robôs (AMCL e rodas ativos)...'
pronto() { docker exec isac-sim /ros_entrypoint.sh python3 /work/sim/esperar_robo.py "$1" 2>/dev/null; }
for robo in robot1 robot2 robot3; do
  if pronto "$robo"; then continue; fi
  # Falha conhecida: o gerenciador de localização desiste ('Aborting bringup') quando
  # o map_server demora. Ativa os nós que faltaram, como na recuperação documentada.
  echo "$robo sem localização ativa; ativando os nós que faltaram..."
  if docker exec isac-sim /ros_entrypoint.sh python3 /work/sim/retomar_nav2.py "$robo" localizacao \
      && pronto "$robo"; then
    continue
  fi
  echo "FALHA: $robo não ficou pronto. Veja $log (procure 'Aborting bringup')." >&2
  exit 1
done
if ((llm)); then
  for _ in $(seq 120); do curl -fsS -m 2 http://127.0.0.1:8080/health >/dev/null 2>&1 && break; sleep 2; done
  curl -fsS -m 2 http://127.0.0.1:8080/health >/dev/null 2>&1 && echo 'LLM no ar.' || echo 'LLM ainda carregando; ./scripts/estado.sh mostra quando ficar pronta.'
fi
echo "PRONTO. Próximo passo: ./scripts/rodada.sh 'Encontre o hidrante vermelho, a caixa de papelão marrom, o extintor vermelho e o cone de sinalização'"
