# Pipeline do processo

Roteiro deste arquivo:
1. Pedido em português
2. Coordenador (nó ROS 2): `logica.py`, `ciclo.py` e `coordenador.py`
3. Como uma ordem direta é decidida
4. LLM orquestradora: papel, agentes por robô, "só diz ou executa?", exemplo com e sem resposta e resumo
5. Parte de visão e percepção: entrada, detector, do pixel ao mapa, registro, relação com o resto, exemplo e resumo
6. Namespaces: por que existem, o que fica dentro e fora, simulação e laboratório, exemplo e resumo

- Pedido em português → Coordenador → HTTP para a LLM orquestradora (local) → ações validadas pelo Coordenador → robôs (Nav2 / Create 3).
- A Percepção **não** vem depois da LLM: roda em paralelo, publica em `/missao/observacao` e o Coordenador a consome o tempo todo.

---

## 1. Pedido em português

## 2. Coordenador (nó ROS 2) missao/coordenador.py

- Dividido em 3 camadas:

### 2.1 logica.py

Não usa ROS. Guarda a memória e as regras puras (regras de decisão). Toma as decisões lógicas sem LLM. Guarda o estado da missão (fases do robô, tempo e prazo restante e estimado, escolha do próximo ponto com nível de preferência (foco forte e foco fraco.)) e fornece as contas (`cabe`, `precisa_voltar`, `escolher_verificador`...). Não executa ações do robô e não monta texto de resposta ao operador. Cria os eventos em memória (`registrar`) e o resumo (`resumo`) que vira `/missao/estado`; quem grava no `.jsonl` é o `ciclo.py`, e quem publica no tópico é o `coordenador.py`.

- **Exemplos de regras que moram lá**

    1. **Confirmação cruzada, em observar:**
        - Objeto fora do pedido, mas no catálogo: a observação vira avistado e a posição fica guardada.
        - Primeira observação: o objeto passa para localizado e o relato (robô, x, y, t) é guardado.
        - Nova observação do mesmo robô: é ignorada. Só outro robô confirma.
        - Observação de outro robô a mais de tolerancia (0,5 m) do relato: vira divergente.
        - Observação de outro robô dentro da tolerância: vira concluido.

    2. **Escolha do verificador, em escolher_verificador e candidatos_confirmacao:**
        - O verificador é qualquer robô menos o que relatou.
        - Robôs que já falharam nesse objeto ficam de fora, desde que haja outro disponível.
        - O candidato precisa estar em livre, buscando ou aguardando.
        - Entre os candidatos, ganha o de menor tempo estimado até a pose de verificação.

    3. **Escolha do próximo ponto de busca, em proxima_busca. O custo de um ponto é o tempo estimado pelo caminho livre, com dois ajustes:**
        - uma penalidade se o ponto fica a menos de 2 × alcance do destino de outro robô, para reduzir cobertura repetida;
        - um desconto se a área está na lista de prioridade da LLM: o custo é multiplicado por 0,5 para a primeira área, 0,6 para a segunda, e assim por diante.

- **Como o logica.py age junto com a LLM**: 
    - A decisão é dividida em níveis. A LLM decide o que cada robô faz em termos de área e tarefa: que sequência de áreas percorrer, quem confirma qual objeto, quem volta ou para, e o que responder ao operador. **O logica.py decide os detalhes dentro dessa escolha** (qual ponto exato, se a confirmação vale) e define o que é permitido. **Ele também decide sozinho quando a LLM não responde.**

- **Quem decide o quê:**

┌──────────────────────────────────┬──────────────────────────────────────────────────┬────────────────────────────┐
│ Decisão                          │ Quem decide                                      │ Onde                       │
├──────────────────────────────────┼──────────────────────────────────────────────────┼────────────────────────────┤
│ Quais objetos buscar             │ LLM; regra de palavras se ela falhar             │ llm.interpretar_pedido     │
├──────────────────────────────────┼──────────────────────────────────────────────────┼────────────────────────────┤
│ Rota de áreas de cada robô       │ LLM; planejador se ela demorar 25 s              │ orquestrador.py            │
├──────────────────────────────────┼──────────────────────────────────────────────────┼────────────────────────────┤
│ Quem confirma um objeto          │ LLM; escolher_verificador se ela demorar 25 s    │ orquestrador.py, logica.py │
├──────────────────────────────────┼──────────────────────────────────────────────────┼────────────────────────────┤
│ Se a confirmação vale            │ logica.py, sempre (outro robô, até 0,5 m)        │ logica.observar            │
├──────────────────────────────────┼──────────────────────────────────────────────────┼────────────────────────────┤
│ Mandar meta ao robô              │ Nunca a LLM: ciclo.py chama o executor ROS       │ ciclo._executar            │
└──────────────────────────────────┴──────────────────────────────────────────────────┴────────────────────────────┘

