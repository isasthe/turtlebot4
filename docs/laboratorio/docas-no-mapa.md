# Docas no mapa, com um robô só

A missão precisa da pose de cada doca no mapa ([`missao/config/lab.yaml`](../../missao/config/lab.yaml), campo `doca`, hoje `provisorio: true`) e das docas marcadas como área proibida no mapa (o lidar não as enxerga). Um só robô basta: ele acopla em cada doca, uma de cada vez, e a localização (AMCL) dá a pose. As docas ficam onde estarão na prova.

**Situação:** a medir. Este guia é o roteiro.

## 1. Localização sobre o mapa da missão

Robô acoplado na primeira doca. Cada bloco é uma aba (ver [mapa do laboratório](mapa-do-laboratorio.md#1-gerar) para `lab.sh` e o teleop).

**Aba localização**
```bash
cd ~/physical_ai/isac/turtlebot4
./scripts/lab.sh robot2
ros2 launch turtlebot4_navigation localization.launch.py namespace:=/robot2 map:=/work/mapas/lab_final_editado.yaml
```

**Aba RViz**
```bash
./scripts/lab.sh robot2
rviz2 -d /work/sim/localizacao-lab.rviz --ros-args -r __ns:=/robot2 -r /tf:=tf -r /tf_static:=tf_static
```
O `localizacao-lab.rviz` abre parado sobre a sala, já no tamanho certo para clicar (o `mapa-lab.rviz` é para o SLAM: segue o robô e abre no meio do grid, longe do mapa). **O robô só aparece depois de uma pose inicial:** até lá o AMCL não publica o referencial `map` (08/12). Como o mapa fica longe do (0, 0), mande antes uma pose aproximada (aqui, a parede direita da sala), numa aba do container:
```bash
ros2 topic pub --once -w 1 /robot2/initialpose geometry_msgs/msg/PoseWithCovarianceStamped \
  "{header: {frame_id: map}, pose: {pose: {position: {x: -22.6, y: -1.6}, orientation: {w: 1.0}}, \
  covariance: [0.5,0,0,0,0,0, 0,0.5,0,0,0,0, 0,0,0,0,0,0, 0,0,0,0,0,0, 0,0,0,0,0,0, 0,0,0,0,0,0.3]}}"
```
Depois corrija com **2D Pose Estimate**: clique onde o robô está e arraste na direção da frente dele. O laser (pontos vermelhos) deve encostar nas paredes do mapa. Se não encostar, repita.

Não suba o Nav2: só a localização, o teleop e as ações de doca. Em 26/11 o Nav2 no PC saturou o Wi-Fi.

## 2. Convergir

Na aba teleop, desacople e ande ~1 m para frente e para trás, girando devagar: o AMCL precisa de movimento para convergir. O laser deve continuar encostado nas paredes. Depois, de frente para a doca a ~1 m:
```bash
ros2 action send_goal /robot2/dock irobot_create_msgs/action/Dock '{}'
```

## 3. Ler a pose de cada doca

Com o robô acoplado, numa aba do container:
```bash
python3 scripts/pose_atual.py
```
Sai `[x, y, yaw]` no formato do `lab.yaml`, com a incerteza. Aceite só com incerteza abaixo de ~0,1 m; se for maior, desacople, ande um pouco e acople de novo.

**Incerteza alta (0,4 a 0,6 m em 08/12):** o AMCL só se corrige com o robô andando (atualiza a cada ~0,25 m ou ~11° de giro) e com o lidar ligado, e na doca o lidar desliga. Por isso:
1. Depois do 2D Pose Estimate, ande 2–3 m e gire devagar perto de paredes e móveis (cantos ajudam).
2. Rode `pose_atual.py` **ainda fora da doca**: só siga quando der abaixo de ~0,1 m.
3. Aí vá até ~1 m da doca, `Dock`, e leia de novo. Na doca a pose não melhora mais.
No RViz, a nuvem de setas do AMCL (`particle_cloud`) deve encolher num ponto.

Para a próxima doca: desacople, dirija até ~1 m de frente para ela, `Dock`, `pose_atual.py`. A localização continua de uma doca para a outra; não feche nada. **Não leve o robô no colo**: o AMCL perde a pose.

Anote qual doca é de qual robô na prova.

## 4. Registrar

1. Em `missao/config/lab.yaml`, a pose de cada doca no robô dono dela, sem `provisorio: true`.
2. Em `missao/config/lab-edicoes.yaml`, um `apagar` não serve: a doca precisa virar **ocupada**. Acrescente uma parede curta cobrindo a frente de cada doca (a base tem ~0,3 m de largura), e rode `python3 missao/editar_mapa.py missao/config/lab-edicoes.yaml`.
3. Confira `mapas/lab_final_editado-conferir.png`.

Depois disso, `missao/gerar_pontos.py missao/config/lab.yaml` regenera os pontos de busca sobre o mapa novo ([missão completa](../sistema/missao-completa.md)).
