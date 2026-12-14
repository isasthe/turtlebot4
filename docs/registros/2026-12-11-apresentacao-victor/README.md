# Apresentação da task 2 ao Victor, 11/12/2026: o que deu errado

Registro escrito em 14/12, a partir do relato do trio e dos logs do PC do laboratório. O dia de testes que veio antes está em [teste definitivo](../2026-12-11-teste-definitivo/README.md). A correção está na [spec pós-apresentação](../../../specs/2026-12-14-correcao-pos-apresentacao/BRAINSTORM.md).

**Resultado:** duas rodadas com robôs físicos, **nenhum objeto confirmado** em nenhuma das duas. Na 2ª, só dois robôs.

## As três frentes de falha (relato do trio)

1. **Subida lenta e painel parado (a mais importante).**
   - O painel não funcionava a tempo da apresentação.
   - Pelos comandos no terminal, subir os robôs levava de 3 a 5 min, e mais quando um robô desligava no meio e era preciso esperar por ele.
   - O Victor contou esse tempo de subida, e sobraram ~5 min de robôs andando.
   - Na 2ª tentativa o Victor esperou, mas o robot2 não subiu a tempo, e a task rodou com 2 robôs.
2. **LLM pelo `falar.sh`.**
   - Aceitou um pedido impossível: ir atrás de um "cachorrinho", objeto que não estava no pedido inicial nem no catálogo.
   - O Victor pediu que os robôs deixassem de buscar um objeto, e ele não saiu da lista de busca.
3. **Painel**, o mesmo do item 1. Requisito para a próxima vez: funcionar **sem as três câmeras**, só com a localização dos robôs no mapa, como no RViz.

## Cronologia (horário local; os logs com hora no nome usam UTC = local + 3 h)

| Hora | O que aconteceu | Evidência |
|---|---|---|
| 15:39 | `painel.sh` só com o robot3: visão `ssh falhou`, reprovado | `logs/ambiente-20261211-153927.jsonl` |
| 17:05 | `painel.sh` com os 3: Nav2 "no ar" depois da espera fixa de 80 s; visão do robot1 `ssh falhou`; robot2 preso em "implantando" ~17 min | `logs/ambiente-20261211-170547.jsonl` |
| 17:30 | `painel.sh` de novo: preso na visão do robot1 | `logs/ambiente-20261211-173036.jsonl` |
| 17:37 | `painel.sh` de novo: "Nav2 caiu" (`map_server … Aborting bringup` no robot2 e no robot3) | `logs/painel-terminal.log`, `logs/lab-robot2-nav2-20261211-203741.log` |
| 17:40 | Desistimos do painel: Nav2 dos 3 pelo terminal | `logs/lab-robotN-nav2-20261211-204045.log` |
| 17:45 | `rodada.sh` (preparar, vigias, coordenador) | `logs/missao-rodada-20261211-204545.log` |
| 17:48 | **1ª rodada** começa com o pedido (3 robôs) | `logs/missao-20261211-204856.jsonl` |
| 18:02 | Nav2 do robot2 para de responder (`failed to send response to /robot2/controller_server/get_state (timeout)`) | fim de `logs/lab-robot2-nav2-20261211-204045.log` |
| 18:05 | `rodada.sh` só com robot1 e robot3 | `logs/missao-rodada-20261211-210511.log` |
| 18:07 | **2ª rodada** começa | `logs/missao-20261211-210734.jsonl` |

**Tempo de subida pelo terminal:** Nav2 às 17:40:45 → pedido aceito às 17:48:56, ~8 min. Na 2ª, com o Nav2 já no ar: `rodada.sh` às 18:05:11 → pedido às 18:07:34, ~2,5 min. O painel consumiu as tentativas de 17:05 a 17:39 sem chegar a `pronto`.

## As duas rodadas

| | 1ª (17:48) | 2ª (18:07) |
|---|---|---|
| Robôs | robot1, robot2, robot3 | robot1, robot3 |
| Pedido | "Encontre a bola de esportes, o cubo magico, garrafa de agua, urso de pelucia" | o mesmo |
| Saída da doca | 1,6 a 2,4 s cada (`por=dock_status`), um por vez | 1,6 e 2,1 s |
| Achados | cubo, garrafa, urso e bola localizados; **os 4 "retratados"** (dois robôs não os viram no ponto relatado) | bola e cubo localizados pelo robot3; nenhum confirmado |
| Operador | "voltem para as docas" aos 306 s; chegada falsa do robot2 a 4 m | ver a conversa abaixo |
| Fim | 408 s, válido, **0 concluídos**, cobertura 0,595 | 508 s, válido, **0 concluídos**, cobertura 0,946 |

## A conversa com o Victor na 2ª rodada (`missao-20261211-210734.jsonl`)

| t (s) | Comando | Resposta | Certo? |
|---|---|---|---|
| 66 | "Onde o robo 3 esta agora no momento?" | posição, tarefa e tempo até a doca | sim (respondido pelo código) |
| 109 | "Oq o robo 1 esta fazendo agora?" | idem | sim |
| 152 | "qual a cor da garrafa?" | "ainda não foi encontrada" | sim |
| 198 | **"busque o cachorrinho"** | **"o robô 3 busca o cachorrinho no plano atual"** | **não**: cachorro não está no catálogo nem no detector; a justificativa da LLM veio com um caractere chinês ("待") |
| 261 | "quais os objetos vc ja achou?" | bola e cubo; garrafa e urso não | sim |
| 315 | **"esqueca o urso e encontre so a garrafa"** | **"garrafa já está na missão; urso já está na missão"** | **não**: nada foi removido |
| 421 | "mande os robos para o lab oeste" | "robot1 e robot3 agora no corredor fundo…" | **não**: as 3 ações foram recusadas por prazo e a resposta disse o contrário; "lab oeste" virou corredor fundo |

