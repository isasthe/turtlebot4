# 18/12/2026: driver de fábrica da câmera (com robô) e quadros de 17/12 (sem robô)

Conferência: **com robô** (robot1 e robot2, 13:30 a 13:55 no relógio dos robôs; o do PC marca 3 h a menos) para o driver; **sem robô** para os quadros. Driver `ros-humble-depthai-ros-driver 2.11.2-1jammy.20250722.031207` nos dois. Commit do repositório na hora dos testes: `780c5ea`. Nada nosso estava no ar nos robôs (`docker ps` vazio no PC, nenhum nó nosso). Roteiro: [roteiro de 18/12](../../laboratorio/roteiro-2026-12-18-driver-camera.md), encurtado a pedido do operador.

## Resposta curta

**O driver de fábrica liga a profundidade sozinho, sem o `carregar_modelo.sh`.** `ros2 param set <robô>/oakd camera.i_pipeline_type RGBD` seguido de `stop_camera` e `start_camera` deu a profundidade em **28 a 30 s** (o `carregar_modelo.sh` leva ~80 s), a ~29 Hz, sem `over-current`. A mudança **sobrevive à doca** e o **reinício a desfaz**. Dois robôs confirmaram.

**Ainda não prova que podemos usá-lo na rodada:** as taxas foram medidas **dentro do robô** (`ros2 topic hz` por `ssh`), não no PC pelo Wi-Fi. A banda com 3 robôs não foi medida (ver "O que falta").

## Resultados

| Teste | robot1 | robot2 |
|---|---|---|
| 1. Parâmetros de fábrica | `RGB`, `i_nn_type: none`, `i_preview_size: 250`, 1280×720, 30 fps, `i_publish_topic: false`. Prévia **250×250** a 30,0 Hz | igual (`oakd-fabrica-robot2.yaml` só difere no nome do nó). Prévia 250×250 |
| 2. `param set RGBD` + `stop`/`start` | aceito; profundidade a 29,0 Hz em **30 s**; prévia 30,1 Hz | aceito; profundidade a 28,2 Hz em **28 s**; prévia 30,2 Hz |
| 2. Depois de 5 min | 0 `over-current`, 56,9 °C, `throttled=0x0`; profundidade 29,3 Hz, prévia 30,1 Hz | 0 `over-current`, 57,4 °C, `throttled=0x0`; profundidade 28,4 Hz, prévia 30,2 Hz |
| 3. Doca | `dock` SUCCEEDED, `param get` ainda `RGBD`; `undock` SUCCEEDED, profundidade de volta a 28,9 Hz em ≤ 15 s, sem comando nosso | não feito (decisão de encurtar) |
| 4. Reinício | `sudo reboot`: `param get` volta `RGB` (robô acoplado) | idem |

Os dois robôs terminaram **acoplados, reiniciados e limpos** (`is_docked: true`, `RGB`).

## O que descobrimos sobre o roteiro

1. **`ros2 param dump` sem `--spin-time` falhou** ("Node not found") na primeira vez, e o `> arquivo` gravou o erro (15 bytes). Com `--spin-time 5` saiu o dump de 158 linhas. O roteiro foi corrigido.
2. **Na doca a câmera fica desligada**: sem `camera_info` e sem imagem, mas `param get/dump` funcionam (o nó segue no ar). Então os testes 1 (parâmetros) e 4 (reinício) podem ser feitos **acoplado**; só a prévia e a profundidade pedem o robô fora da doca.
3. **O 640×360 de 17/12 não vem do driver de fábrica:** a prévia de fábrica é 250×250 nos dois robôs e o dump é igual ao `oakd_pro.yaml`. A causa está no nosso `carregar_modelo.sh`/container daquele dia, que não foi reexaminada aqui.
4. **Basta um robô para decidir.** Os testes não dependem de outro robô; o segundo serviu só para ver se o comportamento muda de robô para robô (não mudou). O teste 3 não foi repetido no robot2.
5. **As etapas do roteiro estão coerentes**: o `param set` foi aceito (se fosse recusado, o resto cairia), e as quatro respostas saíram. Falta nele o que mede a rede (abaixo).

