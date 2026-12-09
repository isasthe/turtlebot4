# Rede e docas da frota física

Este ensaio responde uma pergunta antes de qualquer outra frente: **o PC do laboratório consegue ver e comandar dois e depois três TurtleBots ao mesmo tempo?** A demonstração final depende disso. Faça os passos em ordem e pare no primeiro que falhar. Anote o comando, o robô e a primeira linha de erro.

Base: [Discovery Server no manual](https://turtlebot.github.io/turtlebot4-user-manual/setup/discovery_server.html) · [Rede no manual](https://turtlebot.github.io/turtlebot4-user-manual/setup/networking.html) · [Acesso ao robô em Roberto](../../../roberto/docs/guias/acesso-ao-robo.md) · [Perfis de Vidal](../../../vidal/scripts/env.sh)

## O que já se sabe

| Robô | Wi-Fi e IP registrados | ID do servidor | Origem |
| --- | --- | --- | --- |
| `robot1` | `PixelLab-2.4GHz`, `192.168.7.7` | 1 | Roberto, 16/11 |
| `robot2` | `192.168.68.54` | 2 | Vidal |
| `robot3` | `Robotica_Deco`, `192.168.68.53` | 3 | Roberto, 25/11 |

Todos usam ROS 2 Humble, Fast DDS, domínio 0 e Discovery Server no próprio robô. Os IPs vêm de DHCP e podem ter mudado.

O ponto de atenção é a Create 3. Ela fala com o Raspberry Pi pela sub-rede USB `192.168.186.0/24`, com o mesmo endereço `192.168.186.2` em todos os robôs. O DDS anuncia esse endereço, e o PC precisa de uma rota para ele através do IP do robô. Sem a rota, a descoberta não termina. Com dois robôs, o PC teria duas rotas para a mesma sub-rede. Roberto registrou exatamente esse conflito e trabalhou com um robô por vez. Os tópicos que vêm da Create 3, como `odom`, `dock_status` e as ações `dock` e `undock`, são os que provavelmente faltarão no segundo robô.

Não altere a configuração de rede dos robôs sem autorização da equipe do INF. Leia e anote antes de propor mudanças.

**Rotas (07/12/2026):** o `robot2` entregou `scan`, `odom`, `dock_status` e a câmera ao PC **sem nenhuma rota** para `192.168.185.0/24` e `192.168.186.0/24`. Ele tem o republicador da Create 3 (`/robot2/create3_repub`), que passa os tópicos dela pelo Raspberry Pi. Se o `robot1` e o `robot3` também o tiverem (`ros2 node list | grep create3_repub`), a rota descrita acima não é necessária e os três cabem no mesmo PC. Para listar tópicos, use o daemon (`ros2 daemon start` e alguns segundos): `ros2 topic list --no-daemon` lista antes de a descoberta terminar e não mostra nada. Para abrir o container: `./scripts/lab.sh robot2` (um robô) ou `./scripts/lab.sh robot1 robot2 robot3` (os três: monta o `ROS_DISCOVERY_SERVER` com cada IP na posição do ID). Com a frota, todo comando leva o namespace explícito (`/robot1/...`).

### Câmera e driver

Medido nos três robôs em 07/12/2026, por SSH. IPs nesse dia, no mesmo Wi-Fi do notebook (`Robotica_Deco`): `robot1` `192.168.68.57`, `robot2` `192.168.68.56`, `robot3` `192.168.68.53`. Vêm de DHCP e mudam: o `.54`, antes do `robot2`, era o do notebook nesse dia.

| Item | `robot1`, `robot2` e `robot3` |
| --- | --- |
| Câmera | OAK-D-PRO (Myriad X), sensor IMX378, USB `SUPER` |
| Driver | `ros-humble-depthai-ros-driver` 2.11.2; `ros-humble-depthai` 2.30.0 (DepthAI v2) |
| Configuração | `oakd_pro.yaml` de `turtlebot4_bringup`: pipeline `RGB`, `i_nn_type: none`, prévia de 250 px. Nada sobre `oakd` em `/etc/turtlebot4/` |
| Tópicos | `oakd/rgb/preview/image_raw` (30 Hz no `robot3`) e `camera_info`, além de `compressed` e `imu/data`. **Sem tópico de profundidade** |

O `turtlebot4_node` desligou a câmera cerca de 2 minutos após o boot (`OAKD stopped` no log). Para religar: `ros2 service call /robot3/oakd/start_camera std_srvs/srv/Trigger '{}'` (e `stop_camera` para desligar). Versão do driver: `dpkg -l | grep ros-humble-depthai`. Modelo: `journalctl -u turtlebot4.service -b | grep 'Device type'`.

No `robot1`, o log começava com data de 12/10: o relógio da Raspberry só se acertou depois do boot. Conferir `date` antes de rodar, porque o TF depende do horário.

### Ver a câmera no notebook

```bash
./scripts/camera.sh fotos robot3   # janela ao vivo; salva em treino_visao/dados/oakd_robot3/
./scripts/camera.sh rviz robot3    # o mesmo, mais o RViz
```

Usa a imagem `physical-ai:robo` (do projeto pai, `../infra`), com teto de 1 GB (medido: ~230 MiB). Testado no `robot3` em 07/12; `robot1` e `robot2` ainda não. Pelo Wi-Fi, o tópico comprimido em 640 px chegou a ~4 quadros/s, contra 30 na câmera.

### Rede neural dentro da câmera: limite de energia da USB

Medido em 07/12/2026 com o nosso YOLO11n. Com rede e profundidade juntas, a Raspberry cortou a porta (`over-current` no `journalctl -k`) segundos depois de a rede iniciar, e a câmera desconectou.

| Robô | Pipeline | USB | Resultado |
| --- | --- | --- | --- |
| `robot3` | rede + profundidade | 3 | corte; o container do TurtleBot caiu junto na primeira tentativa |
| `robot3` | rede + profundidade | 2 | corte |
| `robot2` | rede + profundidade | 3 | corte |
| `robot3` e `robot1` | só a rede | 2 | sem corte |
| `robot1` | só a profundidade | 2 | sem corte em ~4 min |

- **Resolução do estéreo não resolve (09/12, `robot3`):** `RGBD` + rede, IR desligado e estéreo em 400P (a menor resolução nativa) ainda deu 9 eventos de `over-current` em ~40 s e a câmera caiu (`X_LINK_ERROR`). O limite é a energia da porta USB. Entrada 640×320 não foi testada e não é recomendada (o chão fica na metade de baixo da imagem). Voltou com `carregar_modelo.sh ep30`.
- **Em uso:** só a rede (sem distância). Para ter XYZ pela câmera seria preciso alimentação externa (cabo em Y ou hub alimentado), ainda não testada.
- **Só profundidade** (`i_pipeline_type: RGBD`, `i_nn_type: none`, USB `HIGH`, sensores no padrão): `oakd/stereo/image_raw` a ~8/s, 1280×720 `16UC1` alinhada ao RGB, 88% dos pixels válidos, ~790 MiB, 72–73 °C. Com os sensores em 400p e 10 quadros/s, nada era publicado.
- **Tamanho:** cada quadro tem 1,8 MB (~15 MB/s a 8/s): não cabe cru no Wi-Fi.
- **Conferir antes de calcular posição:** o `camera_info` da prévia 640×640 informa `fx` 512, como se a imagem cobrisse toda a largura do sensor; pelo recorte quadrado seria perto de 910. Ainda não medido com trena.
- **Para voltar ao normal** depois de um corte: `sudo reboot` no robô.
- **Consumo medido no `robot3`:** um núcleo da Raspberry, ~730 MiB de 3,7 GiB, 72,5 °C após alguns minutos (com o `unattended-upgrade` rodando junto).
- **Antes de testar, conferir a bateria** (`ros2 topic echo /robotN/battery_state --once`). O `robot3` desligou durante os testes e voltou com 18%; a causa provável é a carga, não confirmada no log.
- Como carregar o modelo e o que ele detectou: [visão](../../visao/visao.md#modelo-próprio-dentro-da-oak-d-do-robô-real-0712).

## 1. Inventário de cada robô

Com o robô ligado, entre por SSH e rode:

```bash
cat /etc/turtlebot4/setup.bash | grep -E 'ROBOT_NAMESPACE|ROS_DOMAIN_ID|ROS_DISCOVERY_SERVER|RMW_IMPLEMENTATION'
ip -br addr
iwgetid -r
dpkg -l | grep -E 'ros-humble-turtlebot4-(setup|robot|base)' | awk '{print $2, $3}'
```

Anote para os três: namespace, domínio, servidor, IP do `wlan0`, nome do Wi-Fi e versões. Os três precisam estar **no mesmo Wi-Fi que o PC**, com IDs de servidor diferentes. Em `turtlebot4-setup`, abra **ROS Setup** e anote as opções que aparecem, sem salvar. Procure uma opção de republicar os tópicos da Create 3 pelo Raspberry Pi. Se ela existir na versão instalada, o PC passa a receber esses tópicos pelo Pi e a rota para `192.168.186.0/24` deixa de ser necessária. Leve essa anotação para decidir o passo 4.

## 2. Um robô a partir de Isac

Este passo prova o modo `--lab` de Isac, que ainda não foi usado com hardware. Siga o [guia de um robô](um-robo-no-laboratorio.md) até o passo 2, com `robot3` ou o robô que já está no Wi-Fi do PC. Use a rota do manual para a Create 3 desse robô.

```bash
ip route | grep -E '192.168.18[56]'
```

Critério: `scan`, `odom` e `dock_status` chegam ao container. Meça também a qualidade do enlace. A partir do host:

```bash
ping -c 50 -i 0.2 <IP do robô> | tail -2
```

Anote a perda e o RTT médio. Roberto mediu 20–35% de perda em algumas sessões, e com isso o Nav2 descarta scans por atraso.

## 3. Dois robôs ao mesmo tempo

Coloque o segundo robô no mesmo Wi-Fi. No PC, liste os dois servidores, cada um na posição do seu ID:

```bash
export RMW_IMPLEMENTATION=rmw_fastrtps_cpp
export ROS_DISCOVERY_SERVER=';<IP robot1>:11811;<IP robot2>:11811;'
export ROS_SUPER_CLIENT=True
```

Ajuste a lista para os robôs presentes. Para o `robot3`, use quatro posições: `';<IP robot1>:11811;<IP robot2>:11811;<IP robot3>:11811;'`. Abra o container com `./scripts/sim.sh --lab` e confira, robô por robô:

```bash
for r in robot1 robot2; do
  echo "=== $r ==="
  timeout 12 ros2 topic echo "/$r/scan" --once --field header.stamp --qos-reliability best_effort
  timeout 12 ros2 topic echo "/$r/odom" --once --field header.stamp --qos-reliability best_effort
  timeout 12 ros2 topic echo "/$r/dock_status" --once --qos-reliability best_effort
done
```

O `scan` vem do Pi. `odom` e `dock_status` vêm da Create 3. Registre qual dos três tópicos falta em cada robô. Esse é o resultado principal do ensaio.

## 4. Decidir o caminho da rede

- **Os dois robôs entregam os três tópicos.** Repita com três e siga para o passo 5.
- **Falta `odom` ou `dock_status` em um dos robôs.** O conflito de rotas se confirmou. Leve ao grupo e à equipe do INF a anotação do passo 1. As alternativas a avaliar são republicar os tópicos da Create 3 pelo Pi, se a versão oferecer, ou atribuir uma sub-rede USB diferente por robô. Ambas mudam a configuração do robô e pedem autorização.
- **Falta tudo de um robô.** Confira Wi-Fi, IP, posição do ID na lista e `ros2 daemon stop` no container antes de concluir que é conflito.

Não avance para navegação simultânea antes desta decisão.

## 5. Docas de cada robô

Com os tópicos chegando, teste um robô por vez, com o operador ao lado e área livre na frente da doca.

```bash
r=robot1
date +%T.%N; ros2 action send_goal "/$r/undock" irobot_create_msgs/action/Undock '{}'; date +%T.%N
timeout 12 ros2 topic echo "/$r/dock_status" --once --qos-reliability best_effort
date +%T.%N; ros2 action send_goal "/$r/dock" irobot_create_msgs/action/Dock '{}'; date +%T.%N
timeout 12 ros2 topic echo "/$r/dock_status" --once --qos-reliability best_effort
```

Critério: o undock deixa `is_docked: false` e o dock, a partir de perto da doca, volta a `is_docked: true`. Anote os dois tempos. Depois, com localização e Nav2 do robô ativos, meça o retorno de um ponto distante até a pose de aproximação da doca e o acoplamento a partir dela. Esses tempos definem quando o coordenador manda voltar.

## Registro

```text
Data, PC, commit de Isac e ID da imagem:
Inventário (robô, namespace, ID, IP, Wi-Fi, versões, opções do ROS Setup):
Um robô: tópicos recebidos, perda e RTT:
Dois robôs: tópicos recebidos por robô:
Três robôs: tópicos recebidos por robô:
Docas (robô, undock s, dock s, resultado):
Retorno ponto distante → aproximação → acoplado (s):
Primeira falha (passo, robô, comando e erro):
```
