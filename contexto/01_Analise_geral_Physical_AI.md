# Busca colaborativa com três TurtleBots 4

*AKCIT / Physical AI — Documento 01 — 26 nov 2026 — Planejamento técnico*

Análise geral • arquitetura, decisões e revisão do código de referência

## 1. Contexto e objetivos

Desafio AKCIT: até quatro objetos por rodada, solicitados em linguagem natural, em posições desconhecidas. Três TurtleBots 4 devem sair das docas, dividir a busca, detectar objetos, obter confirmação independente e retornar às respectivas docas. A rodada dura até 600 segundos, do comando inicial ao reacoplamento dos três robôs. Pontuação: maior número de objetos concluídos; desempate por menor tempo. Retorno de todos no prazo é obrigatório.

| Marco | Resultado esperado |
| --- | --- |
| Semana 1 • 03/12 (estimativa) | Coordenação de três robôs em uma simulação, mapa comum, visualização única, controle individual e simultâneo, reconhecimento mútuo operacional e decisões técnicas para a próxima etapa. |
| Semana 2 • 10/12 (estimativa) | Sistema completo, percepção, LLM, confirmação cruzada, retorno, supervisão, evidências, código e relatório. |

### Premissas confirmadas pelo trio

- ROS 2 Humble nos robôs físicos; ambiente fixo; mapa construído previamente; computador central e rede disponíveis.
- Objetos possíveis serão informados previamente, mas não haverá treinamento específico com fotos dos alvos. As descrições podem combinar classe, cor e atributos.
- Visão embarcada na Raspberry Pi é hipótese a testar depois da primeira entrega; YOLO nano é um candidato, não uma decisão.
- Tolerância de confirmação ainda não definida. Prazos absolutos inferidos de 26/11; confirmar datas formais com o coordenador.

### Decisão central

Adotar localização multirrobô em mapa conhecido, não SLAM colaborativo. Reutilizar o Nav2 e as APIs oficiais; escrever apenas a coordenação, a memória e a lógica de missão. Priorizar uma integração simples que possa ser demonstrada e reproduzida pelo trio.

## 2. Infraestrutura, mapa e reconhecimento mútuo

O manual [R1–R4] prevê um mundo Ignition/Gazebo no Humble, um primeiro robô lançado normalmente e os demais adicionados pelo launch de spawn. Cada robô precisa de namespace e posição exclusivos. Começar sem três janelas RViz e sem três instâncias do simulador. Os exemplos oficiais alertam que nem toda funcionalidade multirrobô é suportada: testar docking separadamente.

| Camada | Decisão inicial |
| --- | --- |
| Simulação | Um mundo, três entidades e três namespaces /robot1, /robot2, /robot3; mesmo ROS_DOMAIN_ID; /clock comum e use_sim_time verdadeiro. |
| Mapa | Mesmo arquivo YAML/PGM, mesma resolução, origem e orientação. Inicializar poses distintas, coerentes com o mapa e o mundo. |
| Localização | AMCL e Nav2 independentes por namespace. Confirmar /scan, /odom, /amcl_pose, TF e actions de cada robô. |
| Visualização | Um RViz com Fixed Frame map; um mapa e MarkerArray central com pose/ID, orientação, metas e rotas. |
| Reconhecimento mútuo | Distinguir três níveis: identificação por namespace, posição compartilhada no mapa e detecção física como obstáculo. Validar os três; não confundir marcadores com detecção pelo LiDAR. |
| Robôs físicos | Discovery Server conforme manual, configuração específica por Pi/ID, rede e relógios verificados; não copiar endereços do Vidal. |

### TF: evitar sobreposição e metas no referencial errado

Namespaces dos tópicos não tornam os frame IDs exclusivos. Alternativa de menor impacto: manter /robotN/tf e /robotN/tf_static isolados; receber /robotN/amcl_pose (ou consultar um buffer TF dedicado por robô) e publicar marcadores no referencial global comum. Não republicar TF bruto de três árvores com map/odom/base_link iguais no mesmo tópico. Se modelos 3D e sensores forem obrigatórios na tela, considerar uma ponte TF com prefixos, mantendo a configuração original do Nav2 intacta. O issue #640 [R8] ilustra o risco.