## O que falta (com robô, para decidir o uso na rodada)

- **Banda no PC com a profundidade a ~29 Hz.** Em 17/12 a profundidade do nosso container a 10,5 Hz usou ~1,7 MB/s por robô. Se a banda escalar com a taxa (**estimativa, não medida**), seriam ~4,7 MB/s por robô, ~14 MB/s com 3 robôs. Medir no PC com `ros2 topic bw` (um robô por vez e depois os três) e, se pesar, baixar `camera.i_fps` antes do `stop`/`start`.
- A profundidade chega ao PC e a visão continua certa, com a altura da câmera do TF? (decisão de horizonte × profundidade de 17/12).
- O `rodada.sh`/`painel.sh` passarem a ligar `RGBD` pelo driver de fábrica em vez do `carregar_modelo.sh`: nada foi mudado no código. Isso é trabalho novo.

## Por que mexer no driver da câmera: o problema, as duas opções e a decisão

**O que a missão pede da câmera:** (1) imagem para o YOLO achar o objeto e (2) a distância até ele, para pôr o objeto no mapa dentro da tolerância. **Para (1), o driver de fábrica já basta:** a visão no PC (`--visao pc`, ADR-001) assina a prévia comprimida de 250×250 e roda o YOLO no PC. O cubo sai até ~2 m (seção acima). **Mexer no driver só faz sentido para (2)**, a profundidade.

Hoje a distância vem da **projeção no chão**: a linha de baixo da caixa, a altura da câmera (TF) e um **horizonte por robô calibrado com trena** (`scripts/robos.sh`). Funciona (erro de ~4 % a 1–2 m depois da trena de 17/12), mas o horizonte **muda quando a câmera inclina**: o do robot2 foi de 270 para 225 entre 09/12 e 17/12, e com o valor velho um objeto a 2 m saía a 3,9 m. Isso derrubou relatos em 17/12. A profundidade da câmera mede a distância direto, sem horizonte.

| | **Driver de fábrica** (`oakd_pro.yaml`, sobe no boot) | **Nosso `carregar_modelo.sh`** (`implantar_visao.sh`) | **Fábrica + `param set RGBD`** (testado hoje) |
|---|---|---|---|
| O que roda | RGB, prévia 250×250 a 30 Hz; sem rede, sem profundidade | Tira o driver do container do TurtleBot e sobe outro (`isac_oakd_container`) com o YOLO **dentro da câmera** (prévia 640, 10 Hz, USB 2) ou, com parâmetros extras, a profundidade | O mesmo driver de fábrica, com `i_pipeline_type RGBD` e `stop`/`start` da câmera |
| Tempo por robô | 0 | ~80 s (17/12), mais a cópia dos arquivos | **28–30 s** |
| Na doca | o `power_saver` para e religa sozinho | o nosso container **caía** a cada acoplamento (D12) | **sobrevive**; volta em ≤ 15 s |
| Energia da USB | sem problema | rede + profundidade juntas: `over-current` e a câmera caiu (07/12, 09/12) | 0 `over-current` em 5 min, 57 °C, nos robôs 1 e 2 |
| Falhas conhecidas | — | segfault ao descarregar (07/12); container órfão; registra participantes na descoberta | o próprio `param set` e `service call` registram participantes (B6): fazer **antes** da subida ou de dentro da subida, uma vez |
| Reinício | — | desfaz | desfaz |
| Ganho | detecção no PC | YOLO na câmera (sem banda de imagem no Wi-Fi), prévia 640 | distância medida, sem horizonte |
| Custo aberto | — | — | **banda de profundidade no Wi-Fi com 3 robôs, não medida**; código da visão no PC ainda não lê a profundidade |

