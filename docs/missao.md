# Missão completa: docas → busca → confirmação → docas

O pacote [`missao/`](../missao) executa a rodada do desafio com três robôs. Um coordenador recebe o pedido em português, tira os robôs das docas, distribui os pontos de observação, encaminha cada achado a outro robô para confirmação e manda todos de volta a tempo de acoplar. O mesmo código roda na simulação e no laboratório. O que muda é o arquivo de configuração e a fonte das observações.

## Como as peças se ligam

```text
pedido em português ─► LLM (catálogo → alvos) ─┐
                                               ▼
              /robotN/amcl_pose ─────► COORDENADOR ◄── /missao/observacao  ◄── percepção
                                     (missao/logica.py)        (simulada agora; câmera depois)
                                               │
          ┌──────────── uma ação por robô ─────┼──────────────────────┐
          ▼                                    ▼                      ▼
  /robot1/undock · navigate_to_pose · dock   robot2 ...             robot3 ...
                                               │
                         /missao/marcadores (RViz) · /missao/estado · logs/missao-*.jsonl
```

| Arquivo | Papel |
| --- | --- |
| [`config/maze.yaml`](../missao/config/maze.yaml) | Mapa, docas, prazo, tolerância, alcance da câmera, catálogo de objetos e, só na simulação, a posição real dos alvos |
| [`gerar_pontos.py`](../missao/gerar_pontos.py) | Gera os pontos de observação alcançáveis e as áreas a partir do mapa. Grava também uma imagem para conferência |
| [`logica.py`](../missao/logica.py) | Decisões sem ROS: estados dos objetos, estratégias de busca, escolha do verificador, prazo de retorno. Testada com pytest |
| [`ciclo.py`](../missao/ciclo.py) | Ciclo de decisão sem ROS, igual no Gazebo e no avaliador: saída das docas, busca, confirmação, retorno e acoplamento |
| [`coordenador.py`](../missao/coordenador.py) | Nó ROS. Executa o ciclo com `Undock`, `NavigateToPose` e `Dock` por robô, publica marcadores e grava o registro |
| [`mapa.py`](../missao/mapa.py) | Leitura do mapa, pontos de observação, linha de visada e distâncias pelo caminho livre (não em linha reta) |
| [`avaliar.py`](../missao/avaliar.py) | Avaliador rápido: o mesmo ciclo em dezenas de cenários sorteados, sem Gazebo, para comparar estratégias e parâmetros |
| [`testar_llm.py`](../missao/testar_llm.py) | Banco de testes da LLM: 10 pedidos com resposta esperada e a ordenação de áreas, com latência |
| [`llm.py`](../missao/llm.py) | Interpreta o pedido e ordena as áreas de busca com o llama-server local. Saída presa a esquema JSON e validada |
| [`percepcao_simulada.py`](../missao/percepcao_simulada.py) | Publica observações quando um alvo está ao alcance, no campo de visão e com visada. Coloca cilindros coloridos no Gazebo |
| [`preparar.sh`](../missao/preparar.sh) | Confere os robôs acoplados, informa a pose da doca ao AMCL e ativa o Nav2 |

### Regras de decisão

