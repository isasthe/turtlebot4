---
license: agpl-3.0
library_name: ultralytics
pipeline_tag: object-detection
base_model: Ultralytics/YOLO11
language: pt
tags:
  - yolo11
  - fine-tuning
  - rubiks-cube
  - robotics
---

# YOLO11n com cubo mágico (80 classes)

YOLO11n pré-treinado no COCO, ajustado para detectar **cubo mágico** sem mudar o formato da saída: a classe 78
(`hair drier`) passou a ser `rubiks_cube`. A classe 32 (`sports ball`) recebeu reforço com bolas reais.
*YOLO11n fine-tuned to detect Rubik's cubes by reusing one COCO class slot. Two checkpoints are provided.*

## Qual peso usar

| Arquivo | O que treinou | Época | Quando usar |
| --- | --- | --- | --- |
| **`fase1_ep30.pt`** | neck e cabeça (`freeze=11`, backbone congelado) | 30 | **Principal.** Reconhece melhor um cubo real; é o usado no robô (TurtleBot 4, câmera OAK-D) |
| `versao2_final_ep40.pt` | só a cabeça `Detect` (`freeze=23`) | 40 | Reserva. Perde menos nas outras classes do COCO |

## Uso

```python
# pip install ultralytics==8.4.228 huggingface_hub
from huggingface_hub import hf_hub_download
from ultralytics import YOLO

# ou filename="versao2_final_ep40.pt"
peso = hf_hub_download(repo_id="Roberto2799/yolo11n-rubiks-cube", filename="fase1_ep30.pt")
YOLO(peso).predict(source=0, show=True)
```

SHA-256 dos pesos:

- `fase1_ep30.pt`: `31f5ae63eb4eb6fec96021f2aab8c61abf823bf123318a6bb99ef086b55d06c4`
- `versao2_final_ep40.pt`: `7a3f3ce44a60f2dd39bfb286fe311b6e77e014d32dc2294d206fe5ddee9d6e52`

## Treino

Comum aos dois:

- 13.866 imagens de treino: 12.000 do COCO train2017 (replay, contra o esquecimento) e 1.866 de cubos e bolas.
- Pseudo-rótulos do `yolo11m` (confiança ≥ 0,5) nas imagens de cubos e bolas.
- Treino de 40 épocas, `imgsz=640`, `batch=32`, AdamW `lr0=0.000119`, `close_mosaic=10`, `seed=0`, uma GPU T4.

A diferença é o congelamento (`freeze=11` ou `freeze=23`) e a época escolhida (30 ou 40).

## Resultados

### Conjuntos de teste

Mesma GPU (T4, batch 32) para os três modelos.

| Conjunto | Imagens | Métrica | yolo11n | `fase1_ep30` | `versao2_final_ep40` |
| --- | --- | --- | --- | --- | --- |
| COCO val2017, 79 classes | 5.000 | mAP50-95 | 0,395 | 0,371 | 0,387 |
| Cubo, teste ai-minor | 34 | mAP50 | 0,023 | 0,916 | 0,866 |
| Cubo, teste Ziad | 53 | mAP50 | 0,000 | 0,937 | 0,865 |
| Cubo, teste Ayush | 65 | mAP50 | 0,109 | 1,000 | 0,844 |
| Bola, teste Open Images | 80 | mAP50 | 0,638 | 0,813 | 0,780 |

No `yolo11n`, a classe 78 ainda é `hair drier`; os números dele no cubo servem só de piso.

### Webcam, objetos reais

Parte dos quadros com detecção, nos mesmos 1.145 quadros.

| Objeto | `fase1_ep30` | `versao2_final_ep40` |
| --- | --- | --- |
| Cubo | 59% | 22% |
| Garrafa | 79% | 78% |
| Urso de pelúcia | 61% | 60% |
| Bola | 45% | 51% |

### Na câmera OAK-D

Os modelos foram convertidos para `.blob` (RVC2, entrada 640, 6 shaves) e estão na pasta `oakd/`, cada um com o `.json`
de configuração do driver (`ep30` é o `fase1_ep30`, `final` é o `versao2_final_ep40`). O `.json` aponta o blob em
`/home/ubuntu/isac_visao/` (a Raspberry do TurtleBot 4); em outro caminho, ajuste `model.model_name`.

SHA-256 dos arquivos de `oakd/`:

- `ep30.blob`: `ea81c64a3f0ef4f967cb177feb00e0cf724eb25bfc704f38d0d540c386099efe`
- `ep30.json`: `20fe1b41833b9aa00b2f664d2f8ab2b5e8257281bc590966dd3de27bc0f3f6a0`
- `final.blob`: `ef5d558721dd3f56cdd6654102464248d0ebafc2f82a012c6d0563b22de981cd`
- `final.json`: `5816d7c65d0f781854e2523da0b800fc3f276c949ed9358283f29646e024d821`

Numa cena de teste no robô, com garrafas e cubo no chão, o `fase1_ep30` viu o cubo em 21% a 39% dos quadros, e o
`versao2_final_ep40` não o detectou.

## Limitações

- O `fase1_ep30` **não cumpre a meta definida para o COCO** (mAP50-95 ≥ 0,380): perde 2,4 pontos em relação ao
  `yolo11n`. A escolha dele como principal veio dos testes com objetos reais.
- **Em uso real o resultado é bem menor que o dos testes de cubo** e varia com distância, face visível e cena.
- Os testes de cubo são pequenos. As configurações e a época foram escolhidas olhando para eles, então os números
  podem estar otimistas.
- No teste Ayush, pessoa e ambiente são os mesmos do treino.
- A classe `hair drier` deixou de existir.
- Os testes reais cobrem poucos ambientes.

## Dados e créditos

As imagens **não** são distribuídas aqui.

- [COCO 2017](https://cocodataset.org) (anotações CC BY 4.0)
- [ai-minor/rubiks-cube-detector](https://universe.roboflow.com/ai-minor/rubiks-cube-detector), v4 (CC BY 4.0)
- [ziads-workspace-2sz5p/cube-tracker-nihd1](https://universe.roboflow.com/ziads-workspace-2sz5p/cube-tracker-nihd1) (CC BY 4.0)
- [ayush-anand-6nghe/rubiks-cube-detection-crwey](https://universe.roboflow.com/ayush-anand-6nghe/rubiks-cube-detection-crwey) (CC BY 4.0)
- [Open Images V7](https://storage.googleapis.com/openimages/web/index.html) (anotações CC BY 4.0; imagens CC BY 2.0)

Modelo base e biblioteca: [Ultralytics YOLO11](https://github.com/ultralytics/ultralytics), AGPL-3.0.
