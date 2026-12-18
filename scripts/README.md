# scripts/

Comandos para rodar no **host**, da raiz do repositório. Cada um faz uma etapa; o uso de cada um está no cabeçalho do próprio arquivo.

## Uso diário: a missão no laboratório

```bash
./scripts/painel.sh robot1 robot2 robot3   # sobe tudo e abre o painel; o pedido vai pela conversa
./scripts/painel.sh --descer               # desce tudo
```

O passo a passo está nas [instruções de execução](../entregaveis/1-codigo-e-instrucoes/README.md).

| Arquivo | O que faz |
| --- | --- |
| [`painel.sh`](painel.sh) | Sobe o container, o painel e o ambiente (`ambiente_lab.sh`); o painel sobe a rodada com os robôs aprovados |
| [`ambiente_lab.sh`](ambiente_lab.sh) | Passos idempotentes do laboratório: LLM, câmera, Nav2 de cada robô e conferência, com ✅/❌ por robô em `logs/ambiente-*.jsonl`. O `subir.sh --lab` e o `painel.sh` o chamam |
| [`robos.sh`](robos.sh) | IP de cada robô, linha do horizonte da câmera e correção da profundidade |
| [`conferir_robos.sh`](conferir_robos.sh) | Confere se `odom`, `dock_status` e TF de cada robô chegam ao PC (um nó só, `missao/conferir.py`) |
| [`implantar_visao.sh`](implantar_visao.sh) | Legado (`--visao robo`): copia o modelo e o nó da visão para o robô |

## A missão na simulação

```bash
./scripts/subir.sh --lidar-hz 10 --create3-hz 10   # 1. sobe Gazebo, 3 robôs, RViz e a LLM
./scripts/rodada.sh 'Encontre o hidrante vermelho…' # 2. roda uma missão (objetos do catálogo do maze.yaml)
./scripts/falar.sh 'robot2, onde você está?'       #    fala com o orquestrador durante a missão
./scripts/descer.sh --tudo                         # 3. encerra tudo
```

| Arquivo | O que faz |
| --- | --- |
| [`baixar_visao.sh`](baixar_visao.sh) | Uma vez, antes da primeira rodada com YOLOE: baixa os modelos do Gazebo Fuel dos YAML e os pesos do YOLOE, num container avulso |
| [`subir.sh`](subir.sh) | Sobe a frota simulada em segundo plano (docas lidas do YAML da missão, `missao/config/maze.yaml` por padrão) e espera os três robôs prontos. Opções: `--config` (ex.: `missao/config/lab-sim.yaml`, o laboratório), `--tempo-real F` e `--passo S` (no laboratório sem câmeras, `--tempo-real 3 --passo 0.006` dá ~1,5x), taxas dos sensores, `--sem-visao`, `--sem-janela`, `--sem-llm` |
| [`rodada.sh`](rodada.sh) | Roda uma missão completa no container no ar: simulação ou laboratório ([instruções](../entregaveis/1-codigo-e-instrucoes/README.md)). Opções: `--limite`, `--sem-visao` (percepção simulada), `--robos`, `--semente`, `--alvos-fixos`, `--sem-llm` |
| [`falar.sh`](falar.sh) | Comando em português ao orquestrador: pedido, "mande robô 2 para a doca", "quanto tempo falta?" |
| [`estado.sh`](estado.sh) | O que está no ar e a velocidade da simulação em relação ao tempo real; no laboratório, o estado da missão |
| [`descer.sh`](descer.sh) | Encerra a simulação; com `--tudo`, também a LLM |
| [`llm.sh`](llm.sh) | Servidor da LLM local (`llama.cpp`, Qwen3.5-4B). Usa a GPU se houver uma (`ISAC_LLM_GPU=0` força a CPU); `ISAC_LLM_MODELO` troca o modelo |

## Ambiente

| Arquivo | O que faz |
| --- | --- |
| [`build.sh`](build.sh) | Constrói a imagem `isac-tb4:humble` (`docker/Dockerfile`) com o UID do usuário e o grupo da GPU |
| [`check.sh`](check.sh) | Confere a imagem: Ubuntu 22.04, ROS Humble, Gazebo, pacotes do TurtleBot 4 e mundos |
| [`sim.sh`](sim.sh) | Abre o container da simulação na rede Docker `isac`, com tela e GPU. Os outros scripts o usam; direto, serve para um terminal dentro do container |
| [`lab.sh`](lab.sh) | Terminal no container do laboratório para robôs **físicos**: `lab.sh robot2` ou `lab.sh robot1 robot2 robot3` (a frota). Na 1ª vez abre o `isac-lab` com domínio e o Discovery Server de cada robô; depois, mais um terminal nele. IP diferente: `ISAC_IP_robotN=<ip>` ([mapa do laboratório](../docs/laboratorio/mapa-do-laboratorio.md)) |

## Utilitários

| Arquivo | O que faz |
| --- | --- |
| [`marcar_mapa.py`](marcar_mapa.py) | Janela com um mapa do Nav2 em que cada clique grava `x y` no referencial `map` (`logs/cliques-mapa.txt`): para limites, áreas a apagar e docas. Dentro do container |
| [`pose_atual.py`](pose_atual.py) | Lê o `amcl_pose` uma vez e imprime `[x, y, yaw]` no formato de `doca` do `lab.yaml`. Dentro do container |
| [`tempos_subida.py`](tempos_subida.py) | Quanto levou cada passo da subida do laboratório, lido do `logs/ambiente-*.jsonl`: a janela de cada passo, o total contra a meta de 60 s e os três maiores. No host: `python3 scripts/tempos_subida.py [--ultimas N]` |
