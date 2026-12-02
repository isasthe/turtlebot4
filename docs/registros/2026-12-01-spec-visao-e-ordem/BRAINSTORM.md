# Brainstorm: visão na simulação e ordem do operador

**Status:** Implementado em 2026-12-01, validação parcial no Gazebo: ver [BUILD_REPORT.md](BUILD_REPORT.md) · **Data:** 2026-12-01 · **Branch:** `feat_visao_ordem`
Continua o [levantamento de lacunas](../2026-12-01-lacunas-da-simulacao.md). Divergente: mapeia o espaço, não decide.

## Problema percebido

1. Os robôs simulados "enxergam" por `percepcao_simulada.py`, que lê a posição real dos alvos no YAML. Nenhuma imagem é usada, então a dupla checagem não passa por visão.
2. O operador só consegue perguntar ou dar ordens que passam pela LLM (3 a 30 s) e que não incluem "vá até X". Não existe ação de ir a um ponto.
3. "Não consigo abrir a câmera dos robôs" na simulação.

## Evidência sobre a câmera (medida em 01/12/2026, `robos:=1 model:=lite cameras:=true`)

| Achado | Evidência |
| --- | --- |
| Causa de não haver imagem | `scripts/subir.sh:39` passa `cameras:=false`; o xacro remove o sensor `rgbd_camera` (`ISAC_SIM_CAMERA`) |
| Causa de não haver onde abrir | `sim/frota.rviz` não tem display de imagem; a imagem Docker não tem `rqt_image_view`, `image_view` nem `image_tools` |
| Com `cameras:=true` funciona | `/robot1/oakd/rgb/preview/image_raw` a 29,4 Hz, 320×240 rgb8; `depth` a 29,6 Hz; `camera_info` com fx=221,8, cx=160, cy=120; `frame_id: oakd_rgb_camera_optical_frame` |
| Profundidade | `32FC1` em **metros**, com 28% dos pixels `inf`/`nan` (21261 de 76800) |
| Velocidade | 11 s simulados em 10 s com 1 robô (lidar a 10 Hz). Com 3 robôs: **não medido** |
| Quadro capturado | Paredes azul-escuras e chão cinza (`logs/cam-teste.png`) |

Defeitos no `missao/percepcao_camera.py`, que nunca rodou com câmera:

| # | Defeito | Evidência |
| --- | --- | --- |
| B1 | O `TransformListener` assina `/tf`, que **não existe** na simulação com namespaces (`Unknown topic '/tf'`; só `/robot1/tf`). A conversão para o mapa falharia sempre | `ros2 topic info /tf`; fonte do `tf2_ros` na imagem |
| B2 | Espera profundidade `uint16` em mm (`escala=0.001`); a simulação entrega `float32` em metros. Daria posições 1000× menores | `ros2 topic echo --field encoding` |
| B3 | Os tópicos padrão (`oakd/stereo/image_raw`) não existem na simulação (`oakd/rgb/preview/depth`). `maze.yaml` não define `percepcao.topicos` | Lista de tópicos |

## Restrições do ambiente

- Este PC: CPU de 22 threads, 14 GB de RAM e GPU Intel integrada (sem NVIDIA nem Radeon). Os números de "LLM na GPU pelo Vulkan" da documentação são de outro notebook e **não valem aqui**.
- A imagem `isac-tb4:humble` tem OpenCV 4.5.4, NumPy, `cv_bridge`, `message_filters`, `vision_msgs`. **Não tem** PyTorch, ONNX Runtime nem `pip`.
- `config/cyclonedds-sim.xml` usa só a interface `lo`: **outro container não enxerga os tópicos**. Qualquer nó ROS de visão precisa rodar dentro do `isac-sim` (via `docker exec`), como o coordenador.
- O Fuel (`fuel.gazebosim.org`) responde e tem modelos reais: `OpenRobotics/JanSport Backpack Red`, `OpenRobotics/Construction Cone`, `OpenRobotics/Cardboard box`, `OpenRobotics/Fridge`, canecas e bolas. Não há garrafa amarela com tampa preta.
- O mapa `maze` tem paredes azul-escuras: um alvo azul pode se confundir com elas em detecção por cor.

## Opções para o detector (nada foi medido)

| Opção | Ideia | Prós | Contras e riscos |
| --- | --- | --- | --- |
| A. Segmentação por cor (HSV) + forma | Procurar a cor e o formato do catálogo | Sem dependência nova; milissegundos; já cabe na imagem | Não é um "modelo"; azul × parede; só serve para alvos de cor lisa |
| B. YOLO treinado em COCO (nano) + cor no recorte | Classe (`bottle`, `backpack`, `cup`) e depois cor | Leve; conhecido | Só vê classes COCO (sem cone, caixa, bola com garantia); não reconhece primitivas do Gazebo |
| C. YOLO-World ou YOLOE (vocabulário aberto) | Pedir "yellow bottle with black cap" por texto | Casa com o pedido em linguagem natural | Precisa PyTorch ou exportação para ONNX; atributos compostos não garantidos; custo na CPU desconhecido |
| D. Qwen3.5-4B com visão (`ISAC_LLM_VISAO=1`) sobre o recorte | O modelo já em uso confere o atributo | Sem modelo novo; entende descrição completa | +0,7 GB; latência na CPU desconhecida (a espera de confirmação é de 10 s); o código só envia texto |
| E. Combinação | Detector rápido (A, B ou C) propõe caixas; D confere só na confirmação | Usa cada peça onde é forte | Mais partes e mais pontos de falha |

O mundo simulado também é uma escolha: **primitivas** (cilindros, caixas, sem download, reproduzível, só serve às opções A e E) ou **modelos do Fuel** (realistas, exigem download e licença, permitem testar B, C e D, mas não resolvem a garrafa amarela).

## Opções para a ordem do operador

| Opção | Ideia | Prós | Contras |
| --- | --- | --- | --- |
| 1. Só pela LLM | Nova ação `ir_ate` no orquestrador | Reaproveita o fluxo | 3 a 30 s de latência; o modelo erra o tempo e inventa ações; "pare tudo" não é imediato |
| 2. Caminho rápido por regras + LLM de reserva | Interpretar "robotN … vá …" por regras; frases fora do padrão vão à LLM | Resposta em segundos; determinístico no que é crítico | Duas vias para manter |
| 3. Comando direto no `falar.py` | Publicar a meta sem passar pelo coordenador | Simples | Quebra a regra "um dono por robô"; o coordenador continuaria mandando |

## Riscos e perguntas em aberto

- Falso positivo: um único relato errado hoje marca o objeto como `localizado` e **não há como retirá-lo**.
- Custo de três câmeras RGB-D (mais a nuvem de pontos que a ponte também publica). Os sensores da Create 3 já derrubaram a simulação para 11–26% do tempo real.
- O que o robô faz ao chegar ao ponto da ordem, e se coordenadas livres são aceitas além de lugares nomeados.
- A avaliação é no simulador ou no robô físico? (pergunta ao coordenador da disciplina, ainda sem resposta)

## Medições que decidem (antes de escolher o detector)

| # | Medição | Decide |
| --- | --- | --- |
| M1 | Tempo real com 3 câmeras a 30, 10 e 5 Hz, com e sem a nuvem de pontos | Taxa da câmera e se a nuvem é desligada |
| M2 | Quadros gravados na simulação, com a posição real conhecida, percorrendo o mapa | Conjunto de teste de todos os detectores |
| M3 | Acertos, falsos positivos (com distratores), erro de posição e latência na CPU, por opção do quadro acima | Opção do detector |
