#!/usr/bin/env bash
# Ensaio completo na simulação do laboratório (15/12), com o código de hoje: painel, rodada esperando o
# pedido, pedido e frases do operador pelo chat do painel durante a rodada, até o FIM.
# Antes: ./scripts/subir.sh --config missao/config/lab-sim.yaml --sem-visao --sem-janela --tempo-real 3 --passo 0.006
#        (o mundo lab.sdf é gerado uma vez: ./scripts/sim.sh python3 /work/sim/mapa_para_mundo.py
#         /work/mapas/lab_final_editado.yaml /work/sim/mundos/lab.sdf)
# Uso, na raiz de Isac: bash docs/registros/2026-12-15-ensaio-simulacao/ensaio.sh
# Saída: a conversa com hora; os registros ficam em logs/ (missao-*.jsonl, painel-conversa-*.jsonl, rodada-*.out).
set -uo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../../.."
config=missao/config/lab-sim.yaml
# --estrategia llm: o lab-sim.yaml usa `corredor`, sem orquestrador nem classificador; o lab.yaml real usa `llm`.
docker ps --format '{{.Names}}' | grep -qx isac-sim || { echo 'Simulação fora do ar (ver o cabeçalho).' >&2; exit 1; }
# O painel escuta em 127.0.0.1 dentro do container (na simulação, a rede é a isac, não a do host): o curl roda lá dentro.
url=http://127.0.0.1:8090
nodentro() { docker exec isac-sim "$@"; }
inicio=$(date +%s)
diga() { printf '[%4ss] %s\n' $(( $(date +%s) - inicio )) "$*"; }
falar() {   # pelo chat do painel, como o operador; mostra o que o painel devolveu
  local r; r=$(nodentro curl -s -m 40 -X POST -H 'Content-Type: application/json' \
    -d "$(python3 -c 'import json,sys; print(json.dumps({"texto": sys.argv[1]}))' "$1")" "$url/comando")
  diga "operador: $1  →  $r"
}

diga 'painel (sem rodada própria, sem câmeras)'
docker exec -d -w /work isac-sim /ros_entrypoint.sh bash -c \
  "python3 painel/painel.py --config $config --robos 'robot1 robot2 robot3' --sem-rodada --sem-cameras > logs/painel-ensaio.log 2>&1"
for _ in $(seq 40); do nodentro curl -fsS -m 1 "$url" >/dev/null 2>&1 && break; sleep 0.5; done

falar 'encontre a garrafa'   # antes do coordenador: tem de ficar "não entregue"

diga 'rodada esperando o pedido (percepção simulada)'
nohup ./scripts/rodada.sh --aguardar --config $config --sem-visao --estrategia llm > logs/ensaio-rodada-$(date +%Y%m%d-%H%M%S).out 2>&1 &
until docker exec isac-sim /ros_entrypoint.sh bash -c 'ros2 topic info /missao/comando 2>/dev/null | grep -q "Subscription count: [1-9]"'; do
  (( $(date +%s) - inicio > 300 )) && { diga 'coordenador não subiu em 300 s'; exit 1; }
  sleep 3
done
diga 'coordenador ouvindo /missao/comando'
sleep 5

falar 'Encontre o urso de pelúcia, a garrafa, a bola de vôlei e o cubo mágico'
sleep 30;  falar 'quanto tempo falta?'                 # regra do código
sleep 20;  falar 'deixa o cubo pra lá'                 # classificador da LLM: remover
sleep 20;  falar 'busque um lêmure'                    # fora do catálogo: recusa
sleep 20;  falar 'robot2, vá para o auditório'         # lugar que não existe: recusa, robô não se mexe
sleep 20;  falar 'robô 1, dá uma passada no fim do corredor'   # LLM: ir a um lugar por apelido
sleep 30;  falar 'pensando melhor, procura o cubo de novo'     # LLM: pedido novo
sleep 20;  falar 'onde está o robot3?'                 # regra do código

diga 'esperando o FIM'
until ! docker exec isac-sim pgrep -f '[m]issao/rodada.sh' >/dev/null 2>&1; do
  (( $(date +%s) - inicio > 4200 )) && { diga 'rodada passou de 70 min'; break; }
  sleep 5
done
diga 'rodada encerrada'
grep -h 'FIM' "$(ls -t logs/rodada-*.out | head -1)" | tail -1
diga 'painel encerrado'
docker exec isac-sim pkill -INT -f '[p]ainel/painel.py' || true
