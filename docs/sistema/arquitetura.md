# Agentes, ferramentas e comunicação

Visão da arquitetura em 02/12/2026. Este é o diagrama da entrega 2; a fonte editável é [`arquitetura.svg`](arquitetura.svg). Para regerar o PNG:
`google-chrome --headless=new --hide-scrollbars --window-size=1500,980 --screenshot=docs/sistema/arquitetura.png file://$PWD/docs/sistema/arquitetura.svg`

![Arquitetura de equipe_t7](arquitetura.png)

## Papéis

| Agente | Decide | Não decide |
| --- | --- | --- |
| LLM central (orquestrador) | Os alvos do pedido. A área de cada robô, quem confirma cada objeto, quem volta e quando, e as respostas ao operador. Recebe a sugestão do otimizador (distâncias reais no mapa) como ferramenta | O prazo final e a validade das ações: o código recusa ações impossíveis. Desde 02/12 a volta à doca é só por ordem do operador ou com tudo concluído |
| Coordenador | Valida e executa as ações da LLM, mantém a memória da missão, aplica a regra de reserva se a LLM não decidir em 25 s, e mantém a fila de docas e o tempo restante no registro. Cumpre na hora as ordens diretas do operador (doca, parar, ir a um lugar) e responde perguntas de estado; a LLM é avisada e não pode desfazê-las (`missao/ordem.py`). Frase que as regras não entendem: a LLM só classifica a intenção, e o código confere e executa (desde 15/12) | Planejamento de trajetória e desvio de obstáculos, que ficam com o Nav2 |
| Agente por robô (no coordenador) | Executa a rota decidida: escolhe o próximo ponto da área, confirma, volta e acopla, com ações próprias (`Undock`, `NavigateToPose`, `Dock`). Relata eventos ao orquestrador. Hoje é uma parte do processo do coordenador (`ciclo.py`), não um processo separado | Qual área buscar |
| Vigia por robô (processo próprio) | Só em falha: se `/missao/estado` calar em duas checagens de 15 s (30 s) ou o prazo encostar, leva o seu robô à doca, respeitando a fila de docas coladas (`missao/vigia.py`). No laboratório, roda no próprio robô | Nada enquanto o coordenador responde |
| Percepção | Publica o que cada robô vê, com posição no mapa | Estado dos objetos |

## Memória e estados

O coordenador guarda a única memória da missão:
- pontos de observação visitados e reservados;
- estado de cada objeto (`nao_encontrado` → `localizado` → `em_confirmacao` → `concluido`), com o relato e a confirmação;
- fase de cada robô (`saindo`, `buscando`, `confirmando`, `retornando`, `acoplando`, `acoplado`).

Tudo vai para o registro `.jsonl`, com o tempo desde o início.

## Garantias que não dependem da LLM

- A confirmação exige outro robô, o mesmo objeto e posição dentro da tolerância.
- Uma tarefa só é atribuída se ida, volta e acoplamento couberem no tempo restante com margem.
- O robô volta à doca por ordem do operador, com todos os objetos concluídos ou pelo prazo (religado em 09/12; de 02/12 a 09/12 o prazo não chamava de volta).
- Uma consulta lenta à LLM nunca para um robô: ela roda em paralelo e a regra determinística vale enquanto não há resposta.
- Se o processo do coordenador cair, o vigia de cada robô o leva à doca (`missao/vigia.py`; testado com `kill -9` em 02/12).

## Lendo o diagrama, caixa por caixa

O diagrama mostra **quem existe**; esta seção diz **o que cada caixa faz de fato** e onde está o código. Para a sequência no tempo, veja [a vida de uma rodada](vida-de-uma-rodada.md); para os termos, o [glossário](glossario.md); para os requisitos do enunciado, [requisitos](requisitos-do-enunciado.md).

