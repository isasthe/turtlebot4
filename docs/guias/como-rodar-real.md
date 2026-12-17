# Como rodar no mundo real (robôs físicos)

Passo a passo da missão com os TurtleBot 4 do laboratório: os robôs saem das docas, buscam os objetos pedidos, confirmam cada achado com outro robô e voltam a acoplar. É a mesma missão da [simulação](como-rodar-simulacao.md), com `missao/config/lab.yaml`. O que roda onde, as opções e os riscos ainda abertos estão em [Rodada no laboratório](../laboratorio/rodada-no-laboratorio.md); a rede e as docas, em [Rede e docas da frota](../laboratorio/rede-e-docas-da-frota.md).

Os comandos rodam na raiz de equipe_t7, no PC do laboratório. Os exemplos usam o `robot2` (`192.168.68.60`); troque pelos robôs da rodada (`robot1 robot2 robot3` na rodada completa). Os IPs e o `horizonte` da câmera de cada robô estão em `scripts/robos.sh`.

## O dia no laboratório (17/12): painel e corredor

O jeito verificado com os três robôs (rodadas de 17/12, [registro](../registros/2026-12-17-tres-robos-corredor/README.md)). A ordem do dia, o que não fazer e a recuperação de um robô que cai estão no [procedimento do dia](../laboratorio/procedimento-do-dia.md).

```bash
./scripts/painel.sh robot1 robot2 robot3 --visao pc                                       # mapa inteiro (lab.yaml)
./scripts/painel.sh robot1 robot2 robot3 --visao pc --config missao/config/lab-corredor.yaml   # só junção e corredor
```

- **Mapa novo desde 17/12 (noite):** a sala mudou e o mapa foi refeito com o robot1, `mapas/lab_20261217_editado` (girado -16,4°, corredor no eixo x, parede virtual na ponta oeste; processo em [mapa do laboratório](../laboratorio/mapa-do-laboratorio.md)). Docas, porta, setores e lugares estão no referencial novo (`lab.yaml`). Setores: [`mapas/lab_20261217-setores.png`](../../mapas/lab_20261217-setores.png). Primeira busca nele: garrafa e urso confirmados por dois robôs, cubo visto com confiança baixa e não confirmado.

- Robôs **acoplados** antes; o painel abre em http://127.0.0.1:8090 e a rodada sobe sozinha quando o ambiente fica pronto. O pedido vai pelo chat, ex.: `Encontre o cubo, a garrafa e o urso de pelúcia`.
- **Nova rodada** (botão) sobe outra rodada esperando o pedido, com os robôs nas docas.
- **Parar** (botão) encerra a rodada, como o Ctrl+C: coordenador, vigias e visão saem e os robôs param onde estão. Peça antes "voltem para as docas" no chat se quiser que voltem. "parem todos" digitado no chat é ordem por robô e o prazo a desfaz.
- **Desligar** (botão) encerra também o Nav2, o painel e o container `isac-lab`; a LLM e a câmera no robô ficam (`./scripts/painel.sh --descer` desce tudo pelo terminal).
- **Sem `ISAC_DESCOBERTA=pc`:** o manual oficial desaconselha servidor de descoberta no PC, e em 17/12 a base do robot3 viu 3 publicadores em `_internal/wheels_command` nesse modo ([spec](../../specs/robos-caindo-na-subida/SPEC.md)).
- **Não abra `ros2` à mão com a rodada no ar** (procedimento do dia): o container é cliente comum do Discovery Server, e o `ros2 topic echo` precisa do tipo na linha de comando.

## Um terminal, quatro comandos (desde 14/12)

O mesmo fluxo da simulação, num terminal só, sem `ssh` à mão ([ADR-003](../decisoes/ADR-003-ambiente-antes-e-quatro-comandos.md)):

```bash
./scripts/subir.sh --lab robot1 robot2 robot3 --visao pc   # prepara tudo; ✅/❌ por passo e robô, com a duração
./scripts/rodada.sh 'Encontre o urso de pelúcia, a garrafa, a bola de vôlei e o cubo mágico' --visao pc
./scripts/falar.sh 'quanto tempo falta?'                   # durante a rodada (seção abaixo)
./scripts/descer.sh --rodada                               # para a rodada; robôs param onde estão
```

