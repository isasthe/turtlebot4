# Define: requisitos de visão na simulação e ordem do operador

**Status:** Aprovado em 2026-12-01 (revisado após a crítica EARS). **Emenda 1** (ordem a vários robôs, pedido novo, avistamentos e lugares em arquivo) pendente de aprovação · **Data:** 2026-12-01 · **Branch:** `feat_visao_ordem`
Números com † são propostas, calibradas pelas medições M1 a M3 do [Brainstorm](BRAINSTORM.md).

## Escopo

**Dentro:** câmeras da simulação, exibição das imagens, percepção por câmera e dupla checagem por imagem, a ordem "vá até um ponto" durante a missão (a um ou mais robôs), pedidos novos de objetos durante a missão e a memória de avistamentos.
**Fora:** robô físico e Raspberry Pi; treinar modelos; objetos fora do catálogo.

## Definições usadas nos critérios

| Termo | Significado |
| --- | --- |
| Linha de base | Comportamento do commit `5a22720` (simulação sem câmeras, percepção simulada) |
| Máquina de referência | Este PC (22 threads, 14 GB, GPU Intel integrada) |
| Tempo real | Segundos simulados ÷ segundos de parede, medido pelo `estado.sh` em janelas de 30 s |
| Encontro | Intervalo em que um alvo está a até 2 m e dentro do campo de visão (70°) de um robô, com visada livre pelo mapa |
| Conjunto de teste | Quadros gravados por `capturar_quadros.py` (M2) em pelo menos 30† encontros, com pose real do Gazebo como verdade |
| Distrator | Objeto de mesma forma do alvo e outra cor, ou de mesma cor e outra forma, fora do pedido; pelo menos 4† por rodada |
| Rodada de aceite | Rodada completa com `--visao`, 4 alvos e os distratores; são 5† rodadas |
| Lugar | Entrada de `lugares` no YAML da missão (nome, descrição, pose `[x, y, yaw]` no `map`) |
| Estados elegíveis para ordem | `livre`, `buscando`, `confirmando`, `aguardando`, `parado`, `em_ordem` |
| Elegível para redirecionar a uma busca | `livre`, `buscando`, `aguardando`, `parado` (quem confirma ou cumpre ordem não é interrompido) |
| Custo de ida | `Missao.estimar` da pose atual do robô até o destino, em segundos |
| Avistamento | Observação de um objeto do catálogo que não está no pedido: robô, posição, horário e lugar cadastrado mais próximo |

## Câmera e exibição (C)

- **C1** ONDE `--visao` estiver ativo, o sistema DEVE publicar, para cada robô em execução (`robot1` a `robot3`), mensagens em `/robotN/oakd/rgb/preview/image_raw`, `/robotN/oakd/rgb/preview/depth` e `/robotN/oakd/rgb/preview/camera_info`, com pelo menos uma mensagem de cada tópico em 5 s.
- **C2** ONDE `--visao` estiver ativo, o RViz da frota DEVE abrir com um display `Image` por robô, cada um com estado OK e recebendo mensagens.
- **C3** O sistema DEVE publicar as imagens da câmera simulada a 30 Hz, com tolerância de 10% em janela de 10 s, quando `ISAC_CAMERA_HZ` não estiver definida.
- **C4** ONDE `ISAC_CAMERA_HZ=N` estiver definida, o sistema DEVE publicar as imagens a N Hz, com a mesma tolerância.
- **C5** QUANDO o nó de percepção receber a mesma distância física em `32FC1` (metros) e em `16UC1` (milímetros), ENTÃO DEVE calcular a mesma posição no mapa, com diferença de até 1 mm.
- **C6** QUANDO o nó de percepção converter um ponto da câmera para o `map`, ENTÃO DEVE usar as transformações publicadas no namespace do robô que gerou a imagem (`/robotN/tf` e `/robotN/tf_static`).
- **C7** SE `--visao` não for informado, o sistema NÃO DEVE alterar a lista de nós e de tópicos em relação à linha de base.

## Percepção e dupla checagem (P)

