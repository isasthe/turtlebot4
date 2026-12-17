# Visão no robô real: medições e decisões

## Modelo próprio dentro da OAK-D do robô real (07/12)

O YOLO11n treinado em [treino_visao](../treino_visao/como-rodar.md) roda no chip da câmera. A Raspberry publica em `/robotN/visao/deteccoes` (JSON) a classe, a confiança, a caixa em pixels, a posição no chão pela [projeção](#posição-pela-projeção-no-chão-0712-robot1) e, na garrafa, a fração da cor pedida na caixa (`confere` a partir de 0,30). **Sem profundidade**, pelo [limite de energia da USB](../docs/laboratorio/rede-e-docas-da-frota.md#rede-neural-dentro-da-câmera-limite-de-energia-da-usb). A ligação com o coordenador (abaixo) **ainda não rodou em robô**.

**Ligação com a missão (08/12).** Com a localização do robô ativa, o nó converte a posição para o mapa pelo TF e publica em `/missao/observacao` o que o coordenador lê: robô, id do catálogo (`garrafa`, `bola`, `cubo`, `urso`), posição, confiança e a distância do robô ao objeto (`distancia`, que o coordenador usa para estimar o erro do relato, E7). Só vai o objeto visto em **3 quadros seguidos**, a até `alcance` m (parâmetro, 2,5, medido em 09/12) e, na garrafa, na cor pedida. A cor sai do pedido da rodada e chega pelo `/missao/estado`; sem coordenador, vale o parâmetro `cor`. Sem localização, o nó segue publicando só a posição relativa.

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
- **Outros robôs (09/12):** a inclinação difere: o robot2 usa horizonte 270 (parâmetro `horizonte`), o robot3 bate com 313; ver [Alcance e garrafa](#alcance-e-garrafa-d3-e-d4-0912).
- **Recalibração com trena (17/12):** urso no chão a 1,0 e 2,0 m da lente, prévia 250×250, linha onde o urso toca o chão convertida para a escala 640. robot1: 316 e 315; robot3: 316 e 317 (padrão 313 mantido, diferença de ~1 px da prévia). **robot2: 217 e 229, gravado 225** em `scripts/robos.sh` (erro +4% a 1 m e −4% a 2 m; com o 270 anterior, +32% e +95%). A câmera do robot2 inclinou desde 09/12. Na rodada das 17:09, o urso relatado pelo robot2 ficou fora do lugar e os dois verificadores não o acharam; esta é a causa provável.
- **Não verificado:** precisão lateral, o horizonte do robot2 em ponto independente, o robot1 (sem `base_footprint` no TF), robô em movimento.

### Opções para a posição, e a decisão (07/12)

**Seguimos com a A, por enquanto.** B e C ficam como alternativas.

| Opção | Modelo | Distância | Medido | Pesa contra | Situação |
| --- | --- | --- | --- | --- | --- |
| **A. Projeção no chão** | câmera | linha de baixo da caixa | erro de 6 cm a 1,17 m; detecção e energia | lateral, outros objetos e robôs por medir; mínimo de ~67 cm | **escolhida** |
| B. PC do laboratório + profundidade | PC | profundidade lida na Raspberry | só a profundidade caber na energia (~8/s) | precisão não medida; RGB de três robôs no Wi-Fi; código nos dois lados | alternativa |
| C. Raspberry + profundidade | CPU da Raspberry | profundidade | só a profundidade | 2 a 4 quadros/s (estimativa); temperatura já em 72–75 °C; instalar motor de inferência | alternativa |

**Rever a escolha se** a garrafa ou outro objeto da prova não for detectado pelo modelo na câmera (a B permite trocar de modelo, como o YOLOE), ou se o erro da projeção somado ao da localização passar da tolerância de 0,5 m. Garrafa vermelha no chão a 1 e 2 m já não é detectada; **bola de vôlei e urso de pelúcia ainda não foram testados**.

**Próximos passos:** [proximos-passos.md](proximos-passos.md).

## Alcance e garrafa (D3 e D4, 09/12)

Medido com `visao/medir.py` nos 3 robôs; os dados ficam em `treino_visao/dados/medicoes/2026-12-09/`, fora do Git. Fatos e comandos em [entrega-final-pendencias.md](../docs/entregas/entrega-final-pendencias.md) (D3 e D4).

- **Garrafa, 4 garrafas** (vermelha térmica, bege, de plástico transparente e preta): a transparente vira `bottle` com 0,85 a 0,89 nos três robôs; a vermelha, `bottle` 0,68 de frente e `skateboard` 0,23 cortada na borda; a bege, `bottle` 0,56 ou `skateboard` 0,78; a preta, `skateboard` 0,33 a 0,56 e nunca `bottle`. A classe vizinha é **`skateboard`**, não `parking meter` (que só apareceu em 07/12).
- **Falsos positivos:** sem garrafas na cena, `skateboard` com 0,30 ou mais apareceu em 4 de 157 quadros (robot1), 17 de 143 (robot2) e 4 de 146 (robot3); com 0,50 ou mais, só em 2 quadros do robot2.
- **Regra no `no_camera.py`:** `skateboard` com 0,30 ou mais vale como garrafa só com a cor pedida conferida; sem cor pedida, só `bottle` vale. Testada nos 3 robôs com o nó real (10 s por cor): vermelha no `bottle` (0,59 a 0,61), preta no `skateboard` do robot2 (0,45), bege no `bottle` do robot3 (0,65) e no `skateboard` do robot1 (0,37, 19 de 82 quadros). Fracos: preta no robot1 (0,34) e bege no robot1.
- **Bege** entrou em `CORES` (`beg`, H 8–28, S 20–90, V 120–255): ~70% da garrafa bege e no máximo 2% de chão, parede e das outras garrafas. Calibrada com uma garrafa só.
- **Transparente** é um pedido sem cor: `cor_do_objeto` devolve `transparent` e troca a cor do pedido anterior; só `bottle` vale e nenhuma cor da tabela pode passar de 0,30 na caixa. No robô: 95 de 95 quadros no robot1 (0,88) e 71 de 71 no robot2 (0,91); as outras cores ficaram `confere=False`. **Risco:** fundo escuro pode dar `pret` acima de 0,30 e recusar a garrafa; só foi medida contra o chão claro.
- **Distância e horizonte:** cada câmera tem inclinação própria. O robot2 está ~3,4° mais inclinado para cima do que o TF informa: com as distâncias reais (1,31, 1,82 e 2,14 m) o horizonte implícito saiu em 262, 258 e 259 px, contra 313. Parâmetro `horizonte` (padrão 313; robot2 = 266) em `no_camera.py`, `HORIZONTE=` em `medir.py` e tabela `horizontes` em `scripts/robos.sh`. Erro do robot2 antes: 0,43, 1,48 e 1,75 m; depois: −7, +11 e −6 cm (ajuste offline com os mesmos três pontos). O robot3 bate com 313.
- **Ainda pendente (D4, alcance real):** confirmar o horizonte do robot2 com um ponto de trena independente; medir o alcance a 0,5, 1 e 2 m, parado e andando; medir robot1 e robot3 com trena. O robot1 não tem `base_footprint` no TF (a Create 3 não entrega `odom`, mesmo após `/api/reboot`); falta o reinício físico. D3 também espera mais cenas (fundo escuro, outra garrafa bege).
- **Profundidade:** `RGBD` com rede, IR desligado e estéreo em 400P deu 9 eventos de `over-current` em ~40 s no robot3 e a câmera caiu; o limite é a energia da USB, não a resolução. Entrada 640×320 não foi testada e não é recomendada (o chão fica na metade de baixo).
- **Ferramentas:** `medir.py <rótulo> [segundos] [cor]` grava o `.json` da medição; o `carregar_modelo.sh` aceita parâmetros extras depois do modelo. Fotos: só pelo `no_camera.py` com `-p fotos:=...`, uma por aviso.

## Rodada completa no robô (07/12, `robot1`, `ep30`)

Câmera → `no_camera.py` com as classes da prova, três rodadas de 15 s (cor pedida: vermelha, preta, lilás). Cena: cubo, garrafa preta com adesivos e garrafa vermelha perto, com a base cortada.

| Objeto | Saída do nó | Observação |
| --- | --- | --- |
| Cubo | `rubiks_cube`, 99–100% dos quadros, 0,85–0,87, x 1,14 m, y +0,34 m | posição estável (x entre 1,14 e 1,15); sem conferência com trena |
| Garrafa preta | **não publicada** | em 07/12 o modelo a chamou de `parking meter` (0,31; em 09/12 a classe vizinha medida é `skateboard`, [ver acima](#alcance-e-garrafa-d3-e-d4-0912)); com limiar 0,05 não há `bottle` sobre ela. Pela base da caixa estaria a ~1,49 m, 24 cm à esquerda |
| Garrafa vermelha | **não publicada** (1% dos quadros, 0,36) | `bottle` com mediana 0,08, abaixo de 0,20; base fora da imagem |

- **As duas garrafas se perderam.** A preta testada antes (lisa, outra) saía com 0,81; esta não. A detecção de garrafa é o ponto fraco, e a cor não ajuda no que o modelo não vê como garrafa.

