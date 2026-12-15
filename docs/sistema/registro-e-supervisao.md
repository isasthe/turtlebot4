# Registro e supervisão: o que a missão publica e grava

Cobre o requisito 8 (supervisão numa só visão) e a entrega 4 (registro de observações, decisões, objetos concluídos e tempos).

## Tópicos da missão

| Tópico | Tipo | Quem publica | Conteúdo |
| --- | --- | --- | --- |
| `/missao/comando` | `std_msgs/String` | `falar.py` | Texto livre do operador |
| `/missao/resposta` | `std_msgs/String` | coordenador | Resposta da LLM ou do código ao operador |
| `/missao/observacao` | `std_msgs/String` (JSON) | percepção | `{robo, objeto, x, y, confianca}` no frame `map` |
| `/missao/deteccoes` | `std_msgs/String` (JSON) | `percepcao_camera.py` | Todas as detecções, publicadas ou não (depuração) |
| `/missao/<robô>/deteccoes_imagem` | `sensor_msgs/Image` | `percepcao_camera.py` | Quadro com as caixas desenhadas, para o RViz |
| `/missao/estado` | `std_msgs/String` (JSON, 1 Hz) | coordenador | `{tempo, restante, objetos, robos, cobertura}`; também é o **pulso** dos vigias |
| `/missao/marcadores` | `visualization_msgs/MarkerArray` (1 Hz) | coordenador | O que o RViz desenha |

Por robô, no namespace dele: `/robotN/amcl_pose` (entra), ações `/robotN/undock`, `/robotN/navigate_to_pose`, `/robotN/dock` (saem) e `/robotN/dock_status`.

As mensagens são `String` com JSON de propósito: mensagens próprias pediriam um pacote ament só para isso (ver [arquitetura](arquitetura.md#nós-e-tópicos)).

## O que o RViz mostra (`sim/frota.rviz`, `sim/frota-visao.rviz`)

Os marcadores de `Ros.publicar` (`coordenador.py`):

| Marcador | Significado |
| --- | --- |
| Pontos azuis / cinza | Pontos de observação por visitar / já visitados (a cobertura) |
| Cilindro + texto `objeto: estado` | Objeto relatado, com cor por estado |
| Texto `robotN fase área` | Cada robô, na pose do `amcl_pose` |
| Esfera magenta | O destino da tarefa atual do robô |
| Placar no alto | `Restante N s \| concluídos x/y \| cobertura %` |
| Linha abaixo do placar | A última decisão da LLM, com a latência |

Mais: o mapa, as poses, os planos do Nav2 e, com câmeras, as imagens com caixas. É isso que cumpre "mapa, objetos, tempo restante e decisões numa só visão".

## O registro `.jsonl`

`logs/missao-AAAAMMDD-HHMMSS.jsonl`: uma linha por evento, `{"t": segundos desde o início, "evento": nome, ...campos}`. Junto, `logs/missao-rodada-*.log` (saída do coordenador), `logs/missao-percepcao-*.log`, `logs/percepcao-*.jsonl` (cada detecção, com o motivo de não publicar) e `logs/alvos-*.json` (posições sorteadas).

Para conferir uma rodada: `grep '"evento": "fim"'` dá a validade, os objetos concluídos, os acoplados e a duração.

### Catálogo de eventos

| Grupo | Eventos | Quando |
| --- | --- | --- |
| Ciclo da missão | `interpretacao`, `inicio`, `fim`, `interrompido` | Pedido entendido; começo; fim com `valido`, `concluidos`, `acoplados`, `cobertura`, `duracao`; queda do coordenador |
| Robô | `fase`, `busca`, `rota`, `area_seguinte`, `busca_redirecionada` | Mudança de fase (com a pose); ponto escolhido; rota nova; troca de área |
| Objeto | `localizado`, `concluido`, `divergente`, `verificacao`, `chegou_para_confirmar`, `reavaliacao`, `confirmacao_devolvida`, `retratado` | Cada passo do ciclo de [vida de um objeto](vida-de-uma-rodada.md#4-a-vida-de-um-objeto) |
| Avistamentos | `avistado`, `objeto_substituido`, `pedido_acrescentado`, `pedido_recusado` | Objeto do catálogo fora do pedido; pedido novo do operador |
| LLM | `decisao_llm` (com `segundos` e as ações), `llm_indisponivel`, `regra_reserva`, `acao_recusada`, `acao_obsoleta`, `acoes_ignoradas`, `prioridade_llm` | Uma linha por consulta; falhas e recusas com o motivo |
| Operador | `comando`, `resposta`, `ordem_recebida`, `ordem_aceita`, `ordem_recusada`, `ordem_abandonada`, `ordem_*` | Frase do operador, resposta e destino da ordem |
| Falhas do robô (15/12, E20) | `falha` de busca com `andou` (m) e `segundos`; `falha_do_robo` (`acao`, `status`, `andou`, `segundos`, `seguidas`) | Falha de navegação atribuída ao robô (recusa do Nav2 ou robô travado); na 2ª seguida, `fase` `falha` com o motivo `Nav2: …` |
| Docas | `fila_saida`, `fila_doca`, `vez_de_acoplar`, `ja_fora_da_doca`, `chegada_falsa`, `doca_trocada`, `falha` | Filas das docas coladas, chegada falsa do Nav2, acoplamento que falhou |
| Percepção | `observacao_invalida` | Mensagem fora do contrato |

`acao_recusada` mede **erro da LLM** (o código a barrou); `acao_obsoleta` é decisão que envelheceu durante a consulta e não conta como erro.

## Receitas de leitura

```bash
LOG=logs/missao-AAAAMMDD-HHMMSS.jsonl
grep '"evento": "fim"' $LOG                       # resultado
grep -E '"evento": "(localizado|concluido)"' $LOG # achados e confirmações
grep '"evento": "decisao_llm"' $LOG               # o que a LLM decidiu e em quantos segundos
grep -E '"evento": "(acao_recusada|llm_indisponivel)"' $LOG   # onde a LLM errou ou calou
grep '"evento": "fase"' $LOG | grep -E 'retornando|acoplad' # a volta
```

Mais sobre como comparar rodadas: [Como rodar: conferir o resultado](../guias/como-rodar-simulacao.md#7-conferir-o-resultado).
