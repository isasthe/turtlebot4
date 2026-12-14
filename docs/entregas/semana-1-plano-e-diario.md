# Plano da primeira semana

Entregar uma execução reproduzível com **três TurtleBots simulados em um mundo, no mesmo mapa e em um RViz**. A evidência precisa mostrar controle individual e as três navegações sobrepostas no tempo. Use `maze` para o ensaio principal. O `warehouse` é a opção de cenário seguinte quando os modelos do Fuel estiverem preparados.

A base de um robô já tem [loop contínuo, cancelamento e uma volta iniciada pela LLM](../guias/4-patrulha-e-llm.md). A próxima prova usa o launch da frota com namespace e a mesma área livre do `maze`. Depois, avance para dois e três robôs. O desacoplamento tem um ensaio separado porque a ação já foi cancelada pelo simulador perto da doca.

| Dia | Fazer | Critério para avançar |
| --- | --- | --- |
| 1 | Usar a imagem já ensaiada. Rodar o launch de equipe_t7 com `robos:=1`, namespace `/robot1` e pose conhecida. | Há `/robot1/scan`, TF `map → base_link`, AMCL ativo e uma meta concluída. Guardar o comando, o ID da imagem e o log. |
| 2 | Subir dois robôs no mesmo `maze`. Definir poses iniciais e destinos em regiões separadas. Em outro ensaio, verificar detecção no laser e no costmap. | As duas poses aparecem no mapa. Uma meta para `robot2` move somente `robot2`. Registrar separadamente a identificação visual e a detecção de um robô como obstáculo pelo outro. |
| 3 | Subir três robôs. Enviar metas independentes com rotas disjuntas. Controlar os três pelo mesmo RViz e registrar os resultados por ação. | As três ações são aceitas, têm um intervalo comum em andamento e terminam. Confirmar que cada ação usa o namespace esperado. |
| 4 | Exercitar coordenação com rotas conhecidas. Atribuir uma região por robô. Fazer um teste de passagem compartilhada e simular uma observação. | O robô que encontrou o alvo indica a posição, outro é encaminhado para conferir e o terceiro continua a rota. Se a passagem for estreita, apenas um cruza por vez. |
| 5 | Repetir a demo do zero com outra pessoa do trio, usando os guias. Gravar a execução e fechar as decisões da semana 2. | Vídeo com mundo e RViz, logs com timestamps e três metas, ID da imagem, commit, comandos e limitações observadas. |

