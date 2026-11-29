# Patrulha contínua e LLM local

O [tutorial Humble](https://turtlebot.github.io/turtlebot4-user-manual/tutorials/turtlebot4_navigator.html#patrol-loop) e a [patrulha de Vidal](../../vidal/patrol/patrol_robo.py) percorrem pontos do mapa e repetem a rota. O script de Isac usa a ação `NavigateToPose` do Nav2 para enviar um ponto por vez e conferir o resultado antes de continuar. As rotas ficam em [um JSON](../config/rotas-maze.json), no formato `[x, y, yaw em graus]` em `map`.

## Testar sem modelo

Siga o [ensaio de navegação](navegacao.md) até o Nav2 ficar `active` e o tópico `dock_status` publicar `is_docked: false`. Com a simulação rodando, abra um segundo terminal ROS no mesmo container:

```bash
python3 scripts/patrulha.py --rota curta --voltas 2
```

Espere dois registros `Volta … concluída`. Quando passar, rode o mesmo comando sem `--voltas` para continuar em loop. Use Ctrl+C no terminal da patrulha para cancelar a meta ativa. Confira o estado final no terminal. Se houver erro em uma meta, a patrulha termina em vez de enviar a seguinte. Mantenha uma única fonte de metas por robô durante a execução.

## Iniciar com uma frase em português

No terminal Linux do host, inicie o servidor oficial em primeiro plano. O modelo Qwen é baixado no primeiro uso e fica no volume `isac-llama-cache`. A requisição acontece localmente, sem API paga nem chave de um provedor. O servidor escuta na porta 8080 do host, apenas em loopback. [Docker do llama.cpp](https://github.com/ggml-org/llama.cpp/blob/master/docs/docker.md) · [Modelo Qwen](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF)

```bash
docker run --rm --name isac-llm \
  -p 127.0.0.1:8080:8080 -e LLAMA_CACHE=/models \
  -v isac-llama-cache:/models \
  ghcr.io/ggml-org/llama.cpp@sha256:d69b6baeb6a14f7a40a87154ab98dd76bf043656321c533121d6bd6e9f515cf3 \
  -hf Qwen/Qwen2.5-1.5B-Instruct-GGUF:Q4_K_M --alias isac -c 2048 -t 4 \
  --host 0.0.0.0 --port 8080
```

Quando `curl -fsS http://127.0.0.1:8080/health` retornar `{"status":"ok"}`, confira no host ou no container ROS:

```bash
python3 scripts/patrulha.py --pedido 'Comece a patrulha pela rota curta'
```

A prévia deve mostrar `LLM selecionou: curta`. Para mover o robô, use `--executar` no **container ROS**, com o simulador e o Nav2 preparados:

```bash
python3 scripts/patrulha.py --pedido 'Comece a patrulha pela rota curta' --executar --voltas 2
```

O modelo seleciona um nome cadastrado ou `recusar`. O programa valida o pedido de início e exige que o nome esteja cadastrado quando a frase cita uma rota. Use Ctrl+C para parar um loop já iniciado. A interpretação de descrições de objetos e as decisões de busca ficam para o coordenador da missão.

## Resultados no notebook

Em 29/11/2026, a frase acima iniciou a patrulha no `maze`. Duas voltas e quatro metas terminaram com sucesso. Um teste separado no modo contínuo confirmou o cancelamento de uma meta ativa por SIGINT (`CANCELED`). O ensaio usou Gazebo aberto, RViz desativado, a imagem Humble `sha256:9a6fc959da1240c342f888ec4c20970c2c4f0834215e611bc202f918f389cae0` e o servidor local Qwen. Os registros ficam em `logs/ensaio-patrulha.log` e `logs/ensaio-patrulha-cancelamento-corrigido.log` no notebook.

## Reusar no laboratório

O nó usa nomes ROS relativos e aceita o remapeamento padrão de namespace. Com o robô autorizado, confirme mapa, pose, comunicação ROS, Nav2 ativo e doca liberada. Prepare um JSON com pontos livres medidos no mapa do laboratório e ensaie uma volta supervisionada antes do modo contínuo:

```bash
python3 scripts/patrulha.py --fisico --arquivo /caminho/rotas-lab.json \
  --rota curta --voltas 1 --ros-args -r __ns:=/robot1
```

Use o mesmo ROS do robô, pelo caminho nativo ou pelo ambiente ROS da equipe. O launcher `sim.sh` restringe ROS a processos locais. Confira o Discovery Server ou o modo de descoberta do laboratório conforme o [manual de rede](https://turtlebot.github.io/turtlebot4-user-manual/setup/networking.html). No modo físico, o script exige telemetria recente e bateria de pelo menos 20%. A patrulha cancela a meta se perder essa condição. Desacoplar, recarregar e voltar à doca são etapas separadas. O modo físico ainda precisa de ensaio no laboratório.
