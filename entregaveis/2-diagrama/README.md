# Entrega 2: agentes, ferramentas e comunicação

Este é o diagrama do sistema que fez as rodadas completas de 18/12/2026 ([registro](../4-registro/README.md)). A fonte é [`arquitetura.mmd`](arquitetura.mmd), em Mermaid; o GitHub desenha o bloco abaixo.

```mermaid
flowchart LR
  OP([Operador]):::ext

  subgraph PC["PC do laboratório"]
    direction TB
    subgraph PAINEL["Painel web :8090 (painel/)"]
      WEB[mapa · conversa · decisões]
    end
    subgraph LAB["container isac-lab (ROS 2 Humble)"]
      direction TB
      COORD["Coordenador<br/>coordenador.py + ciclo.py + logica.py<br/>memória dos objetos e áreas · regras fixas<br/>(porta, fila das docas, confirmação por outro robô no setor)"]
      AG["Agente de cada robô ×3<br/>(Executor: fases e metas)"]
      CLS["Classificador de comandos<br/>llm.py"]
      ORQ["Orquestrador<br/>orquestrador.py<br/>seguir_plano · planejar · buscar · confirmar · voltar · parar"]
      PLAN["Planejador de rotas<br/>(ferramenta da LLM)"]
      VIS["Visão no PC<br/>visao/no_pc.py (YOLO + profundidade)"]
      VIG["Vigia de cada robô ×3<br/>vigia.py"]
      NAV["Nav2 + AMCL de cada robô<br/>subir_lab.sh"]
    end
    subgraph LLM["container isac-llm"]
      LLMS["llama-server :8080<br/>uma LLM central"]
    end
  end

  subgraph R["Cada robô (robot1..3): Wi-Fi + Fast DDS Discovery Server"]
    direction TB
    subgraph PI["Raspberry Pi 4"]
      BR["bringup TurtleBot 4<br/>(create3_republisher, RPLidar)"]
      DS["Discovery Server"]
    end
    C3["Create 3<br/>base · doca · odometria"]
    OAK["OAK-D (driver de fábrica)<br/>prévia 640 a 10 Hz · profundidade 640x360 a 5 Hz"]
  end

  OP -->|texto| WEB
  WEB -->|/missao/comando| COORD
  COORD -->|"/missao/resposta · /missao/estado"| WEB
  COORD --> AG
  COORD --> CLS
  COORD --> ORQ
  ORQ --> PLAN
  ORQ -->|HTTP| LLMS
  CLS -->|HTTP| LLMS
  OAK -->|"/robotN/oakd/rgb/preview/image_raw/compressed<br/>/robotN/oakd/stereo/image_raw/compressedDepth"| VIS
  VIS -->|"/robotN/visao/deteccoes"| WEB
  VIS -->|/missao/observacao| COORD
  AG -->|"ação NavigateToPose"| NAV
  NAV -->|cmd_vel| BR
  AG -->|"ações Undock · Dock"| BR
  C3 --- BR
  OAK --- BR
  DS -.- BR
  BR -->|"/robotN/odom · dock_status · tf"| COORD
  BR -->|"scan · odom · tf"| NAV
  NAV -->|"/robotN/amcl_pose"| COORD
  COORD -.->|"/missao/estado (1 Hz)"| VIG
  VIG -.->|"se o estado calar: NavigateToPose e Dock"| NAV

  classDef ext fill:#eee,stroke:#888;
```

**Onde roda cada coisa:**
- **No PC do laboratório:** tudo o que decide. Isso inclui a localização (AMCL) e o Nav2 de cada robô, a visão, o coordenador, a LLM e o painel.
- **Em cada robô:** só o bringup de fábrica do TurtleBot 4 (base Create 3, lidar, câmera OAK-D) e o servidor de descoberta do Fast DDS. Nada é instalado nem gravado nos robôs.
- **A subida** é um comando só: `./scripts/painel.sh robot1 robot2 robot3` ([instruções](../1-codigo-e-instrucoes/README.md)).

## Papéis

