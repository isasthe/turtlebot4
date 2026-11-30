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
- **Busca:** o robô livre recebe o ponto não visitado de menor custo pelo caminho do mapa. A `estrategia` da configuração escolhe a regra: `proxima` (ponto mais próximo), `gulosa` (mais próximo, com penalidade perto dos destinos dos outros robôs) ou `particao` (uma região por robô no início, depois ajuda nas outras). As áreas que a LLM priorizou recebem desconto. Passar a menos de 0,5 m de um ponto também conta como visita.
- **Confirmação:** o verificador é o robô disponível mais próximo que não fez o relato. Ele vai a um ponto com visada para o objeto e se orienta para ele. A confirmação exige outro robô, o mesmo objeto e posição dentro da `tolerancia`. Enquanto isso, os demais continuam a busca.
- **Prazo:** antes de cada tarefa, o coordenador estima ida, volta e acoplamento. A tarefa só é atribuída se couber no tempo restante com `margem`. A cada ciclo, o robô cuja volta encosta no prazo é chamado de volta. Essa regra independe da LLM. Quando todos os objetos são concluídos, os três voltam.
- **LLM:** escolhe os alvos do catálogo e reordena as áreas no início e a cada objeto concluído. A consulta roda em paralelo. Os robôs seguem com a regra determinística enquanto ela não responde. Sem servidor, a escolha dos alvos usa palavras do pedido e o registro indica `regra`.

## Rodar na simulação

São dois terminais na raiz de Isac, no notebook ou no PC, mais a LLM no host.

**LLM, no host.** Rode `./scripts/llm.sh` e deixe aberto. Na primeira vez ele baixa o Qwen3.5-4B (cerca de 2,7 GB). Está pronto quando `curl -fsS http://127.0.0.1:8080/health` responde `{"status":"ok"}`. Para rodar sem LLM, pule este passo e use `--sem-llm` no terminal B.

**Terminal A.** Abra a frota. Os robôs nascem acoplados nas docas definidas na configuração.

```bash
./scripts/sim.sh
```

```bash
set -o pipefail
ros2 launch /work/sim/sim.launch.py world:=maze robos:=3 model:=lite cameras:=false \
  x2:=0.6 y2:=-0.75 x3:=1.7 y3:=0.2 2>&1 | tee "logs/missao-launch-$(date +%Y%m%d-%H%M%S).log"
```

Espere o Gazebo e o RViz abrirem, com os três robôs nas docas.

**Terminal B.** Entre no container com `docker exec -it isac-sim /ros_entrypoint.sh bash` e inicie a rodada:

```bash
bash missao/rodada_sim.sh 'Encontre a garrafa amarela, a caixa vermelha, a mochila azul e o cone laranja'
```

O script faz quatro coisas, nesta ordem:
1. Espera cada robô ficar pronto, confere que está acoplado e informa a pose da doca ao AMCL.
2. Ativa o Nav2 dos três.
3. Liga a percepção simulada, que coloca quatro cilindros coloridos no Gazebo.
4. Roda o coordenador.

