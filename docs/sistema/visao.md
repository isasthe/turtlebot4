# Visão na simulação

Os robôs simulados podem "enxergar" pela câmera em vez de ler a posição real dos alvos. A primeira versão usa um **detector por cor (HSV)**, escolhido para os objetos atuais do Gazebo: cilindros de cor lisa. YOLOE, YOLO-World e o Qwen com visão ficam para quando houver modelos realistas ou o robô real, ver [a spec](../registros/2026-12-01-spec-visao-e-ordem/DESIGN.md).

## Como rodar

```bash
./scripts/subir.sh --lidar-hz 10 --create3-hz 10 [--camera-hz 10]   # câmeras ligadas por padrão, com as imagens no RViz
./scripts/rodada.sh 'Encontre a garrafa amarela, a caixa vermelha, a mochila azul e o cone laranja'
```

Com `--sem-visao` (em `subir.sh` e em `rodada.sh`), as câmeras ficam desligadas e a percepção é a simulada.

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
- Observa **todo o catálogo**: o que não foi pedido vira avistamento (ver [comandos do operador](missao-completa.md#comandos-do-operador-durante-a-missão)).
- Dois robôs diferentes que chegam ao ponto de verificação e não veem o objeto **retiram o relato** (`retratado`): o objeto volta a `nao_encontrado`.

Parâmetros em `missao/config/maze.yaml`, seção `percepcao` (`confianca_minima`, `taxa_hz`, `deteccao`). O `maze.yaml` também cria 4 distratores no Gazebo (`simulacao.distratores`): caixas nas cores da garrafa, da mochila e da caixa, e um cilindro roxo.

## Limites conhecidos

- **Caneca branca:** o branco (V=242) fica pouco acima do chão (V=183 a 201) e do teto (V=218). Com sombra no cilindro, pode falhar; se falhar, troque a cor desse alvo.
- **Só serve a objetos de cor lisa.** Um objeto real com várias cores, ou de outra forma que não cilindro em pé, pede outro detector (ou `deteccao.proporcao` ajustada).
- A acerto no Gazebo não comprova acerto na sala: falta testar com imagens reais da OAK-D.

Relatório completo, com as rodadas no Gazebo, as medições e o que falta: [BUILD_REPORT](../registros/2026-12-01-spec-visao-e-ordem/BUILD_REPORT.md).

## Verificação (01/12/2026)

- **Verificado:** 95 testes sem simulador (`missao/test_detectores.py`, `test_percepcao.py`, `test_logica.py`, `test_ordem.py`), com imagens sintéticas montadas com as cores e os fundos medidos no Gazebo; a taxa da câmera por `ISAC_CAMERA_HZ` (xacro: 30 Hz sem a variável, N com ela); os tópicos da câmera simulada (29,4 Hz, `depth` em `32FC1` metros).
- **Verificado depois, no Gazebo (01/12, [BUILD_REPORT](../registros/2026-12-01-spec-visao-e-ordem/BUILD_REPORT.md)):** rodadas com `--visao` (4 de 4 objetos só pela imagem), limiares HSV calibrados em quadros reais do Gazebo, TF por robô, três câmeras a 10 Hz (65–75% do tempo real).

## Alcance da câmera (revisão de 02/12)

Antes, o nó de câmera não tinha limite: na rodada 4 de 01/12, as detecções iam de 0,7 a 4,9 m (mediana 2,6 m), e o erro crescia com a distância (p90 de 0,20 m até 2 m e de 0,43 m entre 3 e 4 m). Os 4 objetos saíam em ~2 min com 11% do mapa visto. Os robôs quase não se deslocavam, e as estratégias deixavam de se distinguir.

**Agora há um alcance único:** `percepcao.alcance` vale para o planejador, o avaliador, a percepção simulada e a câmera. A câmera descarta o que estiver além dele (`motivo: além do alcance` no registro). O valor é **2 m**, pela conta do robô real: um objeto de 30 cm, na imagem de preview da OAK-D (~320×240, ~55° na vertical), ocupa ~69/d pixels de altura. São ~35 px a 2 m, ~23 px a 3 m e ~15 px a 4,5 m. Abaixo de ~30 px, um detector de vocabulário aberto não confere com segurança classe e cor. **Medir no robô real** com o detector escolhido e ajustar o YAML.

A imagem Docker precisa ter sido construída depois de 01/12 (`./scripts/build.sh`) para `--camera-hz` valer; numa imagem antiga a opção é ignorada e as câmeras rodam a 30 Hz.

## Do pedido à detecção (plano)

Hoje o pedido é casado com um **catálogo fechado** (`catalogo` no YAML: id → descrição). O detector por cor procura a primeira cor da descrição. Serve à simulação, não aos objetos reais. No desafio, os objetos virão em linguagem natural e específicos ("a garrafa amarela com tampa preta"). Proposta, sem mudar o contrato `/missao/observacao`:

1. **Pedido → descrição estruturada.** A LLM devolve, para cada objeto, `{id, classe, atributos}`. Por exemplo: `{id: garrafa_amarela, classe: "bottle", atributos: {cor: "amarela", detalhe: "tampa preta"}}`. A classe vai em inglês, porque é como os detectores abertos funcionam melhor. O catálogo do YAML fica como lista de objetos conhecidos e exemplos, e não como limite.
2. **Detecção por classe:** YOLOE ou YOLO-World com as classes do pedido como vocabulário, num só nó no PC para os três robôs. Para conter CPU e Wi-Fi, vale 2–3 quadros/s por robô.
3. **Verificação de atributos só no recorte do candidato:**
   - a cor, por HSV no recorte (rápido; é o que o detector por cor já faz);
   - os detalhes ("tampa preta", "de papelão"), por pergunta sim/não a um modelo que lê imagens (o Qwen3.5-4B com `ISAC_LLM_VISAO=1`, o mesmo servidor), só quando aparece um candidato.
4. **Confiança e confirmação:** a confiança combina detector e verificação. A confirmação por outro robô continua sendo a prova; o `retratado` desfaz um falso positivo.

**O que medir antes de escolher:** acerto e falsos positivos com objetos parecidos (mesma classe e outra cor), latência por quadro com três robôs, memória junto da LLM e alcance útil (acima). **Para amanhã não é necessário**; é o trabalho de visão da semana 2.