| Agente | Decide | Não decide |
| --- | --- | --- |
| **LLM central** (orquestrador, `missao/orquestrador.py`) | A rota de áreas de cada robô, quem confirma cada objeto, quem volta e quando, e a revisão do plano a cada evento ou a cada 60 s. Usa como ferramenta o planejador de rotas, que calcula com as distâncias reais no mapa. | O prazo, a validade das ações e as regras de segurança, que ficam com o código |
| **Classificador de comandos** (a mesma LLM, `missao/llm.py`) | Transforma a frase do operador num pedido (ids do catálogo, quantidade, cor), numa ordem ou numa pergunta. As frases inequívocas o código resolve antes, sem a LLM ([ADR-002](../../docs/decisoes/ADR-002-comandos-codigo-antes-da-llm.md)). | O que fazer com o pedido |
| **Coordenador** (`missao/coordenador.py`, `ciclo.py`, `logica.py`) | Valida e executa as ações da LLM e guarda a única memória da missão. Aplica as regras fixas e a regra de reserva quando a LLM não decide em 25 s. Cumpre na hora as ordens diretas do operador. | A estratégia, enquanto a LLM responde |
| **Agente de cada robô** (`Executor` em `coordenador.py`, com as fases em `ciclo.py`) | Segue a rota sozinho: escolhe o próximo ponto da área, vai confirmar, volta e acopla, sem esperar a LLM. Só sai para o 1º ponto depois do 1º quadro da câmera. | A área e o objeto a confirmar |
| **Vigia de cada robô** (`missao/vigia.py`, um processo por robô) | Só em falha: se `/missao/estado` calar em duas checagens de 15 s, ou se o prazo encostar, leva o seu robô à doca, respeitando a fila das docas coladas. | Nada enquanto o coordenador responde |
| **Visão** (`visao/no_pc.py`, um processo para os três robôs) | Detecta os objetos do catálogo (YOLO11n ajustado com o cubo mágico) e estima a posição no mapa pela profundidade, ou pelo chão quando a profundidade não serve. Publica só a 2,5 m ou menos e depois de 3 quadros seguidos. | O estado dos objetos |

## Memória e estados

O coordenador guarda a única memória da missão (`logica.Missao`):
- os pontos de busca visitados e reservados, por área (setor);
- o estado de cada objeto, `nao_encontrado` → `localizado` → `em_confirmacao` → `concluido`, com o relato e a confirmação. Dois objetos do mesmo tipo são `garrafa` e `garrafa_2`;
- a fase de cada robô: `saindo`, `buscando`, `confirmando`, `retornando`, `acoplando` e `acoplado`.

Tudo vai para o registro `.jsonl`, com o tempo desde o início ([eventos](../4-registro/eventos.md)).

## Garantias que não dependem da LLM

- **Confirmação:** exige outro robô, o mesmo objeto e uma posição dentro da tolerância do par. A tolerância é a soma dos erros esperados dos dois relatos, com teto de 1,5 m (`logica.tolerancia_do_par`). O robô que confirma vai a um ponto do **mesmo setor** do objeto, para não olhar através de uma parede.
- **Prazo:** uma tarefa só é atribuída se a ida, a volta e o acoplamento couberem no tempo restante com margem.
- **Volta:** o robô volta à doca por ordem do operador, quando todos os objetos são concluídos ou pelo prazo.
- **Tráfego:** a porta da sala é um semáforo (um robô por vez). A saída e a chegada às docas coladas são em fila.
- **LLM lenta:** uma consulta lenta nunca para um robô. Ela roda em paralelo, e o agente segue a rota enquanto não há resposta.
- **Falha do coordenador:** se o processo do coordenador cair, o vigia de cada robô o leva à doca.

## Caixa por caixa