- **Estados de cada objeto:** `nao_encontrado` → `localizado` → `em_confirmacao` → `concluido`. Se o verificador chega e não vê o objeto em 10 s, o objeto volta a `localizado` e outro robô pode ser chamado.
- **Busca:** com `estrategia: llm` (padrão), o orquestrador escolhe a área de cada robô e o agente do robô percorre os pontos dela, do mais próximo ao mais distante. Veja [Orquestração pela LLM](#orquestração-pela-llm-em-andamento-desde-30112026-à-noite). As estratégias `proxima`, `gulosa` e `particao` ficam para comparação. Passar a menos de 0,5 m de um ponto também conta como visita.
- **Confirmação:** o verificador é o robô disponível mais próximo que não fez o relato. Ele vai a um ponto com visada para o objeto e se orienta para ele. A confirmação exige outro robô, o mesmo objeto e posição dentro da `tolerancia`. Enquanto isso, os demais continuam a busca.
- **Prazo:** antes de cada tarefa, o coordenador estima ida, volta e acoplamento. A tarefa só é atribuída se couber no tempo restante com `margem`. A cada ciclo, o robô cuja volta encosta no prazo é chamado de volta. Essa regra independe da LLM. Quando todos os objetos são concluídos, os três voltam.
- **Docas:** ao voltar, o robô só inicia o `Dock` quando nenhum outro está acoplando numa doca a menos de 2 m. Se o `Dock` falhar, ele espera 5 s, volta à pose de aproximação e tenta de novo, até 3 vezes. Falhas de busca não contam nessas tentativas. Um ponto de busca que aborta duas vezes sai da busca.
- **LLM:** interpreta o pedido e orquestra: busca, confirmação, retorno e respostas ao operador, com ações validadas pelo código. Sem resposta em 20 s, vale a regra de reserva. Sem servidor, a escolha dos alvos usa palavras do pedido e o registro indica `regra`.

## Rodar na simulação

Na raiz de Isac, um comando por etapa, no estilo dos scripts de Vidal. A simulação e a LLM ficam em segundo plano, numa rede Docker própria (`isac`), sem depender do Wi-Fi do notebook.

```bash
./scripts/subir.sh --lidar-hz 10 --create3-hz 10      # LLM + Gazebo + 3 robôs prontos, ~1 min
./scripts/rodada.sh 'Encontre a garrafa amarela, a caixa vermelha, a mochila azul e o cone laranja'
./scripts/estado.sh                                   # o que está no ar, velocidade da simulação, missão
./scripts/descer.sh                                   # encerra a simulação (--tudo encerra também a LLM)
```

O `subir.sh` sobe o servidor da LLM, se não estiver no ar, e abre o Gazebo e o RViz. Depois espera o AMCL e o controle de rodas dos três. Se um robô travar na subida com `Aborting bringup`, ele ativa os nós que faltaram e confere de novo. Na primeira vez, a LLM baixa o Qwen3.5-4B (cerca de 2,7 GB).

As taxas `--lidar-hz 10 --create3-hz 10` deixam a simulação perto do tempo real. Elas mudam só a frequência dos sensores simulados: o lidar principal (oficial 62 Hz; o RPLIDAR A1 real gira a 5,5–10 Hz) e os 11 sensores de desnível e infravermelho de cada Create 3 (oficial 62 Hz), que eram o maior custo da simulação. Sem as opções, valem os valores oficiais. Outras opções: `--sem-janela` (Gazebo só com o servidor), `--passo 0.006` (passo da física) e `--sem-llm`.

O `rodada.sh` prepara a frota (pose da doca no AMCL e Nav2 ativo), liga a percepção simulada, que coloca quatro cilindros coloridos no Gazebo, e roda o coordenador. A rodada termina sozinha quando os três acoplam, com a linha `FIM valido=…`. O registro na tela também vai para `logs/missao-rodada-<data>.log`. Opções depois do pedido: `--estrategia proxima|gulosa|particao`, `--limite <s>` e `--sem-llm`.

No RViz, a camada **Missão** mostra os pontos não visitados em azul e os visitados em cinza, o destino de cada robô em rosa, e os objetos em amarelo (localizado), laranja (em confirmação) ou verde (concluído). Também mostra a fase de cada robô e o tempo restante.

Para conferir as docas sem a missão, rode `docker exec -it isac-sim /ros_entrypoint.sh bash missao/testar_docas.sh missao/config/maze.yaml 3`. São ciclos de undock → aproximação → dock nos três, com tempos. O mesmo script serve no laboratório, com um robô por vez.

Para guardar uma imagem do RViz: `docker exec isac-sim python3 /work/scripts/capturar_janela.py RViz /work/logs/rviz.png`. A captura do Gazebo sai com a cena 3D preta, porque o X11 não copia a área OpenGL. Para o vídeo, use a gravação de tela do Ubuntu (tecla Print Screen).

### Conferir o resultado

```bash
f=$(ls -t logs/missao-*.jsonl | head -1)
grep -E '"evento": "(localizado|verificacao|concluido|reavaliacao|fim)"' "$f"
```

Cada linha do `.jsonl` é um evento com o tempo desde o início: interpretação do pedido, buscas atribuídas, achados, verificações, confirmações, prioridades da LLM, fases dos robôs e falhas. Esse arquivo é o registro de observações, decisões e tempos pedido na entrega.

### Testes sem simulador

```bash
docker run --rm --user "$(id -u):$(id -g)" -e PYTHONDONTWRITEBYTECODE=1 -v "$PWD:/work" -w /work \
  isac-tb4:humble python3 -m pytest -q -p no:cacheprovider missao
```

## Comparar estratégias e parâmetros sem Gazebo

Cada rodada no Gazebo leva cerca de 8 min de parede no notebook na configuração rápida. O avaliador roda o mesmo ciclo de decisão com uma cinemática simples: os robôs andam pelo caminho mais curto do mapa a velocidade fixa e veem um alvo ao alcance, no campo de visão e com visada. Os alvos são sorteados por cenário. Serve para comparar escolhas antes de confirmar a melhor no Gazebo.

```bash
docker run --rm --user "$(id -u):$(id -g)" -e PYTHONDONTWRITEBYTECODE=1 -v "$PWD:/work" -w /work \
  isac-tb4:humble python3 missao/avaliar.py missao/config/maze.yaml --cenarios 30
```

Troque `--velocidade`, `--acoplar`, `--limite` ou `--alvos`, ou mude `alcance` e `campo_visao` no YAML, para ver o efeito no número de objetos concluídos e na sobra de tempo. Leva cerca de 3 s por cenário e estratégia, mais 25 s de preparo.

## Comparar modelos de LLM

Com `scripts/llm.sh` no ar, rode `python3 missao/testar_llm.py missao/config/maze.yaml --saida logs/llm-<modelo>.json` no container. Para trocar o modelo, encerre o servidor e suba de novo com `ISAC_LLM_MODELO=<repositório>:<quantização> ./scripts/llm.sh`. O primeiro uso baixa os pesos para o volume `isac-llama-cache`.

## Resultados registrados em 30/11/2026

Commit-base `459b3cd` e imagem `sha256:a24d4495754b`, no notebook (16 threads, 12 GB, Radeon 680M). Com três robôs, a simulação rodou a 0,17–0,25× o tempo real.

| Ensaio | Resultado |
| --- | --- |
| Undock e dock no Gazebo | Os três desacoplaram e acoplaram ao mesmo tempo, todos com `SUCCEEDED` e `is_docked` confirmado. O undock recua 0,36 m e gira 180°. Log `logs/docas-launch.log` |
| Rodada curta, `--limite 240 --sem-llm` | Cone localizado por `robot3` e confirmado por `robot2` a 0,1 m. Garrafa localizada aos 119 s, sem tempo para confirmar. Os três acoplados com 67 s de sobra. `FIM valido=True`. Log `logs/missao-teste1.log` |
| Rodada completa, 600 s, com LLM, alocação em linha reta | **4 de 4 objetos concluídos**, cada um confirmado por outro robô a 0,05–0,21 m do relato. Todos concluídos aos 216 s, os três acoplados aos 277 s. Cobertura de 44%. Log `logs/missao-completa1.log` e `logs/missao-20261130-113032.jsonl` |
| Calibração | Retorno a 0,16–0,26 m/s pelo caminho do mapa e acoplamento em 12–18 s. O YAML passou a `velocidade: 0.22`, `fator_caminho: 1.1` e `acoplar: 20` |
| Avaliador, 30 cenários, distâncias pelo mapa | Tabela abaixo. `logs/avaliacao-estrategias.txt` e `.json` |

| Estratégia | Válidas | Objetos (média) | Todos os 4 | 1º achado | Duração | Sobra mínima | Cobertura |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `proxima` | 30/30 | 3,87 | 26 | 48 s | 444 s | 55 s | 79% |
| `gulosa` | 30/30 | 3,87 | 26 | 45 s | 439 s | 56 s | 81% |
| `particao` | 30/30 | 3,77 | 23 | 55 s | 451 s | 58 s | 81% |

As três estratégias devolveram todos os robôs no prazo. `gulosa` e `proxima` empatam em objetos, e `gulosa` cobre um pouco mais. A partição fixa ficou atrás. Nos 4 cenários sem os quatro objetos, faltou tempo para cobrir o mapa. Esses números saem do avaliador, não do Gazebo.

| Modelo de LLM | Pedidos corretos | Latência mediana | Ordenação de áreas |
| --- | --- | --- | --- |
| Qwen2.5-1.5B-Instruct Q4_K_M (atual) | 8/10 | 1,3 s | 3/3 válidas, mas sempre a ordem inversa A6→A1 com justificativas inventadas |
| Qwen3.5-4B Q4_K_M (unsloth), raciocínio desligado — **padrão desde 30/11** | **10/10** | 2,7 s | 3/3 válidas, ordem variada com justificativa coerente |
| Qwen3.5-4B com raciocínio ligado (1º teste) | Sem resposta: gastou os 200 tokens raciocinando antes do JSON | 25 s | Expirou |

**Ainda não verificado no Gazebo:** depois da rodada completa, o ciclo foi separado em `ciclo.py` e passou a usar distâncias pelo mapa e estratégias selecionáveis. Essa versão passou nos 13 testes e no avaliador, mas ainda não rodou no Gazebo. A próxima rodada no simulador é a prova dela.

Com `enable_thinking: false` no pedido, o Qwen3.5-4B acertou os dois casos que o modelo anterior errava ("objeto vermelho de papelão e o laranja de sinalização" e "tudo que for azul ou verde"). Sem o projetor de imagem e com duas sessões, o servidor ocupa cerca de 1,6 GB e cabe junto com o Gazebo. O modelo também lê imagens (`ISAC_LLM_VISAO=1`), o que pode servir para conferir recortes da câmera na percepção. `logs/llm-qwen2.5-1.5b.json` e `logs/llm-qwen3.5-4b.json`.

## Ensaio da versão reorganizada em 30/11/2026, à tarde

Estratégia `gulosa` com distâncias pelo mapa e Qwen3.5-4B. Concluiu 3 de 4 objetos aos 116,5 s. A verificação da caixa estava em andamento quando o Wi-Fi do notebook caiu e o Gazebo perdeu as pontes com o ROS, aos 256 s (E1). Rodada interrompida. Registro em `logs/marco-rodada-terminal.log`.

## Rodada válida em 30/11/2026, à noite

Commit-base `2844ea7` mais as correções desta seção, imagem `sha256:a3cf7276f413`, `./scripts/subir.sh --lidar-hz 10 --create3-hz 10` e `./scripts/rodada.sh '…'`. Registro em `logs/rapida2-terminal.log` e `logs/missao-20261130-211233.jsonl`.

| Momento (s simulados) | O que aconteceu |
| --- | --- |
| 0–9 | Qwen3.5-4B escolheu os 4 alvos. Os três desacoplaram |
| 25 → 52 | Cone: localizado por `robot2`, confirmado por `robot3` a 0,10 m |
| 66 → 96 | Mochila: localizada por `robot1`, confirmada por `robot3` a 0,02 m |
| 317 → 337 | Garrafa: localizada por `robot1`, confirmada por `robot3` a 0,12 m |
| 396 → 398 | Caixa: localizada por `robot3`, confirmada por `robot2` a 0,24 m. Os três voltam |
| 430–476 | Fila de docas: `robot3` acopla, `robot1` espera 8 s e acopla, depois `robot2` |
| **475,6** | **`FIM valido=True`: 4 de 4 objetos, três acoplados, 124 s de sobra.** Cobertura de 78% |

A rodada levou cerca de 8 min de parede. A simulação andou a 85–96% do tempo real, contra 11–26% antes das mudanças nos sensores.

Teste de docas na mesma configuração (`missao/testar_docas.sh`, 3 ciclos nos três robôs ao mesmo tempo): **9/9 acoplados**, com undock em 15 s, aproximação em 11 s e dock em 11–15 s. Registro em `logs/docas-20261130-210620.log`.

| Configuração (três robôs parados, notebook na tomada, perfil performance) | Tempo real |
| --- | --- |
| Oficial (sensores a 62 Hz), com janela | 26% |
| Sem janela do Gazebo | 21% |
| Sem janela, passo de física 0,006 | 26% |
| Lidar a 10 Hz | 33% |
| **Lidar e sensores da Create 3 a 10 Hz** | **96%** |

## Erros e pontos a melhorar

| # | Problema | Situação |
| --- | --- | --- |
| E1 | A simulação dependia do Wi-Fi: o Gazebo (Ignition) faz descoberta por multicast na interface de rede, e uma queda derrubou as pontes | **Corrigido:** a simulação e a LLM rodam na rede Docker `isac`, isolada do Wi-Fi. O modo laboratório continua na rede do notebook. Não foi repetida uma queda real de Wi-Fi para confirmar |
| E2 | Simulação a 11–26% do tempo real. Uma rodada levava 40–60 min | **Corrigido:** o gargalo eram os 33 sensores renderizados das três Create 3, a 62 Hz cada. Com eles e o lidar a 10 Hz, a simulação chega a 85–96%. Nem a janela do Gazebo nem o passo da física mudaram a velocidade |
| E3 | O coordenador consumia ~54% de um núcleo | **Parcial:** 37%. O cliente de ação do rclpy assinava o feedback de navegação (~100 Hz por robô) sem usá-lo. O coordenador agora usa só os serviços do protocolo de ação (`missao/coordenador.py`, `AcaoLeve`). Isso também evita ~300 mensagens por segundo no Wi-Fi do laboratório. O restante vem do `/clock` a 262 Hz, que só existe na simulação |
| E4 | A ida do verificador demorou mais que o estimado (mais de 95 s contra 67 s) | Não se repetiu nas rodadas rápidas. Acompanhar `chegou_para_confirmar` no registro |
| E5 | O `robot1` não acoplou numa rodada: o primeiro `Dock` terminou cancelado enquanto outros dois robôs acoplavam ao lado. As tentativas seguintes, 0,3 s depois, foram recusadas ("A docking behavior is already running"), e a Create 3 simulada ficou travada | **Corrigido no coordenador:** fila de acoplamento para docas a menos de 2 m, nova tentativa só depois de 5 s, e falhas de busca separadas das tentativas de acoplar. Na rodada válida, a fila funcionou e os três acoplaram. A trava da Create 3 simulada só sai reiniciando a simulação |
| E6 | O launch derrubava a simulação inteira quando um robô travava na subida (`Aborting bringup` na localização) | **Corrigido:** o launch e o `subir.sh` ativam os nós que faltaram e seguem |
| E7 | O serviço de pose inicial podia não responder logo após a subida | **Corrigido:** `preparar.sh` tenta três vezes |
| E8 | A fonte do RViz não desenha acentos | **Corrigido:** marcadores sem acento |
| E9 | A captura do Gazebo por X11 sai com a cena 3D preta | Limitação da captura. Use a gravação de tela do Ubuntu |
| E10 | A meta de busca às vezes aborta logo depois de uma confirmação (status 6) | Agora o ponto é descartado na 2ª falha e não afeta as docas. Causa provável: ponto colado a obstáculo ou ao outro robô |

### Para retomar daqui

1. Gravar uma rodada com `./scripts/subir.sh --lidar-hz 10 --create3-hz 10` e `./scripts/rodada.sh '…'`, com Gazebo e RViz lado a lado, para fechar o marco da semana 1.
2. Repetir a rodada algumas vezes (os alvos estão sempre nas mesmas posições no `maze.yaml`; mude as posições na seção `simulacao`) para medir a taxa de rodadas válidas.
3. No laboratório: [rede e docas da frota](rede-frota.md), com `missao/testar_docas.sh` para medir as docas de cada robô.

## Orquestração pela LLM (em andamento desde 30/11/2026, à noite)

**Objetivo.** A LLM central orquestra as rotas, como pede o enunciado ("a LLM decide busca, confirmação e retorno"). Ela também atende o operador a qualquer momento, por exemplo "robot1, onde você está? vá para a doca" ou "voltem para as docas". A estratégia `gulosa` deixa de ser o padrão: `estrategia: llm` em `maze.yaml` e `lab.yaml`. As outras estratégias ficam só para comparação.

### Como funciona

| Peça | Papel |
| --- | --- |
| Orquestrador (`missao/orquestrador.py`) | A LLM recebe o estado compacto da frota e os motivos da consulta. Devolve ações em JSON preso a um esquema: `buscar(robô, área)`, `confirmar(robô, objeto)`, `voltar(robô ou todos)`, `parar(robô ou todos)`, mais uma resposta curta ao operador |
| Quando é consultada | No início (distribui os três enquanto desacoplam), a cada objeto localizado ou concluído, quando um robô está terminando a área (pede o próximo destino antes de acabar), quando um robô fica sem tarefa, a cada 60 s e a cada comando do operador |
| Otimizador (ferramenta da LLM) | O código calcula uma sugestão de distribuição pela distância real no mapa e pelos pontos sem visita, e o melhor confirmador de cada objeto localizado. A LLM segue a sugestão ou a muda por um motivo da tarefa. Isso entrou porque o modelo de 4B, sozinho, pôs dois robôs na mesma área |
| Agente por robô (`missao/ciclo.py`) | Executa a ação recebida: percorre os pontos da área do mais próximo ao mais distante, confirma, volta e acopla. Relata eventos ao orquestrador. Se a área acabar e já houver uma próxima decidida, segue direto |
| Garantias do código | Validação de cada ação: robô ou área inexistente, confirmação pelo mesmo robô que localizou, tarefa que não cabe no prazo, busca depois de todos concluídos. O prazo de retorno continua com o código. Se a LLM não decidir em 20 s, entra a regra de reserva (`regra_reserva` no registro). Pergunta do operador não muda o plano |
| Áreas com nome | `missao/gerar_pontos.py` nomeia as áreas pela direção (noroeste, sul…), com descrição. No laboratório, troque `nome` e `descricao` no YAML de pontos pelos lugares reais |
| Operador | `./scripts/falar.sh 'texto'` publica em `/missao/comando` e espera, em `/missao/resposta`, a resposta àquele comando. A resposta é um JSON com `texto` e `para` (o comando respondido) |

Para começar a rodada pelo comando, como na vida real:

```bash
./scripts/subir.sh --lidar-hz 10 --create3-hz 10
ISAC_LLM_GPU=1 ./scripts/llm.sh        # opcional: reinicia a LLM na GPU (ver abaixo); descer.sh --tudo antes, se já estiver no ar
./scripts/rodada.sh --aguardar          # num terminal: o coordenador espera o pedido
./scripts/falar.sh 'ache a mochila e o cone'
./scripts/falar.sh 'robot2, onde você está?'
./scripts/falar.sh 'voltem para as docas'
```

### Modelo e desempenho

- **Modelo:** continua o Qwen3.5-4B local, baixado do Hugging Face pelo `llama.cpp`. A API paga do Hugging Face e as APIs na nuvem ficaram de fora, por decisão do trio: gratuito e local. Um modelo maior, como o Qwen3-8B, só vale se o banco de testes mostrar ganho.
- **GPU:** `ISAC_LLM_GPU=1 ./scripts/llm.sh` usa o backend Vulkan na Radeon do notebook (imagem `llama.cpp:server-vulkan`, digest fixado no script). A leitura do prompt foi de 24 para 125–145 tokens/s, e a geração de 8 para 14 tokens/s. Na CPU, disputando com o Gazebo, uma decisão levava mais de 50 s; na GPU, **9–16 s**.
- O servidor agora usa `-c 8192` com 2 sessões. As versões novas do `llama.cpp` dividem o contexto entre as sessões.

### Resultados até aqui

| Teste | Resultado |
| --- | --- |
| Testes automáticos | 24 passando, incluindo 7 de orquestração com uma LLM falsa: distribuição inicial, próxima área antecipada, comando com prioridade, missão iniciada por comando, regra de reserva e pergunta que não muda o plano |
| Orquestrador real com estados montados à mão | Início: três áreas distintas (noroeste, sul, nordeste). Achado: a garrafa foi confirmada por outro robô e o robô ocioso seguiu para a próxima área. "robot1… vá para a doca" e "voltem todos" foram obedecidos. 9–16 s por decisão |
| 1ª rodada no Gazebo (`logs/orq1-terminal.log`, `logs/missao-20261130-220700.jsonl`) | A LLM distribuiu os três aos 2,9 s. Cone, mochila e garrafa foram localizados até 46 s, e cada confirmação foi atribuída pela LLM. A mochila foi concluída aos 80 s. **Interrompida aos 81 s**, quando a sessão de trabalho caiu: não é falha da missão. Os problemas encontrados estão abaixo |

### Problemas encontrados e situação

| # | Problema | Situação |
| --- | --- | --- |
| O1 | Uma pergunta do operador ("robot2, onde você está?") virou ação: a LLM tirou o `robot2` da confirmação do cone | **Corrigido, não testado no Gazebo:** instruções para não agir em perguntas, e o código descarta as ações quando a consulta é só uma pergunta (`acoes_ignoradas`). Coberto por teste |
| O2 | O `falar.sh` mostrou a resposta de outra decisão, não da pergunta | **Corrigido, não testado no Gazebo:** cada resposta indica o comando a que se refere |
| O3 | A resposta à pergunta não trouxe a posição do robô | Instruções reforçadas. Conferir na próxima rodada |
| O4 | Confirmações reatribuídas mais de uma vez pela regra de reserva (cone aos 46 s e 70 s, mochila aos 77 s). Indica que o confirmador chegou e não viu o objeto em 10 s, ou que a confirmação foi desfeita | **Investigar:** procurar `reavaliacao` e `chegou_para_confirmar` no registro. Suspeita: pose de verificação ou orientação; o campo de visão é de 70° |
| O5 | Uma consulta expirou aos 81 s (`llm_indisponivel: timed out`, limite de 45 s) | Investigar com a GPU dividida com o Gazebo. Medir a latência por consulta no registro |
| O6 | A meta de busca às vezes aborta logo depois de uma confirmação (status 6, como E10) | Ponto descartado na 2ª falha. Sem impacto no prazo |

### Para retomar

1. Subir com `./scripts/subir.sh --lidar-hz 10 --create3-hz 10` e a LLM na GPU. Rodar `./scripts/rodada.sh '…'` até o fim e conferir O1–O5 no registro.
2. Repetir com `./scripts/rodada.sh --aguardar` e comandos pelo `falar.sh`.
3. Comparar, no avaliador, a orquestração pela LLM com a estratégia `gulosa`. Falta ligar o orquestrador ao `missao/avaliar.py`: o `Ciclo` já aceita `sincrono=True` para isso.
4. Ampliar `missao/testar_llm.py` com casos de orquestração (decisões esperadas para estados montados), para comparar modelos com dados.
5. Quando existir o mapa do laboratório com o corredor: gerar pontos e áreas, nomear as áreas com os lugares reais e repetir o avaliador nesse mapa.

## Passar para o laboratório

O coordenador fala apenas com interfaces oficiais do TurtleBot 4: `amcl_pose`, `navigate_to_pose`, `undock`, `dock` e `dock_status`, no namespace de cada robô. Essas interfaces são as mesmas no robô físico. Para a rodada real, faltam quatro coisas, nesta ordem:

1. **Rede.** Os três robôs vistos do mesmo PC, pelo [roteiro de rede da frota](rede-frota.md).
2. **Configuração do laboratório.** Copie `missao/config/maze.yaml` para `missao/config/lab.yaml`. Aponte `mapa` para `../../mapas/mapa_lab_novo.yaml`, troque `pontos` para `lab-pontos.yaml` e meça as docas no RViz com cada robô acoplado. Ajuste `velocidade` e `acoplar` com os tempos medidos no roteiro de rede. Remova a seção `simulacao`. Rode `python3 missao/gerar_pontos.py missao/config/lab.yaml` e confira a imagem gerada. O mapa do laboratório tem área não mapeada. Descarte pontos que caiam fora da sala.
3. **Percepção real.** Um nó que publique em `/missao/observacao` o mesmo JSON da percepção simulada, a partir da câmera de cada robô. O coordenador não muda.
4. **Rodada supervisionada.** `bash missao/preparar.sh missao/config/lab.yaml` com os três acoplados, depois o coordenador sem `use_sim_time`. Comece com `--limite 180` e um objeto, com uma pessoa por robô.