### 2.2 Ciclo.py

Transforma as regras e decisões em ações. Aqui vivem os "agentes por robô" do diagrama: não são processos, são uma máquina de fases por robô dentro do mesmo processo do coordenador.

- Decide a **Máquina de fases do robô**: Sair da doca, buscar, confirmar, voltar e acoplar. Entradas: observacao (o que a percepção viu) e comando (frases do operador), com as ordens diretas (_ordem, _ordem_doca, _ordem_parar, _aceitar_ordem) e as perguntas de estado.

- **LLM:** _consultar abre uma thread para consultar o orquestrador, e _aplicar_orquestrador valida e executa as ações que ela devolve. A regra de reserva (_reserva) entra se a LLM demora mais de 25 s.

- **Prazo e filas:** chama de volta quem precisa voltar e organiza as filas de saída e de acoplamento das docas coladas.

- **Execução:** manda navegar, desacoplar e acoplar aos Executor do coordenador.py, e recolhe os resultados.

- **Registro e fim:** grava os eventos no .jsonl e fecha a rodada em finalizar, com o evento fim.

- **criar_missao:** monta a Missao com as distâncias pelo mapa. O avaliador rápido reaproveita essa função.

Basicamente, o logica.py guarda o estado e faz as contas, e o ciclo.py usa esse estado para decidir o que fazer. O ritmo de 0,2 s (5 Hz) vem do laço do coordenador.py, que chama `ciclo.passo()`.


logica.py: estado da missão + regras de decisão; o ciclo.py chama seus métodos.

ciclo.py: decide o que fazer e quando consultar a LLM (via orquestrador.py → llm.py, por HTTP); valida a resposta e manda executar.

coordenador.py: único nó ROS; executa as ações (Undock, NavigateToPose, Dock), recebe os tópicos, publica estado e respostas, fornece relógio e ritmo de 5 Hz.

### 2.3 Coordenador.py

Entrega as mensagens do ROS e executa o que o ciclo manda. Faz a tradução de saída e a tradução de entrada, ligando os tópicos do ROS ao **Ciclo.py**.

**Resumo em uma frase:** O Ciclo é o cérebro com os "braços" injetados, e o coordenador.py fornece esses braços, as entradas do ROS, o relógio e o ritmo.

---

## 3. Como uma ordem direta é decidida

Exemplo: o operador digita "robot2, volte para a doca". O `falar.sh` publica o texto em `/missao/comando`, e o callback do `coordenador.py` chama `Ciclo.comando(texto)`. Como o executor do ROS tem uma thread só, a ordem é interpretada e executada **dentro desse callback**, sem esperar o próximo passo de 5 Hz e sem concorrer com ele.

### 3.1 Reconhecer a frase (`ordem.py`, sem LLM)

O texto é normalizado (minúsculas, sem acento) e comparado com padrões fixos:
- Robôs: `robot` + número, só se existir na missão.
- Doca: a palavra "doca" mais um verbo de ir ou voltar. Sem robô citado, só vale no plural ("voltem", "todos"); senão a frase é ambígua e vira `None`.
- Parar: verbo de parar sem verbo de ir, com a mesma regra do plural.
- Ir: verbo de ir mais um destino, que é `x y` ou o nome de um lugar cadastrado no YAML (vale o nome mais longo; empate = destino indefinido). Sem robô citado, a frase precisa dizer quantos ("dois robôs", "todos").
- Cancelar: frases fixas, como "cancele a ordem" ou "retome a missão".
- Pergunta de estado: palavras como "onde", "falta", "quanto tempo", com "?" ou no início da frase.

Isso é código simples porque uma ordem de movimento não pode esperar de 3 a 30 s pela LLM nem depender de um modelo de 4B acertar. O custo: só frases nesses padrões são reconhecidas. O resto segue para a LLM como comando livre.

### 3.2 Executar (`ciclo._ordem`)

Antes de tudo, se a missão não começou, a resposta é "dê primeiro o pedido de busca". Depois, cada tipo olha a **fase** de cada robô:

