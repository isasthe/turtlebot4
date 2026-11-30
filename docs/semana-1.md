# Plano da primeira semana

Entregar uma execução reproduzível com **três TurtleBots simulados em um mundo, no mesmo mapa e em um RViz**. A evidência precisa mostrar controle individual e as três navegações sobrepostas no tempo. Use `maze` para o ensaio principal. O `warehouse` é a opção de cenário seguinte quando os modelos do Fuel estiverem preparados.

A base de um robô já tem [loop contínuo, cancelamento e uma volta iniciada pela LLM](patrulha.md). A próxima prova usa o launch da frota com namespace e a mesma área livre do `maze`. Depois, avance para dois e três robôs. O desacoplamento tem um ensaio separado porque a ação já foi cancelada pelo simulador perto da doca.

| Dia | Fazer | Critério para avançar |
| --- | --- | --- |
| 1 | Usar a imagem já ensaiada. Rodar o launch de Isac com `robos:=1`, namespace `/robot1` e pose conhecida. | Há `/robot1/scan`, TF `map → base_link`, AMCL ativo e uma meta concluída. Guardar o comando, o ID da imagem e o log. |
| 2 | Subir dois robôs no mesmo `maze`. Definir poses iniciais e destinos em regiões separadas. Em outro ensaio, verificar detecção no laser e no costmap. | As duas poses aparecem no mapa. Uma meta para `robot2` move somente `robot2`. Registrar separadamente a identificação visual e a detecção de um robô como obstáculo pelo outro. |
| 3 | Subir três robôs. Enviar metas independentes com rotas disjuntas. Controlar os três pelo mesmo RViz e registrar os resultados por ação. | As três ações são aceitas, têm um intervalo comum em andamento e terminam. Confirmar que cada ação usa o namespace esperado. |
| 4 | Exercitar coordenação com rotas conhecidas. Atribuir uma região por robô. Fazer um teste de passagem compartilhada e simular uma observação. | O robô que encontrou o alvo indica a posição, outro é encaminhado para conferir e o terceiro continua a rota. Se a passagem for estreita, apenas um cruza por vez. |
| 5 | Repetir a demo do zero com outra pessoa do trio, usando os guias. Gravar a execução e fechar as decisões da semana 2. | Vídeo com mundo e RViz, logs com timestamps e três metas, ID da imagem, commit, comandos e limitações observadas. |

