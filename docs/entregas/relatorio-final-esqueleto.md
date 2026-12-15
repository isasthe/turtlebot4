# Relatório final da task 2: ESQUELETO

> ⚠️ **ISTO É SÓ UM ESQUELETO (criado em 15/12/2026).** Ainda vai mudar muito: seções vão entrar, sair e ser reescritas.
>
> - Nada aqui é texto final, e nenhum número aqui é resultado final.
> - O que já está escrito são **ponteiros** para registros datados, a "fotografia do dia" de cada um.
> - Cada `[A PREENCHER]` marca o que falta.
> - Os resultados com os robôs, a demonstração e os logs da rodada final ainda não existem.
> - Não copie trechos daqui para a entrega sem conferir na fonte.

**Para quem preenche:**
- O que falta fazer está nas [pendências](entrega-final-pendencias.md). O que cada requisito pede, ligado ao código, está nos [requisitos do enunciado](../sistema/requisitos-do-enunciado.md).
- Cada afirmação precisa de uma evidência: commit, registro ou log. Escreva "revisão estática" quando só o código foi lido, e "sem robô" quando foi na simulação ou sem hardware.

---

## 1. O problema

[A PREENCHER: 1 parágrafo.]
- **Tarefa:** três TurtleBots 4 buscam até 4 objetos pedidos em linguagem natural, no mesmo mapa, com confirmação cruzada por outro robô e volta às docas em até 10 min ([enunciado](../../contexto/enunciado-desafio.png)).
- **Entregas pedidas:**
  - código;
  - diagrama dos agentes;
  - demonstração;
  - log de observações, decisões, objetos concluídos e tempos;
  - relatório.

## 2. A solução em uma página

[A PREENCHER quando a arquitetura assentar, perto da entrega.]
- **Coordenador**, um **agente por robô** e a **LLM central** (Qwen3.5-4B, local): [arquitetura](../sistema/arquitetura.md).
- **Diagrama:** o de 02/12 mostra só a simulação. **[A REFAZER no fim]**: precisa do classificador de comandos (15/12), da visão no PC (ADR-001) e do painel.
- **Decisões que moldaram a solução:**
  - [ADR-001](../decisoes/ADR-001-visao-no-pc.md): visão no PC;
  - [ADR-002](../decisoes/ADR-002-comandos-codigo-antes-da-llm.md): comandos, código antes da LLM;
  - [ADR-003](../decisoes/ADR-003-ambiente-antes-e-quatro-comandos.md): ambiente antes da rodada e quatro comandos.

## 3. Os 8 requisitos: o que fizemos e a evidência

[A PREENCHER: uma linha por requisito, com a melhor evidência **com robô**. Hoje quase tudo é sem robô.]

