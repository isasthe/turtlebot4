# Teste definitivo, 11/12/2026: três robôs, mapa inteiro, 600 s

Roteiro: [teste definitivo](../../laboratorio/teste-definitivo/README.md). Este arquivo registra o que aconteceu; os números entram depois da rodada.

## Ambiente

- **Commit:** o `HEAD` da `main` no início da rodada (ver `git log -1` abaixo).
- **PC:** container `isac-lab` com os três robôs (`lab.sh robot1 robot2 robot3`), LLM Qwen3.5-4B (`llm.sh`), Nav2 e AMCL no PC (`subir_lab.sh`).
- **Robôs:** robot1 `192.168.68.59` (`horizonte` 313), robot2 `.60` (270), robot3 `.57` (313). Os três acoplados.
- **Visão:** `implantar_visao.sh robotN ep30` e `no_camera.py` com `fotos`. Cada robô a ~10 Hz nos quadros da câmera antes de começar.
- **Objetos:** urso, garrafa transparente, bola de vôlei e cubo mágico, posições escolhidas pelo operador.

## Preparação: o que deu trabalho (cronologia)

| Hora (UTC) | O que aconteceu | Causa e o que se fez |
|---|---|---|
| 12:23 | Câmera do robot1 cai ao acoplar | `Stopping camera` + `Segmentation fault`: o `power_saver` para a câmera quando o robô acopla, e o nosso container não aguenta. Esperado, depois de cada acoplamento |
| 12:25 | Nav2 dos três sobe, `implantar_visao.sh` do robot1 trava no `scp` | A rede ficou carregada (ping do robot1 de 66 a 1200 ms) com os três Nav2 subindo e a cópia travou; ping igual ao problema do B6. Processo morto e retomado |
| 12:35 | robot1 reiniciado na mão | Mesmo sintoma de ontem (ping instável, Nav2 falhando ao ativar `map_server`) |
| 12:39 | Câmeras sem quadros nos três | O robot1 mandou um `stop_camera` 1 min depois de reiniciar (um por reinício, uns 2 a 4 min depois de ligar), matando o container recém-implantado. Reimplantado às 12:53 |
| 12:51 | `implantar_visao.sh` do robot1: `Unable to find container node` | A descoberta do Fast DDS demorava mais de 8 s com os três Nav2 no ar. `carregar_modelo.sh` passou a esperar 20 s (commit `fix(visao): carregar_modelo espera 20 s`) |
| 12:56 | Três câmeras a ~10 Hz | robot1 9,98, robot2 9,95 e robot3 9,98 quadros/s |

| 13:00 | `no_camera.py` duplicado no robot2 e no robot3 | Um `ssh` que montei errado travou; o comando seguiu e eu subi outro. Matei os dois lotes e subi um só por robô; checar `pgrep` com 2 linhas |

| 13:15 a 13:45 | Rodada nº 2 e nº 3 param no `preparar.sh`: `Sem /robotN/dock_status` | A base do robot2 e a do robot3 estavam fora do Discovery (34 tópicos vistos contra 80 do robot1). Robôs reiniciados; no robot2 foi preciso também `curl … /api/restart-app` na Create 3 |
| 13:46 | Plano mudado: só robot1 e robot2, corredor, sem urso, painel com 2 câmeras | O robot3 reinicia enquanto isso |
| 14:00 | Navegação não ativava (`planner_server` sem resposta) | Erro meu: ativei a navegação antes da pose inicial; sem pose o AMCL não cria o frame `map`. O `preparar.sh` na ordem certa ativou os dois Nav2 em ~1 min |

**Regra aprendida:** depois de reiniciar um robô, espere uns 5 min (ou até aparecer o `stop_camera` no `journalctl -u turtlebot4` do robô) antes do `implantar_visao.sh`. Depois de cada acoplamento a câmera cai de novo.

## Erros cometidos na preparação (para não repetir)

