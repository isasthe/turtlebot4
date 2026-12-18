# visao/: visão no mundo real

A visão roda **no PC** desde 18/12 ([ADR-001](../docs/decisoes/ADR-001-visao-no-pc.md)). Os robôs só publicam a câmera com o driver de fábrica; nada é implantado neles.

| Arquivo | O que é |
| --- | --- |
| [`no_pc.py`](no_pc.py) | **A visão da missão.** Um processo para todos os robôs. Assina a prévia 640×640 e a profundidade 640×360 de cada robô e roda o YOLO11n ajustado (`treino_visao/pesos/fase1_ep30.pt`). Emparelha a profundidade com a prévia de carimbo mais próximo e põe cada detecção no mapa pela profundidade, ou pelo chão (horizonte) como reserva. Publica em `/robotN/visao/deteccoes` e avisa o coordenador em `/missao/observacao` |
| [`comum.py`](comum.py) | O que o `no_pc.py` e o `no_camera.py` dividem: nomes e limiares por classe, cor, largura da garrafa, alcance, quadros seguidos e motivo de cada descarte |
| [`visao.md`](visao.md) | Medições e decisões no robô real: limiares, posição no chão, alcance |
| [`test_no_pc.py`](test_no_pc.py) | Testes sem ROS do `no_pc.py` e do `comum.py` |

A calibração de cada robô (linha do horizonte e correção da profundidade) fica em [`scripts/robos.sh`](../scripts/robos.sh).

**Legado (`--visao robo`):** o modelo carregado no chip da OAK-D e um nó em cada Raspberry. Foi o caminho até 16/12 e continua disponível como opção.

| Arquivo | O que é |
| --- | --- |
| [`no_camera.py`](no_camera.py) | Na Raspberry: o nó que lê as detecções da câmera e publica como o `no_pc.py` |
| [`carregar_modelo.sh`](carregar_modelo.sh) | Na Raspberry: recarrega o driver da câmera com o modelo, ou volta ao de fábrica |
| [`../scripts/implantar_visao.sh`](../scripts/implantar_visao.sh) | No PC: copia o modelo e o nó para o robô |
| [`test_no_camera.py`](test_no_camera.py) | Testes do `no_camera.py` |

**Em outro lugar:**
- o driver de fábrica da câmera: [referência](../docs/referencias/driver-oakd-de-fabrica.md);
- o treino do YOLO11n: [`treino_visao/`](../treino_visao/huggingface/README.md);
- a visão da simulação (YOLOE e HSV): `missao/percepcao_camera.py` e `missao/detectores.py`.
