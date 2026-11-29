# Teste de Gazebo e vídeo

Este teste verifica se o mundo oficial `maze` abre, desenha a cena e responde. O cenário vem no pacote Humble e pode ser testado sem baixar modelos do Fuel. Prepare a [imagem e a sessão gráfica](ambiente.md) primeiro.

No container `isac-sim`, ou no laboratório com ROS Humble carregado:

```bash
ign gazebo -v 3 "$(ros2 pkg prefix --share turtlebot4_ignition_bringup)/worlds/maze.sdf"
```

Gire a câmera e confira se o labirinto é visível. Encerre o teste com Ctrl+C. Se passar, faça o [ensaio com um robô](navegacao.md).

| Sintoma | O que observar |
| --- | --- |
| Sem janela ou erro de X11 | Confira `DISPLAY`, `xauth` e a sessão gráfica no host. |
| Janela preta ou travada | Confira `ls -l /dev/dri` e `id` no container. O script passa os dispositivos e grupos da GPU no Linux testado. |
| `GUI requesting list of world names` | Com o Gazebo ativo, abra um segundo shell no container e rode `ign service -l`. Em `maze`, procure `/gazebo/worlds`. No notebook, a rede padrão falhou e `--network host` funcionou. |
| Só `warehouse` demora | Confira o download dos modelos no log do servidor. A primeira abertura usa o Fuel. O cache em `.cache/ignition` sobrevive ao container. |

Se o acesso à GPU estiver confirmado mas a janela continuar preta, feche o container e compare `ISAC_RENDER=software ./scripts/sim.sh` no host. Esse modo força renderização por CPU e pode reduzir o desempenho. O teste aprovado neste notebook usou a GPU AMD exposta ao container.
