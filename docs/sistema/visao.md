# Visão na simulação

Os robôs simulados podem "enxergar" pela câmera em vez de ler a posição real dos alvos. Desde 02/12, o mundo padrão (`missao/config/maze.yaml`) tem **objetos reais do Gazebo Fuel** e o detector **YOLOE + cor**. O detector por cor (HSV) sobre cilindros e caixas de cor lisa continua como modo próprio (`maze-primitivas.yaml`).

## Três modos, para testar cada peça separada

| `--detector` | Mundo | O que faz | Para que serve |
| --- | --- | --- | --- |
| `hsv` (ou `cor`) | primitivas (`maze-primitivas.yaml`) | Só a cor dita no catálogo, com o filtro de forma, como antes | Linha de base e regressão; não serve a objetos reais |
| `yoloe` | Fuel (`maze.yaml`) | Só a classe ("fire hydrant"), sem conferir a cor | Medir o que o YOLOE acerta sozinho |
| `yoloe_hsv` (padrão) | Fuel (`maze.yaml`) | Classe pelo YOLOE e cor por HSV **só nos pixels da máscara** | O modo da missão |

Os alvos e distratores do `maze.yaml` (todos do Fuel, licença CC0 ou CC-BY 4.0, exceto a caixa vermelha primitiva). A escolha saiu da [fase 0 de 02/12](../registros/2026-12-02-visao-objetos-testes/RELATORIO.md):

| Alvo (catálogo) | Frase no YOLOE | Cor conferida | Por quê |
| --- | --- | --- | --- |
| hidrante vermelho | `fire hydrant` | vermelho | o mais bem reconhecido (0,8–0,9). Com "red fire hydrant", o extintor virava hidrante |
| caixa de papelão marrom | `brown cardboard box` | marrom | 100% a 1–2 m, com a frase longa e 640 px |
| extintor de incêndio vermelho | `red fire extinguisher` | vermelho | 100% a 1,5–2 m; a 1 m vira "cone" |
| cone de sinalização listrado | `orange and white traffic cone` | nenhuma | o cone do Fuel é branco com faixas salmão pálidas: não há cor para o HSV conferir |

| Distrator | O que testa |
| --- | --- |
| mochila vermelha | vermelha, outra classe. **Na missão, de outros ângulos, virou "extintor" e "hidrante"** |
| caixa vermelha (primitiva) | vermelha, forma de caixa |
| mochila azul, cones azul e amarelo (mini, 10 cm), cadeira | objetos quaisquer: nenhum foi detectado como alvo |

A mochila saiu dos alvos: nenhuma das 5 mochilas do Fuel testadas (malha 3D ou escaneada) é reconhecida pelo YOLOE nesta renderização.

Os alvos são sorteados a cada rodada; os distratores ficam nas posições fixas do YAML.

## Como rodar

```bash
./scripts/build.sh                 # uma vez: a imagem passa a ter PyTorch (CPU) e Ultralytics
./scripts/baixar_visao.sh          # uma vez: modelos do Fuel e pesos do YOLOE, num container avulso
./scripts/subir.sh --lidar-hz 10 --create3-hz 10 --camera-hz 10
./scripts/rodada.sh 'Encontre o hidrante vermelho, a caixa de papelão marrom, o extintor vermelho e o cone de sinalização'
./scripts/rodada.sh '…' --detector yoloe                      # só a classe
./scripts/rodada.sh 'Encontre a garrafa amarela, a caixa vermelha, a mochila azul e o cone laranja' --detector hsv
```

Com `--sem-visao` (em `subir.sh` e em `rodada.sh`), as câmeras ficam desligadas e a percepção é a simulada. A troca de modo na mesma simulação tira do Gazebo os objetos do outro modo.

**Medir sem rodar a missão:** grave quadros com `percepcao_camera.py … --salvar-quadros logs/quadros` e compare os modos com `python3 missao/medir_detector.py missao/config/maze.yaml logs/quadros --detectores yoloe yoloe_hsv --anotar`. O script mostra o que cada modo achou e a latência p50 e p90.

