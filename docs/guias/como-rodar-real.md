# Como rodar no mundo real (robôs físicos)

Passo a passo da missão com os TurtleBot 4 do laboratório: os robôs saem das docas, buscam os objetos pedidos, confirmam cada achado com outro robô e voltam a acoplar. É a mesma missão da [simulação](como-rodar-simulacao.md), com `missao/config/lab.yaml`. O que roda onde, as opções e os riscos ainda abertos estão em [Rodada no laboratório](../laboratorio/rodada-no-laboratorio.md); a rede e as docas, em [Rede e docas da frota](../laboratorio/rede-e-docas-da-frota.md).

Os comandos rodam na raiz de Isac, no PC do laboratório. Os exemplos usam o `robot2` (`192.168.68.60`); troque pelos robôs da rodada (`robot1 robot2 robot3` na rodada completa). Os IPs e o `horizonte` da câmera de cada robô estão em `scripts/robos.sh`.

## 1. Antes de começar

- Robôs **acoplados**, com bateria, e o relógio igual ao do PC (o `implantar_visao.sh` mostra os dois).
- Só o servidor dos robôs da rodada: o `lab.sh` com a lista de robôs não toca os outros, que podem estar com colegas.
- Até existir o mapa novo, **alguém fica ao lado de cada robô que anda**, pronto para levantá-lo: o laboratório mudou desde o `lab_final_editado` e houve colisões em 10/12.

## 2. Subir o sistema

1. Container do laboratório, em segundo plano:

   ```bash
   ISAC_DESTACADO=1 ./scripts/lab.sh robot2
   ```

2. Localização e Nav2 no PC, um processo por robô. Deixe rodando; `Ctrl+C` encerra:

   ```bash
   docker exec -it -w /work isac-lab /ros_entrypoint.sh bash missao/subir_lab.sh robot2
   ```

3. LLM, em segundo plano (pule nos ensaios com `--sem-llm`):

   ```bash
   ISAC_DESTACADO=1 ./scripts/llm.sh
   curl -s 127.0.0.1:8080/health          # {"status":"ok"}
   ```

4. Visão em cada robô (pule nos ensaios com `--sem-visao`). Carrega o modelo na câmera e sobe o nó que avisa o coordenador. Com `fotos`, o robô grava uma foto de cada observação; com um robô só, é o registro do achado, porque ninguém confirma. Sem `cor`, vale a cor do pedido.

   ```bash
   ./scripts/implantar_visao.sh robot2 ep30
   ssh ubuntu@192.168.68.60 'cd ~/isac_visao && setsid nohup bash -c "source /etc/turtlebot4/setup.bash && export ROS_SUPER_CLIENT=True && exec python3 visao/no_camera.py --ros-args -r __ns:=/robot2 -p modelo:=\$HOME/isac_visao/ep30.json -p horizonte:=270 -p fotos:=\$HOME/isac_visao/fotos" > no_camera.log 2>&1 < /dev/null &'
   ```

5. Opcional, para acompanhar: uma janela com mapa, laser, costmaps, plano e a câmera com as caixas do YOLO.

   ```bash
   docker exec -d -w /work isac-lab /ros_entrypoint.sh python3 visao/ver_deteccoes.py robot2
   docker exec -d -w /work isac-lab /ros_entrypoint.sh rviz2 -d /work/sim/localizacao-camera-lab.rviz --ros-args -r __ns:=/robot2 -r /tf:=tf -r /tf_static:=tf_static
   ```

## 3. A rodada real

Com os três robôs, a visão e a LLM no ar. A rodada dá a pose inicial na doca (`preparar.sh`), sobe um vigia por robô, roda o coordenador e termina com os robôs acoplados.

```bash
./scripts/rodada.sh 'Encontre a garrafa vermelha, a bola de vôlei, o cubo mágico e o urso de pelúcia'
```

Durante a missão, ordens e perguntas ao coordenador: `./scripts/falar.sh 'onde está o robot2?'`. Sem o pedido na linha de comando, `./scripts/rodada.sh --aguardar` espera o pedido pelo `falar.sh`.

## 4. Ensaios

