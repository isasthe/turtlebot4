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