- **`subir.sh --lab`** (opções em `scripts/ambiente_lab.sh`) sobe o container `isac-lab`, a LLM e o Nav2 de **um robô por vez** (desde 17/12: três em paralelo estouravam o `bond` de 4 s do lifecycle). Espera o `active` de cada um, até 120 s; com `--visao robo`, implanta a visão. Depois confere os robôs. **Rodar de novo só refaz o que está ❌.** Robô religado: rode o mesmo comando, que reinicia só o Nav2 dele. Sai com 0 só se tudo deu ✅; os passos vão a `logs/ambiente-*.jsonl`. **Quanto levou cada passo** (desde 15/12): `python3 scripts/tempos_subida.py` (a subida mais nova) ou `--ultimas 3`, com o total contra a meta de 60 s e os três passos mais lentos.
- **`--visao pc`** roda o YOLO no PC e não implanta nada nos robôs ([ADR-001](../decisoes/ADR-001-visao-no-pc.md)). Sem a opção vale `robo`, o caminho antigo; desde 16/12 as rodadas usam `pc`.
- **`rodada.sh`** roda destacada: o terminal só mostra o log (`logs/rodada-*.out`), e **Ctrl+C não para a rodada**. Para voltar a ver: `./scripts/rodada.sh --acompanhar`. A pose inicial é dada a todos os robôs ao mesmo tempo.
- **Parar:** peça "voltem para as docas" pelo `falar.sh` e, se precisar, `./scripts/descer.sh --rodada` (em ~10 s; o mesmo que o botão Parar do painel). `./scripts/descer.sh --lab` encerra também o Nav2 e o painel; `--tudo` encerra também a LLM e a simulação.

**Com o painel:** `./scripts/painel.sh robot1 robot2 robot3 --visao pc` faz o mesmo `subir.sh --lab` e abre o [painel](painel.md); o pedido vai pelo chat. `./scripts/painel.sh --descer` encerra tudo. Desde 15/12, se um passo der ❌, rode de novo o `subir.sh --lab` no terminal **sem fechar o painel**: a página passa a mostrar a nova subida e, se a missão não começou, sobe a rodada com os robôs aprovados.

| Opção (`subir.sh --lab` e `painel.sh`) | Para quê |
| --- | --- |
| `--visao pc` / `--visao robo` | Onde roda a visão (padrão `robo` até a medida M1) |
| `--sem-llm`, `--sem-visao` | Pula a LLM ou a visão (e as tira da conferência) |
| `--visao-pronta` | Com `--visao robo`: não recarrega o modelo na câmera |
| `--modelo final` | Outro modelo da OAK-D (padrão `ep30`) |
| `--config missao/config/lab-corredor.yaml` | Outra config (mapa, pontos, tempo). Padrão: `lab.yaml` |
| `ISAC_DESCOBERTA=pc` antes do comando (variável) | **Abandonado (17/12).** Servidor de descoberta no PC; o manual oficial desaconselha e a base do robot3 recebeu comando de 3 publicadores nesse modo. Não use |

Antes: robôs ligados e **acoplados**, IPs de `scripts/robos.sh` conferidos (vêm de DHCP), objetos no chão. Um robô além dos três precisa de doca medida (`scripts/pose_atual.py`) em `docas_extras` do `lab.yaml`.

## Passo a passo manual (antes de 14/12; serve para depurar um passo)

Com `--visao robo` (visão na câmera). Com `--visao pc`, o passo 4 não existe.

| Ordem | Terminal | Comando |
| --- | --- | --- |
| 1 | A | `ISAC_DESTACADO=1 ./scripts/lab.sh robot1 robot2` |
| 2 | B | `docker exec -it -w /work isac-lab /ros_entrypoint.sh bash missao/subir_lab.sh robot1 robot2` (deixe aberto; espere os dois Nav2 ativos) |
| 3 | A | `ISAC_DESTACADO=1 ./scripts/llm.sh` e depois `curl -s 127.0.0.1:8080/health` (`{"status":"ok"}`) |
| 4 | A | `./scripts/implantar_visao.sh robot1 ep30`; o `subir.sh --lab --visao robo` sobe o `no_camera.py` sem `ssh` à mão |
| 5 | A | `./scripts/rodada.sh 'Encontre o urso de pelúcia, a garrafa transparente, a bola de vôlei e o cubo mágico' --config missao/config/lab-sala.yaml --robos 'robot1 robot2'` |
| 6 | C | `./scripts/falar.sh '…'`, durante a rodada (ver abaixo) |

**Com `--visao robo`, antes de cada rodada rode de novo o `subir.sh --lab`** (ou o passo 4), mesmo que a câmera já esteja carregada: em 10/12 a câmera caiu em todo acoplamento (`Segmentation fault` no `~/isac_visao/container.log`; provável `power_saver: True` do TurtleBot 4, que desliga a câmera na doca). O `rodada.sh` recusa começar se a câmera de um robô não entrega quadros.

