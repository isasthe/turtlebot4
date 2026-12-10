# Como rodar a missão completa

Passo a passo para rodar uma rodada na simulação: três robôs saem das docas, buscam os objetos pedidos, confirmam cada achado com outro robô e voltam a acoplar. Como o sistema decide (regras, docas coladas, vigia, orquestração) está em [Missão completa](../sistema/missao-completa.md). A rodada no tempo, etapa por etapa, está em [Vida de uma rodada](../sistema/vida-de-uma-rodada.md).

Todos os comandos rodam na raiz de Isac. A simulação e a LLM ficam em segundo plano, numa rede Docker própria (`isac`), sem depender do Wi-Fi do notebook.

## 1. Uma vez (e sempre que `docker/Dockerfile` mudar)

```bash
./scripts/build.sh          # reconstrói a imagem isac-tb4:humble (PyTorch CPU + YOLOE, alguns minutos)
./scripts/check.sh          # confere a imagem
./scripts/baixar_visao.sh   # modelos do Gazebo Fuel e pesos do YOLOE, para .cache/
```

Para saber se a imagem está velha, compare a data de `docker images isac-tb4:humble` com `git log -1 --format=%ad -- docker/Dockerfile`. Na primeira subida, a LLM baixa o Qwen3.5-4B (cerca de 2,7 GB) para o volume `isac-llama-cache`.

## 2. Antes de subir: desempenho

Rode **na tomada**, com o perfil de energia em desempenho, e feche o que não precisa (VS Code, navegador):

```bash
powerprofilesctl set performance
powerprofilesctl get        # confira: o power-saver às vezes fica ligado mesmo na tomada
```

Por que importa, com números de 03/12:

| Condição | Simulação em relação ao tempo real |
| --- | --- |
| Na tomada, em desempenho | 75% a 96% |
| `power-saver` e memória cheia (11 de 12 GB, 1,5 GB em swap) | 33%, com o YOLOE a ~515 ms por imagem (contra ~150 ms) |
| Na bateria | Muito lenta: CPU a ~1,6 GHz de 4,8 GHz e swap |

Sem tomada, use `--sem-janela` (Gazebo sem janela; o RViz continua) ou `--sem-visao` (sem câmeras nem YOLOE). Em 03/12 a percepção ocupava ~3,7 núcleos, o Gazebo ~1,35 e cada vigia ~0,2. Daí o YOLOE a 1 quadro/s por robô e os vigias no relógio comum. Se a simulação ainda ficar abaixo de ~60%, as próximas alavancas são `percepcao.yoloe.threads` (hoje 2) e `imgsz` (hoje 640). Imagens menores reconheceram pior os objetos do Fuel.

## 3. A cada rodada

```bash
./scripts/subir.sh --lidar-hz 10 --create3-hz 10      # LLM + Gazebo + 3 robôs prontos, ~1 min
./scripts/rodada.sh 'Encontre o hidrante vermelho, a caixa de papelão marrom, o extintor vermelho e o cone de sinalização'
./scripts/estado.sh                                   # o que está no ar, velocidade da simulação, missão
./scripts/descer.sh                                   # encerra a simulação (--tudo encerra também a LLM)
```

**`subir.sh`** sobe o servidor da LLM se não estiver no ar (na GPU, quando houver uma; `ISAC_LLM_GPU=0` força a CPU), abre o Gazebo e o RViz e espera o AMCL e o controle de rodas dos três. Se um robô travar com `Aborting bringup`, o script ativa os nós que faltaram e confere de novo. As docas vêm de `robos:` em `missao/config/maze.yaml`: para ensaiar outro arranjo, mude só o YAML.

| Opção do `subir.sh` | Efeito |
| --- | --- |
| `--lidar-hz 10 --create3-hz 10` | Baixa a taxa do lidar (oficial 62 Hz; o RPLIDAR A1 real gira a 5,5–10 Hz) e dos 11 sensores de desnível e infravermelho de cada Create 3 (oficial 62 Hz), o maior custo da simulação. Sem elas, valem as taxas oficiais |
| `--sem-janela` | Gazebo só com o servidor |
| `--sem-visao` | Sem câmeras; a rodada precisa então de `rodada.sh --sem-visao` |
| `--camera-hz N` | Taxa das câmeras (oficial 30 Hz) |
| `--passo 0.006` | Passo da física (o maze usa 0,003) |
| `--sem-llm` | Não sobe o servidor da LLM |

