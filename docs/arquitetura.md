# Agentes, ferramentas e comunicação

Visão da arquitetura em 30/11/2026, com a orquestração pela LLM (detalhes em [missão completa](missao.md#orquestração-pela-llm-em-andamento-desde-30112026-à-noite)). O que está marcado como **simulado** tem substituto real previsto, com a mesma interface.

```mermaid
flowchart TB
    U["Operador: pedido e comandos<br/>/missao/comando (falar.sh)"] --> C
    subgraph Central["PC central"]
        LLM["LLM central<br/>Qwen3.5-4B no llama.cpp<br/>scripts/llm.sh"]
        C["Coordenador<br/>missao/coordenador.py<br/>ciclo.py + logica.py"]
        LLM -- "ações: buscar, confirmar, voltar, parar<br/>+ resposta (JSON validado)" --> C
        C -- "/missao/resposta" --> U
        C -- "estado da frota + sugestão do otimizador<br/>a cada evento e comando<br/>(doca, parar, ir e perguntas de estado:<br/>o código cumpre e só avisa a LLM)" --> LLM
        P["Percepção<br/>simulada: percepcao_simulada.py<br/>real: câmera OAK-D (a fazer)"]
        V["RViz único<br/>mapa, poses, pontos, objetos, tempo"]
        R[("Registro<br/>logs/missao-*.jsonl")]
    end
    subgraph R1["robot1"]
        N1["Nav2 + AMCL<br/>Create 3 (undock/dock)"]
    end
    subgraph R2["robot2"]
        N2["Nav2 + AMCL<br/>Create 3 (undock/dock)"]
    end
    subgraph R3["robot3"]
        N3["Nav2 + AMCL<br/>Create 3 (undock/dock)"]
    end
    C -- "ações /robotN/undock · navigate_to_pose · dock" --> N1 & N2 & N3
    N1 & N2 & N3 -- "/robotN/amcl_pose" --> C
    N1 & N2 & N3 -- "/robotN/amcl_pose" --> P
    P -- "/missao/observacao<br/>{robo, objeto, x, y}" --> C
    C -- "/missao/marcadores · /missao/estado" --> V
    C --> R
```

## Papéis

| Agente | Decide | Não decide |
| --- | --- | --- |
| LLM central (orquestrador) | Os alvos do pedido. A área de cada robô, quem confirma cada objeto, quem volta e quando, e as respostas ao operador. Recebe a sugestão do otimizador (distâncias reais no mapa) como ferramenta | O prazo final e a validade das ações: o código recusa ações impossíveis e chama de volta quem encostar no prazo |
| Coordenador | Valida e executa as ações da LLM, mantém a memória da missão, aplica a regra de reserva se a LLM não decidir em 20 s, e mantém a fila de docas e o prazo. Cumpre na hora as ordens diretas do operador (doca, parar, ir a um lugar) e responde perguntas de estado; a LLM é avisada e não pode desfazê-las (`missao/ordem.py`) | Planejamento de trajetória e desvio de obstáculos, que ficam com o Nav2 |
| Agente por robô | Executa a ação recebida: percorre os pontos da área (do mais próximo ao mais distante), confirma, volta e acopla, com ações próprias (`Undock`, `NavigateToPose`, `Dock`). Relata eventos ao orquestrador | Qual área buscar |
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
- A cada ciclo, o robô cuja volta encosta no prazo é chamado de volta.
- Uma consulta lenta à LLM nunca para um robô: ela roda em paralelo e a regra determinística vale enquanto não há resposta.

## Revisão de 02/12/2026

### Comparação com a macroarquitetura de referência

A referência é [`contexto/ref_arquitetura.jpeg`](../contexto/ref_arquitetura.jpeg), um esboço do veterano feito há alguns dias. Serve de comparação, não de regra.

| Bloco da referência | O que temos | Avaliação |
| --- | --- | --- |
| Pedido em linguagem natural | `llm.interpretar_pedido`: a LLM escolhe ids de um catálogo fechado (`catalogo` no YAML) | Funciona para objetos conhecidos. Objetos fora do catálogo não entram (ver [visão: do pedido à detecção](visao.md#do-pedido-à-detecção-plano)) |
| World state (robôs, zonas, objetos) | `logica.Missao`: robôs, áreas, pontos, objetos, avistamentos | Alinhado |
| Resumo JSON → LLM coordinator | `orquestrador.contexto`: `MISSAO` fixa + `ESTADO`, Qwen3.5-4B local | Alinhado |
| Validator ("regra fixa se falhar") | Esquema restrito pelo estado, `validar`, regra de reserva após 20 s, prazo pelo código | Alinhado e mais forte: a regra fixa vale também quando a LLM responde errado |
| Traffic scheduler (reserva de zonas) | Áreas como **preferência** (exclusivas pioraram: 2,60 contra 3,87 objetos), fila de acoplamento e de saída das docas | **Falta a reserva de passagens estreitas.** No `maze` os corredores são largos; no laboratório, a **porta do canto** é o gargalo para três robôs. O ensaio do dia 4 (`sim/coordenar.py`) tinha reserva de passagem, mas ela não foi levada à missão. Fazer quando o mapa existir: passagens no YAML, um robô por vez |
| Logger + dashboard | `logs/missao-*.jsonl` e RViz (mapa, pontos, objetos, fases, placar e, desde 02/12, a última decisão da LLM) | Alinhado |
| Agente por robô (estado local, deadline) | Agentes lógicos dentro do coordenador (`ciclo.py`): seguem a rota sozinhos, sem esperar a LLM | Diferença: não são processos separados. Se a **LLM** cair, os agentes seguem e voltam no prazo (visto em 01/12, com 5 consultas sem resposta). Se o **processo do coordenador** cair, ninguém manda os robôs voltarem |
| "Se o central cair, o agente segue a zona e volta no deadline" | Vale para a LLM, não para o coordenador | Proposta pequena: um vigia por robô (~50 linhas) que manda `Dock` se o `/missao/estado` parar de chegar perto do prazo. Útil no laboratório; dispensável na simulação |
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

Sim, no nível de **rotas por área, confirmações e ordens**. Os pontos dentro da área, o prazo de retorno e o acoplamento ficam com o código.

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
4. **Docas a ~0,5 m:** saída e chegada em fila, com ponto de saída. Uma rodada válida no Gazebo; falta repetir e ensaiar no laboratório, onde o infravermelho e as docas reais podem se comportar diferente ([plano](missao.md#docas-coladas-no-laboratório-05-m)).
5. **Coordenador como ponto único de falha** (vigia por robô, acima).
6. **Qualidade do modelo de 4B:** ainda erra, mas o código barra. Um modelo maior não foi testado.
7. **Gravação** da rodada para a entrega.

### Tamanho do código

Vidal fez a patrulha com ~840 linhas. Isac tem ~3.800 linhas em `missao/`, fora os testes, porque faz a missão inteira: docas, busca, confirmação, LLM, ordens, visão e avaliador. O maior arquivo é `ciclo.py` (~1.000 linhas). Dá para enxugar sem perder função, **depois da entrega**, para não mexer em código que funciona na véspera:
- tirar as estratégias de comparação `proxima`, `gulosa` e `particao` de `logica.py`, mantendo `llm` e `plano`, que é a linha de base sem LLM;
- arquivar o ensaio do dia 4 (`sim/coordenar.py`, `docs/coordenacao.md`) e a patrulha (`scripts/patrulha.py`), que a missão já cobre;
- separar de `ciclo.py` as ordens do operador e o pedido novo, que somam ~350 linhas, para `ordem.py`, onde já está a interpretação;
- não acrescentar funções fora do enunciado. Pedido novo, troca de objeto e avistamentos ficam, mas congelados.

## Da simulação para o mundo real

A arquitetura é a mesma nos dois casos. O que muda está na configuração e em duas peças com contrato já definido. Ordem sugerida depois da entrega da semana 1:

| Camada | Simulação (hoje) | Mundo real | O que fazer |
| --- | --- | --- | --- |
| Mapa e áreas | `maze` oficial, áreas nomeadas por direção | `mapa_lab_novo` ampliado: sala, porta no canto e corredor longo para os dois lados | Escanear o mapa, apontar `mapa` em `missao/config/lab.yaml`, rodar `missao/gerar_pontos.py` e conferir a imagem. **Trocar `nome` e `descricao` das áreas** pelos lugares reais (por exemplo "corredor esquerdo", "bancada da janela"): é disso que a LLM tira o raciocínio semântico |
| Docas e tempos | Spawn do launch; `velocidade`, `por_ponto` e `acoplar` medidos no Gazebo | Docas físicas | Medir a pose de cada robô acoplado e apagar `provisorio`. Rodar `missao/testar_docas.sh` com um robô por vez e calibrar `velocidade`, `acoplar` e `por_ponto` |
| Relógio | `use_sim_time:=true` | Relógio do sistema | Rodar o coordenador sem `use_sim_time` |
| Rede | Rede Docker `isac` | Wi-Fi do laboratório com Discovery Server | [Rede e docas da frota](rede-frota.md). O coordenador já não assina o feedback das ações, o que poupa ~300 mensagens/s no Wi-Fi |
| Subida dos robôs | `sim/sim.launch.py` + `scripts/subir.sh` | Cada robô sobe o próprio bringup; o PC sobe localização e Nav2 por namespace | **A fazer:** um `scripts/subir_lab.sh` no padrão do `up.sh` de Vidal, para três robôs (localização → pose da doca → Nav2, com repetição em `Aborting bringup`) |
| Percepção | `missao/percepcao_simulada.py` | `missao/percepcao_camera.py` | Contrato, tópicos (`percepcao.topicos`), geometria pixel → mapa e TF prontos e testados. **A fazer:** o detector (classe com `detectar(imagem, alvos)`): YOLO-World ou YOLOE para a classe e verificação de cor e atributo por recorte, ou um VLM. O Qwen3.5-4B já lê imagens (`ISAC_LLM_VISAO=1`) e pode servir para conferir recortes |
| LLM | Qwen3.5-4B local, na GPU do notebook pelo Vulkan | A mesma, no PC que ficar com o coordenador | Medir a latência no PC do laboratório. O banco `missao/testar_llm.py` compara modelos com os mesmos pedidos |
| Coordenador e orquestração | `missao/coordenador.py`, `estrategia: llm` | Igual | Nada muda. Comandos pelo `scripts/falar.sh`; "mande robô 2 para a doca", "parem todos" e perguntas de estado são cumpridos pelo código, sem esperar a LLM. Docas próximas: fila em `acoplamento.docas_vizinhas` |

Riscos que só aparecem no real e já têm onde ser medidos: a rede com três robôs (`rede-frota.md`), o tempo de acoplamento (`testar_docas.sh`), o erro de localização na confirmação (a tolerância em `confirmacao.tolerancia`) e a latência da LLM no PC do laboratório.