## Onde ver

| O quê | Onde |
| --- | --- |
| Imagem de cada câmera | RViz (`sim/frota-visao.rviz`), displays `câmera robotN`; tópico `/robotN/oakd/rgb/preview/image_raw` |
| Caixas, contorno da máscara e confiança desenhados | RViz, displays `detecções robotN` (vêm **desmarcados**: marque-os depois de iniciar a rodada, quando o nó de percepção passa a publicar); tópico `/missao/robotN/deteccoes_imagem` |
| Cada detecção, publicada ou não | `logs/percepcao-<data>.jsonl` (robo, objeto, caixa, confianca, fracao_cor, profundidade_m, x, y, t_sim, detector, ms, publicada, motivo) |
| O que o coordenador fez com elas | `logs/missao-*.jsonl`: `localizado`, `concluido`, `avistado`, `retratado` |

## Como o detector decide

**`yoloe` e `yoloe_hsv`** (`DetectorYoloe` em `missao/detectores.py`, parâmetros em `percepcao.yoloe`):

- O YOLOE (`yoloe-11s-seg`, CPU, `imgsz` 640) recebe como vocabulário as frases em inglês de `percepcao.yoloe.classes` (id do catálogo → frase). Devolve caixa, confiança e **máscara**. A 320 px, que é o tamanho da câmera, e com frases curtas ("cardboard box"), quase nada passava de 0,25.
- No `yoloe_hsv`, a cor vem da descrição do catálogo, como no HSV. Conta-se a fração dos pixels da máscara nessa cor (`fracao_cor`). Abaixo de `fracao_cor_minima` (0,3), a detecção é descartada. A confiança é a do YOLOE vezes min(1, fração / `fracao_cor_cheia`).
- No `yoloe`, a `fracao_cor` vai para o registro, mas não filtra.
- O que toca a borda **lateral** é descartado, porque o corte desvia o rumo. Corte em cima ou embaixo vale: um hidrante a 1 m sempre passa do topo.
- A posição vem do **centróide da máscara** e da **mediana da profundidade na máscara erodida**, em vez do miolo da caixa. Isso importa em objetos irregulares, como o hidrante e o cone.

**`hsv`** (`DetectorCor`):

- A cor vem da **descrição do catálogo**: a primeira cor citada ("garrafa **amarela** com tampa preta" → amarelo). Faixas HSV em `missao/detectores.py`.
- Descarta o que não tem o tamanho (`area_minima`, `area_maxima`) nem a proporção altura/largura de um cilindro em pé. Isso derruba uma caixa da mesma cor do alvo.
- A confiança sobe com a área e com o preenchimento da caixa.

**Comum aos modos:**