- **Doca (`_ordem_doca`):** se o robô já está voltando ou acoplado, só informa; se está em falha, recusa; senão, solta o que fazia (`_largar_para_ordem`) e manda voltar. A busca em curso libera o ponto; a confirmação em curso volta a `localizado` **sem penalizar o robô**, porque a interrupção não foi erro dele. O robô entra em `doca_por_operador`, e a resposta já traz o tempo estimado de volta.
- **Parar (`_ordem_parar`):** cancela a ação e põe o robô em `parado`; recusa se ele está saindo, voltando ou acoplando.
- **Ir (`_aceitar_ordem`):** recusa se a fase não aceita ordem ou se `Missao.cabe()` diz que ida, volta e acoplamento não cabem no prazo. Se aceita, guarda a rota atual em `suspenso`, manda navegar, entra em `em_ordem` e define um limite (2× a estimativa de ida + 30 s). Ao chegar, expirar ou cancelar, `_retomar` devolve a rota guardada. Por quantidade, `escolher_robos` pega os de menor custo de ida; quem confirma ou já cumpre ordem não é tirado do que faz.
- **Pergunta de estado:** `estado_texto` monta a resposta com posição, fase, rota e tempos reais. É texto do código, não da LLM, que poderia errar uma leitura. Numa frase mista ("onde está? vá para a doca"), responde com o estado de antes e depois executa.

### 3.3 Por que avisar a LLM

Cumprir a ordem resolve só o robô que a recebeu. O plano da LLM contava com os três; se o robot2 foi embora, a área dele ficou sem dono. Replanejar é trabalho da LLM com o planejador, então ela precisa saber o que mudou (e não tentar mandar o robô de volta à busca). O aviso é feito no próprio `Ciclo.comando`, logo após executar, se a missão já começou:

- `avisar` só acrescenta o texto à lista `motivos` (e só na estratégia `llm`/`plano`); não chama a LLM.
- A consulta acontece depois, numa thread (`_consultar`). Os motivos vão no fim do bloco `ESTADO`, com o prefixo "já executado por ordem do operador:". O prompt diz à LLM que isso significa "o código já cumpriu; só replaneje os outros".
- O aviso é só informativo. **Quem impede a LLM de desfazer a ordem é o validador** (`orquestrador.validar`): recusa ação sobre robô em `em_ordem` ou em `doca_por_operador`. E se o motivo da consulta for só uma pergunta, as ações devolvidas são descartadas (`acoes_ignoradas`).

**Divisão de trabalho:** o que precisa ser rápido e previsível (cumprir ordem, responder estado) é código determinístico; o que exige visão de conjunto (redistribuir áreas) é da LLM; e o validador dá ao código a última palavra.

---

## 4. LLM orquestradora

### 4.1 O papel da LLM orquestradora

Ela decide a alto nível, a cada consulta, e o código decide o resto. **Quando é consultada, recebe o prompt de sistema, o bloco MISSAO (pedido, objetos, descrições das áreas) e o bloco ESTADO (tempo restante, cada robô com fase, posição e rota, os objetos com quem pode confirmá-los, o plano sugerido pelo planejador e os motivos da consulta). Devolve ações em JSON: aprovar o plano, dar uma rota de áreas a um robô, mandar a uma área, designar um verificador, mandar voltar ou parar, e uma resposta curta ao operador.**

**O ponto central do desenho é que ela é uma escolha restrita.** O esquema JSON da resposta é gerado do estado atual, então ela só enxerga as ações possíveis agora: só aparecem como alvo os objetos confirmáveis, só áreas com pontos por visitar, e voltar e parar só entram se há ordem do operador, todos os objetos concluídos ou prazo apertado. Mesmo assim, cada ação passa por validar, que barra o que não cabe no prazo, a confirmação pelo próprio robô que localizou e qualquer ação sobre robô em ordem do operador. Na prática, a ação mais frequente dela é seguir_plano, ou seja, aprovar o que o planejador calculou, e ela só se afasta disso com um motivo semântico. O prompt diz exatamente isso.

Ela também tem uma função que não é decisão: ser a ponte com o operador. Interpreta o pedido inicial do operador, aceita comandos livres e redistribui o trabalho dos outros robôs quando uma ordem direta tirou um deles.

Por último, a consulta é assíncrona e nunca bloqueia nada. Roda numa thread, e se demora mais de 25 s a regra de reserva age no lugar dela. Isso é o que torna correto o desenho em que a LLM é opcional para a validade e útil para a qualidade.

### 4.2 Os agentes em cada robô: todos são o ciclo.py?

