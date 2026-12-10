# Ensaio 1.5: um robô acha dois objetos e volta sozinho

Criado em 10/12/2026. É um ensaio novo e independente: os ensaios 1 e 2 ([rodada no laboratório](../rodada-no-laboratorio.md#ordem-dos-ensaios) e [registro do robot2](../rede-e-docas-da-frota.md#6-nav2-no-pc-com-o-robot2-ensaio-de-10122026)) continuam como estão.

## O que se quer ver

Um robô (`robot1`), **com visão e com LLM**, busca só na sala leste (o lado das docas) e:

1. acha o **cubo mágico** e a **bola de vôlei**, que foram pedidos;
2. **não** trata como achado a **garrafa** e o **urso de pelúcia**, que também estão na sala mas não foram pedidos;
3. assim que acha os dois pedidos, **volta à doca e acopla sozinho**, sem esperar o prazo;
4. não vai aos pontos **3** e **5** da sala leste (há um objeto novo do laboratório ali);
5. se passar pelos 5 pontos sem achar os dois, **recomeça a volta** neles até achar ou o prazo mandar voltar;
6. tudo dentro de 300 s, com uma **foto de cada objeto** que a câmera reconhecer, pedido ou não.

Os quatro objetos ficam em posições surpresa, escolhidas pelo operador na hora.

## O que muda só neste ensaio

No desafio, um objeto só conta quando um robô o localiza e **outro** confirma. Com um robô só, ninguém confirma. Por isso, no ensaio 2, o robot2 achou a bola aos 83 s mas continuou até cobrir os pontos, e a LLM pediu 9 vezes uma confirmação impossível. O ensaio 1.5 muda quatro coisas, e só nele:

| Mudança | Onde está | Efeito |
|---|---|---|
| Achado sem confirmação | `ensaio.sem_confirmacao: true` → `Missao.observar` em `missao/logica.py` | O primeiro relato de um objeto pedido já o deixa `concluido` (evento com `sem_confirmacao: true`). Com todos concluídos, o ciclo manda o robô à doca (motivo `todos concluídos`), regra que já existia. |
| LLM sabe que o robô está sozinho | `SOZINHO` em `missao/orquestrador.py` | O texto é somado ao `SISTEMA` só quando `sem_confirmacao` está ligado: diz que há um robô só, que não há confirmação e que a volta à doca é automática. |
| Pontos 3 e 5 fora | `ensaio.pontos_fora: {sala_leste: [3, 5]}` → `Config.areas()` em `missao/config.py` | Os pontos saem da busca. |
| Nova volta nos pontos | `ensaio.repetir_pontos: true` → `Missao._nova_volta` em `missao/logica.py` | Com todos os pontos visitados e algum objeto pedido pendente, os pontos voltam à busca (evento `nova_volta`). Os desistidos (falharam duas vezes) ficam fora. Cada ponto só é dado se a ida e a volta à doca couberem no prazo, como sempre. |

**O desafio não muda.** A seção `ensaio` só existe em `missao/config/ensaio-1-5.yaml`. Sem ela (`lab.yaml`, `lab-docas.yaml` e os do simulador), `sem_confirmacao` é falso, nenhum ponto sai e a LLM recebe o mesmo texto de antes. Sem ela também não há nova volta: com tudo visitado, o robô para e espera (regra de 02/12). Os testes conferem isso (`test_ensaio_1_5_tira_os_pontos_3_e_5_e_o_desafio_fica_igual`, `test_sem_confirmacao_so_no_ensaio_de_um_robo`, `test_aviso_de_robo_sozinho_so_entra_no_ensaio`, `test_nova_volta_nos_pontos_so_no_ensaio_e_com_objeto_pendente`).

## Onde está cada coisa

```
missao/config/ensaio-1-5.yaml           configuração: base lab.yaml, só sala_leste, sem 3 e 5, sem confirmação
docs/laboratorio/ensaio-1-5/README.md   este roteiro
docs/laboratorio/ensaio-1-5/pontos-ensaio-1-5.png   mapa: pontos da busca em azul, fora da busca com X cinza
docs/registros/2026-12-10-ensaio-1-5/   resultado de cada rodada (criado depois da rodada, ver o fim)
```

O código do modo está nos arquivos da missão (`config.py`, `logica.py`, `orquestrador.py`), atrás da chave `ensaio`. `missao/desenhar_setores.py` ganhou `--saida` e o X cinza dos pontos fora da busca.

## Os pontos

![pontos do ensaio 1.5](pontos-ensaio-1-5.png)

Os números são os do mapa de setores (`mapas/lab_final_editado-setores.png`, ordem em `missao/config/lab-pontos.yaml`). No log da rodada (`ponto=N` do evento `busca`), a numeração conta só os pontos que ficaram:

| No mapa | No log |
|---|---|
| 0 | 0 |
| 1 | 1 |
| 2 | 2 |
| 3 | fora |
| 4 | 3 |
| 5 | fora |
| 6 | 4 |

**Se não achar os dois objetos:** depois de visitar os 5 pontos, o robô recomeça por eles (evento `nova_volta`), a partir do mais perto de onde está. Isso continua até achar os dois ou até o prazo: um ponto só é dado se a ida até ele e a volta à doca couberem no tempo que resta, e com o tempo acabando ele volta à doca (`precisa_voltar`, com a margem do `lab.yaml`). Passar a até 0,5 m de um ponto também o conta como visitado.

## Antes

- `robot1` acoplado, com bateria, e o relógio igual ao do PC (o `implantar_visao.sh` mostra os dois).
- `dock_status` chegando, conferido **dentro do robô**. Em 10/12, a Create 3 do robot1 e a do robot2 sumiram do ROS, e só voltaram depois de desligadas e ligadas (pendência B6).
- A pose inicial vem da doca do `lab.yaml`, pelo `preparar.sh` da rodada. Ninguém dá *2D Pose Estimate*. Em 10/12, ela estava ~15° torta no robot1 e o AMCL corrigiu andando (B6; o modo automático é a pendência A8).
- O laboratório está diferente do mapa: **alguém fica ao lado do robô**, pronto para levantá-lo.
- Objetos: cubo mágico, bola de vôlei, garrafa e urso de pelúcia na sala leste, longe dos pontos 3 e 5. Anote onde ficou cada um (uma foto basta), para comparar com a posição que o robô calcular.

## Comandos

Do diretório `physical_ai/isac`, no notebook. O IP do robot1 (`192.168.68.59` em 10/12) vem de DHCP: confira em `scripts/robos.sh`.

1. Container do laboratório, em segundo plano:

   ```bash
   ISAC_DESTACADO=1 ./scripts/lab.sh robot1
   ```

2. Localização e Nav2 no PC (deixe rodando):

   ```bash
   docker exec -it -w /work isac-lab /ros_entrypoint.sh bash missao/subir_lab.sh robot1
   ```

   Em 10/12, o gerente do Nav2 parou no meio da subida; o `preparar.sh` da rodada termina de ativar.

3. LLM, em segundo plano:

   ```bash
   ISAC_DESTACADO=1 ./scripts/llm.sh
   curl -s 127.0.0.1:8080/health          # {"status":"ok"}
   ```

4. Visão no robot1, com foto de cada observação (o horizonte 313 é o padrão, calibrado no robot1):

   ```bash
   ./scripts/implantar_visao.sh robot1 ep30
   ssh ubuntu@192.168.68.59 'cd ~/isac_visao && setsid nohup bash -c "source /etc/turtlebot4/setup.bash && export ROS_SUPER_CLIENT=True && exec python3 visao/no_camera.py --ros-args -r __ns:=/robot1 -p modelo:=\$HOME/isac_visao/ep30.json -p fotos:=\$HOME/isac_visao/fotos" > no_camera.log 2>&1 < /dev/null &'
   ```

5. Opcional, para acompanhar: o mapa com laser, costmaps e plano, e a câmera com as caixas do YOLO.

   ```bash
   docker exec -d -w /work isac-lab /ros_entrypoint.sh python3 visao/ver_deteccoes.py robot1
   docker exec -d -w /work isac-lab /ros_entrypoint.sh rviz2 -d /work/sim/localizacao-camera-lab.rviz --ros-args -r __ns:=/robot1 -r /tf:=tf -r /tf_static:=tf_static
   ```

6. A rodada:

   ```bash
   ./scripts/rodada.sh 'Encontre o cubo mágico e a bola de vôlei' --config missao/config/ensaio-1-5.yaml --robos robot1 --limite 300
   ```

7. Parar tudo e devolver a câmera ao driver de fábrica:

   ```bash
   ssh ubuntu@192.168.68.59 'pkill -f visao/no_camera.py'
   ./scripts/implantar_visao.sh robot1 original
   docker stop isac-lab isac-llm
   ```

## Fotos de cada objeto

Com `-p fotos:=...` (passo 4), o nó da visão no robô grava uma foto **toda vez que avisa o coordenador** de um objeto: o quadro da câmera, com a caixa do YOLO, o nome, a confiança e a posição calculada no mapa. Vale para os quatro objetos, pedidos ou não. A câmera não sabe o pedido, então a garrafa e o urso também saem em foto, e isso não muda a lógica: quem decide que eles não contam é o coordenador (evento `avistado` em vez de `concluido`).

- **Onde:** no robô, em `~/isac_visao/fotos/<objeto>-<HHMMSS>.jpg`, no horário do robô.
- **Quantas:** no máximo uma a cada 5 s por objeto, enquanto ele estiver à vista. A primeira de cada objeto é o momento em que foi reconhecido.
- **Como ligar a foto ao log:** o `concluido` (cubo, bola) ou o `avistado` (garrafa, urso) do log vem logo depois da foto do mesmo objeto.
- **O que pode não sair:** objeto reconhecido em menos de 3 quadros seguidos, a mais de 2,5 m ou sem posição no mapa não vira aviso nem foto.

## Como saber se passou

Tudo sai do registro da rodada (`logs/missao-<data>.jsonl`). Ninguém precisa cronometrar.

| Critério | Passou se |
|---|---|
| Pedido entendido | Os eventos `interpretacao` e `inicio` trazem `alvos` com `cubo` e `bola`, e só eles. |
| Pontos | Os eventos `busca` só trazem `ponto` de 0 a 4 (os pontos 0, 1, 2, 4 e 6 do mapa). Se houver `nova_volta`, os pontos se repetem depois dela. |
| Cubo e bola achados | Um evento `concluido` com `sem_confirmacao: true` para cada um, a posição perto da anotada e uma foto de cada. |
| Garrafa e urso ignorados | No máximo eventos `avistado` para eles, nunca `localizado` nem `concluido`. Se a câmera os viu, há foto deles. Não vistos também passa, mas não testa o critério. |
| Sem pedido de confirmação | Nenhuma ação `confirmar` da LLM e nenhuma recusa "a confirmação precisa de outro robô". |
| Volta automática | Logo depois do 2º `concluido`, um evento `fase` com `fase: retornando` e `motivo: todos concluídos`, e depois acoplado. |
| Prazo | Acoplado antes de 300 s, com `FIM valido=True`. |

## Depois da rodada: o registro

Crie `docs/registros/2026-12-10-ensaio-1-5/` (troque a data se for outro dia) com:

- `README.md`: comando, commit, robô, onde ficou cada objeto, a tabela de critérios preenchida e o primeiro sintoma de cada falha;
- o mapa da rodada e os tempos:

  ```bash
  docker run --rm --user "$(id -u):$(id -g)" -v "$PWD:/work" -w /work isac-tb4:humble \
    python3 missao/desenhar_setores.py missao/config/ensaio-1-5.yaml --log logs/missao-<data>.jsonl \
    --saida docs/registros/2026-12-10-ensaio-1-5/rodada.png
  echo "lab 0 logs/missao-<data>.jsonl" > /tmp/rodada.txt
  python3 docs/registros/2026-12-09-gazebo-lab/analisar.py /tmp/rodada.txt
  ```

- as fotos da visão, todas em `logs/fotos-ensaio-1-5/` (fora do git) e só a primeira de cada objeto no registro:

  ```bash
  mkdir -p logs/fotos-ensaio-1-5
  scp 'ubuntu@192.168.68.59:isac_visao/fotos/*' logs/fotos-ensaio-1-5/
  for o in cubo bola garrafa urso; do
    f=$(ls logs/fotos-ensaio-1-5/$o-*.jpg 2>/dev/null | sort | head -1)
    [[ -n $f ]] && cp "$f" docs/registros/2026-12-10-ensaio-1-5/
  done
  ```

  Antes da próxima rodada, apague as fotos antigas no robô (`ssh ubuntu@192.168.68.59 'rm -f ~/isac_visao/fotos/*'`), para não misturar rodadas.

Os logs completos ficam em `logs/`, fora do git.

## Conferido antes do laboratório (revisão e testes, sem robô)

Em 10/12, no container `isac-lab`, com `python3 -m pytest -q missao`: 170 testes passam. A falha de `test_percepcao.py::test_tf_atrasado_ancora_no_odom` (falta um módulo do ROS no container) já existia antes desta mudança. Um teste do ciclo (`test_ensaio_de_um_robo_volta_a_doca_quando_acha_os_dois_pedidos`) simula o ensaio com executores falsos: garrafa e urso viram só avistamentos, o cubo conclui, o robô segue buscando, a bola conclui e ele passa a `retornando` com motivo `todos concluídos`. Outro teste (`test_nova_volta_nos_pontos_so_no_ensaio_e_com_objeto_pendente`) confere a nova volta: só com a chave ligada, só com objeto pendente, sem os desistidos e sem passar do prazo. **Ainda não testado:** a LLM de verdade com o aviso `SOZINHO`, a nova volta com a LLM decidindo rotas, e a rodada no robô.
