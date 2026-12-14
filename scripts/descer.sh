#!/usr/bin/env bash
# Encerra, do menor para o maior:
#   ./scripts/descer.sh --rodada   só a rodada (coordenador, vigias, visão no PC), na simulação ou no laboratório,
#                                  em até ~10 s (CM8). Os robôs param onde estão: peça antes "voltem para as docas".
#   ./scripts/descer.sh --lab      a rodada, o painel e o container do laboratório (Nav2)
#   ./scripts/descer.sh            a simulação (como antes)
#   ./scripts/descer.sh --tudo     simulação, laboratório e a LLM
# [x] nos padrões: o pkill não casa com a própria linha de comando (o pkill -f literal se matava).
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."

parar_rodada() {
  local c
  for c in $(docker ps --format '{{.Names}}' | grep -x -e isac-lab -e isac-sim); do
    docker exec "$c" pgrep -f '[m]issao/rodada.sh' >/dev/null 2>&1 || continue
    # O coordenador trata o SIGINT: cancela as metas e grava `interrompido` no .jsonl.
    docker exec "$c" pkill -INT -f '[c]oordenador.py' >/dev/null 2>&1
    for _ in $(seq 8); do docker exec "$c" pgrep -f '[c]oordenador.py' >/dev/null 2>&1 || break; sleep 1; done
    # Sem isso o rodada.sh espera os vigias trazerem os robôs à doca, até 10 min (11/12).
    docker exec "$c" pkill -INT -f '[v]igia.py' >/dev/null 2>&1
    sleep 1
    docker exec "$c" pkill -TERM -f '[c]oordenador.py|[v]igia.py|[n]o_pc.py|[p]ercepcao_(camera|simulada).py' >/dev/null 2>&1
    if docker exec "$c" pgrep -f '[c]oordenador.py|[v]igia.py' >/dev/null 2>&1; then
      echo "Rodada no $c: ainda há coordenador ou vigia (docker exec $c pgrep -af 'coordenador|vigia')." >&2
    else
      echo "Rodada no $c encerrada."
    fi
  done
}

case ${1:-} in
  --rodada) parar_rodada ;;
  --lab|--tudo)
    parar_rodada
    docker exec isac-lab pkill -INT -f '[p]ainel/painel.py' >/dev/null 2>&1 && sleep 3
    docker stop -t 20 isac-lab >/dev/null 2>&1 && echo 'laboratório (Nav2) encerrado' || echo 'laboratório já estava parado'
    if [[ $1 == --tudo ]]; then
      docker stop -t 20 isac-sim >/dev/null 2>&1 && echo 'simulação encerrada' || echo 'simulação já estava parada'
      docker stop isac-llm >/dev/null 2>&1 && echo 'LLM encerrada' || echo 'LLM já estava parada'
    fi ;;
  '') docker stop -t 20 isac-sim >/dev/null 2>&1 && echo 'simulação encerrada' || echo 'simulação já estava parada' ;;
  *) echo 'Uso: ./scripts/descer.sh [--rodada|--lab|--tudo]' >&2; exit 2 ;;
esac