Sim, são todos o ciclo.py com a logica.py, e não há subagentes, nem LLM por robô. O "agente por robô" é uma máquina de fases: cada robô tem um registro EstadoRobo com fase, pose, área, fila de áreas e tarefa atual, e o mesmo código do Ciclo o conduz de uma fase a outra a cada 0,2 s. A escolha do próximo ponto é a função proxima_na_area da logica.py, que mede custo de ida, penalidade de sair da rota e afastamento dos outros robôs. Os três robôs usam o mesmo código; o que muda é o estado de cada um.

- O "agente por robô" é, então, a combinação de um registro de estado, um executor de ações e um único código de decisão que conduz os três. Só o **vigia** é um processo por robô, e só age se o coordenador cair. 

- O vigia (missao/vigia.py) é um nó ROS 2 separado, um por robô (vigia_robot1, vigia_robot2, vigia_robot3). Ele existe para uma coisa só: levar o robô de volta à doca e acoplá-lo se o coordenador parar de funcionar. Enquanto o coordenador está vivo, o vigia só observa e não interfere em nada. **Por que existe:** O coordenador é um ponto único de falha. Todas as decisões e todas as metas de navegação saem dele. Se ele travar, for morto ou o PC cair, os robôs ficam parados onde estiverem. O enunciado exige os três acoplados no fim para a rodada ser válida. O vigia cobre esse caso sem depender do coordenador nem da LLM.

### 4.3 Ela só diz, ou executa?

Só diz. A LLM devolve um JSON com uma lista de ações e um texto, e nada mais: não tem acesso a ROS, a Nav2 nem a robô algum. Quem converte o JSON em movimento é o `ciclo.py`, que passa cada ação por `validar` e, se aprovada, a executa em `_executar`. Em alguns casos ela nem escreve os detalhes: quando responde `seguir_plano`, o código troca essa ação pelas rotas e confirmações que o planejador já calculou e as valida do mesmo jeito. Ela também não recebe confirmação de que algo foi feito; só vê o resultado na próxima consulta, pelo `ESTADO` atualizado.

### 4.4 Exemplo: "Encontre a mochila azul e o cone laranja", com e sem resposta da LLM

("Sem LLM" aqui = a consulta dá timeout, não que a LLM esteja desligada.)

**Antes da missão.** O `main()` chama `llm.interpretar_pedido`, que devolve ids do catálogo, como `["mochila", "cone"]`. O resultado vai direto para `criar_missao`, sem passar pelo `Ciclo`. Se o servidor não responde, `alvos_por_palavras` casa palavras do pedido com o catálogo, e o log registra `regra` como origem.

**t=0, consulta "início da missão".** A LLM recebe `MISSAO` e `ESTADO` (inclusive o `plano_sugerido` com as rotas dos três robôs).
- **Com resposta:** devolve normalmente `{"acoes": [{"tipo": "seguir_plano", "robo": "todos", ...}], "resposta": ""}`. O `Ciclo` troca isso pelas rotas do planejador, valida cada uma (a área tem pontos por visitar? ida e volta cabem no prazo?) e executa em `_seguir_rota`. O campo `resposta` vem vazio, porque sem comando do operador ninguém o lê.
- **Sem resposta:** os robôs que já saíram da doca não esperam. A escolha do próximo ponto é local (`proxima_na_area`), então eles seguem buscando.

**t=95 s, o robot1 vê a mochila.** A percepção publica, `Missao.observar` põe o objeto em `localizado`, e o motivo "mochila localizado por robot1" entra na fila de consultas. O `ESTADO` passa a trazer `pode_confirmar: ["robot2", "robot3"]`, do mais próximo ao mais distante.
- **Com resposta:** a LLM devolve `seguir_plano` (o código expande em `confirmar(robot2, mochila)`) ou `confirmar` direto, escolhendo outro robô da lista. O `Ciclo` valida e chama `_designar_confirmacao`, que calcula o ponto de verificação e manda o robot2 navegar.
- **Sem resposta:** a consulta roda numa thread com timeout de 60 s. Passados 25 s com a mochila `localizada` e sem verificador, a **regra de reserva** (`_reserva`) chama `escolher_verificador`: o robô elegível de menor tempo de ida cuja viagem ainda caiba no prazo. Resultado igual ao da LLM, só com critério fixo e sem julgamento. O log registra `regra_reserva`. A mesma regra cobre o robô que terminou a rota e ficou `aguardando` por mais de 25 s: aplica a primeira rota do planejador que couber, ou manda voltar se nenhuma couber.

