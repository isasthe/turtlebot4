# Teste de navegação com um robô

Use o ambiente que passou no [teste do Gazebo](2-gazebo-e-video.md). O ensaio usa os launches do tutorial oficial e o par `maze`/`maze.yaml`. A sequência separa Gazebo, localização, pose e Nav2, como no procedimento de Vidal. O objetivo é mandar uma meta curta e obter `SUCCEEDED`. [Tutorial de navegação Humble](https://turtlebot.github.io/turtlebot4-user-manual/tutorials/navigation.html)

## Iniciar por etapas

Nos comandos abaixo, o primeiro terminal é o do host. Para cada etapa seguinte, abra outro terminal do host e entre no mesmo container com `docker exec -it isac-sim /ros_entrypoint.sh bash`. Na instalação nativa, carregue `/opt/ros/humble/setup.bash` e exporte `ROS_DOMAIN_ID=42 ROS_LOCALHOST_ONLY=1` nos terminais do ensaio.

1. No host, na raiz de equipe_t7, abra o simulador:

   ```bash
   ./scripts/sim.sh ros2 launch turtlebot4_ignition_bringup turtlebot4_ignition.launch.py \
     world:=maze nav2:=false localization:=false slam:=false rviz:=false
   ```

   Confira um robô e uma doca no Gazebo. Dê Play se estiver pausado. Em outro shell do container, confirme `timeout 10 ros2 topic echo /scan --once --field header --qos-reliability best_effort`.
2. Pelo shell do container, carregue o mapa e inicie o AMCL:

   ```bash
   ros2 launch turtlebot4_navigation localization.launch.py use_sim_time:=true \
     map:="$(ros2 pkg prefix --share turtlebot4_navigation)/maps/maze.yaml"
   ```

3. Em outro shell, rode `ros2 launch turtlebot4_viz view_robot.launch.py use_sim_time:=true`. Use **2D Pose Estimate** no RViz para a posição e direção observadas no Gazebo. O spawn padrão deste ensaio é `(0, 0, 0 rad)`. Confira se o laser se alinha ao mapa. Se precisar verificar a publicação da pose pela CLI, use `timeout 10 ros2 topic echo /amcl_pose --once --field header --qos-durability transient_local --qos-reliability reliable`.
4. Em outro shell, rode `ros2 launch turtlebot4_navigation nav2.launch.py use_sim_time:=true`. `ros2 lifecycle get /amcl` e `ros2 lifecycle get /bt_navigator` devem retornar `active [3]`. Use o shell em que iniciou esse launch para guardar a primeira linha de erro caso o Nav2 fique inativo.

## Enviar uma meta

Consulte a doca com `timeout 10 ros2 topic echo /dock_status --once --qos-reliability best_effort`. Se estiver acoplado, execute `ros2 action send_goal /undock irobot_create_msgs/action/Undock '{}'`. Depois, confirme que o robô se afastou da doca e que o tópico publica `is_docked: false`. Guarde o estado final da ação. Em simulação já observamos `CANCELED` mesmo após o desacoplamento. Se o robô permaneceu na doca ou tocando nela, encerre o ensaio e analise os logs. [Relato no repositório do simulador](https://github.com/turtlebot/turtlebot4_simulator/issues/38)

Envie uma **2D Goal Pose** em trecho livre próximo e observe o trajeto. Para registrar o resultado formal, escolha as coordenadas no mapa e use a ação pela CLI em uma tentativa separada:

```bash
read -r x y  # Digite x e y, em metros, separados por um espaço.
ros2 action send_goal /navigate_to_pose nav2_msgs/action/NavigateToPose \
  "{pose: {header: {frame_id: map}, pose: {position: {x: $x, y: $y}, orientation: {w: 1.0}}}}"
```

Encerre com Ctrl+C em cada terminal do launch. Registre mundo, pose, meta, resultado e `docker image inspect isac-tb4:humble --format '{{.Id}}'` no host. Siga para o [teste de patrulha e LLM](4-patrulha-e-llm.md) após uma meta concluída.

## Resultado observado no notebook

Em 28/11/2026, o launch carregou `maze`, publicou laser, recebeu a pose inicial e ativou localização e Nav2. Na segunda execução, com Gazebo aberto e RViz desabilitado, uma meta enviada pela ação `NavigateToPose` para `(-0,8 m, 0 m)` terminou como `SUCCEEDED` após recuperações do Nav2. O desacoplamento devolveu `is_docked: false` com ação `CANCELED`, resultado a investigar antes de automatizar a saída da doca. Os logs estão em `logs/ensaio-um-robo.log` e `logs/ensaio-meta.log` na máquina do ensaio. A navegação usou Humble, Gazebo Sim 6.18.0 e a imagem de ID `sha256:c2f12af0673c6a8d39cd1c8813878cc4ff80420e02906afcda281130653ca264`.

Em 29/11/2026, uma inicialização conjunta ficou em `unconfigured`. Na subida por etapas, Nav2 ficou ativo e o RViz recebeu o mapa. O `/undock` voltou a reportar `CANCELED`, com `Reached backup limit` no simulador. A tentativa de navegar a partir da doca falhou. Para demonstrar a patrulha, o procedimento parte de uma área livre. O RViz registrou um aviso de shader no primeiro mapa e permaneceu em execução. Os logs estão em `logs/base-etapas-*.log`. [Relato do shader no RViz](https://github.com/ros2/rviz/issues/463)