### Teste de aceitação

Enviar meta somente ao robô 2: robôs 1 e 3 permanecem parados. Depois enviar três metas antes de qualquer robô terminar. Verificar no Gazebo e no RViz posições, orientação, chegada e ausência de sobreposição artificial. Testar dois robôs aproximando-se em velocidade reduzida; comprovar reação dos costmaps e ausência de colisão.

## 3. O que aprendemos com o repositório do Vidal

Fonte: vidal.zip, commit 1c6b34450b4cc2ae0258f29956c951256f58fca2. Revisão estática de README, scripts, Dockerfiles, YAMLs, patrulhas e LLM; não executado em ROS/Gazebo. README descreve um TurtleBot físico com Humble, namespace e mapa salvo; há parametrização parcial para dois robôs.

| Arquivo | Reaproveitar / adaptar |
| --- | --- |
| docker/Dockerfile\* | Imagens em camadas, pacotes oficiais, SDK OpenAI separado. Falta confirmar imagem de simulação; não reconstruir o ambiente funcional sem necessidade. |
| scripts/env.sh | ROBOT=1/2, namespace, IP, mapa, parâmetros, doca, Discovery Server. Adicionar 3º robô e mapa comum; distinguir simulação de hardware. |
| scripts/up.sh e down.sh | Sequência localization → pose → Nav2. Nomes tb_loc/tb_nav2 fixos e down.sh remove ambos: rodar ROBOT=2 pode derrubar o 1. Usar nomes exclusivos ou um launch central; em simulação aproveitar bringup oficial. |
| scripts/pose.sh / check.sh | Pose inicial e diagnóstico de TF namespaced. Transformar IPs e poses fixos em configuração; usar readiness real (lifecycle, action, mensagens), não só logs ou ping. |
| patrol/patrol_robo.py | Navigator oficial, waypoints, bateria, undock e dock. go_to usa startToPose bloqueante; não colocar três chamadas sequenciais no coordenador. |
| patrol/patrol_corredor.py | Yaw por direção, retries, skip de ponto e retorno por falhas. Converter em tarefas canceláveis e com limite temporal. Não esperar recarga durante rodada. |
| llm/natural_language_nav_sala.py | Servidor llama.cpp local, prompt curto, user_input/ready_for_input, parking_brake e validação AST. Substituir exec de código gerado por plano JSON e dispatcher de funções autorizadas. |
| llm/destinos_sala.py / validador.py | Destinos nomeados e lista de chamadas aceitas. Validar também espaço livre, associação de robô, tarefa, tempo e conflitos. |

### Limitações que não devemos copiar

Os mapas sala/lab têm origens diferentes; ambos não são um mapa comum. Os YAMLs de Nav2 são iguais e contêm use_sim_time: True e tolerâncias de TF ajustadas; conferir overrides efetivos no robô físico e não tomar 3 s como padrão. dock_now pode chamar dock mesmo após falhar a aproximação: exigir aproximação válida ou evidência de posição segura. A ausência de bateria não deve autorizar operação indefinida. A chamada privada _waitForNodeToActivate merece revisão na versão instalada.

## 4. Arquitetura multiagente e execução concorrente

Modelo hierárquico: um coordenador, três agentes lógicos com a mesma LLM central e três executores independentes. Cada agente recebe tarefas e devolve eventos. O coordenador mantém a única memória de missão e é o único autorizador de tarefas; Nav2 continua responsável pelo controle e planejamento local.

```text
        COMANDO NATURAL → LLM CENTRAL ↔ COORDENADOR
                      ↕ MEMÓRIA / ALOCADOR / WATCHDOG
              ↙                      ↓                      ↘
          AGENTE R1              AGENTE R2              AGENTE R3
        Nav2 + visão           Nav2 + visão           Nav2 + visão
              ↘                   EVENTOS                   ↙
                    RViz / registro / supervisão
```

### Execução recomendada

