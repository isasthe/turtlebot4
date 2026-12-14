# Define: requisitos da correção pós-apresentação

**Status:** Rascunho, aguardando o portão (revisado pela crítica EARS) · **Data:** 2026-12-14 · **Brainstorm:** [BRAINSTORM.md](BRAINSTORM.md) · **Design:** [DESIGN.md](DESIGN.md)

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
| Fase em movimento | Fases `saindo`, `livre`, `buscando`, `confirmando`, `retornando` e `em_ordem` em `/missao/estado` |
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
- **PA5** QUANDO a idade da pose de um robô passar de 3† s, ENQUANTO ele estiver numa fase em movimento, ENTÃO o painel DEVE enviar `pose_antiga: true` para esse robô, e a página DEVE desenhá-lo com a classe `robo-sem-pose`.
- **PA6** QUANDO o ambiente ficar pronto com o painel aberto pelo `painel.sh` ENTÃO o coordenador DEVE estar assinando `/missao/comando` em até 30† s, sem outro comando do operador.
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
- **LL11** (decisão) O modelo padrão do `llm.sh` DEVE ser o de menor tamanho entre os que, no banco ampliado, acertarem pelo menos 95† % dos casos (gabarito inteiro igual), com mediana de até 3† s por chamada no PC do laboratório (3 repetições, cache quente). Se nenhum atender, fica o Qwen3.5-4B.
- **LL12** QUANDO o operador mandar um comando ENTÃO o `.jsonl` da rodada DEVE ter o evento `comando_interpretado`, com `intencao` (adicionar, remover, trocar, ir, parar, doca, pergunta, fora_do_escopo ou falha), `objetos`, `origem` (`codigo`, `llm` ou `falha`) e o texto final da resposta.

## Quedas dos robôs (QD)

- **QD1** ONDE `--visao pc` estiver ativo, durante a subida e a rodada NÃO DEVE haver processo nosso em nenhum robô.
- **QD2** A conferência dos robôs DEVE terminar em até 30† s com 3 robôs e DEVE criar no máximo um nó ROS por execução.
- **QD3** SE o `battery_state.percentage` de um robô for menor que 0,30†, ou não chegar, na conferência ENTÃO o sistema DEVE marcar ❌ a conferência desse robô, com o motivo.
- **QD4** QUANDO a conferência achar um robô sem mensagem em `odom` ou em `dock_status` ENTÃO o sistema DEVE salvar em `logs/b6-<data>-<robô>/` a saída de `curl -s http://192.168.186.2/logs-raw` e de `ss -ulpn`, as duas colhidas dentro do robô. Se a coleta falhar, o motivo vai no `.jsonl`, sem travar a subida.
- **QD5** SE o operador não passar `--reiniciar-robo` ENTÃO os scripts NÃO DEVEM reiniciar `turtlebot4`, `discovery` nem a aplicação da Create 3 (`restart-app`). O Nav2 roda no PC e não conta como serviço do robô.

## DEVE / NÃO DEVE (resumo)

| DEVE | NÃO DEVE |
|---|---|
| Painel útil sem câmeras, avisando a pose antiga | Marcar como "sem pose" um robô parado na doca |
| Um terminal, 2 comandos até o pedido, `subir.sh --lab` idempotente | Pedir ao operador um `ssh` digitado |
| Pedido aceito em ≤ 60† s com o ambiente pronto | Esperar com `sleep` fixo no lugar de conferir o estado |
| Remover e recusar pelo código, com resposta fiel | Parar robô por causa de uma frase de remoção |
| Modelo escolhido por medida no banco ampliado | Trocar o modelo sem medir |
| Visão no PC como opção medida | Apagar o caminho da visão no robô |