1. **Não conferir os robôs antes de tentar a rodada.** Duas rodadas falharam no `preparar.sh` por um problema que 1 minuto de checagem teria achado: o PC não via a base (Create 3) do robot2 e do robot3. Conferir antes: ping, `dock_status` visível do PC, câmera a ~10 Hz, um só `no_camera.py` por robô.
2. **Subir o `no_camera.py` por um comando montado à mão** (função com `ssh`), que travou e deixou o comando seguir; resultado: nós duplicados no robot2 e no robot3. Usar o comando do guia, um robô por vez, com `ssh -f`, e contar os processos.
3. **Implantar a visão pouco depois de reiniciar o robô**: o `stop_camera` pós-reinício (2 a 4 min depois de ligar) derruba o container. Esperar ~5 min.
4. **Dizer que a câmera voltaria sozinha no undock**, sem conferir. O `container.log` mostrava que não.
5. **Interpretar "do zero" como recriar tudo.** O pedido era só descer e subir os processos. Recriar o container refaz a descoberta e o Nav2 inteiros. Se o conjunto de robôs não mudou, basta parar e reiniciar o que for necessário (o container só precisa ser recriado se mudar a lista de robôs, porque o Discovery Server vai no ambiente dele).
6. **Ativar a navegação do Nav2 antes da pose inicial** (`retomar_nav2.py navegacao` à mão): o AMCL só cria o frame `map` depois da pose, então o `planner_server` não respondia. Usar o `preparar.sh`, que dá a pose primeiro.
7. **Afirmar sem medir** que recriar o container explicava a lentidão. Era palpite.
8. **Reunir uma sequência de comandos com `| grep`** no `implantar_visao.sh`, o que escondeu a falha do `scp`. Rodar um robô por vez e olhar a saída inteira.

## Resultado

(preenchido depois da rodada)

## Resultado da etapa 1 (robot1 + robot2, corredor, sem urso; rodada 14:05, `logs/missao-20261211-140757.jsonl`)

Interrompida por mim aos ~765 s; **não houve objeto confirmado**.

| Fato | Evidência |
| --- | --- |
| robot1 localizou a **garrafa** aos 66 s (x=-27,75; y=-8,01), único achado registrado | `LOCALIZADO` no log da rodada |
| robot1 saiu da doca em 2,4 s (`por=dock_status`); robot2 levou 40 s (`por=prazo`) | `DESACOPLAR_SEM_RESPOSTA` |
| robot2 **não saiu do lugar**: pose idêntica (-24,83; -6,53) de 152 s a 574 s, `Failed to make progress` 33x, spin/backup estourando tempo | registro e `lab-robot2-nav2-*.log` |
| `/robot2/odom` **não publica** para o PC depois da rodada (o `scan` sim, 7,4 Hz) | `ros2 topic hz` |
| Painel parou de atualizar o robot2 (a pose vem do AMCL, que precisa de odometria) | observação do usuário |
| A câmera do robot2 seguiu funcionando parada (o caminho dela é pelo Pi, não pela base) | observação do usuário |
| Ordens manuais do operador devolveram a confirmação da garrafa (`CONFIRMACAO_DEVOLVIDA`), então a confirmação cruzada não foi testada de verdade | log |
| Visão: robot1 publicou 22 observações da garrafa a 1,3 a 1,9 m (conf até 0,91); cubo do robot1 descartado por largura 0,65 m e por distância 12 m; robot2 teve o cubo a 0,64 m (conf 0,74) só como candidata | `resumir_log.py` |

**Causa provável (não provada):** a base (Create 3) do robot2 saiu do Discovery Server de novo durante a rodada. O `restart-app` a trouxe de volta antes, mas não durou.

### Erros nesta rodada
- O `Ctrl+C` no `rodada.sh` não para o `coordenador.py` dentro do container, que segue depois dos 600 s. Parar com `docker exec isac-lab kill -INT <pid do coordenador.py>`; depois o vigia ainda tenta acoplar um robô já acoplado (até 10 min): encerrar o `vigia.py` pelo pid.
- Eu não conferi `/robotN/odom` antes de largar a rodada. Entra no conferidor.

## Etapa 2 (robot1 + robot2, corredor, sem urso; rodada 15:41, `logs/missao-20261211-154129.jsonl`)

**Primeira confirmação cruzada real:** `FIM valido=True concluidos=['garrafa'] acoplados=['robot1', 'robot2'] cobertura=0.385 duracao=482.8`.

| Fato | Evidência |
| --- | --- |
| Saída da doca rápida nos dois: robot1 1,7 s, robot2 2,2 s (`por=dock_status`) | `DESACOPLAR_SEM_RESPOSTA` |
| robot1 localizou a garrafa aos 72 s (-28,21; -7,66); robot2 confirmou aos 107 s a 0,56 m (tolerância 0,58) | `LOCALIZADO`, `CONCLUIDO` |
| Os dois percorreram o corredor inteiro; `NOVA_VOLTA` 2x; acoplaram por `dock_status` em 17 e 20 s | log da rodada |
| **Bola**: nenhuma detecção acima de conf 0,13 | `resumir_log.py` dos dois robôs |
| **Cubo**: robot2 viu "cubo" num ponto fixo, (-28,24; -8,82), a 0,33–0,47 m, conf até 0,49, **descartado pela largura** (0,17–0,20 m, limite 0,10). Não sei se era o cubo (a largura pode estar inflada de perto) ou o piso tátil | `logs/visao-robot2-20261211-123841.log` |

