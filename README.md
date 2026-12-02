# Isac · Busca colaborativa com TurtleBot 4

Três TurtleBots 4 buscam objetos descritos em linguagem natural. Eles operam no mesmo mapa e aparecem numa só tela. Um robô localiza o objeto, outro confirma a observação e os três voltam às docas em até dez minutos. O [enunciado](contexto/enunciado-desafio.png), a [análise geral](contexto/01_Analise_geral_Physical_AI.docx) e as [referências](contexto/02_Referencias_papers_repositorios.docx) ficam em `contexto/`.

## Comece aqui

**Para colegas que clonaram do GitHub.** Os guias citam `../roberto` e `../vidal`, duas referências locais que não fazem parte deste repositório. Para os links funcionarem, clone este repositório como `isac` dentro de uma pasta `physical_ai`, ao lado delas. Os originais: [Roberto207/physical_ai](https://github.com/Roberto207/physical_ai) e [vidal56/My_Turtle](https://github.com/vidal56/My_Turtle). Os `logs/` e o `.cache/` ficam fora do Git: cada máquina gera os seus.

Abra **`physical_ai/isac`** no editor. Se o terminal estiver em `physical_ai`, rode `cd isac`. Os arquivos Markdown ficam em **`isac/docs/`** e aparecem nos links abaixo. As pastas `roberto` e `vidal`, ao lado de `isac`, são referências de consulta.

| Situação | Guia |
| --- | --- |
| Primeiro uso do Docker ou dúvida sobre a imagem | [1. Preparar e conferir o ambiente](docs/ambiente.md) |
| Primeira janela do Gazebo ou tela preta | [2. Testar Gazebo e vídeo](docs/gazebo.md) |
| Primeira meta no mapa, com um robô no simulador | [3. Testar Nav2](docs/navegacao.md) |
| Repetir uma rota ou iniciar por uma frase em português | [4. Testar patrulha e LLM local](docs/patrulha.md) |
| Usar o robô físico com o mapa da sala | [Preparar e testar no laboratório](docs/laboratorio.md) |
| Testar um namespace e avançar até três robôs | [Simulação da frota](docs/simulacao.md) |
| Ensaiar reserva de passagem e confirmação por outro robô | [Busca e confirmação em simulação](docs/coordenacao.md) |
| Rodar a missão inteira: docas, busca, confirmação e retorno | `./scripts/subir.sh --lidar-hz 10 --create3-hz 10` e `./scripts/rodada.sh '…'` · [Missão completa](docs/missao.md) |
| Ver dois ou três robôs físicos a partir do PC e medir as docas | [Rede e docas da frota física](docs/rede-frota.md) |

## Projeto

- **[Entrega 1](docs/entrega-1.md): checklist das cinco entregas, como gravar a demonstração e o relatório (resultados, intervenções, falhas, limitações).**
- [Primeira semana](docs/semana-1.md) reúne os marcos, a divisão no trio e as evidências da entrega.
- [Balanço de 01/12](docs/balanco-01-12.md) resume a orquestração pela LLM, os resultados, os pontos de revisão e os próximos passos.
- [Revisão de 02/12](docs/revisao-02-12.md) analisa a visão, as ordens e o acoplamento que entraram depois, com os próximos passos.
- [Arquitetura](docs/arquitetura.md): diagrama dos agentes, ferramentas e comunicação (entrega 2), comparação com a macroarquitetura de referência e pontos fracos.
- [Visão na simulação](docs/visao.md) explica o detector por cor, `--visao` e onde ver as imagens e os registros.
- [Lacunas de escopo na simulação](docs/lacunas-simulacao.md) descreve o que ainda falta planejar e implementar: visão nos robôs simulados e comando de ida a um lugar nomeado.
- [Análise das fontes](docs/referencias.md) detalha a documentação, os papers e o código externo que orientam as decisões.
- [Roberto e Vidal](docs/roberto-vidal.md) compara as duas referências locais.
- [Trabalhar com o Codex](docs/codex.md) mostra quando usar scripts, o subagente leve ou o agente principal.

Já demonstramos patrulha contínua, início pela LLM e três metas simultâneas no mesmo mapa em um RViz. O coordenador da [missão completa](docs/missao.md) tira os três das docas, distribui a busca, confirma cada achado com outro robô e os traz de volta acoplados dentro do prazo, na simulação e com percepção simulada. Faltam a rede da frota física e a percepção pela câmera.

## Estrutura

- `docker/` guarda a receita do ambiente ROS Humble e Gazebo Fortress.
- `scripts/` guarda os comandos de construir, conferir e abrir o ambiente.
- `missao/` reúne o coordenador, a lógica testável, a percepção simulada e as configurações do `maze` e do laboratório.
- `sim/` reúne o launch da frota e a configuração do RViz. Os launches de navegação, localização e simulação vêm dos pacotes oficiais.
- `mapas/` guarda o mapa original do laboratório. Os testes do Gazebo usam pares de mundo e mapa do simulador oficial.
- `docs/` reúne os procedimentos e a [comparação entre Roberto e Vidal](docs/roberto-vidal.md).

## Entrega completa

Depois da prova de navegação, o coordenador atribui rotas aos três robôs, registra o que cada um observou, encaminha a confirmação e calcula a hora de voltar às docas. A visão estima a posição dos alvos no mapa. A escolha do modelo e a execução na Raspberry Pi serão decididas com medições.

[Manual TurtleBot 4](https://turtlebot.github.io/turtlebot4-user-manual/software/overview.html) · [Resources](https://turtlebot.github.io/turtlebot4-user-manual/overview/resources.html) · [Tutoriais Humble](https://github.com/turtlebot/turtlebot4_tutorials/tree/humble) · [Orientações para o Codex](AGENTS.md)