## Causas encontradas (14/12, lendo código e logs; nada rodado com robô)

### Painel
- **Evidenciado. Um bug sozinho impede o fluxo do painel.** O `scripts/painel.sh:74` sobe o painel com `--sem-rodada --ambiente`, mas o `painel/painel.py:344` só lê a prontidão e só sobe a rodada com `args.ambiente and not args.sem_rodada`.
  - Mesmo com tudo ✅, a rodada nunca começaria e o botão "Nova rodada" falharia.
  - Veio nos commits `47e8da4` e `6959d09` (11/12, 15:27), que foram testados sem robô.
- **Evidenciado.** Nenhuma das 4 tentativas chegou a `pronto`:
  - `ssh`/`scp` da visão sem timeout (`implantar_visao.sh`, `painel.sh:113-128`);
  - Nav2 esperado com um `sleep` fixo, sem conferir o lifecycle (`painel.sh:104-108`).
- **Evidenciado.** `--cameras ''` não desliga as câmeras: a lista vazia vira "todos os robôs" (`painel.py:60`).
- **Evidenciado.** Robô sem pose nova continua desenhado na última pose, sem aviso: em 11/12 o robot2 "parou" no painel.
- **Suspeito.** Abas antigas reconectando e três MJPEG por aba podem esgotar o limite de 6 conexões do Chrome por endereço.

### Subida lenta
**Evidenciado:**
- `subir_lab.sh` sobe um robô a cada 10 s.
- `implantar_visao.sh` + `carregar_modelo.sh` recarregam o driver da câmera em cada robô, até ~4 min por robô no pior caso.
- Depois de religar o robô é preciso esperar ~5 min pelo `stop_camera` antes de implantar.
- `preparar.sh` dá a pose um robô por vez (até 5×43 s de `dock_status` e 3×50 s de pose por robô no pior caso).

**Fluxo de terminal:** são 3 terminais (A, B preso ao Nav2, C para falar) e ~10 comandos, 2 deles por robô para a visão, com `ssh … setsid nohup …` montado à mão (`docs/guias/como-rodar-real.md`, seções 1 a 3). Sem o painel, isso atrasou e confundiu a subida. Também causou os `no_camera.py` duplicados e o `Ctrl+C` que não para o coordenador (teste definitivo).

### LLM
- **Evidenciado. "Cachorrinho":**
  - O interpretador de pedidos (`ordem.py:153-175`) só reconhece palavras do catálogo. Com nenhuma, a frase cai no orquestrador (`ciclo.py:242`).
  - O orquestrador tem a regra "ordem do operador tem prioridade: obedeça" (`orquestrador.py:61`) e escreve uma `resposta` livre (`orquestrador.py:144`).
  - Essa resposta vai ao operador mesmo quando as ações foram recusadas (`ciclo.py:614-626`). Nada confere o objeto com o catálogo nesse caminho.
- **Evidenciado. "Esqueça o urso":**
  - Não existe intenção de remover. "Encontre" é verbo de busca, e a frase virou um pedido de **adicionar** garrafa e urso (`ciclo.py:247-298`).
  - A única remoção é a troca ("troque X por Y").
- **Evidenciado pelo interpretador, não visto em rodada** (`missao.ordem.interpretar` chamado no PC em 14/12, com o catálogo do `lab.yaml`):
  - "parem de procurar o urso" → `Ordem('parar', robos=())`, que **para todos** os robôs;
  - "robot1, pare de buscar o urso" → para o robot1;
  - "esqueca o urso e encontre so a garrafa" → `Pedido(objetos=('garrafa', 'urso'))`;
  - "busque o cachorrinho" → nenhum dos dois reconhece, e a frase vai para a LLM.

  As palavras de parar ganham antes (`ordem.py:41-42,123-126`).
- **Suspeito.** O modelo de 4B piora o quadro (o caractere chinês), mas o roteamento explica as duas falhas sozinho. O grupo adversário usou um modelo de ~1,5B e foi melhor.

### O que nós fazemos que pode derrubar os robôs
Dos registros de 10 e 11/12. É a lista de partida da spec.
- **Correlação registrada, causa aberta (B6).** A base Create 3 sai da descoberta depois de muitas subidas e descidas de processos do PC (cada chamada `ros2` e cada Nav2 novo entram como participante).
- **Evidenciado.**
  - O nosso container da câmera cai a cada acoplamento (`power_saver` + `Segmentation fault`) e no `restart-app`.
  - `no_camera.py` e `carregar_modelo.sh` rodam como super cliente no Pi.
  - `no_camera.py` foi duplicado por `ssh` interrompido.
  - Os pacotes DDS vão duas vezes, uma delas para a ponte do Docker (B2).
  - O robot3 desligou no meio de um teste e voltou com 18 % de bateria.
  - O TF do corpo (robot3, depois o robot1) estava ausente depois de ligar.

## Lições para a próxima apresentação

- O tempo que conta é o do Victor: o ambiente (container, LLM, Nav2) deve estar pronto e conferido **antes** de ele chegar, e "iniciar rodada" deve levar segundos.
- Fluxo novo testado sem robô (o painel com `--ambiente`) não vai para a apresentação.
- Resposta da LLM ao operador não pode afirmar o que não foi feito.
