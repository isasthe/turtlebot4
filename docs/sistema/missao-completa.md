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
- **Volta à doca (decisão de 02/12):** o robô só volta por **ordem do operador** ou quando **todos os objetos estão concluídos**. O prazo não manda mais voltar nem barra tarefa (`logica.cabe` sempre aceita); ele continua no registro (tempo restante, `fim valido`). Sem pontos por visitar e com objetos pendentes, o robô para (`parado`) e espera ordem. Com tudo concluído, quem o operador segura (ordem ou "pare") não volta sozinho. Antes de 02/12, o robô cuja volta encostava no prazo era chamado de volta.
- **Docas:** ao voltar, o robô só inicia o `Dock` a até 0,5 m da pose de aproximação e quando nenhum outro está acoplando numa doca a menos de `acoplamento.docas_vizinhas` (3 m no `maze.yaml` e no `lab.yaml`, porque no laboratório as docas ficam próximas). Se o Nav2 der a volta por cumprida com o robô longe, a meta é reenviada (`chegada_falsa`). Se o `Dock` falhar, o coordenador cancela qualquer `Dock` que tenha ficado rodando na Create 3, espera 5 s (15 s se a Create 3 recusou por "already running"), volta à pose de aproximação e tenta de novo, até 3 vezes. Robô acoplado a mais de 0,5 m da própria doca gera o evento `doca_trocada`. Falhas de busca não contam nessas tentativas. Um ponto de busca que aborta duas vezes sai da busca.
- **LLM:** interpreta o pedido e orquestra: busca, confirmação, retorno e respostas ao operador, com ações validadas pelo código. Sem resposta em 20 s, vale a regra de reserva. Sem servidor, a escolha dos alvos usa palavras do pedido e o registro indica `regra`.

## Rodar na simulação

Na raiz de Isac, um comando por etapa, no estilo dos scripts de Vidal. A simulação e a LLM ficam em segundo plano, numa rede Docker própria (`isac`), sem depender do Wi-Fi do notebook.

**Antes da primeira rodada** (e sempre que `docker/Dockerfile` mudar, como em 02/12 com o YOLOE):

```bash
./scripts/build.sh          # reconstrói a imagem isac-tb4:humble (PyTorch CPU + YOLOE, alguns minutos)
./scripts/check.sh          # confere a imagem
./scripts/baixar_visao.sh   # uma vez: modelos do Gazebo Fuel e pesos do YOLOE, para .cache/
```

Para saber se a imagem está velha: `docker images isac-tb4:humble` mostra a data; compare com `git log -1 --format=%ad -- docker/Dockerfile`.

**Desempenho:** rode **na tomada**, com o perfil de energia em desempenho (`powerprofilesctl set performance`; confira com `powerprofilesctl get`, porque o modo de economia, `power-saver`, às vezes fica ligado mesmo na tomada), e feche o que não precisa (VS Code, navegador). Em 03/12, à noite, em `power-saver` e com a memória cheia (11 de 12 GB, 1,5 GB em swap), a simulação rodou a 33% do tempo real, e o YOLOE levou ~515 ms por imagem (contra ~150 ms medidos antes). Na bateria, em 03/12, a CPU ficou a ~1,6 GHz de 4,8 GHz e a memória (12 GB) começou a usar swap, e a simulação ficou muito lenta. Sem tomada, use `--sem-janela` (Gazebo sem janela; o RViz continua) ou `--sem-visao` (sem câmeras nem YOLOE). `./scripts/estado.sh` mostra a velocidade em relação ao tempo real: na tomada, ficava entre 75% e 96%.

