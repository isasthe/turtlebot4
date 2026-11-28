# Isac · TurtleBot 4

A primeira prova é **navegar com três TurtleBots 4 no mesmo mundo e mapa, vistos numa tela**. A busca coordenada, visão e LLM vêm depois de demonstrarmos essa base. [Enunciado](../nova%20task.png).

**Estado:** a imagem foi construída e os pacotes respondem. O Gazebo abriu o mundo oficial `maze` em um teste isolado com `--network host`; ainda falta executar um TurtleBot completo. O `warehouse` baixa modelos externos na primeira abertura, e o launch de três robôs ainda não foi testado. O repositório oficial registra [cuidados com namespace e Play](https://github.com/turtlebot/turtlebot4_simulator/issues/48) e [limitações relatadas com vários robôs](https://github.com/turtlebot/turtlebot4_simulator/issues/60). Cada etapa abaixo tem um resultado verificável.

## 1. Preparar o notebook Linux

Abra um terminal **na sessão gráfica** e execute no host:

Se você já iniciou ou concluiu o `docker build`, pode fazer estas conferências **agora, sem interromper nem repetir o build**. Elas apenas verificam o ambiente; não instalam nada nem alteram a imagem.

```bash
cd /home/isac-ls/physical_ai/isac
docker version
docker info
command -v xauth
printf 'DISPLAY=%s\n' "$DISPLAY"
ls /tmp/.X11-unix/
```

Espere Docker cliente e servidor respondendo, um caminho para `xauth`, `DISPLAY` preenchido e um socket `X...`. Neste notebook, Docker, `xauth` e a sessão gráfica já foram encontrados. Se `docker info` responder `permission denied`, confira `sudo docker info` e [configure o acesso ao daemon](https://docs.docker.com/engine/install/linux-postinstall/). Se `xauth` não existir, instale com `sudo apt-get update && sudo apt-get install -y xauth` **antes da etapa gráfica**. Se `DISPLAY` estiver vazio, abra um terminal na sessão gráfica **antes da etapa gráfica**.

O Ubuntu 26 do host não precisa receber ROS Humble ou Fortress: o Dockerfile usa Ubuntu 22.04, conforme o [manual TurtleBot 4](https://turtlebot.github.io/turtlebot4-user-manual/software/overview.html). O caminho nativo para o PC do laboratório está no [guia](docs/simulacao.md).

## 2. Construir a imagem — etapa em andamento

Na raiz de `isac`:

```bash
docker build --pull -t isac-tb4:humble docker/
```

**Este comando só constrói a imagem.** Ele baixa a base ROS Humble/Jammy e instala Ignition Fortress, simulador, navegação e RViz. `apt-get update` e a instalação podem demorar. Espere terminar; não inicie outro build em paralelo. Confira a linha final de sucesso e depois:

```bash
docker image ls isac-tb4:humble
```

Se falhar, guarde as últimas linhas do terminal e pare nesta etapa. Se funcionar, alterações em `sim/` e `docs/` não exigem novo build, pois a pasta é montada no container.

Há **um Dockerfile** porque Gazebo, ROS, Nav2 e RViz formam a pilha desta primeira prova. Separar imagens para SLAM ou LLM agora criaria mais pontos de integração antes de termos navegação comprovada. Se uma etapa posterior exigir serviços separados, faremos isso com base no ensaio. Referências: [simulador oficial](https://turtlebot.github.io/turtlebot4-user-manual/software/turtlebot4_simulator.html) e [tutoriais Humble](https://github.com/turtlebot/turtlebot4_tutorials/tree/humble).

### Até onde esta imagem serve para a task?

| Parte do desafio | Situação nesta imagem |
| --- | --- |
| Mundo `warehouse`, robôs simulados, docas, localização, Nav2 e RViz | Pacotes oficiais instalados pelo Dockerfile; ainda dependem de build e ensaio bem-sucedidos. |
| Três robôs no mesmo mapa e na mesma tela | O launch em `sim/` é uma tentativa inicial, ainda sem prova de execução. |
| Busca coordenada, memória, confirmação cruzada e limite de dez minutos | Código ainda precisa ser construído e testado. |
| Detecção visual, interpretação da descrição e LLM | Modelo e integração ainda não foram escolhidos ou instalados. |
| Objetos específicos no Gazebo | O mundo e os modelos dos alvos ainda precisam ser preparados para os ensaios. |
| Três TurtleBots físicos | Exige conferir ROS/Ubuntu de cada robô, rede e namespaces. A receita abaixo usa `ROS_LOCALHOST_ONLY=1` **somente para simulação dentro do container** e não comunica com robôs na rede. |

A imagem pode ser **estendida** com bibliotecas e nós quando essas partes estiverem definidas; os arquivos do projeto são montados em `/work`, então editar código não exige reconstrução. Instalar novas dependências na imagem exige novo build, normalmente com aproveitamento de camadas já baixadas. A imagem construída neste notebook também não deve ser presumida executável nas Raspberry Pi: confirme arquitetura e versão de ROS dos robôs antes de preparar a implantação física. O [manual oficial](https://turtlebot.github.io/turtlebot4-user-manual/software/overview.html) exige compatibilidade de versão entre PC e robôs.

## 3. Conferir a imagem sem abrir janelas

Só depois do build terminar com sucesso:

```bash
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

Espere Ubuntu 22.04, `humble`, a versão do Ignition e três caminhos de pacotes. Se algo falhar, registre o comando e a saída antes de abrir a simulação.

## 4. Abrir o container gráfico

Se o container anterior `isac-sim` ainda estiver aberto, digite `exit` no prompt `/work$` e aguarde a volta ao terminal do host. O modo de rede só é definido quando o container inicia; a imagem construída continua válida. Este bloco passa a autorização X11 da sessão atual e monta `isac` em `/work`. Execute no host:

```bash
cd /home/isac-ls/physical_ai/isac
(
  set -euo pipefail
  : "${DISPLAY:?Abra um terminal na sessão gráfica Linux}"
  cookie=$(xauth nlist "$DISPLAY")
  if [[ -z "$cookie" ]]; then
    echo 'Sem cookie X11: confira xauth e XAUTHORITY.' >&2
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

Espere um prompt dentro do container no diretório `/work`. `--network host` é necessário neste notebook: no teste, a rede padrão do Docker impediu a GUI de encontrar o servidor do Gazebo, enquanto a rede do host permitiu a conexão. `.cache/ignition` conserva os modelos do Gazebo Fuel entre execuções. Se aparecer `groups: cannot find name for group ID 1000` ou `I have no name!`, o shell ainda pode funcionar: o UID/GID do host foi mantido para permitir escrita, mas não há nomes correspondentes na imagem. ROS Humble e os pacotes TurtleBot, navegação e RViz responderam nesse container. Para abrir outros terminais ROS no **mesmo** container, use `docker exec -it isac-sim /ros_entrypoint.sh bash` no host.

## 5. Primeiro Gazebo, depois um robô

No shell do container, abra primeiro o mundo oficial `maze`, que já vem no pacote e não precisa baixar modelos externos:

```bash
ign gazebo -v 3 /opt/ros/humble/share/turtlebot4_ignition_bringup/worlds/maze.sdf
```

O esperado é a janela do Gazebo com o labirinto. Neste notebook, o mesmo teste com `--network host` carregou a cena e os plugins. Use Ctrl+C no terminal antes de prosseguir. Se a janela ainda não aparecer, registre as mensagens desse comando; não inicie Nav2 para depurar a interface.

Depois, execute no mesmo shell do container o exemplo oficial com **um robô**, usando o mapa correspondente ao mundo `maze`:

```bash
source /opt/ros/humble/setup.bash
unset ROS_DISCOVERY_SERVER ROS_SUPER_CLIENT
export ROS_DOMAIN_ID=42 ROS_LOCALHOST_ONLY=1
ros2 launch turtlebot4_ignition_bringup turtlebot4_ignition.launch.py \
  nav2:=true localization:=true slam:=false rviz:=true \
  world:=maze map:=/opt/ros/humble/share/turtlebot4_navigation/maps/maze.yaml
```

Espere **um** TurtleBot no mundo `maze`, Gazebo e RViz abertos. Quando carregar, clique em Play, indique a pose inicial no RViz e envie uma meta curta em área livre, seguindo o [tutorial oficial de navegação para Humble](https://turtlebot.github.io/turtlebot4-user-manual/tutorials/navigation.html). Registre se a meta terminou. Encerre esse launch antes do próximo ensaio. O `warehouse` continua sendo o cenário escolhido para os ensaios seguintes; sua primeira abertura pode demorar porque o Gazebo precisa baixar os modelos do Fuel para o cache persistente.

O [guia de simulação](docs/simulacao.md) contém os diagnósticos e o ensaio de **um, dois e três** robôs com `sim/sim.launch.py`. O launch de Isac continua experimental até passar nesse Linux.

## Onde está cada coisa

| Caminho | Uso |
| --- | --- |
| [`docker/Dockerfile`](docker/Dockerfile) | Imagem Jammy/Humble/Fortress. |
| [`sim/`](sim/) | Launch experimental e RViz da frota. |
| [`mapas/`](mapas/) | `mapa_lab_novo.yaml` e `.pgm` da equipe, para a sala física. A simulação começa com o par oficial `warehouse`. |
| [`docs/simulacao.md`](docs/simulacao.md) | Diagnóstico e ensaio de um a três robôs. |
| [`docs/roberto-vidal.md`](docs/roberto-vidal.md) | Comparação dos projetos anteriores. |
| [`AGENTS.md`](AGENTS.md) | Orientações para continuar o trabalho com IA. |