**Quando o timeout enfim estoura:** o log ganha `llm_indisponivel`, os motivos voltam para a fila e uma nova tentativa abre no passo seguinte (na rodada de 02/12 houve dois timeouts seguidos de 60 s).

**Limite a conhecer.** Enquanto há uma consulta pendente, nenhuma outra é aberta, então uma consulta travada deixa os motivos novos esperando. A reserva cobre confirmações e robôs sem área, mas **não** o que só a LLM faria: reagir a uma pista no pedido ou a uma frase livre do operador. Isso apenas espera.

### 4.5 Resumo: quem recebe o quê

- **Pedido inicial:** `main()` ↔ LLM; volta como lista de ids para `criar_missao`, sem passar pelo `Ciclo`.
- **Ações:** LLM → `Ciclo` (valida e converte) → `Executor` → ações do Nav2 e da Create 3.
- **Texto `resposta`:** LLM → `Ciclo.responder` → `Ros.responder` → `/missao/resposta`, só quando a consulta teve um comando do operador como motivo.
- **Resultado das ações:** nunca volta à LLM diretamente; ela só o enxerga no `ESTADO` da próxima consulta.
- **Sem resposta (timeout):** a regra de reserva e o prazo mantêm a rodada válida; só se perde o raciocínio semântico e a conversa com o operador.

---

## 5. Parte de visão e percepção

- A percepção é um nó ROS 2 separado do coordenador, o percepcao_camera.py. Um único processo atende os três robôs. Ele roda no PC, não nos robôs. Isso é deliberado: o Raspberry Pi 4 do TurtleBot não aguenta um detector de vocabulário aberto, e o PC já hospeda o Gazebo, o Nav2 e a LLM.

- O nó faz uma coisa só: transformar imagens em mensagens {robo, objeto, x, y, confianca} no tópico /missao/observacao, com a posição já no referencial do mapa. Essa mensagem vai para o coordenador.py

### 5.1 O que entra: duas imagens e um transform por robô

- Para cada robô, o nó assina três coisas no namespace dele. A primeira é a imagem RGB da OAK-D, a segunda é a imagem de profundidade alinhada, em metros, e a terceira é o camera_info, de onde sai a matriz intrínseca da câmera, com distância focal e centro óptico.

### 5.2 O detector: da imagem a "tem uma mochila aqui"

- O detector é plugável. A interface é só detectar(imagem, alvos), que devolve uma lista de detecções, cada uma com id do catálogo, caixa em pixels, confiança e, em alguns modos, uma máscara do objeto. O YAML escolhe qual usar. Existem três modos úteis.

- O modo hsv é o mais simples. Ele lê a cor dita na descrição do catálogo ("mochila azul", "cone laranja"), converte a imagem para o espaço HSV e procura regiões conectadas dentro da faixa daquela cor. Depois filtra por área mínima e máxima, por proporção altura/largura típica de um objeto e descarta o que toca a borda da imagem, porque uma ponta cortada de um objeto grande foi aceita como outro objeto em uma rodada anterior, com posição errada em 1,2 m. As faixas HSV foram calibradas em quadros reais do Gazebo, porque a renderização escurece as cores e desloca o matiz. Serve para cilindros e caixas de cor lisa, e não para objetos reais.

- O modo yoloe usa um modelo de vocabulário aberto, o YOLOE da Ultralytics. Em vez de uma lista fixa de classes, ele recebe um texto por objeto ("backpack", "traffic cone", "fire extinguisher"), configurado no YAML em percepcao.yoloe.classes, e devolve caixa, confiança e uma máscara de segmentação por instância. O problema dele é que reconhece a classe, mas não a cor: uma mochila azul e uma vermelha são "backpack" do mesmo jeito.

- O modo yoloe_hsv é o padrão da missão e resolve isso juntando os dois. O YOLOE diz a classe e a máscara. Depois, o código calcula que fração dos pixels dentro daquela máscara está na faixa HSV da cor do catálogo. Se a fração for menor que 0,3, a detecção é descartada, e é isso que faz a mochila azul distratora não passar por uma mochila vermelha pedida. Se passa, a confiança final é a do YOLOE multiplicada por min(1, fração/0,6), de modo que um objeto só parcialmente da cor certa vale menos. Quando a mesma máscara serviria a mais de um objeto do catálogo, ela vai para o que tem a maior fração de cor. Detecções que tocam as laterais da imagem também são descartadas, porque estão cortadas e a posição calculada a partir delas seria enganosa.

