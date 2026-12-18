# Entrega 3: demonstração completa (docas → busca → confirmação → docas)

## A rodada escolhida como prova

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

**Rodada de apoio:** 16:33, com 2 robôs e **duas garrafas**: 4 de 4 objetos em 355 s, com o urso acrescentado durante a rodada ([registro](../4-registro/rodada-2-robos-duas-garrafas/)).

## Vídeo

[A PREENCHER pelo trio: link do vídeo da rodada, com o laboratório e a tela do painel.]

## Como repetir

Siga as [instruções](../1-codigo-e-instrucoes/README.md):
1. Os robôs nas docas, ligados há uns 5 min.
2. `./scripts/painel.sh robot1 robot2 robot3`.
3. O pedido na conversa do painel.