- **P1** ONDE `--visao` estiver ativo, o sistema DEVE publicar observações em `/missao/observacao` calculadas só a partir das imagens: removida a seção `simulacao` do YAML, as observações DEVEM continuar a ser geradas do mesmo modo.
- **P2** ONDE `--visao` estiver ativo, o sistema NÃO DEVE iniciar a `percepcao_simulada.py`.
- **P3** QUANDO ocorrer um encontro com um alvo do pedido, ENTÃO o sistema DEVE publicar pelo menos uma observação durante o encontro, com erro de posição de até 0,25 m† em relação à pose real, em pelo menos 90%† dos encontros do conjunto de teste.
- **P4** SE um distrator estiver à vista, ENTÃO o sistema NÃO DEVE registrar o evento `concluido` para um alvo cuja posição relatada esteja a menos de 0,5 m desse distrator, em nenhuma das rodadas de aceite.
- **P5** QUANDO a confiança de uma detecção for menor que `percepcao.confianca_minima`, ENTÃO o sistema NÃO DEVE publicá-la em `/missao/observacao` e DEVE gravá-la no registro com `publicada: false`. Confiança igual ao mínimo é publicada.
- **P6** O sistema DEVE gravar, para cada detecção (publicada ou não), uma linha em `logs/percepcao-AAAAMMDD-HHMMSS.jsonl` com `robo`, `objeto`, `caixa` (`[u0, v0, u1, v1]`), `confianca`, `profundidade_m`, `x`, `y`, `t_sim`, `detector` e `publicada`. `profundidade_m` é `null` quando a leitura é inválida.
- **P7** QUANDO o verificador (robô diferente do que relatou) chegar ao ponto de verificação, ENTÃO o sistema DEVE aceitar a confirmação somente por detecção da câmera dele cuja posição esteja a até `confirmacao.tolerancia` (0,5 m) do relato, dentro de `ESPERA_CONFIRMACAO` (10 s†).
- **P8** SE `ESPERA_CONFIRMACAO` expirar sem observação para o mesmo objeto, por dois robôs diferentes, ENTÃO o sistema DEVE registrar o evento `retratado` e devolver o objeto ao estado `nao_encontrado`. Uma verificação interrompida por ordem do operador não conta (ver O10).
- **P9** SE o nó de percepção terminar ou lançar exceção em um quadro, ENTÃO o sistema DEVE registrar o evento `percepcao_indisponivel` e a missão DEVE seguir até o `FIM`, com os robôs acoplados dentro do limite de 600 s.
- **P10** ENQUANTO as câmeras e a percepção dos três robôs estiverem ativas, o sistema DEVE manter o tempo real em pelo menos 70%† em cada janela de 30 s.
- **P11** Nas rodadas de aceite, o coordenador DEVE terminar com `FIM valido=True` (os três acoplados e `restante >= 0`) em pelo menos 4 de 5† rodadas.

## Ordem do operador (O)

- **O1** QUANDO o coordenador receber uma ordem de ir a um lugar válido (O8) para um robô em estado elegível, ENTÃO DEVE cancelar a tarefa em curso desse robô e enviar o destino ao Nav2 dele em até 2 s do recebimento, sem consultar a LLM.
- **O2** QUANDO a ordem terminar por chegada, cancelamento, falha ou tempo máximo, ENTÃO o robô DEVE retomar a mesma rota (área atual e fila de áreas) que tinha ao receber a ordem.
- **O3** ENQUANTO um robô cumprir uma ordem, o sistema NÃO DEVE atribuir a ele busca, confirmação nem nova rota, e nenhum outro robô DEVE ser parado por causa da ordem.
- **O4** QUANDO o Nav2 concluir a meta da ordem com sucesso, ENTÃO o sistema DEVE responder ao operador em `/missao/resposta` e colocar o robô em `livre` em até 2 s.
- **O5** QUANDO o operador cancelar a ordem, ENTÃO o sistema DEVE cancelar a meta no Nav2 e colocar o robô em `livre` em até 2 s do recebimento. Se a chegada ocorrer antes, vale O4.
- **O6** SE o Nav2 terminar a meta da ordem sem sucesso, ou a ordem durar mais que `2 × estimativa + 30 s`†, ENTÃO o sistema DEVE responder ao operador com o motivo (`falhou` ou `expirada`) e colocar o robô em `livre`.
- **O7** SE `ida + custo de retorno + margem` do destino for maior que o tempo restante (`Missao.cabe`), ENTÃO o sistema DEVE recusar a ordem, responder com o motivo e NÃO DEVE cancelar a tarefa em curso nem mover o robô.
- **O8** SE o nome do destino, comparado sem acento nem maiúsculas, não for um lugar cadastrado, ou as coordenadas ditas não indicarem uma pose em área livre alcançável com a folga do robô, ENTÃO o sistema NÃO DEVE cancelar tarefa nem mover robô e DEVE responder com os lugares conhecidos.
- **O9** QUANDO `precisa_voltar` for verdadeiro para um robô que cumpre uma ordem, ENTÃO o sistema DEVE mandá-lo à doca, registrar `ordem_abandonada`, avisar o operador e descartar a rota guardada.
- **O10** QUANDO uma ordem interromper uma confirmação, ENTÃO o sistema DEVE devolver o objeto a `localizado` sem incluir o robô em `Objeto.falharam`.
- **O11** O sistema DEVE registrar em `logs/missao-AAAAMMDD-HHMMSS.jsonl` os eventos `ordem_recebida`, `ordem_aceita`, `ordem_recusada`, `ordem_concluida`, `ordem_cancelada`, `ordem_falhou`, `ordem_expirada` e `ordem_abandonada`, cada um com `t` (s desde o início), `robo`, `destino` e, quando houver, `motivo`.
- **O12** SE o robô estiver em `saindo`, `na_doca`, `acoplado`, `retornando`, `acoplando` ou `falha`, ENTÃO o sistema DEVE recusar a ordem, responder com o motivo e NÃO DEVE cancelar a tarefa nem mover o robô.