### O que destravou a etapa (para não repetir a demora)
1. **Nav2 de três robôs lota o Wi-Fi**: com ele no ar, cada robô transmitiu 20–40 Mbit/s e o ping subiu a 100–500 ms; sem ele, ~1 Mbit/s; com dois, ping de ~3 ms. O `preparar.sh` então não via o `dock_status`. Hipótese a testar: `use_composition: True` (o `nav2.launch.py` do TurtleBot 4 fixa `False`; são 35 processos, cada um participante DDS).
2. **Base do robot2 sem dados para o PC** (tópicos existem, `odom`/`dock_status`/bateria sem mensagem; o `scan`, que vem do Pi, chega). Curou com `curl -X POST http://192.168.186.2/api/restart-app` dentro do robô. **Depois disso a câmera cai** (evento de doca + `power_saver`): reimplantar a visão do robô.
3. **Ativação do Nav2 falha às vezes** (`bt_navigator ficou em inactive`, "wait action server not available"): repetir a rodada resolveu.
4. **Não recriar o container para trocar 3→2 robôs**: o `isac-lab` aberto para três serve para rodar com dois (`--robos 'robot1 robot2'`); só o Nav2 muda.

## Depois da etapa 2: três robôs e robot3 (11/12, tarde)

- **Wi-Fi com 3 Nav2 corrigido:** os processos do Nav2 herdavam `ROS_SUPER_CLIENT=True` e recebiam toda a descoberta (~92 % do tráfego, captura no robot3). Com `ROS_SUPER_CLIENT=False` no `subir_lab.sh`: 2,3 a 3,1 Mbit/s por robô e ping de 2 a 5 ms com os 3 Nav2 (antes 31 a 44 Mbit/s e até 157 ms). Detalhes em `docs/laboratorio/rede-e-docas-da-frota.md`, seção 7.
- **robot3 sem TF do corpo:** depois de ligar, o `/robot3/tf_static` só tinha os quadros da Create 3; sem `base_link` e os quadros da OAK-D, a visão via os objetos mas sem distância. Resolveu com `sudo systemctl restart turtlebot4` no robô e reimplantando a visão. Às 13:44 o **robot1** também estava sem esse TF (o `no_camera.py` dele, já rodando, guardava o TF antigo). Hipótese não provada: as tempestades de descoberta da manhã derrubaram participantes locais do servidor de descoberta dos robôs (o mesmo caminho da base do robot2 sem `odom`).
- **Ficha comparada dos 3 robôs** (só leitura): `setup.bash`, `turtlebot4.yaml`, pacotes `turtlebot4`/`depthai`/`irobot`, código de visão (`visao/`, md5 igual ao repositório), Discovery Server e namespace da Create 3 (`/robotN/_do_not_use`, ID N), `sudo` sem senha e `tcpdump`: **iguais**, a menos do número do robô. Diferenças sem efeito: robot1 tem `turtlebot4-desktop`/`viz`; robot1 e robot3 têm um `~/isac_visao/no_camera.py` antigo na raiz, que não é o usado (`visao/no_camera.py`).
- **Medição parada do robot3** (bola e cubo no chão): bola conf 0,94–0,96 a 0,95 m (largura estimada 0,19 m; real ~0,21); conf 0,80–0,96 a ~1,5 m (mediana 1,67 m); bola na borda esquerda conf 0,90–0,97 a ~2,1 m. Cubo a 1,07 e 2,00 m (conf 0,11–0,22). O horizonte 313 do robot3 dá distâncias coerentes. Log: `logs/visao-robot3-20261211-medida.log`.

## Etapa 3: três robôs, mapa inteiro (11/12, fim da tarde) — não rodou de fato