**Pesando tempo e eficácia:**
- **O nosso driver (`carregar_modelo.sh`) não tem mais razão de existir na rodada.** Ele servia para o YOLO na câmera, trocado pelo YOLO no PC (D12), e para a profundidade, que o driver de fábrica dá em 1/3 do tempo, sem cair na doca e sem `over-current`.
- **A profundidade é opcional, não obrigatória.** O cubo e os outros objetos já saem com a prévia de fábrica. A profundidade compra robustez na distância (horizonte que muda), ao custo de 30 s por robô na subida (dá para fazer em paralelo nos 3) e de banda ainda não medida.
- **Uma prévia maior (`i_preview_size` 640, também por `param set`) não é necessária para o cubo até 2 m** e custaria ~6,5× mais pixels no Wi-Fi. Só valeria se o alcance de 2,5 m virasse requisito firme para o cubo.

**Próximo passo, se quisermos a profundidade:** medir no PC, com `ros2 topic bw`, a profundidade de 1 e depois de 3 robôs (dentro da subida, sem CLI avulso), e só então ligar a leitura da profundidade em `visao/no_pc.py` (o `missao/percepcao_camera.py` já sabe usá-la). Sem isso, fica a projeção no chão, conferindo o horizonte com trena no dia.

### Resolução, banda e CPU com o `RGBD` (robot1, medido no robô com `ros2 topic bw/hz`, depois reiniciado)

| Configuração | Prévia RGB | Profundidade | Banda | CPU do container da câmera |
|---|---|---|---|---|
| Fábrica (`RGB`) | 250×250, 30 Hz | — | prévia comprimida (JPEG 95) **0,75 MB/s**; crua 5,7 MB/s | — (63 % ocioso no total) |
| `RGBD` de fábrica | **250×250, 30 Hz (não muda)** | 1280×720 `16UC1`, alinhada à RGB (`i_align_depth`), `HIGH_ACCURACY` | crua **53 MB/s**; `compressedDepth` **2,7 MB/s, mas só 8,5 Hz** | **~106 %** (um núcleo inteiro) ao comprimir |
| `RGBD` + `stereo.i_width 640`, `i_height 360` | 250×250 | 640×360 | `compressedDepth` **3,0 MB/s a 22,5 Hz** | ~106 % |

- **O `RGBD` não muda a imagem que o YOLO usa.** Nada piora na detecção.
- **A profundidade é cara:** só passa pelo Wi-Fi comprimida, e a compressão (PNG, na Raspberry) ocupa um núcleo. Com 3 robôs seriam ~3 MB/s cada, além da prévia. A visão no PC roda a 5 Hz, então baixar a taxa da estéreo cortaria a banda, mas isso não foi testado. Temperatura 66 °C, 0 `over-current`.
- **Risco não medido:** um núcleo a mais ocupado na mesma Raspberry que serve a descoberta e repassa a Create 3 (B6).

### Teste A/B da resolução da prévia, com trena (robot1 parado, cubo e urso no chão, 18/12 à tarde)

Captura **no robô** ([`capturar.py`](capturar.py); YOLO por [`yolo_ab.py`](yolo_ab.py); recortes do cubo em [cubos.jpg](cubos.jpg)) (`capturar.py`, ~20 linhas, grava os JPEG da prévia como chegam, 30 quadros a cada 0,2 s), YOLO no PC como no `no_pc.py` (`fase1_ep30.pt`, `imgsz 640`, `conf 0,05`), container sem rede. Troca de configuração por `param set` + `stop`/`start` (25 a 29 s). Ordem ABBA para trocar uma vez por distância.

| Distância (trena) | 250×250 a 30 Hz: cubo mediana / mín. | 640×640 a 10 Hz: cubo mediana / mín. | Cubo (px) 250 / 640 | Urso 250 / 640 |
|---|---|---|---|---|
| 1,5 m | 0,78 / 0,63 | 0,84 / 0,77 | 16 / 37 | 0,87 / 0,91 |
| 2,0 m | 0,74 / 0,60 | 0,68 / 0,61 | 11 / 30 | 0,89 / 0,92 |
| 2,5 m | 0,67 / 0,53 | 0,72 / 0,63 | 10 / 22 | **0,52** / 0,89 |