Cada ensaio só depois do anterior funcionar. Em cada falha, anote o comando, o robô e o primeiro sintoma. Os resultados de 10/12 estão na [seção 6 de Rede e docas da frota](../laboratorio/rede-e-docas-da-frota.md#6-nav2-no-pc-com-o-robot2-ensaio-de-10122026).

| Ensaio | Comando | Sobe antes | O que confere |
| --- | --- | --- | --- |
| 1. Um robô, só navegação (ensaio 1, 10/12) | `./scripts/rodada.sh 'encontre a bola' --robos robot2 --sem-visao --sem-llm --limite 300` | Passos 1 e 2 | Sai da doca, navega, volta e acopla. Objetos virtuais, "vistos" pela pose do AMCL |
| 2. Um robô com visão e LLM, numa parte do mapa (ensaio 2, 10/12: achou a bola) | `./scripts/rodada.sh 'Encontre a bola de vôlei' --config missao/config/lab-docas.yaml --robos robot2 --limite 300` | Passos 1 a 4 | Detecção real, posição no mapa e foto. Busca só em `sala_leste`, o lado das docas |
| 3. Três robôs, sem visão e sem LLM | `./scripts/rodada.sh 'encontre a bola' --sem-visao --sem-llm` | Passos 1 e 2 | Fila de saída, porta um por vez, fila das docas |
| 4. Três robôs com visão, sem LLM | `./scripts/rodada.sh 'Encontre a bola de vôlei e o urso de pelúcia' --sem-llm` | Passos 1, 2 e 4 | Observação, confirmação por outro robô e posição do objeto |
| 5. A rodada completa | Seção 3 | Passos 1 a 4 | Tudo |

**Busca numa parte do mapa.** O `lab-docas.yaml` é uma variante do `lab.yaml` com `areas_busca: [sala_leste]`. Para outra parte, crie uma variante igual, com os setores desejados:

```yaml
# missao/config/lab-<nome>.yaml
base: lab.yaml
areas_busca: [sala_leste, sala_oeste]
```

Os nomes dos setores estão em `missao/config/lab-pontos.yaml` e no mapa [`mapas/lab_final_editado-setores.png`](../../mapas/lab_final_editado-setores.png). Atenção: `sala_leste` vai até a bancada e inclui a metade sul da sala.

Outras opções: `--robos 'robot1 robot2'` (parte da frota; com um robô só, nenhum objeto é confirmado), `--limite 300` (prazo menor) e `--sem-visao`, `--sem-llm`. A lista completa está em [Rodada no laboratório](../laboratorio/rodada-no-laboratorio.md#opções-da-rodada).

## 5. Conferir o resultado

Cada rodada grava `logs/missao-<data>.jsonl` (eventos), `logs/missao-rodada-<data>.log` (saída do coordenador), `logs/vigia-<robô>-<data>.log` e `logs/lab-<robô>-nav2-*.log`.

```bash
# Onde o robô buscou, desenhado sobre os setores: logs/missao-<data>.png
docker run --rm --user "$(id -u):$(id -g)" -v "$PWD:/work" -w /work isac-tb4:humble \
  python3 missao/desenhar_setores.py missao/config/lab-docas.yaml --log logs/missao-<data>.jsonl
# Fotos das observações, gravadas no robô
scp 'ubuntu@192.168.68.60:isac_visao/fotos/*' logs/
```

Tempos reais (volta, acoplamento, porta) para ajustar o `lab.yaml`: [Rodada no laboratório](../laboratorio/rodada-no-laboratorio.md#depois-da-rodada-os-tempos-saem-do-registro).

## 6. Parar tudo

```bash
ssh ubuntu@192.168.68.60 'pkill -f visao/no_camera.py'
./scripts/implantar_visao.sh robot2 original     # câmera de volta ao driver de fábrica
docker stop isac-lab isac-llm
```

No fim, confira que cada robô está acoplado (`dock_status`). Em 10/12 o robot2 apareceu fora da doca depois da rodada.

## Problemas comuns

| Sintoma | Causa provável | O que fazer |
| --- | --- | --- |
| `ros2 topic list` mostra 0 tópicos | No modo super cliente do Discovery Server, ele desiste antes de a descoberta terminar | `ros2 topic list --no-daemon --spin-time 15`. Não reinicie o robô por isso |
| `Sem /robotN/dock_status: o PC não vê o robotN` | Robô desligado, fora do Wi-Fi ou o container sem o servidor dele | Ping no IP; `./scripts/lab.sh` com o robô na lista |
| Localização parada no `preparar.sh` | Resposta do AMCL perdida dentro do PC (erro 2 de 10/12) | O `preparar.sh` reativa sozinho; se persistir, veja `logs/lab-<robô>-nav2-*.log` |
| Robô bate ou não acha caminho | Mapa diferente do laboratório atual | Alguém ao lado; registrar e esperar o mapa novo (A1) |
| `sem posição no mapa` no log da visão | Localização ainda sem pose inicial | Normal antes do `preparar.sh`; some depois |