| # | Requisito | O que fizemos | Evidência | Situação |
|---|---|---|---|---|
| 1 | Mapa único e localização | Mapa do laboratório por SLAM (07/12), docas medidas | [mapa](../laboratorio/mapa-do-laboratorio.md) | [A PREENCHER] |
| 2 | Percepção visual | YOLO na câmera / no PC | [visão](../sistema/visao.md), [ensaio 1.5](../registros/2026-12-10-ensaio-1-5/README.md) | [A PREENCHER] |
| 3 | Multiagente com LLM central | Coordenador, agentes, vigias, LLM | [arquitetura](../sistema/arquitetura.md) | [A PREENCHER] |
| 4 | Reasoning | Orquestrador e classificador de comandos | [comandos fim a fim](../registros/2026-12-15-comandos-fim-a-fim/README.md) | [A PREENCHER] |
| 5 | Memória e comunicação | Estados dos objetos, áreas visitadas, `.jsonl` | [registro e supervisão](../sistema/registro-e-supervisao.md) | [A PREENCHER] |
| 6 | Execução até reacoplar | Nav2, saída e volta às docas | [rodada no laboratório](../laboratorio/rodada-no-laboratorio.md) | [A PREENCHER] |
| 7 | Confirmação cruzada | Outro robô verifica | [vida de um objeto](../sistema/vida-de-uma-rodada.md#4-a-vida-de-um-objeto) | [A PREENCHER] |
| 8 | Supervisão numa só visão | Painel web: mapa, objetos, tempo, decisões, conversa | [painel](../guias/painel.md) | [A PREENCHER] |

## 4. A caminhada até aqui

[A PREENCHER: reescrever em prosa, com o que aprendemos em cada etapa. Abaixo, só os marcos e onde está cada um.]

| Data | Marco | Onde |
|---|---|---|
| 29/11 a 03/12 | Três robôs simulados no mesmo mapa; missão completa no Gazebo; entrega 1 | [semana 1](semana-1-plano-e-diario.md), [entrega 1](entrega-1-relatorio.md) |
| 01/12 | Balanço da orquestração pela LLM; lacunas da simulação | [balanço](../registros/2026-12-01-balanco-orquestracao-llm.md), [lacunas](../registros/2026-12-01-lacunas-da-simulacao.md) |
| 02/12 | Revisão: visão, ordens e acoplamento | [revisão](../registros/2026-12-02-revisao-visao-ordens-docas.md) |
| 07/12 | Mapa do laboratório; setores e divisão entre os robôs | [setores](../registros/2026-12-07-setores-do-mapa/README.md) |
| 09/12 | Laboratório no Gazebo; ronda e campo de visão | [Gazebo lab](../registros/2026-12-09-gazebo-lab/README.md), [ronda](../registros/2026-12-09-ronda-e-visao/README.md) |
| 10/12 | Ensaio 1.5 (um robô real acha cubo e bola e volta); rodadas reais; latência da LLM; painel | [ensaio 1.5](../registros/2026-12-10-ensaio-1-5/README.md), [rodadas reais](../registros/2026-12-10-rodadas-reais/README.md), [latência](../registros/2026-12-10-latencia-llm/README.md) |
| 11/12 | Teste definitivo com três robôs; apresentação ao Victor e o que deu errado | [teste](../registros/2026-12-11-teste-definitivo/README.md), [apresentação](../registros/2026-12-11-apresentacao-victor/README.md) |
| 14/12 | Correções pós-apresentação (spec, ADRs 001–003); comandos código × LLM; quedas na rede nova | [comandos](../registros/2026-12-14-comandos-llm/README.md), [pendências](entrega-final-pendencias.md) |
| 15/12 | Classificador ligado ao ciclo (96,6 %); painel com conversa e nova subida; ensaio completo na simulação | [comandos](../registros/2026-12-15-comandos-fim-a-fim/README.md), [painel](../registros/2026-12-15-painel-conversa-e-subida/README.md), [ensaio](../registros/2026-12-15-ensaio-simulacao/README.md) |
| [A PREENCHER] | Testes com robôs na rede nova, subida rápida, rodada final | |

## 5. Resultados

[A PREENCHER com a rodada final. Por ora, só o que já foi medido, com o lugar e a condição.]

- **Comandos do operador:** 96,6 % das frases no estilo do Victor; até 3,2 s no notebook. Falta medir no PC do laboratório (E18).
- **Rodada com os três robôs reais:** [A PREENCHER].
- **Tempo de subida do ambiente:** de 3 a 5 min em 14/12, contra a meta de 60 s. [A PREENCHER depois da correção, com `scripts/tempos_subida.py`.]

## 6. Demonstração

[A PREENCHER: vídeo, o que aparece, o roteiro usado, a data e o commit.]

## 7. Log da rodada: observações, decisões, objetos e tempos

[A PREENCHER: anexar a rodada final.]
- `logs/missao-*.jsonl`: eventos, decisões da LLM com a justificativa, objetos e tempos.
- `logs/painel-conversa-*.jsonl`: a conversa com o operador.
- **Catálogo de eventos:** [registro e supervisão](../sistema/registro-e-supervisao.md).

## 8. Falhas, limitações e o que faríamos diferente

[A PREENCHER. Fontes:]
- a [apresentação de 11/12](../registros/2026-12-11-apresentacao-victor/README.md);
- o B6 das [pendências](entrega-final-pendencias.md) (quedas na rede nova);
- os [requisitos](../sistema/requisitos-do-enunciado.md), coluna do que falta;
- **limitação já conhecida (15/12, E20):** um robô cujo Nav2 morre na rodada fica parado, fora dela, e os outros seguem. Ele não volta à doca, e a rodada termina com `fim valido=false`, porque o enunciado pede os três acoplados.

## 9. Divisão do trabalho

[A PREENCHER: Isac, Roberto e Vidal.]
