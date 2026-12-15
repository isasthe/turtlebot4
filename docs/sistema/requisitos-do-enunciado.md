# Os 8 requisitos do enunciado, um a um

Mapa do enunciado ([`contexto/enunciado-task2.md`](../../../../docs/contexto/enunciado-task2.md)) para o que existe: onde ler, onde está no código e o que **ainda falta**. A coluna "Falta" é honesta: o que a simulação cobre e o que só o laboratório vai provar. As tarefas e etapas em andamento ficam em [entrega final: o que falta](../entregas/entrega-final-pendencias.md).

## Regras da rodada

| Regra do enunciado | Como o código a cumpre | Onde |
| --- | --- | --- |
| Até 4 objetos por rodada, em linguagem natural, posições desconhecidas | `llm.interpretar_pedido` escolhe ids de um catálogo fechado; `MAX_OBJETOS = 4`; os alvos são sorteados a cada rodada (semente no log) | `llm.py`, `logica.py`, `percepcao_simulada.py` |
| 10 min, do comando de início até os três reacoplados | `tempo.limite: 600` no YAML; o relógio corre de `iniciar()` até o último `acoplado`; evento `fim` com `valido` | `ciclo.finalizar`, `config/*.yaml` |
| Objeto concluído = detectado por um robô e confirmado por outro, dentro da tolerância | `Missao.observar`: o 2º relato precisa ser de **outro** robô e a menos de `confirmacao.tolerancia` (0,5 m) do primeiro | `logica.py` |
| Pontuação: mais objetos; empate, menor tempo | O evento `fim` traz `concluidos` e `duracao`; o resumo da rodada sai no log e no RViz | `registro-e-supervisao.md` |
| Retorno dos três aos docks no prazo é obrigatório | **Religado em 09/12** (desligado de 02/12 a 09/12): `logica.cabe` barra tarefa que não cabe e `precisa_voltar` chama de volta, até sobre ordem do operador; `tempo.margem` 30 s. O vigia cobre a queda do coordenador | `logica.cabe`, `ciclo._passo`, `vigia.py` |

## Requisitos

| # | Requisito | Onde ler | Onde está no código | Falta / limite |
| --- | --- | --- | --- | --- |
| 1 | Mapeamento e localização: mapa único, três robôs no mesmo referencial | [Mapa único e localização](vida-de-uma-rodada.md#1-preparação-mapa-único-e-localização) | `sim/sim.launch.py` (mesmo mapa, `localization:=true`), `missao/preparar.sh` (pose inicial = doca), `missao/gerar_pontos.py` | **O mapa do laboratório foi feito em 07/12** (`mapas/lab_final_editado`, [como](../laboratorio/mapa-do-laboratorio.md)); docas medidas em 08/12, ainda provisórias (incerteza de 0,29–0,40 m, [`pontos_doca.md`](../../mapas/pontos_doca.md)). Cada robô tem o seu AMCL: os três só estão "no mesmo referencial" porque carregam o mesmo mapa e partem de docas conhecidas. Não há correção mútua entre robôs |
| 2 | Percepção visual: identificar objetos e estimar posição no mapa | [Visão](visao.md) e [da imagem ao ponto no mapa](vida-de-uma-rodada.md#3-percepção-da-imagem-ao-ponto-no-mapa) | `percepcao_camera.py`, `detectores.py`; `percepcao_simulada.py` como alternativa | Detector testado só no Gazebo. Objetos reais do laboratório e descrições livres (fora do catálogo) não estão resolvidos |
| 3 | Arquitetura multiagente: coordenador + um agente por robô; mesma LLM central | [Arquitetura](arquitetura.md), [lendo o diagrama](arquitetura.md#lendo-o-diagrama-caixa-por-caixa) | `coordenador.py` (nó), `ciclo.py` (agentes por robô), `orquestrador.py` + `llm.py` (LLM central), `vigia.py` (processo por robô) | O "agente por robô" é um objeto **dentro** do processo do coordenador; só o vigia é processo próprio. A referência do veterano prevê agentes independentes |
| 4 | Reasoning: distribuir a busca, revisar o plano e decidir quando retornar | [Orquestração pela LLM](missao-completa.md#orquestração-pela-llm-atualizado-em-01122026), [arquitetura: a LLM coordena de fato?](arquitetura.md#a-llm-coordena-de-fato) | `orquestrador.py` (prompt, esquema, `planejar_rotas`, `validar`) | No `maze`, sem nomes de lugares, a LLM aprova o planejador quase sempre; o raciocínio semântico só aparece com pistas no pedido e áreas com nomes reais |
| 5 | Memória e comunicação: áreas visitadas e estados não encontrado · localizado · concluído | [Vida de um objeto](vida-de-uma-rodada.md#4-a-vida-de-um-objeto), [registro](registro-e-supervisao.md) | `logica.Missao` (pontos visitados, `Objeto.estado`), tópicos `/missao/*` | A memória é só do coordenador e vive na RAM; o `.jsonl` é o registro, não um estado recarregável |
| 6 | Execução: metas válidas para o Nav2, da saída ao reacoplamento | [Missão completa: docas](missao-completa.md#regras-de-decisão), [docas coladas](missao-completa.md#docas-coladas-no-laboratório-05-m) | `coordenador.py` (`Undock`, `NavigateToPose`, `Dock`), `mapa.py` (pontos alcançáveis), `ciclo.py` (filas, tentativas) | Docas a ~0,5 m só foram vistas no Gazebo; falta ensaiar no laboratório. **Limitação (15/12, E20):** robô cujo Nav2 morre na rodada sai dela, parado, sem reacoplar; os outros seguem, e o `fim` sai inválido |
| 7 | Confirmação cruzada: outro robô verifica enquanto a busca continua | [Vida de um objeto](vida-de-uma-rodada.md#4-a-vida-de-um-objeto) | `logica.escolher_verificador`, `pose_de_verificacao`, `observar`; `ciclo._designar_confirmacao` | Tolerância de 0,5 m é **provisória** (o enunciado não dá o valor) |
| 8 | Supervisão: mapa, objetos, tempo restante e decisões numa só visão | [Registro e supervisão](registro-e-supervisao.md) | `coordenador.Ros.publicar` (`/missao/marcadores`), `sim/frota*.rviz`, `logs/missao-*.jsonl` | Não há painel web; a "visão única" é o RViz com os marcadores |

## Objetos da prova no mundo real (informados em 05/12/2026)

| Objeto | O que se sabe | Consequência para a visão |
| --- | --- | --- |
| Bola de vôlei | Fixo | Classe do COCO (`sports ball`); outras bolas podem ser distratores |
| Garrafinha | A cor é definida na hora da rodada | Classe do COCO (`bottle`); a cor precisa ser conferida (HSV no recorte ou na máscara) |
| Cubo mágico | Fixo | Não é classe do COCO: pede vocabulário aberto, fine-tune ou outra verificação |
| Objeto surpresa | Urso de pelúcia, de forma e cor desconhecidas | Classe do COCO (`teddy bear`); sem cor para conferir |

## Perguntas do enunciado que continuam em aberto

Valor oficial da tolerância, onde será a prova, qual LLM é aceita e se a demonstração precisa ser no robô real. A lista completa está em [`docs/contexto/projeto.md`](../../../../docs/contexto/projeto.md), seção 3, e em [Entrega 1: pontos a revisar](../entregas/entrega-1-relatorio.md#pontos-a-revisar-e-em-aberto).
