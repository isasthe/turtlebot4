# Entrega 1: código, configurações e instruções de execução

Este guia roda a missão com os TurtleBots 4 do laboratório. Os robôs saem das docas, buscam os objetos pedidos em linguagem natural, confirmam cada achado com outro robô e voltam a acoplar em até 10 min. Foi assim que rodaram as duas rodadas completas de 18/12/2026 ([registro](../4-registro/README.md)).

- **O que é cada pasta e arquivo do código:** [mapa do código](mapa-do-codigo.md).
- **Configuração da missão:** [`missao/config/lab.yaml`](../../missao/config/lab.yaml) (mapa, docas, setores, porta, catálogo de objetos, tolerância, alcance e prazo).
- **IPs dos robôs e calibração da câmera:** [`scripts/robos.sh`](../../scripts/robos.sh).

Todos os comandos rodam na raiz do repositório, no PC do laboratório.

## 1. Uma vez por PC

1. **Docker** instalado e respondendo (`docker info`).
2. **Imagem** `isac-tb4:humble` (ROS 2 Humble, Nav2, pacotes do TurtleBot 4 e Ultralytics), construída a partir de [`docker/Dockerfile`](../../docker/Dockerfile):

   ```bash
   ./scripts/build.sh      # na primeira vez e quando o Dockerfile mudar
   ./scripts/check.sh      # confere a imagem
   ```

3. **Peso do detector** `fase1_ep30.pt`: o YOLO11n ajustado para o cubo mágico ([cartão do modelo](../../treino_visao/huggingface/README.md)). Ele fica fora do Git, em `treino_visao/pesos/fase1_ep30.pt`, e vem do Hugging Face `Roberto2799/yolo11n-rubiks-cube`:

   ```bash
   mkdir -p treino_visao/pesos
   curl -L -o treino_visao/pesos/fase1_ep30.pt \
     https://huggingface.co/Roberto2799/yolo11n-rubiks-cube/resolve/main/fase1_ep30.pt
   sha256sum treino_visao/pesos/fase1_ep30.pt   # 31f5ae63eb4eb6fec96021f2aab8c61abf823bf123318a6bb99ef086b55d06c4
   ```

4. **Chave `ssh`** deste PC em cada robô (`ssh-copy-id ubuntu@<ip>`). A subida usa o `ssh` só para ajustar a câmera em memória; nada é gravado no robô.
5. **IPs:** confira os IPs na tela de cada robô e compare com os de `scripts/robos.sh`. Eles vêm do DHCP e podem mudar.

## 2. Antes de cada rodada

- Os três robôs **ligados e acoplados nas próprias docas**, há pelo menos ~5 min: a câmera e a base Create 3 levam esse tempo depois do boot. A rodada não começa com um robô fora da doca ("robotN não está acoplado").
- Os objetos no chão, em qualquer lugar do mapa (sala e corredor).
- Não rode `ros2 topic list/echo/hz` avulsos no PC nem nos robôs durante o dia. Cada processo novo registra participantes no servidor de descoberta de cada robô, e esse acúmulo precede as quedas (B6, abaixo). Para ver o estado, use o painel.

## 3. Subir e rodar (um comando)

```bash
./scripts/painel.sh robot1 robot2 robot3
```

1. **Container e painel.** Sobe o container `isac-lab` e abre o painel em **http://127.0.0.1:8090**.
2. **Ambiente** (`scripts/ambiente_lab.sh`), com uma linha ✅/❌ por passo e por robô, também mostrada no painel:
   - `llm`: o `llama-server` com o Qwen3.5-4B, no container `isac-llm`;
   - `camera`: põe a câmera de fábrica de cada robô em prévia 640×640 a 10 Hz e profundidade 640×360 a 5 Hz. Na doca, a câmera fica parada e a configuração vale no `undock`;
   - `nav2`: AMCL e Nav2 de cada robô **no PC**, um robô por vez;
   - `conferir`: `odom`, `dock_status` e TF de cada robô chegando ao PC.
3. **Rodada.** O painel sobe a rodada com os **robôs aprovados**. Um robô que falha fica fora, e os outros seguem. A rodada dá a pose inicial pela doca, sobe a visão no PC (`visao/no_pc.py`) e os vigias, e espera o pedido.
4. **Pedido.** Quando a conversa do painel mostrar que a rodada espera o pedido, escreva, por exemplo:

   > Encontre duas garrafas, o cubo mágico e o urso de pelúcia

   - O catálogo é garrafa, bola, cubo e urso, até 4 objetos.
   - "Duas garrafas" vira `garrafa` e `garrafa_2`.
   - Uma cor pedida filtra a detecção ("a garrafa laranja").
   - Um objeto fora do catálogo é recusado com a lista do que é possível.

**Durante a rodada**, pela mesma conversa:
- perguntas: "como está a busca?", "onde está o robô 1?", "quanto tempo falta?";
- ordens: "mande o robot2 para o corredor fundo", "voltem para as docas", "parem todos";
- pedidos: "adicione à busca o urso de pelúcia".

As frases inequívocas o código cumpre na hora; as outras passam pela LLM ([ADR-002](../../docs/decisoes/ADR-002-comandos-codigo-antes-da-llm.md)).

