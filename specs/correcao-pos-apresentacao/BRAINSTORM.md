# Brainstorm: correção depois da apresentação de 11/12

**Status:** Aprovado em 2026-12-14 (ver ajustes no DEFINE e nos ADRs) · **Data:** 2026-12-14 · **Origem:** [registro da apresentação](../../docs/registros/2026-12-11-apresentacao-victor/README.md)

Esta fase mapeia o problema, as hipóteses e os riscos. A convergência fica no [DEFINE](DEFINE.md), e o desenho no [DESIGN](DESIGN.md). As decisões difíceis de reverter estão em [`docs/decisoes/`](../../docs/decisoes/README.md).

## Problema percebido

O sistema funciona por partes, mas **não chega pronto e confiável diante de quem avalia**. Em 11/12:
- a subida consumiu a maior parte do tempo, e o Victor contou esse tempo;
- o painel não funcionou;
- um robô ficou de fora;
- a LLM disse ao operador coisas falsas;
- nenhum objeto foi confirmado.

## Frente 1: painel

| # | Hipótese | Evidência | Estado |
|---|---|---|---|
| P1 | Um bug de flags impede o fluxo inteiro (`--sem-rodada` com `--ambiente`) | `painel.sh:74` × `painel.py:344` | **Evidenciado** |
| P2 | O painel depende de passos que travam: visão por `ssh` sem timeout e Nav2 por `sleep` | `logs/ambiente-20261211-*.jsonl` | **Evidenciado** |
| P3 | As câmeras pesam no Wi-Fi (~0,7 MB/s por robô) e nas conexões do navegador | guia do painel; limite do Chrome | Suspeito |
| P4 | Pose congelada sem aviso engana o operador | robot2 "parado" no painel em 11/12 | **Evidenciado** |

**Ideia central:** o painel é uma janela sobre um ambiente que outro comando sobe. Se ele mesmo sobe o ambiente, cada falha da subida vira "painel quebrado".

## Frente 2: subida lenta e comandos espalhados

| # | Hipótese | Evidência | Estado |
|---|---|---|---|
| S1 | A visão no robô é o passo mais lento e o mais frágil: `scp`, recarga do driver (até ~4 min por robô), espera de ~5 min depois de religar, queda a cada acoplamento | teste definitivo, `carregar_modelo.sh` | **Evidenciado** |
| S2 | Esperas fixas e passos em série somam minutos: `sleep 10` por robô, `sleep 80`, `preparar.sh` um robô por vez | scripts | **Evidenciado** |
| S3 | Preparar o ambiente antes do avaliador e deixar só a "rodada" para a hora reduz o tempo contado a segundos | o Nav2 já ficou no ar entre a 1ª e a 2ª rodada: 2,5 min contra ~8 min | **Evidenciado** (parcial) |
| S4 | 3 terminais e ~10 comandos, com `ssh` montado à mão, causam atraso, erro (nós duplicados) e processo órfão (`Ctrl+C` não para o coordenador) | `como-rodar-real.md`, teste definitivo | **Evidenciado** |
| S5 | Sem a visão no robô, a subida cai para o Nav2 mais a pose inicial | estimativa | A medir (M3) |

## Frente 3: visão no PC (opção)

- **Ideia:** o PC assina a imagem da câmera e roda o mesmo YOLO11n (`fase1_ep30.pt`) + HSV + projeção no chão do `no_camera.py`.
- **Ganho:** a subida não implanta nada no robô.
- **Riscos e incógnitas:**
  - **Fonte da imagem.** O driver de fábrica publica a prévia em **250 px** (30 Hz) e o `compressed`. O nosso modelo trabalha em 640 px. Objetos a 1,5–2 m podem ficar pequenos demais em 250 px. Medida **M1**.
  - **Banda.** Em 07/12, o 640 px comprimido chegou a ~4 quadros/s pelo Wi-Fi; 250 px comprimido deve caber nos 3 robôs. Medida **M2**.
  - **Câmera parada pelo `power_saver`.** O `turtlebot4_node` para a câmera ~2 min depois do boot e ao acoplar. Com o driver de fábrica, o `start_camera` religa sem o `Segmentation fault` do nosso container (a confirmar no undock).
  - **CPU do PC:** 3 fluxos de YOLO11n na CPU/OpenVINO junto com a LLM e 3 Nav2. Medida **M4**.
  - **Projeção no chão:** precisa do TF do corpo, que já chega ao PC (o Nav2 usa).

