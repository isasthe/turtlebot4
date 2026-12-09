# Visão no robô real: medições e decisões

## Modelo próprio dentro da OAK-D do robô real (07/12)

O YOLO11n treinado em [treino_visao](../treino_visao/como-rodar.md) roda no chip da câmera. A Raspberry publica em `/robotN/visao/deteccoes` (JSON) a classe, a confiança, a caixa em pixels, a posição no chão pela [projeção](#posição-pela-projeção-no-chão-0712-robot1) e, na garrafa, a fração da cor pedida na caixa (`confere` a partir de 0,30). **Sem profundidade**, pelo [limite de energia da USB](../docs/laboratorio/rede-e-docas-da-frota.md#rede-neural-dentro-da-câmera-limite-de-energia-da-usb). A ligação com o coordenador (abaixo) **ainda não rodou em robô**.

**Ligação com a missão (08/12).** Com a localização do robô ativa, o nó converte a posição para o mapa pelo TF e publica em `/missao/observacao` o que o coordenador lê: robô, id do catálogo (`garrafa`, `bola`, `cubo`, `urso`), posição e confiança. Só vai o objeto visto em **3 quadros seguidos**, a até `alcance` m (parâmetro, 2,0) e, na garrafa, na cor pedida. A cor sai do pedido da rodada e chega pelo `/missao/estado`; sem coordenador, vale o parâmetro `cor`. Sem localização, o nó segue publicando só a posição relativa.

**Converter** (uma vez por modelo): em tools.luxonis.com, YOLO11, RVC2, entrada 640, 6 shaves (um `.pt` enxuto por `strip_optimizer` fica com ~5,5 MB). No `.json` baixado, ajustar: `model` para `{"model_name": "/home/ubuntu/isac_visao/<nome>.blob", "zoo": "path"}`; `mappings.labels` com os nomes do `.pt` (o site grava os do COCO, sem `rubiks_cube` na 78); `nn_config.confidence_threshold` 0,10 (o menor dos limiares por classe). Os arquivos ficam em `treino_visao/pesos/oakd/robo/` (fora do Git) como `ep30` e `final`.

**Rodar.** No PC: `./scripts/implantar_visao.sh robotN ep30` (ou `final`) copia o `.blob`, o `.json`, o `carregar_modelo.sh`, o `no_camera.py` e os 5 arquivos de `missao/` que ele importa (`__init__`, `config`, `detectores`, `llm`, `percepcao_camera`) para `~/isac_visao/` do robô, mostra a hora do robô contra a do PC (diferença grande quebra o TF) e carrega o modelo na câmera. Os IPs do script vêm de DHCP e mudam: `ISAC_IP=<ip>` sobrescreve. Depois, na Raspberry:

```bash
cd ~/isac_visao && source /etc/turtlebot4/setup.bash; export ROS_SUPER_CLIENT=True
python3 visao/no_camera.py --ros-args -r __ns:=$ROBOT_NAMESPACE -p modelo:=$HOME/isac_visao/ep30.json -p cor:=preta
ros2 topic echo $ROBOT_NAMESPACE/visao/deteccoes       # em outro terminal, com o mesmo source
```

Ao terminar, no PC: `./scripts/implantar_visao.sh robotN original` (driver de fábrica).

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
- **No código:** `ponto_no_chao` em `missao/percepcao_camera.py` (com o TF do robô; `cy` 322 + inclinação do TF = horizonte 313). `visao/no_camera.py` publica `x` e `y` a partir de `base_footprint` em cada detecção.
- **Teste às cegas** (um ponto fora do ajuste): calculado 1,23 m, medido 1,17 m (erro de 6 cm); lateral calculado 28 cm à esquerda, não medido. Cubo em 112 de 112 quadros.
- **Alcance mínimo:** abaixo de ~68 cm a base sai da imagem ou cai na margem recusada (a 0,5 m só o topo do cubo aparece, e ele continua detectado). Caixa que encosta na borda de baixo (`v_base` ≥ 636; uma garrafa cortada já veio com 638) não serve para posição.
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

**Próximos passos:** [proximos-passos.md](proximos-passos.md).

## Rodada completa no robô (07/12, `robot1`, `ep30`)

Câmera → `no_camera.py` com as classes da prova, três rodadas de 15 s (cor pedida: vermelha, preta, lilás). Cena: cubo, garrafa preta com adesivos e garrafa vermelha perto, com a base cortada.

| Objeto | Saída do nó | Observação |
| --- | --- | --- |
| Cubo | `rubiks_cube`, 99–100% dos quadros, 0,85–0,87, x 1,14 m, y +0,34 m | posição estável (x entre 1,14 e 1,15); sem conferência com trena |
| Garrafa preta | **não publicada** | o modelo a chamou de `parking meter` (0,31); com limiar 0,05 não há `bottle` sobre ela. Pela base da caixa estaria a ~1,49 m, 24 cm à esquerda |
| Garrafa vermelha | **não publicada** (1% dos quadros, 0,36) | `bottle` com mediana 0,08, abaixo de 0,20; base fora da imagem |

- **As duas garrafas se perderam.** A preta testada antes (lisa, outra) saía com 0,81; esta não. A detecção de garrafa é o ponto fraco, e a cor não ajuda no que o modelo não vê como garrafa.