Todas as 180 capturas com o cubo ≥ 0,50 (30/30 em cada linha).

**Custo medido no robô:** 250 a 30 Hz, 0,69 MB/s e container da câmera ~18 % de um núcleo; 640 a 10 Hz, **1,08 MB/s** e ~24 %; 250 a 10 Hz, 0,23 MB/s. 56 °C, 0 `over-current`.

**Achados:**
- **No driver 2.11.2, `rgb.i_preview_size` não muda a prévia com o nó no ar:** valem `rgb.i_preview_width` e `rgb.i_preview_height` (o `size` só é o valor inicial deles). Lido em `/opt/ros/humble/include/depthai_ros_driver/dai_nodes/nn/detection.hpp` e conferido pelo `camera_info`.
- **Mesmo campo de visão** nas duas (recorte quadrado da altura do sensor); a 640 só tem mais detalhe.
- **Para o cubo de frente, parado, a 250 já basta até 2,5 m**; a 640 dá ~+0,05 no cubo e muito mais no urso a 2,5 m (0,52 → 0,89).
- Reduzir os quadros de 640 para 250 no PC (bilinear) deu mais que a prévia nativa de 250 (2,5 m: 0,94 contra 0,67). A prévia nativa perde detalhe no redimensionamento do ISP ou no JPEG; não investigado.
- **Cubo trocado:** o operador trocou o cubo por um de cores mais vivas "no meio do teste de 2,5 m". Os recortes ampliados mostram a **mesma face** (rosa-rosa-azul / rosa-amarelo-branco / rosa-rosa-branco) nas capturas de 640 a 1,5, 2,0 e 2,5 m, e a série de 250 a 2,5 m não tem salto. Pelas imagens, a troca veio depois das capturas. Não confirmado com o operador.
- **Não testado:** robô andando, cubo de quina ou na borda, a 640 com 3 robôs no Wi-Fi.
- No fim, o `dock` falhou ("rcl node's context is invalid") e o reinício deixou o robot1 fora da doca; o `dock` seguinte abortou com `dock_visible: false`.

### Teste A/B 2: cubo novo (cores vivas) e profundidade do driver de fábrica (robot1, 18/12 à tarde)

**Por quê:** o operador decidiu usar a profundidade com o driver de fábrica e trocou o cubo por um de cores mais vivas e comuns. Cada distância mede as duas prévias (250 a 30 Hz e 640 a 10 Hz) com `RGBD` ligado.

**Como:** [`rodada_ab.sh`](rodada_ab.sh) roda no robô: `param set` + `stop`/`start`, [`capturar.py`](capturar.py) grava 30 JPEG da prévia e 5 quadros da profundidade crua (16UC1, `.npz`; não passa pelo ROS no Wi-Fi), e mede banda, taxa e CPU. No PC, [`analisar_ab2.py`](analisar_ab2.py) roda o YOLO como no `no_pc.py` e calcula a distância do cubo por dois métodos:
- **chão:** `220 / (v_base_640 − 313)`, a fórmula do `visao.md`;
- **profundidade:** mediana do miolo da caixa, levada à profundidade 1280×720 pelo recorte central (a prévia é o quadrado central de 720×720; `x = 280 + u·720/W`).

[`perfil.py`](perfil.py) mostra a profundidade ao longo da coluna do objeto. [Alinhamento](alinhamento-profundidade-150.jpg): o urso aparece no lugar certo.

**Achados de caminho:**
- O `camera_info` da prévia informa focal 200 em 250 px, o que está errado para um recorte; a focal real é 1024·250/720 ≈ 356. A profundidade e a prévia saem no mesmo `oakd_rgb_camera_optical_frame`.
- A profundidade comprimida (`compressedDepth`) custa ~2,8 MB/s e só sai a ~8 Hz, com o container da câmera a ~106–112 % (um núcleo) enquanto alguém a assina; sem assinante, ~40 %. A prévia não muda com o `RGBD`.