**`rodada.sh`** prepara a frota (pose da doca no AMCL e Nav2 ativo), liga a percepção, sobe um vigia por robô e roda o coordenador. A rodada termina sozinha quando os três acoplam, com a linha `FIM valido=…`. A tela também vai para `logs/missao-rodada-<data>.log`.

| Opção do `rodada.sh` | Efeito |
| --- | --- |
| `--aguardar` (no lugar do pedido) | Espera o pedido por `./scripts/falar.sh '…'` |
| `--detector yoloe_hsv` | Padrão: classe pelo YOLOE e cor por HSV na máscara, sobre os objetos do Fuel (`maze.yaml`) |
| `--detector yoloe` | Só a classe, sem conferir a cor |
| `--detector hsv` | Só cor, sobre as primitivas (`maze-primitivas.yaml`) |
| `--sem-visao` | Percepção simulada, com a posição real dos alvos |
| `--semente N` · `--alvos-fixos` | Os alvos são sorteados a cada rodada (semente no log e em `logs/alvos-<data>.json`). `--semente` repete um sorteio; `--alvos-fixos` usa `simulacao.alvos` |
| `--estrategia proxima\|gulosa\|particao` · `--limite <s>` · `--sem-llm` | Opções do coordenador, depois do pedido |

## 4. O pedido e o catálogo

O pedido só pode trazer objetos do `catalogo` do YAML. O sistema escolhe ids do catálogo e procura a **cor da descrição do catálogo**, nunca a cor dita no pedido.

| Detector | Arquivo | Catálogo |
| --- | --- | --- |
| `yoloe_hsv` (padrão) ou `yoloe` | `maze.yaml` | hidrante (vermelho), caixa (papelão marrom), extintor (vermelho), cone (listrado, sem cor conferida) |
| `hsv` | `maze-primitivas.yaml` | garrafa amarela, caixa vermelha, mochila azul, cone laranja, bola verde, caneca branca |

O que acontece com um pedido fora do catálogo, no padrão. Exemplo: "busque a mochila vermelha, o cone de trânsito, a caixa verde e o cilindro vermelho".

- **Com a LLM:** a lista vem da LLM e passa pelo filtro `llm.apoiado`, que exige que a frase cite o id ou uma palavra de 4 ou mais letras da descrição. "vermelho" basta para aprovar `hidrante` e `extintor`. A missão pode sair com caixa, cone e um deles.
- **Sem a LLM** (servidor fora, mais de 30 s sem resposta ou lista vazia): a regra `alvos_por_palavras` dá `caixa, cone`, e o registro mostra `origem: regra: …`.
- **Nos dois casos:** a resposta é só `Missão iniciada. Alvos: …`. Nada avisa que a mochila e o cilindro ficaram de fora nem que "verde" foi ignorado. Confira a lista de alvos antes de seguir.

Enquanto a LLM interpreta o primeiro pedido, o coordenador fica parado (até 30 s). Os robôs ainda estão acoplados e os vigias não agem antes do início, então essa espera não tem efeito.

## 5. Durante a missão

```bash
./scripts/falar.sh 'quanto tempo falta?'              # estado respondido pelo código, sem LLM
./scripts/falar.sh 'robot1, onde você está?'
./scripts/falar.sh 'procure também a caneca'          # pedido novo, sem reiniciar
./scripts/falar.sh 'voltem para as docas'             # retorno de todos, sem LLM
```

