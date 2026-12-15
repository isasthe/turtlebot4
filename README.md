# equipe_t7 · Busca colaborativa com TurtleBot 4

Três TurtleBots 4 buscam objetos descritos em linguagem natural. Eles operam no mesmo mapa e aparecem numa só tela. Um robô localiza o objeto, outro confirma a observação e os três voltam às docas em até dez minutos. O [enunciado](contexto/enunciado-desafio.png), a [análise geral](contexto/01_Analise_geral_Physical_AI.docx) e as [referências](contexto/02_Referencias_papers_repositorios.docx) ficam em `contexto/`.

## Comece aqui

**Voltando ao projeto?** Leia [o que mudou recentemente](docs/novidades.md), do mais novo ao mais antigo.

**Para colegas que clonaram do GitHub.** Os guias citam `../roberto` e `../vidal`, duas referências locais que não fazem parte deste repositório. Para os links funcionarem, clone este repositório como `isac` dentro de uma pasta `physical_ai`, ao lado delas. Os originais: [Roberto207/physical_ai](https://github.com/Roberto207/physical_ai) e [vidal56/My_Turtle](https://github.com/vidal56/My_Turtle). Os `logs/` e o `.cache/` ficam fora do Git: cada máquina gera os seus.

Abra **`physical_ai/isac`** no editor. Se o terminal estiver em `physical_ai`, rode `cd isac`. Os arquivos Markdown ficam em **`isac/docs/`**, organizados no [sumário](docs/README.md). As pastas `roberto` e `vidal`, ao lado de `isac`, são referências de consulta.

| Situação | Guia |
| --- | --- |
| Primeiro uso do Docker ou dúvida sobre a imagem | [1. Preparar e conferir o ambiente](docs/guias/1-ambiente-docker.md) |
| Primeira janela do Gazebo ou tela preta | [2. Testar Gazebo e vídeo](docs/guias/2-gazebo-e-video.md) |
| Primeira meta no mapa, com um robô no simulador | [3. Testar Nav2](docs/guias/3-navegacao-um-robo.md) |
| Repetir uma rota ou iniciar por uma frase em português | [4. Testar patrulha e LLM local](docs/guias/4-patrulha-e-llm.md) |
| Usar o robô físico com o mapa da sala | [Preparar e testar no laboratório](docs/laboratorio/um-robo-no-laboratorio.md) |
| Testar um namespace e avançar até três robôs | [Simulação da frota](docs/guias/5-frota-simulada.md) |
| Ensaiar reserva de passagem e confirmação por outro robô | [Busca e confirmação em simulação](docs/guias/6-coordenacao-ensaio-dia-4.md) |
| Rodar a missão inteira: docas, busca, confirmação e retorno | [Na simulação](docs/guias/como-rodar-simulacao.md) e [no mundo real](docs/guias/como-rodar-real.md) |
| Ver dois ou três robôs físicos a partir do PC e medir as docas | [Rede e docas da frota física](docs/laboratorio/rede-e-docas-da-frota.md) |
| Rodar a missão com os robôs físicos | [Rodada no laboratório](docs/laboratorio/rodada-no-laboratorio.md) |
| Subir tudo e acompanhar a rodada no navegador (mapa, conversa, decisões, câmeras), ou rever uma rodada gravada | [Painel da missão](docs/guias/painel.md) |
| Gerar, salvar ou editar o mapa do laboratório | [Mapa do laboratório](docs/laboratorio/mapa-do-laboratorio.md) · [Docas no mapa](docs/laboratorio/docas-no-mapa.md) |

## Projeto

**[Sumário da documentação](docs/README.md)**: o que há em cada pasta de `docs/` e por onde começar.

- **[Entrega 1: relatório](docs/entregas/entrega-1-relatorio.md):** checklist, como gravar a demonstração, resultados, falhas, limitações e pontos em aberto.
- **[Missão completa](docs/sistema/missao-completa.md):** como rodar e como o sistema decide.
- **[Arquitetura](docs/sistema/arquitetura.md):** diagrama dos agentes, ferramentas e comunicação.

Já demonstramos patrulha contínua, início pela LLM e três metas simultâneas no mesmo mapa em um RViz. O coordenador da [missão completa](docs/sistema/missao-completa.md) tira os três das docas, distribui a busca, confirma cada achado com outro robô e os traz de volta acoplados dentro do prazo, na simulação, com percepção simulada ou pela câmera (detector por cor). Um vigia por robô os traz de volta se o coordenador cair. O mapa do laboratório (sala e corredor) foi feito em 07/12; faltam as docas nele, a frota física e a visão para objetos reais.

## Estrutura

- `docker/` guarda a receita do ambiente ROS Humble e Gazebo Fortress.
- `scripts/` guarda os comandos de construir, conferir e abrir o ambiente e de rodar a missão ([o que é cada um](scripts/README.md)).
- `missao/` reúne o coordenador, a lógica testável, a percepção, os vigias e as configurações do `maze` e do laboratório ([o que é cada arquivo](missao/README.md)).
- `sim/` reúne o launch da frota e a configuração do RViz. Os launches de navegação, localização e simulação vêm dos pacotes oficiais ([o que é cada arquivo](sim/README.md)).
- `mapas/` guarda os mapas do laboratório: o original do SLAM e o editado, que a missão usa ([o que é cada um](mapas/README.md)). Os testes do Gazebo usam pares de mundo e mapa do simulador oficial.
- `docs/` reúne a documentação em pastas: `entregas/`, `sistema/`, `guias/`, `laboratorio/`, `registros/` e `referencias/` ([sumário](docs/README.md)).

## Entrega completa

Depois da prova de navegação, o coordenador atribui rotas aos três robôs, registra o que cada um observou, encaminha a confirmação e calcula a hora de voltar às docas. A visão estima a posição dos alvos no mapa. A escolha do modelo e a execução na Raspberry Pi serão decididas com medições.

[Manual TurtleBot 4](https://turtlebot.github.io/turtlebot4-user-manual/software/overview.html) · [Resources](https://turtlebot.github.io/turtlebot4-user-manual/overview/resources.html) · [Tutoriais Humble](https://github.com/turtlebot/turtlebot4_tutorials/tree/humble) · [Orientações para o Codex](AGENTS.md)
