#!/usr/bin/env bash
set -euo pipefail

# Servidor oficial do llama.cpp em CPU, na versão verificada no notebook.
# Modelo padrão escolhido em 30/11/2026 pelo banco de testes (missao/testar_llm.py):
# Qwen3.5-4B acertou 10/10 pedidos; o Qwen2.5-1.5B anterior, 8/10.
# Outro modelo: ISAC_LLM_MODELO=<repositório Hugging Face>:<quantização>.
# Leitura de imagens (projetor multimodal, +0,7 GB): ISAC_LLM_VISAO=1.
# Os pesos ficam no volume isac-llama-cache e são baixados no primeiro uso.
modelo=${ISAC_LLM_MODELO:-unsloth/Qwen3.5-4B-GGUF:Q4_K_M}
threads=${ISAC_LLM_THREADS:-4}
visao=(--no-mmproj)
if [[ ${ISAC_LLM_VISAO:-0} == 1 ]]; then visao=(); fi

# Na rede isac, a simulação chega ao servidor por http://isac-llm:8080.
docker network inspect isac >/dev/null 2>&1 || docker network create isac >/dev/null
modo=(); if [[ ${ISAC_DESTACADO:-0} == 1 ]]; then modo=(-d); fi
exec docker run --rm "${modo[@]}" --name isac-llm --network isac \
  -p 127.0.0.1:8080:8080 -e LLAMA_CACHE=/models \
  -v isac-llama-cache:/models \
  ghcr.io/ggml-org/llama.cpp@sha256:d69b6baeb6a14f7a40a87154ab98dd76bf043656321c533121d6bd6e9f515cf3 \
  -hf "$modelo" --alias isac -c 4096 -np 2 -t "$threads" "${visao[@]}" \
  --host 0.0.0.0 --port 8080
