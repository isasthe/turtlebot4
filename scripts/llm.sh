#!/usr/bin/env bash
set -euo pipefail

# Servidor oficial do llama.cpp em CPU, na versão verificada no notebook.
# Escolha o modelo com ISAC_LLM_MODELO=<repositório Hugging Face>:<quantização>.
# Os pesos ficam no volume isac-llama-cache. Compare modelos com missao/testar_llm.py.
modelo=${ISAC_LLM_MODELO:-Qwen/Qwen2.5-1.5B-Instruct-GGUF:Q4_K_M}
threads=${ISAC_LLM_THREADS:-4}

exec docker run --rm --name isac-llm \
  -p 127.0.0.1:8080:8080 -e LLAMA_CACHE=/models \
  -v isac-llama-cache:/models \
  ghcr.io/ggml-org/llama.cpp@sha256:d69b6baeb6a14f7a40a87154ab98dd76bf043656321c533121d6bd6e9f515cf3 \
  -hf "$modelo" --alias isac -c 4096 -t "$threads" \
  --host 0.0.0.0 --port 8080
