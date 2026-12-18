# Relatório final da task 2: busca colaborativa com três TurtleBots 4

Os números vêm dos registros brutos de 18/12 ([`../4-registro/`](../4-registro/)). O que só o trio sabe está marcado `[A PREENCHER]`.

Convenção: **com robô** = visto nas rodadas de 18/12; **sem robô** = simulação ou medição no PC; **revisão estática** = só o código foi lido.

## 1. Problema

Três TurtleBots 4 buscam até 4 objetos pedidos em linguagem natural, em posições desconhecidas, no mesmo mapa. Uma LLM central decide a busca, a confirmação e o retorno ([enunciado](../../contexto/enunciado-desafio.png)).

- **Rodada:** 10 min, do comando de início até os três reacoplados nas docas.
- **Objeto concluído:** detectado por um robô e confirmado por outro, dentro da tolerância.
- **Pontuação:** mais objetos concluídos; no empate, menor tempo.
- **Validação:** o retorno dos três às docas no prazo é obrigatório.
- **Cinco entregas:**
  1. código, configurações e instruções de execução;
  2. diagrama dos agentes, ferramentas e comunicação;
  3. demonstração completa;
  4. registro de observações, decisões, objetos concluídos e tempos;
  5. este relatório.

## 2. Solução em uma página

**Diagrama:** [`../2-diagrama/README.md`](../2-diagrama/README.md).

Tudo roda no PC do laboratório, em dois containers. Os robôs só publicam sensores e executam metas.

- **Coordenador** (`missao/coordenador.py`, `ciclo.py`, `logica.py`): guarda a memória dos objetos e das áreas visitadas e aplica as regras fixas (porta, fila das docas, confirmação por outro robô).
- **Um agente por robô** (`missao/ciclo.py`): leva o robô pelas fases e manda `Undock`, `NavigateToPose` e `Dock`.
- **LLM central:** uma só, Qwen3.5-4B Q4_K_M em `llama-server` ([latência medida em 10/12](../../docs/registros/2026-12-10-latencia-llm/README.md)). Faz três coisas:
  - interpreta o pedido, com um catálogo fechado de objetos (`garrafa`, `bola`, `cubo`, `urso`);
  - decide e revisa o plano (`missao/orquestrador.py`: `seguir_plano`, `planejar`, `buscar`, `confirmar`, `voltar`, `parar`);
  - classifica as frases do operador quando as regras do código não bastam (`missao/llm.py`).
- **Planejador de rotas:** ferramenta que a LLM usa; o código valida cada ação e recusa a que não cabe no prazo.
- **Visão no PC** (`visao/no_pc.py`): YOLO11n com o cubo ajustado (`fase1_ep30`), sobre a prévia da OAK-D. Posição no mapa pela profundidade ou, na falta dela, pela leitura do chão. Detalhes em [`visao/visao.md`](../../visao/visao.md) e no [cartão do modelo](../../treino_visao/huggingface/README.md).
- **Vigia por robô** (`missao/vigia.py`): se o estado do coordenador calar, leva o robô à doca.
- **Nav2 + AMCL por robô**, no mesmo mapa ([mapa do laboratório](../../docs/laboratorio/mapa-do-laboratorio.md)).
- **Painel web** (`painel/`): mapa, objetos, tempo restante, decisões e conversa com o operador.

Decisões que moldaram a solução:
- [ADR-001](../../docs/decisoes/ADR-001-visao-no-pc.md): visão no PC, não na câmera;
- [ADR-002](../../docs/decisoes/ADR-002-comandos-codigo-antes-da-llm.md): comandos do operador, código antes da LLM;
- [ADR-003](../../docs/decisoes/ADR-003-ambiente-antes-e-quatro-comandos.md): ambiente pronto antes da rodada.

Passo a passo de uma rodada: [vida de uma rodada](../../docs/sistema/vida-de-uma-rodada.md) e [missão completa](../../docs/sistema/missao-completa.md).

