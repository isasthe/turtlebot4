# Guia de leitura: do zero ao projeto inteiro

Ordem sugerida para entender o projeto da task multiagentes (busca colaborativa com três TurtleBots 4). Cada passo diz o que o documento ensina e o que você deve saber ao terminar. Tempo estimado: 1 dia lendo, mais um dia rodando.

## Etapa 1: o problema (30 min)

| Leia | Fala sobre | Ao terminar, você sabe |
| --- | --- | --- |
| [`docs/contexto/enunciado-task2.md`](../../../docs/contexto/enunciado-task2.md) | Transcrição do enunciado: fluxo em 5 etapas, 8 requisitos, 5 entregas, regras de pontuação | O que é uma rodada, o que conta ponto e o que é obrigatório (voltar às docas no prazo) |
| [Requisitos do enunciado](sistema/requisitos-do-enunciado.md) | Cada requisito ligado ao doc, ao código e ao que ainda falta | Onde cada exigência do enunciado vive no projeto |

## Etapa 2: a arquitetura (1 h)

| Leia | Fala sobre | Ao terminar, você sabe |
| --- | --- | --- |
| [Arquitetura](sistema/arquitetura.md), até "Garantias" | Diagrama, papéis (LLM, coordenador, agente, vigia, percepção), memória e estados | Quem decide o quê, e o que o código garante sem a LLM |
| [Arquitetura: lendo o diagrama caixa por caixa](sistema/arquitetura.md#lendo-o-diagrama-caixa-por-caixa) | O que cada caixa do SVG faz de verdade e em que arquivo está | Traduzir qualquer caixa do diagrama em código |
| [Glossário](sistema/glossario.md) | Termos: AMCL, aproximação, foco, pulso, regra de reserva... | Vocabulário para ler o resto |
| [Vida de uma rodada](sistema/vida-de-uma-rodada.md) | A rodada no tempo: mapa único, saída, percepção, vida de um objeto, retorno, frequências | A sequência completa, com tópicos e arquivos |

## Etapa 3: as peças em detalhe (2 h)

| Leia | Fala sobre | Ao terminar, você sabe |
| --- | --- | --- |
| [Missão completa](sistema/missao-completa.md), seções "Como as peças se ligam", "Regras de decisão", "Orquestração pela LLM" | Arquivos do pacote `missao/`, regras de prazo/confirmação/docas, as três camadas e as ações da LLM | Por que a LLM só aprova ou ajusta planos e como o código barra seus erros |
| [Missão completa: docas coladas e vigia](sistema/missao-completa.md#docas-coladas-no-laboratório-05-m) | Filas de saída e acoplamento; vigia por robô | Como três robôs compartilham docas a 0,5 m |
| [Visão](sistema/visao.md) | Câmeras, detectores (`hsv`, `yoloe`, `yoloe_hsv`), alcance de 2 m, limites | Como uma imagem vira observação no mapa, e o que o detector não faz |
| [Registro e supervisão](sistema/registro-e-supervisao.md) | Tópicos, marcadores do RViz, catálogo de eventos do `.jsonl` | Ler o log de uma rodada e conferir o resultado |

## Etapa 4: por que é assim (1 h)

Decisões e medições, para entender o que **não** foi feito e por quê.

| Leia | Fala sobre |
| --- | --- |
| [`docs/decisoes/`](../../../docs/decisoes/README.md): ADR-007 (LLM fora do laço de controle), ADR-008 (processos por robô e coordenador), ADR-010 (orquestrador LLM) | As escolhas de arquitetura e suas alternativas rejeitadas |
| [Balanço da orquestração pela LLM (01/12)](registros/2026-12-01-balanco-orquestracao-llm.md) | Problemas O1–O6 e como a orquestração chegou ao desenho de hoje |
| [Revisão de visão, ordens e docas (02/12)](registros/2026-12-02-revisao-visao-ordens-docas.md) | Acoplamento, alcance, lentidão da LLM e o estado de cada item |
| [Spec de visão e ordem (01/12)](registros/2026-12-01-spec-visao-e-ordem/BUILD_REPORT.md) | Como a visão e as ordens do operador foram especificadas e validadas, com evidências |

O ADR-009 ainda cita `yolo_ros` e COCO; o código usa detector próprio e YOLOE. Quando divergirem, vale o código e [Visão](sistema/visao.md).

## Etapa 5: rodar (1 dia)

Siga os guias na ordem; cada um termina com algo que você vê funcionando.

| Leia | Você roda |
| --- | --- |
| [1. Ambiente Docker](guias/1-ambiente-docker.md) | A imagem `isac-tb4:humble` |
| [2. Gazebo e vídeo](guias/2-gazebo-e-video.md) | A primeira janela do Gazebo |
| [3. Navegação com um robô](guias/3-navegacao-um-robo.md) | Uma meta do Nav2 |
| [5. Frota simulada](guias/5-frota-simulada.md) | Três robôs no mesmo mapa |
| [Como rodar na simulação](guias/como-rodar-simulacao.md) e [no mundo real](guias/como-rodar-real.md) | `subir.sh` → `rodada.sh` → `estado.sh` → `descer.sh` |

Os guias 4 e 6 (patrulha e ensaio do dia 4) são história: a missão completa os substitui. Leia só se quiser ver como se chegou lá.

## Etapa 6: o laboratório e o estado da entrega (30 min)

| Leia | Fala sobre |
| --- | --- |
| [Rede e docas da frota](laboratorio/rede-e-docas-da-frota.md) | Ver três robôs do PC e medir as docas |
| [Um robô no laboratório](laboratorio/um-robo-no-laboratorio.md) | O robô físico com o mapa da sala |
| [Missão completa: passar para o laboratório](sistema/missao-completa.md#passar-para-o-laboratório) e [Arquitetura: da simulação para o mundo real](sistema/arquitetura.md#da-simulação-para-o-mundo-real) | O que muda e o que falta |
| [Entrega 1: relatório](entregas/entrega-1-relatorio.md) | Resultados, falhas, limitações e a lista única de pontos em aberto |

## Atalhos por pergunta

| Pergunta | Vá a |
| --- | --- |
| Por que os robôs voltaram sem achar tudo? | [Regras de decisão: prazo](sistema/missao-completa.md#regras-de-decisão) e [Vida de uma rodada, seção 5](sistema/vida-de-uma-rodada.md#5-retorno-e-acoplamento) |
| A LLM pode errar? | [Arquitetura: pontos barrados pelo código](sistema/arquitetura.md#a-llm-coordena-de-fato) |
| O que acontece se o coordenador cair? | [Vigia por robô](sistema/missao-completa.md#vigia-por-robô) |
| Como o objeto vira ponto no mapa? | [Vida de uma rodada, seção 3](sistema/vida-de-uma-rodada.md#3-percepção-da-imagem-ao-ponto-no-mapa) |
| Como ler o log? | [Registro e supervisão](sistema/registro-e-supervisao.md) |
| Que termo é esse? | [Glossário](sistema/glossario.md) |