| Caixa | O que faz, em concreto | Código |
| --- | --- | --- |
| **Operador e painel** | O operador digita na conversa do painel. O painel publica em `/missao/comando` e mostra a `/missao/resposta`, o mapa, os objetos, o tempo restante e as decisões | `painel/` ([guia](../../docs/guias/painel.md)) |
| **Coordenador (5 Hz)** | Um nó ROS 2 que decide a cada 0,2 s. Nele ficam a memória, a validação e o registro | `missao/coordenador.py`, `missao/ciclo.py` |
| **Ordens diretas** | Comandos sem ambiguidade ("mande o robot2 para a doca", "parem todos", "onde está o robô 1?") são cumpridos pelo código, sem esperar a LLM | `missao/ordem.py`, `missao/ciclo.py` |
| **Validador e regras fixas** | Há três camadas: o esquema restrito pelo estado corta ações impossíveis antes de a LLM responder; `validar` recusa o que sobrou (robô ou área inexistente, ou que não cabe no prazo); e a confirmação por outro robô no setor | `missao/orquestrador.py`, `missao/logica.py` |
| **Ações da LLM** | `seguir_plano` aprova o plano do planejador; `planejar` dá uma rota de áreas a um robô; `buscar` manda a uma área; `confirmar` designa quem confirma; `voltar` e `parar` | `missao/orquestrador.py` |
| **Planejador de rotas (ferramenta)** | Para cada combinação de áreas por robô, ordena as áreas pelo vizinho mais próximo e estima o tempo (ida, pontos, volta e acoplamento). Descarta o que passa do prazo e escolhe a combinação que cobre mais | `missao/logica.py` |
| **Visão no PC** | Recebe a prévia 640×640 e a profundidade comprimidas de cada robô e roda o YOLO. Emparelha a profundidade com a prévia de carimbo mais próximo e projeta o ponto no `map` pelo TF. Descarta pela confiança, pelo alcance, pela largura e pela cor pedida | `visao/no_pc.py`, `visao/comum.py` |
| **Nav2 + AMCL** | Localizam cada robô no mapa único (`mapas/lab_20261217_editado.yaml`) e executam `navigate_to_pose`. Há um par por robô, no namespace dele, no PC | `missao/subir_lab.sh`, `missao/nav2_lab.launch.py` |
| **Create 3 e OAK-D** | A base (`undock`, `dock`, odometria) e a câmera, com os drivers de fábrica. A subida só ajusta, em memória, a resolução e a taxa da câmera | `scripts/ambiente_lab.sh` (passo `camera`) |
| **Vigia** | Só ouve `/missao/estado`. Se o pulso calar, cancela o que o robô fazia, vai ao ponto de espera, respeita a fila das docas e acopla | `missao/vigia.py` |
| **LLM** | Um `llama-server` local com o Qwen3.5-4B (Q4_K_M), no container `isac-llm`. O prompt fixo e o bloco da missão ficam em cache, e cada consulta manda só o estado | `scripts/llm.sh`, `missao/llm.py` |

Duas leituras que o diagrama sugere e que **não** valem:
- As setas do agente para o robô são **ações do ROS 2** (`undock`, `navigate_to_pose`, `dock`), não mensagens a processos. O agente de cada robô vive dentro do coordenador.
- "LLM central" não quer dizer que a LLM pilota os robôs. Ela escolhe áreas, designa quem confirma e revisa o plano. A trajetória fica com o Nav2, e as regras fixas com o código.

## Nós e tópicos

| Nó | Publica | Assina |
| --- | --- | --- |
| `coordenador` (`missao/coordenador.py`) | `/missao/resposta`, `/missao/estado`, `/missao/marcadores`; as ações dos robôs | `/missao/comando`, `/missao/observacao`, `/robotN/amcl_pose`, `/robotN/odom`, `/robotN/dock_status`, `/robotN/visao/deteccoes` (1º quadro) |
| `no_pc` (`visao/no_pc.py`) | `/missao/observacao`, `/robotN/visao/deteccoes` | `/robotN/oakd/rgb/preview/image_raw/compressed`, `/robotN/oakd/stereo/image_raw/compressedDepth`, TF |
| painel (`painel/ponte_ros.py`) | `/missao/comando` | `/missao/estado`, `/robotN/amcl_pose`, `/robotN/visao/deteccoes`; lê o `.jsonl` da rodada (respostas, decisões, objetos) |
| `vigia` × 3 (`missao/vigia.py`) | as ações do seu robô, só em falha | `/missao/estado` |

As mensagens da missão são `std_msgs/String` com JSON; mensagens próprias pediriam um pacote ament só para isso. O que é de cada robô fica no namespace dele, e o que é da missão fica em `/missao`.

**Rede:** os robôs e o PC estão no Wi-Fi do laboratório. Cada robô roda o seu servidor de descoberta do Fast DDS, e o PC é cliente dos três, como na topologia oficial do TurtleBot 4 ([Discovery Server no manual](https://turtlebot.github.io/turtlebot4-user-manual/setup/discovery_server.html)).