| Caixa do diagrama | O que faz, em concreto | Código |
| --- | --- | --- |
| **Operador** | Digita ou fala uma frase; `falar.sh` a publica em `/missao/comando` e mostra `/missao/resposta` | `falar.py`, `scripts/falar.sh` |
| **Coordenador (5 Hz)** | Um nó ROS 2 com um laço que decide a cada 0,2 s. É onde ficam a memória, a validação e o registro | `coordenador.py` |
| **Ordens diretas** | Comandos sem ambiguidade ("mande o robô 2 para a doca", "parem todos", "onde está o robô 1?") são entendidos e cumpridos **pelo código**, sem esperar a LLM; a LLM é só avisada e não pode desfazê-los | `ordem.py`, `ciclo._ordem_doca` |
| **Memória da missão** | Um objeto `Missao` na RAM: pontos visitados e reservados, estado de cada objeto, fase de cada robô, relatos. É a única fonte de verdade; só o registro `.jsonl` sobrevive à rodada | `logica.py` |
| **Validador e regras fixas** | Quatro coisas distintas: (1) o **esquema restrito** corta ações impossíveis antes de a LLM responder; (2) `validar` recusa o que sobrou (robô ou área inexistente, não cabe no prazo); (3) a **confirmação por outro robô** é regra do código; (4) a **regra de reserva** (25 s sem decisão; 20 s até 10/12) vale sempre. Desde 02/12 não há volta por prazo (`logica.cabe` sempre aceita) | `orquestrador.esquema/validar`, `ciclo._reserva` |
| **Agentes por robô** | Para cada robô, uma máquina de fases (`saindo → livre → buscando → confirmando → retornando → acoplando → acoplado`) que escolhe o próximo ponto da área da rota, confirma, volta e acopla **sem esperar a LLM** | `ciclo.py`, `logica.proxima_na_area` |
| **Filas de saída e de acoplamento** | Docas a ~0,5 m: os robôs desacoplam e acoplam um de cada vez, para não se tocarem | `ciclo._desacoplar_em_fila/_acoplar_em_fila` |
| **Supervisão** | `/missao/marcadores` desenha o RViz; `/missao/estado` é o resumo e o pulso; o `.jsonl` é o registro | `coordenador.Ros.publicar`, [registro e supervisão](registro-e-supervisao.md) |
| **LLM orquestradora** | Um `llama-server` local. Cada consulta leva, na mensagem de sistema, o prompt fixo (`SISTEMA`) e o bloco `MISSAO`, que ficam em cache; na mensagem do usuário, o bloco `ESTADO`. Devolve JSON compacto com ações, no máximo uma por robô. A saída é presa por um esquema JSON gerado do estado atual | `llm.py`, `orquestrador.py`, `scripts/llm.sh` |
| **As ações** | `seguir_plano` aprova o plano do planejador; `planejar` dá uma rota de áreas a um robô (com `foco`); `buscar` manda a uma área; `confirmar` designa o verificador; `voltar` e `parar` só entram no esquema se houver comando do operador ou todos os objetos concluídos | `orquestrador.py` |
| **Planejador conjunto (ferramenta)** | Para cada combinação de áreas por robô: ordena as áreas pelo vizinho mais próximo, estima o tempo (ida + `por_ponto` × pontos + volta + acoplamento) e descarta o que passa do prazo. Escolhe a que **cobre mais pontos** e, empatando, a que termina antes. Roda **antes** da LLM; o resultado vai no `ESTADO` como `plano_sugerido` | `orquestrador.planejar_rotas` |
| **Percepção (um nó para os 3)** | Para cada quadro de cada robô: detector → caixa → profundidade → ponto no frame da câmera → TF → ponto no `map` → `/missao/observacao`. Descarta o que está além do alcance ou abaixo da confiança | `percepcao_camera.py`, `detectores.py` |
| **Alcance de 2 m (força o deslocamento)** | A percepção ignora detecções a mais de 2 m. Sem isso, um robô num ponto central "veria" a sala inteira e a busca distribuída perderia o sentido; com 2 m, é preciso passar perto. É o mesmo valor no planejador e na percepção simulada | `config/*.yaml` (`percepcao.alcance`) |
| **Detector: cor hoje, YOLOE/YOLO-World e VLM depois** | O detector é plugável (`detectar(imagem, alvos)`). Hoje: HSV (`hsv`), YOLOE só classe (`yoloe`) e YOLOE com cor na máscara (`yoloe_hsv`). Um VLM para conferir atributos compostos é plano, não código | `detectores.py`, [visão](visao.md) |
| **Nav2 + AMCL** | Localizam o robô no mapa e executam `navigate_to_pose`. Um par por robô, no namespace dele | pacotes oficiais `turtlebot4_navigation` e `nav2` |
| **Create 3 · OAK-D** | A base (`undock`, `dock`, odometria, sensores de desnível) e a câmera RGB-D | pacotes oficiais; simulados em `sim/` |
| **Vigia** | Um processo por robô que **só ouve** `/missao/estado`. Se o pulso calar em duas checagens de 15 s (30 s) ou o prazo encostar, cancela o que o robô fazia, vai ao ponto de espera, respeita a fila de docas e acopla. Se o coordenador voltar antes, não faz nada | `vigia.py` |
| **Rodapé: "Sem LLM… Sem coordenador…"** | Os dois níveis de degradação. LLM caiu: os agentes seguem a última rota e a regra de reserva age. Coordenador caiu: os vigias levam os robôs às docas (a busca para, mas a rodada continua válida) | `ciclo._reserva`, `vigia.py` |

