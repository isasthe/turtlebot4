# Roteiro de 18/12: driver de fábrica da câmera (testes obrigatórios)

**Executado em 18/12 com o robot1 (os 4 testes) e o robot2 (só o teste 2): todos passaram.** Resultado e medidas no [registro](../registros/2026-12-18-driver-camera-e-quadros/README.md). **Versão encurtada, para repetir:** um robô basta; faça o 1 e o 4 acoplado (só `param`), e o 2 e o 3 com o robô fora da doca. O texto abaixo é o original, com as correções do dia (`--spin-time`, câmera desligada na doca).

Roteiro do dia, no Git para servir no PC do laboratório. Ao terminar, os resultados vão para um registro em `docs/registros/` e para as pendências. O roteiro fica como histórico. Contexto e fontes: [driver de fábrica da OAK-D](../referencias/driver-oakd-de-fabrica.md).

**Objetivo:** saber se o driver que já vem no robô liga a profundidade sem o nosso `carregar_modelo.sh` (~80 s por robô), se a mudança sobrevive à doca e se o reinício desfaz tudo. De quebra, explicar a prévia 640×360 de 17/12.

**Quando:** **antes** da subida do dia, com um robô de cada vez e nada nosso no ar (`./scripts/painel.sh --descer`). Os comandos `ros2` avulsos registram participantes no servidor de descoberta do robô ([procedimento do dia](procedimento-do-dia.md)). Por isso o teste 4 reinicia o robô, e ele fica limpo para a rodada.

**Robô:** comece pelo `robot3`, que em 17/12 rodou a profundidade 5 min sem corte. Troque `robot3` e o IP (`scripts/robos.sh`) se usar outro.

## 0. Preparação (5 min)

- [ ] `git pull` na raiz de Isac.
- [ ] Robô ligado há ≥ 5 min, **fora da doca** e em lugar livre (na doca a câmera fica desligada).
- [ ] `ping -c 3 <ip>` responde, com média < 100 ms.
- [ ] Abra um terminal **no robô** e deixe-o aberto até o fim:
  ```bash
  ssh ubuntu@<ip>
  source /etc/turtlebot4/setup.bash && export ROS_SUPER_CLIENT=True
  ns=$ROBOT_NAMESPACE      # /robot3
  dpkg -l | grep ros-humble-depthai-ros-driver     # anote a versão (esperado 2.11.2)
  ```

## 1. Parâmetros de fábrica e tamanho da prévia (3 min)

```bash
ros2 param dump --spin-time 5 $ns/oakd > ~/oakd-fabrica-$(date +%Y%m%d-%H%M).yaml   # sem --spin-time dá "Node not found" e grava o erro no arquivo
grep -E "i_pipeline_type|i_preview_size|i_keep_preview|i_nn_type|i_width|i_height" ~/oakd-fabrica-*.yaml
ros2 topic echo --once $ns/oakd/rgb/preview/camera_info | grep -E "^(width|height)"
```

- [x] **Passa:** igual ao `oakd_pro.yaml` (`RGB`, `none`, `250`) e prévia 250×250. (18/12: robot1 e robot2. O `camera_info` só aparece com o robô **fora da doca**; acoplado a câmera está desligada, mas o `param dump` funciona.)
- [ ] **Se der 640×360**, ou parâmetro diferente do `oakd_pro.yaml`: anote qual. Essa é a causa do 640×360 de 17/12.

## 2. Profundidade pelo driver de fábrica (8 min)

```bash
date +%T; ros2 param set $ns/oakd camera.i_pipeline_type RGBD
ros2 service call $ns/oakd/stop_camera std_srvs/srv/Trigger '{}'
ros2 service call $ns/oakd/start_camera std_srvs/srv/Trigger '{}'; date +%T
timeout 20 ros2 topic hz $ns/oakd/stereo/image_raw      # repita até aparecer taxa; anote a hora
timeout 10 ros2 topic hz $ns/oakd/rgb/preview/image_raw
```

Depois de 5 min:

```bash
sudo journalctl -k --since "-6min" | grep -ci "over-current"
vcgencmd measure_temp
```

- [ ] **`param set` aceito?** Se recusar (parâmetro só de leitura), **pare aqui**: a hipótese cai e não há mais nada a medir.
- [ ] **Tempo** do `param set` até a 1ª taxa da profundidade (a comparar com ~80 s do `carregar_modelo.sh`).
- [ ] Taxas da profundidade e da prévia (em 17/12: ~10,5/s e ~12/s, pelo nosso container).
- [ ] **Passa:** 0 `over-current` em 5 min e temperatura < 75 °C.

## 3. A mudança sobrevive à doca? (5 min)

O `power_saver` do robô para a câmera ao acoplar e a liga ao desacoplar.

```bash
ros2 action send_goal $ns/dock irobot_create_msgs/action/Dock '{}'        # robô à frente da doca
ros2 param get $ns/oakd camera.i_pipeline_type                           # ainda RGBD?
ros2 action send_goal $ns/undock irobot_create_msgs/action/Undock '{}'
sleep 15; timeout 20 ros2 topic hz $ns/oakd/stereo/image_raw
```

- [ ] **Passa:** depois do undock, a profundidade volta sozinha, sem comando nosso.
- [ ] Se o Dock falhar (fora do cone da doca), leve o robô à frente da doca com o Nav2 ou à mão e repita. Isso não reprova o teste.

## 4. Reinício desfaz tudo (5 min)

```bash
sudo reboot
# ~2 min depois, novo ssh e o mesmo source/export do passo 0, robô fora da doca:
ros2 param get $ns/oakd camera.i_pipeline_type                           # esperado: RGB
```

- [ ] **Passa:** volta `RGB`. Nada ficou gravado no robô (não afeta os outros grupos).

## Resultado e decisão

| Teste | Resultado | Hora | Observação |
|---|---|---|---|
| 1. Parâmetros e prévia | passou (250×250, igual ao `oakd_pro.yaml`) | 13:30 | robot1 e robot2; 640×360 **não** vem do driver de fábrica |
| 2. Profundidade (aceito? tempo, taxas, over-current, °C) | passou: aceito, 28 a 30 s, 28 a 29 Hz, 0 over-current, 57 °C | 13:32 | robot1 e robot2; taxas medidas **no robô**, não no PC |
| 3. Doca | passou: `RGBD` sobrevive ao dock; a profundidade volta em ≤ 15 s depois do undock | 13:39 | só robot1 |
| 4. Reinício | passou: volta `RGB` | 13:41 | robot1 e robot2 |

- **2, 3 e 4 passaram (18/12):** a profundidade dispensa o `carregar_modelo.sh`. Antes de usá-la na rodada, ainda falta rever a decisão de 17/12 (horizonte com trena) e medir a banda com 3 robôs (~1,7 MB/s por robô em 17/12). Isso é outra tarefa.
- **2 recusado ou com corte:** fica o horizonte calibrado. Anote o motivo na [pendência da profundidade](../entregas/entrega-final-pendencias.md#d-visão-com-os-objetos-reais).
- Registre comando, hora, versão do driver e o `oakd-fabrica-*.yaml` no registro do dia.