| Distância (trena, operador) | Prévia | Cubo mediana / mín. (≥ 0,50) | Urso | Cubo (px) | Dist. chão | Dist. profundidade crua | Prof. corrigida (constante do robot3, 0,10) |
|---|---|---|---|---|---|---|---|
| 1,5 m | 250 a 30 Hz | 0,89 / 0,87 (30/30) | 0,89 | 16 | 1,36 m | 1,61 m | 1,38 m |
| 1,5 m | 640 a 10 Hz | 0,89 / 0,85 (30/30) | 0,87 | 36 | 1,37 m | 1,60 m | 1,38 m |
| 2,0 m | 250 a 30 Hz | 0,83 / 0,71 (30/30) | 0,90 | 11 | 1,79 m | 2,23 m | 1,82 m |
| 2,0 m | 640 a 10 Hz | 0,91 / 0,89 (30/30) | 0,91 | 29 | 1,79 m | 2,23 m | 1,82 m |
| 2,5 m | 250 a 30 Hz | **0,39** / 0,27 (0/30) | **0,49** | 8 | 2,22 m | 2,91 m | 2,30 m |
| 2,5 m | 640 a 10 Hz | **0,74** / 0,62 (30/30) | 0,88 | 21 | 2,21 m | 2,91 m | 2,30 m |
| 2,5 m | 640 a 10 Hz, **profundidade 640×360 a 5 Hz** | 0,74 / 0,60 (30/30) | 0,87 | 21 | 2,21 m | 2,91 m | 2,30 m |

- **Perfil da profundidade no cubo (640):** chão atrás a 2,4–3,1 m, face do cubo constante em 1,60 m (degrau nítido). O urso dá 1,64 m crua; pelo chão, 1,36 m.
- **A trena e os dois métodos discordam.** O operador mediu "mais ou menos de onde é a câmera". O chão dá 1,37 e 1,79 m; a trena, 1,5 e 2,0 m. O erro não é um desvio constante da trena (13 e 21 cm). Ele se explica por um **horizonte de ~326 px** no robot1, contra os 313 do código: `hz = v_base − 220/d_trena` dá 327 a 1,5 m e 326 a 2,0 m. A câmera estaria ~0,8° mais inclinada para baixo que o calibrado (316 em 17/12). Causa não investigada: o piso, a montagem da câmera ou o robô movido à mão.
- **Calibração do robot1 com os 3 pontos da trena:**
  - **profundidade**, `1/d_real = 1/d_medida + c`: c = 0,044, 0,052 e 0,056, média **0,051**. Corrigida, dá 1,48, 2,00 e 2,53 m (erro ≤ 3,5 cm);
  - **chão**: horizonte implícito 327, 326 e 324,5. Com **326**, dá 1,49, 2,00 e 2,54 m (erro ≤ 4 cm).
  
  Os dois métodos servem **depois de calibrados por robô**. A diferença é o que deriva: o horizonte mudou no robot2 (270 → 225, de 09/12 a 17/12) e no robot1 (316 → 326, de 17/12 a 18/12), porque depende da inclinação da câmera. A constante da profundidade vem do estéreo e não da inclinação. Que ela é estável é uma hipótese, não medida.
