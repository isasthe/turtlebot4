# Teste da frota em simulação

Use o ambiente que passou no [ensaio com um robô](navegacao.md). O objetivo é ver três poses no mesmo mapa e comprovar metas independentes. A base é a aba Humble do [manual de múltiplos robôs](https://turtlebot.github.io/turtlebot4-user-manual/tutorials/multiple_robots.html), que usa um mundo Gazebo e um namespace por robô. O launch de Isac reúne os launches oficiais e acrescenta o RViz comum.

## Subir

Faça este ensaio no notebook, na raiz de Isac. Encerre o teste anterior, depois rode `./scripts/sim.sh` no terminal do Linux. Use o shell `/work$` para iniciar o launch. Abra um segundo terminal Linux com `docker exec -it isac-sim /ros_entrypoint.sh bash` para as checagens. O primeiro terminal fica ocupado pelo launch.

1. Com o ensaio de um robô encerrado, rode o launch de Isac com `robos:=1` para testar `robot1`. Depois, repita com `robos:=2` e `robos:=3`. Encerre cada execução com Ctrl+C antes da próxima. Comece com `maze` para evitar o download inicial do `warehouse`. O argumento `world` escolhe também o YAML oficial de mesmo nome, salvo se você fornecer `map`.

   ```bash
   ros2 launch ./sim/sim.launch.py --show-args
   ros2 launch ./sim/sim.launch.py world:=maze robos:=1
   # Depois de encerrar o ensaio com um robô:
   ros2 launch ./sim/sim.launch.py world:=maze robos:=2
   # Depois de encerrar o ensaio com dois robôs:
   ros2 launch ./sim/sim.launch.py world:=maze robos:=3 2>&1 | tee logs/simulacao.log
   ```

2. No Gazebo, confirme que a simulação está rodando e os robôs e docas aparecem em locais separados. Os spawns padrão no mundo são `(0,0)`, `(0,1)` e `(0,2)`, com yaw de 0 rad. Verifique a folga e a correspondência com o mapa antes de mover. Para ajustar, passe `x1:=...`, `y1:=...`, `yaw1:=...` e os equivalentes dos demais robôs.
3. No RViz, deixe o `Fixed Frame` em `map`. Em **Tool Properties → 2D Pose Estimate → Topic**, selecione `/robot1/initialpose`, clique e arraste para indicar a pose e orientação no mapa. Repita para cada robô em execução. Confira as setas do AMCL com as posições do Gazebo. Com menos de três robôs, os displays dos demais ficam sem dados.

### Qual mapa usar

- **Para testar a frota agora:** comece com `maze`. Depois repita no `warehouse` com o YAML de mesmo nome. Todos os localizadores de um ensaio leem o mesmo arquivo.
- **Na sala física:** use [o mapa original da equipe](../mapas/mapa_lab_novo.yaml). Os arquivos já são suficientes para fornecer o mapa de ocupação ao Nav2. Confira alinhamento do laser no RViz, cobertura da rota e aproximação da doca antes de reutilizar coordenadas.
- **Para simular a sala:** precisamos também de um mundo Gazebo com a geometria correspondente, tipicamente um `.sdf` com seus modelos. Depois de localizar ou construir esse mundo, use `world:=<mundo>` e `map:=<caminho-absoluto-do-yaml>`. Compare origem, orientação e pelo menos dois pontos da sala. As coordenadas de spawn são do mundo. As poses iniciais e metas de navegação são do mapa. [Mundo próprio na aba Humble do manual](https://turtlebot.github.io/turtlebot4-user-manual/tutorials/navigation.html).

## Verificar antes de mover

```bash
timeout 10 ros2 topic echo /clock --once
ros2 action list -t
read -r -p 'Quantos robôs você lançou (1, 2 ou 3)? ' quantos
for n in $(seq "$quantos"); do
  ros2 lifecycle get "/robot$n/amcl"
  ros2 lifecycle get "/robot$n/bt_navigator"
  ros2 action info "/robot$n/navigate_to_pose"
done
```

`amcl` e `bt_navigator` devem estar ativos e há um servidor `NavigateToPose` por robô. Repita a checagem depois que a pilha estabilizar. Para cada namespace, confirme dados chegando em `scan` e `odom` com `ros2 topic hz`, e pose e TF com os comandos abaixo. Use Ctrl+C para sair de cada monitor contínuo. Confira o mapa no RViz ou com `timeout 10 ros2 topic echo /robot1/map --once --field info --qos-durability transient_local --qos-reliability reliable`.

```bash
read -r -p 'Robô deste ensaio (ex.: robot1): ' r
timeout 10 ros2 topic echo "/$r/amcl_pose" --once --qos-durability transient_local --qos-reliability reliable
ros2 run tf2_ros tf2_echo map base_link --ros-args -p use_sim_time:=true \
  -r "/tf:=/$r/tf" -r "/tf_static:=/$r/tf_static"
```

## Comandar e obter evidência

Use `r=robot2` para o teste individual com dois ou três robôs. Na etapa com apenas um, use `r=robot1`. Verifique `/$r/dock_status`. Se estiver acoplado, use a ação oficial de undock e confirme o resultado e `is_docked: false`. No teste individual, prepare os três e deixe todos parados antes de enviar a meta de um.

```bash
read -r -p 'Robô a comandar (ex.: robot2): ' r
timeout 10 ros2 topic echo "/$r/dock_status" --once --qos-reliability best_effort
```

Se a saída mostrar `is_docked: true`, rode:

```bash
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
read -r -p 'Robô a comandar (ex.: robot2): ' r
read -r -p 'Digite x e y da meta em metros, separados por espaço: ' x y
meta "$r" "$x" "$y"
```

Para concorrência, escolha três metas livres com rotas distintas. Na mesma tela, alterne o tópico da ferramenta e envie as três metas antes que a primeira termine. Para evidência por ação, abra três shells do container, copie o bloco em cada um e informe um robô diferente por shell. Guarde os três resultados e registre o intervalo em que todos estiveram navegando. Envie uma meta de cada vez para o mesmo robô. Se precisar interromper a prova antes de ter cancelamento individual implementado, pause o Gazebo e encerre o launch inteiro. Se o desacoplamento retornar `CANCELED` ou falhar, anote a ação, a posição real no Gazebo e o tópico `dock_status`. O ensaio validado de [patrulha em área livre](patrulha.md) usa outra preparação, com um robô. Para iniciar outro ensaio de frota, encerre o launch e abra um mundo novo.

Teste também se um robô percebe outro como obstáculo. No ensaio de dois ou três, mantenha `robot1` parado e coloque `robot2` dentro do alcance dele pelo Gazebo. No RViz, adicione `LaserScan` com `/robot1/scan` e `Map` com `/robot1/local_costmap/costmap`. A tela usa o TF de `robot1`. Observe se o retorno do laser e a região marcada no costmap mudam quando `robot2` entra e sai do campo de visão. Registre isso separadamente da visualização das poses AMCL.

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
