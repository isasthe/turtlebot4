# Simulação no Linux

## Preparar

Use Ubuntu 22.04 com ROS 2 Humble e Ignition Fortress. No Linux 26 do notebook, use o [Dockerfile](../docker/Dockerfile). No PC do laboratório, confira `cat /etc/os-release` e `ros2 doctor --report`. Se já estiver em Jammy/Humble, faça a primeira execução nativa. Siga a instalação Humble do [simulador oficial](https://turtlebot.github.io/turtlebot4-user-manual/software/turtlebot4_simulator.html#installation), incluindo os pacotes Debian do TurtleBot e do Create 3. Para RViz, veja [TurtleBot 4 Desktop](https://turtlebot.github.io/turtlebot4-user-manual/software/turtlebot4_desktop.html).

### Notebook Linux 26 com Docker Engine

No terminal gráfico da máquina, na raiz de Isac:

```bash
docker build --pull -t isac-tb4:humble docker/
docker run --rm isac-tb4:humble bash -c '
  set -e
  cat /etc/os-release
  printenv ROS_DISTRO
  ign gazebo --versions
  ros2 pkg prefix turtlebot4_ignition_bringup
  ros2 pkg prefix turtlebot4_navigation
  ros2 pkg prefix rviz2
'
```

Esse primeiro teste verifica a imagem e os pacotes sem depender da abertura de janelas. Para Gazebo e RViz, use uma sessão X11/XWayland local com `DISPLAY`, socket X11 e `xauth` no host. O bloco abaixo fornece só o cookie da sessão atual. O projeto é montado em `/work`. Simulador, RViz e CLI ficam dentro do mesmo container na rede bridge padrão do Docker.

```bash
(
  set -euo pipefail
  : "${DISPLAY:?Abra um terminal na sessão gráfica Linux}"
  cookie=$(xauth nlist "$DISPLAY")
  if [[ -z "$cookie" ]]; then
    echo 'Sem cookie X11 para DISPLAY. Confira xauth e XAUTHORITY na sessão gráfica.' >&2
    exit 1
  fi
  isac_xauth=$(mktemp)
  trap 'rm -f "$isac_xauth"' EXIT
  printf '%s\n' "$cookie" | sed 's/^..../ffff/' | xauth -f "$isac_xauth" nmerge -
  mkdir -p logs .cache/ignition
  docker run --rm -it --name isac-sim \
    --network host \
    --user "$(id -u):$(id -g)" \
    -e DISPLAY -e XAUTHORITY=/tmp/isac.xauth -e QT_X11_NO_MITSHM=1 \
    -e HOME=/tmp -e ROS_LOG_DIR=/work/logs/ros \
    --mount "type=bind,src=$PWD,dst=/work" \
    --mount "type=bind,src=$PWD/.cache/ignition,dst=/tmp/.ignition" \
    --mount 'type=bind,src=/tmp/.X11-unix,dst=/tmp/.X11-unix,readonly' \
    --mount "type=bind,src=$isac_xauth,dst=/tmp/isac.xauth,readonly" \
    isac-tb4:humble bash
)
```

Em outro terminal Linux, abra um shell no mesmo container com `docker exec -it isac-sim /ros_entrypoint.sh bash`. Use esse shell para as checagens e os comandos da prova. Neste notebook, a rede bridge padrão impediu a descoberta dos serviços do Gazebo; um teste isolado com `--network host` e `maze` conectou GUI e servidor. A primeira abertura de `warehouse` baixa modelos do Gazebo Fuel para `.cache/ignition`, que persiste entre containers. Se o pacote responde e a janela falha, verifique X11 e `ign service -l` com o servidor ativo. Se a janela abre e o relógio fica lento, compare renderização e carga do PC antes de ajustar o Nav2. O Docker usa o kernel e o hardware do host.

### Ambiente ROS nos dois caminhos

Rode a partir da raiz de Isac em Bash, no sistema nativo ou no container. Em cada terminal usado no ensaio:

```bash
source /opt/ros/humble/setup.bash
unset ROS_DISCOVERY_SERVER ROS_SUPER_CLIENT
export ROS_DOMAIN_ID=42 ROS_LOCALHOST_ONLY=1
mkdir -p logs
```

Registre `ros2 doctor --report` e as versões locais do TurtleBot, Create 3 e Nav2 com `dpkg-query -W 'ros-humble-turtlebot4-*' 'ros-humble-irobot-create-*' 'ros-humble-nav2-*'`. Confira o pacote e os parâmetros instalados antes de depurar o código de Isac:

```bash
ros2 launch turtlebot4_ignition_bringup turtlebot4_ignition.launch.py --show-args
ros2 launch turtlebot4_ignition_bringup turtlebot4_spawn.launch.py --show-args
ros2 launch turtlebot4_navigation localization.launch.py --show-args
ros2 launch turtlebot4_navigation nav2.launch.py --show-args
```

## Subir

1. Prove um robô pelo [tutorial oficial de navegação](https://turtlebot.github.io/turtlebot4-user-manual/tutorials/navigation.html). Comece com o par oficial `maze`/`maze.yaml` para evitar downloads de modelos durante o diagnóstico. Use a aba Humble, sem namespace nesta primeira prova, com localização, Nav2 e RViz. Localize pelo laser e finalize uma meta curta. Encerre o launch antes de abrir Isac. Depois, teste namespace `robot1` separadamente antes de adicionar mais robôs; veja [o relato e sua resolução no repositório oficial](https://github.com/turtlebot/turtlebot4_simulator/issues/48).

   ```bash
   ros2 launch turtlebot4_ignition_bringup turtlebot4_ignition.launch.py \
     nav2:=true localization:=true slam:=false rviz:=true \
     world:=maze map:=/opt/ros/humble/share/turtlebot4_navigation/maps/maze.yaml
   ```

2. O launch de Isac abre um mundo, uma pilha oficial por robô e um RViz. Para a primeira rodada, rode com `robos:=1`, depois `robos:=2` e por fim com o padrão de três. Reinicie o launch entre ensaios.

   ```bash
   ros2 launch ./sim/sim.launch.py --show-args
   ros2 launch ./sim/sim.launch.py robos:=1
   # Encerre antes de repetir com robos:=2 e, depois, robos:=3.
   ros2 launch ./sim/sim.launch.py robos:=3 2>&1 | tee logs/simulacao.log
   ```

3. No Gazebo, confirme que a simulação está rodando e os robôs e docas estão em locais separados. Os spawns de partida no mundo são `(0,0)`, `(0,1)` e `(0,2)`, com yaw 0 rad. São pontos candidatos. Confira folga e correspondência com o mapa no primeiro ensaio. Se necessário, passe `x1:=...`, `y1:=...`, `yaw1:=...` e os equivalentes dos demais robôs.
4. No RViz, deixe o `Fixed Frame` em `map`. Em **Tool Properties → 2D Pose Estimate → Topic**, selecione `/robot1/initialpose`, clique e arraste para indicar a pose e orientação no mapa. Repita com `/robot2/initialpose` e `/robot3/initialpose`. As setas mostram estimativas do AMCL. Confira cada uma com a posição do Gazebo e com a cadeia TF do robô. Com apenas um ou dois robôs, os displays dos demais ficam sem dados.

### Qual mapa usar

- **Para testar a frota agora:** mantenha `warehouse` com o YAML oficial correspondente. Todos os localizadores leem o mesmo arquivo.
- **Na sala física:** use [o mapa original da equipe](../mapas/mapa_lab_novo.yaml). Os arquivos já são suficientes para fornecer o mapa de ocupação ao Nav2. Confira alinhamento do laser no RViz, cobertura da rota e aproximação da doca antes de reutilizar coordenadas.
- **Para simular a sala:** precisamos também de um mundo Gazebo com a geometria correspondente, tipicamente um `.sdf` com seus modelos. Depois de localizar ou construir esse mundo, use `world:=<mundo>` e `map:=<caminho-absoluto-do-yaml>`. Compare origem, orientação e pelo menos dois pontos da sala. As coordenadas de spawn são do mundo. As poses iniciais e metas de navegação são do mapa. [Mundo próprio na aba Humble do manual](https://turtlebot.github.io/turtlebot4-user-manual/tutorials/navigation.html).

## Verificar antes de mover

```bash
ros2 topic echo /clock --once
ros2 action list -t
for n in 1 2 3; do
  ros2 lifecycle get "/robot$n/amcl"
  ros2 lifecycle get "/robot$n/bt_navigator"
  ros2 action info "/robot$n/navigate_to_pose"
done
```

`amcl` e `bt_navigator` devem estar ativos e há um servidor `NavigateToPose` por robô. Repita a checagem depois que a pilha estabilizar. Para cada namespace, confirme dados chegando em `scan` e `odom` com `ros2 topic hz`, e pose e TF com os comandos abaixo. Use Ctrl+C para sair de cada monitor contínuo. Confirme o mapa recebido no RViz ou com `ros2 topic echo /robot1/map --once --field info --qos-durability transient_local`. Para detectar divergências nos costmaps, confira também o mapa e o caminho em RViz para o robô afetado.

```bash
r=robot2
ros2 topic echo "/$r/amcl_pose" --once --qos-durability transient_local
ros2 run tf2_ros tf2_echo map base_link --ros-args -p use_sim_time:=true \
  -r "/tf:=/$r/tf" -r "/tf_static:=/$r/tf_static"
```

## Comandar e obter evidência

Verifique `/$r/dock_status`. Se estiver acoplado, use a ação oficial de undock e confirme o resultado e `is_docked: false`. No teste individual, prepare os três e deixe todos parados antes de enviar a meta de um.

```bash
ros2 topic echo "/$r/dock_status" --once --qos-reliability best_effort
ros2 action send_goal "/$r/undock" irobot_create_msgs/action/Undock '{}'
```

No RViz único, mude **Tool Properties → 2D Goal Pose → Topic** para `/robot2/goal_pose`. Clique e arraste sobre uma posição livre e próxima no mapa. Verifique que só o robô selecionado se move. O Nav2 Humble recebe esse tópico e abre a ação de navegação. Para registrar o resultado formal, use também a CLI oficial, em uma tentativa separada:

```bash
meta() {
  local robo=$1 x=$2 y=$3
  ros2 action send_goal "/$robo/navigate_to_pose" nav2_msgs/action/NavigateToPose \
    "{pose: {header: {frame_id: map}, pose: {position: {x: $x, y: $y}, orientation: {w: 1.0}}}}" \
    --feedback
}
read -r x y  # Digite dois números reais, em metros, de uma meta validada no mapa.
meta robot2 "$x" "$y"
```

Para concorrência, escolha três metas livres com rotas distintas. Na mesma tela, alterne o tópico da ferramenta e envie as três metas antes que a primeira termine. Para evidência por ação, execute a função em três terminais com as coordenadas de cada robô, gravando os resultados em arquivos separados, e registre o intervalo em que os três estiveram navegando. Envie uma meta de cada vez para o mesmo robô. Se precisar interromper a prova antes de ter cancelamento individual implementado, pause o Gazebo e encerre o launch inteiro. Para iniciar outro ensaio, abra um mundo novo.

## Diagnóstico pelo primeiro sinal

| Sinal | Onde olhar |
| --- | --- |
| O mundo abriu e faltou um robô | Log de spawn, entidades com nomes separados e posição livre para o robô e a doca |
| Nenhum scan ou odometria | `/clock` avançando, bridge oficial, domínio e tópico de cada robô |
| Mapa aparece mas falta pose | Pose inicial enviada ao namespace certo, AMCL ativo, laser e TF do mesmo robô |
| Robôs sobrepostos no RViz | Compare poses AMCL e origem do mapa. O RViz lê o TF de robot1 para ancorar `map` e recebe os outros robôs já em coordenadas do mapa |
| Meta rejeitada ou abortada | Lifecycle e servidor da ação, estado da doca, TF, mapa no costmap e retorno da ação |
| Dois robôs travam frente a frente | Registre os scans e costmap local. Reserve a passagem para um robô por vez no teste de coordenação |

## Investigar o efeito do Docker

Compare o mesmo comando oficial com um robô no Jammy nativo e no container. Use o mesmo commit de Isac, versões registradas, mundo, mapa, pose e meta. Uma comparação no mesmo PC isola melhor o efeito da embalagem. Entre PCs diferentes, anote CPU/GPU e interprete a diferença como efeito conjunto de ambiente e máquina.

1. Se o build falhar, registre a etapa e o pacote. Se passar, faça a checagem sem janelas.
2. Se só a abertura de janelas falhar, registre `DISPLAY`, backend gráfico e erro de X11/OpenGL. Se faltarem modelos, examine as mensagens do Fuel.
3. Se ambos abrirem, compare `/clock`, frequência de scan/odom, TF, lifecycle depois da estabilização e resultado da mesma meta. Anote o ID com `docker image inspect isac-tb4:humble --format '{{.Id}}'`.
4. Com um robô passando, compare a mesma subida de 1 → 2 → 3. Preserve como referência o ambiente que reproduzir o ensaio completo.
