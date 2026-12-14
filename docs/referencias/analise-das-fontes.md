# Referências técnicas e decisões para equipe_t7

Revisão de `physical_ai/02_Referencias_papers_repositorios.docx` em 29/11/2026. O inventário registra **59 entradas e 58 URLs distintas**. Também conferimos as premissas de `01_Analise_geral_Physical_AI.docx` com o enunciado e o estado do repositório. A data de 03/12 para a primeira entrega é estimativa do Word e precisa de confirmação com a coordenação. O documento 03 mencionado ali não foi encontrado no workspace atual. A referência diária do repositório é o [plano da primeira semana](../entregas/semana-1-plano-e-diario.md).

A pesquisa inclui leitura primária das fontes prioritárias, revisão de arquivos dos repositórios e verificação dos links de infraestrutura e sensores. Exemplos externos foram inspecionados como código ou documentação. A evidência de execução em equipe_t7 fica nos guias de ensaio.

## O que isso muda na implementação

1. **Primeiro provar o isolamento.** Use um mundo e o par de mapa oficial, um namespace por robô e relógio compartilhado. No RViz, leia as três poses AMCL no mesmo referencial `map`. Num teste separado, confirme no laser e no costmap que um robô aparece como obstáculo para outro. Para repetir, faça 1 → 2 → 3 e guarde o primeiro sinal que falhou. O fato de duas setas aparecerem na tela comprova visualização, somente.
2. **Um cliente de ação por robô.** Verifique os servidores antes de enviar o lote. Envie metas assíncronas, guarde o retorno de cada ação por robô e registre se elas se sobrepuseram no tempo. Se uma meta for rejeitada, acompanhe as já aceitas e cancele se o ensaio exigir. Só depois acrescente uma fila de tarefas e reservas. [Exemplo de envio inspecionado](https://github.com/shulnak09/multi_robot_navigation_ROS2/blob/1b79099ded9c83d1c9611946163b1784a7764ff1/ros_multi_robot_navigation/send_fleet_goals.py#L21) · [Código do BasicNavigator Humble](https://api.nav2.org/nav2-humble/html/robot__navigator_8py_source.html)
3. **Primeira estratégia de busca.** Divida o mapa em três regiões e escolha pontos de observação. Reserve a passagem estreita por vez. Marque como inspecionado depois que houver observação, inicialmente simulada. Em seguida, compare tempo e redundância com reatribuição por menor custo navegável. A mesma cena e os mesmos alvos permitem comparar as duas estratégias.
4. **Dupla verificação.** Registre ID do robô, atributos, posição estimada, hora e evidência. Envie outro robô a uma pose de observação alcançável. Ele precisa fazer uma observação própria, enquanto os demais continuam. A tolerância espacial será medida com localização e sensor reais. Antes de iniciar qualquer tarefa, reserve tempo para retorno e um desacoplamento/acoplamento que tenha sido medido separadamente.
5. **Algoritmos de visão depois da demonstração da frota.** Use a descrição para extrair classe e atributos. Teste o detector com variantes próximas, como corpo amarelo e tampa de outra cor. Se houver profundidade alinhada, transforme a estimativa para `map` no horário da captura. Se faltar precisão, registre a pose de observação e a incerteza. Meça latência, memória e efeito na navegação na Pi 4 e no PC com a mesma sequência de imagens.

## Leitura aprofundada das abordagens mais próximas

### Papers

- **LLM-MCoX → COMRES-VLM.** As versões de 2025 usam clusters de fronteira, pistas de portas e uma entrada multimodal para atribuir destinos. A v3 combina fronteiras com esqueleto topológico e compara, entre outros, com CVRP e Voronoi. Como equipe_t7 usa um mapa conhecido, aproveitamos o estado compartilhado e a decisão de alto nível. A comparação relevante para nós seria região fixa versus reatribuição, com a mesma cena e medição própria. [v1](https://arxiv.org/abs/2509.26324v1) · [v3, método e experimentos](https://arxiv.org/html/2509.26324)
- **SAGR.** O paper separa a atribuição de regiões pela LLM, a escolha determinística de fronteiras e a execução local. Podemos descrever regiões e corredores manualmente uma vez e passar seus identificadores ao coordenador. A LLM pode priorizar regiões, enquanto o controlador estima caminho e prazo. Assim é possível testar a contribuição sem trocar a navegação. [Método e avaliação](https://arxiv.org/html/2604.16263)
- **Burgard et al.** Pontos têm utilidade de observação e custo para chegar. A cada atribuição, o algoritmo recalcula a utilidade dos pontos próximos que poderiam cobrir a mesma área. Em equipe_t7, uma reserva simples de região já testa essa ideia. Uma confirmação de objeto constitui uma revisita deliberada, com outro robô, e entra como uma tarefa distinta. [Paper completo, §§ 3 e 4](https://www.cs.cmu.edu/~reids/papers/multi-expl-icra.pdf)

### Sistema, código e limites

| Referência | O que o código ou guia mostra | Decisão para equipe_t7 |
| --- | --- | --- |
| [Vidal e Roberto](roberto-e-vidal.md) | Vidal inicia localização, publica pose e inicia Nav2. Roberto guarda o mapa do laboratório e casos de regressão. | Usar a sequência de diagnóstico e preservar o mapa. Para a frota, evitar nomes globais de containers e alterações de parâmetros sem reproduzir o erro. |
| [shulnak09, revisão 1b79099](https://github.com/shulnak09/multi_robot_navigation_ROS2/tree/1b79099ded9c83d1c9611946163b1784a7764ff1) | `send_fleet_goals.py` envia antes de esperar os resultados. `fleet_status.py` checa presença de tópicos e servidor. O launch prefixa frames e o bridge coleta TF. Código consultado é TurtleBot3 físico. | Usar o padrão das ações, mas exigir mensagens vivas, além de presença dos tópicos. Manter o RViz comum de equipe_t7 baseado nas poses AMCL, com configuração do TurtleBot 4. |
| [anurag, revisão fe6cf94](https://github.com/anurag09011995/multi-robot-coverage-nav2/tree/fe6cf94836736a0aaa98962937e53c299aadfbdd) | `coverage_dispatcher.py` reserva índices e libera na conclusão. `coverage_grid_server.py` pinta um quadrado em volta da posição de cada robô. O limiar da demo é 98% da cobertura assim definida. | Adotar reserva e liberação como ideias. A métrica de equipe_t7 mede evidência de inspeção de pontos e alvos. A consulta ao GitHub não identificou uma licença para reaproveitar o código. |
| [MikeDegany, revisão 2c1556e](https://github.com/MikeDegany/MultiRobot_Mapping/tree/2c1556e03ac7bcab1a3ab869d8ddd69d03dc2994) | O README descreve rede Wi‑Fi, TurtleBots 4 Standard, componentes no PC e um cenário de mapeamento colaborativo. Ele documenta a organização; o exemplo não demonstra nosso bringup em três robôs. | Comparar topologia de rede quando for ao lab. A configuração principal vem do manual e do perfil existente dos robôs. |
| [Loki-Silvres, revisão c289381](https://github.com/Loki-Silvres/Mobile-Swarm-Navigation/tree/c28938140a8bfa11fe6ad773c098646951b6ce68) | O README do chatbot descreve extração de intenção e interface Flask; o módulo `auto_explore` documenta fronteiras e metas. | Manter intenção separada do envio de metas. Começar no RViz e nos logs, com o servidor local que já testamos. |
| [Open-RMF, revisão 879e614](https://github.com/open-rmf/rmf_demos/tree/879e614db6c1041ca12f502e81f03f73d744eeda) | Os exemplos distinguem adaptador, gerenciador de frota, despacho e tráfego. A documentação da branch consultada usa Kilted/Ionic para a demo principal. | Modelar uma passagem como recurso com dono e prazo. A demo atual tem uma frota homogênea e um mapa; uma reserva local no coordenador cobre o primeiro teste. |

## Inventário do documento 02


### Papers

| # | Fonte | Uso, limite ou estado do link |
| --- | --- | --- |
| 1 | [COMRES-VLM, versões 1 a 3](https://arxiv.org/abs/2509.26324) | A v1/v2 se chama LLM-MCoX e relata 22,7% e 50%; o link do Word hoje abre a v3, COMRES-VLM, que relata 10,2% e 55,7% e usa outros baselines. Compare sempre a mesma versão e cenário. |
| 2 | [SAGR, v1](https://arxiv.org/abs/2604.16263) | O grafo representa regiões conectadas. A LLM prioriza regiões; a navegação geométrica executa. O ganho de até 18,8% é em cenários Habitat, com ambientes grandes, e serve como hipótese para comparação. |
| 3 | [Burgard et al., ICRA 2000](https://www.cs.cmu.edu/~dfox/abstracts/exploration-ICRA2000.abstract.html) | Atribui alvos por custo de chegada e utilidade. A utilidade da área cai quando outro robô já recebeu o alvo. Para equipe_t7, a primeira aplicação é reservar e deduplicar pontos de inspeção. |

### Repositórios

| # | Fonte | Uso, limite ou estado do link |
| --- | --- | --- |
| 4 | [Vidal · My_Turtle](https://github.com/vidal56/My_Turtle) | Base prática revisada no checkout local. Localização → pose → Nav2, patrulha e servidor LLM local. Os nomes fixos dos containers de subida impedem rodar duas cópias do script como se fossem uma frota. |
| 5 | [Roberto · physical_ai](https://github.com/Roberto207/physical_ai) | Base local para mapa e históricos de falhas, redes e TF. Os procedimentos separados e os logs ajudam a localizar regressões. Consulte a comparação local para evitar importar receitas sobrepostas. |
| 6 | [shulnak09 · frota TurtleBot3](https://github.com/shulnak09/multi_robot_navigation_ROS2) | O código confirma três namespaces e envio assíncrono das metas. O bridge pressupõe frame IDs já prefixados. Usar o padrão de envio e checagem, preservando a pilha Humble do TurtleBot 4. |
| 7 | [anurag · cobertura Nav2](https://github.com/anurag09011995/multi-robot-coverage-nav2) | Dois navegadores e uma fila BFS reservam células e liberam na conclusão. A cobertura é pintada pela posição dos robôs, sem comprovar campo de visão. Útil para a lógica de reservas, não para pontuar objetos. |
| 8 | [MikeDegany · MultiRobot_Mapping](https://github.com/MikeDegany/MultiRobot_Mapping) | O README documenta TurtleBot 4 Standard, Wi-Fi, PC central e SLAM Toolbox. Útil para entender a topologia de rede. O mapeamento colaborativo tem outra premissa de trabalho. |
| 9 | [Loki-Silvres · Mobile-Swarm-Navigation](https://github.com/Loki-Silvres/Mobile-Swarm-Navigation) | Separa extração de intenção, agendamento e exploração. O chatbot usa Flask e o módulo de exploração usa fronteiras e `/goal_pose`. Aproveitar a separação de funções como ideia. |
| 10 | [Open-RMF · rmf_demos](https://github.com/open-rmf/rmf_demos) | Demonstra tráfego e adaptadores para frotas. Aplicação pequena em equipe_t7: bloquear uma passagem por robô e liberar na saída confirmada. O README da branch principal anuncia dependências diferentes de Humble. |

### Manuais e APIs

| # | Fonte | Uso, limite ou estado do link |
| --- | --- | --- |
| 11 | [R1 · Multiple Robots](https://turtlebot.github.io/turtlebot4-user-manual/tutorials/multiple_robots.html) | Leia a aba Humble. Um launch inicia o Gazebo e outros spawns adicionam robôs. Use namespaces e poses distintos. O manual avisa que nem todas as funções são suportadas com vários robôs. |
| 12 | [R2 · Simulador](https://turtlebot.github.io/turtlebot4-user-manual/software/turtlebot4_simulator.html) | Instale os metapacotes Humble e Ignition Fortress. Confira os argumentos da versão instalada; o cenário padrão `warehouse` tem modelos externos. |
| 13 | [R3 · Gerar mapa](https://turtlebot.github.io/turtlebot4-user-manual/tutorials/generate_map.html) | Útil se for necessário corrigir ou refazer o mapa físico. Preserve YAML e imagem juntos. O mapa de ocupação sozinho não fornece a geometria do mundo Gazebo. |
| 14 | [R4 · Navigation](https://turtlebot.github.io/turtlebot4-user-manual/tutorials/navigation.html) | Localização usa mapa salvo, laser e odometria. Dê pose inicial por robô antes de verificar a ação. No Humble, localização e Nav2 recebem o namespace. |
| 15 | [R5 · TurtleBot4 Navigator](https://turtlebot.github.io/turtlebot4-user-manual/tutorials/turtlebot4_navigator.html) | Os exemplos verificam nav, patrulha e doca. O wrapper de um robô é referência para o comportamento, e ações por namespace são o contrato de execução para a frota. |
| 16 | [R7 · Networking](https://turtlebot.github.io/turtlebot4-user-manual/setup/networking.html) | Distingue descoberta simples e Discovery Server (Fast DDS). O ensaio físico deve usar a configuração que já existe no lab. Simulação usa seu próprio domínio e loopback. |
| 17 | [R7a · Discovery Server](https://turtlebot.github.io/turtlebot4-user-manual/setup/discovery_server.html) | Humble usa domínio, ID e endereço de servidor coerentes em robô e PC. Preserve as posições dos IDs na string de servidores; endereços de outro projeto não configuram o nosso. |
| 18 | [R9 · TurtleBot4 Desktop](https://turtlebot.github.io/turtlebot4-user-manual/software/turtlebot4_desktop.html) | Fornece os lançamentos oficiais de RViz. A tela comum de equipe_t7 lê o mapa e as poses por namespace; não exige juntar árvores TF brutas. |
| 19 | [R10 · TurtleBot4 Setup](https://turtlebot.github.io/turtlebot4-user-manual/software/turtlebot4_setup.html) | Referência para conferir namespace, domínio e RMW no hardware. A operação de leitura vem antes de qualquer mudança no perfil. |
| 20 | [R6 · Simple Commander Humble](https://api.nav2.org/nav2-humble/html/md_nav2_simple_commander_README.html) | `goToPose`, `isTaskComplete`, `getResult` e `cancelTask` permitem acompanhar uma tarefa. Para concorrência, pré-checar servidores, enviar metas e acompanhar resultados separadamente. |
| 21 | [R6a · Código BasicNavigator](https://api.nav2.org/nav2-humble/html/robot__navigator_8py_source.html) | `goToPose` e `getPath` sobrescrevem `goal_handle` e `result_future` na instância Humble. Separe o cliente de planejamento de uma meta em execução se precisar estimar caminhos. |
| 22 | [R6b · Código TurtleBot4Navigator](https://github.com/turtlebot/turtlebot4/blob/humble/turtlebot4_navigation/turtlebot4_navigation/turtlebot4_navigator.py) | Os métodos de conveniência de navegação e doca esperam estados; úteis para um robô e para comparar com o tutorial. Não use três chamadas bloqueantes em sequência no controlador. |
| 23 | [R8 · Issue de TF #640](https://github.com/turtlebot/turtlebot4/issues/640) | Relato do problema de vários robôs com map e TF, sem prova de solução universal. Em equipe_t7, mantenha TF isolado e compare poses com a cena do Gazebo. |
| 24 | [R11 · ROS 2 Humble](https://docs.ros.org/en/humble/index.html) | Referência de ações, QoS, launch e TF. A página direta foi bloqueada na consulta; use a [fonte oficial Humble](https://github.com/ros2/ros2_documentation/tree/humble) para resolver dúvidas. |
| 25 | [Índice oficial Resources](https://turtlebot.github.io/turtlebot4-user-manual/overview/resources.html) | Mapa de documentação e repositórios. Escolha explicitamente a aba/branch Humble quando a página também listar Jazzy ou Rolling. |

### Resources · sistema e software

| # | Fonte | Uso, limite ou estado do link |
| --- | --- | --- |
| 26 | [Ubuntu 20.04](https://releases.ubuntu.com/20.04/) | Focal é uma referência de distribuição antiga. Sem alteração na imagem Humble de equipe_t7. |
| 27 | [Ubuntu 22.04](https://releases.ubuntu.com/22.04/) | Jammy é a distribuição do container, e a opção nativa de ROS Humble no PC do laboratório. |
| 28 | [Ubuntu 24.04](https://releases.ubuntu.com/24.04/) | Noble é outra base do manual. Misturar exemplos Jazzy/Noble com os pacotes Humble/Fortress atrapalha a reprodução. |
| 29 | [Raspberry Pi Imager](https://www.raspberrypi.com/software/) | Ferramenta de gravação de sistema. Só entra se houver uma tarefa de provisionamento físico confirmada. |
| 30 | [Raspberry Pi Pinout](https://pinout.xyz/) | Mapa de pinos GPIO para eletrônica. Navegação, câmera ROS e coordenação atuais usam interfaces de software existentes. |
| 31 | [Documentação ROS 2 Humble](https://docs.ros.org/en/humble/index.html) | Mesma referência de R11. Ao ler serviços, ações ou QoS, conferir a [fonte oficial Humble](https://github.com/ros2/ros2_documentation/tree/humble). |
| 32 | [Instalar ROS Humble em Ubuntu](https://docs.ros.org/en/humble/Installation/Ubuntu-Install-Debians.html) | A [fonte oficial](https://github.com/ros2/ros2_documentation/blob/humble/source/Installation/Ubuntu-Install-Debs.rst) confirma pacotes Jammy. O link de instalação no Word não forneceu conteúdo na consulta. |
| 33 | [Documentação Nav2](https://docs.nav2.org/) | O índice consultado redireciona para Rolling. Use conceitos de planejamento e costmap e confirme nome de parâmetros e componentes na versão Humble instalada. |
| 34 | [Código Nav2](https://github.com/ros-planning/navigation2) | O endereço antigo redireciona para `ros-navigation`. Use a [branch Humble](https://github.com/ros-navigation/navigation2/tree/humble), inclusive para checar a camada de obstáculos. |
| 35 | [SLAM Toolbox](https://github.com/SteveMacenski/slam_toolbox) | Autoridade para construir ou atualizar mapa. O protótipo coordena inspeções sobre um mapa fixo e usa AMCL durante a busca. |
| 36 | [TurtleBot 4 Common](https://github.com/turtlebot/turtlebot4) | Descrição, interfaces e navegação do TurtleBot 4, incluindo configurações oficiais para consultar antes de criar YAML próprio. |
| 37 | [TurtleBot 4 Desktop](https://github.com/turtlebot/turtlebot4_desktop) | Código da visualização e ferramentas do PC. Use como fonte do launch e dos tópicos esperados em RViz. |
| 38 | [TurtleBot 4 Simulator · código](https://github.com/turtlebot/turtlebot4_simulator) | Consulte `humble` para os arquivos Ignition de bringup e spawn. Preserve mundo e mapa com geometria correspondente. |
| 39 | [TurtleBot 4 Robot](https://github.com/turtlebot/turtlebot4_robot) | Stack de hardware embarcada, útil para status e sensores físicos. Não substitui a pilha simulada no PC. |
| 40 | [TurtleBot 4 Setup · código](https://github.com/turtlebot/turtlebot4_setup) | Scripts e perfis oficiais de provisionamento. Compare domínio/RMW ao diagnosticar o lab; a configuração do robô existente é a referência. |
| 41 | [TurtleBot 4 Examples](https://github.com/turtlebot/turtlebot4_examples) | Exemplos do fabricante para interfaces ROS. Úteis para validar o comportamento de uma operação pequena antes de automatizar. |
| 42 | [TurtleBot 4 Tutorials](https://github.com/turtlebot/turtlebot4_tutorials) | Códigos de patrulha, navegação por linguagem e dock. Consulte a branch Humble e teste cada trecho na configuração de equipe_t7. |
| 43 | [TurtleBot 4 Images](http://download.ros.org/downloads/turtlebot4/) | Índice legado indisponível na consulta. Os [changelogs oficiais Humble](https://turtlebot.github.io/turtlebot4-user-manual/changelogs/humble.html) identificam a pilha da Pi. A imagem da Pi é separada da imagem Docker do PC. |
| 44 | [TurtleBot 4 Hardware](https://github.com/turtlebot/turtlebot4-hardware) | Modelos e documentação do hardware. Útil caso seja necessário verificar a instalação do sensor ou dimensões do robô. |

### Resources · robôs e sensores

| # | Fonte | Uso, limite ou estado do link |
| --- | --- | --- |
| 45 | [iRobot Create 3 · produto](https://edu.irobot.com/what-we-offer/create3) | A página comercial retornou 502. A [documentação técnica do Create 3](https://iroboteducation.github.io/create3_docs/hw/overview/) é fonte adequada para a base e sensores. |
| 46 | [Create 3 · Hardware](https://iroboteducation.github.io/create3_docs/hw/overview/) | Identifica sensores e componentes da base. Útil para correlacionar avisos de proximidade, doca e movimento ao hardware real. |
| 47 | [Create 3 · Elétrica](https://iroboteducation.github.io/create3_docs/hw/electrical/) | Referência de conexão e energia para o laboratório. Consultar só ao diagnosticar alimentação ou conexão da base, não para localizar robôs no Gazebo. |
| 48 | [Create 3 Simulator](https://github.com/iRobotEducation/create3_sim) | A branch padrão anuncia outra pilha. A [branch Humble](https://github.com/iRobotEducation/create3_sim/tree/humble) é a referência para os nós de movimento e simulação usados aqui. |
| 49 | [Create 3 Messages](https://github.com/iRobotEducation/irobot_create_msgs) | Definições de Dock, Undock e estado. Registre resultado da ação e telemetria separadamente. A chegada à pose da doca não confirma reacoplamento. |
| 50 | [Create 3 Examples](https://github.com/iRobotEducation/create3_examples) | Republisher e exemplos para integração da base. Diagnóstico de tópicos no físico; avaliar se o perfil atual já repassa o que o PC precisa. |
| 51 | [OAK-D Lite](https://docs.luxonis.com/projects/hardware/en/latest/pages/DM9095.html) | O link antigo não carregou. O [catálogo Luxonis](https://docs.luxonis.com/hardware) e a [documentação de profundidade](https://docs.luxonis.com/hardware/platform/features/depth) distinguem estéreo passivo e ativo. Identifique a câmera instalada antes de medir alcance. |
| 52 | [OAK-D Pro](https://docs.luxonis.com/projects/hardware/en/latest/pages/DM9098pro.html) | O link antigo redireciona ao catálogo. O modelo Pro pode usar estéreo ativo. Isso não demonstra que a câmera do laboratório seja Pro ou que detecte os alvos. |
| 53 | [DepthAI ROS · Humble](https://github.com/luxonis/depthai-ros/tree/humble) | A branch `humble` foi confirmada na API do GitHub. Compare os tópicos reais e a versão instalada com o driver, pois a [documentação nova](https://docs.luxonis.com/software-v3/depthai/ros) também descreve pacotes v3. |
| 54 | [DepthAI API](https://docs.luxonis.com/projects/api/en/latest/) | O link antigo não forneceu conteúdo. Consulte [DepthAI Core](https://github.com/luxonis/depthai-core) e use a geração da API instalada. Alinhe profundidade e RGB antes de estimar a posição no mapa. |
| 55 | [SLAMTEC RPLIDAR A1](https://www.slamtec.com/en/Lidar/A1) | Página do fabricante redireciona ao produto atual. Para a frota, o teste concreto é o `scan` de cada robô detectar o outro quando houver linha de visão. |
| 56 | [RPLIDAR ROS](https://github.com/allenh1/rplidar_ros) | Fonte do driver apontado no manual. Compare branch e pacote instalado. As checagens de laser em equipe_t7 usam mensagens ROS já publicadas pelo bringup oficial. |

### Visão

| # | Fonte | Uso, limite ou estado do link |
| --- | --- | --- |
| 57 | [Ultralytics YOLO-World](https://docs.ultralytics.com/models/yolo-world) | Vocabulário aberto permite pedir classes por texto. Isso não garante discriminar cor do corpo e da tampa. Teste falso positivo entre garrafas parecidas antes de escolher. |
| 58 | [Ultralytics Raspberry Pi](https://docs.ultralytics.com/guides/raspberry-pi) | Orientações de exportação e benchmarks. Separe métricas da Pi 4, Pi 5 e aceleradores, e meça o impacto sobre Nav2 usando o dispositivo do projeto. |
| 59 | [Ultralytics Luxonis](https://docs.ultralytics.com/integrations/luxonis) | Trata de inferência em OAK e conversão. Aceleração é candidata se arquitetura/conversão funcionarem no modelo da câmera disponível. Teste a compatibilidade antes de mudar a pilha. |