Medido em 03/12, na tomada e em desempenho, com a simulação a 43% do tempo real: a percepção (YOLOE) ocupava ~3,7 núcleos, o Gazebo ~1,35, cada vigia ~0,2 (assinando o `/clock` à toa) e a memória ficou com ~0,6 GB livres. Daí o YOLOE a 1 quadro/s por robô e os vigias no relógio comum. Se ainda ficar abaixo de ~60%, as próximas alavancas são as threads do YOLOE (`percepcao.yoloe.threads`, hoje 4) e o tamanho da imagem (`imgsz`, hoje 640), sabendo que imagens menores reconheceram pior os objetos do Fuel.

**A cada rodada:**

```bash
./scripts/subir.sh --lidar-hz 10 --create3-hz 10      # LLM + Gazebo + 3 robôs prontos, ~1 min
./scripts/rodada.sh 'Encontre o hidrante vermelho, a caixa de papelão marrom, o extintor vermelho e o cone de sinalização'
./scripts/estado.sh                                   # o que está no ar, velocidade da simulação, missão
./scripts/descer.sh                                   # encerra a simulação (--tudo encerra também a LLM)
```

O `subir.sh` sobe o servidor da LLM, se não estiver no ar (na GPU, quando houver uma; `ISAC_LLM_GPU=0` força a CPU), e abre o Gazebo e o RViz. As câmeras e o YOLOE vêm ligados por padrão; `--sem-visao` (no `subir.sh` e no `rodada.sh`) volta à percepção simulada. Depois espera o AMCL e o controle de rodas dos três. Se um robô travar na subida com `Aborting bringup`, ele ativa os nós que faltaram e confere de novo. Na primeira vez, a LLM baixa o Qwen3.5-4B (cerca de 2,7 GB).

O `subir.sh` lê as docas de `missao/config/maze.yaml` (`robos:`) e cria os robôs nessas poses; para ensaiar outro arranjo, mude só o YAML.

**Pedido e catálogo:** o pedido precisa citar objetos do `catalogo` do YAML. No `maze.yaml` (padrão, YOLOE sobre os objetos do Gazebo Fuel) são **hidrante, caixa de papelão, extintor e cone**. O pedido antigo (garrafa, caixa vermelha, mochila, cone) vale só com `--detector hsv`, que usa as primitivas de `maze-primitivas.yaml`. Com o catálogo errado, a missão sai com menos objetos: o pedido antigo no modo padrão vira só caixa e cone.

**Fim da rodada (decisão de 02/12):** sem volta automática por prazo, a rodada só termina quando os três acoplam. Com todos os objetos concluídos, eles voltam sozinhos. **Se faltar objeto, mande `./scripts/falar.sh 'voltem para as docas'` com folga antes dos 10 min** (a volta e o acoplamento em fila levam ~1,5–2 min). Senão os robôs ficam parados esperando, e a rodada não acaba nem é válida.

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

Cada robô tem um processo `missao/vigia.py`, independente do coordenador e da LLM. Enquanto o coordenador publica `/missao/estado` (1 Hz), o vigia só observa. Ele assume a volta se o estado sumir por 15 s ou se o prazo encostar:
1. vai ao ponto de espera;
2. com docas coladas, espera os vizinhos de nome menor acoplarem;
3. vai à aproximação e manda o `Dock`, com até 3 tentativas.

A busca não continua sem o coordenador; o vigia garante a validade da rodada, que exige os três acoplados.
- **Simulação:** o `rodada.sh` sobe um vigia por robô (`logs/vigia-<robô>-<data>.log`). Se o coordenador cair, o script espera os vigias acoplarem (até 10 min).
- **Laboratório:** rode em cada robô `python3 missao/vigia.py missao/config/lab.yaml robotN`, com o mesmo `ROS_DOMAIN_ID`. Ele precisa só do Nav2 e da doca do próprio robô e do `/missao/estado`.

As docas do `maze` estavam a 2,5 m (robot1 em (0, 0), robot2 em (−2,5; 0) e robot3 em (2,0; −1,5)). A 0,96 m, uma rodada de 01/12 falhou no acoplamento; a causa era o sucesso falso do Nav2, e não o espaçamento (E5).

