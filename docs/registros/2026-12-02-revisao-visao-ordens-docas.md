# Revisão de 02/12/2026: visão, ordens e acoplamento

Esta revisão cobre o que entrou depois do [balanço de 01/12](2026-12-01-balanco-orquestracao-llm.md): a branch `feat_visao_ordem` (PR #1, de `9caba0f` a `116e8c9`, mesclada em `185d7c2`). Tudo foi lido, e os 103 testes passam. As conclusões abaixo vêm das evidências em [`specs/visao-ordem/evidencias/`](2026-12-01-spec-visao-e-ordem/evidencias/). Não houve rodada nova no Gazebo.

## O que entrou

| Peça | Onde | Verificado no Gazebo |
| --- | --- | --- |
| Ordens do operador sem LLM ("robot1, vá até o ponto_leste", coordenadas, quantidade, cancelar) | `missao/ordem.py`, `ciclo.py` | Sim, na rodada 4 |
| Pedido novo durante a missão, avistamentos, troca de objeto | `ciclo.py`, `logica.py` | Não |
| Câmeras na simulação (`subir.sh --visao --camera-hz`), imagens no RViz | `sim/frota-visao.rviz`, `docker/Dockerfile` | Sim |
| Detector por cor (HSV) com descarte de borda e de proporção | `missao/detectores.py` | Sim: 4 de 4 objetos só pela imagem |
| `retratado`: dois robôs não veem o objeto, e o relato é retirado | `logica.py` | Não |
| Docas a 2,5 m uma da outra | `maze.yaml`, `subir.sh` | Sim |
| Correção da chegada falsa do Nav2 (`_chegada_falsa`) | `ciclo.py` | Agiu uma vez; não há rodada completa depois dela |
| Lugares validados no mapa | `maze-lugares.yaml`, `mapa.py` | Sim |

**Ainda não existe uma rodada válida e completa com o código atual.** A rodada 3 terminou inválida, com o `robot2` fora da doca, e a rodada 4 foi interrompida.

## 1. Acoplamento: os robôs têm dificuldade de voltar à doca?

Sim, mas encaixar um de cada vez não teria resolvido. Na rodada 3 só o `robot2` falhou, e a causa foi outra:

1. A meta de retorno substituiu a de busca. Essa substituição vem da minha correção O6, que troca o cancelamento pela substituição. 0,16 s depois, o Nav2 respondeu **"Goal succeeded"** com o robô a 4,7 m da doca: o fim do caminho anterior foi tomado como chegada à meta nova.
2. O coordenador mandou o `Dock` de longe. O comportamento ficou preso na Create 3, e as duas tentativas seguintes foram recusadas com "docking behavior already running".

Afastar as docas de 0,96 m para 2,5 m não resolveu. O relatório da branch confirma que a primeira hipótese estava errada. A correção certa é o `_chegada_falsa`: se o Nav2 diz que chegou com o robô a mais de 1 m do destino, a meta é reenviada.

A fila "um de cada vez" já existe (`DOCAS_VIZINHAS`), mas só vale para docas a menos de 2 m. Com o espaçamento de 2,5 m, ela não atua mais na simulação.

**Propostas:**
- **A.** Antes de mandar o `Dock`, exigir o robô a até ~0,5 m da pose de aproximação. Hoje o limite é 1,0 m, por `CHEGADA_MAXIMA`.
- **B.** Depois de uma falha de acoplamento:
  - cancelar o goal de `dock` antes de tentar de novo;
  - esperar até `dock_status` e o comportamento da Create 3 terminarem, em vez de uma pausa fixa de 5 s.

  É a recusa "already running" que esgota as 3 tentativas.
- **C.** Na volta à doca, cancelar e só depois enviar a meta, sem substituição. Fazer isso só nessa transição evita o defeito na origem.
- **D.** No laboratório, medir a distância real entre as docas. Se ficarem perto, o feixe infravermelho de uma doca atrai o robô vizinho; foi o que fez os robôs trocarem de doca a 0,96 m. Nesse caso, aumentar `DOCAS_VIZINHAS` até cobrir as docas físicas. Encaixar um de cada vez custa ~20 s por robô, e a sobra medida foi de 120 s.

## 2. A visão detecta de muito longe?

Sim. Na rodada 4, com 215 detecções:

| Distância da câmera | Detecções | Erro de posição (mediana / p90) |
| --- | --- | --- |
| até 2 m | 71 | 0,11–0,16 m / 0,20 m |
| 2–3 m | 54 | 0,11 m / 0,28 m (um erro de 2,42 m) |
| 3–4 m | 55 | 0,25 m / 0,43 m |
| 4–5 m | 35 | 0,26 m / 0,32 m |

As primeiras detecções de cada objeto vieram de 2,9 a 4,5 m. O planejador, o avaliador e a percepção simulada supõem alcance de **2,0 m** (`percepcao.alcance`), mas o nó de câmera não tem limite de distância. Resultado: 4 de 4 objetos aos 107 s, com 11% do mapa visto.

**Isso é ruim?** Pela pontuação, não: o enunciado premia mais objetos e menos tempo, e ver de longe ajuda nas duas coisas. Os problemas estão em outro lugar:
- **A simulação fica otimista.** No Gazebo, um cilindro de cor lisa, chapada, sobre chão neutro aparece a 5 m. Uma OAK-D real, com objetos reais e a imagem de 320×240, não deve repetir isso. Uma garrafa a 5 m ocupa poucas dezenas de pixels.
- **O erro cresce com a distância.** Acima de 3 m, o p90 chega perto da tolerância de confirmação, que é de 0,5 m.
- **O teste fica fácil demais para comparar estratégias.** Se tudo aparece em 2 minutos, LLM, planejador e gulosa empatam, e não se aprende nada sobre a orquestração.
- **Os alvos estão sempre nas mesmas posições** (`maze.yaml`), e todos visíveis de corredores abertos.

**Proposta:** um único parâmetro `percepcao.alcance` valendo para tudo (planejador, avaliador, percepção simulada e câmera), com descarte acima dele no nó de câmera. Valor inicial de 3,0 m na simulação; depois, medir o alcance real da OAK-D com o detector escolhido e usar esse número. Para a simulação servir de teste, sortear as posições dos alvos por semente e colocar alguns atrás de obstáculos.

Isso não dificulta a tarefa de propósito: deixa a simulação fiel ao que o robô real vai conseguir.

## 3. O que mais

| # | Achado | Evidência | Gravidade |
| --- | --- | --- | --- |
| 3.1 | **Com câmeras, a LLM praticamente sai do circuito.** Decisões de 39–59 s e 5 tempos esgotados (60 s) em 215 s. Quem decidiu foi a regra de reserva. O enunciado diz que a LLM decide a busca, a confirmação e o retorno | `rodada4-ordem-e-chegada-falsa.log` | Alta |
| 3.2 | **"Onde você está?" ficou sem resposta,** porque foi para a LLM, que estava parada. "Vá para a doca" também vai para a LLM (`ordem.py`, linha 93) | rodada 4, aos 63 s | Alta: o operador precisa disso sempre |
| 3.3 | **Não há rodada válida com o código atual,** e a entrega da semana 1 é 03/12 | BUILD_REPORT | Alta |
| 3.4 | O prompt do orquestrador não explica os campos novos (`ordem_do_operador`, `avistados_fora_do_pedido`, a fase `em_ordem`) | `orquestrador.py` | Média |
| 3.5 | Tempo real de 65% (ocioso) a 75% (com a missão) usando 3 câmeras a 10 Hz | BUILD_REPORT | Média |
| 3.6 | A imagem Docker deste notebook (`a3cf7276f413`, de 30/11) **não tem** a variável `ISAC_CAMERA_HZ`: aqui `--camera-hz` é ignorado e as câmeras rodam a 30 Hz. É preciso reconstruir a imagem | conferido em 02/12 | Média |
| 3.7 | As medições vêm de duas máquinas: este notebook (Radeon 680M, LLM em 7–16 s) e outro PC (GPU Intel, 14 GB). Os números de latência não se comparam sem dizer a máquina | BUILD_REPORT, `missao.md` | Média |
| 3.8 | A caneca branca não é detectável por cor. P9 (`percepcao_indisponivel`) não foi implementado | `detectores.py` | Baixa |
| 3.9 | Documentos desencontrados: `visao.md` diz "não verificado no Gazebo" e `missao.md` diz que a ordem não foi exercitada, mas o BUILD_REPORT mostra as duas no Gazebo. `lacunas-simulacao.md` começa com "nada daqui está implementado" | docs | Baixa |
| 3.10 | O `.gitignore` local ignora `ref_arquitetura.jpeg`, mas o arquivo está em `contexto/`. A imagem (macroarquitetura: estado do mundo → LLM → validador → reserva de zonas, e um agente por robô) bate com o que foi implementado | `contexto/ref_arquitetura.jpeg` | Baixa |

## Situação em 02/12, à tarde

| Item | Situação |
| --- | --- |
| 1A, 1B: `Dock` só a até 0,5 m da aproximação; cancelar `Dock` preso; pausa de 15 s após recusa | **Feito** (`abe7543`), com testes. No Gazebo, os três acoplaram; a recusa não se repetiu |
| 1C: cancelar antes de enviar a meta de volta | Não feito: o `_chegada_falsa` já cobre o efeito |
| 1D: docas próximas no laboratório (~0,5 m) | Fila de chegada (`docas_vizinhas`, 3 m) e, à noite, **fila de saída** para docas a menos de 1 m (`docas_coladas`); `doca_trocada` proporcional ao espaçamento. O `maze` passou a ter docas a 0,5 m. Depois de duas rodadas com falha, que levaram ao ponto de saída e à espera nele, a terceira foi **válida: 4 de 4, 88 s de sobra** ([ensaio e plano para o laboratório](../sistema/missao-completa.md#docas-coladas-no-laboratório-05-m)) |
| 2: alcance da visão | **Feito** (`e7cf0f6`): `percepcao.alcance` (2 m) vale para tudo; a câmera descarta além dele. Alvos **sorteados** a cada rodada (`--semente`, `--alvos-fixos`) |
| 3.1: lentidão da LLM | **Melhorada:** contexto em duas partes (prefixo em cache), JSON compacto, resposta vazia sem comando. Por decisão: 8,2 → 4,9 s (GPU) e 31 → 15 s (CPU, 4 threads). No Gazebo, mediana de ~13 s e nenhum tempo esgotado. Avaliador, 8 cenários: 3,62 objetos e 93% de cobertura (antes 3,50 e 87%), mas 6,5 ações recusadas por cenário (antes 3,9). **Causa investigada à noite:** 13 de 35 recusas eram a LLM pedindo ao localizador que confirmasse o próprio achado, 12 eram decisões que envelheceram durante a consulta e 10 eram tarefas fora do prazo. Com `pode_confirmar` e `areas_que_cabem` no contexto, os erros reais caíram para **1,5 por cenário**, com o mesmo resultado (3,75 objetos). Detalhes em [arquitetura](../sistema/arquitetura.md#a-llm-coordena-de-fato) |
| 3.2: "onde está" e "vá para a doca" | **Feito:** o código cumpre doca e parar e responde perguntas de estado na hora. Verificado no Gazebo |
| 3.4: prompt com os campos novos | **Feito** |
| 3.6: imagem antiga | **Reconstruída** (`eb10a11aaad1`) |
| 3.9: documentos desencontrados | **Alinhados** (`visao.md`, `missao.md`, `lacunas-simulacao.md`) |

## Próximos passos, em ordem (atualizado em 02/12, à noite)

**Para a entrega de 03/12:**
1. Gravar uma rodada (Gazebo e RViz lado a lado), com uma ordem do operador no meio ("mande robô 2 para a doca", "quanto tempo falta?").

**Logo depois:**
2. Ensaiar as docas a 0,5 m no laboratório ([plano](../sistema/missao-completa.md#docas-coladas-no-laboratório-05-m)).
3. Enxugar o código ([tamanho do código](../sistema/arquitetura.md#tamanho-do-código)).
4. Testar um modelo maior para a orquestração, pelo avaliador.
5. ~~Vigia por robô~~: feito (`missao/vigia.py`), testado com o coordenador derrubado ([vigia](../sistema/missao-completa.md#vigia-por-robô)).

**Depois da entrega (semana 2):**
- mapa do laboratório com nomes reais nas áreas e reserva da porta;
- `subir_lab.sh`;
- rede da frota;
- docas físicas;
- visão para objetos reais, do pedido à detecção ([plano](../../visao/visao.md#do-pedido-à-detecção-plano)).
