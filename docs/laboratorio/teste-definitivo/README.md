# Teste definitivo: três robôs, mapa inteiro, 600 s

> **Mudança de plano em 11/12 (tarde).** A tentativa com três robôs não passou da preparação: o PC não via o `dock_status` do robot2 nem do robot3 (a base do robot3 não publicava), e os dois precisaram ser reiniciados. O teste foi dividido em etapas:
> 1. **Etapa 1 (agora): robot1 e robot2, só o corredor** (`missao/config/lab-corredor.yaml`), com os quatro objetos no corredor e o painel mostrando as câmeras **dos dois**. O robot3 é reiniciado enquanto isso.
> 2. **Etapa 2: os três robôs, mapa inteiro, 600 s**, como descrito abaixo, depois que a etapa 1 mostrar se a confirmação cruzada funciona.
>
> **Objetos da etapa 1: garrafa transparente, bola de vôlei e cubo mágico, todos no corredor. Sem o urso de pelúcia** (não há urso neste teste). Pedido: `Encontre a garrafa transparente, a bola de vôlei e o cubo mágico`.
>
> Comando da etapa 1, com o ambiente subido como na tabela de preparação (só com `robot1 robot2`): `./scripts/rodada.sh '<pedido>' --config missao/config/lab-corredor.yaml --robos 'robot1 robot2'`. O painel sobe com `painel.py --robos 'robot1 robot2' --cameras 'robot1 robot2' --sem-rodada` e mostra só a rodada que começar depois dele (registros antigos não aparecem).

> **Etapa 3 (pronta para rodar, 11/12 fim da tarde): robot1, robot2 e robot3, mapa inteiro, todos os objetos no chão (urso, garrafa transparente, bola, cubo).** Estado deixado: container `isac-lab` aberto para os 3; Nav2 dos 3 no ar já como cliente comum (correção do Wi-Fi); LLM no ar; robot1 com TF do corpo conferido e base ok; robot2 com TF ok, **mas a base (odom) ainda não chegava ao PC** depois do `restart-app`; robot3 fora da doca (medição parada) e com a visão no ar. Sequência, na hora:
> 1. Robot3 na doca; objetos no chão.
> 2. robot2: conferir `odom` no PC (`docker exec -w /work isac-lab /ros_entrypoint.sh bash -c "timeout 30 ros2 topic hz /robot2/odom --spin-time 12"`). Sem dados: `ssh ubuntu@192.168.68.60 'curl -s -X POST http://192.168.186.2/api/restart-app'`, esperar ~1 min e conferir de novo. Se não voltar, rodar com robot1 e robot3.
> 3. TF do corpo em cada robô (`tf2_echo base_link oakd_rgb_camera_optical_frame`, ver "Problemas comuns" do como-rodar-real); faltando, `sudo systemctl restart turtlebot4` no robô.
> 4. Visão, um robô por vez: `./scripts/implantar_visao.sh robotN ep30` e o `no_camera.py` com `ssh -f` (horizontes 313, 270, 313); parar o nó antigo antes com `pkill -f '[v]isao/no_camera.py'`.
> 5. `./scripts/rodada.sh 'Encontre o urso de pelúcia, a garrafa transparente, a bola de vôlei e o cubo mágico' --robos 'robot1 robot2 robot3'` (sem `--config`: mapa inteiro, 600 s).

Criado em 11/12/2026. Roteiro e registro da primeira rodada completa do desafio no laboratório: **robot1, robot2 e robot3**, com visão e LLM, a estratégia e a divisão de rotas do desafio (`missao/config/lab.yaml`, `estrategia: llm`), o mapa inteiro e o limite de 600 s. O que o ensaio 1.5 fez com um robô, este faz com a frota.

## O que se quer ver

1. Os três robôs saem das docas (um por vez, pela fila de saída), passam pela porta (um por vez) e buscam.
2. **Cada objeto pedido é localizado por um robô e confirmado por outro** (`concluido` sem `sem_confirmacao`). É o que nenhuma rodada de 10/12 conseguiu.
3. Os robôs acoplam de novo, cada um na sua doca, até 600 s.
4. A visão deixa rastro: o log de cada robô diz o que viu e por que descartou.

