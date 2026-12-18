# Documentação de equipe_t7

**O que mudou recentemente:** [novidades](novidades.md), da mais nova à mais antiga.

Sumário de tudo o que está em `docs/`. Cada pasta tem um papel. Para estudar o projeto, siga o [guia de leitura](guia-de-leitura.md). Na dúvida, comece pela entrega atual ou pela missão completa.

| Pasta | Para que serve | Atualizada? |
| --- | --- | --- |
| [`entregas/`](#entregas) | O que entregar, o que já está pronto e o diário da semana | Sim, a cada avanço |
| [`sistema/`](#sistema) | Como a missão funciona hoje: comandos, arquitetura, visão | Sim, sempre que o código muda |
| [`guias/`](#guias) | Passo a passo do ambiente e dos primeiros ensaios, na ordem em que foram feitos | Só quando um passo muda |
| [`laboratorio/`](#laboratorio) | Robôs físicos: um robô, a rede da frota e as docas | Sim, quando formos ao laboratório |
| [`registros/`](#registros) | Revisões, balanços e especificações **datados**: o que se sabia naquele dia | Não: são fotografias do dia. O estado atual está em `entregas/` e `sistema/` |
| [`decisoes/`](decisoes/README.md) | ADRs: decisões difíceis de reverter, uma por arquivo | Sim, quando uma decisão muda |
| [`../specs/`](../specs/README.md) | Especificações (SDD) de mudanças grandes, uma pasta por spec | Sim, até a spec ser cumprida |
| [`referencias/`](#referencias) | Fontes externas, o que aprendemos com Roberto e Vidal, uso do Codex | Raramente |

## entregas

| Documento | Conteúdo |
| --- | --- |
| [Entrega 1: relatório](entregas/entrega-1-relatorio.md) | **Comece aqui.** Checklist das cinco entregas, como gravar a demonstração, resultados, intervenções, falhas, limitações e a lista única de **pontos a revisar e em aberto** |
| [Entrega final: pendências](entregas/entrega-final-pendencias.md) | **A lista viva do que falta para a task 2**, com as maiores pendências no topo |
| [Relatório final: ESQUELETO](entregas/relatorio-final-esqueleto.md) | Só a estrutura e os ponteiros (15/12); vai mudar muito até a entrega |
| [Semana 1: plano e diário](entregas/semana-1-plano-e-diario.md) | Plano dos dias 1 a 5, divisão no trio e a seção "Onde paramos", com o que foi feito em cada dia |

## sistema

| Documento | Conteúdo |
| --- | --- |
| [Missão completa](sistema/missao-completa.md) | Regras de decisão, comandos do operador, docas coladas, vigia, orquestração pela LLM e o registro de todas as rodadas |
| [Arquitetura](sistema/arquitetura.md) | Diagrama ([PNG](sistema/arquitetura.png) · [SVG](sistema/arquitetura.svg)), papéis dos agentes, nós e tópicos, comparação com a arquitetura de referência, pontos fracos, tamanho do código e o caminho para o robô real |
| [Visão](sistema/visao.md) | Câmeras na simulação, detector por cor, alcance de 2 m e o plano do pedido em linguagem natural até a detecção |
| [Requisitos do enunciado](sistema/requisitos-do-enunciado.md) | Os 8 requisitos e as regras da rodada, cada um ligado ao doc, ao código e ao que falta |
| [Vida de uma rodada](sistema/vida-de-uma-rodada.md) | A rodada no tempo: mapa único, percepção, vida de um objeto, retorno, frequências |
| [Registro e supervisão](sistema/registro-e-supervisao.md) | Tópicos, marcadores do RViz e catálogo de eventos do `.jsonl` |
| [Glossário](sistema/glossario.md) | Termos do diagrama, dos docs e do código |

## guias

Na ordem em que um colega novo deve seguir:

| Documento | Conteúdo |
| --- | --- |
| [1. Ambiente Docker](guias/1-ambiente-docker.md) | Construir e conferir a imagem `isac-tb4:humble` |
| [2. Gazebo e vídeo](guias/2-gazebo-e-video.md) | Primeira janela do Gazebo; tela preta |
| [3. Navegação com um robô](guias/3-navegacao-um-robo.md) | Primeira meta do Nav2 no mapa |
| [4. Patrulha e LLM](guias/4-patrulha-e-llm.md) | Rota contínua e início por frase em português |
| [5. Frota simulada](guias/5-frota-simulada.md) | Um, dois e três robôs no mesmo mapa e no mesmo RViz (dias 1 a 3) |
| [6. Coordenação, ensaio do dia 4](guias/6-coordenacao-ensaio-dia-4.md) | Reserva de passagem e confirmação por outro robô, antes da missão completa |
| [Como rodar na simulação](guias/como-rodar-simulacao.md) e [no mundo real](guias/como-rodar-real.md) | Preparação, desempenho, `subir.sh` e `rodada.sh` com opções, pedido e catálogo, fim da rodada, conferência e problemas comuns |
| [Painel da missão](guias/painel.md) | Página no navegador com mapa, conversa, decisões e câmeras; `scripts/painel.sh` sobe tudo; reprodução de registros |

## laboratorio

| Documento | Conteúdo |
| --- | --- |
| [Um robô no laboratório](laboratorio/um-robo-no-laboratorio.md) | Robô físico com o mapa da sala |
| [Rede e docas da frota](laboratorio/rede-e-docas-da-frota.md) | Ver dois ou três robôs a partir do PC e medir as docas |
| [Rodada no laboratório](laboratorio/rodada-no-laboratorio.md) | A missão com os robôs físicos: o que sobe onde, a rodada, os ensaios em ordem e os tempos tirados do registro |
| [Ensaio 1.5](laboratorio/ensaio-1-5/README.md) | Um robô, com visão e LLM, na sala leste: acha cubo e bola, ignora garrafa e urso e volta sozinho (sem confirmação, só neste ensaio) |
| [Mapa do laboratório](laboratorio/mapa-do-laboratorio.md) | Gerar o mapa por SLAM, salvar, editar limites e áreas espúrias; problemas conhecidos |
| [Docas no mapa](laboratorio/docas-no-mapa.md) | Medir a pose das docas com um robô só e marcá-las no mapa |
| [Roteiro de 18/12, driver da câmera](laboratorio/roteiro-2026-12-18-driver-camera.md) | Testes obrigatórios do driver de fábrica: parâmetros, profundidade sem recarregar, doca e reinício, com um robô |
| [Roteiro de 15/12 com robô](laboratorio/roteiro-2026-12-15-robos.md) | Painel na vida real, tempo de cada passo da subida, descoberta no PC e a checagem do E20, com um robô |
| [PC do laboratório](laboratorio/pc-do-laboratorio.md) | Configuração do PC (CPU, GPU, NPU, RAM, Wi-Fi, Docker) e o que ela permite, para decidir o que roda onde |
| [Entrega final: o que falta](entregas/entrega-final-pendencias.md) | Pendências por bloco (docas, Nav2, setores, visão, LLM, visualização com chat, diagrama, demonstração), com estado e ordem sugerida |

## registros

Revisões datadas, em ordem cronológica. Leia para entender **por que** algo foi decidido.

| Documento | Conteúdo |
| --- | --- |
| [01/12: balanço da orquestração pela LLM](registros/2026-12-01-balanco-orquestracao-llm.md) | Problemas O1–O6, orquestração em três níveis e medições |
| [01/12: lacunas da simulação](registros/2026-12-01-lacunas-da-simulacao.md) | Visão nos robôs simulados e ida a um lugar nomeado, como foram levantadas |
| [01/12: spec de visão e ordem](registros/2026-12-01-spec-visao-e-ordem/BUILD_REPORT.md) | Especificação (Brainstorm, Define, Design, Ordem), relatório de implementação e evidências das rodadas |
| [02/12: revisão de visão, ordens e docas](registros/2026-12-02-revisao-visao-ordens-docas.md) | Acoplamento, alcance da visão, lentidão da LLM e a situação de cada item |
| [07/12: setores do mapa](registros/2026-12-07-setores-do-mapa/README.md) | Como dividir o mapa final e repartir a busca entre os três robôs: docas, espaçamento, setores e estratégias comparados no avaliador |
| [10/12: rodadas reais com dois robôs](registros/2026-12-10-rodadas-reais/README.md) | Nenhum objeto confirmado: tempos de saída e acoplamento, falhas, filtro de borda em análise e roteiro da medição parada |
| [11/12: teste definitivo](registros/2026-12-11-teste-definitivo/README.md) | Três robôs no laboratório: primeira confirmação cruzada (garrafa), Wi-Fi com 3 Nav2 corrigido, base Create 3 que sai da descoberta |
| [14/12: comandos, código × LLM](registros/2026-12-14-comandos-llm/README.md) | 36 comandos, 3 modelos: LLM-primeiro no máximo 80,6 %; fica o código-primeiro com o 4B |
| [15/12: ensaio na simulação](registros/2026-12-15-ensaio-simulacao/README.md) | Rodada no laboratório simulado com o código de hoje: as frases do operador funcionaram; achados E19 a E21 (um Nav2 fora do ar apaga a busca de todos) |
| [15/12: painel, conversa e nova subida](registros/2026-12-15-painel-conversa-e-subida/README.md) | Histórico da conversa entre rodadas e o painel seguindo um novo `subir.sh --lab`; conferido ao vivo sem robô |
| [16/12: E22 verificado e rodadas com o robot1](registros/2026-12-16-e22-e-rodadas-um-robo/README.md) | E22 resolvido (4 passagens limpas); urso achado; garrafa recusada pela regra do `skateboard` sem cor; cubo visto em 1 quadro só (C6); doca fora do lugar espelha o AMCL |
| [15/12: descoberta no PC e rodadas reais com o robot1](registros/2026-12-15-descoberta-pc-e-rodadas-um-robo/README.md) | Subida de 27 s; descoberta no PC funciona com o robô limpo, mas o B6 segue; 4 rodadas reais (1 completa) e o Nav2 que não sai dos pontos 0 e 1 (causa achada em 16/12: o mapa no costmap local) |
| [15/12: comandos fim a fim](registros/2026-12-15-comandos-fim-a-fim/README.md) | O classificador do ADR-002 não estava ligado; ligado e ajustado: 59,8 % → 96,6 % (controle 21/22) |
| [11/12: apresentação ao Victor](registros/2026-12-11-apresentacao-victor/README.md) | Duas rodadas sem confirmação: painel parado (bug), ~8 min de subida, robot2 fora, LLM aceitou o "cachorrinho" e não removeu o urso |

## referencias

| Documento | Conteúdo |
| --- | --- |
| [Análise das fontes](referencias/analise-das-fontes.md) | Documentação oficial, papers e código externo que orientam as decisões |
| [Roberto e Vidal](referencias/roberto-e-vidal.md) | O que as duas referências locais ensinam |
| [Driver de fábrica da OAK-D](referencias/driver-oakd-de-fabrica.md) | O que as fontes oficiais dizem da câmera, e os testes obrigatórios antes de trocar o nosso driver (18/12) |
| [Trabalhar com o Codex](referencias/trabalhar-com-codex.md) | Quando usar scripts, o subagente leve ou o agente principal |

## Código

Cada pasta de código tem o seu sumário, com uma linha por arquivo: [`missao/`](../missao/README.md) (a missão e os testes), [`scripts/`](../scripts/README.md) (comandos do host) e [`sim/`](../sim/README.md) (launch e RViz).

## Regras para manter organizado

- O estado atual vai em `entregas/` e `sistema/`. Uma revisão datada nova vai em `registros/AAAA-MM-DD-assunto.md` e não é editada depois.
- Nome de arquivo diz o conteúdo. Guias levam número na ordem de uso.
- Ao mover um arquivo, use `git mv` e confira os links: nenhum link relativo pode ficar quebrado.
- Arquivo de código novo ganha uma linha no `README.md` da sua pasta.
