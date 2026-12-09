# Entrega final: o que ainda falta

Levantamento de 09/12/2026. Junta, num lugar só, o que falta para a entrega final com os robôs reais no laboratório.

**Fontes:**
- o enunciado (8 requisitos e 5 entregas): [requisitos](../sistema/requisitos-do-enunciado.md);
- a [entrega 1](entrega-1-relatorio.md);
- os [próximos passos da visão](../../visao/proximos-passos.md);
- o [estudo dos setores](../registros/2026-12-07-setores-do-mapa/CONTEXTO.md);
- as [docas medidas em 08/12](../../mapas/pontos_doca.md).

**Como ler:** a seção 1 tem os **tópicos gerais**, um por bloco de trabalho. A seção 2 abre cada bloco em **tarefas específicas**, com o estado e do que cada uma depende. A seção 3 mostra a ordem sugerida. Atualize a coluna "Estado" conforme as tarefas fecharem.

Legenda: ⬜ não começado · 🟨 em andamento ou parcial · ✅ pronto · ❓ falta decidir.

## 1. Visão geral

| # | Bloco | Para quê (enunciado) | Estado |
| --- | --- | --- | --- |
| A | Mapa, docas e localização dos três robôs | Requisito 1 (mapa único e mesmo referencial) e 6 (saída e reacoplamento) | 🟨 Mapa pronto; docas provisórias |
| B | Navegação dos três robôs ao mesmo tempo | Requisito 6 (metas válidas para o Nav2) | ⬜ Nunca rodou com três robôs reais |
| C | Setores e estratégia de busca | Requisito 4 (distribuir a busca) | 🟨 Estudado; nada implementado |
| D | Visão com os objetos reais | Requisito 2 (identificar e estimar a posição) | 🟨 Modelo na câmera; faltam objetos e calibração |
| E | Agentes, LLM e regras de coordenação | Requisitos 3, 4, 5 e 7 | 🟨 Funciona no Gazebo; falta adaptar ao laboratório |
| F | **Ferramenta de visualização da task (mapa e chat)** | Requisito 8 (uma só visão) | ⬜ Hoje só há o RViz e o `falar.sh` |
| G | **Diagrama dos agentes, ferramentas e comunicação** | Entrega 2 | 🟨 Existe o de 02/12, da simulação |
| H | Demonstração, registro e relatório final | Entregas 1, 3, 4 e 5 | ⬜ |
| I | Infraestrutura e organização do repositório | Tudo acima | 🟨 |

## 2. Tarefas específicas

### A. Mapa, docas e localização

| # | Tarefa | Estado | Depende de / observação |
| --- | --- | --- | --- |
| A1 | Mapa final do laboratório (`mapas/lab_final_editado`) | ✅ 07/12 | `free_thresh` corrigido em 07/12 |
| A2 | Medir a pose das 3 docas com incerteza abaixo de 0,1 m | 🟨 | Em 08/12 deu 0,29–0,40 m, valores provisórios em `mapas/pontos_doca.md`. Andar mais antes de acoplar ([guia](../laboratorio/docas-no-mapa.md)) |
| A3 | Confirmar com o Victor o lugar final das docas | ❓ | Lado a lado na parede direita da sala, a ~0,6 m |
| A4 | Pôr as docas no `lab.yaml`, sem `provisorio`, e definir qual robô usa cada doca | ⬜ | A2 |
| A5 | Marcar as docas como obstáculo no mapa (`lab-edicoes.yaml`), porque o lidar não as vê | ⬜ | A2 |
| A6 | Localizar os três robôs ao mesmo tempo no mesmo mapa (um AMCL por robô) | ⬜ | `lab.sh robot1 robot2 robot3`; conferir o `create3_repub` no robot1 e no robot3 |
| A7 | Testar `Undock` e `Dock` com as docas a 0,6 m (o infravermelho de uma doca pode atrapalhar a vizinha) | ⬜ | No Gazebo, 0,5 m funcionou; no real, nunca foi testado |

### B. Navegação com três robôs