Objetos pedidos: urso de pelúcia, garrafa transparente, bola de vôlei e cubo mágico, em posições escolhidas pelo operador. O cubo só é detectado até ~2 m.

## O que mudou desde as rodadas de 10/12

| Mudança | Onde |
|---|---|
| `dock_status` conclui saída e acoplamento quando a resposta de Undock/Dock se perde (prazos 40 s e 90 s de reserva) | `missao/ciclo.py`, `missao/coordenador.py` |
| Cubo largo demais (> 0,10 m) não vira observação: descarta o piso tátil do corredor | `visao/no_camera.py` (`-p largura_cubo`) |
| Filtro de borda desligado (descartaria urso cortado ao meio, que sai certo) | `visao/no_camera.py` (`-p borda`) |
| `no_camera.log` com uma linha por detecção e o destino; o `rodada.sh` traz para `logs/visao-robotN-<data>.log` | `visao/no_camera.py`, `scripts/rodada.sh` |
| No máximo 3 falhas de confirmação por robô e objeto; nova volta sem pontos; `falar.sh` espera 30 s | `missao/logica.py`, `ciclo.py`, `falar.py` |
| `horizonte` do robot1 conferido com trena (erro ~0,1 m) | [registro de 10/12](../../registros/2026-12-10-rodadas-reais/README.md) |

## Preparação (robôs acoplados)

Cada comando e o porquê:

| # | Comando | Por quê |
|---|---|---|
| 1 | `ISAC_DESTACADO=1 ./scripts/lab.sh robot1 robot2 robot3` | Abre o container `isac-lab` ligado ao Discovery Server dos três robôs |
| 2 | `ISAC_DESTACADO=1 ./scripts/llm.sh` e `curl -s 127.0.0.1:8080/health` | Sobe a LLM (Qwen3.5-4B) no PC; deve responder `{"status":"ok"}` |
| 3 | `docker exec -d -w /work isac-lab /ros_entrypoint.sh bash -c 'bash missao/subir_lab.sh robot1 robot2 robot3 > logs/subir_lab-<data>.log 2>&1'` | Localização (AMCL) e Nav2 de cada robô, no PC. Leva ~1 min |
| 4 | `./scripts/implantar_visao.sh robotN ep30` (um por vez) | Copia o modelo e o código da visão e recarrega a câmera. Travou com o Nav2 subindo ao mesmo tempo: faça com a rede calma |
| 5 | `ssh ubuntu@<IP> 'cd ~/isac_visao && setsid nohup bash -c "… no_camera.py …" > no_camera.log 2>&1 < /dev/null &'` | O nó que junta classe, cor e posição no mapa e avisa o coordenador; comando completo no [guia](../../guias/como-rodar-real.md) |
| 6 | Painel só observando (ver abaixo) | Três câmeras e mapa sem o RViz |
| 7 | `./scripts/rodada.sh '<pedido>'` | A rodada: pose inicial, vigias, coordenador |

IPs e `horizonte`: robot1 `192.168.68.59` (313), robot2 `.60` (270), robot3 `.57` (313, sem conferência com trena).

## Painel como observador

O `scripts/painel.sh` agora sobe o ambiente com a página já aberta, confere os robôs (`conferir_robos.sh`) e inicia a rodada só com os aprovados (ainda sem prova com robôs, F10): `./scripts/painel.sh robot1 robot2 robot3`. Para só observar uma rodada subida pelo terminal, o caminho antigo continua valendo:

```bash
docker exec -d -w /work isac-lab /ros_entrypoint.sh bash -c "python3 painel/painel.py --robos 'robot1 robot2 robot3' --sem-rodada > logs/painel.log 2>&1"
```

`--cameras` escolhe os robôs cuja câmera aparece (cada câmera puxa um JPEG pelo Wi-Fi). Abre em `http://127.0.0.1:8090`. **Pergunta a responder:** o PC aguenta as três câmeras e o mapa sem travar (o RViz travou com duas janelas em 10/12). Medir: o painel mostra as três câmeras? O PC fica fluido? Não rodar o `ver_deteccoes.py` junto.

## Resultado

Preenchido depois da rodada, em [`docs/registros/2026-12-11-teste-definitivo/`](../../registros/2026-12-11-teste-definitivo/).
