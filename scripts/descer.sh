#!/usr/bin/env bash
# Encerra a simulação. Com --tudo, encerra também o servidor da LLM.
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
docker stop -t 20 isac-sim >/dev/null 2>&1 && echo 'simulação encerrada' || echo 'simulação já estava parada'
if [[ ${1:-} == --tudo ]]; then
  docker stop isac-llm >/dev/null 2>&1 && echo 'LLM encerrada' || echo 'LLM já estava parada'
fi
