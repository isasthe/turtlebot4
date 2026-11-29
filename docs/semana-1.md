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

**Dia 4 em andamento.** O [coordenador do ensaio](../sim/coordenar.py) distribui três rotas conhecidas sobre o `maze`. Reserva a passagem até o primeiro robô alcançar a área de recuo e encaminha o segundo depois do relato. A confirmação vem de uma segunda mensagem em `/ensaio/observacao`, enviada após a chegada, com a mesma descrição e posição a até 0,4 m do relato inicial. O terceiro robô mantém a rota até concluir o trecho em andamento após a confirmação. A prova visual no Gazebo e no RViz fica pendente.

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

O roteiro e as checagens ROS estão no [guia da frota](simulacao.md). Se um robô falhar, anote o primeiro sinal que faltou entre spawn, `/clock`, laser, TF, pose, lifecycle e ação. Corrija esse ponto antes de ajustar parâmetros de navegação ou adicionar repetição automática.
