# Missão completa: docas → busca → confirmação → docas

O pacote [`missao/`](../../missao) executa a rodada do desafio com três robôs. Um coordenador recebe o pedido em português, tira os robôs das docas, distribui os pontos de observação, encaminha cada achado a outro robô para confirmação e manda todos de volta a tempo de acoplar. O mesmo código roda na simulação e no laboratório. O que muda é o arquivo de configuração e a fonte das observações.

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
| [`config/maze.yaml`](../../missao/config/maze.yaml) | Mapa, docas, prazo, tolerância, alcance da câmera, catálogo de objetos e, só na simulação, a posição real dos alvos |
| [`gerar_pontos.py`](../../missao/gerar_pontos.py) | Gera os pontos de observação alcançáveis e as áreas a partir do mapa. Grava também uma imagem para conferência |
| [`logica.py`](../../missao/logica.py) | Decisões sem ROS: estados dos objetos, estratégias de busca, escolha do verificador, prazo de retorno. Testada com pytest |
| [`ciclo.py`](../../missao/ciclo.py) | Ciclo de decisão sem ROS, igual no Gazebo e no avaliador: saída das docas, busca, confirmação, retorno e acoplamento |
| [`coordenador.py`](../../missao/coordenador.py) | Nó ROS. Executa o ciclo com `Undock`, `NavigateToPose` e `Dock` por robô, publica marcadores e grava o registro |
| [`mapa.py`](../../missao/mapa.py) | Leitura do mapa, pontos de observação, linha de visada e distâncias pelo caminho livre (não em linha reta) |
| [`avaliar.py`](../../missao/avaliar.py) | Avaliador rápido: o mesmo ciclo em dezenas de cenários sorteados, sem Gazebo, para comparar estratégias e parâmetros |
| [`testar_llm.py`](../../missao/testar_llm.py) | Banco de testes da LLM: 10 pedidos com resposta esperada e a ordenação de áreas, com latência |
| [`llm.py`](../../missao/llm.py) | Interpreta o pedido e ordena as áreas de busca com o llama-server local. Saída presa a esquema JSON e validada |
| [`percepcao_simulada.py`](../../missao/percepcao_simulada.py) | Publica observações quando um alvo está ao alcance, no campo de visão e com visada. Coloca cilindros coloridos no Gazebo |
| [`preparar.sh`](../../missao/preparar.sh) | Confere os robôs acoplados, informa a pose da doca ao AMCL e ativa o Nav2 |

### Regras de decisão

