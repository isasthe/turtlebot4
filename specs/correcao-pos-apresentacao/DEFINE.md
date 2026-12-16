# Define: requisitos da correção pós-apresentação

**Status:** Aprovado em 2026-12-14, com os ajustes do portão (ADR-001 no painel; ADR-002 com experimento) · **Data:** 2026-12-14 · **Brainstorm:** [BRAINSTORM.md](BRAINSTORM.md) · **Design:** [DESIGN.md](DESIGN.md)

Os números com † são propostas, a confirmar no portão ou pelas medidas M1 a M5 do [Brainstorm](BRAINSTORM.md#medidas-antes-de-decidir-os-números). Os critérios de visão (VP5) e de modelo (LL8) são critérios de decisão: dizem qual opção vira padrão.

## Escopo

**Dentro:**
- painel só com o mapa, as poses e a conversa;
- subida em um terminal com os mesmos comandos da simulação;
- tempo de iniciar a rodada;
- visão no PC como opção;
- comandos do operador (remover, recusar, responder);
- troca da LLM por medida;
- o que nós fazemos que derruba os robôs.

**Fora:** qualidade da busca e da confirmação (D11), distância entre robôs (B4), porta (C4), diagrama (G).

## Definições

| Termo | Significado |
|---|---|
| PC do laboratório | `NUC14RVK-B`, com a LLM no `llama.cpp` pela GPU Intel (Vulkan), como em `docs/laboratorio/pc-do-laboratorio.md` |
| Passos da subida | `container`, `llm`, e por robô: `nav2`, `visao` (só com `--visao robo`) e `conferencia` |
| Nav2 no ar (de um robô) | `ros2 lifecycle get` de `/robotN/amcl` e de `/robotN/bt_navigator` devolvendo `active` numa mesma consulta |
| Ambiente pronto | Linha `{"pronto": true}` no `logs/ambiente-*.jsonl` da última execução do `subir.sh --lab` |
| Iniciar a rodada | Executar `./scripts/rodada.sh '<pedido>'` com o ambiente pronto |
| Pedido aceito | Evento `inicio` no `.jsonl` da rodada |
| Fase em movimento | Fases `saindo`, `buscando`, `confirmando`, `retornando` e `em_ordem` em `/missao/estado`. `livre` fica de fora: o robô pode estar parado sem tarefa (ajuste do passo 1) |
| Idade da pose | Segundos, no relógio do painel, desde a última `amcl_pose` recebida do robô |
| Cartão de câmeras | A seção `#cameras` da página do painel |
| Catálogo | Chaves de `catalogo` no YAML da missão e as palavras listadas em cada uma (sinônimos) |
| Objeto fora do catálogo | Substantivo que segue um verbo de busca (lista `BUSCAR` de `missao/ordem.py`) e que não casa com o catálogo |
| Frase de remoção | Frase com um gatilho da lista `REMOVER` de `missao/ordem.py` (pelo menos: esqueça, pare/parem de procurar, pare/parem de buscar, não precisa, tire, remova, cancele a busca) e um objeto do catálogo |
| Objeto concluído | Objeto com estado `concluido` em `/missao/estado` |
| Apelido de lugar | Item da lista `apelidos` de um lugar em `missao/config/lab-lugares.yaml`, comparado sem acento e sem maiúsculas |
| Banco ampliado | Casos do `missao/testar_llm.py` mais as frases do Victor em 11/12 e variações de remover, recusar e lugar (pelo menos 30†). Gabarito por caso: intenção, objetos, robôs e lugar |
| Tamanho do modelo | Número de parâmetros declarado no nome do modelo |
| Processo nosso no robô | Processo na Raspberry cujo comando contém `isac_visao`, `no_camera.py` ou `carregar_modelo` |

## Painel (PA)

- **PA1** ONDE `--sem-cameras` estiver ativo, o nó do painel NÃO DEVE ter nenhuma assinatura de tópico do tipo `sensor_msgs/Image` ou `sensor_msgs/CompressedImage`.
- **PA2** ONDE `--sem-cameras` estiver ativo, a página NÃO DEVE mostrar o cartão de câmeras.
- **PA3** O `painel.sh` DEVE passar `--sem-cameras` ao painel quando `--cameras` não for informado.
- **PA4** O painel DEVE enviar à página, para cada robô listado, a pose no mapa e a idade da pose.
- **PA5** QUANDO a idade da pose de um robô passar de 3† s, ENQUANTO ele estiver numa fase em movimento, ENTÃO o painel DEVE enviar `pose_antiga: true` para esse robô, a linha dele na tabela DEVE ter a classe `robo-sem-pose`, e o mapa DEVE desenhá-lo cinza e tracejado.
- **PA6** QUANDO o ambiente ficar pronto com o painel aberto pelo `painel.sh` ENTÃO o coordenador DEVE estar assinando `/missao/comando` em até 30† s, sem outro comando do operador.
- **PA8** ENQUANTO nenhuma rodada estiver em andamento, o painel DEVE oferecer a escolha da visão (`pc` ou `robo`), e a rodada seguinte DEVE subir com a visão escolhida. A opção `robo` só fica disponível se o passo `visao` do robô estiver ✅.
- **PA7** QUANDO o `logs/ambiente-*.jsonl` receber `{"pronto": false}` ENTÃO o painel DEVE listar todos os passos ❌, cada um com o robô e o caminho do log.

## Comandos no terminal (CM)

- **CM1** O guia `como-rodar-real.md` DEVE levar de "PC e robôs ligados, robôs acoplados" até o pedido aceito com 2 comandos, num terminal: `./scripts/subir.sh --lab <robôs>` e `./scripts/rodada.sh '<pedido>'`.
- **CM2** O guia e as mensagens impressas pelos scripts NÃO DEVEM pedir ao operador que digite um comando `ssh`.
- **CM3** QUANDO o `subir.sh --lab` terminar ENTÃO ele DEVE ter impresso uma linha para cada passo da subida (por robô, nos passos por robô), com ✅ ou ❌, a duração em segundos inteiros e, no ❌, o caminho do log.
- **CM4** QUANDO o `subir.sh --lab` terminar ENTÃO o código de saída DEVE ser 0 se todos os passos forem ✅, e diferente de 0 caso contrário.
- **CM5** QUANDO o `subir.sh --lab` for rodado de novo, com os mesmos robôs e o ambiente pronto, ENTÃO os PIDs do container, do `llama-server` e do launch do Nav2 de cada robô NÃO DEVEM mudar.
- **CM6** QUANDO o `subir.sh --lab` for rodado de novo e o Nav2 de um só robô não estiver no ar ENTÃO ele DEVE reiniciar só o launch do Nav2 desse robô, sem mudar os PIDs dos outros.
- **CM7** QUANDO o operador apertar `Ctrl+C` no terminal onde rodou `rodada.sh` ENTÃO os processos `coordenador.py` e `vigia.py` DEVEM continuar no container, e o terminal DEVE imprimir os comandos `./scripts/rodada.sh --acompanhar` e `./scripts/descer.sh --rodada`.
- **CM8** QUANDO o operador rodar `./scripts/descer.sh --rodada` ENTÃO, em até 10† s, o `.jsonl` da rodada DEVE ter o evento `fim` ou `interrompida`, e não DEVE haver processo `coordenador.py` nem `vigia.py` no container.
- **CM9** O `painel.sh` DEVE preparar o ambiente chamando o `subir.sh --lab`.

## Subida (SB)

- **SB1** QUANDO o operador iniciar a rodada com até 3 robôs acoplados ENTÃO o pedido aceito DEVE ocorrer em até 60† s, contados do comando ao evento `inicio`, no pior de 3 execuções.
- **SB2** Toda chamada `ssh` ou `scp` dos scripts DEVE rodar dentro de `timeout` de no máximo 30† s e com `ConnectTimeout` de no máximo 5 s.
- **SB3** QUANDO o Nav2 de um robô não estiver no ar 120† s depois de iniciado ENTÃO o `subir.sh --lab` DEVE marcar ❌ o passo `nav2` desse robô.
- **SB4** O sistema DEVE gravar, em `logs/ambiente-*.jsonl`, o início, o fim e o resultado de cada passo da subida e da preparação da rodada, por robô.
- **SB5** SE um robô falhar num passo por robô ENTÃO o tempo total da subida dos outros robôs NÃO DEVE crescer mais de 5† s em relação a uma subida sem a falha.

## Visão no PC (VP)

- **VP1** ONDE `--visao pc` estiver ativo, o sistema DEVE publicar em `/missao/observacao` as observações de cada robô com os campos `robo`, `objeto`, `x`, `y`, `confianca` e `distancia`.
- **VP2** ONDE `--visao pc` estiver ativo, a subida NÃO DEVE copiar arquivos para os robôs nem iniciar processos neles.
- **VP3** ONDE `--visao robo` estiver ativo, o sistema DEVE passar nos testes de visão da `main` de 14/12.
- **VP4** QUANDO o `dock_status` de um robô passar a `is_docked: false` com `--visao pc` ENTÃO o PC DEVE receber pelo menos 5† quadros desse robô em `oakd/rgb/preview/image_raw/compressed` nos 10† s seguintes.
- **VP5** (decisão) `--visao pc` DEVE virar o padrão só se, na medida M1 (20† quadros por objeto, robô parado, objeto a 1,5 m da câmera, mesmas posições nos dois caminhos), a fração de quadros com detecção correta de bola, garrafa e cubo for maior ou igual à do caminho no robô, para cada objeto.

## Comandos do operador e LLM (LL)

- **LL1** QUANDO o operador citar, durante a rodada, um objeto fora do catálogo ENTÃO a resposta DEVE conter a palavra citada e os ids do catálogo, e o sistema NÃO DEVE mudar alvos, rotas ou ordens por causa dele.
- **LL2** QUANDO uma mesma frase tiver um objeto do catálogo e um fora dele ENTÃO o sistema DEVE aplicar o pedido do objeto do catálogo e recusar o outro, com as duas coisas citadas na resposta.
- **LL3** QUANDO o operador disser uma frase de remoção ENTÃO o sistema DEVE gravar o evento `alvo_removido` e tirar o objeto da lista de alvos antes de tratar o próximo comando, e a resposta DEVE citar o objeto removido.
- **LL4** SE o operador disser uma frase de remoção ENTÃO o sistema NÃO DEVE emitir ordem `parar` nem `cancelar` para nenhum robô.
- **LL5** QUANDO um robô estiver confirmando o objeto removido ENTÃO o sistema DEVE devolvê-lo à busca dos alvos restantes.
- **LL6** SE o objeto de uma frase de remoção for um objeto concluído ENTÃO o sistema DEVE mantê-lo concluído, e a resposta DEVE dizer que ele já foi encontrado.
- **LL7** QUANDO o sistema responder a uma ordem do operador ENTÃO a resposta DEVE citar cada ação aceita e cada ação recusada, esta com o motivo registrado no evento `acao_recusada`.
- **LL8** SE todas as ações de uma ordem forem recusadas ENTÃO a resposta DEVE começar com "Não fiz:".
- **LL9** QUANDO o operador citar um apelido de lugar ENTÃO o sistema DEVE usar o lugar dono do apelido.
- **LL10** SE dois lugares tiverem o mesmo apelido ENTÃO o coordenador NÃO DEVE iniciar, e a mensagem DEVE citar o apelido.
- **LL11** (decisão) O banco ampliado DEVE ser medido nos dois modos, `codigo-primeiro` (regras, depois a LLM) e `llm-primeiro` (a LLM classifica tudo, e o código verifica e entra como segunda opção). O modelo padrão do `llm.sh` DEVE ser o de menor tamanho entre os que acertarem pelo menos 95† % dos casos (gabarito inteiro igual), com mediana de até 3† s por comando no PC do laboratório (3 repetições, cache quente). Se nenhum atender, fica o Qwen3.5-4B.
- **LL13** (decisão, pedido do usuário) SE o modo `llm-primeiro` atender o LL11 com algum modelo ENTÃO ele DEVE virar o padrão. Caso contrário, fica o `codigo-primeiro`.
- **LL14** (decisão, 14/12, pedido do usuário: com a visão no PC, a CPU passa a ser dividida) O Qwen3.5-2B DEVE substituir o 4B como padrão do `scripts/llm.sh` se, com as mesmas sementes: (a) acertar pelo menos 9/10 pedidos iniciais (`testar_llm.py lab.yaml`); (b) acertar pelo menos 88,9 % dos comandos no `codigo-primeiro`; (c) no avaliador (`avaliar.py lab.yaml --estrategias plano llm`), concluir pelo menos 90† % dos objetos que o 4B concluir, com até 0,1† ação recusada por decisão a mais e mediana da decisão não maior que a do 4B; (d) com o YOLO do `no_pc.py` rodando a 15 quadros/s, o YOLO manter pelo menos 15 quadros/s e a LLM continuar dentro de (c). Caso contrário, fica o 4B. **Medido em 14/12: reprovado no (c)** (3,4 recusas por decisão contra 0,8); fica o 4B.
- **LL12** QUANDO o operador mandar um comando ENTÃO o `.jsonl` da rodada DEVE ter o evento `comando_interpretado`, com `intencao` (adicionar, remover, trocar, ir, parar, doca, cancelar, pergunta, fora_do_escopo, outro ou falha; `cancelar` e `outro` acrescentados no passo 2, em 14/12: "cancele a ordem" já existia, e `outro` é a ordem livre que vai ao orquestrador), `objetos`, `origem` (`codigo`, `llm` ou `falha`) e o texto final da resposta.

## Quedas dos robôs (QD)

- **QD1** ONDE `--visao pc` estiver ativo, durante a subida e a rodada NÃO DEVE haver processo nosso em nenhum robô.
- **QD2** A conferência dos robôs DEVE terminar em até 30† s com 3 robôs e DEVE criar no máximo um nó ROS por execução.
- **QD3** SE o `battery_state.percentage` de um robô for menor que 0,30† na conferência ENTÃO o sistema DEVE marcar ❌ a conferência desse robô, com o motivo. SE a bateria não chegar ENTÃO o sistema DEVE só avisar, sem reprovar (decisão do Roberto, 16/12).
- **QD4** QUANDO a conferência achar um robô sem mensagem em `odom` ou em `dock_status` ENTÃO o sistema DEVE salvar em `logs/b6-<data>-<robô>/` a saída de `curl -s http://192.168.186.2/logs-raw` e de `ss -ulpn`, as duas colhidas dentro do robô. Se a coleta falhar, o motivo vai no `.jsonl`, sem travar a subida.
- **QD5** SE o operador não passar `--reiniciar-robo` ENTÃO os scripts NÃO DEVEM reiniciar `turtlebot4`, `discovery` nem a aplicação da Create 3 (`restart-app`). O Nav2 roda no PC e não conta como serviço do robô.

## Contexto dos limiares

Todos aprovados no portão de 14/12. A tabela diz de onde vem cada número e o que muda se ele estiver errado. Os que dependem de medida são revistos com o resultado.

| Limiar | Valor | De onde vem | Se estiver errado |
|---|---|---|---|
| Pedido aceito (SB1) | 60 s | Na 2ª rodada de 11/12, com o Nav2 já no ar, foram ~2,5 min do `rodada.sh` ao pedido, com a pose dada **um robô por vez** (até 5×43 s de `dock_status` mais 3×50 s de pose por robô no pior caso). Em paralelo e sem implantar a visão, sobram a pose (~10–20 s por robô, simultâneos), os vigias, o coordenador e a interpretação do pedido (até 6,9 s em 11/12). 60 s são 10 % dos 600 s da missão | Acima disso o avaliador volta a esperar. Se o M3 mostrar que não cabe, sobe para 90 s |
| Pose antiga (PA5) | 3 s | O AMCL só publica a pose quando o robô anda 0,25 m ou gira 0,2 rad (`update_min_d`/`update_min_a` do `localization.yaml` do TurtleBot 4). A 0,26 m/s (velocidade máxima do Nav2), isso dá ~1 atualização por segundo andando. 3 s = ~3 atualizações perdidas. Só vale em fase de movimento, para o robô na doca não acender | Um robô parado à espera da porta, em fase de movimento, pode acender o aviso. Se incomodar, sobe para 5 s |
| Coordenador ouvindo (PA6) | 30 s | O `rodada.sh --aguardar` só sobe os vigias e o coordenador, sem a busca | Se a pose inicial entrar nesse tempo, vale o SB1 |
| Acerto da LLM (LL11) | 95 % | Com ≥ 30 casos, admite 1 erro. Em 30/11 o 4B fez 10/10 e o Qwen2.5-1.5B 8/10, num banco só de pedidos iniciais | Um erro em comando ao vivo é o que o Victor viu. Abaixo disso, o modelo não passa |
| Latência da LLM (LL11) | 3 s (**aceito até 4,5 s desde 16/12, a revisar**) | É o que o operador espera pela resposta. A geração no PC do lab é de ~10,5 tokens/s (registro de 10/12). Um classificador com saída de ~30 tokens leva ~3 s, contra 5 s de mediana do orquestrador de hoje (~90 tokens) | Com o modo `llm-primeiro`, também é o atraso de um "parem todos" |
| Bateria (QD3) | 30 % | O robot3 desligou no meio de um teste e voltou com 18 % (rede e docas, 07/12). Uma rodada de 10 min com saída e volta precisa de folga | Abaixo disso o robô pode cair no meio da rodada |
| `ssh`/`scp` (SB2) | 30 s no total, 5 s para conectar | Na rede do laboratório o `ssh` conecta em menos de 1 s e a cópia do modelo leva segundos. Em 11/12 um `scp` travado prendeu o painel por ~17 min | Um `scp` legítimo e lento falharia: aí o ❌ diz o motivo e se repete |
| Nav2 no ar (SB3) | 120 s por robô | A ativação levou ~1 min em 11/12 (teste definitivo). 120 s é o dobro | Robô que demora mais vira ❌ e pode ser refeito sozinho (CM6) |
| Falha de um robô (SB5) | 5 s | Com os passos por robô em paralelo, a falha de um não deveria atrasar os outros. 5 s cobre o ruído da medida | — |
| Parar a rodada (CM8) | 10 s | O coordenador cancela as metas e grava `fim`. Hoje o vigia leva até 10 min depois do `Ctrl+C` (erro de 11/12) | — |
| Quadros após o undock (VP4) | 5 em 10 s | Confere que a câmera religou depois do `power_saver`; o fluxo esperado é de vários quadros/s | Com menos, a busca começa cega |
| Amostra do M1 (VP5) | 20 quadros por objeto | O suficiente para comparar frações de detecção com o robô parado | Poucas amostras viram ruído |
| Conferência (QD2) | 30 s com 3 robôs | Hoje são até 40 s **por tópico**, em série por robô (`conferir_robos.sh`) | — |
| Banco ampliado | 30 casos | O banco de 30/11 tinha 10, e faltavam os casos de 11/12 | — |

## DEVE / NÃO DEVE (resumo)

| DEVE | NÃO DEVE |
|---|---|
| Painel útil sem câmeras, avisando a pose antiga | Marcar como "sem pose" um robô parado na doca |
| Um terminal, 2 comandos até o pedido, `subir.sh --lab` idempotente | Pedir ao operador um `ssh` digitado |
| Pedido aceito em ≤ 60† s com o ambiente pronto | Esperar com `sleep` fixo no lugar de conferir o estado |
| Remover e recusar pelo código, com resposta fiel | Parar robô por causa de uma frase de remoção |
| Modelo escolhido por medida no banco ampliado | Trocar o modelo sem medir |
| Visão no PC como opção medida | Apagar o caminho da visão no robô |