**Filtros da visão.** O filtro de borda (`-p borda:=3`) fica desligado: em 11/12 ele teria descartado um urso cortado ao meio detectado certo. O que vale é o limite de largura do cubo (`-p largura_cubo:=0.10`, ligado), que descarta o piso tátil amarelo e vermelho do corredor, que o modelo chama de cubo. O cubo só é detectado até ~2 m. Detalhes no [registro de 10/12](../registros/2026-12-10-rodadas-reais/README.md).

O `lab-sala.yaml` busca em `sala_leste` e `sala_oeste` (sem corredor); o `lab-corredor.yaml`, só em `juncao` e no corredor (para pular pontos, use `ensaio.pontos_fora`, como no `ensaio-1-5.yaml`; numeração do [`lab_final_editado-setores.png`](../../mapas/lab_final_editado-setores.png), que começa em 0).

### Falar com o sistema durante a rodada (`falar.sh`)

O `falar.sh` manda uma frase em português ao coordenador (`/missao/comando`) e mostra a resposta (`/missao/resposta`). Ele usa o container `isac-lab`, o mesmo da rodada, então só funciona com a rodada rodando; sem ela, avisa `Coordenador fora do ar` depois de 30 s. Rode-o **em outro terminal** (C), no host, na raiz de equipe_t7:

```bash
./scripts/falar.sh 'quanto tempo falta?'          # estado, respondido pelo código
./scripts/falar.sh 'onde está o robot2?'
./scripts/falar.sh 'robot2, vá até a sala leste'   # ordem de movimento; os lugares estão em missao/config/lab-lugares.yaml
./scripts/falar.sh 'robot2, cancele a ordem'
./scripts/falar.sh 'robot1, pare'                  # ou 'parem todos'
./scripts/falar.sh 'voltem para as docas'
./scripts/falar.sh 'esqueça o urso'                # tira o urso da busca, sem parar ninguém
./scripts/falar.sh 'parem de procurar o urso'      # o mesmo; 'parem todos' é que para os robôs
./scripts/falar.sh 'encontre só a garrafa'         # os outros objetos não concluídos saem
```

Cada chamada espera até 90 s pela resposta. Como a frase é entendida (desde 15/12, [registro](../registros/2026-12-15-comandos-fim-a-fim/README.md)):

1. **Regras do código** (`missao/ordem.py`), na hora: ordens de movimento e de parada, volta às docas, remoção de objeto, objeto fora do catálogo ("busque o cachorrinho" é recusado citando o catálogo) e perguntas de estado.
2. **Classificador da LLM** (`llm.classificar_comando`, até ~3 s no notebook), para a frase que as regras não reconhecem: "deixa o cubo pra lá", "robô 1, regresse à base", "vá para o lab". Ele só devolve uma intenção de uma lista fechada, e **o código confere antes de executar**: um lugar que a frase não cita vira recusa ("vá para o auditório" é recusado, e o robô não se mexe).
3. **Orquestrador da LLM**, para o que sobra (intenção `outro`).

Quando a LLM decide uma ordem, a resposta é montada pelo código com o que foi feito e o que não foi ("Não fiz: …" com o motivo). No [painel](painel.md), a resposta diz quem entendeu: "coordenador · código" ou "coordenador · LLM". Os lugares são os de `missao/config/lab-lugares.yaml`, pelo nome ou por um `apelidos` ("sala leste", "lab leste", "fim do corredor"). Com `--aguardar` no lugar do pedido, a rodada espera o primeiro pedido por `./scripts/falar.sh 'encontre …'`.

**Parar no meio:** `./scripts/descer.sh --rodada` cancela as metas, e os robôs param onde estão; os vigias também encerram, então ninguém volta sozinho para a doca. Desde 14/12, `Ctrl+C` no terminal da rodada só para de mostrar o log.

## 1. Antes de começar

- Robôs **acoplados**, com bateria, e o relógio igual ao do PC (o `implantar_visao.sh` mostra os dois).
- Só o servidor dos robôs da rodada: o `lab.sh` com a lista de robôs não toca os outros, que podem estar com colegas.
- Até existir o mapa novo, **alguém fica ao lado de cada robô que anda**, pronto para levantá-lo: o laboratório mudou desde o `lab_final_editado` e houve colisões em 10/12.

## 2. Subir o sistema

**Dois terminais bastam**, ambos na raiz de equipe_t7 no PC:
- **Terminal A:** os passos 1, 3, 4 e 5 voltam ao prompt na hora, porque deixam tudo em segundo plano. Depois, a rodada (seção 3), que ocupa o terminal até o fim.
- **Terminal B:** só o passo 2, que fica ocupado enquanto a localização e o Nav2 estiverem no ar.

