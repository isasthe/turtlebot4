# O que a missão publica e grava

Este documento cobre a entrega 4 (registro de observações, decisões, objetos concluídos e tempos) e o requisito 8 (supervisão numa só visão).

## Tópicos da missão

| Tópico | Tipo | Quem publica | Conteúdo |
| --- | --- | --- | --- |
| `/missao/comando` | `std_msgs/String` | painel (conversa) ou `scripts/falar.sh` | Texto livre do operador |
| `/missao/resposta` | `std_msgs/String` | coordenador | Resposta do código ou da LLM ao operador |
| `/missao/observacao` | `std_msgs/String` (JSON) | `visao/no_pc.py` | `{robo, objeto, x, y, confianca, distancia, cor}` no frame `map` |
| `/robotN/visao/deteccoes` | `std_msgs/String` (JSON) | `visao/no_pc.py` | Todas as detecções do robô, publicadas ou não, com o motivo; o painel desenha as caixas |
| `/missao/estado` | `std_msgs/String` (JSON, 1 Hz) | coordenador | `{tempo, restante, objetos, robos, cobertura, ...}`; é também o **pulso** dos vigias |
| `/missao/marcadores` | `visualization_msgs/MarkerArray` (1 Hz) | coordenador | O que o RViz desenha (simulação) |

Por robô, no namespace dele:
- **entram:** `/robotN/amcl_pose`, `/robotN/odom` e `/robotN/dock_status`;
- **câmera:** `/robotN/oakd/rgb/preview/image_raw/compressed` e `/robotN/oakd/stereo/image_raw/compressedDepth`;
- **ações que saem:** `/robotN/undock`, `/robotN/navigate_to_pose` e `/robotN/dock`.

As mensagens são `String` com JSON de propósito: mensagens próprias pediriam um pacote ament só para isso.

## Supervisão: o painel

No laboratório, a supervisão é o painel web (`painel/`, http://127.0.0.1:8090; guia em [`docs/guias/painel.md`](../../docs/guias/painel.md)). Ele mostra numa só página:
- o mapa com as poses, os pontos de busca e os objetos com o estado de cada um;
- o tempo restante;
- as decisões da LLM com a justificativa;
- a conversa com o operador.

Na simulação, o RViz (`sim/frota.rviz` e `sim/frota-visao.rviz`) mostra os mesmos marcadores de `/missao/marcadores`.

## O registro `.jsonl`

`logs/missao-AAAAMMDD-HHMMSS.jsonl` (horário UTC) tem uma linha por evento: `{"t": segundos desde o início, "evento": nome, ...campos}`. Junto dele ficam:
- `logs/painel-rodada-*.log`, a saída da rodada;
- `logs/visao-pc-*.log`, cada detecção com a fonte da distância (`profundidade` ou `chão`) e o motivo de descarte;
- `logs/ambiente-*.jsonl`, os passos da subida.

As rodadas de 18/12 estão nesta pasta: [`rodada-3-robos/`](rodada-3-robos/), [`outras-rodadas/`](outras-rodadas/) e [`rodada-2-robos-duas-garrafas/`](rodada-2-robos-duas-garrafas/).

### Catálogo de eventos

| Grupo | Eventos | Quando |
| --- | --- | --- |
| Ciclo da missão | `interpretacao`, `inicio`, `fim`, `interrompido`, `llm_aquecida` | Pedido entendido; começo; fim com `valido`, `concluidos`, `acoplados`, `cobertura` e `duracao`; queda do coordenador |
| Robô | `fase`, `busca`, `rota`, `area_seguinte`, `busca_redirecionada`, `esperando_camera`, `camera_pronta` | Mudança de fase (com a pose); ponto escolhido; rota nova; troca de área; espera pelo 1º quadro da câmera antes do 1º ponto |
| Objeto | `localizado`, `concluido`, `divergente`, `verificacao`, `chegou_para_confirmar`, `reavaliacao`, `olhar_pista`, `pista_olhada`, `alvo_removido` | Os passos da [vida de um objeto](../../docs/sistema/vida-de-uma-rodada.md#4-a-vida-de-um-objeto) |
| Avistamentos | `avistado`, `pedido_acrescentado`, `pedido_recusado` | Objeto do catálogo fora do pedido; pedido novo do operador |
| LLM | `decisao_llm` (com `segundos`, `motivos`, `justificativa` e `acoes`), `llm_indisponivel`, `regra_reserva`, `acao_recusada`, `acao_obsoleta`, `acoes_ignoradas`, `prioridade_llm` | Uma linha por consulta; falhas e recusas com o motivo |
| Operador | `comando`, `comando_classificado`, `comando_interpretado`, `resposta`, `ordem_recebida`, `ordem_aceita`, `ordem_recusada`, `ordem_concluida`, `ordem_abandonada` | Frase do operador, como foi entendida (código ou LLM), a resposta e o destino da ordem |
| Porta e docas | `porta_vez`, `porta_espera`, `porta_livre`, `porta_expirou`, `fila_saida`, `fila_doca`, `vez_de_acoplar`, `ja_fora_da_doca`, `chegada_falsa`, `doca_trocada`, `doca_tomada_suspeita`, `desacoplar_sem_resposta`, `desacoplar_sem_prova`, `acoplar_sem_resposta`, `nova_volta` | Semáforo da porta da sala, filas das docas coladas, acoplamento e desacoplamento |
| Falhas do robô | `falha`, `falha_do_robo` | Falha de navegação atribuída ao robô (recusa do Nav2 ou robô travado); na 2ª seguida, `fase` `falha` com o motivo |
| Percepção | `observacao_invalida` | Mensagem fora do contrato |

`acao_recusada` mede um **erro da LLM**: o código barrou a ação. `acao_obsoleta` é uma decisão que envelheceu durante a consulta e não conta como erro.

## Receitas de leitura

```bash
LOG=entregaveis/4-registro/rodada-3-robos/missao.jsonl
grep '"evento": "fim"' $LOG                                    # resultado
grep -E '"evento": "(localizado|concluido)"' $LOG              # achados e confirmações
grep '"evento": "decisao_llm"' $LOG                            # o que a LLM decidiu e em quantos segundos
grep -E '"evento": "(acao_recusada|llm_indisponivel)"' $LOG    # onde a LLM errou ou calou
grep -E '"evento": "(comando|resposta)"' $LOG                  # a conversa com o operador
grep '"evento": "fase"' $LOG | grep -E 'retornando|acoplad'    # a volta
```