Na primeira semana, um coordenador determinístico e três workers idênticos em processos separados, cada qual com namespace e uma instância do Navigator. Alternativa: action clients assíncronos. O Simple Commander Humble [R6] disponibiliza goToPose, isTaskComplete, getResult e cancelTask. Não usar startToPose em sequência para as três metas; não executar simultaneamente chamadas concorrentes na mesma instância do Navigator. Verificar assinatura local e preservar exclusão de uma tarefa ativa por robô.

| Contrato proposto | Conteúdo mínimo |
| --- | --- |
| Task | task_id, robot_id, tipo SEARCH/CONFIRM/RETURN, waypoint ou target_id, prazo |
| Event | task_id, robot_id, timestamp, estado, pose, resultado ou erro |
| RobotState | namespace, pose, bateria, tarefa, doca, conectividade, heartbeat |
| Observation | object_id candidato, label, atributos, posição e incerteza, observation_pose, fonte e horário |

### Papel da LLM

Na semana 2, interpretar o pedido, priorizar regiões, selecionar planos válidos, redistribuir busca e confirmação e decidir retorno estratégico. Consultar por eventos relevantes, não a cada frame. Validar JSON e ações permitidas antes de execução. O watchdog determinístico pode cancelar decisões incompatíveis com segurança ou prazo. Nenhum robô deve ficar bloqueado aguardando resposta do modelo para completar uma tarefa já autorizada.

## 5. Busca eficiente e coordenação de tráfego

### Baseline e melhoria incremental

Baseline: três conjuntos disjuntos de waypoints de observação previamente definidos no mapa. Cada waypoint inclui x, y, yaw e região. Não confundir visitar uma posição com observar seu entorno. Marcar cobertura só após chegada e inspeção (ou observação simulada na semana 1).

Melhoria: fila compartilhada de tarefas, reservas atômicas de regiões/waypoints e atribuição dinâmica. Quando um robô termina, selecionar o próximo ponto útil; se surge detecção, criar tarefa de confirmação. A LLM prioriza regiões semanticamente plausíveis, mas o alocador estima custos de deslocamento. Evitar repetir busca, exceto para verificação ou revisita justificada.

| Estratégia | Uso |
| --- | --- |
| Divisão fixa | Primeira demonstração e baseline mensurável. |
| Greedy por menor custo | Próxima versão; escolher tarefa disponível mais próxima usando distância navegável. |
| Atribuição conjunta | Para três robôs, enumerar combinações de candidatos ou usar matriz de custos; evitar atribuições duplicadas. |
| Voronoi / frontier | Referências para particionamento/exploração; fronteiras de mapa desconhecido são desnecessárias no cenário fixo. |
| Open-RMF / MAPF | Inspiração para tráfego e reservas; não incorporar framework completo no prazo atual. |

### Custo e restrições

Custo estimado = deslocamento navegável + inspeção + penalidade de congestionamento + interrupção da tarefa atual + impacto no retorno. Calcular distância de caminho Nav2 (getPath, se disponível) para poucos candidatos e medir velocidades reais. Distância euclidiana apenas como aproximação inicial. Não consultar o planner de uma instância com uma meta ativa se isso interferir nos handles de resultado.

Tratar corredores estreitos, portas e aproximações das docas como recursos reserváveis. Liberar após saída confirmada, com timeout e recuperação. O Nav2 pode reagir a outros robôs via sensores, mas não garante prevenção de deadlock; testar situações de encontro e reservar sentido de passagem. Se perder localização ou comunicação, interromper a ação de modo seguro; só retornar quando houver condição de navegar.

## 6. Percepção e confirmação cruzada

### Visão sem treino específico (semana 2)

Exemplo: “garrafa amarela com tampa preta”. Um YOLO nano treinado em COCO pode detectar a classe bottle, mas não garante reconhecer a cor do corpo ou da tampa; uma LLM textual não enxerga pixels. Separar detecção de classe, extração de atributos e validação semântica. Se classes possíveis excedem o vocabulário fixo, considerar detector open-vocabulary (YOLO-World ou YOLOE) ou VLM para verificação de recortes. Não assumir que entende atributos compostos sem teste.

