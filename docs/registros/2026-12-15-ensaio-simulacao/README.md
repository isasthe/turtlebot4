# 15/12/2026: ensaio completo na simulação do laboratório, com o código de hoje

**Objetivo:** antes dos robôs, passar por uma rodada inteira com o que mudou em 15/12:
- o classificador da LLM ligado ao ciclo;
- a conversa do painel;
- as frases do operador no estilo do Victor, ditas pelo chat do painel **durante** a rodada.

**Resultado em uma linha:**
- **O que mudou hoje funcionou:** as 8 frases tiveram a resposta certa, e a conversa do painel ficou completa.
- **O ensaio achou três problemas que já existiam no código** (E19 a E21 nas [pendências](../../entregas/entrega-final-pendencias.md)). Um deles é grave para o laboratório.
- **A rodada não chegou ao fim:** o notebook não aguentou a simulação. Ela foi encerrada aos ~210 s de missão.

## Ambiente

- **Commit:** `cb8fb3c`, mais o script deste registro.
- **Máquina:** notebook do Isac (Ryzen 7 7735HS, 16 threads, 12 GB), na tomada, perfil `performance`. Não é o PC do laboratório.
- **Simulação:**
  - `./scripts/subir.sh --config missao/config/lab-sim.yaml --sem-visao --sem-janela --tempo-real 3 --passo 0.006`;
  - mundo `lab`, gerado do mapa final;
  - três robôs, percepção simulada (posição real dos objetos, sem câmera);
  - LLM Qwen3.5-4B no `isac-llm`.
- **Rodada:** `rodada.sh --aguardar --config missao/config/lab-sim.yaml --sem-visao --estrategia llm`. A estratégia `llm` é a mesma do `lab.yaml` real.
- **Painel:** `painel.py --sem-rodada --sem-cameras` no container da simulação.
- **Como reproduzir:** [`ensaio.sh`](ensaio.sh). Ele sobe o painel e a rodada, diz as frases pelo `POST /comando` do painel e espera o fim.

## 1. O que mudou hoje: funcionou

Conversa gravada pelo painel ([`painel-conversa.jsonl`](painel-conversa.jsonl)). Horas do relógio; "origem" é quem entendeu a frase:

| Hora | Operador | Resposta | Origem |
|---|---|---|---|
| 15:45:58 | encontre a garrafa *(antes do coordenador)* | **Não entregue:** Coordenador fora do ar | painel |
| 15:46:49 | — | separador "Nova rodada (missao-20261215-154649.jsonl)" | painel |
| 15:46:56 | Encontre o urso de pelúcia, a garrafa, a bola de vôlei e o cubo mágico | Missão iniciada. Alvos: urso, garrafa, bola, cubo. | LLM |
| 15:47:26 | quanto tempo falta? | posição, fase e rota de cada robô; faltam 593 s | código |
| 15:47:46 | deixa o cubo pra lá | Removido da busca: cubo; seguem urso, garrafa, bola. | LLM (classificador, 4,7 s) |
| 15:48:06 | busque um lêmure | Não consigo detectar lemure: só busco garrafa, bola, cubo, urso. | código |
| 15:48:26 | robot2, vá para o auditório | Não reconheci o destino. Lugares conhecidos: … (o robô não se mexeu) | LLM (1,8 s) |
| 15:48:46 | robô 1, dá uma passada no fim do corredor | robot1: está saindo. (entendido como `corredor_fundo`; ordem recusada pela regra de não mexer em quem sai da doca) | LLM (1,9 s) |
| 15:49:17 | pensando melhor, procura o cubo de novo | cubo entrou na busca; redirecionados: robot1 → sala_leste. | LLM (1,5 s) |
| 15:49:37 | onde está o robot3? | robot3: na doca, rota corredor_fundo. | código |

- **O classificador** levou de 1,5 a 4,7 s, com o Gazebo e três Nav2 disputando a CPU. Sem carga, o mesmo notebook levou até 3,2 s ([registro dos comandos](../2026-12-15-comandos-fim-a-fim/README.md)).
- **O orquestrador** (`decisao_llm`) levou de 4,6 a 7,7 s por decisão. Cada comando executado gera uma nova consulta.
- **"robot1: está saindo."** é a resposta certa, mas seca. Ela poderia dizer o que fazer, por exemplo "repita depois que ele sair da doca". Fica como observação, sem tarefa.

