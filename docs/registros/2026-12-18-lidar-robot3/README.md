# 18/12/2026: lidar do robot3 (motor) e subtensão do Raspberry Pi

Conferência: **com robô** (robot3, mais robot1 e robot2 como comparação), por `ssh`, só leitura e partida/parada do motor do lidar; o robô **não andou**. Relógio dos robôs: 14:22 a ~15:45. Nenhum código mudou. Commit do repositório: sem commit (documentação ainda não commitada).

## Contexto

Na noite de 17/12 a outra equipe que usa os TurtleBots reportou que o lidar do robot3 estava "um pouco ruim". Eles mediram a **tensão** e concluíram que o problema podia ser o **motor do lidar**, por desgaste. Não temos a medição deles (onde mediram, valor, condição): ver "O que falta".

## Resposta curta

**Parado, com ~45% de bateria, o motor do lidar do robot3 funciona como o dos outros dois robôs.** Não reproduzi nenhuma falha. A única diferença real encontrada foi um registro de **subtensão do Raspberry Pi** do robot3 desde o boot anterior (`get_throttled = 0x50000`), que **não voltou** depois de reiniciar e repetir lidar e câmera.

## Medições

**1. Antes de reiniciar (robot3 no ar havia 48 min, boot às 14:22; dados dos três ao mesmo tempo):**

| | robot3 | robot1 | robot2 |
|---|---|---|---|
| `scan_time` mediano, 150 scans | 0,1221 s (8,19 Hz) | 0,1220 s (8,20 Hz) | 0,1219 s (8,20 Hz) |
| `scan_time` mín. / máx. / desvio | 0,1188 / 0,1346 / 5,3 ms | 0,1169 / 0,1350 / 4,8 ms | 0,1179 / 0,1344 / 6,0 ms |
| Taxa em `/scan` (`ros2 topic hz`) | 7,95 Hz | 8,02 Hz | 7,85 Hz |
| Pontos por scan | 1080 | 1080 | 1080 |
| Pontos válidos (30 scans) | 69,9% (mín. 68,6%) | 75,1% | 73,5% |
| `vcgencmd get_throttled` | **`0x50000`** | `0x0` | `0x0` |
| Temperatura / carga do Pi | 56,9 °C / 1,85 | 60,8 °C / 3,26 | 53,0 °C / 0,98 |

- Modo do lidar no log do robot3: `Sensitivity, sample rate: 8 Khz, max_distance 12,0 m, scan frequency 10,0 Hz`. **Nenhum robô chega aos 10 Hz nominais**: ~8 Hz é o normal deste modo, então a taxa não distingue o robot3.
- Log do boot (14:22) do robot3: `RPLidar health status : OK`, firmware 1.29, hardware rev 7, S/N `76A79AF1…`. Sem erro do lidar no `journalctl`.
- Uma primeira amostra curta (30 scans) deu `scan_time` 0,139 s no robot3 (contra 0,122 s nos outros); **não se repetiu** nas 150 amostras seguintes.
- Pontos válidos do robot3 3 a 5 pontos percentuais abaixo: cada robô estava num lugar do laboratório, então **não dá para atribuir ao hardware**.

**2. Depois de reiniciar o robot3 (`sudo reboot`, por volta das 15:20; bateria 47%, 14,77 V; robô parado, sem mover):**

| Etapa | `get_throttled` |
|---|---|
| Boot limpo, 1 min | `0x0` |
| 5 ciclos `stop_motor`/`start_motor` (4 s cada) | `0x0` nos cinco |
| Scan rodando 15 s (7,96 Hz) | `0x0` |
| OAK-D ligada 15 s (`start_camera`; scan 7,88 Hz) | `0x0` |

## O que é a subtensão

O Raspberry Pi registra, desde o boot, problemas de energia: `vcgencmd get_throttled`. `0x50000` = bit 16 (**subtensão ocorreu**, tensão de entrada abaixo de ~4,63 V) + bit 18 (**limitação de CPU ocorreu**). Os bits "atuais" (0 a 3) estavam zerados: a queda aconteceu antes e ficou gravada. O motor do lidar e o Pi saem da mesma alimentação do robô; um motor gasto puxa mais corrente na partida, ou a bateria/conversor está fraco, e a tensão afunda. O registro **não diz quando nem por quê**.

## O que isto conclui e o que não conclui

- **Conclui:** o motor do lidar gira à mesma velocidade dos outros, sem oscilação maior, parado e com ~45% de bateria; partir o motor cinco vezes e ligar a câmera não causam subtensão.
- **Não conclui que o motor está saudável.** O desgaste pode aparecer só com o lidar frio, depois de horas ligado, ou com o robô andando.
- **Hipóteses para a subtensão de antes do reinício:** (1) pico no boot, quando lidar, Pi e OAK-D partem juntos (o log mostra a OAK-D reiniciando por `USB disconnect` às 14:22:46); (2) corrente dos motores de tração com o robô andando (não testado); (3) bateria nas pontas da carga. Já havia `over-current` da porta USB com a câmera em `RGBD` ([pendências](../../entregas/entrega-final-pendencias.md), D3/D4), então a energia do robot3 é um limite conhecido.

## Comandos

```bash
source scripts/robos.sh
ssh ubuntu@${ips[robot3]} 'bash -s' < docs/registros/2026-12-18-lidar-robot3/medir_scan_time.sh
ssh ubuntu@${ips[robot3]} 'bash -s' < docs/registros/2026-12-18-lidar-robot3/ciclo_motor.sh
ssh ubuntu@${ips[robot3]} vcgencmd get_throttled     # 0x0 = sem evento desde o boot
```

Notas: por `ssh` sem terminal o `ROS_SUPER_CLIENT` vem `False` e `ros2 topic list` não vê nada; os scripts exportam `ROS_SUPER_CLIENT=True` depois de `source /etc/turtlebot4/setup.bash`. O lidar entra em `auto standby` ~2 min depois do boot (`RPLIDAR stopped`); `start_motor` o religa e o `turtlebot4_node` o para de novo. Chamei `start_motor` nos três robôs para medir.

## O que falta

- [ ] **Rodada curta com o robot3 andando** e `get_throttled` ao final: testa a hipótese dos motores de tração. Se continuar `0x0`, ela cai.
- [ ] **Pedir à outra equipe a medição de tensão** (ponto medido, valor, condição, com lidar frio ou quente) para repetir no mesmo ponto.
- [ ] **Se o `0x50000` voltar:** reiniciar e repetir `ciclo_motor.sh`; trocar carregador/bateria e o cabo USB do lidar para comparar; só então considerar o motor do lidar.
- [ ] Lidar frio: medir o `scan_time` logo depois de uma noite desligado, para ver se o motor demora a chegar à rotação.
