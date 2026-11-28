# Primeira semana · Navegação coordenada

## O que demonstrar

Um Gazebo com três TurtleBots 4 e um RViz com o mesmo mapa e as três poses. Mostrar movimento dirigido a um só robô, depois a três em paralelo. Mostrar que o coordenador sabe quem está onde e que os robôs lidam com uma passagem disputada. Usar a sequência de [Simulação](simulacao.md) como controle antes de rodar a missão programada.

## Ordem e divisão do trio

| Dias | Responsável | Prova que destrava a próxima etapa |
| --- | --- | --- |
| 1–2 | Pessoa A, ambiente e mapa | Verificar versões no PC, construir a imagem no notebook Linux 26 e comparar os dois ambientes com um robô. O mesmo caminho passa pelo launch de Isac. Subir 2 → 3, com spawns, poses e TF distintos. Alinhar mapa e mundo antes de trocar para o mapa preparado pela equipe. |
| 1–3 | Pessoa B, navegação concorrente | Usar as ações oficiais e registrar envio, feedback e resultado. Primeiro mover só robot2. Depois disparar três metas e demonstrar sobreposição das execuções. Após esse teste, escrever o coordenador determinístico com um cliente `NavigateToPose` por namespace. |
| 1–4 | Pessoa C, interface e ensaios | Verificar o RViz único, checar mapa/poses e registrar as provas com logs e vídeo. Criar três rotas curtas com pontos livres, identificar uma passagem estreita e preparar o teste de encontro. |
| 4–5 | Trio | Integrar rotas, despacho e uma demonstração de observação simulada. Ensaiar duas execuções a partir de uma subida limpa. Testar recusa ou bloqueio de uma rota enquanto as outras continuam. |
| 6–7 | Trio | Reproduzir pelo guia com outra pessoa no terminal. Medir retorno e testar as três ações de dock em separado. Registrar o que o simulador suporta e as decisões que seguem para a semana 2. |

Cada pessoa deve conseguir explicar e executar três operações: conferir lifecycle/TF, mandar uma meta a um namespace e ler o resultado. Ao surgir um erro, compare o mesmo cenário em 1, 2 e 3 robôs. Se falhar no tutorial, corrija primeiro essa etapa. Se só falhar com 3, verifique relógio, custo de simulação, scan, TF e recursos do PC antes de mudar parâmetros.

## Como as peças trabalham juntas

- **Namespace** endereça serviços e ações: `/robot2/navigate_to_pose` comanda o segundo robô. **Referencial** interpreta coordenadas: os três AMCL calculam poses no mesmo `map`. Cada Nav2 lê seu próprio `tf`, mesmo quando seus frames se chamam `odom` e `base_link`. O RViz lê as três poses já transformadas para o mapa. [Multi-robot](https://turtlebot.github.io/turtlebot4-user-manual/tutorials/multiple_robots.html#namespacing).
- **Coordenador** mantém uma fila por robô, uma tarefa ativa por vez em cada fila e a memória comum de rotas e candidatos. Comece com um nó ROS e três clientes assíncronos. Cada envio associa `robot_id`, `task_id`, meta, handle da ação e início. A resposta e o resultado atualizam apenas essa tarefa. Cancelamento espera confirmação do servidor. Uma falha libera o coordenador para tratar as outras filas. [ROS 2 Actions em Python](https://docs.ros.org/en/humble/Tutorials/Intermediate/Writing-an-Action-Server-Client/Py.html).
- **Agentes da entrega final** usam a mesma LLM central e levam seu contexto por robô. Nav2 continua fazendo planejamento e controle de movimento. O protótipo da primeira semana usa dados fixos e eventos simulados. A LLM entra sobre as mesmas tarefas e eventos, com estrutura validada, quando o fluxo estiver demonstrado.
- **Reconhecer os outros** tem três observações distintas. O comando chega ao namespace certo. O coordenador enxerga posição e identidade no mapa. O LiDAR e o costmap reagem fisicamente a outro robô. Para testar o terceiro ponto, atravesse lentamente a rota do primeiro com outro robô e registre a mudança no scan/costmap e a reação do Nav2. Depois demonstre a reserva da passagem para retirar a disputa.

## Busca, confirmação e retorno

1. **Baseline.** Divida o mapa em três zonas com pontos de observação livres e orientações úteis. Cada robô começa numa zona diferente. Dê prioridade a cobrir área nova, mantendo distância de retorno proporcional ao tempo restante. Marque um ponto como visitado após o resultado da navegação e a inspeção, simulada na semana 1.
2. **Evitar espera e repetição.** Quando um robô termina, aloque o próximo ponto disponível. Se o tempo permitir, compare zona fixa com realocação por menor custo. Use comprimento de caminho no Nav2 para desempatar candidatos com rotas diferentes, especialmente paredes e portas. Inclua duração da inspeção, troca da tarefa e retorno. Reserve ativamente pontos e passagens estreitas e libere a passagem ao observar que ficou livre. Se o robô parou dentro dela, mantenha a passagem bloqueada até verificar a saída.
3. **Confirmação independente.** Simule uma observação de robot1. Registre alvo, posição, evidência e pose de observação. Escolha robot2 ou robot3 pelo menor custo extra de confirmação mais retorno, com reserva única. Envie o verificador para um ponto livre com linha de visão. O terceiro segue buscando. Uma observação do mesmo robô ou incompatível com descrição/posição deixa o alvo pendente. Quando visão e profundidade entrarem, use as estimativas dos dois sensores e a tolerância acordada com o coordenador.
4. **Retorno dentro de 600 s.** Meça aproximação e encaixe de cada doca antes de calibrar a margem. Cada nova tarefa precisa caber junto do retorno. Ao consumir o orçamento, encerre ou cancele a busca e despache a volta. Um resultado de navegação bem-sucedido na aproximação e `is_docked: true` são verificações distintas. Em corredor único, escalone o retorno conforme o tempo estimado de cada robô.

## Aceite para apresentar

| Prova | Evidência esperada |
| --- | --- |
| Mundo e mapa | Um processo do mundo, relógio simulado comum, três robôs e poses coerentes no mesmo mapa, RViz único |
| Comando seletivo | Meta para robot2 aceita e concluída, robot1 e robot3 sem deslocamento durante a prova |
| Concorrência | Três metas válidas, intervalo em que os três progridem e três resultados de ação |
| Posição e tráfego | ID e pose de todos, reação observada no cenário de aproximação. A passagem reservada tem um ocupante por vez |
| Recuperação | Recusa, cancelamento confirmado ou bloqueio de uma meta com registro e progresso dos demais |
| Continuidade | Observação simulada atribuída a outro robô, busca do terceiro continua, tentativa de docking por robô com resultado registrado |

Registre tempos de ida/volta, quantos pontos foram observados, distância navegada se já disponível, tempo parado, cancelamentos e intervenções. Para testar se a alocação é mais rápida, mantenha mundo, spawns, pontos e posições simuladas dos alvos iguais. Compare primeiro tempo até uma confirmação, tempo da rodada e pontos observados. Use o início da rodada como referência comum.

O pacote de apresentação da primeira semana inclui o commit demonstrado, a receita, uma gravação curta com os três em movimento, resultados e as decisões em aberto. Leve para a segunda semana a escolha de relógio da rodada, a margem de retorno, a tolerância de confirmação, o desempenho com três robôs e a necessidade de teste de rede/doca no equipamento físico.
