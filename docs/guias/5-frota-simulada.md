# Teste da frota em simulação

Use o ambiente que passou no [ensaio com um robô](3-navegacao-um-robo.md). O objetivo é ver três poses no mesmo mapa e comprovar metas independentes. A base é a aba Humble do [manual de múltiplos robôs](https://turtlebot.github.io/turtlebot4-user-manual/tutorials/multiple_robots.html), que usa um mundo Gazebo e um namespace por robô. O launch de equipe_t7 reúne os launches oficiais e acrescenta o RViz comum.

Cada spawn oficial roda em um processo de launch próprio. Isso mantém o `namespace` disponível quando o Create 3 inicia o controlador de rodas após o controlador de juntas. O argumento de spawn usa `robot1`, sem barra inicial, para o Gazebo formar `robot1/turtlebot4`. Os tópicos ROS ficam em `/robot1/...`.

O segundo e o terceiro spawn aguardam o AMCL e o controlador de rodas do anterior ficarem ativos. A imagem aplica [uma correção ao modelo Create 3](../../docker/create3-sensors.patch) para que uma única instância do sistema de sensores do Gazebo publique os sensores da frota. Com uma instância por robô, o servidor Fortress chegou a encerrar com `Ogre::ItemIdentityException` ao recriar a luz `sun`. No notebook, Ogre 1 publicou todos os feixes do laser na distância mínima de 0,164 m. Ogre 2 publicou distâncias variadas nos dois robôs. O script de simulação usa Cyclone DDS pela interface `lo` para a descoberta entre os processos no mesmo computador. Para aplicar as mudanças em outro computador, construa a imagem com `./scripts/build.sh` e abra um container novo. [Configuração oficial do Cyclone DDS](https://cyclonedds.io/docs/cyclonedds/latest/config/config_file_reference.html)

## Subir

Faça este ensaio no notebook, na raiz de equipe_t7. Encerre o teste anterior, depois rode `./scripts/sim.sh` no terminal do Linux. Use o shell `/work$` para iniciar o launch. Abra um segundo terminal Linux com `docker exec -it isac-sim /ros_entrypoint.sh bash` para as checagens. O primeiro terminal fica ocupado pelo launch.

1. Com o ensaio de um robô encerrado, rode o launch de equipe_t7 com `robos:=1` para testar `robot1`. Depois, repita com `robos:=2` e `robos:=3`. Encerre cada execução com Ctrl+C antes da próxima. Comece com `maze` para evitar o download inicial do `warehouse`. O argumento `world` escolhe também o YAML oficial de mesmo nome, salvo se você fornecer `map`.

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

### Preparar o primeiro ensaio em área livre

Com um robô no `maze`, confirme que `ign model --list` mostra `robot1/turtlebot4`. Antes de dar a pose inicial, use este comando no shell de `isac-sim`:

```bash
ign service -s /world/maze/set_pose \
  --reqtype ignition.msgs.Pose --reptype ignition.msgs.Boolean --timeout 3500 \
  --req 'name: "robot1/turtlebot4", position: {x: -2.5, y: 0, z: 0.01}, orientation: {w: 1}'
```

Espere `data: true`. Marque `(-2,5 m, 0 m)` no RViz, com a seta na direção positiva de X. O procedimento posiciona apenas o robô simulado. Após confirmar TF, Nav2 ativo e doca livre, envie a meta `(-3,4 m, 0 m)` a `/robot1/navigate_to_pose`. A checagem de desacoplamento fica em outro ensaio.

### Qual mapa usar

- **Para testar a frota agora:** comece com `maze`. Depois repita no `warehouse` com o YAML de mesmo nome. Todos os localizadores de um ensaio leem o mesmo arquivo.
- **Na sala física:** use [o mapa do laboratório](../../mapas/lab_final_editado.yaml) ([como foi feito](../laboratorio/mapa-do-laboratorio.md)). Os arquivos já são suficientes para fornecer o mapa de ocupação ao Nav2. Confira alinhamento do laser no RViz, cobertura da rota e aproximação da doca antes de reutilizar coordenadas.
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

Para concorrência, escolha três metas livres com rotas distintas. Na mesma tela, alterne o tópico da ferramenta e envie as três metas antes que a primeira termine. Para evidência por ação, abra três shells do container, copie o bloco em cada um e informe um robô diferente por shell. Guarde os três resultados e registre o intervalo em que todos estiveram navegando. Envie uma meta de cada vez para o mesmo robô. Se precisar interromper a prova antes de ter cancelamento individual implementado, pause o Gazebo e encerre o launch inteiro. Se o desacoplamento retornar `CANCELED` ou falhar, anote a ação, a posição real no Gazebo e o tópico `dock_status`. O ensaio validado de [patrulha em área livre](4-patrulha-e-llm.md) usa outra preparação, com um robô. Para iniciar outro ensaio de frota, encerre o launch e abra um mundo novo.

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

Compare o mesmo comando oficial com um robô no Jammy nativo e no container. Use o mesmo commit de equipe_t7, versões registradas, mundo, mapa, pose e meta. Uma comparação no mesmo PC isola melhor o efeito da embalagem. Entre PCs diferentes, anote CPU/GPU e interprete a diferença como efeito conjunto de ambiente e máquina.

1. Se o build falhar, registre a etapa e o pacote. Se passar, faça a checagem sem janelas.
2. Se só a abertura de janelas falhar, registre `DISPLAY`, backend gráfico e erro de X11/OpenGL. Se faltarem modelos, examine as mensagens do Fuel.
3. Se ambos abrirem, compare `/clock`, frequência de scan/odom, TF, lifecycle depois da estabilização e resultado da mesma meta. Anote o ID com `docker image inspect isac-tb4:humble --format '{{.Id}}'`.
4. Com um robô passando, compare a mesma subida de 1 → 2 → 3. Preserve como referência o ambiente que reproduzir o ensaio completo.

## Ensaio registrado com `robot1`

Em 29/11/2026, no commit `479bc9b`, o launch abaixo abriu Gazebo e RViz da frota no notebook. Foram usados ROS 2 Humble, Gazebo Sim 6.18.0 e a imagem `sha256:9a6fc959da1240c342f888ec4c20970c2c4f0834215e611bc202f918f389cae0`.

```bash
./scripts/sim.sh ros2 launch /work/sim/sim.launch.py world:=maze robos:=1
```

- `/clock` avançou. O robô publicou `/robot1/scan` e `/robot1/odom`. O RViz assinou `/robot1/map` e `/robot1/amcl_pose`. O mapa recebido tinha 670 × 669 células.
- Na área livre, AMCL recebeu a pose inicial e a árvore `/robot1/tf` forneceu `map → base_link` em aproximadamente `(-2,48 m, -0,01 m)`.
- Depois de o `bt_navigator` confirmar `active`, `/robot1/navigate_to_pose` aceitou a meta `(-3,4 m, 0 m)` e retornou `SUCCEEDED`. O Gazebo mediu a posição final `(-3,29 m, -0,18 m)`.

Os registros no notebook são `logs/semana1-robot1-launch-final.log`, `logs/semana1-robot1-evidencias.log` e `logs/semana1-robot1-meta.log`. Essa prova é de um robô com namespace. A separação entre dois robôs, a detecção mútua e a navegação simultânea são as próximas provas.

## Ensaio registrado com dois robôs

Em 29/11/2026, o ensaio sequencial com Cyclone DDS e uma instância do sistema de sensores confirmou `/clock` avançando, mensagens em `/robot1/scan` e `/robot2/scan`, AMCL ativo e o controlador `diffdrive_controller` ativo em ambos. O mapa foi o `maze` oficial. Depois de informar as poses iniciais, os dois `bt_navigator` ficaram ativos.

- Meta enviada só a `/robot2/navigate_to_pose`. A primeira tentativa, com `robot2` apontado para leste, girou no lugar e falhou no monitor de progresso. Com `robot2` já voltado para oeste, a mesma meta `(-3,4 m, 0 m)` retornou `SUCCEEDED`.
- Posição medida no Gazebo. `robot1` variou menos de 1 mm. `robot2` foi de aproximadamente `(-2,50 m, 0 m)` a `(-3,18 m, -0,07 m)`.
- No ensaio inicial, Ogre 1 deixou todos os feixes no mínimo do sensor. Com Ogre 2 e a subida automática, a meta de `robot2` retornou `SUCCEEDED` de novo. `robot2` terminou em aproximadamente `(-3,18 m, 0,01 m)` e `robot1` ficou em `(-4,30 m, 1,00 m)`.
- Com `robot2` a 1 m de `robot1`, 11 dos 640 feixes de `/robot1/scan` passaram a medir de 0,92 a 1,07 m nos pontos que antes estavam livres nessa distância. As leituras voltaram ao padrão inicial após afastar `robot2`. O costmap local apresentou 7 células letais na região medida enquanto `robot2` estava perto e zero antes e depois.

Os registros locais estão em `logs/semana1-robot2-ogre2-meta.log` e nas três amostras `logs/ogre2-scan-*.json`. A imagem com Ogre 2 preparada no notebook para repetir a prova tem ID `sha256:ceb19dc20112fcdc08e255c814ffba2c5dc0b3b543132dc3854f174ec4412b81`.

O launch atualizado também foi exercitado com `world:=maze robos:=2 x2:=0.6 y2:=-0.75` e uma imagem derivada localmente da base já ensaiada. O log `logs/semana1-robot2-validacao-probe.log` registra AMCL, laser e controlador de rodas ativos nos dois após a subida automática.

## Ensaio registrado com três robôs

Em 29/11/2026, três TurtleBots Lite rodaram no mesmo `maze`, com uma janela RViz. Para aliviar a carga do notebook, o ensaio desativou as câmeras RGB-D e agrupou as pontes dos sensores de desnível e infravermelho do Create 3 em um processo por robô, mantendo os tópicos. A recuperação manual de estados de lifecycle foi necessária após uma falha de inicialização do Nav2 durante a subida do terceiro robô.

As três ações aceitas a 0,01 s do envio retornaram `SUCCEEDED`. O feedback registrou **42,70 s** de sobreposição, em tempo de parede. Uma amostra do Gazebo durante o lote mostrou os três modelos deslocados das suas posições iniciais ao mesmo tempo.

| Robô | Meta no mapa | Resultado e posição medida no Gazebo |
| --- | --- | --- |
| `robot1` | `(-2.4, 2.8)` | `SUCCEEDED` em 53,13 s, posição final `(-2.60, 2.80)` |
| `robot2` | `(-4.1, 0.0)` | `SUCCEEDED` em 42,72 s, última posição registrada durante o lote `(-3.79, 0.02)` |
| `robot3` | `(6.9, -2.75)` | `SUCCEEDED` em 58,13 s, posição final `(6.79, -2.81)` |

Na segunda prova, as metas saíram da ferramenta **2D Goal Pose** da mesma janela do RViz. Cada mensagem chegou ao tópico `/robotN/goal_pose` selecionado, e cada `bt_navigator` registrou `Goal succeeded`. As posições finais no Gazebo foram `(-2.61, 2.81)`, `(-3.81, 0.01)` e `(6.73, -2.80)` para `robot1`, `robot2` e `robot3`, respectivamente.

Para repetir com a imagem atualizada:

```bash
./scripts/sim.sh ros2 launch /work/sim/sim.launch.py world:=maze robos:=3 model:=lite cameras:=false \
  x2:=0.6 y2:=-0.75 x3:=1.7 y3:=0.2
```

Se houver `Aborting bringup` e os três modelos já estiverem no Gazebo, confirme que o controlador de rodas do robô afetado terminou a configuração. No container, `python3 /work/sim/retomar_nav2.py robot3 localizacao` completa a ativação dos nós de localização que faltarem. Depois de informar a pose inicial, use `python3 /work/sim/retomar_nav2.py robot3 navegacao` se os nós de navegação ainda estiverem inativos. Substitua `robot3` pelo namespace afetado. Faça essa recuperação com os robôs parados.

Registros locais em `logs/marco3-prova.log`, `logs/marco3-em-movimento.log`, `logs/marco3-recuperacao.log`, `logs/marco3-rviz-robo*.log` e `logs/marco3-rviz-poses-finais.log`. A captura `logs/marco3-rviz-final.png` mostra a janela com o mapa e as três poses. A imagem atual foi preparada a partir da base local, com ID começando em `sha256:a24d4495754b`. As alterações empacotadas passaram pela checagem de argumentos do launch e pela geração do URDF sem RGB-D. A navegação acima foi exercitada com as alterações equivalentes montadas no container de ensaio.
