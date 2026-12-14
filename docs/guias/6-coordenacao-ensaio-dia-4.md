# Busca e confirmação em simulação

Este ensaio usa o `maze` oficial com três TurtleBots Lite. `robot1` atravessa a passagem, relata um achado e libera a área. `robot2` só entra depois da liberação. `robot3` mantém a varredura no leste durante a verificação. As observações são mensagens de teste. Os movimentos, a localização e o feedback de navegação vêm do Gazebo e do Nav2.

## Abrir a frota e preparar as poses

No Linux, na raiz de equipe_t7, encerre uma sessão antiga de `isac-sim` pelo terminal em que foi aberta. Confira a imagem. No notebook preparado, a versão usada no ensaio começa com `sha256:a24d4495754b`. Em outro computador, siga o [guia de ambiente](1-ambiente-docker.md).

```bash
docker image inspect isac-tb4:humble --format '{{.Id}}'
ISAC_SIM_DOMAIN_ID=43 ISAC_SIM_PARTITION=isac_dia4 ./scripts/sim.sh
```

O domínio e a partição separam este ensaio de sessões ROS e Gazebo antigas no notebook. No **terminal A**, quando aparecer `/work$`, rode:

```bash
set -o pipefail
ros2 launch /work/sim/sim.launch.py world:=maze robos:=3 model:=lite cameras:=false \
  x2:=0.6 y2:=-0.75 x3:=1.7 y3:=0.2 2>&1 | tee "logs/dia4-launch-$(date +%Y%m%d-%H%M%S).log"
```

Abra o **terminal B** no Linux, entre no container e rode a preparação. Ela informa a pose inicial assim que cada robô está pronto. Pode começar enquanto o launch ainda está subindo a frota. O script termina depois de verificar os nós do Nav2, a odometria e o desacoplamento dos três.

```bash
docker exec -it isac-sim /ros_entrypoint.sh bash
```

```bash
set -o pipefail
bash /work/sim/preparar_coordenacao.sh 2>&1 | tee logs/dia4-preparo.log
```

Espere `Três robôs prontos` e confira as três setas no mesmo mapa do RViz. Se a preparação falhar, registre o primeiro erro. Se o mundo estiver preto e der timeout em `/clock` ou nos serviços do Gazebo, encerre o launch no terminal A. Se o mundo continuar respondendo e o log indicar falha do gerenciador de lifecycle, siga a [recuperação de estados do Nav2](5-frota-simulada.md#ensaio-registrado-com-três-robôs) para o namespace indicado. Repita a preparação com os robôs parados.

## Executar a busca

No **terminal B**, inicie o coordenador. Durante a prova, o script controla as metas dos três robôs.

```bash
python3 /work/sim/coordenar.py 2>&1 | tee "logs/dia4-coordenacao-$(date +%Y%m%d-%H%M%S).log"
```

Abra o **terminal C** no Linux e entre com `docker exec -it isac-sim /ros_entrypoint.sh bash`. Quando o terminal B mostrar `Envie a observação simulada de robot1`, publique o achado. Se a passagem ainda estiver reservada, `robot2` fica esperando.

```bash
timeout 15 ros2 topic pub --once /ensaio/observacao std_msgs/msg/String \
  '{data: "{\"robo\":\"robot1\",\"objeto\":\"garrafa amarela com tampa preta\",\"x\":-2.55,\"y\":-2.72}"}'
```

Quando o coordenador mostrar `Envie a observação simulada de robot2 para confirmar`, publique a segunda observação. O teste exige o segundo robô, a mesma descrição e posição a até 0,4 m do relato inicial.

```bash
timeout 15 ros2 topic pub --once /ensaio/observacao std_msgs/msg/String \
  '{data: "{\"robo\":\"robot2\",\"objeto\":\"garrafa amarela com tampa preta\",\"x\":-2.51,\"y\":-2.69}"}'
```

## Conferir e encerrar

No log, confirme esta ordem:

1. `PASSAGEM liberada por robot1` antes de `PASSAGEM reservada para robot2`.
2. `robot3 segue em varredura enquanto robot2 verifica` antes de `CONFIRMADO por robot2`.
3. `ENSAIO CONCLUÍDO` após `robot3` terminar o trecho em curso.

Se uma meta abortar, guarde o primeiro erro e a etapa. O coordenador tenta cancelar as metas restantes. Se o cancelamento ficar sem confirmação, pause o Gazebo e encerre o launch no terminal A. Digite `exit` ao voltar para `/work$`. Os logs ficam em `logs/` na raiz de equipe_t7.

## Ensaio registrado em 29/11/2026

A imagem empacotada `sha256:a24d4495754b` subiu três robôs com odometria e Nav2 ativos. O RViz mostrou as três poses e `Global Status: Ok`. O coordenador registrou a liberação de `robot1` antes da reserva de `robot2` em 120,5 s, feedback de `robot3` durante a verificação, confirmação por `robot2` em 214,0 s e `ENSAIO CONCLUÍDO` em 216,9 s. As duas observações foram publicadas automaticamente nos respectivos sinais, usando o mesmo tópico do guia. Os tempos são de parede a partir do início do coordenador.

Os comandos de preparação foram executados no ensaio e depois reunidos em `sim/preparar_coordenacao.sh`.

## Repetição com o script consolidado em 30/11/2026

No commit `ea6ebdd`, com a mesma imagem, o guia foi repetido do zero com domínio 43 e partição `isac_dia5`. A subida não abortou. `preparar_coordenacao.sh` terminou com `Três robôs prontos`, os sete nós de navegação ativos e `is_docked` falso nos três. O coordenador registrou a liberação de `robot1` antes da reserva de `robot2` em 101,5 s, feedback de `robot3` durante a verificação, confirmação em 200,8 s e `ENSAIO CONCLUÍDO` em 208,5 s. As observações foram publicadas automaticamente nos sinais. Logs locais em `logs/dia5-verif-launch.log`, `logs/dia5-verif-preparo.log` e `logs/dia5-verif-coordenador.log`. Falta a gravação feita por outra pessoa do trio. Logs locais em `logs/dia4-ensaio-launch.log`, `logs/dia4-ensaio-preparo.log` e `logs/dia4-ensaio-coordenador.log`. Captura em `logs/dia4-rviz.png`.