**Dia 1 concluído em 29/11/2026.** `robot1` publicou laser e odometria, localizou no mapa e concluiu uma meta no próprio namespace. O [registro do ensaio](../guias/5-frota-simulada.md#ensaio-registrado-com-robot1) traz as coordenadas, a imagem e os logs.

**Dia 2 concluído em 29/11/2026.** `robot1` e `robot2` publicaram laser no mesmo `maze`, localizaram no mesmo mapa e ativaram os controladores. A meta enviada a `/robot2/navigate_to_pose` retornou `SUCCEEDED` com `robot1` parado. O laser e o costmap de `robot1` registraram a aproximação de `robot2` e voltaram ao padrão inicial após o afastamento. A próxima prova é comandar três robôs com metas independentes e simultâneas. [Registro com dois robôs](../guias/5-frota-simulada.md#ensaio-registrado-com-dois-robôs)

**Dia 3 concluído em 29/11/2026.** Três metas retornaram `SUCCEEDED` com 42,70 s de sobreposição. A mesma janela do RViz também enviou uma meta bem-sucedida a cada robô. A subida precisou de recuperação de estados do Nav2 no notebook. O próximo marco é distribuir regiões, testar a reserva de passagem e simular a dupla verificação de um achado. [Registro com três robôs](../guias/5-frota-simulada.md#ensaio-registrado-com-três-robôs)

**Dia 4 concluído em 29/11/2026.** A imagem empacotada rodou a prova de coordenação de ponta a ponta no Gazebo. `robot2` aguardou a liberação da passagem e confirmou o achado simulado enquanto `robot3` mantinha a varredura. O ensaio concluiu em 216,9 s de tempo de parede após iniciar o coordenador. Na retomada, repita e grave a prova pelo [guia de coordenação](../guias/6-coordenacao-ensaio-dia-4.md).

## Onde paramos (atualizado em 02/12/2026)

**Feito em 02/12** ([revisão](../registros/2026-12-02-revisao-visao-ordens-docas.md)):
- Imagem reconstruída (`eb10a11aaad1`): `--camera-hz` passa a valer neste notebook.
- "Mande robô 2 para a doca", "voltem para as docas", "robot3, pare" e perguntas de estado ("onde você está?", "quanto falta?") são cumpridos pelo código na hora, mesmo com o robô buscando ou confirmando. A LLM é avisada, replaneja os outros e não pode desfazer a ordem.
- LLM mais rápida: contexto enxuto, com prefixo em cache. Por decisão, 8,2 → 4,9 s na GPU e 31 → 15 s na CPU. No Gazebo, mediana de ~13 s e nenhum tempo esgotado.
- Acoplamento mais robusto para docas próximas: `Dock` só perto da aproximação, cancelamento de `Dock` preso, fila configurável (`acoplamento.docas_vizinhas: 3`).
- **Rodada válida no Gazebo** com ordem de doca no meio da busca: 3 de 4 objetos, os três acoplados, fila de docas funcionando ([registro](../sistema/missao-completa.md#rodada-orquestrada-no-gazebo-em-02122026-com-ordens-do-operador)).

**Feito em 02/12, à noite** ([revisão da arquitetura](../sistema/arquitetura.md#revisão-de-02122026)):
- Ações barradas da LLM investigadas: eram o localizador pedindo para confirmar o próprio achado, decisões que envelheceram e tarefas fora do prazo. Com `pode_confirmar` e `areas_que_cabem` no contexto, os erros reais caíram de 4,4 para 1,5 por cenário.
- **Docas a 0,5 m, como no laboratório:** saída um por vez, com ponto de saída a 1,2 m; espera da volta no ponto de saída; `Dock` um por vez; fila no cálculo do prazo. Rodada válida no Gazebo: 4 de 4, 88 s de sobra ([ensaio](../sistema/missao-completa.md#docas-coladas-no-laboratório-05-m)).
- Alcance único da visão (2 m, a câmera descarta além dele) e alvos sorteados a cada rodada.
- O RViz mostra a última decisão da LLM. O `subir.sh` lê as docas do `maze.yaml`.

**Feito em 02/12, fim da tarde:**
- **Vigia por robô** (`missao/vigia.py`): com o coordenador derrubado por `kill -9`, os três robôs acoplaram sozinhos.
- **Docas a 0,5 m encostadas na parede**, como no laboratório: 3/3 rodadas curtas válidas.
- **Diagrama da arquitetura** ([`arquitetura.png`](../sistema/arquitetura.png)) e **relatório da entrega** ([entrega 1](entrega-1-relatorio.md)).

**Falta para fechar a semana 1:** gravar a demonstração ([como](entrega-1-relatorio.md#como-gravar-a-demonstração)) e uma pessoa do trio repeti-la pelos guias. Pontos a revisar e em aberto: [entrega 1](entrega-1-relatorio.md#pontos-a-revisar-e-em-aberto).


## Onde paramos em 01/12/2026

**A prova da semana 1 passou na simulação.** Rodada válida no Gazebo: três TurtleBots no mesmo mapa e no mesmo RViz, busca distribuída pelo coordenador, 4 de 4 objetos confirmados por outro robô e os três acoplados aos 475,6 s, com 124 s de sobra. Falta **gravar** uma rodada para fechar o marco. Detalhes em [missão completa](../sistema/missao-completa.md#rodada-válida-em-30112026-à-noite).

**Como repetir** (um comando por etapa, no estilo de Vidal)

```bash
./scripts/subir.sh --lidar-hz 10 --create3-hz 10
./scripts/rodada.sh 'Encontre a garrafa amarela, a caixa vermelha, a mochila azul e o cone laranja'
./scripts/descer.sh --tudo
```

**O que mudou hoje**
- Simulação de 11–26% para 85–96% do tempo real. Os sensores simulados da Create 3 rodavam a 62 Hz e eram o gargalo. Uma rodada caiu de 40–60 min para ~8 min de parede.
- Simulação e LLM numa rede Docker própria, sem depender do Wi-Fi do notebook.
- Coordenador mais leve: deixou de assinar o feedback de navegação, de que não precisa. Isso também reduz o tráfego no Wi-Fi do laboratório.
- Fila de acoplamento entre docas vizinhas e nova tentativa com pausa. Corrige a falha de acoplamento vista numa rodada.
- Subida que se recupera sozinha do `Aborting bringup`, em vez de derrubar a simulação.
- Teste de docas repetível (`missao/testar_docas.sh`): 9/9 na simulação. Serve também para medir as docas no laboratório.

**Decidido**
- **LLM:** Qwen3.5-4B local, com raciocínio desligado. Na GPU (`ISAC_LLM_GPU=1 ./scripts/llm.sh`), cada decisão leva 9–16 s.
- **A LLM orquestra as rotas** (`estrategia: llm`), com um agente por robô e o otimizador como ferramenta. A `gulosa` fica só para comparação.
- **O mapa real** será o `mapa_lab_novo` ampliado, com a porta no canto e o corredor longo para os dois lados. A simulação continua no `maze` até esse mapa existir.

**Em andamento: orquestração pela LLM** ([detalhes e medições](../sistema/missao-completa.md#orquestração-pela-llm-atualizado-em-01122026))
- Arquitetura em três níveis: LLM orquestradora com visão da missão inteira, planejador conjunto de rotas como ferramenta dela, e agente por robô que nunca fica parado. A LLM decide com `seguir_plano`, `planejar(robô, rota, foco)`, `confirmar`, `voltar` e `parar`, numa gramática restrita pelo estado.
- Avaliador, 8 cenários: a LLM empata com o planejador (3,62 objetos) e cobre mais com pista no pedido (92% contra 88%). No `maze`, sem semântica, não supera a ferramenta dela.
- Gazebo (01/12): rodada orquestrada válida, com 3 de 4 objetos e os três acoplados com 120 s de sobra. Uma pergunta do operador não mudou o plano. A LLM mandou voltar ~80 s cedo; o limite foi ajustado.
- Corrigidos: confirmações repetidas (O4), metas abortadas (O6) e a queda da LLM por memória (O5).
- Prontos para a etapa seguinte: nó de percepção pela câmera (`missao/percepcao_camera.py`) e o roteiro [da simulação para o real](../sistema/arquitetura.md#da-simulação-para-o-mundo-real).

Resumo do dia, pontos de revisão e próximos passos: [balanço de 01/12](../registros/2026-12-01-balanco-orquestracao-llm.md).

**Ao retomar**
1. Repetir a rodada orquestrada com o limite ajustado e gravá-la para fechar o marco. A rodada válida com a `gulosa` (4/4) também serve como prova da semana 1.
2. Testar um modelo maior na orquestração, pelo avaliador.
3. Em paralelo, no laboratório: [rede e docas da frota](../laboratorio/rede-e-docas-da-frota.md).

## Divisão sugerida

- **Ambiente e sensores** inicia a imagem, prepara o `maze`, verifica GPU, `/clock`, laser, TF e os spawns. Entrega uma execução que outro integrante consegue repetir.
- **Navegação e RViz** ajusta poses e destinos e valida a separação por namespace. Entrega a gravação das três metas e o log de resultados.
- **Coordenação e evidência** cadastra as regiões, define quem reserva passagens e quem confirma um achado. Entrega os timestamps e as decisões para a semana 2.

## Decisões para levar à semana 2

- **Controlador.** Um coordenador no PC distribui regiões. Cada robô recebe metas pelo seu próprio cliente `NavigateToPose`. O coordenador acompanha resultados em paralelo, cancela apenas o robô afetado e mantém uma meta ativa por robô.
- **Rotas.** Começar com regiões disjuntas e pontos conhecidos. Reservar corredores estreitos até o robô sair deles. Em caso de bloqueio, registrar a causa e reatribuir só o trecho afetado. Medir o tempo até o primeiro achado e o tempo da missão inteira antes de tentar otimizações.
- **Dupla verificação.** Um achado guarda descrição, robô, pose no mapa e hora. O coordenador escolhe outro robô pela distância e disponibilidade. A confirmação precisa de uma segunda observação, com tolerância espacial a definir no ensaio. O terceiro mantém a busca.
- **Prazo de retorno.** Reservar tempo para chegar e acoplar antes dos dez minutos. Medir separadamente navegação de retorno, aproximação e acoplamento dos três.
- **Visão e LLM.** O protótipo já encaminha uma frase a um modelo local para selecionar uma rota. Para alvos, comparar uma opção de detecção e atributos sem fotos do exemplar. Medir latência e uso de CPU/memória na Pi e no PC. Manter a imagem ROS separada do modelo local.

## Revisão da rota em 30/11/2026

A rota técnica se mantém: mapa conhecido, launches oficiais, um domínio com três namespaces, clientes `NavigateToPose` independentes e LLM limitada a escolhas validadas. O que muda é a ordem. Até aqui o esforço ficou na simulação do notebook. Os três riscos que podem impedir a entrega ainda não foram exercitados.

| Risco | Evidência | Resposta |
| --- | --- | --- |
| Três robôs físicos vistos de um PC ao mesmo tempo | Ninguém do grupo fez. Roberto registrou que dois robôs no mesmo Wi-Fi disputam as rotas do PC para a sub-rede interna da Create 3, igual em todos. Os robôs estavam em redes Wi-Fi diferentes. Houve perda de 20–35% dos pacotes e Create 3 a 100% de CPU. [Vários robôs em Roberto](../../../roberto/docs/tarefas/2026-11-25-varios-robos.md) | Ensaio de rede no laboratório já nesta semana, com decisão até 02/12. [Roteiro](../laboratorio/rede-e-docas-da-frota.md) |
| Percepção por descrição, sem fotos dos alvos | Nada implementado. A simulação roda com as câmeras desligadas para caber no notebook. | Testar com imagens da OAK-D real, gravadas em rosbag, e medir latência no PC. |
| Volta às docas em até 10 min, obrigatória | Nenhum acoplamento validado em equipe_t7. O manual avisa que nem toda função multirrobô é suportada na simulação. | Medir undock, retorno e dock de cada robô no laboratório durante o ensaio de rede. |

A simulação fica como bancada de lógica do coordenador. Ela já acumula correções em pacotes oficiais, câmeras desligadas e subida intermitente. Evite novos contornos nela, a menos que bloqueiem um teste do coordenador. O `coordenar.py` atual encena uma história com papéis fixos. A próxima versão segue o contrato da análise geral: tarefa, evento e observação, regiões com alocação gulosa, estados de cada objeto e um watchdog de prazo que independe da LLM. A LLM é consultada por eventos e devolve JSON validado, com alternativa determinística se falhar.

**Perguntas para o coordenador da disciplina.** A rodada avaliada é no robô físico ou na simulação? Qual é a data formal? Qual é a tolerância de confirmação? Quais objetos podem aparecer?

## Trabalho até a entrega final

> **Histórico (09/12/2026):** a lista viva do que falta agora é [entrega final: o que falta](entrega-final-pendencias.md). Esta seção fica como registro.

1. **Fechar a semana 1 (30/11).** Repetir a [prova de coordenação](../guias/6-coordenacao-ensaio-dia-4.md) com o script consolidado e gravar. Limitar a meio dia.
2. **Rede e docas da frota (30/11 a 02/12).** Seguir o [roteiro do laboratório](../laboratorio/rede-e-docas-da-frota.md). Se três robôs não forem vistos ao mesmo tempo, decidir com o coordenador a alternativa antes de investir nas outras frentes.
3. **Percepção (em paralelo).** Provar um alvo descrito por categoria, cor e atributo, publicar a posição no mapa e medir custo no PC. A Raspberry Pi fica para depois da primeira medição.
4. **Coordenador da missão (em paralelo, na simulação).** Rodada com até quatro alvos simulados, memória de regiões, estados dos objetos, prazo e retorno. Ligar a LLM ao coordenador e mostrar mapa, achados, decisões e tempo restante no RViz.
5. **Ensaio geral.** Gravar uma rodada completa, guardar logs de observações e decisões e reunir diagrama, instruções e relatório com resultados, falhas e intervenções.

São 9 dias úteis entre 30/11 e 10/12, dentro da estimativa anterior de 7 a 10 dias com as frentes em paralelo. Reavalie depois do ensaio de rede.

O roteiro e as checagens ROS estão no [guia da frota](../guias/5-frota-simulada.md). Se um robô falhar, anote o primeiro sinal que faltou entre spawn, `/clock`, laser, TF, pose, lifecycle e ação. Corrija esse ponto antes de ajustar parâmetros de navegação ou adicionar repetição automática.
