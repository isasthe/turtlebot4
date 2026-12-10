# Latência da LLM no PC do laboratório (10/12/2026, branch `teste_latencia_llms`)

**Resumo:** a decisão da LLM caiu de **8,0 s para 5,0 s** (mediana) e de **13,2 s para 8,5 s** (p90), com a mesma qualidade: pedidos 10/10, 4,00 objetos por cenário, cobertura de 90%. A 1ª decisão da missão, com o cache frio, caiu de **8,4 s para 3,6 s**. Com um robô só, as ações recusadas caíram de **6,7 para 0** por cenário, e a decisão mais lenta, de 13,2 s para 6,1 s. O modelo continua o mesmo: Qwen3.5-4B Q4_K_M.

A descoberta que mudou o plano: **no PC do laboratório o que custa é gerar, não ler.** O [documento de sugestões de 05/12](../../roberto_sugestoes.md) partia de medições no notebook, onde a leitura do prompt era o gargalo. Aqui a leitura é rápida (259 tokens/s) e a geração é lenta (~10,5 tokens/s, igual na GPU e na CPU, limitada pela memória). Por isso o maior ganho veio de a LLM escrever menos, e duas sugestões do documento não serviram.

## Por que

Nos ensaios de 10/12 com o `robot2`, a 1ª decisão da LLM levou 25 s e as outras de 8 a 22 s. A LLM também pediu 9 vezes que o próprio `robot2` confirmasse a bola que ele tinha achado, o que a regra proíbe; numa dessas decisões gerou 6 ações inúteis e levou 22 s. As pendências E4 (latência no PC do laboratório) e E5 (baixar a latência) estavam abertas.

## Ambiente

| Item | Valor |
| --- | --- |
| PC | ASUS NUC 14 Pro (`NUC14RVK-B`), Intel Core Ultra 7 155H, 15 GiB, GPU Intel Arc integrada |
| LLM | `scripts/llm.sh`: `llama-server`, imagem Vulkan `ghcr.io/ggml-org/llama.cpp@sha256:d95adef9…`, `-ngl 99`, `-np 2`, `-c 8192`. Conferido: `Vulkan0: Intel(R) Graphics (MTL)` |
| Modelo | `unsloth/Qwen3.5-4B-GGUF:Q4_K_M`, temperatura 0, sem raciocínio (`enable_thinking: false`), saída presa por JSON schema |
| Código | branch `teste_latencia_llms`, a partir da `main` em `c7b9889` |

## Como foi medido

Sem robô, no PC do laboratório. Cada técnica foi comparada com a medição anterior.

```bash
ISAC_DESTACADO=1 ./scripts/llm.sh
# Qualidade da interpretação: 10 pedidos com resposta conhecida (o catálogo dos casos é o do maze-primitivas.yaml)
python3 missao/testar_llm.py missao/config/maze-primitivas.yaml --saida logs/llm/llm-<nome>-pedidos.json
# Orquestração: 4 cenários sorteados, 3 robôs, com pista no pedido; mesmos cenários em todas as medições (semente 1)
python3 missao/avaliar.py missao/config/lab-sim.yaml --cenarios 4 --estrategias llm --pista --json logs/llm/llm-<nome>-avaliar.json
# Um robô só, como no ensaio 2
ISAC_ROBOS=robot2 python3 missao/avaliar.py missao/config/lab-docas.yaml --cenarios 3 --alvos 2 --estrategias llm --limite 300 --json logs/llm/llm-um-<nome>-avaliar.json
# Resumo: mediana e p90 de cada decisão, tokens relidos, objetos, cobertura, recusas
python3 missao/medir_llm.py resumo logs/llm/llm-*-avaliar.json
```

Os comandos Python rodam no container `isac-tb4:humble` com `--network host`, para alcançar a LLM em `127.0.0.1:8080`. Os arquivos ficam em `logs/llm/`, fora do Git. Em cada decisão, o `llama-server` informa quantos tokens do prompt releu (`prompt_n`, o que o cache não aproveitou), quanto tempo levou lendo (`prompt_ms`), quantos tokens gerou e em quanto tempo. Isso separa as duas partes do custo.

**Passa se:** pedidos 10/10; objetos e cobertura iguais ou maiores; recusas iguais ou menores; tempo menor. Uma técnica que piorasse a qualidade era revertida.

## O que foi feito, commit por commit

