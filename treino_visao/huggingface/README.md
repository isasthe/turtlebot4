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
*YOLO11n fine-tuned to detect Rubik's cubes by reusing one COCO class slot, training only the detection head.*

## Uso

```python
# pip install ultralytics==8.4.228 huggingface_hub
from huggingface_hub import hf_hub_download
from ultralytics import YOLO

# o repo_id é o desta página
peso = hf_hub_download(repo_id="Roberto2799/yolo11n-rubiks-cube", filename="versao2_final_ep40.pt")
YOLO(peso).predict(source=0, show=True)
```

SHA-256 do peso: `7a3f3ce44a60f2dd39bfb286fe311b6e77e014d32dc2294d206fe5ddee9d6e52`

## Treino

- Congelados o backbone e o neck (`freeze=23`); treinou só a cabeça `Detect`.
- 13.866 imagens de treino: 12.000 do COCO train2017 (replay, contra o esquecimento) e 1.866 de cubos e bolas.
- Pseudo-rótulos do `yolo11m` (confiança ≥ 0,5) nas imagens de cubos e bolas.
- 40 épocas, `imgsz=640`, `batch=32`, AdamW `lr0=0.000119`, `close_mosaic=10`, `seed=0`, uma GPU T4.

## Resultados

Mesma GPU (T4, batch 32) para os dois modelos.

| Conjunto | Imagens | Métrica | yolo11n | este modelo |
| --- | --- | --- | --- | --- |
| COCO val2017, 79 classes | 5.000 | mAP50-95 | 0,395 | 0,387 |
| Cubo, teste ai-minor | 34 | mAP50 | 0,023 | 0,866 |
| Cubo, teste Ziad | 53 | mAP50 | 0,000 | 0,865 |
| Cubo, teste Ayush | 65 | mAP50 | 0,109 | 0,844 |
| Bola, teste Open Images | 80 | mAP50 | 0,638 | 0,780 |

No `yolo11n`, a classe 78 ainda é `hair drier`; os números dele no cubo servem só de piso.

## Limitações

- **Em uso real o resultado é bem menor que o do teste.** Em clipes de webcam com um cubo real, o modelo detectou
  o cubo em 6% dos quadros a 0,5 m e em 41% a 1 m.
- Os testes de cubo são pequenos. Esta configuração foi escolhida depois de outra (`freeze=11`) falhar no mesmo
  teste, então os números podem estar otimistas.
- No teste Ayush, pessoa e ambiente são os mesmos do treino.
- A classe `hair drier` deixou de existir.
- Ainda não foi exportado nem testado na câmera OAK-D.

## Dados e créditos

As imagens **não** são distribuídas aqui.

- [COCO 2017](https://cocodataset.org) (anotações CC BY 4.0)
- [ai-minor/rubiks-cube-detector](https://universe.roboflow.com/ai-minor/rubiks-cube-detector), v4 (CC BY 4.0)
- [ziads-workspace-2sz5p/cube-tracker-nihd1](https://universe.roboflow.com/ziads-workspace-2sz5p/cube-tracker-nihd1) (CC BY 4.0)
- [ayush-anand-6nghe/rubiks-cube-detection-crwey](https://universe.roboflow.com/ayush-anand-6nghe/rubiks-cube-detection-crwey) (CC BY 4.0)
- [Open Images V7](https://storage.googleapis.com/openimages/web/index.html) (anotações CC BY 4.0; imagens CC BY 2.0)

Modelo base e biblioteca: [Ultralytics YOLO11](https://github.com/ultralytics/ultralytics), AGPL-3.0.