As taxas `--lidar-hz 10 --create3-hz 10` deixam a simulação perto do tempo real. Elas mudam só a frequência dos sensores simulados: o lidar principal (oficial 62 Hz; o RPLIDAR A1 real gira a 5,5–10 Hz) e os 11 sensores de desnível e infravermelho de cada Create 3 (oficial 62 Hz), que eram o maior custo da simulação. Sem as opções, valem os valores oficiais. Outras opções: `--sem-janela` (Gazebo só com o servidor), `--passo 0.006` (passo da física) e `--sem-llm`.

O `rodada.sh` prepara a frota (pose da doca no AMCL e Nav2 ativo), liga a percepção simulada e roda o coordenador. A percepção simulada coloca os cilindros coloridos no Gazebo em **posições sorteadas** a cada rodada: células alcançáveis, a mais de 1,5 m das docas e a mais de 1 m entre si. A semente fica no log e em `logs/alvos-<data>.json`; `--semente N` repete um sorteio e `--alvos-fixos` usa as posições de `simulacao.alvos`. A rodada termina sozinha quando os três acoplam, com a linha `FIM valido=…`. O registro na tela também vai para `logs/missao-rodada-<data>.log`. Opções depois do pedido: `--estrategia proxima|gulosa|particao`, `--limite <s>` e `--sem-llm`.

No RViz, a camada **Missão** mostra os pontos não visitados em azul e os visitados em cinza, o destino de cada robô em rosa, e os objetos em amarelo (localizado), laranja (em confirmação) ou verde (concluído). Também mostra a fase de cada robô e o tempo restante.

Para conferir as docas sem a missão, rode `docker exec -it isac-sim /ros_entrypoint.sh bash missao/testar_docas.sh missao/config/maze.yaml 3`. São ciclos de undock → aproximação → dock nos três, com tempos. O mesmo script serve no laboratório, com um robô por vez.

Para guardar uma imagem do RViz: `docker exec isac-sim python3 /work/scripts/capturar_janela.py RViz /work/logs/rviz.png`. A captura do Gazebo sai com a cena 3D preta, porque o X11 não copia a área OpenGL. Para o vídeo, use a gravação de tela do Ubuntu (tecla Print Screen).

### Comandos do operador durante a missão

O `falar.sh` aceita, depois de a missão começar, ordens de movimento, perguntas de estado e pedidos novos. Ordens de movimento (ir, doca, parar) e perguntas de estado **não esperam a LLM**: o código as interpreta (`missao/ordem.py`) e age na hora, em qualquer fase de trabalho do robô. Depois, a LLM recebe o motivo `já executado por ordem do operador: …` e replaneja os outros robôs; ela não pode desfazer a ordem. O restante (frases livres, "por que…", mudanças de plano) continua indo ao orquestrador.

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
- **Lugares.** Ficam em `missao/config/maze-lugares.yaml` (chave `lugares:` do YAML da missão). O coordenador recusa iniciar se uma pose estiver fora do mapa, em obstáculo, sem a folga do robô ou inalcançável das docas. Coordenadas ditas na frase passam pela mesma validação: por exemplo, `x=3 y=5` é recusado no `maze` por estar perto demais de um obstáculo.
- **Pedido novo.** O objeto entra na missão sem reiniciá-la. Se algum robô já o tinha **avistado** (o coordenador guarda a observação de qualquer item do catálogo, mesmo fora do pedido), ele entra como `localizado` e outro robô vai confirmar. Senão, um robô, o de menor custo, é redirecionado à área mais próxima com pontos sem visita (ou dois ou mais, se o operador disser; ou à área mais perto do lugar indicado), e depois retoma a rota antiga. Os outros robôs não mudam de tarefa. O limite é de 4 objetos: com a missão cheia, o objeto novo só entra se o operador disser qual objeto **ainda não encontrado** sai.
- **Registro.** `logs/missao-*.jsonl` ganha `ordem_recebida`, `ordem_aceita`, `ordem_recusada`, `ordem_concluida`, `ordem_cancelada`, `ordem_falhou`, `ordem_expirada`, `ordem_abandonada`, `confirmacao_devolvida`, `avistado`, `pedido_acrescentado`, `pedido_recusado`, `objeto_substituido` e `busca_redirecionada`.
- **Verificação.** Coberto por testes com executores falsos (`missao/test_ordem.py`). A ordem "vá até" foi exercitada no Gazebo em 01/12 (rodada 4 do [BUILD_REPORT](../registros/2026-12-01-spec-visao-e-ordem/BUILD_REPORT.md)); pedido novo e avistamentos, ainda não. Para a simulação, `bola` e `caneca` agora existem em `maze.yaml` (`simulacao.alvos`) e servem aos pedidos novos. Especificação em [`specs/visao-ordem/`](../registros/2026-12-01-spec-visao-e-ordem/ORDEM.md).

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
3. No laboratório: [rede e docas da frota](../laboratorio/rede-e-docas-da-frota.md), com `missao/testar_docas.sh` para medir as docas de cada robô.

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

