# Patrulha contínua e LLM local

O [tutorial Humble](https://turtlebot.github.io/turtlebot4-user-manual/tutorials/turtlebot4_navigator.html#patrol-loop) e a [patrulha de Vidal](../../../vidal/patrol/patrol_robo.py) percorrem pontos do mapa e repetem a rota. O script de equipe_t7 usa a ação `NavigateToPose` do Nav2 para enviar um ponto por vez e conferir o resultado antes de continuar. As rotas ficam em [um JSON](../../config/rotas-maze.json), no formato `[x, y, yaw em graus]` em `map`.

## Testar sem modelo

Faça os passos 1 e 2 da [subida por etapas](3-navegacao-um-robo.md). Antes do passo 3, coloque o robô simulado em uma área livre. No shell de `isac-sim`, com o Gazebo rodando, use:

```bash
ign service -s /world/maze/set_pose \
  --reqtype ignition.msgs.Pose --reptype ignition.msgs.Boolean --timeout 3500 \
  --req 'name: "turtlebot4", position: {x: -2.5, y: 0, z: 0.01}, orientation: {w: 1}'
```

Espere `data: true`. Retome nos passos 3 e 4. Indique `(-2,5 m, 0 m)` no mapa com **2D Pose Estimate**, apontando na direção positiva de X. Confira o Nav2 `active` e `is_docked: false`. Essa preparação separa o ensaio da patrulha do teste de desacoplamento na doca.

Com a simulação rodando, abra mais um shell no mesmo container:

```bash
python3 scripts/patrulha.py --rota curta --voltas 2
```

Espere dois registros `Volta … concluída`. Quando passar, rode o mesmo comando sem `--voltas` para continuar em loop. Use Ctrl+C no terminal da patrulha para cancelar a meta ativa. Confira o estado final no terminal. Se houver erro em uma meta, a patrulha termina em vez de enviar a seguinte. Mantenha uma única fonte de metas por robô durante a execução.

## Iniciar com uma frase em português

No terminal Linux do host, inicie o servidor oficial em primeiro plano. O modelo Qwen é baixado no primeiro uso e fica no volume `isac-llama-cache`. A requisição acontece localmente, sem API paga nem chave de um provedor. O servidor escuta na porta 8080 do host, apenas em loopback. [Docker do llama.cpp](https://github.com/ggml-org/llama.cpp/blob/master/docs/docker.md) · [Modelo Qwen](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF)

`llama.cpp` executa o modelo e o `llama-server` atende os pedidos. equipe_t7 usa Qwen2.5-1.5B-Instruct Q4_K_M. Roberto usava a variante geral de 1,5B pelo Ollama. Vidal usa o mesmo tipo de servidor de equipe_t7 com os pesos Qwen2.5-**Coder**, voltados a código. Os três executam o modelo localmente. equipe_t7 pede um nome de rota em JSON. [Modelo em Roberto](../../../roberto/docs/guias/llm-linguagem-natural.md) · [Servidor e modelo em Vidal](../../../vidal/scripts/llm.sh)

```bash
./scripts/llm.sh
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

Em 29/11/2026, com o `maze` iniciado por etapas, Gazebo e RViz abertos, o loop contínuo concluiu duas voltas e cancelou a primeira meta da terceira com SIGINT (`CANCELED`). A frase acima iniciou outra execução que concluiu uma volta. Antes dessa execução, a primeira consulta ao estado do Nav2 expirou apesar de ele estar ativo. Acrescentamos uma segunda tentativa dessa consulta de leitura. Cada meta continua a ser enviada uma única vez. Image ID `sha256:9a6fc959da1240c342f888ec4c20970c2c4f0834215e611bc202f918f389cae0`. Logs locais `logs/base-area-livre-patrulha.log` e `logs/base-area-livre-llm.log`.

## Reusar no laboratório

Siga o [procedimento para um TurtleBot físico](../laboratorio/um-robo-no-laboratorio.md) para configurar a rede, usar o mapa do laboratório e testar a mesma patrulha com o namespace do robô.
