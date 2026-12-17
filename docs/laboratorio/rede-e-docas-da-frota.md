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

**16/12/2026: os três robôs voltaram ao `Robotica_Deco`** (PC também). IPs lidos por ssh (namespace conferido em `/etc/turtlebot4/setup.bash`): `robot1` `192.168.68.54`, `robot2` `192.168.68.60`, `robot3` `192.168.68.57`. Já estão em `scripts/robos.sh`. Ping do PC ao `robot1`: 25 a 86 ms (média 55 ms, logo após a troca); **falta medir de novo** (no Deco eram 3 a 5 ms).
- **Como o `robot1` foi trocado** (por ssh, estando o PC no PixelLab): `sudo nmcli con modify PixelLab-2.4GHz connection.autoconnect-priority -10` (volta ao valor original, abaixo dos 0 do Deco) e `sudo nmcli con up netplan-wlan0-Robotica_Deco`. A sessão ssh cai ao trocar; depois o PC vai ao Deco e o IP novo vem da tela do robô ou do roteador. O `robot3` foi trocado por um colega. O PixelLab continua salvo como reserva (`sudo nmcli con up PixelLab-2.4GHz`).
- **Achado:** `iwgetid` não existe no Pi; use `nmcli -f IN-USE,SSID,CHAN,SIGNAL dev wifi | grep '^\*'`.

**14/12/2026:** o `Robotica_Deco` parou de funcionar. *(Histórico: em 16/12 voltou, ver acima.)*
- O `robot1` (`192.168.7.6`) e o `robot3` (`192.168.7.7`) estavam no `PixelLab-2.4GHz` (canal 10, 2457 MHz). Cada um tem dois perfis no NetworkManager: `netplan-wlan0-Robotica_Deco`, gerado pelo `turtlebot4-setup`, com prioridade 0; e `PixelLab-2.4GHz`, salvo à parte, com prioridade −10.
- A prioridade do `PixelLab-2.4GHz` passou para 10 nos dois: `sudo nmcli con modify PixelLab-2.4GHz connection.autoconnect-priority 10`. O netplan não foi alterado. Um `turtlebot4-setup` → *Apply settings* refaz só o perfil do Deco.
- O `robot2` não estava na rede (nenhum Raspberry Pi além dos dois, pelo prefixo `d8:3a:dd` do MAC).
- O `eth0` do Pi tem IP fixo `192.168.185.3/24` (visto no `robot1`). O perfil `robo-cabo` do PC usa `192.168.185.10/24`, para um cabo direto até o robô.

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

### Ver a câmera e fotografar

Ver a câmera com as caixas do YOLO: `visao/ver_deteccoes.py` com o `sim/localizacao-camera-lab.rviz` ([Como rodar no mundo real](../guias/como-rodar-real.md), passo 5). Fotos: o `no_camera.py` com `-p fotos:=...` grava uma por aviso ao coordenador ([passo 4](../guias/como-rodar-real.md)). O antigo `scripts/camera.sh` (janela ao vivo e fotos por tecla, só com o driver de fábrica) saiu em 10/12; está no histórico do Git. Pelo Wi-Fi, o tópico comprimido em 640 px chegou a ~4 quadros/s, contra 30 na câmera (07/12).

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
- **Só profundidade no `robot3` (17/12, visão no PC):** `carregar_modelo.sh ep30 camera.i_nn_type:=none camera.i_pipeline_type:=RGBD rgb.i_preview_size:=250 rgb.i_fps:=30.0`, robô fora da doca, bateria 73%. Em 5 min: **0** `over-current`, 54–55 °C, no robô `stereo/image_raw` a ~10,5/s e a prévia RGB a ~12/s. No PC, pelo Wi-Fi, `stereo/image_raw/compressedDepth` (1280×720) a ~6/s, 0,31 MB por quadro, 1,66 MB/s. Com 3 robôs seriam ~5 MB/s só de profundidade: falta medir se o Wi-Fi aguenta junto com o RGB e o Nav2.
- **Exatidão da profundidade no `robot3` (17/12, urso no chão, trena a partir da lente, mediana na região do urso em `stereo/image_raw` 1280×720):**

  | Real | Medida | Corrigida |
  | --- | --- | --- |
  | 1,0 m | 1,12 m (p10–p90 1,11–1,15) | 0,99 m |
  | 2,0 m | 2,51 m (2,48–2,55) | 1,99 m |
  | 3,0 m | 4,18 m (4,14–4,29) | 2,99 m |

  O erro cresce com o quadrado da distância (~0,12·d²), típico de deslocamento constante na disparidade do estéreo. **Correção:** `1/d_real = 1/d_medida + 0,10` (com d em metros; a constante é do `robot3` e cada câmera precisa da sua). Sem correção, a profundidade crua é pior que o horizonte a partir de ~2 m.