Duas tentativas (`logs/missao-rodada-20261211-*.log` das 17:1x e 17:40), ambas paradas por mim:
- **Preparação com os 3 passou** depois de duas correções do dia: Nav2 como cliente comum (Wi-Fi) e `preparar.sh` conferindo a pose no `amcl_pose` quando a resposta do `set_initial_pose` se perde (o AMCL registrava `Setting pose` e `failed to send response`).
- **1ª tentativa:** a base do robot1 parou de entregar dados (sem `odom` nem `dock_status`); a saída falhou com `status 6` aos 249 s, prendendo a fila. O robot2 (religado à mão sem reiniciar o Nav2 do PC) recebia "chegou" do Nav2 na hora, a 2–4 m dos pontos (`CHEGADA_FALSA`): Nav2 com estado velho do robô. Lição: **religou um robô, reinicie o Nav2 do PC**.
- **2ª tentativa** (os 3 religados, TF do robot3 de novo ausente e refeito com `systemctl restart turtlebot4`, Nav2 novo): `odom` dos 3 a 18–20 Hz, mas o `dock_status` do robot1 sem dados. O undock do robot1 saiu mal (empurrando a doca), a saída foi aceita por prazo aos 40 s e o robô parou a ~0,7 m da doca; o robot2 e o robot3 ficaram na fila de saída. Interrompida aos 272 s.
- **Erro meu:** um comando rejeitado pelo usuário chegou a rodar em parte e deixou dois `no_camera.py` no robot1 (4 processos, 20 Hz); refeito com um só. Conferir a contagem de processos depois de qualquer comando interrompido.

**Conclusão do dia:** o que impede os 3 robôs é a **base Create 3 que deixa de entregar dados ao PC** (robot2 de manhã e à tarde, robot1 à noite; pendência B6), e não mais a rede, a visão ou o coordenador. Próximo passo: entender por que a Create 3 sai da descoberta (log da Create 3, `ss -ulpn` do servidor de descoberta no robô) e, até lá, rodar só com os robôs cuja base responde.

Ao fim: rodada, Nav2, nós de visão e containers da câmera parados; `isac-lab` e `isac-llm` descidos. robot1 estava fora da rede (desligado).

## Investigação depois da etapa 3 e correções (11/12, noite; sem robôs)

Pelos logs do coordenador e do Nav2 do PC (revisão de logs, sem rodar nada):
- **"Empurrando a doca" (robot1, 17:40):** o Undock não respondeu e o `dock_status` não chegava. Aos 40 s o prazo deu a saída por feita **sem prova**, e o coordenador mandou o Nav2 a (-23,02; -4,09), virando 180° com o robô ainda na doca (`logs/lab-robot1-nav2-20261211-173600.log:452`). Seguiram 215 s de `Failed to make progress`, spin e backup falhando, até `status 6`. A tarefa SAIR não tinha prazo, então o robot2 e o robot3 ficaram na fila. Na 17:19 foi igual (249 s).
- **Chegada falsa em série (robot2, 17:19):** `Transform data too old map->odom` e `Goal succeeded` 40 ms depois, sempre da mesma pose. Depois de 3 reenvios, o coordenador aceitava o resultado: **16 pontos queimados em 20 s**, e esses pontos também sumiram para os outros robôs.
- **Choques no corredor (15:41):** não há regra de distância entre robôs; só a porta, de um por vez, e a fila das docas. Os logs mostram os dois a ~1,5 m no mesmo trecho; o contato físico não aparece nos logs. Ficou sem correção.
- **Base Create 3 sem dados e TF ausente:** causa não provada (B6 nas pendências). Voltou depois da correção do Wi-Fi.

Correções (commit `a2b6c10`, 238 testes passando no container; **não rodadas com robôs**):
1. Sem resposta do Undock e sem `dock_status`, a saída só vale se a pose estiver a mais de 0,3 m da doca. Senão o robô entra em FALHA e fica fora da rodada (evento `desacoplar_sem_prova`).
2. Robô em FALHA não trava a fila de saída.
3. A tarefa SAIR tem 30 s; depois a fila anda.
4. Uma chegada falsa com os reenvios esgotados não consome o ponto. Na 2ª série, o robô entra em FALHA com o aviso para reiniciar o Nav2 dele.
5. O Executor cancela o Undock/Dock ativo ao mandar outra ação.
6. Novo `scripts/conferir_robos.sh`, para rodar logo antes de largar (passo 6 de "Antes de começar a rodada" em `docs/guias/como-rodar-real.md`).

O usuário reiniciou o robot1 antes de eu retirar a visão. Conferido depois (up 4 min): 0 `no_camera.py` e 0 containers da câmera com o nosso modelo. O robot1 ficou livre para outro grupo.