Pipeline candidato: LLM transforma a solicitação em classe e atributos → detector gera caixa e confiança → recorte/segmentação e análise de cores (HSV, se suficiente) ou VLM recebe a imagem → profundidade estéreo ou método calibrado estima posição 3D → TF transforma para map usando timestamp → observação estruturada é publicada. Sem profundidade confiável, registrar pose de observação, não inventar coordenada métrica do alvo.

Embarcar na Raspberry Pi 4 é hipótese. Medir FPS/latência, CPU, RAM, temperatura, impacto sobre TF/Nav2 e falsos positivos. Se pesado, testar aceleração na OAK-D compatível ou inferência central com frames reduzidos/recortes sob demanda. Benchmarks de Pi 5 ou GPU não comprovam viabilidade na Pi 4. Preservar o mesmo contrato de observação para trocar backend sem mudar o coordenador.

### Confirmação cruzada

Estados: não encontrado → localizado → reservado para confirmação → em confirmação → concluído ou reavaliação. O primeiro robô registra a posição estimada e sua pose de observação. Outro robô independente recebe uma meta navegável de observação, não necessariamente a posição do objeto (que pode estar sobre uma mesa). A busca pelos demais continua.

Critérios: ID de robô diferente; descrição/atributos compatíveis; distância entre posições estimadas dentro de tolerância; observação recente e evidência válida. Escolher o verificador por custo, disponibilidade e retorno. A tolerância não é puramente intuitiva: calibrar erro de localização, profundidade e associação; levar ao professor uma proposta baseada em medições e confirmar regra antes de pontuar. Não fundir objetos semelhantes só porque estão próximos.

## 7. Tempo, interface e entregáveis

### Controle temporal e retorno

A cada decisão, estimar tempo de navegação até a doca + docking + margem + tempo da nova tarefa. Só atribuir se a soma couber no tempo restante. Usar relógio monotônico para o limite de 600 s reais (confirmar critério de tempo da simulação); usar tempo ROS para timestamps e TF. Medir retorno e docking em cada robô. Watchdog independente da LLM deve cancelar tarefas e iniciar retorno preventivo. Reacoplamento comprovado por status real, nunca apenas chegada à coordenada.

### Interface única e supervisão

RViz com mapa, três marcadores identificados, orientações, metas, rotas, regiões reservadas/visitadas e objetos coloridos por estado. Para tempo, estado dos robôs e últimas decisões, começar com marcadores de texto/console integrado; se necessário, adicionar painel simples. Tópicos propostos: /fleet/markers, /fleet/mission_status, /fleet/robots, /fleet/objects, /fleet/coverage e /fleet/decisions. Não são tópicos oficiais. Evitar desenvolver frontend complexo agora.

### Estrutura mínima sugerida (não obrigatória)

config/ (robots.yaml, zones.yaml, mission.yaml); launch/ (fleet.launch.py); maps/; rviz/; coordinator.py (estado, alocação e watchdog inicialmente juntos); robot_agent.py (reutilizado três vezes); perception.py e visualization.py; scripts/ de execução/diagnóstico e logs/. Separar módulos somente quando necessário. Reaproveitar Docker, patrol e LLM que comprovadamente funcionem.

### Evidências e métricas

- Log estruturado: timestamp, task_id, robô, observações, decisões e resultados; registrar cancelamentos, falhas e intervenções humanas.
- Medir objetos concluídos, tempo total, taxa de retorno, distância, cobertura útil, tempo ocioso e redundância; comparar baseline vs alocação dinâmica em cenários iguais.
- Entrega final: código/config/instruções; diagrama agentes/ferramentas/comunicação; demo completa; logs de decisões/observações/tempos; relatório de resultados, falhas e limitações.

### Limites desta análise

Apenas revisão estática do ZIP do Vidal; repositório do trio consultado pelo README, sem auditoria integral. Nenhum teste ROS foi executado. Referências externas e a proposta de arquitetura estão no documento 02; o plano diário está no documento 03. Configuração da Pi, suporte multirrobô a docking, tolerância espacial e prazo oficial requerem validação.
