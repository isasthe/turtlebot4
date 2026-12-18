# Driver de fábrica da OAK-D Pro: o que as fontes oficiais dizem (18/12/2026)

**Pergunta:** o driver de fábrica do TurtleBot 4 já nos dá o que precisamos (RGB e, se ligada, a profundidade) sem o driver que subíamos no robô (`visao/carregar_modelo.sh`, ~80 s por robô, cai quando a câmera desliga na doca)?

**Resposta curta (atualizada em 18/12, com robô): sim.** O `param set RGBD` + `stop`/`start` ligou a profundidade em 28 a 30 s, a ~29 Hz, sem `over-current`, nos robôs 1 e 2; sobrevive à doca; o reinício desfaz ([registro](../registros/2026-12-18-driver-camera-e-quadros/README.md)). Falta medir a banda no PC. *Texto original, antes do teste:* provavelmente sim, sem recarregar nada. Os parâmetros `i_` do driver valem na inicialização da câmera, e o próprio driver os relê no `stop`/`start` da câmera. Então bastaria `ros2 param set` e `stop_camera`/`start_camera` no driver que já está no ar. *(Escrito antes dos testes; ver o resultado acima.)* É leitura da documentação (veja "Testes obrigatórios").

Conferência: **estática** na pesquisa; **com robô** nos testes de 18/12 (registro acima). Pesquisa feita por um subagente com as páginas abaixo, e conferida contra os nossos scripts.

## Fatos documentados

| Tema | O que diz | Fonte |
|---|---|---|
| Configuração de fábrica | `oakd_pro.yaml`: `i_pipeline_type: RGB`, `i_nn_type: none`, `i_usb_speed: SUPER_PLUS`, RGB 1280×720 (ISP de 1080p), 30 fps, prévia `i_preview_size: 250` com `i_keep_preview_aspect_ratio: true`, `i_low_bandwidth: true`, `i_publish_topic: false` | [oakd_pro.yaml](https://github.com/turtlebot/turtlebot4_robot/blob/humble/turtlebot4_bringup/config/oakd_pro.yaml), [oakd.launch.py](https://github.com/turtlebot/turtlebot4_robot/blob/humble/turtlebot4_bringup/launch/oakd.launch.py) (componente `oakd` no `oakd_container`) |
| Trocar parâmetros com o driver no ar | "Parameters that begin with `r_` can be freely modified during runtime… Parameters that begin with `i_` are set when camera is initializing, to change them you have to call stop and start services." | [depthai-ros, driver](https://docs.luxonis.com/software/ros/depthai-ros/driver.md) |
| Profundidade | `camera.i_pipeline_type: RGBD` publica RGB + profundidade; não há configuração RGBD oficial do TurtleBot 4 | o mesmo |
| Câmera na doca | "automatic power-saving mode that shuts down the OAK-D topics when the robot is docked"; o `turtlebot4_node` (parâmetro `power_saver`, padrão `true`) chama `oakd/stop_camera` ao acoplar e `oakd/start_camera` ao desacoplar | [FAQ](https://turtlebot.github.io/turtlebot4-user-manual/troubleshooting/faq.html), [turtlebot4.cpp](https://github.com/turtlebot/turtlebot4/blob/humble/turtlebot4_node/src/turtlebot4.cpp) |
| Parar a câmera | "pipeline is removed from the device. Topics are also removed when camera is stopped." | [driver](https://docs.luxonis.com/software/ros/depthai-ros/driver.md) |
| Energia | OAK-D Pro na Raspberry: 5 V, 1 A, 5 W; USB 3 "highly recommended". Nenhum aviso oficial de `over-current` | [power budget](https://turtlebot.github.io/turtlebot4-user-manual/electrical/power_budget.html), [sensors](https://turtlebot.github.io/turtlebot4-user-manual/software/sensors.html) |
| YOLO no PC | Nenhum tutorial oficial roda detecção no PC sobre a prévia; os exemplos de IA rodam na câmera. Nenhuma orientação de banda para vários robôs com câmera no Wi-Fi | [sensors](https://turtlebot.github.io/turtlebot4-user-manual/software/sensors.html), [multiple robots](https://turtlebot.github.io/turtlebot4-user-manual/tutorials/multiple_robots.html) |

## Inferências (não provadas)

- **Profundidade sem os ~80 s:** `ros2 param set /robotN/oakd camera.i_pipeline_type RGBD` e depois `stop_camera` e `start_camera` ligariam a profundidade no driver de fábrica, sem container nosso. Reiniciar o robô volta ao `oakd_pro.yaml`, sem gravar nada (a mesma propriedade do `carregar_modelo.sh`).
- **Doca:** como o `power_saver` só chama `stop`/`start`, os parâmetros mudados devem sobreviver ao acoplar e desacoplar. O nosso container, ao contrário, caía.
- **Prévia 640×360 de 17/12:** a fonte não explica como `i_preview_size` e `i_keep_preview_aspect_ratio` viram largura × altura. 640×360 é 16:9, o formato do sensor. A causa provável é algum parâmetro diferente do `oakd_pro.yaml` no nó que rodava. Conferir com `ros2 param dump /robotN/oakd`.
- O `over-current` de 07/12 e 09/12 foi com a **rede na câmera e a profundidade juntas**. A profundidade sozinha não cortou (robot1 em 09/12; robot3 por 5 min em 17/12, [rede e docas](../laboratorio/rede-e-docas-da-frota.md)).

## Testes obrigatórios (com robô, antes de decidir)

Passo a passo, com comandos e critérios: [roteiro de 18/12](../laboratorio/roteiro-2026-12-18-driver-camera.md).

Um robô fora da doca e nada nosso carregado na câmera (robô recém-ligado). Anotar commit, versão do driver (`dpkg -l | grep ros-humble-depthai`) e resultado.

1. **Parâmetros de fábrica:** `ros2 param dump /robotN/oakd`. A prévia que chega ao PC é 250×250 ou 640×360? Isso explica o 640×360 de 17/12.
2. **Profundidade pelo driver de fábrica:** `ros2 param set /robotN/oakd camera.i_pipeline_type RGBD`, depois `ros2 service call /robotN/oakd/stop_camera std_srvs/srv/Trigger '{}'` e `start_camera`. Medir o tempo até o tópico de profundidade chegar, os `over-current` em 5 min (`journalctl -k`) e a temperatura.
3. **Doca:** acoplar e desacoplar pelo Nav2 ou pelo painel. A profundidade volta sozinha depois do `start_camera` do `power_saver`?
4. **Reinício:** depois de reiniciar o robô, a câmera volta ao `oakd_pro.yaml` (nada fica gravado)?

Se 2 e 3 passarem, o `carregar_modelo.sh` deixa de ser necessário para a profundidade. Antes de usá-la, a decisão de 17/12 (horizonte calibrado, sem profundidade) precisa ser revista, e a banda com 3 robôs medida. Pendência: [D, profundidade](../entregas/entrega-final-pendencias.md#d-visão-com-os-objetos-reais).