- Um detalhe que muitos não percebem: a chamada é detector.detectar(imagem) sem passar os alvos. O detector procura o catálogo inteiro, não só o que foi pedido. É assim que o sistema gera "avistamentos" de objetos fora do pedido, que o coordenador guarda para um pedido futuro.

### 5.3 Do pixel ao ponto no mapa

Aqui está a geometria que torna a observação útil ao coordenador. Para cada detecção, o nó precisa de três coisas, que são o pixel, a profundidade e a posição da câmera no mapa. Essas coisas são observadas no robô.

-  Em seguida, o TF do robô, consultado no instante do carimbo da imagem, e não no instante atual, leva esse ponto do frame da câmera para o frame map. Usar o instante da imagem importa, porque o robô se move entre a captura e o processamento. Só x e y do ponto em map interessam; a altura é descartada, já que a missão trabalha num plano.

### 5.4 Registro e supervisão

- Toda detecção, publicada ou não, vai para logs/percepcao-*.jsonl, com caixa, confiança, fração de cor, profundidade, posição, tempo de inferência e o motivo do descarte.

### 5.5 Como se relaciona com o resto

- O ponto de chegada é Ros.observacao no coordenador, que lê só robo, objeto, x e y (a confiança fica no registro, mas o coordenador não a usa) e chama Ciclo.observacao. Se a missão ainda não começou ou já acabou, a observação é ignorada. Senão, vai para Missao.observar, que aplica as regras de estado. O primeiro relato de um objeto pedido muda o estado para localizado e guarda a posição e o robô que a viu. O relato seguinte, de outro robô e a menos de 0,5 m do primeiro, conclui o objeto. Se estiver a mais que isso, o evento é divergente. O mesmo robô vendo de novo é ignorado. Um objeto do catálogo que não foi pedido vira avistamento.

- Um detalhe sutil e importante: quem conclui não precisa ser o verificador designado. Qualquer robô diferente do que relatou, que passe pelo objeto e o veja dentro da tolerância, completa a confirmação.

- A percepção também afeta a LLM, mas só indiretamente. Quando um objeto vira localizado ou concluído, o Ciclo acrescenta um motivo à fila de consultas, e a LLM é consultada com o estado atualizado. A LLM nunca vê imagem nem detecção.

- Também há uma relação no sentido contrário. Quando o verificador chega ao ponto de verificação e espera 10 s sem observação, o coordenador devolve o objeto a localizado e marca o robô como "falhou" para esse objeto. Se dois robôs diferentes não o veem no ponto relatado, o objeto é retratado como possível falso positivo. Ou seja, o resultado de "não ver" também é informação para a coordenação.

### 5.6 Exemplo

- Suponha a missão "Encontre a mochila vermelha e o cone laranja", com o yoloe_hsv. O robot2 percorre a área noroeste e, em t=140 s, aproxima-se de uma mochila vermelha que está a cerca de 1,6 m dele. Ao lado há uma mochila azul, o distrator. Os números abaixo são ilustrativos.

- A câmera do robot2 gera um quadro de 320×240. A profundidade chega junto, e o sincronizador os une. O quadro passa pelo limite de três por segundo e vai ao YOLOE, que encontra duas instâncias de "backpack", ambas com confiança em torno de 0,6 e com máscaras separadas. Para a primeira, o código calcula a fração de pixels da máscara na faixa HSV do vermelho: 0,85. Passa de 0,3, a confiança vira 0,6 × min(1, 0,85/0,6) = 0,6, e a detecção é aceita como "mochila". Para a segunda, a fração de vermelho é 0,02, muito abaixo de 0,3, e ela é descartada. O distrator não gera observação.

- A detecção aceita tem o centroide da máscara em (200, 130) e a mediana da profundidade nela é 1,6 m. Com os parâmetros da câmera, o código calcula o ponto no frame óptico: cerca de 0,2 m à direita do eixo da câmera e 1,6 m à frente. O TF do robot2, no instante do carimbo da imagem, diz onde a câmera está no mapa, e o ponto é transformado para algo como (−5,4; 8,1). A profundidade, 1,6 m, está abaixo de 2 m, e a confiança, 0,6, acima de 0,35. Todas as portas passaram, e o nó publica {"robo": "robot2", "objeto": "mochila", "x": -5.4, "y": 8.1, "confianca": 0.6}. A linha completa, com todos os campos, vai ao registro.

- No coordenador, Missao.observar vê que a mochila está nao_encontrada, muda para localizado e guarda o relato do robot2. O log ganha o evento localizado, e o motivo "mochila localizado por robot2" entra na fila de consultas. A LLM é consultada, e o ESTADO mostra pode_confirmar: ["robot3", "robot1"]. Ela aprova o plano, e o código designa o robot3 como verificador. O robot3 navega até um ponto com visada para (−5,4; 8,1).