- **Profundidade barata:** `stereo.i_width 640`, `stereo.i_height 360`, `left.i_fps 5`, `right.i_fps 5` (a visão processa 5 Hz). A comprimida cai de 2,8 MB/s a 8 Hz e ~110 % de CPU para **0,73 MB/s a 5,0 Hz e ~35 %**, com a **mesma distância** (2,91 m crua) e o mesmo alinhamento ([comparação](profundidade-cheia-e-barata-250.jpg)). Prévia 640 a 10 Hz + profundidade barata: **~1,85 MB/s por robô**, ~5,5 MB/s com 3 robôs (não medido com 3).
- **Constante da profundidade crua no robot1** (`1/d_real = 1/d_medida + c`, com a trena): c = 0,044 a 1,5 m e 0,052 a 2,0 m. É diferente dos 0,10 do robot3: cada câmera precisa da sua constante.
- **Resolução, com o cubo novo:** até 2,0 m as duas prévias acham o cubo em 30/30 quadros. **A 2,5 m (o `alcance`), a 250 cai para 0,39 (nenhum quadro ≥ 0,50) e o urso para 0,49; a 640 mantém 0,74 e 0,88.** No limite do alcance, a 640 é que segura a detecção.
- Custo a 2,5 m: prévia 250, 0,69 MB/s; 640, 1,11 MB/s; profundidade cheia 2,8 MB/s. 59–62 °C, 0 `over-current`. O robot1 foi reiniciado no fim (`RGB`, 250).
- Custo a 2,0 m: igual (prévia 250, 0,67 MB/s; 640, 1,11 MB/s; profundidade comprimida 2,79 MB/s a 8,1–8,3 Hz). 63 °C, 0 `over-current`.
- Custo a 1,5 m: prévia 250, 0,71 MB/s a 30 Hz; prévia 640, 1,07 MB/s a 10 Hz; profundidade comprimida, 2,77–2,81 MB/s a 8,2 Hz. 62 °C, 0 `over-current`.

### Implementação: subida e visão no PC usam a prévia 640 e a profundidade (18/12, à noite)

- **Subida** (`scripts/ambiente_lab.sh`, passo `camera`, só com `--visao pc`): um `ssh` por robô, em paralelo, com `ros2 param load` de um YAML (prévia 640×640 a 10 Hz, `RGBD`, profundidade 640×360 a 5 Hz).
  - **Achado:** os parâmetros `stereo`, `left` e `right` **só existem depois que a câmera inicia em `RGBD`**. A 1ª versão aceitou 4 de 8 e deixou a profundidade em 1280×720 a 28 Hz; o passo deu ❌, como deveria.
  - **Sequência que funciona:** carga, `stop`/`start`, 2ª carga (8 de 8), `stop`; `start` de novo só fora da doca. Na doca, a câmera fica parada e vale no `start_camera` do `power_saver`.
  - **Verificado fora da doca, a partir do estado de fábrica (robot1 reiniciado):** ✅ em 34 s; prévia 640×640 a 10,4 Hz; profundidade 640×360 a 5,0 Hz.
  - **Falta verificar:** o caminho na doca, com o `undock` real.
- **Visão** (`visao/no_pc.py`, `visao/comum.py`, `missao/percepcao_camera.py`):
  - o robô com constante em `profundidades` (`scripts/robos.sh`, por enquanto só o robot1 = 0,051) assina a `compressedDepth`;
  - a decodificação é o cabeçalho de 12 bytes + PNG de 16 bits, com a correção `1/d_real = 1/d_medida + c`;
  - a caixa vai à profundidade pelo recorte central (`caixa_na_profundidade`);
  - a posição vem do miolo da caixa, e sem leitura vem do chão. A profundidade só vale a até 0,15 s do quadro colorido;
  - o item ganha `fonte` (`profundidade` ou `chão`), que vai ao log;
  - o horizonte do robot1 foi para 326.
  - **Testes:** 3 novos; a suíte toda passa (345, 10 pulados).
  - **Verificado com mensagens reais do robot1** ([`gravar_msgs.py`](gravar_msgs.py), [`verificar_real.py`](verificar_real.py); pose da câmera fixa, sem TF): profundidade 640×360 com 96 % válidos; cubo a **2,57 m** e urso a 2,60 m pela profundidade, com o cubo a ~2,5 m da câmera pela trena.
- **Efeito a observar:** o `alcance` (2,5 m) conta do centro do robô. O cubo a 2,57 m saiu "além do alcance" e não foi publicado. Na prática, corta o cubo a ~2,4 m da lente. Não mudei: não há medida além de 2,5 m.
- **Não verificado:** o `no_pc.py` no ar com TF e o Nav2; a rodada; os 3 robôs juntos no Wi-Fi; o robot2 e o robot3 sem constante (eles ficam só com o horizonte até a trena).