**Quais robôs.** Liste sempre os robôs da rodada, separados por espaço: `robot2` num ensaio de um robô, `robot1 robot2 robot3` na rodada completa. Não existe "sem nada = todos": o `lab.sh` sem robô só mostra o uso e sai. Use **a mesma lista** nos passos 1 e 2 e no `--robos` da rodada.

1. **Terminal A.** Container do laboratório, em segundo plano, ligado só aos robôs listados:

   ```bash
   ISAC_DESTACADO=1 ./scripts/lab.sh robot2                  # um robô
   ISAC_DESTACADO=1 ./scripts/lab.sh robot1 robot2 robot3    # rodada completa
   ```

   Se o container já estiver aberto para outra lista de robôs, o script recusa: feche antes com `docker stop isac-lab`.

2. **Terminal B.** Localização e Nav2 de todos os robôs listados, num comando só. Por dentro, o script sobe um processo por robô (um a cada 10 s) e espera todos. Deixe o terminal assim; `Ctrl+C` encerra os de todos os robôs:

   ```bash
   docker exec -it -w /work isac-lab /ros_entrypoint.sh bash missao/subir_lab.sh robot2
   docker exec -it -w /work isac-lab /ros_entrypoint.sh bash missao/subir_lab.sh robot1 robot2 robot3
   ```

3. **Terminal A.** LLM, em segundo plano. **Pule este passo se o comando da rodada que você vai usar tiver `--sem-llm`** (ensaios 1, 3 e 4 da seção 4):

   ```bash
   ISAC_DESTACADO=1 ./scripts/llm.sh
   curl -s 127.0.0.1:8080/health          # {"status":"ok"}; na 1ª vez, espere o modelo baixar
   ```

4. **Terminal A.** Visão, **uma vez para cada robô** da rodada, um robô depois do outro no mesmo terminal. **Pule este passo se a rodada tiver `--sem-visao`** (ensaios 1 e 3). São dois comandos por robô:
   - o `implantar_visao.sh` copia o modelo e o código para o robô e carrega o modelo na câmera (menos de 1 min; volta ao prompt);
   - o `ssh` sobe, dentro do robô, o nó que junta cor e posição e avisa o coordenador. Ele fica rodando no robô em segundo plano e o `ssh` volta na hora.

   Com `fotos`, o robô grava uma foto de cada observação; com um robô só, é o registro do achado, porque ninguém confirma. Sem `cor`, vale a cor do pedido.

   ```bash
   ./scripts/implantar_visao.sh robot2 ep30
   ssh ubuntu@192.168.68.60 'cd ~/isac_visao && setsid nohup bash -c "source /etc/turtlebot4/setup.bash && export ROS_SUPER_CLIENT=True && exec python3 visao/no_camera.py --ros-args -r __ns:=/robot2 -p modelo:=\$HOME/isac_visao/ep30.json -p horizonte:=225 -p fotos:=\$HOME/isac_visao/fotos" > no_camera.log 2>&1 < /dev/null &'
   ```

   Para os outros robôs, troque três coisas no `ssh`: o IP, o `__ns` e o `horizonte`.

   | Robô | IP | `__ns` | `horizonte` |
   | --- | --- | --- | --- |
   | robot1 | `192.168.68.54` | `/robot1` | `313` (padrão; trena em 17/12 deu 316, dentro de 1 px da prévia) |
   | robot2 | `192.168.68.60` | `/robot2` | `225` (trena em 17/12; era 270 até a câmera inclinar) |
   | robot3 | `192.168.68.57` | `/robot3` | `313` (padrão; trena em 17/12 deu 316) |

   Os valores valem de `scripts/robos.sh` (`ips`, `horizontes`), que a rodada e a visão no PC leem; esta tabela é só referência. Como calibrar: [visão](../../visao/visao.md).

   Para conferir que o nó está vivo: `ssh ubuntu@<IP> 'pgrep -af visao/no_camera; tail -3 ~/isac_visao/no_camera.log'`. Antes do passo de pose inicial, o aviso `sem posição no mapa` é normal. Com um objeto na frente da câmera, o log mostra uma linha por objeto com o destino da detecção (`candidata`, `além do alcance`, `cor não confere`, `OBSERVAÇÃO publicada`…).

5. **Terminal A, opcional.** Uma janela com mapa, laser, costmaps, plano e a câmera com as caixas do YOLO, de um robô. Os dois comandos voltam ao prompt; a janela fica aberta:

   ```bash
   docker exec -d -w /work isac-lab /ros_entrypoint.sh python3 visao/ver_deteccoes.py robot2
   docker exec -d -w /work isac-lab /ros_entrypoint.sh rviz2 -d /work/sim/localizacao-camera-lab.rviz --ros-args -r __ns:=/robot2 -r /tf:=tf -r /tf_static:=tf_static
   ```

   O `localizacao-camera-lab.rviz` mostra a câmera do `robot2`. Para outro robô, troque `robot2` nos dois comandos e escolha o tópico `/missao/robotN/deteccoes_imagem` no painel **Deteccoes** do RViz. **Um RViz por vez:** em 10/12, com dois abertos, um travou e o PC ficou lento.

