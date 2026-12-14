# Um TurtleBot no laboratório

Use este procedimento para testar **um robô físico com ROS 2 Humble**. A imagem `isac-tb4:humble` roda no PC, com os processos oficiais de localização, visualização e navegação. O robô usa a instalação dele. O procedimento segue a sequência de Vidal: localização, pose inicial e Nav2. O fluxo ainda aguarda prova com a rede e o robô do laboratório. [Tutorial oficial de navegação Humble](https://turtlebot.github.io/turtlebot4-user-manual/tutorials/navigation.html) · [Script de Vidal](../../../vidal/scripts/up.sh)

## 1. Confirmar a configuração e abrir o container

No terminal gráfico do PC, entre na raiz de equipe_t7 e rode `./scripts/check.sh`. Se a imagem estiver ausente ou o UID não corresponder ao do PC, rode `./scripts/build.sh` e confira novamente. [Configuração do Docker e da tela](../guias/1-ambiente-docker.md)

Use o domínio ROS, o namespace e o middleware **do robô que será testado**. Se estiverem em dúvida, consulte a configuração atual do laboratório antes de mexer nos robôs. O namespace enviado ao launcher precisa começar com `/`, como `/robot1`.

```bash
read -r -p 'ROS_DOMAIN_ID do robô: ' ROS_DOMAIN_ID
read -r -p 'Namespace do robô: ' TB4_NS
export ROS_DOMAIN_ID TB4_NS
```

Escolha o bloco que corresponde à configuração do laboratório:

- **Discovery Server.** Na mesma janela, rode `export RMW_IMPLEMENTATION=rmw_fastrtps_cpp`. Use o valor completo de `ROS_DISCOVERY_SERVER` já configurado no PC, ou copie-o do perfil do robô para `export ROS_DISCOVERY_SERVER='valor-confirmado'`. O valor pode conter `;` para indicar o ID do servidor. Preserve as aspas. Para a CLI e o RViz verem o grafo, use `export ROS_SUPER_CLIENT=True` conforme o perfil de diagnóstico usado por Vidal. [Discovery Server no manual](https://turtlebot.github.io/turtlebot4-user-manual/setup/discovery_server.html)
- **Simple Discovery.** Rode `unset ROS_DISCOVERY_SERVER ROS_SUPER_CLIENT`. Configure `RMW_IMPLEMENTATION` para o middleware do robô, por exemplo `export RMW_IMPLEMENTATION=rmw_fastrtps_cpp`. A imagem atual inclui Fast DDS. Para um perfil Cyclone DDS, use o ROS Humble nativo já configurado no laboratório ou prepare a imagem correspondente antes do teste. [Simple Discovery no manual](https://turtlebot.github.io/turtlebot4-user-manual/setup/simple_discovery.html)

```bash
./scripts/sim.sh --lab
```

O shell deve abrir em `/work`, no container `isac-lab`. O launcher monta a pasta equipe_t7 inteira nesse caminho, incluindo `mapas/` e `config/`. O modo `--lab` habilita a comunicação ROS na rede do PC, conserva a configuração de vídeo e mantém a mesma imagem. Abra outros shells com `docker exec -it isac-lab /ros_entrypoint.sh bash`. Eles recebem as variáveis que o launcher passou na abertura do container. A rede do host permite acessar o servidor local da LLM em `127.0.0.1:8080`.

No notebook, o teste local confirmou o usuário `isac`, a montagem do mapa, as variáveis nos shells e o acesso à LLM. Também confirmou que o modo `--lab` exige `--fisico` para a patrulha enviar metas. A comunicação com o TurtleBot do laboratório é a primeira checagem com hardware real.

## 2. Confirmar comunicação e localizar

Com o robô parado na doca, verifique o laser e o estado da doca. Se faltar dado, confirme o modo de descoberta, o domínio e o namespace antes de iniciar a navegação.

```bash
timeout 12 ros2 topic echo "$TB4_NS/scan" --once --field header --qos-reliability best_effort
timeout 12 ros2 topic echo "$TB4_NS/dock_status" --once --qos-reliability best_effort
```

Confira se localização e Nav2 já estão ativos no perfil do laboratório. Se já houver uma instância do robô para estes serviços, reutilize-a com o mapa confirmado. Quando o PC for responsável pela pilha, rode neste terminal:

```bash
ros2 launch turtlebot4_navigation localization.launch.py \
  namespace:="$TB4_NS" map:=/work/mapas/lab_final_editado.yaml
```

Em outro shell do container, inicie RViz:

```bash
ros2 launch turtlebot4_viz view_robot.launch.py namespace:="$TB4_NS"
```

No RViz, confirme a geometria do mapa e use **2D Pose Estimate** sobre a posição e orientação reais do robô. O laser deve alinhar com as paredes. Em um terceiro shell, `ros2 lifecycle get "$TB4_NS/amcl"` deve retornar `active [3]`. Se o AMCL estiver ativo mas a pose não aparecer, confira o tópico de pose inicial e o alinhamento do laser.

## 3. Navegar e testar a patrulha

Se o PC for responsável pelo Nav2, inicie em um shell:

```bash
ros2 launch turtlebot4_navigation nav2.launch.py namespace:="$TB4_NS"
```

Em outro shell, confira `ros2 lifecycle get "$TB4_NS/bt_navigator"`. Com Nav2 ativo, área de manobra livre e o operador junto do robô, use no terminal:

```bash
ros2 action send_goal "$TB4_NS/undock" irobot_create_msgs/action/Undock '{}'
timeout 12 ros2 topic echo "$TB4_NS/dock_status" --once --qos-reliability best_effort
```

Confirme sucesso da ação e `is_docked: false`. Se a ação falhar ou for cancelada, interrompa a sequência e confira a posição real e os logs. Use **2D Goal Pose** no RViz e confirme uma meta curta antes de iniciar um loop.

No editor do PC, crie `isac/config/rotas-lab.json`. Escolha dois pontos livres próximos no RViz. No shell do container, rode `ros2 topic echo "$TB4_NS/clicked_point"` e use **Publish Point** no RViz para ver as coordenadas de cada clique. Encerre o `echo` com Ctrl+C. Cada linha da rota deve conter `[x, y, yaw]`, com metros para x e y e graus para yaw. Por exemplo, a estrutura é:

```json
{
  "curta": [
    ["x do ponto 1", "y do ponto 1", "orientação do ponto 1"],
    ["x do ponto 2", "y do ponto 2", "orientação do ponto 2"]
  ]
}
```

Substitua os campos entre aspas pelos números medidos, sem aspas e com ponto decimal. Salve o arquivo e confira `python3 -m json.tool config/rotas-lab.json` no shell do container. Em seguida, confirme no RViz que os pontos estão livres e faça uma volta supervisionada:

```bash
python3 scripts/patrulha.py --fisico --arquivo config/rotas-lab.json \
  --rota curta --voltas 1 --ros-args -r "__ns:=$TB4_NS"
```

Use Ctrl+C no terminal da patrulha para cancelar uma meta ativa. Confira que o robô parou. Para o ensaio com LLM, inicie `./scripts/llm.sh` no PC e repita a instrução da [prévia](../guias/4-patrulha-e-llm.md#iniciar-com-uma-frase-em-português) com `--arquivo config/rotas-lab.json`. Só use `--executar --fisico` após verificar a rota e concluir a volta supervisionada. Ao terminar, pare a patrulha, confirme o robô parado e encerre Nav2, RViz, localização e o shell principal.
