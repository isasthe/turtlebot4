# 14/12/2026: comandos do operador, código-primeiro × LLM-primeiro, em três modelos

Passo 2b da [spec pós-apresentação](../../../specs/correcao-pos-apresentacao/DESIGN.md) e teste pedido pelo usuário no [ADR-002](../../decisoes/ADR-002-comandos-codigo-antes-da-llm.md): ver se a LLM sozinha (com o código só verificando, como 2ª opção) serve para os comandos ao vivo.

## Como foi medido

- Banco: [`missao/config/banco-comandos.yaml`](../../../missao/config/banco-comandos.yaml), 36 frases com gabarito, catálogo e lugares do laboratório. Inclui as 3 frases do Victor de 11/12.
- Comando: `PYTHONPATH=. python3 missao/testar_llm.py --comandos --repeticoes 3 --saida logs/comandos-<modelo>.json`, com cada modelo no `scripts/llm.sh` (`ISAC_LLM_MODELO=…`, imagem Vulkan do llama.cpp `sha256:d95adef96c40`, GPU integrada do PC, cache de prompt quente).
- Código: commit `3afe6bf` mais as mudanças do passo 2b (`ordem.classificar`, `llm.classificar_comando`, `testar_llm.py --comandos`), sem commit no momento da medida.
- Modos:
  - **código-primeiro:** regras do `ordem.py`; o que elas não entendem vai à LLM.
  - **LLM-primeiro:** a LLM classifica tudo, com `json_schema`. O código verifica: objeto sem apoio no texto sai, e "todos os robôs" vira `[]`. Ele entra como 2ª opção quando a LLM falha.
- Acerto: todos os campos que valem para a intenção esperada. Os resultados por caso estão em `logs/comandos-*.json`.

## Resultado

| Modelo | Código-primeiro | Mediana | LLM-primeiro | Mediana | p90 |
|---|---|---|---|---|---|
| Qwen3.5-4B Q4_K_M (atual) | 96/108 (88,9 %) | 0 s | 87/108 (80,6 %) | 2,21 s | 2,89 s |
| Qwen3.5-2B Q4_K_M | 96/108 (88,9 %) | 0 s | 84/108 (77,8 %) | 0,97 s | 1,32 s |
| Qwen2.5-1.5B Q4_K_M | 90/108 (83,3 %) | 0 s | 63/108 (58,3 %) | 0,83 s | 1,19 s |

No código-primeiro, a mediana é 0 s porque 27 das 36 frases nem chegam à LLM. A LLM só recebe as 9 que as regras não entendem, e acerta 21 de 30 dessas chamadas com o 2B ou o 4B.

**Decisão (LL13 e LL11):**
- O **código-primeiro continua o padrão.** Nenhum modelo chega a 95 % no LLM-primeiro, e o melhor fica em 80,6 %.
- O **modelo padrão continua o Qwen3.5-4B.** Nenhum chega a 95 % em nenhum modo. No código-primeiro, o 2B empata com o 4B (88,9 %). Uma troca para o 2B dependeria de medir também o orquestrador, que usa a mesma LLM e não entrou aqui.

## O que a LLM erra (LLM-primeiro, 4B)

- "Só X": "esqueça o urso e encontre só a garrafa" e "encontre só a bola" viram adicionar ou deixam o `manter` vazio.
- "Voltem para as docas" vira `ir`; "robot2, volta pra base" vira `parar`; "segura aí, robot3" vira `outro`.
- "robot1, cancele a ordem" sai sem o robô.
- No 2B, trocar põe os dois objetos em `objetos`.

## O que o código erra (as falhas do código-primeiro)

- "leve o robot1 e o robot2 para o meio do corredor": "meio do corredor" não é apelido do `corredor_meio`.
- "segura aí, robot3", "robot2, volta pra base" e "vão atrás do gato…" ficam sem regra, e a LLM também erra.

Corrigir essas regras **com este banco** seria ajustar ao próprio teste. Para medir de forma justa, falta um 2º banco escrito pelo trio sem ver as regras.

## Lições