**Menos erros (02/12, à noite).** Cada objeto localizado traz `pode_confirmar` (robôs aptos, do mais perto ao mais longe), e cada robô traz `areas_que_cabem` quando alguma área deixou de caber no prazo. Ação que envelheceu durante a consulta (objeto já concluído, área esgotada) é registrada como `acao_obsoleta`, separada de `acao_recusada`. No avaliador, os erros reais caíram de 4,4 para 1,5 por cenário (3,75 objetos nos dois casos). Análise em [arquitetura](arquitetura.md#a-llm-coordena-de-fato).

**Contexto enxuto (02/12).** A mensagem tem duas partes: `MISSAO` (pedido, objetos, áreas; muda raramente) e `ESTADO` (o resto, com os motivos no fim), em JSON compacto e sem campos nulos. Como o prompt de sistema e a parte `MISSAO` se repetem, o `llama-server` reaproveita esse prefixo do cache e só processa o estado. Sem comando do operador, o campo `resposta` vem vazio (ninguém o lê). Medido no mesmo estado de missão, Qwen3.5-4B Q4_K_M:

| Onde | Antes | Depois |
| --- | --- | --- |
| GPU do notebook (Radeon 680M, Vulkan) | 8,2 s (954 tokens novos + 70 de saída) | **4,9 s** (516 + 43) |
| CPU, 4 threads, sem simulação | 31 s (954 + 117–164) | **15 s** (516 + 43) |
| CPU, 8 threads, sem simulação | — | 12 s |

Na CPU, o gargalo é ler o prompt (~45 tokens/s com 4 threads). Com a simulação e as câmeras disputando a CPU, os 40–60 s vistos em 01/12 no outro PC vêm daí. **Use a GPU** (`ISAC_LLM_GPU=1 ./scripts/llm.sh`, que serve a qualquer placa com Vulkan, inclusive Intel integrada) ou rode a LLM em outra máquina da rede (`ISAC_LLM_URL`).

**Quando a LLM é consultada:** no início, a cada objeto localizado ou concluído, quando um robô termina a rota, a cada 60 s e a cada comando do operador. Os motivos de uma consulta que falhou voltam para a fila. A latência de cada decisão fica no registro (`segundos`).

**Garantias do código:** validação de cada ação, prazo de retorno, fila de docas, ordens do operador (doca, parar, ir) cumpridas na hora e perguntas de estado respondidas pelo código. Robô que falhou ao confirmar um objeto não recebe o mesmo objeto de novo. Sem decisão da LLM, os agentes seguem buscando, e a confirmação sem dono passa à regra de reserva após 20 s.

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

### Rodada orquestrada no Gazebo em 01/12/2026

Versão atual (commit `18df27d`), `./scripts/subir.sh --lidar-hz 10 --create3-hz 10`, LLM na GPU. Registro em `logs/orq2-terminal.log`.

| Momento | O que aconteceu |
| --- | --- |
| 0–5 s | A LLM aprovou o plano conjunto (`seguir_plano`): 92 pontos em 522 s, todas as áreas |
| 19 → 46 s | Cone: localizado por `robot3`, confirmado por `robot1` (atribuído pela LLM) a 0,10 m |
| 27 s | Pergunta pelo `falar.sh`: a LLM tentou `parar(robot2)`, e o código descartou (`acoes_ignoradas`). O plano não mudou (O1 corrigido). O `falar.sh` mostrou a resposta certa (O2 corrigido). A resposta deu a área de cada robô, mas não as coordenadas, e inventou que o `robot2` estava "parado para atender" (O3 parcial, limite do modelo) |
| 71–103 s | Mochila e garrafa localizadas e confirmadas por outro robô (0,13 m e 0,38 m) |
| 413 s | A LLM mandou todos voltarem, com 187 s restantes. A ação estava disponível porque o limite de "prazo apertado" (volta + 3× a margem) era largo. A regra do código os chamaria perto de 490 s. **Ajustado** para volta + 1,5× a margem, ainda não exercitado no Gazebo |
| **480 s** | **`FIM valido=True`: 3 de 4 objetos, os três acoplados, 120 s de sobra.** A fila de docas funcionou. A caixa não foi achada (cobertura 76%) |

### Rodada orquestrada no Gazebo em 02/12/2026, com ordens do operador

Commit `abe7543`, imagem reconstruída (`eb10a11aaad1`), `./scripts/subir.sh --lidar-hz 10 --create3-hz 10`, LLM na GPU do notebook. Logs: `logs/rodada-02-12-a.txt`, `logs/missao-20261202-131100.jsonl`.

| t (s) | Evento |
| --- | --- |
| 278,8 | `falar.sh 'robot2, onde você está?'` → resposta do código na hora: "robot2: buscando em (−7,4; −7,6), rota sudoeste, ~68 s até a doca" |
| 279,9 | `falar.sh 'mande robô 2 para a doca'` → o `robot2` larga a busca e volta na hora |
| 280,9 | `falar.sh 'quanto tempo falta?'` → estado dos três, 319 s restantes e os objetos |
| 285,4 | A LLM recebe "já executado por ordem do operador" e replaneja `robot1` e `robot3` |
| 333,7 | `robot2` acoplado. Depois disso, a validação recusou 3 vezes a LLM tentando mandá-lo buscar de novo |
| 528,7–537,4 | Fila de docas: `robot1` espera o `robot3` acoplar (8,7 s) e acopla em seguida |
| **555,6** | **`FIM valido=True`: 3 de 4 objetos, os três acoplados, 44 s de sobra.** A caixa (área leste) não foi achada; cobertura de 81% |

Latência da LLM com o Gazebo aberto: 16 decisões, de 11 a 38 s (mediana ~13 s), **nenhum tempo esgotado**. Fora do Gazebo, na mesma GPU, são 4,9 s: o Gazebo divide a GPU e a CPU. Ações recusadas: 6, a maioria da LLM tentando dar tarefa ao robô mandado à doca ou pedindo a quem localizou que confirme o próprio achado. É limite do modelo de 4B, e a validação as barrou.

### Problemas da 1ª rodada orquestrada e situação

| # | Problema | Causa e situação |
| --- | --- | --- |
| O1 | Pergunta do operador virou ação | **Corrigido** (instruções e código descartam ações de pergunta). Coberto por teste |
| O2 | `falar.sh` mostrava a resposta de outra decisão | **Corrigido** (resposta indica o comando respondido) |
| O3 | Resposta à pergunta sem a posição | Parcial no Gazebo (01/12): veio a área, sem coordenadas, e com um detalhe inventado. Limite do modelo de 4B; uma saída é o código responder perguntas de estado (posição, fase, área) direto, sem LLM |
| O4 | Confirmação reatribuída ao mesmo robô várias vezes | **Causa:** a navegação até o ponto de verificação falhou (perto das docas), sem registro, e a reserva escolhia de novo o mesmo robô, o mais próximo. **Corrigido:** quem falha é excluído para aquele objeto, e a `reavaliacao` passa a ser gravada |
| O5 | Consulta expirada | **Causa:** sem limite, o cache de prompts do `llama-server` levou o servidor a 6,8 GB, até ele ser morto por falta de memória (visto no avaliador). **Corrigido:** `--cache-ram 512` no `scripts/llm.sh`; a memória ficou estável em ~950 MB |
| O6 / E10 | Meta de busca abortada logo depois de uma confirmação | **Causa:** cancelar a meta antiga e enviar a nova em seguida; o cancelamento chegava depois e abortava a nova. **Corrigido:** a meta nova substitui a anterior (preempção do Nav2) e o cancelamento só sai se nada a substituir |

### Para retomar

1. Repetir a rodada orquestrada no Gazebo com o limite de prazo ajustado, e gravá-la para fechar a semana 1: `./scripts/subir.sh --lidar-hz 10 --create3-hz 10`, LLM na GPU (`ISAC_LLM_GPU=1 ./scripts/llm.sh`), `./scripts/rodada.sh '…'`.
2. Testar um modelo maior para a orquestração (por exemplo Qwen3-8B) no avaliador, com os mesmos 8 cenários. O modelo de 4B é o gargalo de qualidade: ~3,9 ações recusadas por cenário, leituras erradas de tempo e respostas com detalhes inventados. No notebook com o Gazebo aberto pode faltar memória; no avaliador, sem Gazebo, cabe.
3. ~~Responder perguntas de estado direto pelo código~~: feito em 02/12, com doca e parar (ver [comandos do operador](#comandos-do-operador-durante-a-missão)).
4. Com o mapa do laboratório (sala e corredor): gerar pontos, **nomear as áreas com os lugares reais** e repetir o avaliador nesse mapa. Os nomes reais são o que permite à LLM raciocinar sobre onde cada objeto costuma estar.
5. O que falta para os robôs físicos e a visão está em [Da simulação para o mundo real](arquitetura.md#da-simulação-para-o-mundo-real).

## Passar para o laboratório

O coordenador fala apenas com interfaces oficiais do TurtleBot 4: `amcl_pose`, `navigate_to_pose`, `undock`, `dock` e `dock_status`, no namespace de cada robô. Essas interfaces são as mesmas no robô físico. Para a rodada real, faltam quatro coisas, nesta ordem:

1. **Rede.** Os três robôs vistos do mesmo PC, pelo [roteiro de rede da frota](../laboratorio/rede-e-docas-da-frota.md).
2. **Configuração do laboratório.** Copie `missao/config/maze.yaml` para `missao/config/lab.yaml`. Aponte `mapa` para `../../mapas/mapa_lab_novo.yaml`, troque `pontos` para `lab-pontos.yaml` e meça as docas no RViz com cada robô acoplado. Ajuste `velocidade` e `acoplar` com os tempos medidos no roteiro de rede. Remova a seção `simulacao`. Rode `python3 missao/gerar_pontos.py missao/config/lab.yaml` e confira a imagem gerada. O mapa do laboratório tem área não mapeada. Descarte pontos que caiam fora da sala.
3. **Percepção real.** Um nó que publique em `/missao/observacao` o mesmo JSON da percepção simulada, a partir da câmera de cada robô. O coordenador não muda.
4. **Rodada supervisionada.** `bash missao/preparar.sh missao/config/lab.yaml` com os três acoplados, depois o coordenador sem `use_sim_time`. Comece com `--limite 180` e um objeto, com uma pessoa por robô.
