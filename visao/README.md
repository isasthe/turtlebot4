# visao/: visão no mundo real

Tudo aqui é para os **TurtleBot 4 físicos**: o YOLO11n próprio dentro da câmera OAK-D, a conferência de cor e a posição dos objetos no chão.

| Arquivo | O que é |
| --- | --- |
| [`visao.md`](visao.md) | Como converter e rodar o modelo, medições, limites e decisões |
| [`proximos-passos.md`](proximos-passos.md) | O que falta, na ordem |
| [`../scripts/implantar_visao.sh`](../scripts/implantar_visao.sh) | No PC: copia o modelo e o nó para a Raspberry do robô e carrega o modelo na câmera (ou volta ao de fábrica) |
| [`carregar_modelo.sh`](carregar_modelo.sh) | Na Raspberry: recarrega o driver da câmera com o modelo, ou volta ao de fábrica |
| [`medir.py`](medir.py) | Na Raspberry: mede por classe o que a câmera detecta numa cena parada (confiança, cor, distância no chão); grava `.json` e `.png`. `HORIZONTE=` ajusta o horizonte do robô |
| [`ver_deteccoes.py`](ver_deteccoes.py) | No PC (`isac-lab`): desenha as caixas de `/robotN/visao/deteccoes` sobre a imagem da câmera, em `/missao/robotN/deteccoes_imagem`, para o RViz (`sim/localizacao-camera-lab.rviz`) |
| [`no_camera.py`](no_camera.py) | Na Raspberry: nome, limiar, cor e posição de cada detecção, em `/robotN/visao/deteccoes`; avisa o coordenador em `/missao/observacao` |
| [`resumir_log.py`](resumir_log.py) | No PC: resume o `no_camera.log` por trecho (objeto, confiança, distância e destino de cada detecção), para a medição parada |

## O que está em outro lugar

| Assunto | Onde |
| --- | --- |
| **Visão na simulação** (YOLOE, HSV, Gazebo) | [`docs/sistema/visao.md`](../docs/sistema/visao.md) |
| Testes de objetos no Gazebo | [`docs/registros/`](../docs/registros/) |
| Treino do YOLO11n | [`treino_visao/`](../treino_visao/como-rodar.md) |
| Detectores, cor e cálculo de posição (código usado nos dois mundos) | [`missao/detectores.py`](../missao/detectores.py), [`missao/percepcao_camera.py`](../missao/percepcao_camera.py) |
| Câmera, energia da USB e rede dos robôs | [`docs/laboratorio/rede-e-docas-da-frota.md`](../docs/laboratorio/rede-e-docas-da-frota.md) |
