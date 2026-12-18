# sim/

Peças da simulação que rodam **dentro do container** (`scripts/sim.sh`). Os launches de navegação, localização e simulação vêm dos pacotes oficiais do TurtleBot 4; aqui fica só o que equipe_t7 acrescenta.

| Arquivo | O que faz |
| --- | --- |
| [`sim.launch.py`](sim.launch.py) | Launch da frota: Gazebo com o mundo, um a três TurtleBots com namespace (`/robot1`…), cada um com AMCL e Nav2, e um só RViz. Argumentos: poses das docas, câmeras, passo da física, fator de tempo real (`tempo_real`), janela do Gazebo. Mundos gerados (`sim/mundos`) só rodam sem a janela: o launch oficial com janela fixa o caminho dos mundos |
| [`mapa_para_mundo.py`](mapa_para_mundo.py) | Gera um mundo do Gazebo a partir de um mapa de ocupação (`sim/mundos/<nome>.sdf` e `.stl`, fora do Git): colisão em caixas e visual numa malha só. Com 857 visuais separados, a simulação caía a 30% do tempo real; com a malha, ~100%. O `subir.sh --config missao/config/lab-sim.yaml` diz o comando quando o mundo falta |
| [`esperar_robo.py`](esperar_robo.py) | Espera a localização e o controle de rodas de um robô antes de subir o próximo |
| [`retomar_nav2.py`](retomar_nav2.py) | Ativa os nós do Nav2 que ficaram parados numa subida parcial ("Aborting bringup"). Também serve ao laboratório: o `missao/preparar.sh` e o `scripts/ambiente_lab.sh` o usam |
| [`frota.rviz`](frota.rviz) | Configuração do RViz da frota: mapa, robôs, metas e marcadores da missão |
| [`frota-visao.rviz`](frota-visao.rviz) | Igual à `frota.rviz`, mais as imagens e detecções das três câmeras (`subir.sh`, padrão; `--sem-visao` usa a `frota.rviz`). Ao mudar uma, mude a outra |

Como rodar a missão na simulação: [guia](../docs/guias/como-rodar-simulacao.md).