- Abaixo de `percepcao.confianca_minima` (0,35 no `maze.yaml`, ainda provisório; 0,5 nas primitivas), a detecção vai só para o registro.
- Observa **todo o catálogo**: o que não foi pedido vira avistamento (ver [comandos do operador](missao-completa.md#comandos-do-operador-durante-a-missão)).
- Dois robôs diferentes que chegam ao ponto de verificação e não veem o objeto **retiram o relato** (`retratado`): o objeto volta a `nao_encontrado`.

A configuração usa herança: `maze-primitivas.yaml` tem `base: maze.yaml` e troca só o catálogo, a simulação e o detector. A `percepcao` é mesclada um nível.

**Calibrado na fase 0 (02/12):**
- o vermelho a partir de V 25, porque os modelos do Fuel renderizam escuros;
- o marrom, com fração 0,95 na caixa;
- 640 px e 2 quadros/s por robô: ~150 ms por quadro na bancada, 194–260 ms na missão com a CPU dividida. **Desde 03/12, 1 quadro/s** (`percepcao.taxa_hz`): a 2 q/s a percepção ocupava ~3,7 núcleos e a simulação caía a 43% do tempo real neste notebook.

**Ainda em aberto:**
- `confianca_minima` (0,35);
- a CPU disputada com a LLM e o Gazebo: as decisões da LLM dobraram de tempo na primeira rodada;
- a mochila vermelha confundida com o extintor e o hidrante na missão.

## Limites conhecidos

- **Caneca branca:** o branco (V=242) fica pouco acima do chão (V=183 a 201) e do teto (V=218). Com sombra no cilindro, pode falhar; se falhar, troque a cor desse alvo.
- **O HSV só serve a objetos de cor lisa.** Por isso os objetos reais usam o YOLOE; a cor ainda é a única verificação de atributo (nada de "tampa preta").
- O acerto no Gazebo não comprova acerto na sala. Os testes com a OAK-D real usam outro modelo ([abaixo](#modelo-próprio-dentro-da-oak-d-do-robô-real-0712)); o YOLOE ainda não foi medido dentro da missão real.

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

## Detecções perdidas por TF atrasado (03/12)

**Sintoma:** numa rodada com a CPU sobrecarregada (simulação a 33% do tempo real), o robot1 ficou de frente para o cone e "não o viu". O YOLOE **detectou** o cone (confiança 0,38–0,39, acima do mínimo de 0,35), mas a detecção foi descartada com `TF: Lookup would require extrapolation into the future`. Foram 15 de 36 detecções da rodada, entre cone, hidrante e extintor. Registro: `logs/percepcao-20261204-005932.jsonl`.

**Causa:** o nó pedia a transformação câmera → `map` no instante exato da imagem. Com a máquina cheia, o `map → odom` do AMCL chegava 1–7 s atrasado. Nos robôs reais, com o TF pelo Wi-Fi, pode acontecer o mesmo.

**Correção (`percepcao_camera.transformacao_no_mapa`):**
- se a busca exata falha, ancora no `odom`: odom → câmera no instante da imagem e map → odom o mais recente, que muda devagar;
- se nem assim o TF do robô chegou, a detecção fica pendente e é tentada de novo por até 3 s, em vez de descartada.

**Segunda parte (03/12, à noite):** numa rodada a 53% do tempo real, o YOLOE levou ~3 s por imagem (mediana) e, enquanto trabalhava, o nó não recebia o TF nem as imagens novas. Cada robô tinha uma imagem analisada a cada ~9 s, e os robôs passavam pelos objetos sem que nenhuma imagem daquele momento fosse vista. Agora:
- o TF e o `camera_info` chegam num grupo de callbacks próprio, numa segunda thread (`MultiThreadedExecutor`), sem esperar o detector;
- imagens que ficaram mais de 1,5 s (simulados) na fila são puladas, em vez de analisadas atrasadas.

Medido ao vivo na mesma simulação: **0,42 imagem analisada por segundo de relógio por robô**, ~0,84 por segundo simulado (o alvo é 1), contra ~0,1 antes.

**Medição ao vivo** (40 s, três câmeras, mesma simulação lenta): a busca antiga falhou em 34 de 446 imagens (7,6%); a ancorada, em 5 (~1%), fora as 3 do arranque. Teste: `test_percepcao.py::test_tf_atrasado_ancora_no_odom`. **Ainda falta uma rodada completa com a correção.**

## Modelo próprio dentro da OAK-D do robô real (07/12)

O YOLO11n treinado em [treino_visao](../../treino_visao/como-rodar.md) roda no chip da câmera. A Raspberry publica em `/robotN/visao/deteccoes` (JSON) a classe, a confiança, a caixa em pixels e a fração de uma cor na caixa (`confere` a partir de 0,30). **Sem distância**, pelo [limite de energia da USB](../laboratorio/rede-e-docas-da-frota.md#rede-neural-dentro-da-câmera-limite-de-energia-da-usb). Ainda não está ligado ao coordenador.

**Converter** (uma vez por modelo): em tools.luxonis.com, YOLO11, RVC2, entrada 640, 6 shaves (um `.pt` enxuto por `strip_optimizer` fica com ~5,5 MB). No `.json` baixado, ajustar: `model` para `{"model_name": "/home/ubuntu/isac_visao/<nome>.blob", "zoo": "path"}`; `mappings.labels` com os nomes do `.pt` (o site grava os do COCO, sem `rubiks_cube` na 78); `nn_config.confidence_threshold` 0,10 (o menor dos limiares por classe). Os arquivos ficam em `treino_visao/pesos/oakd/robo/` (fora do Git) como `ep30` e `final`.

**Rodar** (copiar uma vez para `~/isac_visao/` no robô: `.blob`, `.json`, `visao/carregar_modelo.sh`, `visao/no_camera.py` e `missao/detectores.py`):

```bash
cd ~/isac_visao && ./carregar_modelo.sh ep30          # ou final
source /etc/turtlebot4/setup.bash; export ROS_SUPER_CLIENT=True
python3 no_camera.py --ros-args -r __ns:=$ROBOT_NAMESPACE -p modelo:=$HOME/isac_visao/ep30.json -p cor:=preta
ros2 topic echo $ROBOT_NAMESPACE/visao/deteccoes       # em outro terminal, com o mesmo source
./carregar_modelo.sh original                          # ao terminar: driver de fábrica
```

**Fidelidade** (`robot3`, `ep30`, um quadro com cadeiras e tela): câmera e `.pt` no notebook deram as mesmas 5 detecções, com confiança a no máximo 0,02 e caixas a no máximo 2 px.

**Cena de teste** (`robot1`, garrafa preta, garrafa vermelha e cubo no chão, ~15 s por medição):

| Objeto | `fase1_ep30` | `versao2_final_ep40` |
| --- | --- | --- |
| Garrafa preta | 100% dos quadros, 0,81 | 100% dos quadros, 0,83 |
| Garrafa vermelha | não detectada | não detectada |
| Cubo | 21 a 39% dos quadros, 0,27 a 0,29 | não detectado |

- **Cor:** na garrafa preta, `preta` deu 0,77–0,78 (confere) e `vermelha` 0,00 (rejeita). O nó só avalia o que o modelo detecta: não recupera objeto perdido. Cadeiras escuras e uma tela também passam como `preta`, então a classe continua decidindo o objeto.
- **Taxa:** 10 detecções/s na câmera (`robot3`); o nó de cor publicou 6 a 7/s (`robot1`).
- **Recomendado:** `ep30` para os objetos do laboratório (foi o único que viu o cubo), mesmo um pouco abaixo do limite de mAP no COCO fixado no treino.
- **Falha conhecida:** descarregar o driver do nosso container terminou em falha de segmentação (`robot1`); por isso o script encerra o container inteiro.
- **Não testado:** cubo a 0,5, 1 e 2 m na câmera, funcionamento longo, urso e bola, cor vermelha confirmando uma garrafa detectada.

### Limiar por classe (07/12, `robot1`, `ep30`)

A câmera descarta o que fica abaixo de `confidence_threshold`; por isso a medição usou 0,05. Cerca de 20 s por posição. Valores: parte dos quadros em que o objeto passa do limiar.

| Objeto e posição | ≥0,10 | ≥0,15 | ≥0,20 | ≥0,25 | Mediana |
| --- | --- | --- | --- | --- | --- |
| Cubo, 0,5 m, face colorida | 100% | 100% | 100% | 100% | 0,78 |
| Cubo, 1 m, face colorida | 95% | 95% | 95% | 95% | 0,87 |
| Cubo, 2 m, face colorida | 100% | 100% | 100% | 100% | 0,71 |
| Cubo, 2 m, face quase branca | 100% | 72% | 21% | 0% | 0,17 |
| Garrafa vermelha, 0,5 m no chão | 100% | 99% | 90% | 82% | 0,34 |
| Garrafa vermelha, em cima da mesa | 100% | 98% | 91% | 69% | |
| Garrafa vermelha, 1 e 2 m no chão | 0% | 0% | 0% | 0% | sem caixa de `bottle` |

- **Falsos positivos** (405 quadros, 5 cenas): nenhum `rubiks_cube`; `bottle` falsa em um quadro de três cenas, com no máximo 0,17.
- **Adotado em `visao/no_camera.py`:** `rubiks_cube` 0,10, `bottle` 0,20 e as demais 0,25 (não medidas).
- **Limites:** uma sala, um ponto de vista, sem outros objetos muito coloridos. A garrafa vermelha no chão só é vista de perto; na mesa ela apareceu pequena e foi vista, então ângulo ou fundo também pesam.

## Posição pela projeção no chão (07/12, `robot1`)

Todos os objetos da prova ficam no chão (confirmado com o coordenador em 07/12). Assim, a linha de baixo da caixa dá a distância, sem profundidade, com o modelo na câmera.

```text
frente (m)  = 220 / (v_base − 313)            # 220 = focal 894 px × altura da câmera 0,246 m
lateral (m) = (u_centro − 321) × frente / 894  # negativo = esquerda
```

Pixels na imagem 640×640 da rede. Origem: o chão abaixo da lente; `frente` vai até a face do objeto voltada para a câmera.

- **Calibração:** cubo de 5 cm a 1 m (base na linha 533) e a 2 m (423). Focal 894 px e horizonte 313 (0,7° de inclinação; o TF informa 0,55°, e 24,6 cm de altura).
- **Não usar o `camera_info` da prévia:** informa focal de 512 px.
- **Teste às cegas** (um ponto fora do ajuste): calculado 1,23 m, medido 1,17 m (erro de 6 cm); lateral calculado 28 cm à esquerda, não medido. Cubo em 112 de 112 quadros.
- **Alcance mínimo:** abaixo de ~67 cm a base sai da imagem (a 0,5 m só o topo do cubo aparece, e ele continua detectado). Caixa que encosta na borda de baixo (`v_base` ≥ 639) não serve para posição.
- **Sensibilidade:** a 2 m, 1 px na base vale ~1,8 cm.
- **Não verificado:** precisão lateral, garrafa e outros objetos, outros robôs (a inclinação pode diferir), robô em movimento.

### Opções para a posição, e a decisão (07/12)

**Seguimos com a A, por enquanto.** B e C ficam como alternativas.

| Opção | Modelo | Distância | Medido | Pesa contra | Situação |
| --- | --- | --- | --- | --- | --- |
| **A. Projeção no chão** | câmera | linha de baixo da caixa | erro de 6 cm a 1,17 m; detecção e energia | lateral, outros objetos e robôs por medir; mínimo de ~67 cm | **escolhida** |
| B. PC do laboratório + profundidade | PC | profundidade lida na Raspberry | só a profundidade caber na energia (~8/s) | precisão não medida; RGB de três robôs no Wi-Fi; código nos dois lados | alternativa |
| C. Raspberry + profundidade | CPU da Raspberry | profundidade | só a profundidade | 2 a 4 quadros/s (estimativa); temperatura já em 72–75 °C; instalar motor de inferência | alternativa |

**Rever a escolha se** a garrafa ou outro objeto da prova não for detectado pelo modelo na câmera (a B permite trocar de modelo, como o YOLOE), ou se o erro da projeção somado ao da localização passar da tolerância de 0,5 m. Garrafa vermelha no chão a 1 e 2 m já não é detectada; **bola de vôlei e urso de pelúcia ainda não foram testados**.

### Próximos passos

1. Medir bola de vôlei e urso de pelúcia na câmera (detecção e limiar), como no cubo.
2. Função caixa → posição relativa ao robô, com teste usando as medidas acima; `visao/no_camera.py` passa a publicá-la e ignora caixa cortada embaixo.
3. Converter para o mapa pelo TF e publicar em `/missao/observacao`. Depende do mapa e da localização do laboratório; o `lab.yaml` ainda precisa das docas e do catálogo (cubo e urso).
4. Medir o lateral (dois pontos com a distância entre eles conhecida) e repetir a calibração em cada robô.