### Primeira subida com o passo `camera` (3 robôs acoplados, 18/12 12:49, interrompida pelo operador)

**Comando:** `./scripts/painel.sh robot1 robot2 robot3 --visao pc` (`lab.yaml`, código do commit `4edc9b5` mais as mudanças ainda sem commit desta seção; log em `logs/painel-subida-20261218-124941.log`, `logs/ambiente-20261218-*.jsonl`). **Ambiente:** os 3 acoplados, ping ~6 ms, 0 erros de descoberta, `get_throttled` 0x0; robot1 com 8 min de uptime e a câmera já em 640 + profundidade (dos testes), robot2 com ~2 h e robot3 com 25 min, os dois em `RGB`.

| Passo | Resultado |
|---|---|
| container, LLM | ✅ 0 s, 8 s |
| `camera` robot1, robot2, robot3 | ✅ **26 s, 26 s e 28 s, em paralelo, com os robôs na doca** ("vale no undock") |
| `nav2` robot1 | ✅ 6 s |
| `nav2` robot2 | ❌ 121 s |
| `nav2` robot3 | ⏳ em andamento quando o operador mandou parar |

- **O passo `camera` funcionou na doca nos três robôs.** Falta o `undock` para ver a prévia 640 e a profundidade chegarem.
- **Primeiro sintoma do `nav2` do robot2** (`logs/ambiente-nav2-robot2-20261218-124943.log`, `logs/lab-robot2-nav2-*.log`): `map_server was unable to be reached after 4.00s by bond`, depois `Failed to bring up all requested nodes. Aborting bringup` e, em seguida, `Invalid frame ID "odom" ... frame does not exist` no `local_costmap`. O mesmo bond de 4 s da [spec das quedas](../../../specs/robos-caindo-na-subida/SPEC.md), mesmo com o Nav2 subindo um robô por vez, e o `odom` do robot2 pode não estar chegando ao PC (B6). Não confirmei o `odom`: a subida foi interrompida antes da conferência.
- **Interrompida** pelo operador para reiniciar os robôs. Tudo desceu com `painel.sh --descer` (container, painel, LLM); nada nosso ficou no ar. O robot3 passou a não responder ao `ssh` logo depois (reinício do operador, não confirmado).

**O 640×360 de 17/12** (inferência, pela leitura do código): o `carregar_modelo.sh` no modo do modelo define `rgb.i_preview_size:=640` com `i_keep_preview_aspect_ratio:=true`, o que dá 640×360 (16:9). O driver de fábrica dá 250×250.

## Quadros de 17/12 (sem robô)

Rodei o YOLO (`treino_visao/pesos/fase1_ep30.pt`, `imgsz=640`, `conf=0.05`) nos **1246 quadros** de `logs/quadros-20261217-222725/` (busca de 17/12, 1 quadro por segundo por robô) e nos 1.355 de `logs/quadros-20261217-184937/`, em um container sem rede (`docker run --network none`), no mesmo modelo e na mesma prévia de 250 px da visão no PC. Scripts: [`yolo_quadros.py`](yolo_quadros.py) e [`analise_quadros.py`](analise_quadros.py). Um subagente tentou antes e não conseguiu: o Python do host não tem `ultralytics`; ele deixou uma análise parcial pelos logs da visão (eventos, não quadros).

### Cubo: é identificável na prévia de 250 px até ~2 m (teste refeito, com gabarito)

**A primeira leitura (só contar caixas na corrida de 22:27) estava errada:** sem gabarito, ela misturava falsos positivos com o cubo. Refeito assim:

1. **Gabarito à vista, corrida de 22:27.** Folhas de contato dos quadros em volta das três candidatas do registro de 17/12 (robot1 …46675–46721, robot3 …46735–46779, robot2 …46848–46866), com a caixa do YOLO desenhada. **O cubo aparece nítido em 1 quadro só:** `robot3-1797546756787.jpg`, caixa de 17×15 px, **0,12**. No robot1 o cubo está atrás do pé da cadeira em todos os quadros. As outras caixas de "cubo" ≥ 0,10 dessa corrida são falsos positivos (o outro robô, a lixeira preta, o fundo do corredor). **Uma corrida em que o cubo aparece em 1 quadro não diz se ele é identificável.**
2. **Gabarito do teste parado de 17/12** (`logs/quadros-teste-loc-20261217-162729` e `-163836`, objetos a ~1 m, robôs parados): o YOLO acha o cubo com **mediana 0,92 (robot1), 0,91 (robot3) e 0,26 (robot2)**. Com o cubo a ~0,76 m (caixa de 34–38 px), 0,91 a 0,94 em todos os quadros. Na aproximação, **o cubo com 16–17 px (≈1,5 m) deu 0,94 (robot3) e 0,81 (robot2)**: o mesmo tamanho do quadro das 22:27.
3. **Por que o das 22:27 deu 0,12** ([recortes lado a lado](recortes_cubo.jpg)): estava **colado na borda esquerda** (x de 4 a 21), encostado na lixeira e na parede, **de quina**, e o robô **girando** (borrado). Não é o tamanho.
4. **Distância controlada** ([`encolher.py`](encolher.py)): os 22 quadros parados com o cubo a 0,76 m, encolhidos para o cubo ter o tamanho em pixels de cada distância (colados embaixo, centrados, fundo na cor média), YOLO como na visão no PC:

| Distância equivalente | Cubo (px) | Mediana | Mínimo | ≥ 0,10 | ≥ 0,50 |
|---|---|---|---|---|---|
| 0,76 m | 37 | 0,92 | 0,91 | 22/22 | 22/22 |
| 1,0 m | 28 | 0,89 | 0,75 | 22/22 | 22/22 |
| 1,5 m | 19 | 0,80 | 0,71 | 22/22 | 22/22 |
| 2,0 m | 14 | 0,82 | 0,55 | 22/22 | 22/22 |
| 2,5 m | 11 | 0,47 | 0,05 | 21/22 | 11/22 |
| 3,0 m | 9 | 0,19 | 0,00 | 16/22 | 1/22 |

**Conclusão:** de frente, nítido e longe da borda, **o cubo é identificável na prévia de 250 px até ~2 m** (≥ 0,55 em todos os quadros). A 2,5 m (o `alcance` da visão) fica no limite. Com uma prévia de 640 px o cubo teria 2,56× mais pixels: os 14 px de 2 m só cairiam a ~5 m. **O limiar (0,10) não é o problema**; o que falhou em 17/12 foi o cubo aparecer só de passagem, na borda e com o robô girando, sem chegar aos `QUADROS_SEGUIDOS = 3`.

**Limites:** encolher a imagem imita o tamanho, não a ótica nem o borrão de movimento. A cena é uma só, com o cubo de frente (a face quase branca deu 0,17 a 2 m em 07/12) e os robôs 1 e 3 (o robot2 ficou mais fraco, mediana 0,26 parado). Falsos positivos de cubo ≥ 0,10 existem (14 quadros às 22:27); quem os barra é a largura física (`LARGURA_CUBO` = 0,10 m).

**D13, `skateboard` ≥ 0,50:** 1 quadro na corrida de 22:27 (robot1, 0,76) e 4 na de 18:49 (robot2 1, robot3 3). **Nunca em 2 quadros seguidos** (maior sequência: 1). **Limite:** havia garrafa na cena nas duas corridas, então **não mede o "sem garrafa" do D13**, e a gravação é de 1 quadro por segundo, mais esparsa que a visão (3 seguidos a ~12 Hz é mais fácil de ocorrer). Falta gravar a sala **sem garrafa** com `--visao pc`.

**Evidência** (fora do Git): `logs/quadros-20261217-*`. O `deteccoes.csv` (14.726 linhas) está só no scratchpad da sessão; refaça com `yolo_quadros.py`.
