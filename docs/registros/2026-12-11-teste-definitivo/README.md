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

## Resultado

(preenchido depois da rodada)