O registro na tela também vai para `logs/missao-rodada-<data>.log`. Se a preparação falhar com `Aborting bringup` no terminal A, use a [recuperação do Nav2](simulacao.md#ensaio-registrado-com-três-robôs) e repita o terminal B.

Para rodar as peças separadas, use `bash missao/preparar.sh missao/config/maze.yaml`, `python3 missao/percepcao_simulada.py missao/config/maze.yaml --gazebo --ros-args -p use_sim_time:=true` e `python3 missao/coordenador.py missao/config/maze.yaml --pedido '…' --ros-args -p use_sim_time:=true`, cada um num shell do container.

O coordenador calcula as distâncias pelo mapa antes de começar, cerca de 25 s no `maze`. Opções, depois do pedido: `--estrategia proxima|gulosa|particao`, `--limite <s>` e `--sem-llm`.

No RViz, a camada **Missão** mostra os pontos ainda não visitados em azul e os visitados em cinza. Os objetos aparecem em amarelo (localizado), laranja (em confirmação) ou verde (concluído). Há também a fase de cada robô e o tempo restante. A rodada termina sozinha quando os três acoplam. A última linha mostra `FIM valido=…` com os objetos concluídos.

Para guardar uma imagem das janelas, rode no container `python3 scripts/capturar_janela.py RViz logs/rviz.png`, ou `Gazebo` no lugar de `RViz`. A captura do Gazebo pode sair com a cena 3D preta, porque o X11 não copia a área OpenGL. Para o vídeo, use a captura do Ubuntu: tecla Print Screen, modo de gravação de tela, e selecione a tela inteira com Gazebo e RViz lado a lado.

O prazo de 600 s conta no relógio da simulação. No notebook, com três robôs, a simulação roda a 0,15–0,25× o tempo real, e uma rodada inteira leva de 40 a 60 min de parede. Para um teste rápido, use `--limite 240`.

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

Cada rodada no Gazebo leva de 20 a 60 min de parede no notebook. O avaliador roda o mesmo ciclo de decisão com uma cinemática simples: os robôs andam pelo caminho mais curto do mapa a velocidade fixa e veem um alvo ao alcance, no campo de visão e com visada. Os alvos são sorteados por cenário. Serve para comparar escolhas antes de confirmar a melhor no Gazebo.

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

Commit `9d16c83`, imagem `sha256:a24d4495754b`, estratégia `gulosa` com distâncias pelo mapa e Qwen3.5-4B, pelo `rodada_sim.sh`. Registro em `logs/marco-rodada-terminal.log` e `logs/missao-20261130-192137.jsonl`. Captura do RViz em `logs/marco-rviz-pausa.png`.

| Momento | O que aconteceu |
| --- | --- |
| 1ª tentativa | Parou na preparação. O serviço de pose inicial do `robot2` não respondeu em 20 s, logo depois de o AMCL ficar ativo. **Corrigido:** o `preparar.sh` agora tenta três vezes. Na 2ª tentativa, a preparação passou nos três |
| 0–117 s | A LLM escolheu os 4 alvos. Cone (por `robot3`, confirmado por `robot2` a 0,12 m), mochila (por `robot1`, confirmada por `robot3` a 0,18 m) e garrafa (por `robot3`, confirmada por `robot1` a 0,07 m). **3 de 4 concluídos aos 116,5 s**, contra 139,8 s na versão anterior |
| 161 s | Caixa localizada por `robot3`. `robot1` foi mandado confirmar no mesmo instante, saindo do extremo sul, a cerca de 9 m. Estimativa de ida: 67 s |
| 256 s | Ainda a caminho, a 95 s da ordem, quando a simulação parou de mandar dados ao ROS (ver E1). **Rodada interrompida, sem resultado de validade** |

A rodada confirma, no Gazebo, a preparação com nova tentativa, a interpretação pelo Qwen3.5-4B, a distância pelo mapa e a confirmação cruzada na versão reorganizada. Falta uma rodada inteira até o acoplamento.

## Erros e pontos a melhorar

| # | Problema | Evidência | Situação |
| --- | --- | --- | --- |
| E1 | **A simulação depende do Wi-Fi.** O transporte do Gazebo (Ignition) faz descoberta por multicast na interface de rede. Quando o Wi-Fi caiu, as pontes nunca mais receberam relógio nem laser, e o TF envelheceu | Wi-Fi caiu às 16:56:25 e voltou às 16:58:16 (NetworkManager). 198 mil linhas `Exception sending a multicast message: Network is unreachable` em `logs/marco-launch.log` | **Aberto.** Correção a testar: fixar o Ignition no loopback com `IGN_IP=127.0.0.1` no `scripts/sim.sh` e habilitar multicast no `lo` (`sudo ip link set lo multicast on`, que não persiste após reiniciar). Até lá, mantenha a rede estável durante a rodada, ou desligue o Wi-Fi antes de abrir a simulação |
| E2 | Simulação lenta: 0,11–0,25× o tempo real com três robôs. Uma rodada de 600 s leva 40–60 min | GPU em uso (`radeonsi` carregado no Gazebo e no RViz, ocupação de 92–100%). Carga média 35 em 16 threads, Gazebo com mais de 2 núcleos | **Parcial.** Duas opções acrescentadas ao launch, ainda não testadas: `gazebo_gui:=false` roda só o servidor do Gazebo, liberando a GPU para os lidars, e `passo_fisica:=0.006` dobra o passo da física (o `maze` usa 0,003) pelo serviço oficial `set_physics`. Medir o fator de tempo real com cada uma e conferir uma meta de navegação. Outra saída é rodar no PC do laboratório |
| E3 | O coordenador consumia 35–46% de um núcleo, disputando CPU com a simulação | `top -H` no processo. `/clock` a 38 Hz, então o custo era do laço, não do relógio | **Corrigido, não testado no Gazebo:** executor próprio em vez de `rclpy.spin_once(node)`, que adicionava e removia o nó a cada mensagem |
| E4 | A ida do verificador demorou mais que o estimado: mais de 95 s contra 67 s | `robot1` de (-0,6, -7,4) a (7,4, -2,6) | **Investigar** na próxima rodada completa, com `chegou_para_confirmar` no registro. Pode ser trânsito com os outros robôs, recuperações do Nav2 ou a falha de rede já começando. Se repetir, aumente `fator_caminho` ou meça a velocidade por trecho |
| E5 | A fonte do RViz não desenha acentos ("concluídos" aparecia cortado) | `logs/marco-rviz-teste.png` | **Corrigido:** textos dos marcadores sem acento |
| E6 | A captura do Gazebo por X11 sai com a cena 3D preta | `logs/marco-gazebo-teste.png` | Limitação da captura. Para o vídeo, use a gravação de tela do Ubuntu (tecla Print Screen) |
| E7 | `ign service -l` não lista os serviços dentro do container, embora as chamadas diretas funcionem | Criação dos alvos por `/world/maze/create` funcionou na mesma sessão | Sem impacto. Para diagnóstico, chame o serviço direto |

### Para retomar daqui

1. Corrigir e testar E1 (Ignition no loopback). É o que impede uma rodada longa de terminar com segurança.
2. Medir E2: subir a frota com `gazebo_gui:=false` e, depois, com `passo_fisica:=0.006`, e medir o fator de tempo real com o comando abaixo. Ficar com a combinação mais rápida em que a meta de navegação e o acoplamento continuam funcionando.

   ```bash
   a=$(timeout 5 ros2 topic echo /clock --once --field clock.sec | head -1); sleep 60
   b=$(timeout 5 ros2 topic echo /clock --once --field clock.sec | head -1); echo "fator ≈ $(( (b - a) * 100 / 60 ))%"
   ```

3. Rodar uma rodada completa com a versão atual (`bash missao/rodada_sim.sh '…'`) e conferir E3 e E4.
4. Gravar essa rodada com a janela do Gazebo, que precisa de `gazebo_gui:=true`, e fechar o marco.

## Passar para o laboratório

O coordenador fala apenas com interfaces oficiais do TurtleBot 4: `amcl_pose`, `navigate_to_pose`, `undock`, `dock` e `dock_status`, no namespace de cada robô. Essas interfaces são as mesmas no robô físico. Para a rodada real, faltam quatro coisas, nesta ordem:

1. **Rede.** Os três robôs vistos do mesmo PC, pelo [roteiro de rede da frota](rede-frota.md).
2. **Configuração do laboratório.** Copie `missao/config/maze.yaml` para `missao/config/lab.yaml`. Aponte `mapa` para `../../mapas/mapa_lab_novo.yaml`, troque `pontos` para `lab-pontos.yaml` e meça as docas no RViz com cada robô acoplado. Ajuste `velocidade` e `acoplar` com os tempos medidos no roteiro de rede. Remova a seção `simulacao`. Rode `python3 missao/gerar_pontos.py missao/config/lab.yaml` e confira a imagem gerada. O mapa do laboratório tem área não mapeada. Descarte pontos que caiam fora da sala.
3. **Percepção real.** Um nó que publique em `/missao/observacao` o mesmo JSON da percepção simulada, a partir da câmera de cada robô. O coordenador não muda.
4. **Rodada supervisionada.** `bash missao/preparar.sh missao/config/lab.yaml` com os três acoplados, depois o coordenador sem `use_sim_time`. Comece com `--limite 180` e um objeto, com uma pessoa por robô.
