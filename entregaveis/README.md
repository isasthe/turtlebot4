# Entregáveis: busca colaborativa com três TurtleBots 4

Três TurtleBots 4 buscam até 4 objetos pedidos em linguagem natural, num mapa único. Um robô localiza cada objeto, outro confirma, e os três voltam às docas em até 10 min. Uma LLM central decide a busca, a confirmação e o retorno ([enunciado](../contexto/enunciado-desafio.png)).

**Resultado (18/12/2026, laboratório):**

| Rodada (pedido) | Robôs | Objetos concluídos | Duração | Válida | Vídeo da tela |
| --- | --- | --- | --- | --- | --- |
| 17:24 | 3 | 3 de 3 (cubo, garrafa, urso) | 336 s | Sim, os três acoplados | — |
| 17:05 | 3 | 3 de 4 (garrafa, cubo, urso; a 2ª garrafa não foi confirmada) | 530 s | Sim, os três acoplados | — |
| 16:57 | 3 | 2 de 2 (garrafa, cubo) | 210 s | Sim, os três acoplados | `video_final_2` |
| 16:36 | 2 | 4 de 4 (duas garrafas, cubo, urso) | 355 s | Sim, os dois acoplados | `video_final_1` |

As outras rodadas do dia, inclusive uma com uma garrafa falsa (15:31), estão no [registro](4-registro/README.md).

| # | Entrega pedida | Onde |
| --- | --- | --- |
| 1 | Código, configurações e instruções de execução | [`1-codigo-e-instrucoes/`](1-codigo-e-instrucoes/README.md): como rodar e o [mapa do código](1-codigo-e-instrucoes/mapa-do-codigo.md) |
| 2 | Diagrama dos agentes, ferramentas e comunicação | [`2-diagrama/`](2-diagrama/README.md) |
| 3 | Demonstração completa: docks → busca → confirmação → docks | [`3-demonstracao/`](3-demonstracao/README.md) |
| 4 | Registro de observações, decisões, objetos concluídos e tempos | [`4-registro/`](4-registro/README.md): as rodadas de 18/12 e o [catálogo de eventos](4-registro/eventos.md) |
| 5 | Relatório: resultados, intervenções, falhas e limitações | [`5-relatorio/`](5-relatorio/relatorio-final.md) |