## 3. Os 8 requisitos

Evidência com robô = as rodadas de 18/12 ([resumo](../4-registro/README.md)). Código das rodadas: commit `7048d13`.

| # | Requisito | O que fizemos | Evidência com robô (18/12) | Situação |
|---|---|---|---|---|
| 1 | Mapa único e localização | Um mapa do laboratório (SLAM com o robot1, 17/12), o mesmo nos 3 robôs. Cada robô tem o seu AMCL e parte da própria doca | Subida das 17:20: localização ativa no robot1 (11 s) e no robot3 (16 s); no robot2 ativou durante a rodada ([`subida.jsonl`](../4-registro/rodada-3-robos/subida.jsonl)). Os 3 navegaram e acoplaram | Feito. Não há correção mútua entre robôs: o "mesmo referencial" vem do mesmo mapa e das docas conhecidas (revisão estática) |
| 2 | Percepção visual e posição no mapa | YOLO no PC sobre a câmera de fábrica; cor da garrafa por HSV; posição pela profundidade ou pelo chão | Rodada de 2 robôs: 51 posições pela profundidade e 68 pelo chão. Cubo, garrafa e urso localizados nas duas rodadas principais ([tabelas](#5-resultados)) | Feito, com limites: o urso é pouco reconhecido e metade das posições vem do chão (seção 8) |
| 3 | Arquitetura multiagente, LLM central | Coordenador, um agente por robô, um vigia por robô e uma LLM só | Rodada de 3 robôs: 13 decisões da LLM para os 3 robôs ([`missao.jsonl`](../4-registro/rodada-3-robos/missao.jsonl), evento `decisao_llm`) | Feito. O agente de cada robô é um objeto dentro do processo do coordenador; só o vigia é processo próprio (revisão estática) |
| 4 | Reasoning: distribuir, revisar, decidir o retorno | O orquestrador recebe o estado e devolve ações; o código barra o que não cabe no prazo | `decisao_llm` com `justificativa` e `acoes`; a volta de todos aos 219 s, quando o último objeto fechou; 2 ações recusadas pelo código nas duas rodadas principais, uma em cada (`acao_recusada`) | Feito. Não medimos, no laboratório, quanto a LLM acrescenta ao planejador de rotas: na maior parte das decisões ela aprova o plano dele (`seguir_plano`) |
| 5 | Memória e comunicação | Estado de cada objeto (`nao_encontrado`, `localizado`, `concluido`), áreas visitadas, tópicos `/missao/*` | Cobertura de 84,2 % (3 robôs) e 86,8 % (2 robôs) no evento `fim`; ciclo de estados nos eventos `localizado` e `concluido` ([catálogo](../4-registro/eventos.md)) | Feito. A memória vive na RAM do coordenador; o `.jsonl` é registro, não estado recarregável (revisão estática) |
| 6 | Execução até o reacoplamento | `Undock`, `NavigateToPose` e `Dock` por robô, com fila de saída e de acoplamento (docas coladas) | Saída um robô por vez (9 s e 17 s); acoplados aos 294, 315 e 336 s. Na outra rodada, 2 robôs acoplados aos 355 s | Feito em todas as rodadas válidas; em três delas, com os 3 robôs. O robot2 ficou fora da das 16:36 (seção 8) |
| 7 | Confirmação cruzada | O 2º relato precisa ser de outro robô e dentro da tolerância; o verificador vai ao ponto enquanto os outros buscam | Nas quatro rodadas válidas sem objeto falso, 12 de 12 objetos concluídos foram confirmados por outro robô, com diferença de 0,13 a 0,55 m para tolerâncias de 0,86 a 0,95 m ([seção 5](#5-resultados)) | Feito. Às 15:31, antes do limite de largura, uma garrafa falsa foi "confirmada" (8.2) |
| 8 | Supervisão numa só visão | Painel web em `http://127.0.0.1:8090`: mapa, poses, objetos, tempo restante, decisões e conversa | As rodadas foram subidas e conduzidas pelo painel (`./scripts/painel.sh robot1 robot2 robot3 --visao pc`); o pedido foi digitado na conversa dele | Feito. Dois vídeos da tela do painel (seção 6) |

## 4. Caminhada

Marcos do histórico Git (`git log`), de 28/11 a 18/12:

| Data | Marco |
|---|---|
| 28 a 30/11 | Ambiente Docker, três robôs simulados no mesmo mapa e missão completa no Gazebo. Adotamos o Qwen3.5-4B |
| 01 a 03/12 | Percepção por cor e depois por YOLO; docas a 0,5 m (saída e fila) |
| 06 a 09/12 | Treino do YOLO com o cubo (fase 1); mapa do laboratório (07/12); docas medidas (09/12) |
| 10/12 | Ensaio com um robô real; painel completo; latência da LLM de 8,0 s para 5,0 s na mediana ([registro](../../docs/registros/2026-12-10-latencia-llm/README.md)) |
| 11/12 | Apresentação ao Victor: nenhum objeto confirmado, subida de 3 a 5 min, painel parado, LLM aceitando pedido impossível ([registro](../../docs/registros/2026-12-11-apresentacao-victor/README.md)) |
| 14/12 | Correção pós-apresentação: ADRs 001–003 (`49ddb98`), visão no PC (`987f040`), descoberta no PC (`5b059c9`, abandonada em 17/12 porque piorava as quedas) ([comandos](../../docs/registros/2026-12-14-comandos-llm/README.md)) |
| 15/12 | Classificador de comandos ligado ao ciclo, de 59,8 % para 96,6 % (84/87), medido sem robô no notebook (`920d1f4`) ([registro](../../docs/registros/2026-12-15-comandos-fim-a-fim/README.md)) |
| 16 a 17/12 | Costmap local sem o mapa (`6c3d3f2`); mapa refeito (`37c9881`); 1ª rodada com 3 robôs, só no corredor: 0 objetos, robot1 congelou ([registro](../../docs/registros/2026-12-17-tres-robos-corredor/README.md)) |
| 18/12 manhã | Driver de fábrica da câmera liga a profundidade em 28 a 30 s ([registro](../../docs/registros/2026-12-18-driver-camera-e-quadros/README.md)); lidar do robot3 sem defeito parado ([registro](../../docs/registros/2026-12-18-lidar-robot3/README.md)); correções de profundidade (`246260c`) e de confirmação por setor (`792fe69`) |
| 18/12 tarde | Garrafa falsa às 15:31 e limite de largura; depois, quatro rodadas válidas, uma com 2 robôs e três com 3 robôs ([registro](../4-registro/README.md), código `7048d13`) |

Spec da subida: [robôs caindo na subida](../../specs/robos-caindo-na-subida/SPEC.md) (aprovada em 17/12; a verificação com robô é a subida das 17:20 abaixo).

## 5. Resultados

Pedidos digitados na conversa do painel, estratégia `llm`, `missao/config/lab.yaml`, limite de 600 s. Fonte: `fim` e demais eventos dos [`missao.jsonl`](../4-registro/).

### 5.1 Rodada de 3 robôs (17:24), a prova da demonstração

Pedido: "busque um cubo magico e uma garrafa e um urso de pelucia".

**Válida: 3 de 3 objetos concluídos e os 3 robôs acoplados em 336 s** (limite de 600 s), cobertura de 84,2 %. [`missao.jsonl`](../4-registro/rodada-3-robos/missao.jsonl), [`rodada.log`](../4-registro/rodada-3-robos/rodada.log).

| Objeto | Localizado | Confirmado | Diferença entre relatos (tolerância) |
|---|---|---|---|
| garrafa (cor vista: laranja) | 75 s, robot2 | 102 s, robot3 | 0,46 m (0,93 m) |
| cubo | 104 s, robot1 | 120 s, robot2 | 0,31 m (0,94 m) |
| urso | 183 s, robot1 | 219 s, robot3 | 0,18 m (0,91 m) |

- Saída das docas: robot2 aos 9 s, robot3 aos 17 s (um de cada vez; docas coladas).
- Volta: todos começaram aos 219 s. Acoplaram robot2 aos 294 s, robot3 aos 315 s e robot1 aos 336 s.

### 5.2 Rodada de 2 robôs e duas garrafas (16:36)

Pedido: "quero que vc encontre duas garrafas, uma delas é de plastico e a outra eu quero saber qual cor é. Encontre também um cubo mágico". Alvos: `garrafa`, `garrafa_2` e `cubo`. O urso entrou aos 199 s. O robot2 ficou fora (seção 8). [`missao.jsonl`](../4-registro/rodada-2-robos-duas-garrafas/missao.jsonl), [`rodada.log`](../4-registro/rodada-2-robos-duas-garrafas/rodada.log).

**Válida: 4 de 4 objetos concluídos e os 2 robôs acoplados em 355 s**, cobertura de 86,8 %. Essa rodada não prova os "três aos docks": serve de prova do pedido com dois objetos do mesmo tipo e das ordens do operador.

| Objeto | Localizado | Confirmado | Diferença (tolerância) |
|---|---|---|---|
| garrafa (laranja) | 61 s, robot3 | 95 s, robot1 | 0,25 m (0,86 m) |
| cubo | 112 s, robot3 | 145 s, robot1 | 0,19 m (0,95 m) |
| garrafa_2 | 122 s, robot1 | 251 s, robot3 | 0,26 m (0,86 m) |
| urso | já avistado antes pelo robot3 | 206 s, robot1 | 0,55 m (0,87 m) |

### 5.3 Tempo de decisão da LLM

Do evento `decisao_llm` (campo `segundos`), com a LLM no PC do laboratório:

| Rodada | Decisões | Mínimo | Mediana | Máximo |
|---|---|---|---|---|
| 17:24, 3 robôs | 13 | 6,3 s | 9,2 s | 22,7 s |
| 17:05, 3 robôs | 20 | 6,4 s | 13,7 s | 22,9 s |
| 16:57, 3 robôs | 7 | 6,9 s | 12,8 s | 17,8 s |
| 16:36, 2 robôs | 15 | 6,8 s | 10,7 s | 16,1 s |

- As decisões são a distribuição inicial, as revisões periódicas, a reação a cada objeto localizado ou concluído e a volta.
- Em 10/12 a mediana medida foi de 5,0 s, em outras condições ([registro](../../docs/registros/2026-12-10-latencia-llm/README.md)). Nas rodadas de 18/12, com o Nav2 dos robôs e a visão disputando o mesmo PC, ficou entre 9 e 14 s. A causa da diferença não foi medida.
- O classificador de frases do operador tem limite de 10 s. Estourou uma vez (3 robôs, aos 181 s); nas outras, levou de 3,5 a 7,0 s (`comando_classificado`).

### 5.4 Cobertura

84,2 % (3 robôs) e 86,8 % (2 robôs) dos pontos de busca, do evento `fim`. O pedido terminou antes de cobrir tudo, porque a rodada acaba quando o último objeto é confirmado e os robôs voltam.

### 5.5 Subida do ambiente

Subida das 17:20, com 3 robôs, antes da rodada de 3 robôs ([`subida.jsonl`](../4-registro/rodada-3-robos/subida.jsonl)):
- câmera ✅ nos 3, entre 25 e 28 s (driver de fábrica com prévia 640 e profundidade 640×360);
- Nav2: robot1 em 11 s, robot3 em 16 s; no robot2 a localização **não ativou nos 120 s do passo** e a rodada a ativou depois (`preparar.sh`);
- conferência de `odom`, `dock_status`, TF e visão ✅ nos 3, em 6 s.

A subida das 17:20 levou **181 s**, do container à conferência, contando os 120 s de espera do Nav2 do robot2. Em 11/12 levava de 3 a 5 min, com recuperações à mão.

### 5.6 Outras rodadas de 18/12

Todas as rodadas do dia estão na tabela do [registro](../4-registro/README.md). Além das duas acima:
- **16:57, 3 robôs** (`video_final_2`): válida, 2 de 2 (garrafa e cubo), os três acoplados em 210 s. O pedido citava 4 garrafas, um urso e um cubo, e a interpretação ficou só com a garrafa (8.2).
- **17:05, 3 robôs:** válida, 3 de 4 (garrafa_2, cubo e urso; a garrafa preta foi localizada, mas não confirmada), os três acoplados em 530 s, com 17 frases do operador.
- **15:31, 2 robôs:** válida pelo critério do enunciado, mas a única garrafa concluída era a base de uma cadeira (8.2).

## 6. Demonstração

Dois vídeos da tela do painel ([`../3-demonstracao/`](../3-demonstracao/README.md)); links: **[A PREENCHER pelo trio]**.
- `video_final_2` (4 min 30 s): o fluxo completo (docas → busca → confirmação → docas) com os 3 robôs, na rodada das 16:57.
- `video_final_1` (16 min 37 s): a rodada de 2 robôs e duas garrafas (5.2), a partir de 1 min 13 s de missão até o fim válido.

A rodada de melhor resultado, a das 17:24 (5.1), não foi filmada; o registro dela está completo.

## 7. Registro

Entrega 4: [`../4-registro/`](../4-registro/).

- [`README.md`](../4-registro/README.md): todas as rodadas do dia; das principais, a subida, as intervenções e as falhas.
- [`eventos.md`](../4-registro/eventos.md): tópicos da missão e catálogo de eventos do `.jsonl`, com receitas de leitura.
- `rodada-3-robos/`, `rodada-2-robos-duas-garrafas/` e `outras-rodadas/` (16:57, 17:05 e 15:31): `missao.jsonl` (observações, decisões da LLM com justificativa, objetos e tempos) e `rodada.log`; na das 17:24, também o `subida.jsonl`, e na das 15:31, o `visao.log`.

Rastreabilidade: a rodada de 2 robôs rodou com a árvore de trabalho; o diff salvo antes da subida (base `ca20e69`) é igual ao do `7048d13`. As de 16:57, 17:05 e 17:24 rodaram antes do commit, e nenhum arquivo do commit mudou depois das 16:27 ([detalhe](../4-registro/README.md)).

## 8. Intervenções do operador, falhas e limitações

### 8.1 Intervenções do operador (do `.jsonl`, eventos `comando` e `resposta`)

As das rodadas principais estão abaixo; as das outras rodadas, nos `missao.jsonl` delas, e as que mostram limites, em 8.2.

**Rodada de 3 robôs.** Além do pedido inicial:

| t | Frase | Resposta |
|---|---|---|
| 158 s | "busque uma garrafa preta no corredor fundo" | "garrafa já está na missão (concluido)." |
| 171 s | "adiciona à busca uma garrafa preta no corredor fundo" | LLM estourou 10 s: "A LLM não respondeu em 10 s e nada mudou" |
| 188 s | a mesma frase, repetida | "garrafa já está na missão (concluido)." |
| 242 s | "mande os robos para o corredor_meio" | recusada: nenhum robô cabe no prazo (todos voltando) |
| 297 s | "qual a cor da garrafa?" | estado geral, com "garrafa concluido (cor vista: laranja)" |

**Rodada de 2 robôs.**

| t | Frase | Resposta |
|---|---|---|
| 0 s | "Bom dia" | recusada: nenhum objeto do catálogo no pedido |
| 82 s | "Como está a busca?" | estado de cada robô e de cada objeto |
| 133 s | "Mande os dois robos para o corredor fundo" | só o robot3 foi ("pediu 2, só 1 disponível"); o robot1 estava confirmando |
| 192 s | "quero que adicione à busca o urso de pelúcia" | urso entrou como localizado (avistado pelo robot3); outro robô confirma |
| 240 s | "traga para mim uma garrafa de refrigerante" | "garrafa já está na missão (concluido)." |
| 254 s | "busque a geladeira" | recusada: só busca garrafa, bola, cubo, urso |
| 271 s | "onde está o robo 1?" | posição e ~128 s até a doca |

As frases acima são todas as do `.jsonl`. As intervenções físicas, todas antes do pedido, foram estas:
- **rodada de 2 robôs:** a 1ª tentativa não começou porque o robot3 estava fora da doca; o operador o acoplou e a subida foi repetida;
- **rodada de 3 robôs:** a tentativa das 17:18 não começou porque o robot1 estava fora da doca; o operador o acoplou antes da subida das 17:20.

Durante as duas rodadas principais, ninguém tocou nos robôs.

### 8.2 Falhas e limitações

- **B6 no robot2 (perda de `odom`, `dock_status` e TF no PC).** Ficou fora de uma subida e dentro da outra. Os contadores do kernel mostram muitos descartes UDP por buffer cheio.
  - O buffer de recepção é o padrão de 212 KB nos três robôs.
  - O robot2 descartava 16,8 % dos datagramas; robot1 e robot3, de 6 a 7 %.
  - O `create3_republisher`, que leva `odom`, `dock_status` e TF ao PC, tinha 4.945 descartes.
  - **Hipótese não testada:** aumentar `net.core.rmem_default` reduziria o B6. Causas e histórico: [spec da subida](../../specs/robos-caindo-na-subida/SPEC.md).
- **OAK-D travada.** Numa subida da tarde de 18/12, a câmera do robot3 travou ("Device likely crashed") e sumiu do `lsusb`. Reiniciar o robô por `ssh` não bastou; foi preciso desligá-lo e religá-lo.
- **Wi-Fi do robot2.** Num boot de 18/12, o `wpa_supplicant` do robot2 ficou inativo, sem nenhum evento de rede e com o relógio sem sincronizar. Religar resolveu, e o robô ficou na banda de 5 GHz.
- **Urso pouco reconhecido.** O modelo não foi treinado com ele: em 17/12, 0 de 897 quadros do robot3 com urso ≥ 0,05 e `person` no lugar. Na rodada de 3 robôs o urso rosa e branco saiu com "cor vista: preto" (a cor vem da máscara, sem conferência).
- **Garrafa falsa.** Na rodada das 15:31 (robot1 e robot2, [registro](../4-registro/outras-rodadas/15h31-garrafa-falsa/)), a base de uma cadeira saiu como `skateboard` (0,86 e 0,68), com 0,71 a 0,73 m de largura, e a "garrafa" foi "confirmada" pelo outro robô sem existir. Sem cor pedida, `skateboard` vale como garrafa (D13). Corrigido por um limite de largura de 0,30 m (`LARGURA_GARRAFA` em [`visao/comum.py`](../../visao/comum.py)). Na rodada de 2 robôs, duas caixas largas vistas como `skateboard` foram barradas por esse limite.
- **Pedido acima do enunciado.** Às 16:57 o operador pediu 4 garrafas, um urso e um cubo; às 17:05, 4 garrafas e um cubo. O enunciado fala em até 4 objetos, e o código aceita no máximo 4, com até 2 do mesmo tipo (`garrafa`, `garrafa_2`; `com_repetidos` em `missao/llm.py`). A interpretação ficou com 1 ou 2 garrafas e deixou de fora o cubo e o urso, que poderiam ter entrado. O operador acrescentou o que faltava pela conversa; às 16:57, o urso não entrou.
- **Ordem relativa a outro robô.** "mande o robo 2 para onde esta o robo 1" e "mande o robo 1 até o robo 2" (17:05) voltaram "Não há lugar chamado…": as ordens só aceitam lugares do mapa ou `x=… y=…`.
- **Segundo objeto do mesmo tipo.** "Duas garrafas" funciona no pedido inicial (`garrafa`, `garrafa_2`), mas não acrescentado durante a missão: a resposta é "garrafa já está na missão".
- **LLM lenta.** As decisões levam de 6 a 23 s (5.3). Uma frase do operador estourou os 10 s e foi preciso repeti-la.
- **Posição do objeto.** Perto de metade vem da leitura do chão, e não da profundidade (68 de 119 na rodada de 2 robôs). O chão depende de um horizonte por robô calibrado com trena, que muda quando a câmera inclina (robot2: de 270 para 225 entre 09/12 e 17/12). Detalhes e medidas: [registro da câmera](../../docs/registros/2026-12-18-driver-camera-e-quadros/README.md).
- **Quadros sem profundidade pareada:** 23 avisos de profundidade sem prévia a menos de 60 ms na rodada de 2 robôs.
- **Câmera na doca.** A câmera fica parada na doca e só entrega imagem ~14 s depois do `undock` (medido em 17/12). A rodada de 18/12 espera o 1º quadro antes do 1º ponto (5 a 6 s; 25 s para ligar a câmera na subida).
- **Robô que perde o Nav2 na rodada** fica parado, fora dela, e os outros seguem; a rodada terminaria com `fim valido=false`, porque o enunciado pede os três acoplados (E20, [registro de 15/12](../../docs/registros/2026-12-15-comandos-fim-a-fim/README.md)). Não ocorreu em 18/12.
- **Padrão de visão virou `pc` depois das rodadas.** As rodadas usaram `--visao pc` explícito. Na entrega, o padrão de `scripts/painel.sh`, `scripts/ambiente_lab.sh` e `missao/rodada.sh` passou a ser `pc`, para o comando das instruções não precisar da opção. Essa mudança não foi testada com robô.
- **Tolerância da confirmação.** O enunciado não dá o valor. O código usa um teto de 1,5 m e calcula a tolerância de cada par pelo erro estimado dos relatos (0,86 a 0,95 m nas rodadas); decisão E7 de 10/12 (`missao/config/lab.yaml`, `confirmacao.tolerancia`).
- **Medido só sem robô:** o acerto de 96,6 % do classificador de comandos (notebook, não o PC do laboratório; conjunto de 87 frases) e a latência da LLM em cenários simulados.

### 8.3 O que faríamos diferente

- **Rede dos robôs primeiro.** As quedas (B6) parecem vir da descoberta e da rede: o robô que mais descarta datagramas é o que mais cai. Medir isso cedo (descartes UDP, banda do Wi-Fi, participantes no servidor de descoberta), antes de escrever lógica de recuperação, teria poupado a subida de 3 a 5 min de 11/12 e as 5 tentativas de 17/12.
- **Profundidade desde o início.** A projeção no chão exige trena e horizonte por robô; a profundidade mede direto. Adotamos tarde, e perto de metade das posições ainda usa o chão.
- **Treinar o urso.** O modelo só foi ajustado para o cubo; o objeto surpresa dependeu da classe `teddy bear` do COCO.
- **Registro do que acontece no robô** (OAK-D, Wi-Fi) no mesmo `.jsonl` da subida, para não depender de memória.
- **Teste com robô mais cedo.** A primeira rodada com 3 robôs foi em 11/12, mas só a de 18/12 fechou o ciclo. O tempo de teste com o hardware real foi curto.
- **Ligar o segundo objeto do mesmo tipo à missão em andamento.**

## 9. Divisão do trabalho

**[A PREENCHER pelo trio: Isac, Roberto, Vidal]**
