# Entrega 4: registro das rodadas de 18/12/2026

## Todas as rodadas do dia

Horário do pedido (hora de Brasília). "Válida" é o critério do enunciado: os robôs da rodada acoplados dentro dos 10 min.

| Pedido | Robôs | Alvos interpretados | Concluídos | Duração | Válida | Registro |
| --- | --- | --- | --- | --- | --- | --- |
| 13:59 | robot1, robot3 | cubo, garrafa, urso | cubo, garrafa | 520 s | sim | não incluído: código anterior às correções da tarde |
| 15:31 | robot1, robot2 | cubo, garrafa, urso | garrafa, **falsa** (base de cadeira) | 534 s | sim, mas com objeto falso | [`outras-rodadas/15h31-garrafa-falsa/`](outras-rodadas/15h31-garrafa-falsa/) |
| 15:54 | robot1, robot3 | garrafa, cubo, urso | — | — | interrompida | não incluído |
| 16:36 | robot1, robot3 | garrafa, garrafa_2, cubo (+ urso) | os 4 | 355 s | sim | [`rodada-2-robos-duas-garrafas/`](rodada-2-robos-duas-garrafas/), `video_final_1` |
| 16:57 | os 3 | garrafa (+ cubo) | os 2 | 210 s | sim | [`outras-rodadas/16h57-3-robos-video/`](outras-rodadas/16h57-3-robos-video/), `video_final_2` |
| 17:05 | os 3 | garrafa, garrafa_2 (+ cubo, + urso) | garrafa_2, cubo, urso | 530 s | sim | [`outras-rodadas/17h05-3-robos/`](outras-rodadas/17h05-3-robos/) |
| 17:17 | os 3 | garrafa, garrafa_2 | — | 5 s | interrompida pelo operador | não incluído |
| 17:24 | os 3 | cubo, garrafa, urso | os 3 | 336 s | sim | [`rodada-3-robos/`](rodada-3-robos/) |

"(+ x)" é um objeto acrescentado pelo operador durante a rodada. As tentativas de 12:54, 13:58 e 16:52 terminaram antes do pedido.

## As rodadas principais

As rodadas das 17:24 e das 16:36 fizeram a missão inteira com o mapa todo (`missao/config/lab.yaml`): saída das docas, busca, detecção, confirmação por outro robô e retorno às docas, dentro dos 10 min. A visão roda no PC (`--visao pc`), e a estratégia é a da LLM, que decide e revisa o plano.

**Código:** commit `7048d13`. A rodada de 2 robôs rodou com a árvore de trabalho; o diff salvo antes da subida (`logs/codigo-da-rodada-20261218-162744.patch`, base `ca20e69`) é igual ao do `7048d13`. As de 16:57, 17:05 e 17:24 rodaram antes do commit, mas nenhum dos arquivos do commit mudou depois das 16:27: a última modificação deles vai de 15:44 a 16:27. A das 15:31 rodou com código anterior, sem o limite de largura da garrafa.

**O que cada evento do `.jsonl` significa:** [eventos.md](eventos.md).