### Antes de começar a rodada, confira (aprendido em 11/12)

1. Os robôs **acoplados**, e cada um com ping de ~3 ms (`ping -c3 <IP>`).
2. As câmeras entregam quadros: `docker exec -w /work isac-lab /ros_entrypoint.sh bash -c 'ros2 topic hz /robotN/oakd/nn/detections --spin-time 10'` dá ~10 Hz nos três.
3. Um `no_camera.py` por robô (`pgrep` com 2 linhas) e `/robotN/visao/deteccoes` a ~8 a 10 Hz.
4. Nenhum `ver_deteccoes.py` nem RViz abertos junto com o painel.
5. Quem implantou a visão **depois do último acoplamento ou do último reinício** do robô (veja as linhas do Problemas comuns).
6. **Logo antes de largar**, `./scripts/conferir_robos.sh robot1 robot2 robot3` (~1 min, só leitura): odom e `dock_status` chegando ao PC, TF do corpo e um `no_camera.py` com o log andando. Rode só com os robôs da linha `Prontos:`. A base que para de entregar dados (B6) e o TF ausente apareceram em 11/12 no meio das rodadas, não no boot.
7. **Religou um robô? Reinicie o Nav2 dele no PC** antes da rodada. Com o Nav2 velho, o robot2 recebia "chegou" em 40 ms, longe do ponto (11/12 17:19). O coordenador agora não consome o ponto e, na 2ª série, tira o robô da rodada com o aviso `Nav2 dá chegada falsa`.

## 3. A rodada real

Com os três robôs, a visão e a LLM no ar. No **terminal A**. A rodada dá a pose inicial na doca (`preparar.sh`), sobe um vigia por robô, roda o coordenador e termina com os robôs acoplados.

```bash
./scripts/rodada.sh 'Encontre a garrafa vermelha, a bola de vôlei, o cubo mágico e o urso de pelúcia'
```

Durante a missão, ordens e perguntas ao coordenador: `./scripts/falar.sh 'onde está o robot2?'`. Sem o pedido na linha de comando, `./scripts/rodada.sh --aguardar` espera o pedido pelo `falar.sh`.

## 4. Ensaios