- **Decisão (17/12): seguir com o horizonte calibrado por trena, sem profundidade.** Motivos: carregar o driver com profundidade a cada subida custa ~80 s por robô (o `carregar_modelo.sh` não grava nada no robô, e reiniciar volta ao de fábrica); gravar a configuração no robô afetaria os outros grupos que usam os robôs; o Wi-Fi com 3 robôs não foi medido; não foi testado se o driver no nosso container volta com a profundidade depois que a câmera desliga na doca. A profundidade fica como alternativa, com a correção acima.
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

## 2. Um robô a partir de equipe_t7

Este passo prova o modo `--lab` de equipe_t7, que ainda não foi usado com hardware. Siga o [guia de um robô](um-robo-no-laboratorio.md) até o passo 2, com `robot3` ou o robô que já está no Wi-Fi do PC. Use a rota do manual para a Create 3 desse robô.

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

## 6. Nav2 no PC com o robot2 (ensaio de 10/12/2026)

Ensaio 1 da [rodada no laboratório](rodada-no-laboratorio.md#ordem-dos-ensaios): `robot2`, sem visão, sem LLM. Feito só com o `robot2`. Os robôs 1 e 3 estavam com colegas. PC `NUC14RVK-B` no Wi-Fi `Robotica_Deco` (`192.168.68.58`), imagem `isac-tb4:humble` (`sha256:b251017d19b7…`), `turtlebot4_navigation` 1.0.5 no PC e no robô, Fast DDS 2.6.12. **Resumo:** a rede foi corrigida (erros 1 a 4). Na última rodada o robô saiu da doca e voltou sozinho, mas a navegação ainda não alcança as metas (erro 5).

### Erro 1, corrigido: `/parameter_events` satura o Wi-Fi

**Sintoma.** Com `missao/subir_lab.sh` (localização e Nav2 do robô no PC), o PC passou a mandar 23 000 a 38 000 pacotes/s pelo Wi-Fi, e o ping ao robô teve 33 a 62 % de perda. Sem o Nav2 eram 40 pacotes/s e 0 %. O `preparar.sh` parava com `Sem resposta de /robot2/planner_server/get_state` ou `bt_navigator ficou em inactive`, e o log do Nav2 trazia `Failed to change state for node ... async_send_request failed` e `Aborting bringup`.

**Causa, medida.** Captura completa de 100 s com o Nav2 subindo (`tcpdump -s 0`), decodificada por tópico a partir dos anúncios de descoberta. Do PC para o `robot2` foram 1 182 281 HEARTBEAT e 133 907 DATA de `rt/parameter_events`, e o robô respondeu com 110 737 ACKNACK desse tópico. Todo o resto somou menos de 3 %. O `/parameter_events` é global e confiável, e no Humble todo nó publica e assina nele: o Nav2 no PC tinha 41 publicadores e 54 assinantes ligados aos nós do robô. Com a perda do Wi-Fi, o reparo dessas amostras não termina e alimenta mais perda.

**Hipóteses descartadas (medidas):** as rotas para a Create 3 (o `create3_repub` está nos três robôs), o `ROS_SUPER_CLIENT` dos comandos de CLI, um processo por servidor (com `use_composition` o tráfego ficou igual, 33 669 pacotes/s) e o PC ligado aos três servidores (ligado só ao do `robot2`, 23 569 pacotes/s).

**Correção.** `missao/nav2_lab.launch.py` inclui os dois launches oficiais do TurtleBot 4 com `SetRemap('/parameter_events', '/robotN/parameter_events_pc')`. Os nós do PC só trocam esse tópico entre si, e os parâmetros seguem acessíveis pelos serviços de cada nó. O `subir_lab.sh` passou a usá-lo. Resultado em 8 subidas: 360 a 2 600 pacotes/s, 0 % de perda e RTT de 3 a 5 ms. Em duas delas o `preparar.sh` terminou com `Frota pronta para a missão`, e `amcl`, `bt_navigator` e `controller_server` ficaram `active [3]`.

**Nav2 dentro do robô não serve:** o Wi-Fi fica limpo (44 pacotes/s), mas a carga do Pi foi a 21 em 4 núcleos, e o `lifecycle_manager` abortou dentro do robô, como em 25/11.

### Erro 2, contornado: resposta de serviço perdida dentro do PC

**Sintoma.** Em 3 de 9 subidas com o remap, a localização ou o Nav2 travou na subida, com o Wi-Fi limpo. O `lifecycle_manager_localization` pediu `Configuring amcl` e nunca recebeu a resposta. O AMCL registrou `failed to send response to /robot2/amcl/change_state (timeout): client will not receive response`. O mesmo aconteceu com o `smoother_server`.

**Causa provável.** Os processos do PC só se descobrem pelo Discovery Server do robô, pelo Wi-Fi. Se o pedido chega antes de o leitor de resposta do cliente ser descoberto, o rmw descarta a resposta.

**Correção.** O `preparar.sh` agora chama `sim/retomar_nav2.py <robô> localizacao` antes da pose: ativa `map_server` e `amcl` se o gerente tiver parado no meio, e não faz nada se já estiverem ativos. Na rodada das 17:25 a localização subiu sozinha, então esse caminho ainda não foi exercitado numa trava real. Alternativas avaliadas: repetir a subida à mão funciona, mas pede alguém olhando o log. Um Discovery Server local no PC foi **testado e piorou**: com `fastdds discovery -i 4 -l 127.0.0.1 -p 11888` e o PC ligado aos dois servidores, o `preparar.sh` deixou de ver o `dock_status`, e o PC chegou a receber 11 000 pacotes/s.

### Erro 3, corrigido: `lab.sh` não abria o container em segundo plano

`ISAC_DESTACADO=1 ./scripts/lab.sh …` abria e fechava o container na hora: o `bash` sem terminal sai no fim da entrada. Agora, com essa variável, o `lab.sh` passa `sleep infinity` ao `sim.sh --lab`, e uma segunda chamada só avisa que o container já está aberto. Conferido às 17:24 com `robot2`.

### Erro 4, resolvido reiniciando: a Create 3 do `robot2` sumiu do ROS

Às 17:03, o `dock_status` chegava (acoplado, 99 %). Às 17:11, a rodada parou com `Sem /robot2/dock_status`. Dentro do próprio robô, os nós `/robot2/_do_not_use/...` da Create 3 apareciam, mas nenhum tópico deles. A Create 3 respondia ao ping pela USB (`192.168.186.2`). `sudo systemctl restart discovery.service turtlebot4.service` no robô não resolveu em 5 minutos. Aconteceu depois de umas 20 subidas e descidas de processos do PC e do teste com o servidor local. Com o `robot2` reiniciado (a Create 3 tem processador próprio), o `dock_status` voltou. Antes de cada ensaio, confira o `dock_status` dentro do robô.

### Ensaio 1 às 17:25: rede limpa, navegação bloqueada (erro 5, em aberto)

Com as correções acima, `./scripts/lab.sh robot2` (destacado), `missao/subir_lab.sh robot2` e `./scripts/rodada.sh 'encontre a bola' --robos robot2 --sem-visao --sem-llm --limite 300`:

- **Rede:** 742 de 742 pings respondidos (RTT médio 3,8 ms), mediana de 333 pacotes/s saindo do PC.
- **Missão:** `preparar.sh` terminou com `Frota pronta para a missão`. O robô saiu da doca em 6,8 s e no fim voltou a acoplar sozinho (na 3ª tentativa, aos 333 s). `FIM valido=False`: os 6 pontos de busca e 3 retornos terminaram com `status=6` (abortado) após ~23 s cada, e ele não passou de ~1,8 m da doca.
- **Sintoma no Nav2:** `No valid trajectories out of 419` com `BaseObstacle/Trajectory Hits Obstacle` (587 vezes), `GridBased: failed to create plan with tolerance 0.50` (36) e recuperações paradas por `Collision Ahead` (spin e backup). Para o Nav2, o robô estava cercado de obstáculos.
- **Colisão (relato do operador):** o robô saiu da doca, andou e **bateu no pé de uma mesa várias vezes seguidas**; foi preciso tirá-lo do chão. Recolocado um pouco à frente, ficou parado um tempo (o AMCL não sabe que ele foi carregado, então a pose ficou ainda mais errada e o Nav2 não achou trajetória). Depois voltou e acoplou: o acoplamento final usa os sensores da doca, não o mapa.
- **O laboratório estava bem diferente do dia do mapa** (móveis em outros lugares). O mapa só será regravado depois; os próximos ensaios seguem com o `lab_final_editado`, sabendo disso.
- **Descartado:** rede e TF. Só 2 scans descartados por horário e 60 avisos de ritmo do controlador em ~6 min.
- **Causas prováveis, a conferir no RViz com o `local_costmap`:**
  1. **Mapa desatualizado** (a mais provável). O AMCL compara o laser com um mapa de outro arranjo e erra a pose. O mapa põe obstáculos onde hoje é livre (daí `Trajectory Hits Obstacle` e `Collision Ahead`) e não tem os móveis novos. Um pé de mesa é fino e dá poucos pontos no laser 2D, o que explica a insistência das recuperações contra ele.
  2. `inflation_radius` de 0,45 m do TurtleBot 4 numa área apertada, com as docas vizinhas como obstáculo. É o mesmo ajuste previsto para a porta (B3).
  3. Pose inicial errada se a doca mudou de lugar desde 09/12 (ver A8 nas pendências).
- **Segurança:** até o mapa novo, cada ensaio com o robô andando precisa de alguém ao lado, pronto para levantá-lo.
- **Próximo passo:** repetir com o RViz aberto (`local_costmap` e `scan` sobre o mapa) e uma meta manual a 1–2 m. Depois, testar `inflation_radius` menor, por exemplo 0,30 m, sobre os parâmetros do TurtleBot 4.

### Ensaio 2 às 18:08: robot2 com visão e LLM, só no lado das docas: bola achada

Mesmo mapa (o laboratório continua diferente dele), bola escondida pelo operador no lado das docas.

- **Comando:** `./scripts/rodada.sh 'Encontre a bola de vôlei' --config missao/config/lab-docas.yaml --robos robot2 --limite 300`. O `lab-docas.yaml` limita a busca a `sala_leste` (7 pontos, `areas_busca`). Visão: `./scripts/implantar_visao.sh robot2 ep30` e `no_camera.py` no robô com `-p fotos:=$HOME/isac_visao/fotos`, sem cor. LLM: `ISAC_DESTACADO=1 ./scripts/llm.sh`.
- **Resultado:** bola **localizada aos 83 s** em (-22,17; -5,81), confiança 0,99, no lugar certo segundo o operador. Três fotos com a caixa e a posição (`logs/fotos-ensaio2/`, fora do git); também avistou um urso aos 76 s. Cobertura de 7/7 pontos e volta à doca aos 213 s, `FIM valido=True`.
- **Navegação:** 3 erros de colisão ou plano no log do Nav2, contra mais de 600 no ensaio 1. O robô **bateu numa cadeira que não deveria estar ali** (fora do mapa).
- **Por onde andou:** depois da bola, foi aos pontos 6, 5 e 3 de `sala_leste`, todos dentro do retângulo do setor (x > -24,6, y > -7,8). Mas o setor cobre também a metade sul da sala, e o **ponto 3 (-24,42; -5,38) fica do outro lado da bancada**, com o limite em x = -24,6 a oeste dela. Ver `mapas/lab_final_editado-setores.png` e a rodada desenhada com `missao/desenhar_setores.py --log`. Para "só o lado das docas", o setor precisa de outro limite (pendente, a decidir com o mapa novo).
- **LLM:** 1ª decisão em 25 s (acima dos 20 s de espera da regra de reserva, que passou a 25 s), as outras de 8 a 22 s. Ela pediu 9 vezes que o próprio robot2 confirmasse a bola, e o coordenador recusou todas, porque a confirmação exige outro robô. Com um robô só, a LLM não sabe que está sozinha.
- **Ao parar tudo:** o `dock_status` mostrou o robot2 fora da doca (`dock_visible: true`, `is_docked: false`), embora a rodada tenha registrado o acoplamento.
- **Engano meu durante a preparação:** `ros2 topic list` sem `--spin-time` mostrou 0 tópicos, no PC e no robô, e eu reiniciei o `discovery.service` e o `turtlebot4.service` do robot2 à toa. Com `--spin-time 15` aparecem os 33 tópicos. No modo super cliente, use sempre `--spin-time` antes de concluir que a descoberta caiu.
- **Acompanhar ao vivo:** `python3 visao/ver_deteccoes.py robot2` e `rviz2 -d /work/sim/localizacao-camera-lab.rviz --ros-args -r __ns:=/robot2 -r /tf:=tf -r /tf_static:=tf_static` no `isac-lab`, que mostram mapa, laser, costmaps, plano e a câmera com as caixas do YOLO na mesma janela.

### Para repetir

```bash
./scripts/lab.sh robot2                                  # só o servidor do robot2: não toca os outros robôs
bash missao/subir_lab.sh robot2                          # no container; confira "Managed nodes are active" no log
./scripts/rodada.sh 'encontre a bola' --robos robot2 --sem-visao --sem-llm --limite 300
```

Medições, capturas e logs do dia: `logs/rede-ensaio1*.csv`, `logs/ping-ensaio1*.txt`, `logs/rodada-ensaio1*.txt` e `logs/lab-robot2-*.log` (fora do git).

## 7. Três robôs com o Nav2 no PC (11/12/2026)

**Sintoma.** Com o `subir_lab.sh robot1 robot2 robot3`, cada robô passou a transmitir 31 a 44 Mbit/s, e o ping foi a 41 a 157 ms. O `preparar.sh` parava com `Sem /robotN/dock_status`. Com dois robôs o ping ficava em ~3 ms; sem o Nav2, ~1 Mbit/s.

**Causa, medida.** Captura de 20 s no robot3 (`sudo tcpdump -i wlan0 -s 0 -w /tmp/cap.pcap udp`), decodificada por submensagem RTPS: ~92 % eram anúncios de descoberta (SEDP, publicações e assinaturas) do servidor do robô para o PC; os tópicos de dados não chegavam a 1 %. O `lab.sh` exporta `ROS_SUPER_CLIENT=True` (necessário ao `ros2` de inspeção), e os 33 processos do Nav2 herdavam o valor: um super cliente recebe todos os anúncios do sistema, um cliente comum só os dos tópicos que usa. Além disso, cada pacote ia duas vezes, ao IP do PC no Wi-Fi e a `172.18.0.1` (ponte do Docker).

**Correção.** `missao/subir_lab.sh` sobe o Nav2 com `ROS_SUPER_CLIENT=False`. Resultado com os 3 Nav2: 2,3 a 3,1 Mbit/s por robô e ping de 2 a 5 ms. A cópia para `172.18.0.1` continua (pendência B2).

## Registro

```text
Data, PC, commit de equipe_t7 e ID da imagem:
Inventário (robô, namespace, ID, IP, Wi-Fi, versões, opções do ROS Setup):
Um robô: tópicos recebidos, perda e RTT:
Dois robôs: tópicos recebidos por robô:
Três robôs: tópicos recebidos por robô:
Docas (robô, undock s, dock s, resultado):
Retorno ponto distante → aproximação → acoplado (s):
Primeira falha (passo, robô, comando e erro):
```