- **O tempo da LLM estava na saída, não no prompt.** Com os 7 campos obrigatórios, o 2B gerava 77 tokens por comando (~5 s a 16 tokens/s). Com só `intencao` obrigatória e o pedido para omitir o resto, ficou em ~1 s. Vale para o orquestrador: o esquema dele tem a mesma forma.
- **Rede:** neste dia o PC estava em 192.168.7.16/24 e os robôs em 192.168.68.x. Nenhum robô respondia ao ping, e a visão no PC ficou sem teste com robô.


## 2B no lugar do 4B: orquestrador e carga da visão (LL14, 14/12, 16:56–17:25)

A pergunta: com o YOLO rodando no PC (ADR-001), a LLM divide a CPU. O Qwen3.5-2B poderia substituir o 4B? Critério no `DEFINE.md` (LL14). Mesmo commit (`a8eea15` + o trabalho do passo 3, sem mudança em `missao/`), llama.cpp Vulkan (`sha256:d95adef96c40`), um modelo por vez, sem simulação ao mesmo tempo. Roteiro, por modelo:

```bash
ISAC_LLM_MODELO=unsloth/Qwen3.5-2B-GGUF:Q4_K_M ISAC_DESTACADO=1 ./scripts/llm.sh
python3 missao/testar_llm.py missao/config/lab.yaml --saida logs/llm/pedidos-2b.json
# no isac-tb4:humble, com --network host:
python3 missao/avaliar.py missao/config/lab.yaml --cenarios 8 --estrategias plano llm --atraso-llm 12 --semente 1 --json logs/llm/avaliar-2b.json
# carga: YOLO fase1_ep30, imagem de 250 px, imgsz 640, a 15 quadros/s (3 robôs × 5 Hz, como o no_pc.py), em outro container
python3 missao/testar_llm.py missao/config/banco-comandos.yaml --comandos --modos llm-primeiro --repeticoes 1
python3 missao/medir_llm.py resumo logs/llm/avaliar-4b.json logs/llm/avaliar-2b.json
```

| Medida | 4B | 2B | LL14 |
| --- | --- | --- | --- |
| Avaliador, 8 cenários: objetos concluídos | 4,00 | 4,00 | ✅ (c) |
| Cobertura | 82 % | 63 % | — |
| Ações recusadas por decisão | 0,8 | **3,4** | ❌ (c): limite 0,9 |
| Decisão do orquestrador, mediana / p90 | 7,8 s / 12,8 s | 4,1 s / 6,5 s | ✅ (c) |
| Comandos no código-primeiro (medida anterior) | 88,9 % | 88,9 % | ✅ (b) |
| Com carga: YOLO | 15,0 quadros/s | 15,0 quadros/s | ✅ (d) |
| Com carga: comandos LLM-primeiro, acerto / mediana | 80,6 % / 2,81 s (sem carga 2,21 s) | 77,8 % / 1,26 s (sem carga 0,97 s) | — |
| Com carga: áreas da missão | 14,2 s (sem carga 12,5 s) | 7,9 s (sem carga 6,8 s) | — |

**Decisão: fica o 4B** (LL14 reprovado no item c). O 2B conclui os mesmos objetos, mas pede ações que o código recusa 4× mais (3,4 por decisão) e cobre menos o mapa (63 %). A carga da visão não muda a escolha: o YOLO mantém os 15 quadros/s com qualquer um dos dois, e a LLM fica 13 a 27 % mais lenta.

**Erro do roteiro:** os pedidos iniciais (`testar_llm.py`) rodaram com o `lab.yaml`, mas os pedidos do teste citam objetos do catálogo do maze (mochila, cone, caneca). Os dois modelos ficaram em 3/10, e esse número não mede o modelo: a LLM descartou certo o que não está no catálogo. O item (a) do LL14 vale com o `maze.yaml` (o 4B fez 10/10 antes). Não refiz: com o (c) reprovado, o resultado não muda a decisão.

**Próximo ajuste, se a CPU apertar com os robôs:** o esquema do orquestrador tem a mesma forma do esquema de comandos antes do corte (muitos campos obrigatórios). Lá, deixar só `intencao` obrigatória levou o 2B de ~5 s a ~1 s. Com o 4B, o mesmo corte deve encurtar a decisão. As recusas do 2B ficariam para medir de novo.