Ordens de movimento e perguntas de estado não esperam a LLM. A lista completa de comandos e o que cada um faz estão em [Comandos do operador](../sistema/missao-completa.md#comandos-do-operador-durante-a-missão). O `falar.sh` espera a resposta por até 90 s. Sem ela, olhe o terminal da rodada.

No RViz, a camada **Missão** mostra:

- os pontos não visitados em azul e os visitados em cinza;
- o destino de cada robô em rosa;
- os objetos em amarelo (localizado), laranja (em confirmação) ou verde (concluído);
- a fase de cada robô e o tempo restante.

## 6. Fim da rodada

Os robôs voltam sozinhos com todos os objetos concluídos **ou pelo prazo** (religado em 09/12): cada robô só aceita uma tarefa se a ida, a volta, o acoplamento em fila e a `tempo.margem` cabem no tempo restante, e volta quando a volta encosta no prazo, mesmo no meio de uma ordem do operador. De 02/12 a 09/12 o prazo não mandava voltar.

Se o coordenador cair, os vigias assumem depois de duas checagens de 15 s sem `/missao/estado` (30 s) e acoplam os três. O `rodada.sh` espera por isso até 10 min (logs em `logs/vigia-<robô>-<data>.log`).

## 7. Conferir o resultado

```bash
f=$(ls -t logs/missao-*.jsonl | head -1)
grep -E '"evento": "(interpretacao|localizado|verificacao|concluido|reavaliacao|fim)"' "$f"
```

Cada linha do `.jsonl` é um evento com o tempo desde o início. O conjunto é o registro de observações, decisões e tempos pedido na entrega. O catálogo de eventos está em [Registro e supervisão](../sistema/registro-e-supervisao.md).

- **Imagem do RViz:** `docker exec isac-sim python3 /work/scripts/capturar_janela.py RViz /work/logs/rviz.png`. A captura do Gazebo sai com a cena 3D preta, porque o X11 não copia a área OpenGL. Para vídeo, use a gravação de tela do Ubuntu (tecla Print Screen).
- **Só as docas, sem a missão:** `docker exec -it isac-sim /ros_entrypoint.sh bash missao/testar_docas.sh missao/config/maze.yaml 3`. São ciclos de undock → aproximação → dock nos três, com tempos.

## 8. Sem simulador

Testes da lógica:

```bash
docker run --rm --user "$(id -u):$(id -g)" -e PYTHONDONTWRITEBYTECODE=1 -v "$PWD:/work" -w /work \
  isac-tb4:humble python3 -m pytest -q -p no:cacheprovider missao
```

Para comparar estratégias sem Gazebo (`avaliar.py`) e comparar modelos de LLM (`testar_llm.py`), veja as seções correspondentes de [Missão completa](../sistema/missao-completa.md#comparar-estratégias-e-parâmetros-sem-gazebo).

## 9. No laboratório (robôs físicos)

Os comandos abaixo são os do ensaio 2 de 10/12 (`robot2`, visão e LLM, busca só no lado das docas), que achou a bola e voltou à doca ([registro](../laboratorio/rede-e-docas-da-frota.md#6-nav2-no-pc-com-o-robot2-ensaio-de-10122026)). O passo a passo com os três robôs, a ordem dos ensaios e os riscos estão em [Rodada no laboratório](../laboratorio/rodada-no-laboratorio.md). Troque `robot2` pelos robôs da rodada: `robot1 robot2 robot3` na rodada completa.

**Antes:** robôs acoplados, com bateria e o relógio igual ao do PC (o `implantar_visao.sh` mostra os dois). Até existir o mapa novo, **alguém fica ao lado de cada robô que anda**, pronto para levantá-lo: o laboratório mudou desde o `lab_final_editado` e houve colisões em 10/12.

1. Container do laboratório, em segundo plano (só com o Discovery Server dos robôs listados; não toca os outros):

   ```bash
   ISAC_DESTACADO=1 ./scripts/lab.sh robot2
   ```

2. Localização e Nav2 no PC, um processo por robô (deixe rodando; `Ctrl+C` encerra):

   ```bash
   docker exec -it -w /work isac-lab /ros_entrypoint.sh bash missao/subir_lab.sh robot2
   ```

3. LLM, em segundo plano, e conferência:

   ```bash
   ISAC_DESTACADO=1 ./scripts/llm.sh
   curl -s 127.0.0.1:8080/health          # {"status":"ok"}
   ```

4. Visão em cada robô: carrega o modelo na câmera e sobe o nó que avisa o coordenador. Com `fotos`, o robô grava uma foto de cada observação (útil com um robô só, quando ninguém confirma o achado). Sem `cor`, vale a cor do pedido.

   ```bash
   ./scripts/implantar_visao.sh robot2 ep30
   ssh ubuntu@192.168.68.60 'cd ~/isac_visao && setsid nohup bash -c "source /etc/turtlebot4/setup.bash && export ROS_SUPER_CLIENT=True && exec python3 visao/no_camera.py --ros-args -r __ns:=/robot2 -p modelo:=\$HOME/isac_visao/ep30.json -p horizonte:=270 -p fotos:=\$HOME/isac_visao/fotos" > no_camera.log 2>&1 < /dev/null &'
   ```

   O `horizonte` de cada robô está em `scripts/robos.sh` e os IPs, em [Rede e docas da frota](../laboratorio/rede-e-docas-da-frota.md).

5. Opcional, para acompanhar: uma janela com mapa, laser, costmaps, plano e a câmera com as caixas do YOLO.

   ```bash
   docker exec -d -w /work isac-lab /ros_entrypoint.sh python3 visao/ver_deteccoes.py robot2
   docker exec -d -w /work isac-lab /ros_entrypoint.sh rviz2 -d /work/sim/localizacao-camera-lab.rviz --ros-args -r __ns:=/robot2 -r /tf:=tf -r /tf_static:=tf_static
   ```

6. A rodada. Ela dá a pose inicial na doca (`preparar.sh`), sobe um vigia por robô, roda o coordenador e termina com os robôs acoplados.

   ```bash
   # Rodada completa: três robôs, mapa inteiro (lab.yaml)
   ./scripts/rodada.sh 'Encontre a garrafa vermelha, a bola de vôlei, o cubo mágico e o urso de pelúcia'

   # Parte do mapa (lab-docas.yaml: só sala_leste, o lado das docas) e parte da frota
   ./scripts/rodada.sh 'Encontre a bola de vôlei' --config missao/config/lab-docas.yaml --robos robot2 --limite 300

   # Só navegação, docas e tempos: sem câmera e sem LLM
   ./scripts/rodada.sh 'encontre a bola' --robos robot2 --sem-visao --sem-llm --limite 300
   ```

   Para buscar em outra parte do mapa, crie uma variante com `base: lab.yaml` e a lista `areas_busca` com os setores desejados (os nomes estão em `missao/config/lab-pontos.yaml` e no mapa `mapas/lab_final_editado-setores.png`). Atenção: `sala_leste` vai até a bancada e inclui a metade sul da sala.

7. Conferir onde o robô buscou: desenha a rodada sobre os setores, em `logs/missao-<data>.png`. As fotos ficam no robô, em `~/isac_visao/fotos`.

   ```bash
   docker run --rm --user "$(id -u):$(id -g)" -v "$PWD:/work" -w /work isac-tb4:humble \
     python3 missao/desenhar_setores.py missao/config/lab-docas.yaml --log logs/missao-<data>.jsonl
   scp 'ubuntu@192.168.68.60:isac_visao/fotos/*' logs/
   ```

8. Parar tudo e devolver a câmera ao driver de fábrica:

   ```bash
   ssh ubuntu@192.168.68.60 'pkill -f visao/no_camera.py'
   ./scripts/implantar_visao.sh robot2 original
   docker stop isac-lab isac-llm
   ```

**Diagnóstico:** com o Discovery Server, `ros2 topic list` precisa de `--no-daemon --spin-time 15`; sem isso ele lista 0 tópicos e parece que a rede caiu. Os logs ficam em `logs/lab-<robô>-nav2-*.log`, `logs/missao-rodada-*.log` e `logs/vigia-<robô>-*.log`.

## Problemas comuns

| Sintoma | Causa provável | O que fazer |
| --- | --- | --- |
| `Nem simulação nem laboratório no ar.` | Nem o `isac-sim` nem o `isac-lab` estão rodando | `./scripts/subir.sh …` (simulação) ou `./scripts/lab.sh robot1 robot2 robot3` (laboratório) |
| `Coordenador fora do ar` no `falar.sh` | Nenhuma rodada ouvindo `/missao/comando` | `./scripts/rodada.sh --aguardar` ou com o pedido |
| Missão com menos objetos que o pedido | Objeto ou cor fora do catálogo do detector escolhido | Use os nomes da seção 4 ou o detector certo |
| `origem: regra: …` no evento `interpretacao` | A LLM não respondeu em 30 s ou está fora | `./scripts/estado.sh`; `curl -s 127.0.0.1:8080/v1/models` |
| Simulação abaixo de ~60% do tempo real | Bateria, `power-saver` ou memória cheia | Seção 2 |
| Rodada não termina | Robô em falha ou preso (o prazo manda os outros voltarem) | `./scripts/falar.sh 'voltem para as docas'`; veja o log do robô |

No laboratório, com robôs físicos, siga [Rodada no laboratório](../laboratorio/rodada-no-laboratorio.md): os mesmos `rodada.sh` e `falar.sh`, com o `lab.yaml`. Por enquanto os vigias rodam no PC, como na simulação; rodar cada um no seu robô é a pendência E8.