| Commit | O que muda | Por quê | Medido | Situação |
| --- | --- | --- | --- | --- |
| `6ef05c3` | **Instrumentação.** `missao/medir_llm.py` conta os tokens de cada parte do prompt (`/tokenize`) e resume o avaliador. Cada `decisao_llm` do registro passa a ter `prompt_n`, `prompt_ms`, `gerados` e `geracao_ms` | Sem separar leitura de geração não dava para saber qual técnica atacar | Prompt no início da missão: SISTEMA 800 tokens, MISSAO 295, ESTADO ~360 (~460 no meio da missão) | Mantido |
| `1d2d6f0` | **Aquecimento.** Antes de marcar o início da missão, uma chamada lê o prompt fixo (SISTEMA e MISSAO) e gera 1 token, para ele ficar no cache. Evento `llm_aquecida` | No laboratório, a 1ª decisão leu ~1 100 tokens a frio e levou 25 s | 1ª decisão a frio: **8,4 s → 3,6 s** (967 tokens lidos no aquecimento, 6,5 s, fora do prazo) | Mantido. Risco zero: não muda o que a LLM vê |
| `26a3258` | **Saída compacta.** O prompt pede JSON sem espaços nem quebras de linha, sem campos vazios ou no padrão, com um exemplo | A LLM indentava o JSON e repetia `"foco":"fraca"`: 48 tokens, metade espaço. A ~10 tokens/s, cada token custa ~0,1 s | Tokens gerados 48 → 22; mediana **8,0 → 4,9 s**; p90 13,2 → 7,5 s. Pedidos 10/10, objetos e cobertura iguais, recusas 1,0 → 0,0, tempos até o objeto da pista iguais | Mantido. Risco vigiado: a LLM se apegar ao exemplo e sempre aprovar o plano; a pista continuou sendo seguida |
| `aaa39ae` | **Confirmação no esquema.** `confirmar` só entra na gramática para objeto que algum robô, que não o localizador, pode confirmar agora | É a "regra no esquema, não no prompt" da seção 2 do documento: a gramática impede a ação, em vez de o código recusá-la depois | Um robô: recusas **6,7 → 0** por cenário (a main teve 5 e 15 em dois cenários) e decisões 5 → 3 | Mantido. Melhora a qualidade |
| `1fe1402` | Campos do ESTADO do mais estável ao mais volátil, e `--cache-reuse 256` (sugestões 2 e 3 do documento) | O tempo restante vinha primeiro, e o cache só seria aproveitado até o primeiro campo diferente | **Sem efeito:** `prompt_n` 503 antes e depois. O Qwen3.5 é híbrido (tem camadas recorrentes) e este llama.cpp só reaproveita o prompt idêntico ou o que vem antes da mensagem do usuário; mudando só o último token, releu 516 de 522 | **Revertido** em `a323b03` (a mensagem do revert diz 11/12 por engano; foi em 10/12) |
| `c40cfa4` | O prompt não fala mais em "três robôs"; diz que com um robô só nada é confirmado | No ensaio 2, com um robô, o motivo dizia "distribua os três robôs" | Junto com o resto; sem medida isolada | Mantido. Texto mais correto |
| `f390528` | **MISSAO na mensagem de sistema.** A MISSAO, fixa na rodada, vai no fim da mensagem de sistema; na do usuário fica só o ESTADO | Consequência do achado acima: o que vem antes da mensagem do usuário fica em cache | Teste direto: 516 → 25 tokens relidos. No avaliador, `prompt_n` 503 → 459 e leitura 2,71 → 2,57 s: ganho pequeno, porque o ESTADO domina | Mantido. Ganho pequeno, risco zero |
| `fc3e866` | **No máximo uma ação por robô, mais o `seguir_plano`** (`maxItems` de 6 para robôs + 1) | Com um robô, a LLM repetia `buscar` na mesma área até o limite: 107 tokens, ~11 s | Mesmo caso: 107 → 39 tokens. Um robô: mediana **8,1 → 4,7 s**, máximo 13,2 → 6,1 s | Mantido |
| `3aeff7a`, `0c8bb6c` | Guia `como-rodar-real.md` detalhado (também na `main`) e correção de data num comentário | Dúvidas do trio sobre o guia | — | Documentação |

Commits de outra pessoa na branch: `a74bb26` (como-rodar-real) e `35dfab5` (limpeza de registros).

## Resultado

Três robôs, `lab-sim.yaml`, 4 cenários com pista:

| Medição | Decisões | Mediana | p90 | Máximo | Tokens gerados (med.) | Leitura (med.) | Geração (med.) | Objetos | Cobertura | Recusas |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Linha de base (`main`) | 45 | 8,0 s | 13,2 s | 27,2 s | 48 | 2,74 s | 4,98 s | 4,00 | 90% | 1,0 |
| Saída compacta | 48 | 4,9 s | 7,5 s | 12,4 s | 22 | 2,71 s | 2,12 s | 4,00 | 90% | 0,0 |
| + MISSAO no sistema | 48 | 4,8 s | 8,1 s | 10,4 s | 22 | 2,57 s | 2,12 s | 4,00 | 90% | 0,2 |
| Final (tudo) | 48 | 5,0 s | 8,5 s | 10,7 s | 22 | 2,68 s | 2,21 s | 4,00 | 90% | 0,2 |

