# Visão na simulação

Os robôs simulados podem "enxergar" pela câmera em vez de ler a posição real dos alvos. A primeira versão usa um **detector por cor (HSV)**, escolhido para os objetos atuais do Gazebo: cilindros de cor lisa. YOLOE, YOLO-World e o Qwen com visão ficam para quando houver modelos realistas ou o robô real, ver [a spec](specs/visao-ordem/DESIGN.md).

## Como rodar

```bash
./scripts/subir.sh --lidar-hz 10 --create3-hz 10 --visao [--camera-hz 10]   # liga as câmeras e abre as imagens no RViz
./scripts/rodada.sh 'Encontre a garrafa amarela, a caixa vermelha, a mochila azul e o cone laranja' --visao
```

Sem `--visao`, nada muda: as câmeras ficam desligadas e a percepção é a simulada.

## Onde ver

| O quê | Onde |
| --- | --- |
| Imagem de cada câmera | RViz (`sim/frota-visao.rviz`), displays `câmera robotN`; tópico `/robotN/oakd/rgb/preview/image_raw` |
| Caixas e confiança desenhadas | RViz, displays `detecções robotN` (vêm **desmarcados**: marque-os depois de iniciar a rodada, quando o nó de percepção passa a publicar); tópico `/missao/robotN/deteccoes_imagem` |
| Cada detecção, publicada ou não | `logs/percepcao-<data>.jsonl` (robo, objeto, caixa, confianca, profundidade_m, x, y, t_sim, detector, publicada, motivo) |
| O que o coordenador fez com elas | `logs/missao-*.jsonl`: `localizado`, `concluido`, `avistado`, `retratado` |

## Como o detector decide

- A cor vem da **descrição do catálogo**: a primeira cor citada ("garrafa **amarela** com tampa preta" → amarelo). Faixas HSV em `missao/detectores.py`.
- Descarta o que não tem o tamanho (`area_minima`, `area_maxima`) nem a proporção altura/largura de um cilindro em pé. Isso derruba uma caixa da mesma cor do alvo.
- A confiança sobe com a área e com o preenchimento da caixa. Abaixo de `percepcao.confianca_minima` a detecção vai só para o registro.
- A posição vem da mediana da profundidade no miolo da caixa, convertida para o mapa pelo TF do próprio robô.
- Observa **todo o catálogo**: o que não foi pedido vira avistamento (ver [comandos do operador](missao.md#comandos-do-operador-durante-a-missão)).
- Dois robôs diferentes que chegam ao ponto de verificação e não veem o objeto **retiram o relato** (`retratado`): o objeto volta a `nao_encontrado`.

Parâmetros em `missao/config/maze.yaml`, seção `percepcao` (`confianca_minima`, `taxa_hz`, `deteccao`). O `maze.yaml` também cria 4 distratores no Gazebo (`simulacao.distratores`): caixas nas cores da garrafa, da mochila e da caixa, e um cilindro roxo.

## Limites conhecidos

- **Caneca branca:** o branco (V=242) fica pouco acima do chão (V=183 a 201) e do teto (V=218). Com sombra no cilindro, pode falhar; se falhar, troque a cor desse alvo.
- **Só serve a objetos de cor lisa.** Um objeto real com várias cores, ou de outra forma que não cilindro em pé, pede outro detector (ou `deteccao.proporcao` ajustada).
- A acerto no Gazebo não comprova acerto na sala: falta testar com imagens reais da OAK-D.

Relatório completo, com as rodadas no Gazebo, as medições e o que falta: [BUILD_REPORT](specs/visao-ordem/BUILD_REPORT.md).

## Verificação (01/12/2026)

- **Verificado:** 95 testes sem simulador (`missao/test_detectores.py`, `test_percepcao.py`, `test_logica.py`, `test_ordem.py`), com imagens sintéticas montadas com as cores e os fundos medidos no Gazebo; a taxa da câmera por `ISAC_CAMERA_HZ` (xacro: 30 Hz sem a variável, N com ela); os tópicos da câmera simulada (29,4 Hz, `depth` em `32FC1` metros).
- **Não verificado:** rodada com `--visao` no Gazebo, os limiares HSV em quadros reais, a velocidade com três câmeras ligadas e o TF por robô com a câmera rodando.