Duas leituras que o diagrama sugere e que **não** valem:
- As setas "ações" do coordenador aos robôs são **ações do ROS 2** (`undock`, `navigate_to_pose`, `dock`), não mensagens a processos de agente. O agente por robô vive dentro do coordenador.
- "LLM central" não significa que a LLM controla os robôs. Ela escolhe áreas, designa verificadores e responde ao operador; trajetória e desvio ficam com o Nav2, e as regras fixas com o código.

## Revisão de 02/12/2026

### Comparação com a macroarquitetura de referência

A referência é um esboço do veterano, feito há alguns dias. A imagem fica só nas máquinas do trio (`contexto/ref_arquitetura.jpeg`, fora do Git). Ela mostra:
- **um nó central** que recebe o pedido em linguagem natural, com estado do mundo, coordenador LLM, validador (regra fixa se falhar), reserva de zonas e registro com painel;
- **um agente por robô**, com estado local e prazo, sobre Nav2, doca e câmera;
- **um detector** compartilhado pelos três robôs;
- **duas regras:** se o central cair, cada agente segue a sua zona e volta no prazo; a confirmação é sempre feita por outro robô.

Serve de comparação, não de regra.

| Bloco da referência | O que temos | Avaliação |
| --- | --- | --- |
| Pedido em linguagem natural | `llm.interpretar_pedido`: a LLM escolhe ids de um catálogo fechado (`catalogo` no YAML) | Funciona para objetos conhecidos. Objetos fora do catálogo não entram (ver [visão: do pedido à detecção](visao.md#do-pedido-à-detecção-plano)) |
| World state (robôs, zonas, objetos) | `logica.Missao`: robôs, áreas, pontos, objetos, avistamentos | Alinhado |
| Resumo JSON → LLM coordinator | `orquestrador.contexto`: `MISSAO` fixa + `ESTADO`, Qwen3.5-4B local | Alinhado |
| Validator ("regra fixa se falhar") | Esquema restrito pelo estado, `validar`, regra de reserva após 25 s, prazo pelo código | Alinhado e mais forte: a regra fixa vale também quando a LLM responde errado |
| Traffic scheduler (reserva de zonas) | Áreas como **preferência** (exclusivas pioraram: 2,60 contra 3,87 objetos), fila de acoplamento e de saída das docas | **Falta a reserva de passagens estreitas.** No `maze` os corredores são largos; no laboratório, a **porta do canto** é o gargalo para três robôs. O ensaio do dia 4 (`sim/coordenar.py`) tinha reserva de passagem, mas ela não foi levada à missão. Fazer quando o mapa existir: passagens no YAML, um robô por vez |
| Logger + dashboard | `logs/missao-*.jsonl` e RViz (mapa, pontos, objetos, fases, placar e, desde 02/12, a última decisão da LLM) | Alinhado |
| Agente por robô (estado local, deadline) | Agentes lógicos dentro do coordenador (`ciclo.py`): seguem a rota sozinhos, sem esperar a LLM | Diferença: não são processos separados. Se a **LLM** cair, os agentes seguem a rota (visto em 01/12, com 5 consultas sem resposta). Se o **processo do coordenador** cair, ninguém manda os robôs voltarem |
| "Se o central cair, o agente segue a zona e volta no deadline" | Para a LLM: os agentes seguem a rota. Para o coordenador: **vigia por robô** (`missao/vigia.py`, 02/12), um processo próprio que leva o robô à doca se o pulso `/missao/estado` calar | A busca não continua sem o coordenador, só a volta. Garante a validade da rodada, que é obrigatória. Continuar buscando sem o central é o passo seguinte, se o trio quiser descentralizar mais |
| Nav2 · dock · câmera por robô | Ações oficiais `/robotN/undock`, `navigate_to_pose` e `dock`, `amcl_pose`, câmera OAK-D | Alinhado |
| Detector: um serviço para os 3, no notebook ou no Pi | `percepcao_camera.py`: um nó no PC para os três robôs, com detector plugável | Alinhado. No Pi, não: o Raspberry Pi 4 do TurtleBot não aguenta um detector de vocabulário aberto |
| Confirmação sempre por outro robô | Regra no código, com tolerância de 0,5 m | Alinhado |

### Nós e tópicos

| Nó | Publica | Assina |
| --- | --- | --- |
| `coordenador` (`missao/coordenador.py`) | `/missao/resposta`, `/missao/estado`, `/missao/marcadores`; ações dos robôs | `/missao/comando`, `/missao/observacao`, `/robotN/amcl_pose` |
| `percepcao_camera` ou `percepcao_simulada` | `/missao/observacao` (`{robo, objeto, x, y, confianca}`), `/missao/deteccoes`, `/missao/robotN/deteccoes_imagem` | Câmera e TF de cada robô, ou `amcl_pose` |
| `falar.py` (`scripts/falar.sh`) | `/missao/comando` | `/missao/resposta` |

A estrutura está boa para o tamanho do projeto: o que é de cada robô fica no namespace dele, e o que é da missão fica em `/missao`. As mensagens são `std_msgs/String` com JSON; mensagens próprias pediriam um pacote ament só para isso. Melhoria pequena e útil: incluir em `/missao/observacao` o instante da imagem, porque hoje o coordenador usa o instante de chegada.

### A LLM coordena de fato?

Sim, no nível de **rotas por área, confirmações e ordens**. Os pontos dentro da área e o acoplamento ficam com o código; a volta, desde 02/12, com o operador ou com todos os objetos concluídos.

| Fonte | Decisões da LLM | O que ela pediu |
| --- | --- | --- |
| Gazebo, 02/12 (1 rodada) | 16 | 10 `seguir_plano` (aprova o planejador), 9 `planejar` e 9 `buscar` próprios (depois da ordem de doca), 3 `confirmar`, 2 `voltar`. Das 3 confirmações, 2 foram designadas pela LLM e 1 pela regra de reserva |
| Avaliador, 8 cenários | 135 | 81 `seguir_plano`, 80 `confirmar`, 25 `buscar`, 7 `planejar`, 10 `voltar`, 4 `parar` |

No `maze`, sem nomes de lugares, a LLM aprova o planejador na maior parte das vezes. Quem calcula as rotas é a ferramenta dela. Isso é coerente com a referência ("o central decide; os robôs têm autonomia local"). O ganho próprio da LLM aparece com pistas no pedido, lugares com nome real e ordens do operador.

**Ações barradas pelo código** são ações da LLM que a validação recusou. Em 8 cenários, 35 recusas em 135 decisões:

| Causa | Quantas | Tratamento |
| --- | --- | --- |
| Pedir ao robô que localizou para confirmar o próprio achado | 13 | Contexto com `pode_confirmar` por objeto (02/12) |
| Decisão velha: o objeto foi concluído ou a área esgotada durante a consulta | 12 | Efeito da latência, não erro. Passou a ser registrada como `acao_obsoleta` |
| Área ou confirmação que não cabe mais no prazo do robô | 10 | Contexto com `areas_que_cabem` por robô, quando alguma deixou de caber (02/12) |

### Pontos fracos e o que ainda não está pronto

1. **Visão real:** só há o detector por cor, que serve aos cilindros do Gazebo. Falta o detector para objetos reais e a interpretação de descrições livres.
2. **Mapa do laboratório** com o corredor e a reserva da porta.
3. **Subida no laboratório** (`subir_lab.sh`), rede da frota e Discovery Server.
4. **Docas a ~0,5 m:** saída e chegada em fila, com ponto de saída. Uma rodada válida no Gazebo; falta repetir e ensaiar no laboratório, onde o infravermelho e as docas reais podem se comportar diferente ([plano](missao-completa.md#docas-coladas-no-laboratório-05-m)).
5. **Coordenador como ponto único de falha:** mitigado pelo vigia por robô (volta à doca). A busca ainda depende do coordenador.
6. **Qualidade do modelo de 4B:** ainda erra, mas o código barra. Um modelo maior não foi testado.
7. **Gravação** da rodada para a entrega.

### Tamanho do código

Vidal fez a patrulha com ~840 linhas. equipe_t7 tem ~3.800 linhas em `missao/`, fora os testes, porque faz a missão inteira: docas, busca, confirmação, LLM, ordens, visão e avaliador. O maior arquivo é `ciclo.py` (~1.000 linhas). Dá para enxugar sem perder função, **depois da entrega**, para não mexer em código que funciona na véspera:
- tirar as estratégias de comparação `proxima`, `gulosa` e `particao` de `logica.py`, mantendo `llm` e `plano`, que é a linha de base sem LLM;
- arquivar o ensaio do dia 4 (`sim/coordenar.py`, `docs/coordenacao.md`) e a patrulha (`scripts/patrulha.py`), que a missão já cobre;
- separar de `ciclo.py` as ordens do operador e o pedido novo, que somam ~350 linhas, para `ordem.py`, onde já está a interpretação;
- não acrescentar funções fora do enunciado. Pedido novo, troca de objeto e avistamentos ficam, mas congelados.

## Da simulação para o mundo real

A arquitetura é a mesma nos dois casos. O que muda está na configuração e em duas peças com contrato já definido. Ordem sugerida depois da entrega da semana 1:

| Camada | Simulação (hoje) | Mundo real | O que fazer |
| --- | --- | --- | --- |
| Mapa e áreas | `maze` oficial, áreas nomeadas por direção | `lab_final_editado` (07/12): sala e corredor, com o limite do corredor como parede virtual | ~~Escanear o mapa~~ (feito), apontar `mapa` em `missao/config/lab.yaml`, rodar `missao/gerar_pontos.py` e conferir a imagem. **Trocar `nome` e `descricao` das áreas** pelos lugares reais (por exemplo "corredor esquerdo", "bancada da janela"): é disso que a LLM tira o raciocínio semântico |
| Docas e tempos | Spawn do launch; `velocidade`, `por_ponto` e `acoplar` medidos no Gazebo | Docas físicas | Medir a pose de cada robô acoplado e apagar `provisorio`. Rodar `missao/testar_docas.sh` com um robô por vez e calibrar `velocidade`, `acoplar` e `por_ponto` |
| Relógio | `use_sim_time:=true` | Relógio do sistema | Rodar o coordenador sem `use_sim_time` |
| Rede | Rede Docker `isac` | Wi-Fi do laboratório com Discovery Server | [Rede e docas da frota](../laboratorio/rede-e-docas-da-frota.md). O coordenador já não assina o feedback das ações, o que poupa ~300 mensagens/s no Wi-Fi |
| Subida dos robôs | `sim/sim.launch.py` + `scripts/subir.sh` | Cada robô sobe o próprio bringup; o PC sobe localização e Nav2 por namespace | **A fazer:** um `scripts/subir_lab.sh` no padrão do `up.sh` de Vidal, para três robôs (localização → pose da doca → Nav2, com repetição em `Aborting bringup`) |
| Percepção | `missao/percepcao_simulada.py` | `missao/percepcao_camera.py` | Contrato, tópicos (`percepcao.topicos`), geometria pixel → mapa e TF prontos e testados. **A fazer:** o detector (classe com `detectar(imagem, alvos)`): YOLO-World ou YOLOE para a classe e verificação de cor e atributo por recorte, ou um VLM. O Qwen3.5-4B já lê imagens (`ISAC_LLM_VISAO=1`) e pode servir para conferir recortes |
| LLM | Qwen3.5-4B local, na GPU do notebook pelo Vulkan | A mesma, na GPU Arc do PC do laboratório | Medida em 10/12: ~5 s por decisão depois dos ajustes ([registro](../registros/2026-12-10-latencia-llm/README.md)). O banco `missao/testar_llm.py` e o `missao/medir_llm.py` comparam modelos com os mesmos pedidos |
| Coordenador e orquestração | `missao/coordenador.py`, `estrategia: llm` | Igual | Nada muda. Comandos pelo `scripts/falar.sh`; "mande robô 2 para a doca", "parem todos" e perguntas de estado são cumpridos pelo código, sem esperar a LLM. Docas próximas: fila em `acoplamento.docas_vizinhas` |

Riscos que só aparecem no real e já têm onde ser medidos: a rede com três robôs (`rede-frota.md`), o tempo de acoplamento (`testar_docas.sh`), o erro de localização na confirmação (a tolerância em `confirmacao.tolerancia`) e a latência da LLM no PC do laboratório.