Pedidos: 10/10 em todas as medições. As diferenças entre as três últimas linhas (4,8–5,0 s, recusas 0,0–0,2) ficam dentro da variação de uma amostra de 4 cenários.

Um robô, `lab-docas.yaml`, 3 cenários com 2 objetos:

| Medição | Decisões por cenário | Recusas por cenário | Mediana | Máximo |
| --- | --- | --- | --- | --- |
| `main` | 2, 6, 7 | 0, 5, 15 | (sem os tempos: a `main` não os registra) | — |
| Branch antes de `fc3e866` | 2, 3, 3 | 0, 0, 0 | 8,1 s | 13,2 s |
| Final | 2, 3, 3 | 0, 0, 0 | 4,7 s | 6,1 s |

`llama-bench`, Qwen3.5-4B Q4_K_M, leitura de 512 tokens e geração de 64:

| Onde | Leitura (tokens/s) | Geração (tokens/s) |
| --- | --- | --- |
| GPU Arc, Vulkan, `-ub 512` | 259 | 10,5 |
| GPU Arc, Vulkan, `-ub 1024` | 259 | 10,7 |
| CPU, 4 / 8 / 12 threads | 59 / 79 / 85 | 11,1 / 11,9 / 11,4 |

## As sugestões de 05/12, uma a uma

| Sugestão | Resultado |
| --- | --- |
| 1. Cortar tokens do ESTADO | Medido: ~360 tokens no início e ~460 no meio da missão, e é o que sobra da leitura (~2,6 s). **Não feito:** cortar campos que a LLM usa pode piorar as decisões. É o próximo passo, campo a campo |
| 2. Campos estáveis antes dos voláteis | **Sem efeito com o Qwen3.5** (modelo híbrido): revertido |
| 3. `--cache-reuse` | **Sem efeito com o Qwen3.5**, pelo mesmo motivo: revertido |
| 4. Pular a revisão periódica sem mudança | **Não feito.** Com 5 s por decisão, a revisão a cada 60 s pesa pouco |
| 5. `-ub 1024` | **Descartado:** 259 tokens/s com 512 e com 1024 |
| 6. Aliviar a máquina | Não se aplica: no laboratório a visão roda na câmera de cada robô, não no PC |
| Regras no esquema (seção 2) | **Feito para a confirmação** (`aaa39ae`) e para o número de ações (`fc3e866`). Falta o robô com ordem do operador e as áreas que cabem no prazo |
| Modelo menor (Qwen3.5-2B, Qwen3-1.7B) | **Não testado.** Com a geração como gargalo, um modelo com metade dos parâmetros deve gerar perto do dobro de tokens/s; é o próximo teste, com os mesmos critérios |
| OpenVINO na Arc | Não testado: outra imagem, e o gargalo aqui é a geração, que a GPU já não acelera |

Duas medidas que não estavam no documento entraram: o aquecimento do cache e o limite de ações por robô.

## Verificado

- `pytest missao` no `isac-tb4:humble` a cada commit; o último deu 167 passaram.
- As medições acima, no PC do laboratório, com a LLM real, sem robô.

## Não verificado

- **Rodada real no laboratório com esta branch.** O próximo ensaio 2 (robot2, `lab-docas.yaml`, `'Encontre a bola de vôlei'`) deve mostrar a 1ª decisão bem abaixo dos 25 s de 10/12 e nenhuma recusa. Comparar o campo `segundos` de cada `DECISAO_LLM`.
- **Amostra pequena:** 4 cenários com 3 robôs e 3 com um. Antes de levar para a `main`, repetir com mais cenários (por exemplo `--cenarios 8`) e com o `maze.yaml`.
- **Simulação (Gazebo):** não rodada. Lá a máquina é dividida com o Gazebo e as câmeras, e os tempos são outros.
- **Respostas ao operador** (`falar.sh`) com a saída compacta: o exemplo do prompt tem `"resposta":""`. Conferir que, com comando do operador, a resposta continua vindo.
- O efeito isolado de `c40cfa4` (prompt sem "três robôs").

## Próximos passos

1. Ensaio 2 no laboratório com esta branch, para os números reais.
2. Mais cenários no avaliador, inclusive com o `maze.yaml`.
3. Qwen3.5-2B (`ISAC_LLM_MODELO=unsloth/Qwen3.5-2B-GGUF:Q4_K_M`) com os mesmos critérios: pedidos ≥ 9/10, objetos e recusas iguais.
4. Cortar campos do ESTADO, um de cada vez, conferindo no avaliador.