- Quando o robot3 chega, a câmera dele, com outro erro de localização, vê a mochila e calcula (−5,2; 8,2). A distância até o primeiro relato é cerca de 0,22 m, abaixo de 0,5 m, e Missao.observar conclui o objeto. O robot3 é liberado, e o robot1, que passava por ali, não precisa mais. Se, em vez disso, o robot3 tivesse calculado (−4,2; 8,6), a distância de 1,2 m geraria o evento divergente, e a confirmação continuaria pendente.

### 5.7 Resumo

- O que é: um nó único no PC que lê RGB, profundidade e TF dos três robôs, detecta objetos do catálogo e publica {robo, objeto, x, y, confianca} em /missao/observacao.

- Detector: plugável. hsv usa só a cor; yoloe usa só a classe; yoloe_hsv (o padrão) usa a classe do YOLOE e confere a cor por HSV dentro da máscara.

- Geometria: centroide da máscara, mediana da profundidade, modelo pinhole e TF do instante da imagem, levando o ponto ao frame map.

- Filtros, todos registrados: sem TF, sem profundidade, além de 2 m, confiança abaixo de 0,35, objeto cortado na lateral.

- Contrato com o resto: o coordenador só lê robo, objeto, x, y. A percepção por câmera e a simulada são intercambiáveis.

- Efeito no sistema: 1ª observação gera localizado; a 2ª, de outro robô e a menos de 0,5 m, gera concluido; mais longe, divergente. Esses eventos viram motivos de consulta à LLM, que nunca vê imagem.

- Por que 2 m e dois robôs: o alcance força a busca a ser distribuída, e a confirmação cruzada faz duas observações com erros independentes concordarem.

---

## 6. Namespaces

### 6.1 Por que existem

Um namespace do ROS 2 é um prefixo colocado em todos os nomes de um robô: tópicos, serviços, ações e nós. O TurtleBot 4 publica sempre os mesmos nomes (`/scan`, `/odom`, `/dock_status`, `navigate_to_pose`...), porque foi pensado para um robô só. Com três robôs no mesmo domínio DDS, todos publicariam em `/scan` e `/odom` ao mesmo tempo, e ninguém saberia de quem é cada mensagem. O namespace resolve isso empurrando cada robô para o seu próprio espaço de nomes: `/robot1/scan`, `/robot2/scan`, `/robot3/scan`.

### 6.2 O que fica dentro do namespace de cada robô

Tudo o que é físico ou de navegação de um robô fica no namespace dele:
- os três servidores de ação que o coordenador usa: `/robotN/navigate_to_pose`, `/robotN/undock`, `/robotN/dock`;
- `/robotN/amcl_pose`, `/robotN/dock_status` e o serviço `/robotN/set_initial_pose` (usado pelo `preparar.sh`);
- os sensores (`scan`, `odom`) e a câmera (no `maze.yaml`: `oakd/rgb/preview/image_raw`, `.../depth` e `.../camera_info`);
- o AMCL e o Nav2 de cada robô. É por isso que um comando de navegação para o robot2 não move o robot1.

No código, os nomes são montados por concatenação: o `Executor` constrói `f'/{nome}/navigate_to_pose'` (e os de `undock` e `dock`), a classe `Ros` assina `f'/{r}/amcl_pose'` para cada robô da missão, e a percepção assina `f'/{robo}/{topicos["rgb"]}'`. Os tópicos da câmera ficam no YAML **sem** o prefixo (`oakd/rgb/preview/image_raw`) para o código acrescentar o namespace, e também porque esses nomes variam entre o TurtleBot 4 e o TurtleBot 4 Lite, então precisam ser configuráveis.

### 6.3 O que fica fora: `/missao`

`/missao` **não é um tópico**. É um prefixo, uma convenção de nomes que agrupa os tópicos que pertencem à missão e não a um robô. Os tópicos de verdade são os que vêm depois dele:
- `/missao/comando` (o operador fala);
- `/missao/resposta` (o coordenador responde);
- `/missao/observacao` (a percepção informa o que viu);
- `/missao/estado` (resumo a 1 Hz, também usado como pulso pelos vigias);
- `/missao/marcadores` (o que o RViz desenha);
- `/missao/deteccoes` (todas as detecções, para depuração).

