#!/usr/bin/env bash
# Rodadas no mundo do laboratório, uma seguida da outra, sem reiniciar o Gazebo (o preparar.sh de cada
# rodada confere os três acoplados e reinicia a pose do AMCL). Se uma rodada não começar (robô fora da
# doca), reinicia a simulação e a repete uma vez; se terminar inválida, reinicia antes da próxima.
# Junto de cada rodada, sim/erro_amcl.py grava o erro do AMCL contra a pose real (dados/*-amcl.csv).
# Uso, no host, da raiz do repositório: bash docs/registros/2026-12-09-gazebo-lab/rodadas.sh 11 22 33
set -uo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../../.."
dir=docs/registros/2026-12-09-gazebo-lab
subir=(./scripts/subir.sh --config missao/config/lab-sim.yaml --sem-visao --sem-llm --lidar-hz 10 --create3-hz 10
       --tempo-real 3 --passo 0.006)
docker ps --format '{{.Names}}' | grep -qx isac-sim || "${subir[@]}"
mkdir -p "$dir/dados"
rodar() {   # rodar <variante> <semente>: 0 se a rodada começou (gerou registro)
  local variante=$1 semente=$2 cfg=missao/config/lab-sim.yaml antes depois
  [[ $variante == 2corr ]] && cfg=missao/config/lab-sim-2corr.yaml
  antes=$(ls -t logs/missao-2*.jsonl | head -1)
  docker exec -d isac-sim /ros_entrypoint.sh python3 /work/sim/erro_amcl.py lab \
    "/work/$dir/dados/$variante-$semente-amcl.csv" robot1 robot2 robot3
  timeout 1500 docker exec isac-sim /ros_entrypoint.sh bash /work/missao/rodada_sim.sh \
    'Encontre a garrafa, o urso, o cubo e a bola' --sem-visao --config "$cfg" --semente "$semente" --sem-llm \
    > "logs/gazebo-lab/lab-$variante-$semente.log" 2>&1
  docker exec isac-sim pkill -f sim/erro_amcl.py
  depois=$(ls -t logs/missao-2*.jsonl | head -1)
  [[ $depois == "$antes" ]] && return 1
  cp "$depois" "$dir/dados/$variante-$semente.jsonl"
  echo "$variante $semente $dir/dados/$variante-$semente.jsonl" >> "$dir/rodadas.txt"
  grep -q '"valido": true' "$depois" || { echo "$variante $semente inválida" >> "$dir/falhas.txt"; ./scripts/descer.sh; "${subir[@]}"; }
}
for semente in "$@"; do
  for variante in 3corr 2corr; do
    rodar "$variante" "$semente" && continue
    echo "$variante $semente não começou; reiniciando e repetindo" | tee -a "$dir/falhas.txt"
    ./scripts/descer.sh; "${subir[@]}"
    rodar "$variante" "$semente" || echo "$variante $semente não começou de novo" >> "$dir/falhas.txt"
  done
done
python3 "$dir/analisar.py" "$dir/rodadas.txt"
