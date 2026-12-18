# Procedimento do dia: subir os três robôs uma vez só

Objetivo: com os robôs ligados e nas docas, **um comando** deixa os três prontos, sem reinício manual. A análise das quedas, com a evidência e as fontes oficiais, está na [spec dos robôs caindo na subida](../../specs/robos-caindo-na-subida/SPEC.md).

## Antes de subir

1. Ligue os três robôs nas docas e **espere ~5 min**. A câmera e a base Create 3 levam esse tempo depois do boot, e a câmera fica desligada enquanto o robô está na doca.
2. Confira os IPs na tela de cada robô contra os de `scripts/robos.sh`.
3. **Não use `ISAC_DESCOBERTA=pc`.** O manual oficial desaconselha um servidor de descoberta no PC. Em 17/12, nesse modo, a base do robot3 passou a ver os tópicos `_internal/wheels_command` das bases dos outros robôs, e os robôs caíram várias vezes. O padrão (`robo`) segue a topologia oficial: um servidor em cada robô e o PC como cliente.

## Subir (um comando)

```bash
./scripts/painel.sh robot1 robot2 robot3 --visao pc --config missao/config/lab-corredor.yaml
```

- Antes do Nav2, o passo `camera` (só com `--visao pc`) põe a câmera de fábrica de cada robô em prévia 640×640 a 10 Hz e profundidade 640×360 a 5 Hz, ~35 s por robô, em paralelo. Na doca, a câmera continua parada e a configuração vale no `undock`. Nada fica gravado: reiniciar o robô volta ao de fábrica. No log da visão (`logs/visao-pc-*.log`), cada detecção diz a fonte da distância (`profundidade` ou `chão`). Só os robôs com constante em `scripts/robos.sh` (`profundidades`) usam a profundidade; os outros usam o horizonte ([registro de 18/12](../registros/2026-12-18-driver-camera-e-quadros/README.md)).
- O Nav2 sobe **um robô por vez**. Subindo juntos, o bond de 4 s estourou nos três em 17/12.
- **Rode uma vez só.** Cada subida, cada Nav2 abortado e cada `ros2` CLI avulso registram participantes novos no servidor de cada robô, e os antigos ficam mortos lá. Esse acúmulo vem antes das quedas: houve 7 subidas seguidas em 14/12 e 5 em 17/12.
- Se só um robô falhar, rode **o comando que o painel mostra**. Ele refaz só o que está ❌ e não mexe no Nav2 de quem passou.
- Durante o dia, **não rode `ros2 topic list/echo/hz` avulsos no PC**. Para ver o estado, use o painel e `./scripts/conferir_robos.sh`, que é um nó só.
- O container roda com `ROS_SUPER_CLIENT=False`, como no `configure_discovery.sh` oficial. Só o terminal aberto por `./scripts/lab.sh` é super cliente.

## Se um robô não entregar `odom`, `dock_status` ou TF (B6)

Antes de reiniciar qualquer coisa, a conferência já salvou `logs/b6-<data>-<robô>/`. Tente nesta ordem e **anote o que resolveu** no registro do dia:

1. **Reiniciar o `discovery.service` do robô por ssh:**

   ```bash
   ssh ubuntu@<ip> sudo systemctl restart discovery.service
   ```

   Ele não aparece no manual, mas resolveu o robot3 em 17/12.
2. **Reiniciar o app da Create 3 pelo portal web** (`http://<ip do robô>:8080`, menu de reinício da aplicação). É a recuperação oficial quando os tópicos da Create 3 somem.
3. **Reiniciar a base na mão:** tire o robô da doca, segure o Power até desligar e recoloque na doca. Espere ~5 min.
4. **Se os tópicos `_do_not_use` sumiram:** use "Reset Create3" no `turtlebot4-setup` do robô.

Durante a rodada, um robô sem `odom` há 15 s sai sozinho, e os outros seguem (`ciclo.SEM_DADOS_S`).