- **Estados de cada objeto:** `nao_encontrado` → `localizado` → `em_confirmacao` → `concluido`. Se o verificador chega e não vê o objeto em 10 s, o objeto volta a `localizado` e outro robô pode ser chamado.
- **Busca:** com `estrategia: llm` (padrão), o orquestrador escolhe a área de cada robô e o agente do robô percorre os pontos dela, do mais próximo ao mais distante. Veja [Orquestração pela LLM](#orquestração-pela-llm-atualizado-em-01122026). As estratégias `proxima`, `gulosa` e `particao` ficam para comparação. Passar a menos de 0,5 m de um ponto também conta como visita.
- **Confirmação:** o verificador é o robô disponível mais próximo que não fez o relato. Ele vai a um ponto com visada para o objeto e se orienta para ele. A confirmação exige outro robô, o mesmo objeto e posição dentro da `tolerancia`. Enquanto isso, os demais continuam a busca.
- **Volta à doca (religada em 09/12):** o robô volta por **ordem do operador**, quando **todos os objetos estão concluídos** ou **pelo prazo**. `logica.cabe` só aceita tarefa cuja ida e volta (com a fila das docas e a `margem`) caibam no restante, e `precisa_voltar` chama de volta quem encosta no prazo, até no meio de uma ordem do operador (`ordem_abandonada`): os três têm de estar nas docas até o limite. Sem pontos por visitar e com objetos pendentes, o robô para (`parado`) até o prazo o chamar. Com tudo concluído, quem o operador segura não volta sozinho (mas o prazo o chama). De 02/12 a 09/12 o prazo não mandava voltar.
- **Docas:** ao voltar, o robô só inicia o `Dock` a até 0,5 m da pose de aproximação e quando nenhum outro está acoplando numa doca a menos de `acoplamento.docas_vizinhas` (3 m no `maze.yaml` e no `lab.yaml`, porque no laboratório as docas ficam próximas). Se o Nav2 der a volta por cumprida com o robô longe, a meta é reenviada (`chegada_falsa`). Se o `Dock` falhar, o coordenador cancela qualquer `Dock` que tenha ficado rodando na Create 3, espera 5 s (15 s se a Create 3 recusou por "already running"), volta à pose de aproximação e tenta de novo, até 3 vezes. Robô acoplado a mais de 0,5 m da própria doca gera o evento `doca_trocada`. Falhas de busca não contam nessas tentativas. Um ponto de busca que aborta duas vezes sai da busca. **Desde 15/12 (E20):** uma falha de navegação que aponta para **o robô** não conta contra o destino.
  - **Falhas do robô:** a meta que o Nav2 recusa, e a meta abortada depois de ≥ 10 s com o robô a menos de 0,3 m de onde começou (travado).
  - **Falhas do destino:** a desistência rápida, de planejador sem caminho, e a falha depois de andar.
  - **Duas falhas do robô seguidas** (na busca, na confirmação ou numa ordem): o robô vai para `falha`, fora da rodada, e o operador recebe "robotN saiu da rodada: o Nav2 dele não aceita metas" ou "…: ele não sai do lugar". O ponto ou o objeto volta para os outros.
  - **Na rodada ninguém reinicia o robô:** os outros seguem a busca. Robô em `falha` não volta à doca, e a rodada termina com `fim valido=false`. **E21:** a nova volta nos pontos não devolve um ponto com um robô parado em cima.
- **LLM:** interpreta o pedido e orquestra: busca, confirmação, retorno e respostas ao operador, com ações validadas pelo código. Sem resposta em 25 s, vale a regra de reserva. Sem servidor, a escolha dos alvos usa palavras do pedido e o registro indica `regra`.

## Rodar na simulação

O passo a passo (preparação, desempenho, `subir.sh`, `rodada.sh` e suas opções, pedido e catálogo, fim da rodada e conferência) está em [Como rodar na simulação](../guias/como-rodar-simulacao.md) e [no mundo real](../../entregaveis/1-codigo-e-instrucoes/README.md). Esta seção guarda só o que explica as decisões do sistema.

### Docas coladas no laboratório (0,5 m)

No laboratório, as docas ficarão a ~0,5 m uma da outra, ou menos. O que o código já faz para isso:
- **Saída em fila:** abaixo de `acoplamento.docas_coladas` (1 m), um robô desacopla por vez. O próximo só sai quando o anterior terminou e está a mais de 1 m da sua doca. Isso custa ~15 s por robô no início.
- **Ponto de saída:** com docas coladas, o robô que desacopla vai primeiro a 1,2 m da doca, pelo lado da aproximação, e só depois para a busca. No primeiro ensaio a 0,5 m (02/12), sem essa regra, o `robot1` seguiu direto para a busca passando rente às docas. As docas são baixas demais para o lidar; com 16 cm de folga entre os robôs, ele bateu e **empurrou o `robot2` para fora da doca**. O desacoplamento seguinte foi recusado com "Robot already undocked". Desacoplamento recusado agora vira `ja_fora_da_doca`, e o robô segue, em vez de entrar em falha.
- **Chegada em fila:** abaixo de `acoplamento.docas_vizinhas` (3 m), um `Dock` por vez, na ordem de chegada. Isso custa até ~20 s por robô, se chegarem juntos. Com docas coladas, quem volta **espera a vez no ponto de saída** (1,2 m da doca), longe da manobra do vizinho, e só vai à aproximação quando a fila libera.
- **Prazo com fila:** com docas coladas, a estimativa de volta de cada robô soma um acoplamento (`tempo.acoplar`) por vizinho colado. Na 2ª rodada a 0,5 m (02/12), sem isso, o `robot1` acoplou 22 s depois do prazo esperando a vez.
- O `Dock` só começa com o robô a até 0,5 m da sua pose de aproximação. Se a Create 3 ficar com um `Dock` preso, ele é cancelado antes da nova tentativa.
- **`doca_trocada`:** é registrado quando o robô acopla mais perto da doca de outro robô que da própria. Distância absoluta não serve: o AMCL erra ~0,3 m ao longo da doca.

O que só se resolve medindo no laboratório:
- **Infravermelho cruzado:** o robô pode seguir o feixe da doca vizinha e acoplar nela.
- **Vizinho acoplado como obstáculo:** a aproximação a 0,6 m da doca deve continuar livre para o Nav2.
- **Docas invisíveis ao lidar:** o Nav2 pode traçar caminho por cima de uma doca vazia. No mapa do laboratório, marque a fileira de docas como área proibida (célula ocupada no mapa ou filtro de keepout).

Ensaio sugerido, nesta ordem:
1. `missao/testar_docas.sh` com um robô.
2. Dois vizinhos, um de cada vez.
3. Os três numa rodada curta (`--limite 180`).

Se houver troca de doca, nesta ordem:
1. Afastar a aproximação (0,6 → 0,8 m).
2. Pôr um anteparo entre as docas, que bloqueie o infravermelho lateral.
3. Afastar as docas para ~1 m.

Se nada disso bastar, o espaçamento deve ser revisto com o trio.

**Ensaio na simulação (02/12).** O `maze.yaml` passou a ter as docas a 0,5 m, como no laboratório: primeiro soltas no meio do salão, depois **encostadas na parede**, em (−0,5; 0,6), (0; 0,6) e (0,5; 0,6), voltadas para o norte. Alvos sorteados.

| Rodada | Resultado | O que mostrou |
| --- | --- | --- |
| b (semente 169) | Interrompida | Sem ponto de saída, o `robot1` bateu no `robot2` e o tirou da doca |
| c (semente 990) | `FIM valido=False`, 3 de 4 | A saída em fila funcionou (12 s por robô). O `Dock` do `robot2` foi cancelado pela Create 3 e ficou preso ("already running"); o `robot1` esperou a vez e acoplou 22 s depois do prazo. Daí a espera no ponto de saída e a fila no prazo |
| **d (semente 544)** | **`FIM valido=True`, 4 de 4, 88 s de sobra** | Saída um por vez; volta com espera no ponto de saída; `Dock` um por vez (`robot1` 451,7 s, `robot2` 497,4 s, `robot3` 511,9 s); nenhuma batida nem recusa da Create 3. Logs: `logs/rodada-02-12-d.txt` |

| curtas, salão | 1 válida, 1 inválida | O `robot2` voltou pelo outro lado da fileira; o Nav2 traçou o caminho **através das docas** (baixas, invisíveis ao lidar) e ele ficou batendo de ré na própria doca por 3 min |
| **bateria, parede** | **3 de 3 rodadas curtas válidas** (`--limite 150`) | 9 saídas e 9 acoplamentos sem falha: saída ~12 s por robô, `Dock` ~11–14 s. Logs `logs/docas-parede-*.txt` |
| **vigia, parede** | **Os três acoplados sem o coordenador** | `kill -9` no coordenador aos 122,6 s; os três vigias assumiram 15 s depois e acoplaram (`robot1`, depois `robot3` e `robot2`). Logs `logs/vigia-teste.txt`, `logs/vigia-robot*-20261202-160911.log` |

**Conclusões para o laboratório:**
- As docas devem ficar **encostadas na parede**, com a frente livre, para ninguém passar por trás.
- As filas de saída e de chegada e o ponto de espera a 1,2 m resolveram, na simulação, o espaçamento de 0,5 m.
- Falta medir o infravermelho real ([plano acima](#docas-coladas-no-laboratório-05-m)).
- Uma Create 3 simulada com `Dock` preso só volta reiniciando a simulação.

### Vigia por robô

Cada robô tem um processo `missao/vigia.py`, independente do coordenador e da LLM. Enquanto o coordenador publica `/missao/estado` (1 Hz), o vigia só observa. Ele assume a volta se o estado sumir em duas checagens de 15 s (30 s) ou se o prazo encostar:
1. vai ao ponto de espera;
2. com docas coladas, espera os vizinhos de nome menor acoplarem;
3. vai à aproximação e manda o `Dock`, com até 3 tentativas.

A busca não continua sem o coordenador; o vigia garante a validade da rodada, que exige os três acoplados.
- **Simulação:** o `rodada.sh` sobe um vigia por robô (`logs/vigia-<robô>-<data>.log`). Se o coordenador cair, o script espera os vigias acoplarem (até 10 min).
- **Laboratório:** rode em cada robô `python3 missao/vigia.py missao/config/lab.yaml robotN`, com o mesmo `ROS_DOMAIN_ID`. Ele precisa só do Nav2 e da doca do próprio robô e do `/missao/estado`.

As docas do `maze` estavam a 2,5 m (robot1 em (0, 0), robot2 em (−2,5; 0) e robot3 em (2,0; −1,5)). A 0,96 m, uma rodada de 01/12 falhou no acoplamento; a causa era o sucesso falso do Nav2, e não o espaçamento (E5).

### Comandos do operador durante a missão

O `falar.sh` aceita, depois de a missão começar, ordens de movimento, perguntas de estado e pedidos novos. Ordens de movimento (ir, doca, parar) e perguntas de estado **não esperam a LLM**: o código as interpreta (`missao/ordem.py`) e age na hora, em qualquer fase de trabalho do robô. Depois, a LLM recebe o motivo `já executado por ordem do operador: …` e replaneja os outros robôs; ela não pode desfazer a ordem. **Desde 15/12** ([ADR-002](../decisoes/ADR-002-comandos-codigo-antes-da-llm.md), [registro](../registros/2026-12-15-comandos-fim-a-fim/README.md)), a frase que as regras não reconhecem passa antes pelo **classificador da LLM** (`llm.classificar_comando`): ele devolve uma intenção de uma lista fechada (remover, pedido novo, ir, doca, parar, estado, fora do catálogo, `outro`), e o código confere e executa como se fosse uma regra. Um lugar que a frase não cita vira recusa. Só o `outro` (frases livres, "por que…", mudanças de plano) vai ao orquestrador. **Desde 18/12:** uma ordem de ir a um lugar que não existe ("vá para o teatro") é recusada pelo código, sem a LLM: `Não há lugar chamado "teatro". Lugares conhecidos: …`. Se o classificador estoura o tempo (10 s), a resposta vem na hora ("A LLM não respondeu em 10 s e nada mudou. Repita a frase…"), sem passar pelo orquestrador, que também usa a LLM. Medido em 15/12: 96,6 % das frases no estilo do Victor, até 3,2 s no notebook.

```bash
./scripts/falar.sh 'mande robô 2 para a doca'                       # mesmo no meio de uma busca ou confirmação
./scripts/falar.sh 'voltem para as docas'                           # todos
./scripts/falar.sh 'robot3, pare'                                   # 'parem todos' também vale
./scripts/falar.sh 'robot1, onde você está?'                        # estado real: fase, posição, rota, tempo até a doca
./scripts/falar.sh 'quanto tempo falta?'                            # todos os robôs, tempo restante e objetos
./scripts/falar.sh 'robot1, onde está você? vá para a doca'         # responde e depois manda
./scripts/falar.sh 'robot1, pare tudo e vá até o ponto_leste'      # lugar cadastrado
./scripts/falar.sh 'robot1 e robot2, vão até x=3 y=0'               # coordenadas, se em área livre
./scripts/falar.sh 'mande dois robôs para o ponto_noroeste'         # os de menor custo; 'todos' também vale
./scripts/falar.sh 'robot1, cancele a ordem'                        # volta à operação
./scripts/falar.sh 'procure também a caneca'                        # pedido novo
./scripts/falar.sh 'busque a bola com dois robôs no ponto_leste'    # quantidade e pista de lugar
./scripts/falar.sh 'troque a garrafa pela caneca'                   # missão com 4 objetos
```

- **Doca e parar.** "Mande robô 2 para a doca" vale em qualquer fase de trabalho (buscando, confirmando, cumprindo ordem, parado; se estiver saindo da doca, volta assim que sair). Uma confirmação interrompida volta a `localizado`, sem penalizar o robô. Sem robô citado, só vale no plural ("voltem", "parem", "todos"). O robô mandado à doca fica marcado (`ordem_do_operador: doca` no contexto da LLM) e a validação recusa mandá-lo de volta à busca.
- **Perguntas de estado** ("onde", "o que está fazendo", "quanto falta", "status") são respondidas pelo código com a pose do AMCL, a fase, a rota e o tempo até a doca, sem inventar. Perguntas de outro tipo ("por que…") vão à LLM, e as ações que ela devolver são descartadas.
- **Ordem de movimento.** O robô larga a tarefa, vai ao destino e **guarda a rota** (área, fila e foco). Retoma a rota ao chegar, ao cancelar, ao falhar ou ao passar de `2 × estimativa + 30 s`. **A ordem do operador é a mais importante (02/12):** vale também para quem volta à doca, e com todos os objetos concluídos o robô fica no destino esperando nova ordem ("volte para a doca"). A LLM não move um robô retido pelo operador. O destino pode ser **um objeto já encontrado ou avistado** ("robot1, vá até a mochila"): o robô vai a um ponto livre de onde o vê (`logica.pose_para_ver`), não em cima dele. Uma confirmação interrompida volta a `localizado`, sem penalizar o robô. A ordem é recusada, com o motivo, se o robô estiver saindo, na doca, acoplando ou em falha, se o objeto ainda não foi encontrado ou se o destino não existir. Um robô que confirma não é movido por ordem de quantidade.
- **Lugares.** Ficam em `missao/config/maze-lugares.yaml` e, no laboratório, em `lab-lugares.yaml`, um por setor e com o nome dele (chave `lugares:` do YAML da missão). O coordenador recusa iniciar se uma pose estiver fora do mapa, em obstáculo, sem a folga do robô ou inalcançável das docas. Coordenadas ditas na frase passam pela mesma validação: por exemplo, `x=3 y=5` é recusado no `maze` por estar perto demais de um obstáculo.
- **Pedido novo.** O objeto entra na missão sem reiniciá-la. Se algum robô já o tinha **avistado** (o coordenador guarda a observação de qualquer item do catálogo, mesmo fora do pedido), ele entra como `localizado` e outro robô vai confirmar. Senão, um robô, o de menor custo, é redirecionado à área mais próxima com pontos sem visita (ou dois ou mais, se o operador disser; ou à área mais perto do lugar indicado), e depois retoma a rota antiga. Os outros robôs não mudam de tarefa. O limite é de 4 objetos: com a missão cheia, o objeto novo só entra se o operador disser qual objeto **ainda não encontrado** sai.
- **Registro.** `logs/missao-*.jsonl` ganha `ordem_recebida`, `ordem_aceita`, `ordem_recusada`, `ordem_concluida`, `ordem_cancelada`, `ordem_falhou`, `ordem_expirada`, `ordem_abandonada`, `confirmacao_devolvida`, `avistado`, `pedido_acrescentado`, `pedido_recusado`, `objeto_substituido` e `busca_redirecionada`.
- **Verificação.** Coberto por testes com executores falsos (`missao/test_ordem.py`). A ordem "vá até" foi exercitada no Gazebo em 01/12 (rodada 4 do BUILD_REPORT); pedido novo e avistamentos, ainda não. Para a simulação, `bola` e `caneca` agora existem em `maze.yaml` (`simulacao.alvos`) e servem aos pedidos novos. Especificação em `specs/visao-ordem/`.

## Comparar estratégias e parâmetros sem Gazebo

Cada rodada no Gazebo leva cerca de 8 min de parede no notebook na configuração rápida. O avaliador roda o mesmo ciclo de decisão com uma cinemática simples: os robôs andam pelo caminho mais curto do mapa a velocidade fixa e veem um alvo ao alcance, no campo de visão e com visada. Os alvos são sorteados por cenário. Serve para comparar escolhas antes de confirmar a melhor no Gazebo.

```bash
docker run --rm --user "$(id -u):$(id -g)" -e PYTHONDONTWRITEBYTECODE=1 -v "$PWD:/work" -w /work \
  isac-tb4:humble python3 missao/avaliar.py missao/config/maze.yaml --cenarios 30
```

Troque `--velocidade`, `--acoplar`, `--limite` ou `--alvos`, ou mude `alcance` e `campo_visao` no YAML, para ver o efeito no número de objetos concluídos e na sobra de tempo. Leva cerca de 3 s por cenário e estratégia, mais 25 s de preparo.

## Comparar modelos de LLM

Com `scripts/llm.sh` no ar, rode `python3 missao/testar_llm.py missao/config/maze.yaml --saida logs/llm-<modelo>.json` no container. Para trocar o modelo, encerre o servidor e suba de novo com `ISAC_LLM_MODELO=<repositório>:<quantização> ./scripts/llm.sh`. O primeiro uso baixa os pesos para o volume `isac-llama-cache`.

## Orquestração pela LLM (atualizado em 01/12/2026)

**Objetivo.** A LLM central orquestra a busca como um todo: a cobertura do mapa, a rota de cada TurtleBot e o trabalho conjunto. Ela também atende o operador a qualquer momento ("robot1, onde você está? vá para a doca", "voltem para as docas"). `estrategia: llm` é o padrão em `maze.yaml` e `lab.yaml`.

### Arquitetura em três níveis

| Nível | Quem | O que faz |
| --- | --- | --- |
| Missão inteira | **Orquestrador (LLM)**, `missao/orquestrador.py` | Recebe o estado global: pedido original, tempo restante, cobertura, objetos, cada robô com rota, foco, tempo para terminar a área e para voltar, e o **plano conjunto sugerido**. Decide com ações em JSON |
| Plano conjunto | **Planejador** (ferramenta da LLM), `planejar_rotas` | Rotas de áreas para os três robôs que cobrem o máximo de pontos sem visita no prazo (ida, áreas, volta e acoplamento, com margem), com o menor tempo total e sem dois robôs na mesma área. Sugere também o melhor confirmador de cada objeto localizado |
| Cada robô | **Agente do robô**, `missao/ciclo.py` + `logica.py` | Segue a rota: escolhe o próximo ponto preferindo a área atual, depois as seguintes da rota, e por fim qualquer ponto perto. Nunca fica parado esperando a LLM. Confirma, volta e acopla, e relata eventos |

**Ações da LLM** (gramática restrita pelo estado: só entram objetos confirmáveis agora e áreas com pontos por visitar):

| Ação | Efeito |
| --- | --- |
| `seguir_plano(todos)` | Aprova o plano conjunto do planejador (rotas e confirmações). Decisão padrão |
| `planejar(robô, rota, foco)` | Rota de áreas para o resto da missão. `foco: forte` concentra o robô na rota; para usar só com motivo (pista, ordem, área provável) |
| `buscar(robô, área)` | Só uma área |
| `confirmar(robô, objeto)` | Outro robô vai conferir um objeto localizado |
| `voltar(robô/todos)`, `parar(robô/todos)` | Retorno e parada decididos pela LLM (prazo apertado, objetos concluídos, comando em frase livre). Doca e parar ditos de forma direta já são cumpridos pelo código |

**Menos erros (02/12, à noite).** Cada objeto localizado traz `pode_confirmar` (robôs aptos, do mais perto ao mais longe), e cada robô traz `areas_que_cabem` quando alguma área deixou de caber no prazo. Ação que envelheceu durante a consulta (objeto já concluído, área esgotada) é registrada como `acao_obsoleta`, separada de `acao_recusada`. No avaliador, os erros reais caíram de 4,4 para 1,5 por cenário (3,75 objetos nos dois casos). Análise em [arquitetura](../../entregaveis/2-diagrama/README.md#a-llm-coordena-de-fato).

**Contexto enxuto (02/12).** A mensagem tem duas partes: `MISSAO` (pedido, objetos, áreas; muda raramente) e `ESTADO` (o resto, com os motivos no fim), em JSON compacto e sem campos nulos. Como o prompt de sistema e a parte `MISSAO` se repetem, o `llama-server` reaproveita esse prefixo do cache e só processa o estado. Sem comando do operador, o campo `resposta` vem vazio (ninguém o lê). Medido no mesmo estado de missão, Qwen3.5-4B Q4_K_M:

| Onde | Antes | Depois |
| --- | --- | --- |
| GPU do notebook (Radeon 680M, Vulkan) | 8,2 s (954 tokens novos + 70 de saída) | **4,9 s** (516 + 43) |
| CPU, 4 threads, sem simulação | 31 s (954 + 117–164) | **15 s** (516 + 43) |
| CPU, 8 threads, sem simulação | — | 12 s |

Na CPU, o gargalo é ler o prompt (~45 tokens/s com 4 threads). Com a simulação e as câmeras disputando a CPU, os 40–60 s vistos em 01/12 no outro PC vêm daí. **Use a GPU** (`ISAC_LLM_GPU=1 ./scripts/llm.sh`, que serve a qualquer placa com Vulkan, inclusive Intel integrada) ou rode a LLM em outra máquina da rede (`ISAC_LLM_URL`).

**Latência no PC do laboratório (10/12).** Na GPU Arc do PC do laboratório o gargalo é o contrário do da CPU: ler é rápido (259 tokens/s) e escrever é lento (~10,5 tokens/s). Por isso, desde 10/12:
- a resposta vem em JSON numa linha, sem espaços nem campos vazios (48 → 22 tokens);
- a `MISSAO` vai no fim da mensagem de sistema, e a mensagem do usuário leva só o `ESTADO`. Com o Qwen3.5 (modelo híbrido), o `llama-server` só reaproveita o cache até o início da mensagem do usuário;
- antes de a missão começar, uma chamada aquece o cache com a mensagem de sistema (evento `llm_aquecida`);
- o esquema só oferece `confirmar` quando outro robô pode confirmar, e no máximo uma ação por robô.

Resultado: 8,0 → 5,0 s por decisão (mediana) e 1ª decisão a frio 8,4 → 3,6 s, com a mesma qualidade no avaliador e no `testar_llm.py`. Cada `decisao_llm` do registro traz `prompt_n`, `prompt_ms`, `gerados` e `geracao_ms`; o `missao/medir_llm.py` resume. Detalhes em [latência da LLM](../registros/2026-12-10-latencia-llm/README.md).

**Quando a LLM é consultada:** no início, a cada objeto localizado ou concluído, quando um robô termina a rota, a cada 60 s e a cada comando do operador. Os motivos de uma consulta que falhou voltam para a fila. A latência de cada decisão fica no registro (`segundos`).

**Garantias do código:** validação de cada ação, prazo de retorno, fila de docas, ordens do operador (doca, parar, ir) cumpridas na hora e perguntas de estado respondidas pelo código. Robô que falhou ao confirmar um objeto não recebe o mesmo objeto de novo. Sem decisão da LLM, os agentes seguem buscando, e a confirmação sem dono passa à regra de reserva após 25 s.

### O que as medições mostraram (avaliador, `maze`, 8 a 30 cenários)

| Comparação | Resultado | Conclusão |
| --- | --- | --- |
| Áreas inteiras e exclusivas por robô (1ª versão do plano) contra gulosa ponto a ponto | 2,60 contra 3,87 objetos | Robô sem área livre voltava cedo à doca (um voltou aos 255 s de 600). Áreas viraram **preferência**, não cerca |
| Força da preferência (penalidade fora da rota de 90 s até 0 s) | 3,60 → 3,83 objetos à medida que a preferência enfraquece | Com objetos sorteados uniformemente, a geometria pura favorece a varredura próxima e espalhada. Padrão: preferência fraca; foco forte só com motivo |
| Plano (sem LLM) contra gulosa, 30 cenários | 3,80 contra 3,87 objetos; cobertura 84% contra 81% | Equivalentes; o plano organiza a frota sem perder eficiência |
| LLM remontando o plano a cada consulta, 8 cenários | 3,12 contra 3,62 do plano; 4,2 ações recusadas por cenário | O modelo de 4B decide pior que a própria ferramenta e repete ações impossíveis. Resposta: gramática restrita e a ação `seguir_plano` |
| LLM com pista no pedido ("a garrafa deve estar na área X") | Objeto da pista concluído em 182 s, contra 213 s do plano; todos os 4 objetos em 4 de 8 cenários, contra 1 sem pista | A LLM usa a pista. É aí que ela agrega: informação semântica que o planejador não tem |
| LLM com `seguir_plano`, 8 cenários | 2,38 objetos; robôs voltaram com 212 s de sobra | O modelo leu o tempo errado e mandou todos voltarem com 323 s restantes. Resposta: `voltar` e `parar` só entram no esquema com ordem do operador, todos concluídos ou prazo apertado; `foco: forte` só no início ou com comando |
| **LLM com `seguir_plano` e esquema restrito por contexto**, 8 cenários | Sem pista: 3,50 objetos, cobertura 87%. Com pista: **3,62 objetos (igual ao plano), cobertura 92% (plano 88%)** | Com a gramática restrita, a LLM de 4B orquestra tão bem quanto a própria ferramenta e cobre mais com pista. No `maze`, sem semântica, ela não supera o planejador; o ganho esperado está nas áreas nomeadas do laboratório e nos comandos do operador. Ainda há ~3,9 ações recusadas por cenário |

Para repetir: `ISAC_LLM_GPU=1 ./scripts/llm.sh` e, num container na rede `isac`, `python3 missao/avaliar.py missao/config/maze.yaml --cenarios 8 --estrategias plano llm [--pista]`. Com a LLM, cada cenário leva cerca de 2 min.