## Frente 4: LLM

| # | Hipótese | Evidência | Estado |
|---|---|---|---|
| L1 | Objeto fora do catálogo cai no orquestrador, que "obedece" e responde em texto livre | log t=198 s; `orquestrador.py:61,144` | **Evidenciado** |
| L2 | Não existe intenção de remover; "esqueça X" vira adicionar, e "parem de procurar X" para todos | interpretador chamado em 14/12 | **Evidenciado** |
| L3 | A resposta ao operador não é conferida com as ações validadas | log t=421 s; `ciclo.py:614-626` | **Evidenciado** |
| L4 | Um modelo de 1,5–2B basta se a LLM só **classificar a intenção** com esquema fechado e o código fizer o resto | grupo adversário; Qwen2.5-1.5B fez 8/10 em 30/11 sem esquema | Hipótese, medida **M5** |
| L5 | "Lab oeste" não está nos apelidos dos lugares | log t=421 s | **Evidenciado** |

## Frente 5: o que nós fazemos que derruba os robôs

| # | Hipótese | Estado |
|---|---|---|
| Q1 | Muitas entradas e saídas de participantes DDS (cada chamada `ros2` CLI de `conferir_robos.sh`/`preparar.sh`, cada Nav2 reiniciado) sobrecarregam o servidor de descoberta do robô, e a Create 3 sai dele (B6) | Correlação registrada (robot2 depois de ~20 subidas e descidas); causa aberta |
| Q2 | Processos nossos como super cliente no Pi (`no_camera.py`, `carregar_modelo.sh`) recebem toda a descoberta | Evidenciado que rodam assim; efeito suspeito |
| Q3 | A recarga do driver da câmera (nosso container) derruba a câmera a cada acoplamento e no `restart-app` | **Evidenciado** |
| Q4 | Pacotes DDS em dobro para a ponte do Docker (`172.18.0.1`) | **Evidenciado** (B2); efeito suspeito |
| Q5 | Bateria baixa desliga o robô no meio | robot3 voltou com 18 %; causa provável |
| Q6 | O TF do corpo ausente depois de ligar vem das tempestades de descoberta da manhã | Suspeito |

## Medidas antes de decidir os números

| Id | Medida | Onde | Precisa de robô |
|---|---|---|---|
| M1 | Detecção parada (bola, garrafa, cubo a 1, 1,5 e 2 m) com o YOLO11n no PC sobre a prévia de 250 px × o caminho atual na OAK-D | PC + 1 robô | Sim |
| M2 | Quadros/s e Mbit/s por robô do `compressed` de 250 px com os 3 robôs e os 3 Nav2 | PC + 3 robôs | Sim |
| M3 | Tempo de cada passo da subida, por robô (do `.jsonl` novo) | PC + robôs | Sim |
| M4 | CPU e memória do PC com 3 × YOLO + LLM + 3 Nav2 | PC (dá para simular com imagens gravadas) | Não |
| M5 | Acerto e latência do 4B, do Qwen3.5-2B e do Qwen2.5-1.5B no banco ampliado | PC | Não |

## Riscos gerais

- **Mexer em tudo de uma vez:** a implementação vai em passos pequenos e independentes. Painel e comandos primeiro, porque não precisam de robô.
- **Repetir o erro de 11/12** (fluxo novo testado só sem robô indo para a apresentação): cada passo só conta como pronto com um ensaio no laboratório.
- **A visão no PC pode detectar pior:** fica como **opção**, e o caminho no robô continua funcionando.

## Fora de escopo desta spec

- Qualidade da busca e da confirmação (as 4 "retratações" da 1ª rodada; D11).
- Distância entre robôs (B4), porta (C4) e diagrama (G).
