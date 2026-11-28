# Isac · Busca colaborativa com TurtleBot 4

O desafio usa **três TurtleBots 4 em um mapa previamente construído**, com controle e supervisão na mesma tela. A missão completa vai da saída das docas à busca de até quatro objetos por descrição, confirmação independente por outro robô e reacoplamento dos três em até 10 minutos. [Enunciado](../nova%20task.png)

## Onde está cada coisa

| Pasta | Conteúdo |
| --- | --- |
| `docker/` | Uma imagem Jammy/Humble/Fortress para o notebook Linux 26. O PC do laboratório pode rodar nativamente se a pilha instalada conferir. |
| `sim/` | Um launch a partir dos pacotes oficiais e uma configuração RViz. |
| `mapas/` | `mapa_lab_novo.yaml` e `mapa_lab_novo.pgm`, copiados do mapa que vocês fizeram na sala. |
| `docs/` | [Como executar e depurar](docs/simulacao.md) e [o que aprendemos com Roberto e Vidal](docs/roberto-vidal.md). |

## Primeira prova

1. No [guia](docs/simulacao.md), confira o ambiente e rode o tutorial oficial com **um** robô. A prova é uma meta aceita e concluída.
2. Use o mesmo mundo e mapa no launch de Isac. Repita com **um, dois e três**. Em um RViz, mande uma meta para robot2 e confira que os outros ficam parados. Depois envie as três metas e registre o intervalo em que os três navegam.
3. Com essa prova registrada, acrescente um coordenador com uma fila por robô e clientes de ação independentes. Comece com três rotas disjuntas. Teste uma passagem compartilhada e uma observação simulada que outro robô confirma enquanto o terceiro segue buscando.

**Estado:** imagem Docker e simulação ainda aguardam execução no Linux. O ensaio inicial usa o par oficial `warehouse` porque o cenário Gazebo da sala não foi encontrado no material local. O mapa da sala já está disponível para testar localização com o LiDAR dos robôs físicos.

## Entrega completa

Um coordenador e um agente por robô usam a mesma LLM central. O coordenador reserva rotas, valida decisões, registra observações e garante orçamento para o retorno. A tela mostra mapa, robôs, objetos, tempo e decisões. A evidência final inclui código e instruções, diagrama, demonstração, registro da rodada e relatório. Para visão, a hipótese é detectar classe e checar atributos do recorte sem treino com fotos dos alvos específicos. Modelo, execução na Raspberry Pi e tolerância da confirmação serão avaliados depois da prova de navegação.