**Dia 1 concluído em 29/11/2026.** `robot1` publicou laser e odometria, localizou no mapa e concluiu uma meta no próprio namespace. O [registro do ensaio](simulacao.md#ensaio-registrado-com-robot1) traz as coordenadas, a imagem e os logs.

**Dia 2 concluído em 29/11/2026.** `robot1` e `robot2` publicaram laser no mesmo `maze`, localizaram no mesmo mapa e ativaram os controladores. A meta enviada a `/robot2/navigate_to_pose` retornou `SUCCEEDED` com `robot1` parado. O laser e o costmap de `robot1` registraram a aproximação de `robot2` e voltaram ao padrão inicial após o afastamento. A próxima prova é comandar três robôs com metas independentes e simultâneas. [Registro com dois robôs](simulacao.md#ensaio-registrado-com-dois-robôs)

**Dia 3 concluído em 29/11/2026.** Três metas retornaram `SUCCEEDED` com 42,70 s de sobreposição. A mesma janela do RViz também enviou uma meta bem-sucedida a cada robô. A subida precisou de recuperação de estados do Nav2 no notebook. O próximo marco é distribuir regiões, testar a reserva de passagem e simular a dupla verificação de um achado. [Registro com três robôs](simulacao.md#ensaio-registrado-com-três-robôs)

**Dia 4 concluído em 29/11/2026.** A imagem empacotada rodou a prova de coordenação de ponta a ponta no Gazebo. `robot2` aguardou a liberação da passagem e confirmou o achado simulado enquanto `robot3` mantinha a varredura. O ensaio concluiu em 216,9 s de tempo de parede após iniciar o coordenador. Na retomada, repita e grave a prova pelo [guia de coordenação](coordenacao.md).

## Onde paramos (atualizado em 30/11/2026, fim da tarde)

O marco da semana 1 **ainda não foi fechado**. Falta uma rodada completa da versão atual até o acoplamento, e depois gravá-la. Os detalhes estão na [missão completa](missao.md), com os [erros e pontos a melhorar](missao.md#erros-e-pontos-a-melhorar).

**Pronto e verificado no Gazebo**
- Prova de coordenação do dia 4 repetida do zero com o script consolidado ([coordenação](coordenacao.md)).
- Undock e dock dos três ao mesmo tempo.
- Rodada completa de 600 s (versão com linha reta): 4 de 4 objetos, os três acoplados aos 277 s.
- Versão atual, com distâncias pelo mapa e Qwen3.5-4B, num script único (`missao/rodada_sim.sh`): 3 de 4 objetos concluídos aos 116,5 s e verificação da caixa em andamento quando a rede do notebook caiu (E1). Rodada interrompida.

**Decidido**
- **LLM:** Qwen3.5-4B com raciocínio desligado, padrão do `scripts/llm.sh`. Acertou 10/10 pedidos, contra 8/10 do anterior, com 2,7 s e 1,6 GB.
- **Estratégia:** `gulosa` com distâncias pelo mapa. No avaliador empata com `proxima` e supera `particao`.

**Erros abertos, em ordem de prioridade** (detalhes em [missao.md](missao.md#erros-e-pontos-a-melhorar))
1. **E1.** A simulação depende do Wi-Fi: o Ignition perdeu as pontes quando a rede caiu. Corrigir com o Ignition no loopback.
2. **E2.** Simulação a 0,11–0,25× do tempo real, com GPU em uso e CPU saturada. Testar `gazebo_gui:=false` e `passo_fisica:=0.006`, já no launch.
3. **E3.** O coordenador gastava ~40% de um núcleo. Corrigido no código, falta confirmar no Gazebo.
4. **E4.** A ida do verificador demorou mais que o estimado. Medir na próxima rodada.

**Para debater**
- Ideias de busca: rota ordenada por robô (caixeiro-viajante), giro de 360° nos pontos de observação, prioridade pelo significado das áreas no laboratório.
- Papel da LLM: hoje interpreta o pedido e sugere áreas. O enunciado diz que ela decide busca, confirmação e retorno. Quanto dar a ela, sempre com validação e com o prazo garantido por regra.

**Ao retomar**
1. Seguir [Para retomar daqui](missao.md#para-retomar-daqui): E1 e E2 primeiro, depois a rodada completa e a gravação.
2. Em paralelo, no laboratório: [rede e docas da frota](rede-frota.md) e as docas medidas em `missao/config/lab.yaml`.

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
| Três robôs físicos vistos de um PC ao mesmo tempo | Ninguém do grupo fez. Roberto registrou que dois robôs no mesmo Wi-Fi disputam as rotas do PC para a sub-rede interna da Create 3, igual em todos. Os robôs estavam em redes Wi-Fi diferentes. Houve perda de 20–35% dos pacotes e Create 3 a 100% de CPU. [Vários robôs em Roberto](../../roberto/docs/tarefas/2026-11-25-varios-robos.md) | Ensaio de rede no laboratório já nesta semana, com decisão até 02/12. [Roteiro](rede-frota.md) |
| Percepção por descrição, sem fotos dos alvos | Nada implementado. A simulação roda com as câmeras desligadas para caber no notebook. | Testar com imagens da OAK-D real, gravadas em rosbag, e medir latência no PC. |
| Volta às docas em até 10 min, obrigatória | Nenhum acoplamento validado em Isac. O manual avisa que nem toda função multirrobô é suportada na simulação. | Medir undock, retorno e dock de cada robô no laboratório durante o ensaio de rede. |

A simulação fica como bancada de lógica do coordenador. Ela já acumula correções em pacotes oficiais, câmeras desligadas e subida intermitente. Evite novos contornos nela, a menos que bloqueiem um teste do coordenador. O `coordenar.py` atual encena uma história com papéis fixos. A próxima versão segue o contrato da análise geral: tarefa, evento e observação, regiões com alocação gulosa, estados de cada objeto e um watchdog de prazo que independe da LLM. A LLM é consultada por eventos e devolve JSON validado, com alternativa determinística se falhar.

**Perguntas para o coordenador da disciplina.** A rodada avaliada é no robô físico ou na simulação? Qual é a data formal? Qual é a tolerância de confirmação? Quais objetos podem aparecer?

## Trabalho até a entrega final

1. **Fechar a semana 1 (30/11).** Repetir a [prova de coordenação](coordenacao.md) com o script consolidado e gravar. Limitar a meio dia.
2. **Rede e docas da frota (30/11 a 02/12).** Seguir o [roteiro do laboratório](rede-frota.md). Se três robôs não forem vistos ao mesmo tempo, decidir com o coordenador a alternativa antes de investir nas outras frentes.
3. **Percepção (em paralelo).** Provar um alvo descrito por categoria, cor e atributo, publicar a posição no mapa e medir custo no PC. A Raspberry Pi fica para depois da primeira medição.
4. **Coordenador da missão (em paralelo, na simulação).** Rodada com até quatro alvos simulados, memória de regiões, estados dos objetos, prazo e retorno. Ligar a LLM ao coordenador e mostrar mapa, achados, decisões e tempo restante no RViz.
5. **Ensaio geral.** Gravar uma rodada completa, guardar logs de observações e decisões e reunir diagrama, instruções e relatório com resultados, falhas e intervenções.

São 9 dias úteis entre 30/11 e 10/12, dentro da estimativa anterior de 7 a 10 dias com as frentes em paralelo. Reavalie depois do ensaio de rede.

O roteiro e as checagens ROS estão no [guia da frota](simulacao.md). Se um robô falhar, anote o primeiro sinal que faltou entre spawn, `/clock`, laser, TF, pose, lifecycle e ação. Corrija esse ponto antes de ajustar parâmetros de navegação ou adicionar repetição automática.