**Como foi subido:** `./scripts/painel.sh robot1 robot2 robot3 --visao pc`, com o pedido digitado na conversa do painel (http://127.0.0.1:8090).

## Rodada com os 3 robôs (17:24): a prova da demonstração

Pedido: "busque um cubo magico e uma garrafa e um urso de pelucia". Os alvos viraram `cubo`, `garrafa` e `urso`.

**Resultado:** válida, **3 de 3 objetos concluídos, os 3 robôs acoplados em 336 s** (limite de 600 s), com 84,2 % de cobertura dos pontos de busca.

| Objeto | Localizado | Confirmado | Diferença entre os dois relatos (tolerância) |
| --- | --- | --- | --- |
| garrafa (cor vista: laranja) | 75 s, robot2 | 102 s, robot3 | 0,46 m (0,93 m) |
| cubo | 104 s, robot1 | 120 s, robot2 | 0,31 m (0,94 m) |
| urso | 183 s, robot1 | 219 s, robot3 | 0,18 m (0,91 m) |

- **Saída:** um robô de cada vez, porque as docas são coladas (`FILA_SAIDA`). O robot2 saiu aos 9 s e o robot3 aos 17 s. Cada um recebeu o 1º ponto depois do 1º quadro da câmera.
- **Volta:** todos começaram a voltar aos 219 s, quando o último objeto foi concluído. O robot2 acoplou aos 294 s, o robot3 aos 315 s e o robot1 aos 336 s.
- **Decisões da LLM:** 13, de 6 a 23 s cada. São a distribuição inicial, as revisões periódicas, a reação a cada objeto localizado ou concluído e a volta de todos.
- **Intervenções do operador:**
  - "busque uma garrafa preta no corredor fundo", repetida duas vezes como "adiciona à busca…". A resposta foi "garrafa já está na missão (concluido)": durante a missão, o pedido de um segundo objeto do mesmo tipo não é aceito. Uma das tentativas esgotou os 10 s da LLM, e nada mudou.
  - "mande os robos para o corredor_meio", aos 242 s. Foi recusada porque todos estavam voltando, depois de concluir tudo.
  - "qual a cor da garrafa?". Veio o estado geral, que inclui "garrafa concluido (cor vista: laranja)".
- **Subida (17:20):** câmera ✅ nos 3, entre 25 e 28 s.
  - Nav2: robot1 ✅ em 11 s, robot3 ✅ em 16 s. No robot2, a localização não ativou nos 120 s do passo; a rodada a ativou (`preparar.sh`: "robot2 com Nav2 ativo").
  - Conferência (`odom`, `dock_status`, TF e visão) ✅ nos 3.
  - A subida anterior, das 17:18, não iniciou a rodada porque o robot1 estava fora da doca.

Arquivos em [`rodada-3-robos/`](rodada-3-robos/): [`missao.jsonl`](rodada-3-robos/missao.jsonl) (registro da missão), [`rodada.log`](rodada-3-robos/rodada.log) (saída da rodada) e [`subida.jsonl`](rodada-3-robos/subida.jsonl) (passos da subida).

## Rodada com 2 robôs e duas garrafas (16:36)

O robot2 ficou fora por B6: o `odom`, o `dock_status` e o TF dele não chegavam ao PC. A primeira tentativa não começou porque o robot3 estava fora da doca. Depois que ele foi acoplado, a subida foi repetida, e só o que estava com ❌ foi refeito.

Pedido: "quero que vc encontre duas garrafas, uma delas é de plastico e a outra eu quero saber qual cor é. Encontre também um cubo mágico". Os alvos viraram `garrafa`, `garrafa_2` e `cubo`, e a resposta avisou que "plástico" não é uma cor detectável. O urso entrou durante a missão.

**Resultado:** válida, **4 de 4 objetos concluídos, os 2 robôs acoplados em 355 s**, com 86,8 % de cobertura.

| Objeto | Localizado | Confirmado | Diferença (tolerância) |
| --- | --- | --- | --- |
| garrafa (laranja) | 61 s, robot3 | 95 s, robot1 | 0,25 m (0,86 m) |
| cubo | 112 s, robot3 | 145 s, robot1 | 0,19 m (0,95 m) |
| garrafa_2 | 122 s, robot1 | 251 s, robot3 | 0,26 m (0,86 m) |
| urso (pedido aos 199 s) | já avistado antes pelo robot3 | 206 s, robot1 | 0,55 m (0,87 m) |

- **Espera pela câmera:** cada robô esperou entre 5 e 6 s pelo 1º quadro antes do 1º ponto.
- **Decisões da LLM:** 15, de 7 a 16 s cada, entre elas `confirmar(robot1, cubo)` e `buscar(robot3, juncao)`.
- **Intervenções do operador:**
  - "Bom dia", recusado porque não pedia nenhum objeto;
  - "Como está a busca?", respondida com o estado de cada robô e de cada objeto;
  - "Mande os dois robos para o corredor fundo": "robot3 vai para corredor_fundo (pediu 2, só 1 disponível)", porque o robot1 estava confirmando;
  - "quero que adicione à busca o urso de pelúcia";
  - "traga para mim uma garrafa de refrigerante": "garrafa já está na missão (concluido)";
  - "busque a geladeira": "Não consigo detectar geladeira: só busco garrafa, bola, cubo, urso";
  - "onde está o robo 1?", respondida com a posição e o tempo até a doca.
- **Visão:** 51 posições vieram da profundidade e 68 da leitura do chão (reserva). Houve 23 avisos de profundidade sem prévia a menos de 60 ms. Duas caixas largas, vistas como `skateboard`, foram barradas como garrafa pela largura.

Arquivos em [`rodada-2-robos-duas-garrafas/`](rodada-2-robos-duas-garrafas/): [`missao.jsonl`](rodada-2-robos-duas-garrafas/missao.jsonl) e [`rodada.log`](rodada-2-robos-duas-garrafas/rodada.log).

## Outras rodadas da tarde

Mesmo código e mesma subida pelo painel. Os alvos interpretados e os tempos estão na tabela do início.

- **16:57, os 3 robôs, `video_final_2`.** Pedido: "Opa. Quero que vc busque 4 garrafas para mim. Quero saber a cor de cada uma delas. Ache também um urso de pelúcia e um cubo mágico." A interpretação ficou só com `garrafa`. O cubo entrou aos 58 s, quando o operador pediu "dois cubos mágicos" e o robot1 já o tinha avistado; o urso ficou de fora.
  - garrafa (laranja): localizada pelo robot3 aos 42 s, confirmada pelo robot1 aos 116 s (0,47 m; tolerância 0,90 m);
  - cubo: avistado pelo robot1, confirmado pelo robot3 aos 92 s (0,26 m; 0,87 m);
  - acoplados aos 166 s (robot1), 194 s (robot2) e 210 s (robot3); 7 decisões da LLM; 47,4 % de cobertura.
  - Os três pedidos de "outra garrafa" foram respondidos com "garrafa já está na missão", e o 1º pedido dos cubos esgotou os 10 s da LLM.
- **17:05, os 3 robôs.** Pedido: "quero que busque uma garrafa preta, uma garrafa amarela e outras duas garrafas, sendo entao 4 garrafas para encontrar. Busque também um cubo mágico." Alvos: `garrafa` e `garrafa_2`; o operador acrescentou o cubo (34 s) e o urso (49 s).
  - garrafa_2 (laranja): robot2 aos 48 s, confirmada pelo robot3 aos 69 s (0,13 m; 0,91 m);
  - cubo: robot3 aos 104 s, confirmado pelo robot1 aos 148 s (0,16 m; 0,90 m);
  - urso: robot1 aos 181 s, confirmado pelo robot2 aos 206 s (0,19 m; 0,89 m);
  - a garrafa preta foi localizada pelo robot3 aos 46 s e de novo pelo robot2 aos 318 s, mas não foi confirmada;
  - acoplados aos 435 s (robot2), 467 s (robot3) e 530 s (robot1); 20 decisões da LLM; 89,5 % de cobertura.
  - 17 frases do operador. As ordens relativas a outro robô ("mande o robo 2 para onde esta o robo 1", "mande o robo 1 até o robo 2") não foram entendidas: "Não há lugar chamado…". "busque um computador" foi recusada (fora do catálogo).
- **15:31, robot1 e robot2: a garrafa falsa.** A base de uma cadeira saiu como `skateboard` (0,86 e 0,68), com 0,71 a 0,73 m de largura, aos 11 s. Sem cor pedida, `skateboard` vale como garrafa. O robot2 a "confirmou" aos 59 s, e a rodada fechou válida com só essa garrafa. Daí veio o limite de largura de 0,30 m (`LARGURA_GARRAFA`, em `visao/comum.py`), que nas rodadas seguintes barrou as caixas largas. O [`visao.log`](outras-rodadas/15h31-garrafa-falsa/visao.log) traz cada detecção com o motivo.

Cada pasta tem o `missao.jsonl` e o `rodada.log`; a das 15:31 tem também o `visao.log`.

## Falhas e limitações vistas nas rodadas

- **B6 no robot2:** fora de uma subida e dentro da outra. Os contadores do kernel mostram muitos descartes UDP por buffer cheio.
  - O buffer de recepção é o padrão de 212 KB nos três robôs.
  - O robot2 descartava 16,8 % dos datagramas; o robot1 e o robot3, de 6 a 7 %.
  - O `create3_republisher`, que leva o `odom`, o `dock_status` e o TF ao PC, tinha 4.945 descartes.
  - **Hipótese não testada:** aumentar o `net.core.rmem_default` reduziria o B6.
- **O mesmo tipo durante a missão:** "duas garrafas" funciona no pedido inicial, mas não acrescentado depois.
- **Cor:** o urso rosa e branco saiu com "cor vista: preto". A pergunta "qual a cor da garrafa?" é respondida com o estado geral.
- **LLM:** uma frase esgotou os 10 s e foi preciso repeti-la. As decisões levam de 6 a 23 s com 3 robôs.
- **Profundidade:** perto de metade das posições ainda vem da leitura do chão.
- **Pedido acima do enunciado** (mais de 4 objetos, ou mais de 2 do mesmo tipo), às 16:57 e às 17:05: a interpretação ficou com 1 ou 2 garrafas e deixou o cubo e o urso de fora, e o operador teve de acrescentá-los.
- **Ordens relativas a outro robô** ("para onde está o robô 1") não são entendidas; só lugares do mapa ou `x=… y=…`.
- **Garrafa falsa** às 15:31, antes do limite de largura.
