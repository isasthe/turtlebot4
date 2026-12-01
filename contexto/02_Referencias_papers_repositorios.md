# Biblioteca técnica do projeto

*AKCIT / Physical AI — Documento 02 — 26 nov 2026 — Planejamento técnico*

Referências científicas, repositórios e documentação oficial • leitura orientada

## 1. Papers prioritários

[Wang et al. — LLM-MCoX (2025)](https://arxiv.org/abs/2509.26324) — Preprint sobre coordenação LLM, atribuição de waypoints, mapa e estados compartilhados. A versão consultada relata 22,7% de redução de tempo de exploração e 50% de ganho de eficiência de busca em grandes ambientes com seis robôs; resultados não transferíveis diretamente. Estudar arquitetura e comparação com greedy/Voronoi, não copiar o SLAM.

[Wang et al. — Semantic Area Graph Reasoning, SAGR (2026)](https://arxiv.org/abs/2604.16263) — Preprint de 17/04/2026. Abstração topológica-semântica para a LLM atribuir regiões e planejamento determinístico executar navegação. Em 100 cenários Habitat-Matterport3D, relata ganho de busca de até 18,8% em ambientes grandes. Adaptar grafo de regiões fixas, sem reconstrução incremental.

[Burgard et al. — Collaborative multi-robot exploration (2000)](https://www.cs.cmu.edu/~dfox/abstracts/exploration-ICRA2000.abstract.html) — Fundamento de atribuição por custo e utilidade, reduzindo duplicação de cobertura. Inspiração algorítmica, não implementação ROS 2 pronta.

## 2. Repositórios diretamente relevantes

[Vidal — My_Turtle](https://github.com/vidal56/My_Turtle) — Referência prática principal; ZIP revisado localmente. Patrol, bringup, pose inicial, LLM e validador. Ainda não é frota simultânea; adaptar containers, mapa e execução concorrente.

[Roberto207/physical_ai](https://github.com/Roberto207/physical_ai) — Base do trio. README consultado; revisão de todos os arquivos pendente.

[shulnak09/multi_robot_navigation_ROS2](https://github.com/shulnak09/multi_robot_navigation_ROS2) — Prioridade semana 1: README descreve três TurtleBot 3 físicos, mapa comum e RViz. Estudar lab_three_robot_nav.launch.py, send_fleet_goals.py, fleet_rviz_bridge.py, set_initial_pose.py e fleet_status.py. Adaptar, não copiar parâmetros de TB3.

[anurag09011995/multi-robot-coverage-nav2](https://github.com/anurag09011995/multi-robot-coverage-nav2) — Humble, Nav2, AMCL, grade de cobertura e dispatcher BFS. Prioridade para alocação dinâmica e reservas.

[MikeDegany/MultiRobot_Mapping](https://github.com/MikeDegany/MultiRobot_Mapping) — Comunicação e mapeamento colaborativo; estudar rede/arquitetura, não implantar SLAM colaborativo por padrão.

[Loki-Silvres/Mobile-Swarm-Navigation](https://github.com/Loki-Silvres/Mobile-Swarm-Navigation) — Integração de busca, visão, LLM e navegação. Comparar separação de responsabilidades.

[Open-RMF/rmf_demos](https://github.com/open-rmf/rmf_demos) — Conceitos de gerenciamento de frotas e tráfego. Não instalar toda a stack no MVP.

## 3. Documentação oficial — ordem de leitura

[R1 · Multiple Robots](https://turtlebot.github.io/turtlebot4-user-manual/tutorials/multiple_robots.html) — Humble: namespaces, spawn do segundo/terceiro robô; alerta de suporte parcial.

[R2 · TurtleBot 4 Simulator](https://turtlebot.github.io/turtlebot4-user-manual/software/turtlebot4_simulator.html) — Parâmetros de mundo, mapa, localização e spawn; escolher Humble/Ignition.

[R3 · Generating a Map](https://turtlebot.github.io/turtlebot4-user-manual/tutorials/generate_map.html) — Gerar e salvar um mapa comum.

[R4 · Navigation](https://turtlebot.github.io/turtlebot4-user-manual/tutorials/navigation.html) — AMCL, Nav2, pose inicial e metas.

[R5 · TurtleBot4 Navigator](https://turtlebot.github.io/turtlebot4-user-manual/tutorials/turtlebot4_navigator.html) — Interface de controle oficial, docking e undocking.

[R7 · Networking](https://turtlebot.github.io/turtlebot4-user-manual/setup/networking.html) — Simple Discovery versus Discovery Server; central de comando.

[R7a · Discovery Server](https://turtlebot.github.io/turtlebot4-user-manual/setup/discovery_server.html) — Servidor, IDs e configuração de múltiplos robôs físicos.

[R9 · TurtleBot 4 Desktop](https://turtlebot.github.io/turtlebot4-user-manual/software/turtlebot4_desktop.html) — Visualização e diagnósticos em RViz.

[R10 · TurtleBot 4 Setup](https://turtlebot.github.io/turtlebot4-user-manual/software/turtlebot4_setup.html) — Configuração dos robôs reais, namespaces e RMW.

[R6 · Nav2 Simple Commander — Humble](https://api.nav2.org/nav2-humble/html/md_nav2_simple_commander_README.html) — API e padrão de polling; conferir assinatura instalada.

[R6a · BasicNavigator — fonte Humble](https://api.nav2.org/nav2-humble/html/robot__navigator_8py_source.html) — Implementação, estado de tarefas, getPath e cancelamento.

[R6b · TurtleBot4Navigator — fonte Humble](https://github.com/turtlebot/turtlebot4/blob/humble/turtlebot4_navigation/turtlebot4_navigation/turtlebot4_navigator.py) — Ver métodos bloqueantes e parâmetros.

[R8 · Issue #640, TurtleBot4](https://github.com/turtlebot/turtlebot4/issues/640) — Relato de TF e sobreposição no mapa; issue não constitui solução oficial.

[R11 · ROS 2 Humble](https://docs.ros.org/en/humble/index.html) — Actions, QoS, TF2, launch, executores; fundamentos.

[Índice Resources (manual enviado)](https://turtlebot.github.io/turtlebot4-user-manual/overview/resources.html) — Inventário integral de links nas próximas páginas.

## 4. Resources — inventário oficial (1/2)

Todos os links listados na seção Resources do manual v2.0.1 foram inventariados. A prioridade é Humble; URLs de versões legadas são incluídas para completude, não para instalação. Não houve leitura integral de cada repositório externo.

[Ubuntu 20.04 LTS](https://releases.ubuntu.com/20.04/) — Legado.

[Ubuntu 22.04 LTS](https://releases.ubuntu.com/22.04/) — Base típica do Humble.

[Ubuntu 24.04 LTS](https://releases.ubuntu.com/24.04/) — Não migrar nesta entrega.

[Raspberry Pi Imager](https://www.raspberrypi.com/software/) — Imagens e configuração.

[Raspberry Pi Pinout](https://pinout.xyz/) — Hardware, baixa prioridade.

[ROS 2 documentação Humble](https://docs.ros.org/en/humble/index.html) — Fundamentos.

[ROS 2 Humble instalação Ubuntu](https://docs.ros.org/en/humble/Installation/Ubuntu-Install-Debians.html) — Instalação.

[Nav2 documentação](https://docs.nav2.org/) — Planejamento e costmaps; conferir versão.

[Nav2 GitHub](https://github.com/ros-planning/navigation2) — Código-fonte e branch Humble.

[SLAM Toolbox](https://github.com/SteveMacenski/slam_toolbox) — Mapeamento prévio.

[TurtleBot 4 Common](https://github.com/turtlebot/turtlebot4) — Navigator, configuração e descrição.

[TurtleBot 4 Desktop](https://github.com/turtlebot/turtlebot4_desktop) — RViz.

[TurtleBot 4 Simulator](https://github.com/turtlebot/turtlebot4_simulator) — Launches Humble.

[TurtleBot 4 Robot](https://github.com/turtlebot/turtlebot4_robot) — Stack embarcada.

[TurtleBot 4 Setup](https://github.com/turtlebot/turtlebot4_setup) — Rede e parâmetros.

[TurtleBot 4 Examples](https://github.com/turtlebot/turtlebot4_examples) — Exemplos oficiais.

[TurtleBot 4 Tutorials](https://github.com/turtlebot/turtlebot4_tutorials) — Exemplos de patrulha e LLM.

[TurtleBot 4 Images](http://download.ros.org/downloads/turtlebot4/) — Imagens do sistema.

[TurtleBot 4 Hardware](https://github.com/turtlebot/turtlebot4-hardware) — Hardware.

## 5. Resources — inventário oficial (2/2)

[Create 3 — produto](https://edu.irobot.com/what-we-offer/create3) — Base móvel.

[Create 3 — hardware](https://iroboteducation.github.io/create3_docs/hw/overview/) — Sensores e base.

[Create 3 — elétrica](https://iroboteducation.github.io/create3_docs/hw/electrical/) — Hardware.

[Create 3 Simulator](https://github.com/iRobotEducation/create3_sim) — Simulação da base.

[Create 3 Messages](https://github.com/iRobotEducation/irobot_create_msgs) — Actions, estado e docking.

[Create 3 Examples / Republisher](https://github.com/iRobotEducation/create3_examples) — Exemplos.

[Luxonis OAK-D-Lite](https://docs.luxonis.com/projects/hardware/en/latest/pages/DM9095.html) — Câmera, se presente.

[Luxonis OAK-D-Pro](https://docs.luxonis.com/projects/hardware/en/latest/pages/DM9098pro.html) — Câmera, se presente.

[DepthAI ROS — Humble](https://github.com/luxonis/depthai-ros/tree/humble) — Driver e dados RGB/profundidade.

[DepthAI API](https://docs.luxonis.com/projects/api/en/latest/) — Inferência e profundidade.

[SLAMTEC RPLIDAR A1](https://www.slamtec.com/en/Lidar/A1) — LiDAR.

[RPLIDAR ROS](https://github.com/allenh1/rplidar_ros) — Driver.

## 6. Complementos de visão — semana 2

[Ultralytics — YOLO-World](https://docs.ultralytics.com/models/yolo-world) — Detecção open-vocabulary; não garante atributos compostos.

[Ultralytics — Raspberry Pi](https://docs.ultralytics.com/guides/raspberry-pi) — Formatos de inferência e benchmarks; resultados de Pi 5 não equivalem à Pi 4.

[Ultralytics — Luxonis](https://docs.ultralytics.com/integrations/luxonis) — Inferência na câmera OAK e alternativas de aceleração; validar compatibilidade.

### Nota sobre evidências

Consulta web em 26/11/2026. Papers são preprints na versão consultada. Repositórios externos foram selecionados por descrição, código ou demonstrações disponíveis, não por reprodução independente. A única análise local detalhada foi do ZIP do Vidal. Antes de integrar, fixar commit/branch e licença, testar pequenos exemplos e documentar o resultado.
