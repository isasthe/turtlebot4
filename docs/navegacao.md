# Teste de navegação com um robô

Use o ambiente que passou no [teste do Gazebo](gazebo.md). O ensaio começa com o launch do [tutorial oficial de navegação, aba Humble](https://turtlebot.github.io/turtlebot4-user-manual/tutorials/navigation.html) e o par `maze`/`maze.yaml`. O objetivo é mandar uma meta curta e obter `SUCCEEDED`.

## Iniciar

No container, depois de fechar o Gazebo isolado:

```bash
ros2 launch turtlebot4_ignition_bringup turtlebot4_ignition.launch.py \
  nav2:=true localization:=true slam:=false rviz:=true \
  world:=maze map:="$(ros2 pkg prefix --share turtlebot4_navigation)/maps/maze.yaml"
```

Em Ubuntu 22.04 nativo, carregue `/opt/ros/humble/setup.bash` e use `export ROS_DOMAIN_ID=42 ROS_LOCALHOST_ONLY=1` nos terminais do ensaio. No Docker, `sim.sh` já define essas variáveis e o entrypoint carrega ROS.

1. Confira um robô e uma doca no Gazebo. Se a simulação estiver pausada, dê Play. Abra um [segundo terminal ROS](ambiente.md#abrir-o-container-no-notebook) e confirme `timeout 10 ros2 topic echo /scan --once --field header --qos-reliability best_effort`.
2. No RViz, use **2D Pose Estimate**. Indique a posição e a direção do robô conforme a cena do Gazebo. No lançamento acima o spawn é `(0, 0, 0 rad)`. O Nav2 pode aguardar a pose para ativar. Confira `ros2 lifecycle get /amcl` e `ros2 lifecycle get /bt_navigator`. Ambos devem ficar `active [3]`.
3. Confira `timeout 10 ros2 topic echo /dock_status --once --qos-reliability best_effort`. Se estiver acoplado, execute `ros2 action send_goal /undock irobot_create_msgs/action/Undock '{}'`. Confira novamente `is_docked: false` e guarde o resultado da ação.
4. Envie pelo RViz uma **2D Goal Pose** em trecho livre próximo e observe o trajeto. Para registrar o resultado por CLI, escolha as coordenadas reais no mapa e use o bloco abaixo em uma tentativa separada.

```bash
read -r x y  # Digite x e y, em metros, separados por um espaço.
ros2 action send_goal /navigate_to_pose nav2_msgs/action/NavigateToPose \
  "{pose: {header: {frame_id: map}, pose: {position: {x: $x, y: $y}, orientation: {w: 1.0}}}}"
```

Encerre com Ctrl+C no terminal do launch. Registre mundo, pose, meta, resultado e `docker image inspect isac-tb4:humble --format '{{.Id}}'` no host. Uma meta concluída libera o ensaio de namespaces e da [frota](simulacao.md).

## Resultado observado no notebook

Em 28/11/2026, o launch carregou `maze`, publicou laser, recebeu a pose inicial e ativou localização e Nav2. Na segunda execução, com Gazebo aberto e RViz desabilitado, uma meta enviada pela ação `NavigateToPose` para `(-0,8 m, 0 m)` terminou como `SUCCEEDED` após recuperações do Nav2. O desacoplamento devolveu `is_docked: false` com ação `CANCELED`, resultado a investigar antes de automatizar a saída da doca. Os logs estão em `logs/ensaio-um-robo.log` e `logs/ensaio-meta.log` na máquina do ensaio. A navegação usou Humble, Gazebo Sim 6.18.0 e a imagem de ID `sha256:c2f12af0673c6a8d39cd1c8813878cc4ff80420e02906afcda281130653ca264`.