Cada ensaio só depois do anterior funcionar. Em cada falha, anote o comando, o robô e o primeiro sintoma. Os resultados de 10/12 estão na [seção 6 de Rede e docas da frota](../laboratorio/rede-e-docas-da-frota.md#6-nav2-no-pc-com-o-robot2-ensaio-de-10122026).

| Ensaio | Comando | Sobe antes | O que confere |
| --- | --- | --- | --- |
| 0. Visão no PC (ADR-001, ainda sem teste com robô) | `./scripts/rodada.sh 'encontre o urso' --robos robot1 --visao pc` | Passos 1 e 2, sem implantar a visão | `logs/visao-pc-<data>.log` diz o 1º quadro de cada robô (na doca a câmera fica desligada) e cada observação |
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

Cada rodada grava `logs/missao-<data>.jsonl` (eventos), `logs/missao-rodada-<data>.log` (saída do coordenador), `logs/vigia-<robô>-<data>.log`, `logs/lab-<robô>-nav2-*.log` e, no laboratório, `logs/visao-<robô>-<data>.log` (o `no_camera.log` de cada robô, trazido no fim pelo `rodada.sh`).

**Por que um objeto não foi achado:** `grep -E 'urso|OBSERVAÇÃO' logs/visao-robot1-<data>.log`. Cada linha diz classe, confiança, caixa, distância, posição no mapa e o destino: `confiança abaixo de …`, `sem posição no chão`, `além do alcance`, `cor não confere`, `na borda`, `candidata` (falta completar 3 quadros seguidos) ou `OBSERVAÇÃO publicada`. Nenhuma linha do objeto: a câmera não o detectou.

```bash
# Onde o robô buscou, desenhado sobre os setores: logs/missao-<data>.png
docker run --rm --user "$(id -u):$(id -g)" -v "$PWD:/work" -w /work isac-tb4:humble \
  python3 missao/desenhar_setores.py missao/config/lab-docas.yaml --log logs/missao-<data>.jsonl
# Fotos das observações, gravadas no robô (um par de comandos por robô), numa pasta por rodada
mkdir -p logs/fotos-<data>
scp 'ubuntu@192.168.68.60:isac_visao/fotos/*' logs/fotos-<data>/
ssh ubuntu@192.168.68.60 'rm -f ~/isac_visao/fotos/*'    # limpa no robô, para não misturar com a próxima rodada
```

**Fotos.** Há um jeito só: o `no_camera.py` com `-p fotos:=...` (passo 4) grava `<objeto>-<HHMMSS>.jpg` toda vez que avisa o coordenador, com a caixa do YOLO, o nome, a confiança e a posição no mapa; no máximo uma por objeto a cada 5 s. O horário é o do robô, em UTC (3 h à frente do laboratório). O evento do mesmo objeto no `logs/missao-<data>.jsonl` vem logo depois da foto. Objeto visto em menos de 3 quadros seguidos, a mais de 2,5 m ou sem posição no mapa não gera aviso nem foto.

Tempos reais (volta, acoplamento, porta) para ajustar o `lab.yaml`: [Rodada no laboratório](../laboratorio/rodada-no-laboratorio.md#depois-da-rodada-os-tempos-saem-do-registro).

## 6. Parar tudo

```bash
ssh ubuntu@192.168.68.60 "pkill -f '[v]isao/no_camera.py'"   # derruba o nó de visão (um por robô, com o IP de cada um)
./scripts/implantar_visao.sh robot2 original            # câmera de volta ao driver de fábrica (um por robô)
docker stop isac-lab isac-llm                           # fecha o container (encerra também o passo 2) e a LLM
```

No fim, confira que cada robô está acoplado (`dock_status`). Em 10/12 o robot2 apareceu fora da doca depois da rodada.

## Problemas comuns

| Sintoma | Causa provável | O que fazer |
| --- | --- | --- |
| `ros2 topic list` mostra 0 tópicos | No modo super cliente do Discovery Server, ele desiste antes de a descoberta terminar | `ros2 topic list --no-daemon --spin-time 15`. Não reinicie o robô por isso |
| `Sem /robotN/dock_status: o PC não vê o robotN` | Robô desligado, fora do Wi-Fi ou o container sem o servidor dele | Ping no IP; `./scripts/lab.sh` com o robô na lista |
| Localização parada no `preparar.sh` | Resposta do AMCL perdida dentro do PC (erro 2 de 10/12) | O `preparar.sh` reativa sozinho; se persistir, veja `logs/lab-<robô>-nav2-*.log` |
| Robô bate ou não acha caminho | Mapa diferente do laboratório atual | Alguém ao lado; registrar e esperar o mapa novo (A1) |
| `implantar_visao.sh` trava no `scp` ou diz `Unable to find container node` | Rede carregada (os Nav2 dos 3 robôs; ping do robô de 100 ms a 2 s) e descoberta lenta | Mate o processo (`kill`, só o seu), espere o ping voltar a ~3 ms e rode de novo, **um robô por vez, sem `| grep`** (esconde o erro). O `carregar_modelo.sh` já espera o USB (`sleep 5`) e o container novo (`sleep 8`), e limita a 20 s a chamada de serviço da câmera (`timeout 20`). Se insistir, faça a visão antes do Nav2 |
| Câmera sem quadros logo depois do `implantar_visao.sh` | Depois de **reiniciar** um robô, o `turtlebot4_node` manda um `stop_camera` uns 2 a 4 min depois de ligar (11/12), e isso derruba o nosso container (`Segmentation fault`) | Depois de reiniciar um robô, espere ~5 min antes de implantar, ou confira no robô `sudo journalctl -u turtlebot4 \| grep stop_camera`. Depois de **cada acoplamento** acontece de novo: reimplante |
| Ping do robô oscilando (80 ms a 2 s), Nav2 falha ao ativar `map_server` | Mesmo problema do B6; em 17/12 o robot1 estava no Wi-Fi de 2,4 GHz (96 ms) | Confira a banda: `nmcli -f GENERAL.CONNECTION,WIFI.FREQ dev show wlan0` no robô; em 2,4 GHz, passe a conexão para `802-11-wireless.band a` (o ping caiu para 5 ms). Senão, a ordem de recuperação do [procedimento do dia](../laboratorio/procedimento-do-dia.md) |
| Robô acopla na doca do vizinho | Docas a ~0,8 m; o Dock da Create 3 acopla na doca que vê (robot2 na doca do robot3, 2 vezes em 17/12; da própria aproximação acoplou certo) | O coordenador detecta (`doca_trocada`) e manda o dono à doca livre; antes da rodada seguinte, recoloque cada um na sua doca |
| Dois `no_camera.py` no mesmo robô (13 Hz em vez de ~10, `pgrep` com 4 linhas) | O `ssh … &` foi repetido, ou um `ssh` travou e eu subi outro | Um robô por comando, o comando **exato** do passo 4, `ssh -f`. Depois confira `pgrep -f '[v]isao/no_camera.py' \| wc -l` = 2 (o `bash` e o `python`) em cada robô. Se houver mais, `pkill -f '[v]isao/no_camera.py'` e suba um só |
| `retomar_nav2.py … navegacao` dá `Sem resposta de …/planner_server/…`; o log do Nav2 repete `Invalid frame ID "map"` | A navegação só ativa depois que o AMCL tem **pose inicial** (sem ela não existe o frame `map`). Em 11/12 ativei a navegação antes da pose e perdi 15 min | Não chame o `retomar_nav2.py navegacao` à mão. Rode `ISAC_ROBOS='robot1 robot2' bash missao/preparar.sh <config>` no container (pose inicial e depois navegação) ou deixe a rodada fazer isso |
| O PC não vê o `dock_status` de um robô (`ros2 topic list` mostra ~34 tópicos dele, contra ~80 do robô bom, e só o `odom` da base) | A base (Create 3) do robô saiu do Discovery Server; reiniciar o robô na mão não bastou no robot2 (11/12) | **Antes de reiniciar, olhe `logs/b6-<data>-<robô>/`**: a conferência já salvou lá `robo.txt` e `create3.txt` (16/12). Ordem do [procedimento do dia](../laboratorio/procedimento-do-dia.md): 1º `sudo systemctl restart discovery.service` no robô (resolveu robot2 e robot3 em 17/12); 2º, dentro do robô, `curl -s -X POST http://192.168.186.2/api/restart-app` e esperar ~45 s; 3º reiniciar a base na mão. Confira com `ros2 topic list … \| grep -E '/robotN/(dock_status\|battery_state)'` |
| O log do `no_camera.py` só tem `sem TF da câmera` / `sem posição no chão` e nenhuma distância | O robô perdeu o TF fixo do corpo (`base_link`, quadros da OAK-D): `/robotN/tf_static` sem o `robot_state_publisher` (11/12: robot3 logo depois de ligar; robot1 depois de 4 h). Um `no_camera.py` já rodando guarda o TF; um novo não o recebe | Confira: no robô, `ros2 run tf2_ros tf2_echo base_link oakd_rgb_camera_optical_frame --ros-args -r tf:=/robotN/tf -r tf_static:=/robotN/tf_static` deve dar `Translation: [-0.060, 0.000, 0.244]`. Se não der: `sudo systemctl restart turtlebot4` no robô (não move), depois reimplante a visão e suba o `no_camera.py` |
| `ssh ubuntu@<IP>` pede senha (robot3 em 11/12) | A chave deste PC não estava no robô | `ssh-copy-id ubuntu@<IP>`, uma vez |
| `ros2 action send_goal … --no-daemon` dá `unrecognized arguments` | Só `topic`, `node` e `service` aceitam `--no-daemon` | Tire a opção. E o `ros2` só existe dentro do container: `docker exec -w /work isac-lab /ros_entrypoint.sh ros2 …` |
| `sem posição no mapa` no log da visão | Localização ainda sem pose inicial | Normal antes do `preparar.sh`; some depois |
| `Câmera do robotN sem quadros` no início da rodada | A câmera caiu (em 10/12, em todo acoplamento) ou o `implantar_visao.sh` travou | `./scripts/implantar_visao.sh robotN ep30` e o `ssh … no_camera.py` de novo |
| `desacoplar_sem_resposta` ou `acoplar_sem_resposta` no registro | A resposta da ação Undock/Dock da Create 3 se perdeu no Wi-Fi (4 vezes em 10/12) | Nada: o coordenador segue pelo `dock_status`. Com `por: prazo`, nem o `dock_status` chegou: confira a rede do robô |

## Explicação do porquê

O que cada peça dos comandos faz e por que está ali.

| Peça | O que faz | Por quê |
| --- | --- | --- |
| `ISAC_DESTACADO=1` | Variável de ambiente lida pelos scripts `lab.sh` e `llm.sh`. Com ela, o container sobe em segundo plano (`docker run -d`) e o comando volta ao prompt; sem ela, o script abre um terminal dentro do container (`lab.sh`) ou mostra o log da LLM (`llm.sh`) e prende o terminal | Para subir tudo de um terminal só. No `lab.sh`, o container destacado roda `sleep infinity`: sem um processo vivo, o container fecharia na hora |
| `./scripts/lab.sh robot2` | Abre o container `isac-lab` (imagem `isac-tb4:humble`, rede do PC) com `ROS_DISCOVERY_SERVER` apontando só para os robôs listados. Os processos rodam com `ROS_SUPER_CLIENT=False`; o terminal interativo (`./scripts/lab.sh` sem `ISAC_DESTACADO`) abre com `True` | Cada TurtleBot 4 tem o seu Discovery Server (Fast DDS). Listando só os robôs da rodada, o PC não enxerga nem atrapalha os outros, que podem estar com colegas. Rodar de novo com a mesma lista abre mais um terminal no mesmo container |
| `docker exec -it -w /work isac-lab /ros_entrypoint.sh bash …` | Roda um comando dentro do container já aberto: `-it` liga o terminal (para o `Ctrl+C` funcionar), `-w /work` entra na pasta do repositório (montada no container), `/ros_entrypoint.sh` carrega o ROS 2 antes | Sem o `ros_entrypoint.sh`, o comando `ros2` não existe no shell |
| `docker exec -d …` | Igual, mas em segundo plano (`-d`, destacado) | Para o RViz e o `ver_deteccoes.py` não prenderem o terminal |
| `missao/subir_lab.sh` | Sobe no PC a localização (AMCL, `map_server`) e o Nav2 de cada robô, com o mapa do `lab.yaml`, pelos launches oficiais do TurtleBot 4 (`missao/nav2_lab.launch.py`) | A Raspberry não aguenta o Nav2 (carga 21 em 10/12). O launch isola o `/parameter_events` dos nós do PC, que saturava o Wi-Fi. Os launches do Nav2 rodam com `ROS_SUPER_CLIENT=False` (cliente comum do Discovery Server), como no `configure_discovery.sh` oficial (17/12) |
| `./scripts/llm.sh` | Sobe o `llama-server` (container `isac-llm`) com o Qwen3.5-4B na GPU (só se existir `/dev/dri/renderD*`; senão, na CPU; `ISAC_LLM_GPU=0` força a CPU), em `127.0.0.1:8080` | É a LLM central que interpreta o pedido e orquestra os robôs. `curl …/health` responde `ok` quando o modelo terminou de carregar |
| `./scripts/implantar_visao.sh robot2 ep30` | Copia para o robô o modelo `ep30` (YOLO11n treinado com o cubo) e o código da visão, e recarrega o driver da câmera com esse modelo. Com `original`, volta ao driver de fábrica | A detecção roda no chip da própria câmera OAK-D, sem mandar imagem pelo Wi-Fi |
| `ssh … setsid nohup bash -c "…" … &` | Sobe o `no_camera.py` dentro do robô e solta do `ssh`: `setsid` e `nohup` impedem que ele morra quando o `ssh` fecha, `&` põe em segundo plano, `> no_camera.log 2>&1` guarda a saída no robô, `< /dev/null` solta a entrada | O nó precisa continuar no robô durante a rodada inteira, sem um terminal aberto |
| `source /etc/turtlebot4/setup.bash` e `ROS_SUPER_CLIENT=True` (dentro do `ssh`) | Carrega o ROS 2 e a rede do robô; o super cliente enxerga todos os tópicos do Discovery Server | Sem isso, o nó não acha a câmera nem o mapa |
| `-r __ns:=/robot2` | Põe o nó no namespace do robô | Os tópicos da câmera e do TF de cada robô ficam em `/robotN/...` |
| `-p modelo:=…ep30.json` | Arquivo com os nomes das classes do modelo carregado na câmera | O nó traduz o número da classe para o nome do objeto |
| `-p horizonte:=225` | Linha do horizonte da câmera daquele robô, em pixels | Usada para projetar a caixa no chão e achar a distância; cada câmera tem uma inclinação |
| `-p fotos:=…` | Pasta onde o robô grava uma foto de cada observação publicada | Registro do achado quando não há outro robô para confirmar |
| `./scripts/rodada.sh '<pedido>'` | Do PC, escolhe o container aberto (`isac-lab`) e roda nele `missao/rodada.sh`: pose inicial na doca, um vigia por robô, o coordenador e o fim | Um comando para a rodada inteira |
| `--robos robot2` | Rodada com parte da frota | Tem de bater com a lista do `lab.sh` |
| `--config missao/config/lab-docas.yaml` | Outro YAML da missão; o `lab-docas.yaml` herda o `lab.yaml` e limita a busca a `sala_leste` (`areas_busca`) | Buscar numa parte do mapa |
| `--sem-visao` | Objetos virtuais sorteados no mapa, "vistos" pela posição do robô | Testar navegação e docas sem a câmera |
| `--sem-llm` | Só as regras do código decidem | Testar sem a LLM, ou separar um problema dela |
| `--limite 300` | Prazo da missão em segundos (o padrão é 600) | Ensaios curtos |
| `docker stop isac-lab isac-llm` | Fecha os dois containers | Encerra a localização, o Nav2 e a LLM de uma vez |