**Fim:** a rodada termina quando todos os objetos são concluídos e os robôs acoplam, ou no prazo de 10 min, com a volta às docas.
- **Nova rodada** sobe outra rodada esperando o pedido.
- **Parar** encerra a rodada; os robôs param onde estão, então peça antes "voltem para as docas".
- **Desligar** encerra também o Nav2 e o painel.

Opções do `painel.sh` (as mesmas do `./scripts/subir.sh --lab`):

| Opção | Para quê |
| --- | --- |
| `robot1 robot3` | Rodada com parte da frota |
| `--sem-llm` | Só as regras do código decidem |
| `--sem-visao` | Objetos virtuais sorteados no mapa, "vistos" pela posição do robô: testa navegação e docas sem a câmera |
| `--config missao/config/<yaml>` | Outra configuração (padrão: `lab.yaml`) |
| `--visao robo` | Legado: o modelo na OAK-D e o `visao/no_camera.py` em cada robô. O padrão é `pc` ([ADR-001](../../docs/decisoes/ADR-001-visao-no-pc.md)) |
| `--descer` | Desce tudo: painel, rodada, Nav2 e LLM |

**Sem o painel**, num terminal ([ADR-003](../../docs/decisoes/ADR-003-ambiente-antes-e-quatro-comandos.md)):

```bash
./scripts/subir.sh --lab robot1 robot2 robot3               # o mesmo ambiente; ✅/❌ por passo
./scripts/rodada.sh 'Encontre o cubo, a garrafa e o urso'   # a rodada; Ctrl+C só para de mostrar
./scripts/falar.sh 'quanto tempo falta?'                    # conversar durante a rodada
./scripts/descer.sh --rodada                                # parar a rodada (robôs param onde estão)
./scripts/descer.sh --tudo                                  # descer tudo, inclusive a LLM
```

## 4. Onde ficam os resultados

Tudo fica em `logs/`, fora do Git. As horas no nome dos arquivos estão em UTC.

| Arquivo | Conteúdo |
| --- | --- |
| `logs/missao-<data>.jsonl` | **O registro da rodada:** observações, decisões da LLM com a justificativa, objetos, conversa e tempos ([eventos](../4-registro/eventos.md)) |
| `logs/painel-rodada-<data>.log` | A saída da rodada, legível |
| `logs/visao-pc-<data>.log` | Cada detecção, com a fonte da distância (`profundidade` ou `chão`) e o motivo de descarte |
| `logs/ambiente-<data>.jsonl` | Os passos da subida, com a duração |
| `logs/b6-<data>-<robô>/` | A coleta automática de um robô reprovado na conferência |

O resultado em uma linha: `grep '"evento": "fim"' logs/missao-<data>.jsonl`.

## 5. Se um passo der ❌

O painel mostra o comando que refaz **só o que falhou**. Rode-o num terminal, sem fechar o painel:

```bash
./scripts/subir.sh --lab robot1 robot2 robot3 --config missao/config/lab.yaml
```

Os robôs aprovados não são mexidos, e o painel sobe a rodada de novo com os aprovados, se o pedido ainda não tiver sido feito.

**Um robô não entrega `odom`, `dock_status` ou TF (B6).** A base Create 3 sai da descoberta, e o PC deixa de ver os tópicos dela. A conferência já salvou `logs/b6-<data>-<robô>/`. Tente nesta ordem:
1. reiniciar o servidor de descoberta do robô: `ssh ubuntu@<ip> sudo systemctl restart discovery.service`;
2. reiniciar o app da Create 3 pelo portal web do robô (`http://<ip>:8080`);
3. como último recurso, desligar e religar o robô na doca e esperar ~5 min.

Em 18/12, o robot2 descartava 16,8 % dos datagramas UDP, contra 6 a 7 % no robot1 e no robot3, com o buffer de recepção padrão de 212 KB. Aumentar o buffer é uma hipótese não testada ([relatório](../5-relatorio/relatorio-final.md)).

**Outros sintomas:**

| Sintoma | O que fazer |
| --- | --- |
| `nav2 robotN` ❌ ("localização não ficou active") | Nada, se a conferência passar: a rodada ativa o Nav2 de novo (`preparar.sh`). Se ele não ativar, o robô fica fora |
| "robotN não está acoplado" | Encaixe o robô na doca e rode de novo o comando que refaz o que falhou |
| A câmera some do `lsusb` do robô ("Device likely crashed") | Desligue e religue o robô |
| Robô fora da rede (sem ping) | Religue o robô; confira na tela se ele pegou IP e se está em 5 GHz |
| Ping do robô oscilando de 80 ms a 2 s | Robô em 2,4 GHz: passe a conexão para 5 GHz (`802-11-wireless.band a`) |
| Robô acopla na doca do vizinho | O coordenador detecta (`doca_trocada`) e manda o dono à doca livre; antes da próxima rodada, recoloque cada um na sua doca |

## 6. Sem robôs

- **Testes:** `docker run --rm --network none -v $PWD:/w -w /w isac-tb4:humble bash -c "source /opt/ros/humble/setup.bash && python3 -m pytest -q"`.
- **Rever uma rodada gravada** no painel, sem ROS: [guia do painel](../../docs/guias/painel.md).
- **Simulação** no Gazebo, com o mesmo coordenador: [como rodar na simulação](../../docs/guias/como-rodar-simulacao.md).
