# Glossário

Termos que aparecem no diagrama, nos docs e no código. Ordem alfabética.

| Termo | Significa |
| --- | --- |
| **acoplar / desacoplar** | `Dock` e `Undock`: o robô encaixa na base de carga ou sai dela. São ações da Create 3 |
| **agente por robô** | Objeto lógico do `Ciclo` (`ciclo.py`) que cuida de um robô: escolhe o próximo ponto, confirma, volta, acopla. Não é processo próprio |
| **AMCL** | Localização probabilística do Nav2: estima a pose do robô no mapa com lidar e odometria. Um por robô |
| **aproximação** | Pose a ~0,6 m da doca, de frente para ela, de onde começa o `Dock` |
| **área** | Grupo de pontos de observação com nome (norte, sul... ou lugares reais no laboratório). A LLM planeja por áreas |
| **avistamento** | Observação de objeto do catálogo que **não** foi pedido; a posição é guardada |
| **catálogo** | Lista fechada de objetos que o sistema conhece (`catalogo` no YAML), com id, descrição e cor. A LLM só escolhe entre eles |
| **chegada falsa** | O Nav2 dá a meta por cumprida, mas o robô ainda está longe; o coordenador reenvia a meta |
| **confirmação cruzada** | Um objeto só conta como concluído se um robô o localiza e **outro** o confirma, a ≤ tolerância |
| **coordenador** | O nó `coordenador.py`: memória, validação das ações, execução, prazo, registro |
| **docas coladas** | Docas a menos de 1 m (laboratório: ~0,5 m). Desacoplam e acoplam **um por vez**, em fila |
| **ESTADO / MISSÃO** | As duas partes do que a LLM recebe. `MISSAO` (pedido, objetos, áreas) é fixa na rodada e vai no fim da mensagem de sistema, que fica no cache do prompt; `ESTADO` (tempo, robôs, objetos, plano sugerido, motivos) é a mensagem do usuário e muda a cada consulta |
| **esquema restrito** | O JSON de resposta da LLM é limitado pelo estado: só entram ações e alvos possíveis agora. A LLM não consegue gerar o que o esquema não permite |
| **foco** | `fraca` (padrão): o robô prefere a rota mas aproveita pontos próximos fora dela. `forte`: concentra-se na rota; só com motivo (pista, ordem) |
| **margem** | Folga de segundos somada ao custo de retorno antes de aceitar uma tarefa ou chamar o robô de volta |
| **Nav2** | A pilha de navegação do ROS 2: planeja e executa o caminho até uma meta (`navigate_to_pose`) |
| **orquestrador** | A LLM central, mais o planejador, vistos como uma peça (`orquestrador.py`) |
| **pelo caminho livre** | Distância calculada sobre o mapa, desviando de paredes; não em linha reta (`mapa.py`) |
| **pose de verificação** | Ponto com visada para o objeto, virado para ele, aonde o verificador vai |
| **planejador conjunto** | `planejar_rotas`: testa as combinações de áreas por robô, descarta as que não cabem no prazo e escolhe a que cobre mais pontos e, empatando, termina antes. É ferramenta da LLM, não da missão |
| **ponto de observação** | Posição alcançável onde o robô para e olha. Visitado = o robô passou a < 0,5 m |
| **pulso** | `/missao/estado` a 1 Hz. Se calar em duas checagens de 15 s (30 s), os vigias assumem |
| **regra de reserva** | Se a LLM não decide em 25 s, o código aplica o plano determinístico (mesmo critério do planejador) |
| **tolerância** | Distância máxima (0,5 m, provisória) entre a posição relatada e a confirmada |
| **TF** | Árvore de transformações entre frames (`camera → base → odom → map`); leva o ponto detectado ao mapa |
| **verificador** | O robô designado a confirmar um objeto localizado por outro |
| **vigia** | Processo por robô que o leva à doca se o coordenador calar ou o prazo encostar |
| **LLM central** | O servidor `llama.cpp` com Qwen3.5-4B Q4, local e gratuito; a mesma para os três robôs |