A regra é: o que é de cada robô fica no namespace dele, e o que é da missão fica em `/missao`. Há um caso híbrido, `/missao/robotN/deteccoes_imagem`: a imagem anotada de cada robô é publicada pela percepção, que é da missão, mas separada por robô.

Como `/missao/observacao` é um tópico único para os três robôs, a identidade de quem observou **viaja dentro da mensagem**, no campo `robo`, e não no nome do tópico. Quando a percepção processa o quadro do robot2, ela publica `{"robo": "robot2", ...}` no tópico global, e o coordenador usa esse campo para decidir quem relatou o objeto e, mais tarde, quem pode confirmá-lo.

Um detalhe que explica por que o desenho funciona: a mesma string `robot1`, `robot2`, `robot3` cumpre vários papéis ao mesmo tempo. É o namespace do ROS, o campo `nome` na seção `robos:` do YAML da missão, a chave do dicionário `Missao.robos` e do dicionário de `Executor`, o campo `robo` das observações e dos eventos do log, e o argumento que o vigia recebe quando sobe. O sistema depende de todos esses nomes serem idênticos; não existe tabela de tradução entre eles.

### 6.4 Como entra na simulação e no laboratório

**Simulação.** O `sim.launch.py` sobe um spawn por robô, passando `namespace:=robot1`, `robot2` e `robot3`, e o próprio Gazebo usa esse valor nos nomes dos modelos. Os spawns são feitos em sequência, esperando o robô anterior ficar pronto, porque o controlador de rodas da Create 3 precisa do namespace disponível quando inicia. As docas também seguem o índice: `x1, y1, yaw1` vão para o `robot1`, e assim por diante, lidas do YAML pelo `subir.sh`.

**Laboratório.** O namespace de cada robô físico é configurado no próprio robô, na ferramenta `turtlebot4-setup` (variável `ROBOT_NAMESPACE`), junto com o domínio ROS, o Discovery Server e o RMW. O documento de rede pede para anotar o namespace de cada um antes de qualquer coisa. O ponto crítico é que o YAML `lab.yaml` precisa usar **exatamente** esses nomes: se o YAML diz `robot1` e o robô real foi configurado como `tb4_1`, o coordenador espera 15 segundos pelos servidores de ação e termina com o erro "Ações de robot1 indisponíveis".

**O namespace não isola nada na rede.** Os três robôs e o PC compartilham o mesmo domínio DDS, e o namespace é só convenção de nomes. Quem faz os robôs se enxergarem no Wi-Fi é o Discovery Server, e é por isso que o documento da rede se preocupa com os IPs e os IDs dos servidores.

### 6.5 Exemplo

Suponha que o `Ciclo` decida mandar o robot2 para um ponto de busca enquanto o robot1 está acoplando.
- O `Ciclo` chama `self.exec['robot2'].navegar(x, y, yaw)`. O `Executor` do robot2 envia a meta para `/robot2/navigate_to_pose/_action/send_goal`, e só o Nav2 do robot2 a recebe.
- No mesmo instante, o `Executor` do robot1 está falando com `/robot1/dock`. As duas conversas não se tocam.
- Quando o robot2 chega e vê um objeto, a percepção lê `/robot2/oakd/rgb/preview/image_raw` e a profundidade correspondente, calcula a posição no mapa e publica em `/missao/observacao` o JSON `{"robo": "robot2", "objeto": "mochila", "x": ..., "y": ...}`.
- Esse tópico é global, e o coordenador sabe quem foi pelo campo `robo`.
- Se o robot3 for designado para confirmar, ele receberá uma meta em `/robot3/navigate_to_pose`, e a observação dele voltará pelo mesmo tópico global, com `"robo": "robot3"`.

### 6.6 Resumo

- O namespace é o nome de cada robô: `robot1`, `robot2`, `robot3`. A mesma string é namespace do ROS, `nome` no YAML, chave dos dicionários, campo `robo` das mensagens e argumento do vigia.
- Dentro do namespace ficam navegação, doca, AMCL, sensores e câmera de cada robô. Fora, sob o prefixo `/missao` (que não é um tópico, e sim um agrupamento), ficam os tópicos da missão, compartilhados.
- A identidade de quem observou viaja no campo `robo` da mensagem, não no nome do tópico.
- Na simulação, o launch passa `namespace:=robotN` a cada spawn. No laboratório, o namespace vem da configuração de cada robô, e o YAML precisa coincidir exatamente com ele, senão o coordenador falha na partida por falta de servidores de ação.
- O namespace separa nomes, não rede: quem conecta os robôs ao PC é o Discovery Server.
