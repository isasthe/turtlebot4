#!/usr/bin/env bash
set -euo pipefail

# Servidor oficial do llama.cpp em CPU, na versão verificada no notebook.
# Modelo padrão escolhido em 30/11/2026 pelo banco de testes (missao/testar_llm.py):
# Qwen3.5-4B acertou 10/10 pedidos; o Qwen2.5-1.5B anterior, 8/10.
# Outro modelo: ISAC_LLM_MODELO=<repositório Hugging Face>:<quantização>.
# Leitura de imagens (projetor multimodal, +0,7 GB): ISAC_LLM_VISAO=1.
# Os pesos ficam no volume isac-llama-cache e são baixados no primeiro uso.
# --cache-reuse N reaproveita do prompt anterior trechos iguais de N tokens ou mais, mesmo depois da
# primeira diferença (ISAC_LLM_CACHE_REUSE=0 desliga). --cache-ram limita o cache de prompts em RAM (padrão 8 GB): em 01/12 o servidor chegou a
# 6,8 GB e foi morto por falta de memória durante o avaliador.
modelo=${ISAC_LLM_MODELO:-unsloth/Qwen3.5-4B-GGUF:Q4_K_M}
threads=${ISAC_LLM_THREADS:-4}
visao=(--no-mmproj)
if [[ ${ISAC_LLM_VISAO:-0} == 1 ]]; then visao=(); fi

# Na rede isac, a simulação chega ao servidor por http://isac-llm:8080.
docker network inspect isac >/dev/null 2>&1 || docker network create isac >/dev/null
modo=(); if [[ ${ISAC_DESTACADO:-0} == 1 ]]; then modo=(-d); fi
# ISAC_LLM_GPU=1 usa a GPU pelo Vulkan (Radeon do notebook, Intel integrada ou outra placa com Vulkan);
# sem a variável, usa a GPU se houver uma.
# Recomendado com a simulação aberta: na CPU, ler o prompt é o gargalo (~45 tokens/s com 4 threads;
# ~15 s por decisão sem simulação, 40-60 s com ela e as câmeras). Na GPU do notebook, ~5 s.
imagem=ghcr.io/ggml-org/llama.cpp@sha256:d69b6baeb6a14f7a40a87154ab98dd76bf043656321c533121d6bd6e9f515cf3
gpu=()
# Padrão: GPU se houver uma (/dev/dri/renderD*). Em 02/12 o subir.sh subia a LLM na CPU e as decisões
# levaram 33-47 s (mediana) com a simulação aberta; na GPU do notebook, ~13 s. ISAC_LLM_GPU=0 força a CPU.
if [[ -z ${ISAC_LLM_GPU:-} ]]; then
  ISAC_LLM_GPU=0; for no in /dev/dri/renderD*; do [[ -c $no ]] && ISAC_LLM_GPU=1; done
fi
if [[ $ISAC_LLM_GPU == 1 ]]; then
  imagem=ghcr.io/ggml-org/llama.cpp@sha256:d95adef96c407f05bb20532dc88ee1f8398c885aad396743d0cf1e612ed1edd8
  gpu=(--device /dev/dri)
  for no in /dev/dri/card* /dev/dri/renderD*; do
    [[ -c $no ]] && gpu+=(--group-add "$(stat -c %g "$no")")
  done
  camadas=(-ngl 99)
else
  camadas=()
fi
exec docker run --rm "${modo[@]}" --name isac-llm --network isac "${gpu[@]}" \
  -p 127.0.0.1:8080:8080 -e LLAMA_CACHE=/models \
  -v isac-llama-cache:/models \
  "$imagem" \
  -hf "$modelo" --alias isac -c 8192 -np 2 -t "$threads" "${camadas[@]}" "${visao[@]}" \
  --cache-ram 512 --cache-reuse "${ISAC_LLM_CACHE_REUSE:-256}" \
  --host 0.0.0.0 --port 8080