## Ordem a mais de um robô (emenda 1)

- **O13** QUANDO o operador nomear mais de um robô na mesma ordem (`robot1 e robot2`), ENTÃO o sistema DEVE aplicar O1 a O12 a cada robô nomeado, aceitando os elegíveis, recusando os demais com o motivo de cada um e respondendo com o resultado por robô.
- **O14** QUANDO o operador ordenar a ida a um lugar dizendo uma quantidade sem nomear robôs (`mande dois robôs`, `todos`), ENTÃO o sistema DEVE escolher, entre os robôs elegíveis cuja ida e volta caibam no prazo, os N de menor custo de ida, sem incluir quem está confirmando, e NÃO DEVE alterar a tarefa dos demais. Sem quantidade, N é 1. Se houver menos de N elegíveis, DEVE aceitar os disponíveis e informar.

## Lugares em arquivo (emenda 1)

- **R1** O sistema DEVE carregar os lugares do arquivo YAML indicado pela chave `lugares` do YAML da missão e DEVE recusar iniciar se alguma pose estiver fora do mapa, em célula ocupada, sem a folga do robô ou inalcançável a partir das docas.
- **R2** QUANDO uma coordenada vier na frase do operador, ENTÃO o sistema DEVE aplicar a mesma validação de R1 antes de aceitá-la.

## Pedido novo durante a missão (emenda 1)

- **Q1** QUANDO o operador pedir, durante a missão, objetos do catálogo que ainda não estão na missão, ENTÃO o sistema DEVE acrescentá-los sem reiniciar a missão nem cancelar a tarefa de qualquer robô, e responder quais objetos entraram.
- **Q2** SE o pedido repetir um objeto já presente, ENTÃO o sistema NÃO DEVE duplicá-lo e DEVE responder com o estado atual dele.
- **Q3** SE a missão já tiver 4 objetos e o pedido trouxer um objeto novo, ENTÃO o sistema DEVE aceitá-lo somente quando o operador indicar qual objeto em estado `nao_encontrado` sai; sem essa indicação, DEVE listar os objetos substituíveis e NÃO DEVE alterar a missão.
- **Q4** SE o objeto indicado para sair estiver `localizado`, `em_confirmacao` ou `concluido`, ENTÃO o sistema NÃO DEVE substituí-lo e DEVE informar o motivo.
- **Q5** QUANDO um robô observar um objeto do catálogo que não está na missão, ENTÃO o sistema DEVE guardar o avistamento (robô, posição, horário e lugar cadastrado mais próximo a até 2 m†) e registrar `avistado`, sem mudar o estado de nenhum objeto da missão.
- **Q6** QUANDO um objeto acrescentado tiver avistamento guardado, ENTÃO o sistema DEVE colocá-lo em `localizado` com `origem: avistamento` e designar a confirmação a um robô diferente do que o avistou, sem alterar a tarefa dos demais.
- **Q7** QUANDO um objeto acrescentado não tiver avistamento, ENTÃO o sistema DEVE redirecionar N robôs elegíveis de menor custo à busca dele: N é o número dito pelo operador ou 1. O destino é o lugar indicado pelo operador ou, sem indicação, a área com pontos sem visita que o robô alcança mais cedo.
- **Q8** O sistema NÃO DEVE alterar a tarefa de nenhum robô não escolhido em Q7.
- **Q9** SE nenhum robô elegível couber no prazo para a busca, ENTÃO o sistema DEVE recusar o acréscimo, responder o motivo e NÃO DEVE alterar a missão.
- **Q10** O sistema DEVE registrar em `logs/missao-AAAAMMDD-HHMMSS.jsonl` os eventos `pedido_acrescentado`, `pedido_recusado`, `objeto_substituido` e `avistado`, cada um com `t`, `objeto` e, quando houver, `robo`, `lugar` e `motivo`.

## DEVE / NÃO DEVE (resumo)

| DEVE | NÃO DEVE |
| --- | --- |
| Preservar a percepção simulada como opção | Ler a posição real dos alvos quando a câmera estiver ativa |
| Obedecer a ordem sem esperar a LLM | Deixar a ordem atropelar o prazo de retorno |
| Registrar cada detecção e cada ordem | Mudar o comportamento atual sem `--visao` |
| Devolver o robô à operação, na mesma rota, ao fim da ordem | Penalizar o robô por uma confirmação interrompida |
| Redirecionar só os N robôs de menor custo a um pedido novo | Parar quem não foi escolhido |
| Guardar o que foi visto sem ter sido pedido | Trocar um objeto já localizado, em confirmação ou concluído |
