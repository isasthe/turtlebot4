# Isac · Busca colaborativa com TurtleBot 4

Três TurtleBots 4 buscam objetos descritos em linguagem natural. Eles operam no mesmo mapa e aparecem numa só tela. Um robô localiza o objeto, outro confirma a observação e os três voltam às docas em até dez minutos. O [enunciado](../nova%20task.png) fica na pasta `physical_ai`, acima deste repositório.

## Primeira entrega

Demonstrar três robôs simulados no mesmo mapa, com poses visíveis e metas independentes. A demonstração precisa mostrar que uma meta pode mover apenas o robô escolhido e que os três conseguem navegar no mesmo intervalo. A imagem ROS passou na checagem, o `maze` abriu no notebook e um robô concluiu uma meta de navegação pela CLI. A prova da frota e a confirmação do estado final da ação de desacoplamento seguem pendentes.

| Guia | O que comprova |
| --- | --- |
| [Ambiente e imagem Docker](docs/ambiente.md) | A imagem responde e tem as ferramentas, mundos e mapas esperados. |
| [Gazebo e vídeo](docs/gazebo.md) | O mundo `maze` abre e a cena responde. |
| [Navegação com um robô](docs/navegacao.md) | Localização, desacoplamento e conclusão de uma meta pelo Nav2. |
| [Patrulha e LLM local](docs/patrulha.md) | Repetição de uma rota cadastrada e escolha da rota por uma frase em português. |
| [Um robô no laboratório](docs/laboratorio.md) | Preparação da rede, localização, Nav2, patrulha e LLM no mesmo ambiente do PC. |
| [Simulação da frota](docs/simulacao.md) | Isolamento de metas e navegação simultânea com três robôs. |

O [plano da primeira semana](docs/semana-1.md) traz os marcos diários, a divisão no trio e as evidências para a entrega.

## Estrutura

- `docker/` guarda a receita do ambiente ROS Humble e Gazebo Fortress.
- `scripts/` guarda os comandos de construir, conferir e abrir o ambiente.
- `sim/` reúne o launch da frota e a configuração do RViz. Os launches de navegação, localização e simulação vêm dos pacotes oficiais.
- `mapas/` guarda o mapa original do laboratório. Os testes do Gazebo usam pares de mundo e mapa do simulador oficial.
- `docs/` reúne os procedimentos e a [comparação entre Roberto e Vidal](docs/roberto-vidal.md).

## Entrega completa

Depois da prova de navegação, o coordenador atribui rotas aos três robôs, registra o que cada um observou, encaminha a confirmação e calcula a hora de voltar às docas. A visão estima a posição dos alvos no mapa. A escolha do modelo e a execução na Raspberry Pi serão decididas com medições.

[Manual TurtleBot 4](https://turtlebot.github.io/turtlebot4-user-manual/software/overview.html) · [Resources](https://turtlebot.github.io/turtlebot4-user-manual/overview/resources.html) · [Tutoriais Humble](https://github.com/turtlebot/turtlebot4_tutorials/tree/humble) · [Orientações para o Codex](AGENTS.md)
