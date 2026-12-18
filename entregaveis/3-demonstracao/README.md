# Entrega 3: demonstração completa (docas → busca → confirmação → docas)

## Vídeos

São duas gravações da tela do painel (`http://127.0.0.1:8090`) feitas no PC do laboratório em 18/12/2026. Elas mostram o mapa ao vivo, os objetos, a conversa com o operador e as decisões do coordenador, mas não o chão do laboratório. Os arquivos não estão no repositório; o `video_final_1` tem 98 MB.

[A PREENCHER pelo trio: link de cada vídeo.]

| Vídeo | Duração | O que mostra | Registro |
| --- | --- | --- | --- |
| `video_final_2.webm` | 4 min 30 s | **O ciclo completo com os 3 robôs**, na rodada das 16:57, do pedido ao último acoplamento. Válida, 2 de 2 objetos, os três acoplados aos 210 s | [`outras-rodadas/16h57-3-robos-video/`](../4-registro/outras-rodadas/16h57-3-robos-video/) |
| `video_final_1.webm` | 16 min 37 s | A rodada das 16:36 com 2 robôs e duas garrafas, a partir de 1 min 13 s de missão até "Missão encerrada (válida) em 5:54", 4 de 4. Depois, o painel parado e, no fim, a subida dos 3 robôs para a rodada das 16:57 | [`rodada-2-robos-duas-garrafas/`](../4-registro/rodada-2-robos-duas-garrafas/) |

**O que acontece no `video_final_2`** (tempos da missão, que o painel mostra como "decorrido"; no vídeo, some 52 s):

| Tempo | Etapa do enunciado | O que se vê |
| --- | --- | --- |
| antes de 0 s | Pedido | "Opa. Quero que vc busque 4 garrafas para mim. Quero saber a cor de cada uma delas. Ache também um urso de pelúcia e um cubo mágico." A resposta é "Missão iniciada. Alvos: garrafa": a interpretação deixou o urso e o cubo de fora (falha, no [relatório](../5-relatorio/relatorio-final.md), seção 8.2) |
| 0 a 24 s | Saída dos docks | Os três saem um de cada vez: robot1, robot2 aos 8 s e robot3 aos 24 s |
| 42 s | Detecção e aviso | O robot3 localiza a garrafa (laranja) |
| 58 s | Pedido do operador | "adicione a busca dois cubos mágicos": o cubo entra já localizado, porque o robot1 o tinha avistado |
| 92 s | Confirmação por outro robô | O robot3 confirma o cubo a 0,26 m do relato (tolerância de 0,87 m) |
| 116 s | Confirmação por outro robô | O robot1 confirma a garrafa a 0,47 m do relato (tolerância de 0,90 m) |
| 166 a 210 s | Retorno aos docks | Acoplam em fila: robot1, robot2 e robot3. Fim válido |

O operador também pediu uma segunda garrafa três vezes, e a resposta foi "garrafa já está na missão (em_confirmacao)".

## A rodada com o melhor resultado (17:24), sem vídeo

**18/12/2026, 17:24, laboratório, os três robôs.** Válida: 3 de 3 objetos concluídos e os três robôs acoplados em **336 s**, dentro do limite de 600 s.

| | |
| --- | --- |
| Pedido (no painel) | "busque um cubo magico e uma garrafa e um urso de pelucia" |
| Código | commit `7048d13` |
| Configuração | `missao/config/lab.yaml` (mapa `mapas/lab_20261217_editado.yaml`, sala e corredor) |
| Comando | `./scripts/painel.sh robot1 robot2 robot3 --visao pc` (hoje `--visao pc` é o padrão) |
| Registro | [`../4-registro/rodada-3-robos/`](../4-registro/rodada-3-robos/) |

**O que acontece, em ordem** (tempos desde o pedido):

| Tempo | Etapa do enunciado | O que se vê |
| --- | --- | --- |
| 0 a 17 s | Saída dos docks | O robot1 sai; o robot2 e o robot3 esperam a vez, porque as docas são coladas |
| 7 s | Busca distribuída | A LLM distribui as áreas pelo plano (`seguir_plano(todos)`) |
| 75 s | Detecção e aviso | O robot2 localiza a garrafa (laranja) |
| 87 s | Reasoning | A LLM designa o robot3 para confirmar a garrafa (`confirmar(robot3, garrafa)`) |
| 102 s | Confirmação por outro robô | O robot3 confirma a garrafa a 0,46 m do relato (tolerância de 0,93 m) |
| 104 s / 120 s | Detecção e confirmação | O robot1 localiza o cubo; o robot2 o confirma (0,31 m) |
| 183 s / 219 s | Detecção e confirmação | O robot1 localiza o urso; o robot3 o confirma (0,18 m) |
| 219 s | Retorno aos docks | Com tudo concluído, os três voltam |
| 294 a 336 s | Retorno aos docks | Acoplam em fila: robot2, robot3 e robot1. Fim válido |

Durante a rodada, o operador conversou pelo painel: pediu uma garrafa preta a mais, mandou os robôs ao corredor do meio e perguntou a cor da garrafa ([registro](../4-registro/README.md)).

**Outras rodadas:** às 16:36, com 2 robôs e **duas garrafas**, 4 de 4 objetos em 355 s, com o urso acrescentado durante a rodada (`video_final_1`); às 17:05, com 3 robôs, 3 de 4 em 530 s. Todas estão no [registro](../4-registro/README.md).

## Como repetir

Siga as [instruções](../1-codigo-e-instrucoes/README.md):
1. Os robôs nas docas, ligados há uns 5 min.
2. `./scripts/painel.sh robot1 robot2 robot3`.
3. O pedido na conversa do painel.
