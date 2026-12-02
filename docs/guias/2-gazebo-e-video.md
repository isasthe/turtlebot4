# Teste de Gazebo e vídeo

Este teste verifica se o mundo oficial `maze` abre, desenha a cena e responde. O cenário vem no pacote Humble e pode ser testado sem baixar modelos do Fuel. Prepare a [imagem e a sessão gráfica](1-ambiente-docker.md) primeiro.

No container `isac-sim`, ou no laboratório com ROS Humble carregado:

```bash
ign gazebo -v 3 "$(ros2 pkg prefix --share turtlebot4_ignition_bringup)/worlds/maze.sdf"
```

Gire a câmera e confira se o labirinto é visível. Encerre o teste com Ctrl+C. Se passar, faça o [ensaio com um robô](3-navegacao-um-robo.md).

| Sintoma | O que observar |
| --- | --- |
| Sem janela ou erro de X11 | Confira `DISPLAY`, `xauth` e a sessão gráfica no host. |
| Janela preta ou travada | Confira `ls -l /dev/dri` e `id` no container. O script passa os dispositivos e grupos da GPU no Linux testado. |
| Tela preta com ROS aguardando vários serviços | Rode `docker exec isac-sim df -h /dev/shm` no Linux. O ensaio com dois robôs chegou a 99% do limite padrão de 64 MiB e o Fast DDS falhou ao abrir uma porta de memória compartilhada. O script agora inicia a simulação com limite de 512 MiB. Para aplicar, saia do container antigo e rode `./scripts/sim.sh` novamente. [Limite de memória compartilhada do Docker](https://docs.docker.com/engine/containers/run/) |
| `OGRE EXCEPTION` com `sun already exists` e `/clock` parado | Confira se a imagem foi reconstruída depois da [correção do sistema de sensores](5-frota-simulada.md). Na frota, apenas `robot1` carrega o plugin que renderiza os sensores de todos. |
| `GUI requesting list of world names` | Com o Gazebo ativo, abra um segundo shell no container e rode `ign service -l`. Em `maze`, procure `/gazebo/worlds`. No notebook, a rede padrão falhou e `--network host` funcionou. |
| Só `warehouse` demora | Confira o download dos modelos no log do servidor. A primeira abertura usa o Fuel. O cache em `.cache/ignition` sobrevive ao container. |

Se o acesso à GPU estiver confirmado mas a janela continuar preta, feche o container e compare `ISAC_RENDER=software ./scripts/sim.sh` no host. Esse modo força renderização por CPU e pode reduzir o desempenho. O teste aprovado neste notebook usou a GPU AMD exposta ao container.