| # | Tarefa | Estado | Depende de / observação |
| --- | --- | --- | --- |
| B1 | Decidir onde roda o Nav2 de cada robô | ❓ | Em 26/11, o Nav2 no PC saturou o Wi-Fi, e no robô sobrecarregou o Raspberry Pi. **Bloqueia B2 a B4** |
| B2 | Medir o tráfego no Wi-Fi com os três robôs (scan, odometria, TF, detecções) | ⬜ | [PC do laboratório](../laboratorio/pc-do-laboratorio.md#a-medir-neste-pc-antes-de-decidir) |
| B3 | Um robô indo e voltando pela porta da sala (~0,70 m) com o Nav2 | ⬜ | Inflação de 0,45 m pode tornar a passagem cara; ajustar se ele recusar |
| B4 | Três robôs navegando juntos sem se bater | ⬜ | B1, C4 |

### C. Setores e busca

| # | Tarefa | Estado | Depende de / observação |
| --- | --- | --- | --- |
| C1 | `gerar_pontos.py` aceitar setores desenhados (polígonos com nome no YAML) | ⬜ | O k-means atravessa a porta ([estudo](../registros/2026-12-07-setores-do-mapa/README.md)) |
| C2 | Desenhar 6 a 8 setores com nomes de lugar (sala por lados da bancada, junção, corredor em 3 trechos) | ⬜ | C1; `scripts/marcar_mapa.py` |
| C3 | Fixar o espaçamento dos pontos (hoje 1,2 m; o estudo sugere 1,8 m) | ❓ | Depende do alcance real da detecção (D4) |
| C4 | **Semáforo da porta:** um robô por vez, controlado pelo coordenador (código), não pela LLM | ⬜ | Reaproveitar a fila das docas coladas em `ciclo.py` |
| C5 | Ordem de saída: o primeiro vai ao mais longe e o último fica na sala | ⬜ | Regra ou dica para o planejador |
| C6 | Girar em cada ponto (3 vistas ou volta inteira), em vez de olhar numa direção só | ❓ | Medir quanto tempo custa; cabe nos 10 s por ponto |
| C7 | Separar "visto" de "desistido" na cobertura | ⬜ | Hoje um ponto inalcançável conta como coberto |
| C8 | Rodar o avaliador com a LLM e pistas, para medir se setores menores ajudam | ⬜ | `scripts/llm.sh` no ar; dezenas de minutos por configuração |

### D. Visão com os objetos reais

| # | Tarefa | Estado | Depende de / observação |
| --- | --- | --- | --- |
| D1 | YOLO11n próprio dentro da OAK-D e `no_camera.py` | ✅ 07/12 | Ver [visao.md](../../visao/visao.md) |
| D2 | Posição do objeto pela projeção no chão; observação no mapa para o coordenador | 🟨 | Calibrado só no robot1 (6 cm de erro). Commit `7dec108` na `main` |
| D3 | Garrafa: duas da cena de teste não foram detectadas; decidir a abordagem | ❓ | Ver próximos passos da visão, item 1 |
| D4 | Medir o **alcance real** de cada objeto (0,5, 1 e 2 m), parado e andando | ⬜ | Define C3 e C6 |
| D5 | Medir a bola de vôlei e o urso; resolver o cubo mágico (não é classe do COCO) | 🟨 | Cubo: só o `ep30` detectou, em 21–39% dos quadros |
| D6 | Medir as cores da garrafa na câmera real (amarelo, azul, verde, laranja, branco, marrom, rosa) | ⬜ | A cor é definida na hora da rodada |
| D7 | Calibrar a projeção em cada robô | ⬜ | Hoje só o robot1 |
| D8 | Conferir com trena a posição publicada, incluindo o desvio lateral | ⬜ | |
| D9 | Funcionamento longo e com o robô em movimento | ⬜ | Nunca testado |

### E. Agentes, LLM e coordenação

| # | Tarefa | Estado | Depende de / observação |
| --- | --- | --- | --- |
| E1 | Catálogo da prova no `lab.yaml` (garrafa, bola, cubo, urso) | ✅ 08/12 | Commit `7dec108` |
| E2 | Descrições dos setores com nomes reais, para a LLM raciocinar com lugares | ⬜ | C2 |
| E3 | **Decidir a volta por prazo.** Hoje está desligada (02/12), mas o enunciado exige os três nas docas no prazo | ❓ | Alternativa: opção no YAML que religa a volta automática |
| E4 | Medir a latência da LLM no PC do laboratório | ⬜ | Os números atuais são do notebook |
| E5 | Aplicar as sugestões do Roberto para baixar a latência (`ESTADO` enxuto, campos estáveis primeiro, `--cache-reuse`) | ⬜ | [sugestões](../roberto_sugestoes.md) |
| E6 | Agente por robô como processo próprio? Hoje é um objeto dentro do coordenador; só o vigia é processo separado | ❓ | Limitação já registrada no requisito 3 |
| E7 | Tolerância da confirmação (hoje 0,5 m, provisória) | ❓ | Perguntar ao professor |
| E8 | Vigia (`vigia.py`) em cada robô real | ⬜ | Garante a volta se o coordenador cair |
| E9 | Ordens do operador com os lugares do laboratório ("robot2, vá até a junção") | ⬜ | C2 |

### F. Ferramenta de visualização da task (mapa e chat)

Hoje a "visão única" é o RViz com marcadores, mais o `scripts/falar.sh` num terminal. A ideia é **uma tela só** com o mapa e um chat com o sistema.

| # | Tarefa | Estado | Depende de / observação |
| --- | --- | --- | --- |
| F1 | Escolher a tecnologia: página web própria (com `rosbridge`), Foxglove ou painel no RViz | ❓ | Página web: mais trabalho e mais controle. Foxglove: rápido, mas o chat é limitado |
| F2 | **Mapa:** robôs com nome e posição, docas, setores com nomes, pontos visitados e não visitados | ⬜ | `/missao/marcadores` e `/missao/estado` já existem |
| F3 | **Objetos:** estado de cada um (não encontrado, localizado, concluído), quem viu e quem confirmou | ⬜ | Requisito 5 |
| F4 | **Painel:** tempo restante, objetos concluídos sobre o total, fase de cada robô | ⬜ | Requisito 8 |
| F5 | **Decisões:** histórico das decisões da LLM e das regras, com o motivo | ⬜ | Requisito 8 ("decisões numa só visão") |
| F6 | **Chat:** o operador manda o pedido inicial e ordens; o sistema responde (as mesmas ordens e perguntas do `falar.sh`) | ⬜ | `missao/falar.py` / tópico de ordens |
| F7 | Rodar no PC do laboratório sem pesar no Wi-Fi nem travar o VS Code | ⬜ | Hoje o RViz trava o VS Code. Uma página no navegador pode resolver |
| F8 | Opcional: a imagem de uma câmera na tela | ❓ | Custa ~0,7 MB/s por robô no Wi-Fi |
| F9 | Guia de uso e captura para o vídeo da demonstração | ⬜ | H2 |

### G. Diagrama dos agentes, ferramentas e comunicação

O diagrama de 02/12 ([`arquitetura.png`](../sistema/arquitetura.png), fonte [`arquitetura.svg`](../sistema/arquitetura.svg)) mostra a simulação. Precisa refletir o laboratório.

| # | Tarefa | Estado | Depende de / observação |
| --- | --- | --- | --- |
| G1 | Visão dentro da OAK-D de cada robô, no lugar da percepção no PC | ⬜ | D2 |
| G2 | Onde roda cada processo: PC, Raspberry Pi e câmera | ⬜ | B1 |
| G3 | Ferramentas da LLM (planejador de rotas, ações permitidas) e o que é regra fixa (semáforo da porta, fila das docas, vigia) | ⬜ | C4, E3 |
| G4 | Comunicação: tópicos, ações e Wi-Fi / Discovery Server | ⬜ | |
| G5 | Ferramenta de visualização e chat no diagrama | ⬜ | F1 |
| G6 | Atualizar o texto de [arquitetura.md](../sistema/arquitetura.md) junto com o diagrama | ⬜ | |

### H. Demonstração, registro e relatório

| # | Tarefa | Estado | Depende de / observação |
| --- | --- | --- | --- |
| H1 | Rodada completa no laboratório: docas → busca → confirmação → docas, em até 10 min | ⬜ | A a E |
| H2 | Gravar o vídeo da demonstração (laboratório e tela de supervisão lado a lado) | ⬜ | H1, F |
| H3 | Escolher a rodada que vai como prova e anotar o commit, o log e a configuração | ⬜ | H1 |
| H4 | Registro: o `.jsonl` de cada rodada, com observações, decisões, objetos e tempos | 🟨 | Já existe na simulação; conferir no real |
| H5 | Guia "rodar a missão no laboratório" do zero, testado por outra pessoa do trio | ⬜ | Entrega 1 (instruções de execução) |
| H6 | Relatório final: resultados, intervenções do operador, falhas e limitações | ⬜ | H1; partir da [entrega 1](entrega-1-relatorio.md) |
| H7 | Perguntas em aberto ao professor: tolerância, LLM aceita, demonstração no robô real | ❓ | E7 |

### I. Infraestrutura e repositório

| # | Tarefa | Estado | Depende de / observação |
| --- | --- | --- | --- |
| I1 | Juntar as branches: `multi_agentes` não tem os commits de visão de 08/12 que estão na `main` | ❓ | Combinar com o trio |
| I2 | Refazer a imagem Docker quando o Dockerfile mudar (`./scripts/build.sh`) | 🟨 | Imagem de 07/12 com teleop e câmera comprimida |
| I3 | Testes (`missao/test_*.py`) passando depois das mudanças do laboratório | ⬜ | |
| I4 | Memória e CPU do PC numa rodada com os três robôs | ⬜ | [PC do laboratório](../laboratorio/pc-do-laboratorio.md) |

## 3. Caminho crítico (ordem sugerida)

1. **Destravar o laboratório:** A2–A5 (docas) e **B1 (onde roda o Nav2)**. Sem isso, nada roda com três robôs.
2. **Um robô fazendo a missão inteira:** B3, D4 e uma rodada só com o robot2.
3. **Três robôs:** A6, A7, B4, C4 (porta) e E3 (volta por prazo).
4. **Busca boa:** C1, C2, E2, D5–D7.
5. **Em paralelo, desde já, sem robô:** F (ferramenta de visualização) e G (diagrama). Não dependem do laboratório e podem ser feitos por quem não estiver com os robôs.
6. **Fechamento:** H1 → H2 → H3 → H6.
