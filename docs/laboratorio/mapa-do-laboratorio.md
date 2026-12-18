# Mapa do laboratório: gerar, salvar e editar

**Desde 17/12/2026 o mapa da missão é [`mapas/lab_20261217_editado.yaml`](../../mapas/lab_20261217_editado.yaml)**: a sala mudou e o mapa foi refeito com o `robot1` (SLAM no PC, `lab.sh robot1`), girado -16,4° com [`missao/girar_mapa.py`](../../missao/girar_mapa.py) para o corredor ficar no eixo x (os setores são retângulos alinhados aos eixos) e editado com [`missao/config/lab-edicoes-20261217.yaml`](../../missao/config/lab-edicoes-20261217.yaml). Pontos clicados com `python3 scripts/marcar_mapa.py <mapa.yaml> --saida logs/<arquivo>.txt` (um arquivo por uso, para não misturar cliques). A doca do robot1 foi lida com ele acoplado no SLAM; as outras, clicadas.

Antes, o mapa era [`mapas/lab_final_editado.yaml`](../../mapas/lab_final_editado.yaml). Ele foi gerado em 07/12/2026 com o `robot2`, por SLAM rodando no PC e com o robô dirigido pelo teclado, e depois editado. Este guia repete o processo: para refazer o mapa, completar uma área ou mudar um limite. Base: [Gerar um mapa, manual do TurtleBot 4](https://turtlebot.github.io/turtlebot4-user-manual/tutorials/generate_map.html).

Os arquivos de mapa e a origem de cada um estão em [`mapas/README.md`](../../mapas/README.md).

## Antes de começar

- **Sala:** área livre, pessoas paradas ou fora da área, portas na posição da prova. Uma porta aberta por um instante vira uma "fresta" no mapa (aconteceu em 07/12).
- **PC:** no Wi-Fi `Robotica_Deco`. O robô não precisa de rotas no PC: o republicador da Create 3 (`/robotN/create3_repub`) entrega os dados pelo Raspberry Pi.
- **Robô:** ligado e carregado. O IP aparece na tela do robô; se não for o de [`scripts/lab.sh`](../../scripts/lab.sh), use `ISAC_IP_robot2=<ip> ./scripts/lab.sh robot2`.
- **Imagem:** se for anterior a 07/12, rode `./scripts/build.sh` (teleop e câmera comprimida).
- **Terminais:** use o Terminal do Ubuntu, uma aba por passo, com um título em cada aba (botão direito → *Definir título*). Um Ctrl+C na aba errada derrubou o RViz em vez do SLAM.

## 1. Gerar

Cada bloco é uma aba. `./scripts/lab.sh robot2` abre o container na primeira vez e, nas outras, mais um terminal dentro dele.

**Aba SLAM**
```bash
cd ~/physical_ai/isac/turtlebot4
./scripts/lab.sh robot2
ros2 launch turtlebot4_navigation slam.launch.py namespace:=/robot2 sync:=false params:=/work/config/slam-lab.yaml
```
Deve aparecer `Registering sensor`. Use **sempre** `sync:=false` e o [`config/slam-lab.yaml`](../../config/slam-lab.yaml), explicados em [Problemas conhecidos](#problemas-conhecidos).

**Aba RViz**
```bash
./scripts/lab.sh robot2
rviz2 -d /work/sim/mapa-lab.rviz --ros-args -r __ns:=/robot2 -r /tf:=tf -r /tf_static:=tf_static
```
A vista segue o robô. Rodinha do mouse: zoom. Botão do meio arrastado: move a vista.

**Aba câmera** (opcional)
```bash
./scripts/lab.sh robot2
ros2 service call /robot2/oakd/start_camera std_srvs/srv/Trigger '{}'
rviz2 -d /work/sim/camera-mapa.rviz
```
A imagem vem comprimida (~0,7 MB/s, contra ~4 MB/s da crua). Para outro robô, troque `robot2` dentro do `.rviz`.

**Aba teleop**
```bash
./scripts/lab.sh robot2
ros2 action send_goal /robot2/undock irobot_create_msgs/action/Undock '{}'
ros2 run teleop_twist_keyboard teleop_twist_keyboard --ros-args -r cmd_vel:=/robot2/cmd_vel -p speed:=0.15 -p turn:=0.4
```
Teclas: `i` frente, `,` ré, `j`/`l` giram, `k` para. O foco do teclado tem de estar nesta aba.

Como dirigir:
- contorne as paredes primeiro, depois o meio, depois porta e corredor;
- no corredor, ande reto pelo meio e gire **parado e devagar** nas pontas;
- volte pelo mesmo caminho para o SLAM fechar a volta e corrigir;
- se uma parede "dobrar" no RViz, pare e espere;
- o mapa cresce a cada ~20 cm andados; parado, ele não muda (é o esperado).

## 2. Salvar (antes de fechar qualquer coisa)

**Aba salvar**
```bash
./scripts/lab.sh robot2
cd /work/mapas
ros2 run nav2_map_server map_saver_cli -f lab_novo --free 0.196 --ros-args -p map_subscribe_transient_local:=true -r __ns:=/robot2
ros2 service call /robot2/slam_toolbox/serialize_map slam_toolbox/srv/SerializePoseGraph "{filename: /work/mapas/lab_novo}"
```
Espere `Map saved successfully`. O primeiro comando grava `lab_novo.pgm` + `.yaml`; o segundo, o estado do SLAM (`.posegraph` + `.data`), para continuar o mesmo mapa depois. **Não sobrescreva `lab_final`**: use um nome novo e só troque o mapa da missão depois de conferir.

O mapa do SLAM existe só na memória até ser salvo. Em 07/12, um `docker stop` antes de salvar perdeu um mapeamento inteiro.

## 3. Encerrar

Na aba teleop: Ctrl+C, leve o robô a ~1 m de frente para a doca e rode `ros2 action send_goal /robot2/dock irobot_create_msgs/action/Dock '{}'`. Depois Ctrl+C nas outras abas e `docker stop isac-lab`.

## 4. Editar: limites, áreas espúrias e docas

O `lab_final` original nunca é editado. As edições ficam em `missao/config/lab-edicoes.yaml` (de 07/12, no histórico do Git; as do mapa atual estão em [`lab-edicoes-20261217.yaml`](../../missao/config/lab-edicoes-20261217.yaml)), com nome e coordenadas, e [`missao/editar_mapa.py`](../../missao/editar_mapa.py) gera o `lab_final_editado`:

| Edição | Efeito | Exemplo de 07/12 |
| --- | --- | --- |
| `apagar` com `tudo: true` | Tudo no polígono vira desconhecido | Tudo além do limite do corredor |
| `apagar` com `tudo: false` | Só o livre vira desconhecido; paredes ficam | Fresta da porta; raios abaixo do corredor |
| `paredes` | Linha ocupada (parede virtual): o Nav2 não planeja através dela | Limite do corredor |

Para marcar pontos novos, abra o mapa numa janela e clique (não precisa de robô):
```bash
./scripts/sim.sh                       # container sem robô; ou ./scripts/lab.sh robot2
python3 scripts/marcar_mapa.py mapas/lab_final.yaml
```
Branco é livre, cinza desconhecido, preto parede. Cada clique grava `x y` em `logs/cliques-mapa.txt` e aparece numerado; `z` desfaz, `q` sai. Para um polígono, clique em volta da área, em ordem e sem cruzar as linhas. Copie os pontos para o YAML de edições e aplique:
```bash
python3 missao/editar_mapa.py missao/config/lab-edicoes.yaml
```
Confira `mapas/lab_final_editado-conferir.png` (paredes virtuais em vermelho) antes de usar. O RViz não serve para isso: sem a GPU, ele mostra o mapa sem diferença entre livre e desconhecido.

As docas entram no mesmo arquivo depois de medidas: Docas no mapa.

## Problemas conhecidos

| Sintoma | Causa | O que fazer |
| --- | --- | --- |
| Nenhum tópico do robô aparece | `ros2 topic list --no-daemon` lista antes de a descoberta terminar | Use o daemon: `ros2 daemon start`, espere ~5 s e liste |
| Sem `scan` com o robô na doca | Economia de energia do TurtleBot 4: na doca, lidar e câmera desligam | Desacople. `start_motor` não resolveu em 07/12; reiniciar o robô e desacoplar logo resolveu |
| Mapa para de crescer; log com `Queue size has grown to: 667` e `extrapolation into the past` | O `slam.yaml` oficial processa toda leitura (`minimum_travel_*: 0.0`); o SLAM síncrono fica minutos atrasado | `sync:=false params:=/work/config/slam-lab.yaml` (processa a cada 0,2 m ou ~11°) |
| RViz abre sem mapa nem robô | O mapa nasce onde está a odometria da Create 3, que acumula (−25 m em 07/12); o RViz oficial olha para (0, 0) | Use `sim/mapa-lab.rviz`, que segue o robô |
| Câmera não aparece no RViz | Faltava `compressed_image_transport` na imagem | `./scripts/build.sh` (já está no Dockerfile) |
| Câmera parada | O `turtlebot4_node` desliga a câmera ~2 min após o boot e na doca | `ros2 service call /robot2/oakd/start_camera std_srvs/srv/Trigger '{}'` |
| Corredor torto, robô rápido | Teleop começa a 0,5 m/s e 1,0 rad/s | `-p speed:=0.15 -p turn:=0.4` |
| A imagem do mapa não abre a partir do terminal do VS Code (`eog` fecha com erro de `Settings schema`) | O VS Code do snap passa variáveis de ambiente próprias aos programas | Abra pelo explorador de arquivos, clique no `.png` dentro do VS Code, ou rode `env -u GSETTINGS_SCHEMA_DIR -u GTK_PATH -u GTK_EXE_PREFIX -u GIO_MODULE_DIR -u LOCPATH XDG_DATA_DIRS=/usr/local/share:/usr/share eog <arquivo>.png` |
| Nav2 e a missão tratam o cinza (desconhecido) como livre | O `map_saver_cli` grava `free_thresh: 0.25`; o cinza do PGM (205) vale 50/255 = 0,196 de ocupação, abaixo do limiar. Medido em 07/12: o `map_server` carregou 0 células desconhecidas | Salvar com `--free 0.196` (já no comando acima). Num mapa já salvo, trocar para `free_thresh: 0.196` no `.yaml` |
| VS Code congela ao abrir uma janela do RViz | Não confirmada. A sessão é Wayland e o VS Code roda pelo mesmo Xwayland do RViz; sem GPU no RViz continuou | Suba o SLAM e os RViz antes de abrir o VS Code, ou abra o VS Code com `code --ozone-platform=wayland`. O SLAM e o robô não param |