## 2. O que o ensaio achou (código anterior a hoje)

### E19. Frase não entendida sem resposta fora da `estrategia: llm`

A primeira tentativa usou o `lab-sim.yaml` como está, com `estrategia: corredor` ([`missao-ensaio-corredor.jsonl`](missao-ensaio-corredor.jsonl)). Sem orquestrador, o classificador também fica desligado. As três frases que as regras não entendem ("deixa o cubo pra lá", "dá uma passada no fim do corredor", "procura o cubo de novo") entraram no registro e **não tiveram resposta nenhuma**. O laboratório real usa `llm` e não é afetado. Por isso o ensaio usa `--estrategia llm`.

### E20. Um Nav2 fora do ar apaga a busca de todos (grave)

- **O que houve:** aos ~58 s de missão, o Nav2 do robot2 foi desativado e reconfigurado pelo próprio `lifecycle_manager`, como mostra o `logs/sim-*.log` (`Deactivating`, `Cleaning up bt_navigator`, `Configuring`). A causa provável é a máquina sobrecarregada (ver a seção 3).
- **Como o ciclo reagiu:** cada meta voltou `rejeitada`, e cada rejeição contou como falha do ponto (`logica.falhou_ponto`). Na 2ª falha, o ponto sai da busca **para todos os robôs**.
- **Efeito:** em 4 s de missão, **36 dos 37 pontos** ficaram desistidos, e a cobertura ficou em 0. O chat repetiu "robot2 não tem mais pontos por visitar; aguardando ordem." 7 vezes.
- **Por que importa:** com robôs reais, o B6 (partes do robô caindo) e o `status 6` de 14/12 levam ao mesmo lugar, e uma rodada inteira se perderia assim.
- **Proposta** (nas pendências, a validar antes de mudar): uma meta rejeitada, ou uma série de falhas seguidas do mesmo robô, aponta para o robô, não para o ponto.

### E21. A mesma meta repetida em laço

- **O que houve** (causa corrigida no mesmo dia; a 1ª versão deste registro dizia "a ~1,7 m, dentro do alcance de visão", o que estava errado): o E20 deixou um único ponto, o 4, e o robot1 tinha acabado de chegar nele, ficando parado em cima (0,23 m, pose de 70 s). A partir de ~63 s, ele recebia o ponto, chegava na hora, a `nova_volta` devolvia o ponto à busca, e tudo recomeçava.
- **Efeito:** **2.393 eventos `busca`** para o mesmo ponto entre 31,8 s e 208,8 s de missão, uma meta nova quase a cada passo. Isso deve ter piorado a carga.

Os eventos estão em [`missao-ensaio-llm.jsonl.gz`](missao-ensaio-llm.jsonl.gz), comprimido porque o laço gerou ~400 KB.

**Correção (15/12, depois do ensaio, sem robô):** o E20, na versão básica, e o E21 foram corrigidos e testados (`missao/test_falhas_nav2.py`, avaliador sem mudança). O detalhe e a lista para revisar estão nas pendências. Ainda não houve outro ensaio com a correção.

## 3. Por que a rodada não terminou

- **A simulação andou devagar:** de 13 % a 26 % do tempo real, contra 100 % a 146 % registrados em 09/12 com as mesmas opções ([Gazebo lab](../2026-12-09-gazebo-lab/README.md)). Não sei em que máquina foi a medida de 09/12.
- **Carga:** load de ~40 a 44 em 16 threads, 10 de 12 GB de memória e swap em uso.
- **Encerramento:** a ~210 s de missão, depois de ~25 min de relógio. Terminar levaria mais de uma hora, sem acrescentar nada ao que estava em teste.
- **Conclusão prática:** o notebook não serve para um ensaio completo de três robôs com LLM. O PC do laboratório, ou rodadas com `--robos` reduzidos, ficam para o próximo.

## Limites

- **Sem robôs e com percepção simulada:** nada aqui diz se a visão ou o Nav2 real funcionam.
- **Não houve objeto encontrado nem confirmado,** e a rodada não terminou. Sobre o ciclo completo (busca, confirmação, volta), este ensaio não diz nada.
- **Frases só no início da rodada:** comandos com robôs confirmando, voltando ou parados seguem pendentes (E18).
