# sim/

Peças da simulação que rodam **dentro do container** (`scripts/sim.sh`). Os launches de navegação, localização e simulação vêm dos pacotes oficiais do TurtleBot 4; aqui fica só o que Isac acrescenta.

| Arquivo | O que faz |
| --- | --- |
| [`sim.launch.py`](sim.launch.py) | Launch da frota: Gazebo com o mundo, um a três TurtleBots com namespace (`/robot1`…), cada um com AMCL e Nav2, e um só RViz. Argumentos: poses das docas, câmeras, passo da física, fator de tempo real (`tempo_real`), janela do Gazebo. Mundos gerados (`sim/mundos`) só rodam sem a janela: o launch oficial com janela fixa o caminho dos mundos |
| [`mapa_para_mundo.py`](mapa_para_mundo.py) | Gera um mundo do Gazebo a partir de um mapa de ocupação (`sim/mundos/<nome>.sdf` e `.stl`, fora do Git): colisão em caixas e visual numa malha só. Com 857 visuais separados, a simulação caía a 30% do tempo real; com a malha, ~100%. O `subir.sh --config missao/config/lab-sim.yaml` diz o comando quando o mundo falta |
| [`esperar_robo.py`](esperar_robo.py) | Espera a localização e o controle de rodas de um robô antes de subir o próximo |
| [`retomar_nav2.py`](retomar_nav2.py) | Ativa os nós do Nav2 que ficaram parados numa subida parcial ("Aborting bringup") |
| [`frota.rviz`](frota.rviz) | Configuração do RViz da frota: mapa, robôs, metas e marcadores da missão |
| [`frota-visao.rviz`](frota-visao.rviz) | Igual à `frota.rviz`, mais as imagens e detecções das três câmeras (`subir.sh`, padrão; `--sem-visao` usa a `frota.rviz`). Ao mudar uma, mude a outra |
| [`camera-lab.rviz`](camera-lab.rviz) | Só a imagem de um robô **físico** (`scripts/camera.sh rviz robotN`) |
| [`mapa-lab.rviz`](mapa-lab.rviz) | RViz oficial do TurtleBot 4 com a vista seguindo o robô (`base_link`): para o **SLAM** no laboratório, onde a odometria acumulada põe o mapa longe do (0, 0) |
| [`localizacao-lab.rviz`](localizacao-lab.rviz) | Igual, mas fixa no mapa e centrada na sala das docas: para a **localização** no mapa final (pose inicial e [docas](../docs/laboratorio/docas-no-mapa.md)). O `mapa-lab.rviz` só acha o robô depois da pose inicial |
| [`camera-mapa.rviz`](camera-mapa.rviz) | Câmera do `robot2` **comprimida** (~0,7 MB/s pelo Wi-Fi), para acompanhar o mapeamento |
| [`localizacao-camera-lab.rviz`](localizacao-camera-lab.rviz) | A `localizacao-lab.rviz` com o painel **Deteccoes**: a câmera do `robot2` com as caixas do YOLO, publicada por `visao/ver_deteccoes.py` (ensaio 2, 10/12) |
| [`coordenar.py`](coordenar.py) | Ensaio do dia 4: reserva de passagem e dupla verificação com três robôs, antes da missão completa ([guia 6](../docs/guias/6-coordenacao-ensaio-dia-4.md)) |
| [`preparar_coordenacao.sh`](preparar_coordenacao.sh) | Posiciona os três robôs para o ensaio do dia 4 |
