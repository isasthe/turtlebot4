#!/usr/bin/env bash
set -euo pipefail

# Official CPU server, with the image version verified in the notebook.
exec docker run --rm --name isac-llm \
  -p 127.0.0.1:8080:8080 -e LLAMA_CACHE=/models \
  -v isac-llama-cache:/models \
  ghcr.io/ggml-org/llama.cpp@sha256:d69b6baeb6a14f7a40a87154ab98dd76bf043656321c533121d6bd6e9f515cf3 \
  -hf Qwen/Qwen2.5-1.5B-Instruct-GGUF:Q4_K_M --alias isac -c 2048 -t 4 \
  --host 0.0.0.0 --port 8080
