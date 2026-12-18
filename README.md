# equipe_t7 · Busca colaborativa com TurtleBot 4

Três TurtleBots 4 buscam objetos pedidos em linguagem natural, no mesmo mapa e numa só tela. Um robô localiza cada objeto, outro confirma, e os três voltam às docas em até dez minutos. Uma LLM local coordena a busca, a confirmação e o retorno ([enunciado](contexto/enunciado-desafio.png)).

Em 18/12/2026, no laboratório, a missão rodou completa com os três robôs: 3 de 3 objetos e os três acoplados em 336 s.

**Tudo o que se entrega está em [`entregaveis/`](entregaveis/README.md):**
1. [código, configurações e instruções de execução](entregaveis/1-codigo-e-instrucoes/README.md);
2. [diagrama dos agentes, ferramentas e comunicação](entregaveis/2-diagrama/README.md);
3. [demonstração](entregaveis/3-demonstracao/README.md);
4. [registro das rodadas](entregaveis/4-registro/README.md);
5. [relatório](entregaveis/5-relatorio/relatorio-final.md).

**Para rodar:** com os robôs nas docas, `./scripts/painel.sh robot1 robot2 robot3` e o pedido na conversa do painel (http://127.0.0.1:8090). Os detalhes estão nas [instruções](entregaveis/1-codigo-e-instrucoes/README.md).

## Estrutura

| Pasta | Conteúdo |
| --- | --- |
| `entregaveis/` | As 5 entregas do enunciado |
| `missao/` | Coordenador, lógica, LLM, vigias, configurações e testes ([arquivos](missao/README.md)) |
| `visao/` | Visão no PC: YOLO sobre a câmera de fábrica e posição no mapa ([arquivos](visao/README.md)) |
| `painel/` | Painel web: mapa, conversa e decisões |
| `scripts/` | Subir, descer, conversar e conferir ([arquivos](scripts/README.md)) |
| `sim/` | Simulação no Gazebo, com o mesmo coordenador ([arquivos](sim/README.md)) |
| `mapas/` | O mapa do laboratório ([arquivos](mapas/README.md)) |
| `treino_visao/` | Ajuste fino do YOLO11n com o cubo mágico |
| `docker/`, `config/` | A imagem ROS 2 Humble e as configurações de DDS e SLAM |
| `docs/` | Apoio: decisões, sistema, guias, laboratório e registros ([sumário](docs/README.md)) |
| `specs/` | Especificações de correções grandes |
| `contexto/` | O enunciado |

[Manual TurtleBot 4](https://turtlebot.github.io/turtlebot4-user-manual/software/overview.html) · [Tutoriais Humble](https://github.com/turtlebot/turtlebot4_tutorials/tree/humble)
