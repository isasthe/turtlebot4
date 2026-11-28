# Isac · Busca colaborativa com TurtleBot 4

Três TurtleBots no mesmo mapa, numa única tela de supervisão, procurando e verificando alvos em paralelo. Trabalho em trio. O mapa será construído previamente.

| Arquivo | Para que serve |
| --- | --- |
| [AGENTS.md](AGENTS.md) | Instruções de trabalho para quem retomar com IA |
| [Desafio](docs/desafio.md) | Regras, entregáveis e hipóteses para a segunda semana |
| [Roberto e Vidal](docs/roberto-vidal.md) | Revisão dos projetos anteriores e decisões que ela fundamenta |
| [Semana 1](docs/semana-1.md) | Plano de execução, divisão do trio e critérios de aceite |
| [Simulação](docs/simulacao.md) | Comandos para subir, localizar e comandar os robôs |
| [Referências](docs/referencias.md) | Upstream e demonstrações semelhantes, com aplicação no projeto |

## Estado atual

O ponto de partida é um launch que chama os pacotes oficiais do Humble e uma configuração RViz com mapa e poses AMCL. O ensaio inicial usa o mapa oficial do mundo `warehouse`, antes da troca pelo mapa da equipe. A sequência reproduzível no PC do laboratório está em [Simulação](docs/simulacao.md).

No notebook com Linux 26, o [Dockerfile](Dockerfile) fornece Jammy, Humble e Fortress. No PC do laboratório, confirme a versão instalada e compare com a execução nativa usando o mesmo launch e mapa.

| Evidência | Situação |
| --- | --- |
| Referências locais Roberto `08526b5` e Vidal `1c6b344` | Revisão estática; histórico e limitações registrados |
| Launch e configuração RViz de Isac | Preparados para o Humble; execução no laboratório pendente |
| Dockerfile para o notebook | Preparado para Linux; build da imagem e teste gráfico pendentes |
| Coordenação, rotas e reconhecimento em movimento | Critérios e provas definidos para a semana 1 |

Após cada ensaio, atualize o estado com data, commit, máquina, versões, cenário e resultado observável. Ao reportar uma falha, registre o primeiro sintoma, o comando e o trecho do log que o demonstra.
