# Entrega 4: registro das rodadas completas de 18/12/2026

As duas rodadas fizeram a missão inteira com o mapa todo (`missao/config/lab.yaml`): saída das docas, busca, detecção, confirmação por outro robô e retorno às docas, dentro dos 10 min. A visão roda no PC (`--visao pc`), e a estratégia é a da LLM, que decide e revisa o plano.

**Código:** commit `7048d13`. A rodada de 2 robôs rodou com a árvore de trabalho; o diff salvo antes da subida (`logs/codigo-da-rodada-20261218-162744.patch`, base `ca20e69`) é igual ao do `7048d13`. A de 3 robôs rodou antes do commit, mas nenhum dos arquivos do commit mudou depois das 16:27: a última modificação deles vai de 15:44 a 16:27.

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

## Rodada com 2 robôs e duas garrafas (16:33)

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

## Falhas e limitações vistas nas duas rodadas

- **B6 no robot2:** fora de uma subida e dentro da outra. Os contadores do kernel mostram muitos descartes UDP por buffer cheio.
  - O buffer de recepção é o padrão de 212 KB nos três robôs.
  - O robot2 descartava 16,8 % dos datagramas; o robot1 e o robot3, de 6 a 7 %.
  - O `create3_republisher`, que leva o `odom`, o `dock_status` e o TF ao PC, tinha 4.945 descartes.
  - **Hipótese não testada:** aumentar o `net.core.rmem_default` reduziria o B6.
- **O mesmo tipo durante a missão:** "duas garrafas" funciona no pedido inicial, mas não acrescentado depois.
- **Cor:** o urso rosa e branco saiu com "cor vista: preto". A pergunta "qual a cor da garrafa?" é respondida com o estado geral.
- **LLM:** uma frase esgotou os 10 s e foi preciso repeti-la. As decisões levam de 6 a 23 s com 3 robôs.
- **Profundidade:** perto de metade das posições ainda vem da leitura do chão.
