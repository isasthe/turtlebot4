# Ambiente e imagem Docker

O notebook Ubuntu 26.04 usa Docker para rodar Ubuntu 22.04 (Jammy), ROS 2 Humble e Ignition Fortress. A opção nativa no laboratório é Ubuntu 22.04 com Humble, após conferir `cat /etc/os-release` e `printenv ROS_DISTRO` com o ambiente ROS carregado. Use o [manual do simulador](https://turtlebot.github.io/turtlebot4-user-manual/software/turtlebot4_simulator.html#installation) e o [guia do TurtleBot 4 Desktop](https://turtlebot.github.io/turtlebot4-user-manual/software/turtlebot4_desktop.html) para instalar os pacotes que estiverem faltando no laboratório.

## Construir e conferir

Se partiu de `physical_ai`, rode `cd isac` no terminal Linux. `ls` deve mostrar `README.md`, `docker` e `scripts`. Confirme que `docker info` responde. Se o comando não existir, siga a [instalação do Docker Engine para Ubuntu](https://docs.docker.com/engine/install/ubuntu/). Em caso de erro de acesso ao daemon, consulte a [configuração de acesso do Docker](https://docs.docker.com/engine/install/linux-postinstall/).

```bash
./scripts/build.sh
./scripts/check.sh
```

`build.sh` cria a imagem `isac-tb4:humble` com os IDs de usuário do host e reaproveita as camadas existentes. Execute-o na primeira instalação e quando o Dockerfile mudar. A opção `--pull` atualiza a imagem base quando a equipe quiser testar uma atualização. O build pode ocorrer antes das checagens gráficas.

`check.sh` abre um container temporário e confere Jammy/Humble, identidade do usuário, Gazebo, RViz e os pares de mundo e mapa de `maze` e `warehouse`. Espere as duas linhas `Mundo e mapa disponíveis`. Se falhar, guarde a mensagem e o ID da imagem, quando disponível. Esse teste termina sem abrir janelas.

Se já construiu a imagem nesse PC, comece por `./scripts/check.sh`. Uma checagem bem-sucedida permite abrir o container com a imagem existente.

## Abrir o container no notebook

Abra um terminal na sua sessão gráfica. Confira `command -v xauth` e `printf '%s\n' "$DISPLAY"`. Se `xauth` estiver ausente, instale-o com `sudo apt-get update && sudo apt-get install -y xauth`. Se `DISPLAY` estiver vazio, abra um terminal no desktop do notebook.

```bash
./scripts/sim.sh
```

O prompt esperado é `isac@…:/work$`. Saia com `exit` quando quiser reabrir com outra imagem ou opção. Em um segundo terminal do host, use `docker exec -it isac-sim /ros_entrypoint.sh bash` para consultar ROS no mesmo container. O script define o domínio ROS 42 e `ROS_LOCALHOST_ONLY=1` para a simulação.

O script monta o repositório em `/work` e preserva os modelos do Gazebo Fuel em `.cache/ignition`. Alterações em código e configuração montados aparecem no container. Se surgirem `I have no name!` ou `groups: cannot find name for group ID 1000`, confira a imagem com `check.sh` e reabra o container após o build quando necessário.

## Decisão sobre as imagens

Vidal encadeia `base → viz → slam → llm`. O `up.sh` usa **a mesma imagem** `tb4-humble-slam` para dois containers, um de localização e um de Nav2. Primeiro confirma o laser, publica a pose e então inicia Nav2. A separação facilita ler logs e reiniciar etapas. [Dockerfiles de Vidal](../../../vidal/docker) · [Script de subida](../../../vidal/scripts/up.sh)

equipe_t7 mantém uma imagem para a simulação nesta etapa. Ela usa os metapacotes do fabricante e o Docker reportou 4,35 GB no notebook. O resultado com o `maze` é a referência para comparar uma futura redução de pacotes. Novas imagens passam a fazer sentido quando houver outro ambiente de execução, como a visão na Raspberry Pi em ARM ou a LLM no PC com dependências próprias. Se houver dependências comuns, use uma base compartilhada. Confirme a versão dos robôs antes de escolher a imagem física. [Boas práticas do Docker](https://docs.docker.com/build/building/best-practices/#create-reusable-stages)

A patrulha usa interfaces já instaladas e o cliente HTTP da biblioteca padrão. O [servidor local da LLM](4-patrulha-e-llm.md) fica num container separado, com o modelo no cache. No notebook, confirmamos a imagem `amd64`, o usuário `isac` e a leitura e escrita no dispositivo AMD `/dev/dri/renderD128`. No [laboratório](../laboratorio/um-robo-no-laboratorio.md), use a mesma imagem no PC com o perfil ROS e o mapa da sala. Uma imagem menor, sem Gazebo, passa a valer quando houver uso repetido no físico ou necessidade de distribuir e baixar menos dados.

Para a prova de um robô, Gazebo, localização, Nav2 e RViz rodam em processos iniciados por etapas, no mesmo container ROS. SLAM é usado para construir um mapa. Com o mapa salvo, o fluxo usa AMCL para localizar. Se precisarmos reiniciar ou distribuir RViz ou Nav2 separadamente, podemos primeiro executar a imagem atual em containers distintos e verificar comunicação ROS, mapa, TF e relógio antes de separar o Dockerfile. O ganho esperado seria reiniciar cada componente sem derrubar os demais. [Boas práticas de containers do Docker](https://docs.docker.com/build/building/best-practices/#decouple-applications)

Scripts curtos também aparecem em outros fluxos de robótica. O guia do PX4 usa um comando de Docker com `--network host`, X11 e opções específicas para acesso aos dispositivos Intel/AMD. Aqui, `sim.sh` concentra essa configuração do host e os guias mantêm os comandos TurtleBot 4 legíveis. [Gazebo em container no PX4](https://docs.px4.io/main/en/simulation/gazebo_container_gui)
