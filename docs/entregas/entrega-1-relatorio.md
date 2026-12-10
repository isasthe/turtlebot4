# Entrega 1: estado e relatório (03/12/2026)

O enunciado ([`contexto/enunciado-desafio.png`](../../contexto/enunciado-desafio.png)) pede cinco entregas. A rodada é na **simulação** (`maze`), com três TurtleBots 4, a LLM local orquestrando e a percepção simulada.

## Checklist

| # | Entrega | Situação | Onde |
| --- | --- | --- | --- |
| 1 | Código, configurações e instruções de execução | Pronto | [README](../../README.md), [como rodar](../guias/como-rodar-simulacao.md), `missao/config/maze.yaml` |
| 2 | Diagrama dos agentes, ferramentas e comunicação | Pronto (02/12) | [`arquitetura.png`](../sistema/arquitetura.png) (fonte [`arquitetura.svg`](../sistema/arquitetura.svg)), explicado em [arquitetura](../sistema/arquitetura.md) |
| 3 | Demonstração completa: docas → busca → confirmação → docas | Rodadas válidas registradas; **falta gravar o vídeo** | [Como gravar](#como-gravar-a-demonstração) |
| 4 | Registro de observações, decisões, objetos concluídos e tempos | Pronto: cada rodada gera `logs/missao-*.jsonl` e `logs/missao-rodada-*.log` | [Conferir o resultado](../guias/como-rodar-simulacao.md#7-conferir-o-resultado) |
| 5 | Relatório: resultados, intervenções, falhas e limitações | Este documento | Abaixo |

**O que falta, em ordem:**
1. Gravar a demonstração (Gazebo e RViz lado a lado), com uma ordem do operador no meio.
2. Uma pessoa do trio repetir a rodada do zero pelos guias (critério do dia 5 de [semana 1](semana-1-plano-e-diario.md)).
3. Escolher a rodada que vai como prova e anotar aqui o commit, a semente e o log.

## Como gravar a demonstração

```bash
./scripts/build.sh                                   # se a imagem for anterior à última mudança do Dockerfile (02/12, 17:35)
./scripts/baixar_visao.sh                            # uma vez: modelos do Fuel e pesos do YOLOE
./scripts/subir.sh --lidar-hz 10 --create3-hz 10     # LLM (na GPU, se houver) + Gazebo + 3 robôs + RViz
# Comece a gravação de tela (Print Screen no Ubuntu) com o Gazebo e o RViz visíveis.
./scripts/rodada.sh 'Encontre o hidrante vermelho, a caixa de papelão marrom, o extintor vermelho e o cone de sinalização'
# No meio, noutro terminal:
./scripts/falar.sh 'robot2, onde você está?'
./scripts/falar.sh 'quanto tempo falta?'
./scripts/falar.sh 'voltem para as docas'            # se faltar objeto: antes dos ~8 min (ver abaixo)
./scripts/descer.sh --tudo                           # depois da linha FIM valido=...
```

Com os quatro objetos concluídos, os robôs voltam e a rodada termina sozinha com `FIM valido=True|False`. **Desde 02/12 não há volta por prazo:** se faltar objeto, os robôs param e esperam. Quem grava precisa mandar `voltem para as docas` com folga (volta e acoplamento em fila levam ~1,5–2 min). Os alvos são sorteados; a semente fica no log, e `--semente N` repete o mesmo sorteio.

## Resultados

### Avaliador sem Gazebo (`missao/avaliar.py`, 8 cenários sorteados, `maze`)

| Estratégia | Válidas | Objetos (de 4) | Cobertura | Observação |
| --- | --- | --- | --- | --- |
| `plano` (sem LLM, linha de base) | 8/8 | 3,62 | 88% | 01/12, com pista |
| `llm` (Qwen3.5-4B), 01/12 | 8/8 | 3,50 | 87% | 3,9 ações recusadas por cenário |
| `llm`, 02/12, contexto enxuto e `pode_confirmar` | 8/8 | **3,75** | 81% | 1,5 ações recusadas por cenário |

### Rodadas no Gazebo

| Data | Configuração | Resultado |
| --- | --- | --- |
| 30/11 | Gulosa, docas a ~1 m | **Válida, 4/4**, 124 s de sobra |
| 01/12 | LLM orquestrando | **Válida, 3/4**, 120 s de sobra |
| 02/12 a | LLM; "mande robô 2 para a doca" e perguntas no meio | **Válida, 3/4**, 44 s de sobra |
| 02/12 b, c | Docas a 0,5 m no meio do salão | Inválidas: batida na saída (b) e `Dock` preso (c). Levaram ao ponto de saída e à fila |
| 02/12 d | Docas a 0,5 m, alvos sorteados | **Válida, 4/4**, 88 s de sobra |
| 02/12 curtas | Docas a 0,5 m no meio do salão, `--limite 150` | 1 válida e 1 inválida: o Nav2 atravessou a fileira de docas, que o lidar não vê. Daí as docas encostadas na parede |
| 02/12 bateria | Docas a 0,5 m **encostadas na parede**; 3 rodadas curtas e 1 com o coordenador derrubado | Ver [bateria de 02/12](#bateria-de-0212-docas-na-parede) |
| **02/12 final** | Configuração de entrega: docas a 0,5 m na parede, alvos sorteados (semente 258), LLM orquestrando, vigias ativos | **Válida, 3/4**, os três acoplados com 69 s de sobra, nenhuma chegada falsa. Latência da LLM: 11–35 s (mediana ~18 s). Log `logs/rodada-final-02-12.txt` |

Latência da LLM com o Gazebo aberto, na GPU do notebook: mediana ~13 s por decisão, sem consultas sem resposta.

### Bateria de 02/12 (docas na parede)

| Teste | Resultado |
| --- | --- |
| 3 rodadas curtas (`--limite 150`), docas a 0,5 m na parede | **3/3 válidas**: 9 saídas em fila e 9 acoplamentos sem falha. Os três acoplados aos 92,6–95,1 s |
| Coordenador derrubado (`kill -9`) aos 122,6 s de uma rodada completa | **Os três vigias assumiram 15 s depois e os três robôs acoplaram** sem coordenador nem LLM |

Logs: `logs/docas-parede-*.txt`, `logs/vigia-teste.txt`, `logs/vigia-robot*-20261202-160911.log`.

## Intervenções do operador

Ordens diretas são cumpridas pelo código na hora, e a LLM só é avisada: "mande robô N para a doca", "voltem para as docas", "robot3, pare", "robot1, vá até o ponto_leste". Perguntas de estado ("onde você está?", "quanto tempo falta?") também são respondidas pelo código. O resto vai à LLM. Na rodada 02/12 a, o `robot2` foi mandado à doca no meio da busca e acoplou; a LLM replanejou os outros dois e tentou 3 vezes mandá-lo buscar de novo, mas a validação barrou.

## Falhas encontradas e como foram tratadas

| Falha | Causa | Tratamento |
| --- | --- | --- |
| Simulação a 11–26% do tempo real | Sensores da Create 3 a 62 Hz | Taxas configuráveis: 85–96% |
| LLM caía no meio da rodada | Cache de prompts chegou a 6,8 GB | `--cache-ram 512` |
| LLM lenta (40–60 s) com câmeras | Prompt de 1650 tokens na CPU | Contexto enxuto e prefixo em cache: 4,9 s na GPU, 15 s na CPU |
| LLM decidia pior que a própria ferramenta | Respostas livres demais | Esquema restrito pelo estado, `seguir_plano`, `pode_confirmar` |
| `Dock` partindo de longe | O Nav2 dava "chegou" a 4,7 m da doca ao trocar de meta | `chegada_falsa`: reenvia a meta |
| Robô empurrou o vizinho para fora da doca | Saiu direto para a busca rente às docas, que o lidar não vê | Saída em fila, com ponto de saída a 1,2 m |
| Acoplou depois do prazo | A estimativa de volta ignorava a fila de docas | A volta soma um acoplamento por vizinho colado |
| Robô preso atravessando a fileira de docas | Docas soltas no meio do salão, invisíveis ao lidar | Docas encostadas na parede, como no laboratório |
| Coordenador como ponto único | Se o processo cai, ninguém manda voltar | Vigia por robô (`missao/vigia.py`) |

## Limitações

- **Percepção simulada:** a posição real dos alvos, com ruído, até 2 m. O detector por cor só serve aos cilindros do Gazebo. A visão para objetos reais é o trabalho da semana 2 ([plano](../sistema/visao.md#do-pedido-à-detecção-plano)).
- **O `maze` não é o laboratório:** o mapa real (sala e corredor) existe desde 07/12, mas a missão ainda não rodou nele; faltam as docas no mapa e a reserva da porta.
- **LLM de 4B:** decide bem com as restrições, mas ainda erra ~1,5 ação por cenário, barrada pelo código. No `maze`, sem nomes de lugar, ela empata com o planejador.
- **Docas a 0,5 m:** validadas no Gazebo, não no robô real (infravermelho cruzado).
- **Sem o coordenador,** o vigia garante a volta, mas a busca para.

## Pontos a revisar e em aberto

> **Histórico (09/12/2026):** a lista viva do que falta agora é [entrega final: o que falta](entrega-final-pendencias.md). Esta seção fica como registro.

Lista única, atualizada em 02/12/2026. Os detalhes estão nos links.

**Para a entrega (03/12):**
1. Gravar a demonstração e escolher a rodada que vai como prova (commit, semente, log).
2. Uma pessoa do trio repetir a rodada do zero pelos guias.

**A revisar pelo trio (decisões e ajustes):**
- **Volta por prazo desligada (decisão de 02/12, commit `26b5392`).** O código não chama mais os robôs de volta quando o prazo encosta; só a ordem do operador ou os objetos todos concluídos. Consequência: se faltar objeto, a rodada só é válida se o operador mandar voltar a tempo, e ela não termina sozinha (a trava de 2 min além do prazo também saiu). Confirmar com o trio se fica assim para a avaliação, que exige os três nas docas no prazo. Uma alternativa simples é uma opção no YAML que religue a volta automática.
- **Alcance de 2 m** (`percepcao.alcance`): escolhido pela conta de pixels da OAK-D. Medir com o detector real ([visão](../sistema/visao.md#alcance-da-câmera-revisão-de-0212)).
- **Constantes das docas** em `ciclo.py` (`SAIDA` 1,2 m, `APROXIMACAO_MAXIMA` 0,75 m, `PAUSA_ACOPLAR_RECUSADO` 15 s) e `acoplamento` no YAML (3 m e 1 m). Calibradas só no Gazebo.
- **Vigia:** 15 s de silêncio antes de assumir. Curto demais se o coordenador for reiniciado de propósito; longo demais se o prazo estiver no fim.
- **Modelo da LLM:** o 4B ainda erra ~1,5 ação por cenário (barrada pelo código). Um modelo maior não foi testado.
- **Tamanho do código:** enxugar depois da entrega ([plano](../sistema/arquitetura.md#tamanho-do-código)).

**Em aberto (semana 2 em diante):**
- **Laboratório:**
  - ~~mapa ampliado (sala, porta, corredor)~~: feito em 07/12, `mapas/lab_final_editado` ([mapa do laboratório](../laboratorio/mapa-do-laboratorio.md)); faltam os nomes reais nas áreas;
  - reserva da porta;
  - docas encostadas na parede e marcadas como área proibida ([docas no mapa](../laboratorio/docas-no-mapa.md), com um robô só);
  - ensaio do infravermelho a 0,5 m ([plano](../sistema/missao-completa.md#docas-coladas-no-laboratório-05-m)).
- **Robôs físicos:** `subir_lab.sh`, rede da frota e Discovery Server ([rede](../laboratorio/rede-e-docas-da-frota.md)), vigia rodando em cada robô.
- **Visão para objetos reais:** do pedido em linguagem natural à detecção, com classe, atributos e verificação ([plano](../sistema/visao.md#do-pedido-à-detecção-plano)).
- **Descentralizar mais:** a busca continuar sem o coordenador, com cada robô escolhendo os próprios pontos. Hoje o vigia só garante a volta ([arquitetura](../sistema/arquitetura.md#comparação-com-a-macroarquitetura-de-referência)).
- **Relato alternativo** ([visão com objetos, rodada 2](../registros/2026-12-02-visao-objetos-testes/RELATORIO.md)): com um objeto já `localizado`, uma observação nova longe do relato pendente é descartada. Custou a garrafa numa rodada; deveria virar um relato alternativo.
- **LLM com a simulação carregada:** com o YOLOE e as câmeras, as decisões levaram 33–47 s (mediana), com até 9 consultas sem resposta, mas a LLM tinha subido na CPU. Repetir com a LLM na GPU, o padrão desde 03/12.
- **Rodada com a correção do TF** ([visão](../sistema/visao.md#detecções-perdidas-por-tf-atrasado-0312)): repetir na tomada, em perfil de desempenho, e conferir no `logs/percepcao-*.jsonl` que não sobram descartes por `TF`.
- **LLM tirando confirmação de quem já confirma** (corrigido em 03/12): a LLM passou a confirmação do hidrante de um robô a 1,5 m do ponto para outro a 15 m, e chegou a mandar dois robôs confirmarem o mesmo objeto na mesma decisão. Agora só objeto sem confirmador pode ser designado, e a validação recusa o resto.
- **Robô batendo no cone:** na rodada lenta de 03/12, o robot1 encostou no cone. Ver se repete com a simulação perto do tempo real; se repetir, conferir se o lidar e o costmap enxergam o cone.
- **Melhorias pequenas:**
  - instante da imagem em `/missao/observacao`;
  - investigar as 4 detecções perto de distratores da rodada 4 de 01/12;
  - a caneca branca, que não é detectável por cor.

