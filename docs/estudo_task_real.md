# Pipeline do processo no mundo real (TurtleBot 4 físicos)

Versão para os TurtleBots 4 físicos do [estudo_equipe_t7_humano.md](estudo_equipe_t7_humano.md), que descreve o mesmo sistema na simulação. Estado em 09/12/2026. As seções seguem a mesma ordem de lá. Onde o comportamento não mudou, a seção abre com a remissão e mesmo assim explica o assunto por inteiro. A seção que mais muda é a 5 (visão).

Marcas de origem, no fim de cada fato específico:
- [medido dd/12]: visto no robô ou no laboratório, naquela data.
- [código]: existe e foi lido, mas nunca rodou no robô real.
- [pendente Xn]: tarefa ainda aberta em [entrega-final-pendencias.md](entregas/entrega-final-pendencias.md), com o id dela.
- O que não está em nenhum arquivo fica escrito como "não medido".

Roteiro deste arquivo:
1. Pedido em português
2. Coordenador (nó ROS 2): `logica.py`, `ciclo.py` e `coordenador.py`
3. Como uma ordem direta é decidida
4. LLM orquestradora: papel, agentes por robô e vigia, "só diz ou executa?", exemplo e resumo
5. Parte de visão e percepção: entrada, detector, do pixel ao mapa, registro, relação com o resto, exemplo e resumo
6. Namespaces, rede e IPs
7. Do modelo treinado ao robô
8. O que o robô real ainda não provou, por requisito do enunciado
9. Uma rodada real, passo a passo
10. Glossário de siglas
11. Estrutura de pastas do projeto

Resumo do desenho, que não muda: o pedido em português chega ao Coordenador, que consulta a LLM orquestradora por HTTP, valida as ações dela e manda os robôs agirem. A percepção não vem depois da LLM: roda em paralelo e publica em `/missao/observacao`. O que muda no real é onde cada peça roda e o que atravessa o Wi-Fi.

Onde cada peça roda, na simulação e no real:
- Coordenador, `logica`, `ciclo` e `orquestrador`: na simulação, no container `isac-sim` do notebook. No real, no container `isac-lab` do PC do laboratório, aberto por `./scripts/lab.sh robot1 robot2 robot3`, sem `use_sim_time` [código].
- LLM (Qwen3.5-4B no `llama.cpp`): no PC do laboratório, que tem GPU Intel Arc integrada e nenhuma NVIDIA. Medida em 10/12: ~5 s por decisão (mediana), depois dos ajustes de latência [medido 10/12, E4 e E5].
- Percepção: na simulação, um nó no PC atende os três robôs. No real, há um nó por robô, na Raspberry Pi do próprio robô (`visao/no_camera.py`), mais o detector YOLO dentro da câmera OAK-D.
- Nav2 e AMCL: na simulação, no PC. No real, a decisão de onde rodam está aberta: em 25/11 o Nav2 dentro do robô sobrecarregou a Raspberry (carga 12 em 4 núcleos) e em 26/11 o Nav2 no PC saturou o Wi-Fi (1 a 3,6 MB/s, até 58% de perda) [pendente B1].
- Vigia: um por robô; no real roda na Raspberry [código].
- Rede: na simulação, a rede Docker `isac`. No real, o Wi-Fi `Robotica_Deco` com Discovery Server no próprio robô.

Efeito prático: o que era chamada de função ou tópico dentro de um container passa a atravessar o Wi-Fi. O desenho tolera isso porque o tráfego pesado (imagem) não sai do robô: só o JSON do que foi detectado atravessa a rede.

---

## 1. Pedido em português

Já explicado em estudo_equipe_t7_humano.md (seção 1); no mundo real o mecanismo não mudou, só o catálogo e a cor.

O operador escreve uma frase ("Encontre a garrafa amarela e o cubo mágico"). A função `llm.interpretar_pedido` manda a frase à LLM local, com o catálogo do YAML, e recebe de volta uma lista de até 4 ids do catálogo. Ela escolhe entre ids existentes, não inventa nomes, porque o resto do sistema só sabe tratar objetos cadastrados. Se o servidor da LLM não responde, `alvos_por_palavras` casa palavras da frase com os nomes do catálogo, e o log registra `regra` como origem. O resultado vai direto para `criar_missao`, sem passar pelo `Ciclo` [código].

O que muda no laboratório:
- O catálogo agora é o da prova, em `missao/config/lab.yaml`: `garrafa`, `bola`, `cubo` e `urso`, cada um com nomes alternativos separados por vírgula (garrafinha, bola de vôlei, cubo mágico, ursinho). Não há mais hidrante, extintor nem cone [medido 05/12, objetos informados pelo professor].
- A cor dos objetos (garrafa, bola e urso; o cubo não tem) não está no catálogo: é definida na hora da rodada e sai do pedido. Chega à Raspberry pelo `/missao/estado`, no campo `cores` (objeto → cor) [código].
- O objeto surpresa é um urso de pelúcia de forma e cor desconhecidas. Está no catálogo como a classe `teddy bear`, sem cor a conferir [código].

Por quê: o enunciado dá objetos reais e conhecidos de antemão, então um catálogo fechado de 4 itens basta e deixa o detector pequeno o suficiente para caber na câmera.

---

## 2. Coordenador (nó ROS 2) `missao/coordenador.py`

Já explicado em estudo_equipe_t7_humano.md (seção 2); no mundo real as três camadas não mudaram, e o que muda entra pela configuração `missao/config/lab.yaml`.

O coordenador é dividido em três camadas, e a divisão existe para que a decisão possa ser testada sem ROS:
- `logica.py` guarda a memória da missão e as regras puras, sem ROS.
- `ciclo.py` usa essa memória para decidir o que cada robô faz, a 5 Hz.
- `coordenador.py` é o único nó ROS: traduz tópicos e ações do ROS para chamadas do `Ciclo` e de volta.

O que o `lab.yaml` troca em relação ao `maze.yaml` da simulação:
- Mapa: `mapas/lab_final_editado`, feito por SLAM com o robot2 em 07/12, com o limite do corredor como parede virtual [medido 07/12].
- Docas: provisórias. As leituras de 08/12 são (-21,99; -3,96), (-22,02; -3,17) e (-22,12; -2,61), com incerteza de 0,29 a 0,40 m [medido 08/12]. O YAML ainda traz a doca do mapa antigo, e o coordenador e o `preparar.sh` recusam rodar enquanto houver `provisorio: true` [pendente A2 e A4].
- Pontos de busca: `lab-pontos.yaml` é do mapa antigo e precisa ser regerado com `gerar_pontos.py` [pendente A4].
- Áreas: o k-means atravessa a porta da sala; o estudo recomenda setores desenhados, com nome de lugar [pendente C1 e C2].
- Tempos: `velocidade` 0,2 m/s, `acoplar` 40 s e `margem` 60 s são palpites a medir no robô [pendente A7].
- Docas vizinhas: as três ficam a cerca de 0,6 a 0,8 m uma da outra (medidas provisórias), então a fila de saída e de acoplamento é obrigatória. O infravermelho de uma doca pode atrapalhar a vizinha [pendente A7].
- Porta da sala: cerca de 0,70 m livres, um gargalo para três robôs. O semáforo da porta ainda não existe [pendente C4].

### 2.1 logica.py

Já explicado em estudo_equipe_t7_humano.md (seção 2.1); no mundo real as regras não mudaram.

A `logica.py` guarda o estado da missão (fase de cada robô, tempo restante, estado de cada objeto) e faz as contas (`cabe`, `escolher_verificador`, `proxima_busca`). Não executa nada no robô e não gera texto de resposta. As regras principais:
- Confirmação cruzada, em `observar`: a primeira observação de um objeto pedido o põe em `localizado` e guarda o relato (robô, x, y, t). Uma nova observação do mesmo robô é ignorada. Uma observação de outro robô a até `confirmacao.tolerancia` (0,5 m) do relato o põe em `concluido`; a mais que isso, vira `divergente`. Objeto do catálogo que não foi pedido vira `avistado` e a posição é guardada.
- Escolha do verificador: qualquer robô menos o que relatou, fora os que já falharam nesse objeto, e que esteja `livre`, `buscando` ou `aguardando`. Ganha o de menor tempo estimado até a pose de verificação.
- Escolha do próximo ponto de busca: custo é o tempo pelo caminho livre, com penalidade para pontos a menos de 2 vezes o alcance do destino de outro robô e desconto para áreas priorizadas pela LLM.

O que o mundo real pressiona nessas regras:
- A tolerância de 0,5 m era provisória; desde 10/12 vale a regra por par (E7): `min(e(dA) + e(dB) + 0,20 m, 1,5 m)`, com `e(d) = 0,10 + 0,02·d²` e a distância de cada relato em `/missao/observacao`. Ela precisa absorver, somados, o erro da projeção no chão (6 cm a 1,17 m, medido só no robot1 [medido 07/12]), o erro do AMCL de cada robô (folga de 0,10 m, palpite) e o desvio entre robôs. Cada robô tem o seu AMCL; só concordam por carregarem o mesmo mapa e partirem de docas conhecidas. Se a soma passar do teto, objetos reais viram `divergente` [implementado 10/12; folga do AMCL ainda sem medida].
- O `alcance` era de 2 m, escolhido por conta de pixels, e passou a 2,5 m em 09/12, depois de medido no robot2: os quatro objetos passam em 100% dos quadros até 2,5 m e a garrafa transparente se perde a 3,5 m (3%). Ele entra no custo de `proxima_busca` [medido 09/12, D4]. O estudo de 09/12, feito no avaliador sem robô, mostra que a 1,0 m a missão não fecha no prazo e que a 1,5 m ou mais fecha [código, simulação do avaliador].

### 2.2 ciclo.py

Já explicado em estudo_equipe_t7_humano.md (seção 2.2); no mundo real as fases são as mesmas, com três mudanças.

O `ciclo.py` é a máquina de fases de cada robô (saindo, livre, buscando, confirmando, retornando, acoplando, acoplado), conduzida por um único código a cada 0,2 s. Também trata as ordens do operador, abre a consulta à LLM numa thread, aplica a regra de reserva se ela demorar mais de 20 s, organiza as filas das docas e grava o registro `.jsonl`.

Mudanças no real:
- `Undock`, `NavigateToPose` e `Dock` agora chegam à Create 3 verdadeira. As constantes `SAIDA` (1,2 m), `APROXIMACAO_MAXIMA` (0,75 m) e `acoplamento` foram calibradas só no Gazebo [pendente A7].
- Olhar em volta: na simulação o robô vê enquanto anda. A câmera real tem cerca de 70 graus de campo e, parada num ponto, cobre pouco chão. O estudo de 09/12 estimou que uma vista cobre 49% do chão a 1,0 m, três vistas 83% e uma volta completa 97%, e que girar 360 graus custa cerca de 10 s por ponto [código, avaliador] [pendente C6].
- O relógio passa a ser o do sistema; o `use_sim_time` sai.

### 2.3 coordenador.py

Já explicado em estudo_equipe_t7_humano.md (seção 2.3); no mundo real o papel é o mesmo, e a diferença é a rede no meio.

O `coordenador.py` entrega as mensagens do ROS ao `Ciclo` e executa o que o ciclo manda. No real, ele fala com os três robôs pelo Wi-Fi: `/robotN/navigate_to_pose`, `/robotN/undock`, `/robotN/dock` e `/robotN/amcl_pose`. Ele não assina o feedback das ações de navegação, o que poupa cerca de 300 mensagens por segundo pela rede [código]. Se o namespace de um robô no YAML não coincidir com o do robô físico, ele falha na partida com "Ações de robotN indisponíveis" depois de 15 s de espera (seção 6).

Resumo da seção: a lógica não muda; o que muda é a configuração, as docas provisórias que bloqueiam a rodada e o fato de cada chamada ao robô atravessar a rede.

---

## 3. Como uma ordem direta é decidida

Já explicado em estudo_equipe_t7_humano.md (seção 3); no mundo real o mecanismo não mudou, e há três pontos novos.

> **Atualização de 15/12:** a frase que as regras abaixo não reconhecem passa agora pelo classificador da LLM, conferido pelo código, antes do orquestrador ([missão completa](sistema/missao-completa.md), [registro](registros/2026-12-15-comandos-fim-a-fim/README.md)).

Uma ordem direta ("robot2, volte para a doca") não passa pela LLM. O `falar` publica o texto em `/missao/comando`, o callback do `coordenador.py` chama `Ciclo.comando(texto)`, e o `ordem.py` reconhece a frase por padrões fixos depois de normalizá-la (minúsculas, sem acento): doca, parar, ir a um lugar, cancelar e perguntas de estado. Isso é código simples porque uma ordem de movimento não pode esperar de 3 a 30 s por uma LLM de 4 bilhões de parâmetros, nem depender de ela acertar. O custo é que só frases nesses padrões são reconhecidas; o resto segue para a LLM como comando livre [código].

A execução olha a fase de cada robô em `ciclo._ordem`:
- Doca: solta o que o robô fazia (a confirmação em curso volta a `localizado` sem penalizá-lo) e manda voltar.
- Parar: cancela a ação e põe o robô em `parado`; recusa se ele está saindo, voltando ou acoplando.
- Ir: recusa se `Missao.cabe()` diz que ida, volta e acoplamento não cabem no prazo; se aceita, guarda a rota atual em `suspenso` e devolve-a ao terminar.
- Pergunta de estado: a resposta é montada pelo código (`estado_texto`) com posição, fase e tempos reais, porque uma LLM poderia errar uma leitura.

Por que avisar a LLM: cumprir a ordem resolve só o robô que a recebeu, e o plano contava com os três. O `Ciclo.comando` acrescenta um motivo à fila de consultas ("já executado por ordem do operador"), e a LLM replaneja os outros. Quem impede a LLM de desfazer a ordem é o validador, que recusa ação sobre robô em `em_ordem` ou `doca_por_operador`.

O que muda no real:
- "Ir a um lugar" depende de nomes cadastrados no YAML. Sem setores com nome de lugar do laboratório, só vale a forma `x y` [pendente C2 e E9].
- O `scripts/falar.sh` confere o container `isac-sim` e só funciona com ele; não serve no laboratório, onde o container é o `isac-lab` [pendente E11]. A alternativa seria `python3 missao/falar.py '...'` dentro do `isac-lab`, não testada [código].
- Ordem de doca e de parar passam pelo Wi-Fi e pela Create 3, então o tempo de resposta inclui a latência da rede (não medida).

Resumo: o que precisa ser rápido e previsível (ordem, estado) é código determinístico; o que exige visão de conjunto (redistribuir áreas) é da LLM; o validador dá ao código a última palavra. Efeito prático: no laboratório, enquanto os setores não tiverem nome de lugar, o operador só consegue mandar um robô a coordenadas.

---

## 4. LLM orquestradora

Já explicado em estudo_equipe_t7_humano.md (seção 4); no mundo real o desenho não mudou, e o que se altera é a máquina, a latência e a qualidade das áreas.

### 4.1 O papel da LLM orquestradora

Ela decide a alto nível, a cada consulta, e o código decide o resto. Recebe o prompt de sistema, o bloco MISSAO (pedido, objetos, descrição das áreas) e o bloco ESTADO (tempo restante, fase, posição e rota de cada robô, objetos com quem pode confirmá-los, plano sugerido pelo planejador, motivos da consulta). Devolve ações em JSON: aprovar o plano, dar rota de áreas a um robô, designar um verificador, mandar voltar ou parar, e uma resposta curta ao operador [código].

O ponto central é que ela é uma escolha restrita: o esquema JSON da resposta é gerado do estado atual, então só aparecem como alvo os objetos confirmáveis e as áreas com pontos por visitar. Mesmo assim, cada ação passa por `validar`, que barra o que não cabe no prazo, a confirmação pelo próprio robô que localizou e qualquer ação sobre robô em ordem do operador. A consulta é assíncrona, numa thread, e se passa de 20 s a regra de reserva age no lugar dela.

No real:
- A LLM roda no PC do laboratório, na GPU Arc pelo Vulkan. Lá ela lê o prompt a 259 tokens/s e escreve a ~10,5 tokens/s; o que custa é escrever. Por decisão: 8,0 s antes dos ajustes de 10/12 e 5,0 s depois (mediana; p90 8,5 s), e a 1ª decisão 3,6 s com o aquecimento do cache [medido 10/12, [registro](registros/2026-12-10-latencia-llm/README.md)].
- O raciocínio semântico depende de áreas com nomes reais, como "bancada da janela" ou "corredor esquerdo". No `maze`, sem nomes de lugar, a LLM quase só aprovava o planejador [pendente E2 e C2].
- A LLM nunca vê imagem nem detecção. No real isso é ainda mais forte: quem decide o que é um objeto é um detector dentro da câmera, fora do raciocínio [código].

### 4.2 Agentes em cada robô e o vigia

Não há subagentes nem LLM por robô. O "agente por robô" é um registro `EstadoRobo` (fase, pose, área, fila de áreas, tarefa) conduzido pelo mesmo código do `Ciclo`; os três robôs usam o mesmo código e só o estado difere. Tornar cada agente um processo próprio é decisão aberta [pendente E6].

O único processo realmente por robô é o vigia (`missao/vigia.py`). Existe porque o coordenador é ponto único de falha: se ele travar ou o PC cair, os robôs ficam parados onde estão, e o enunciado exige os três acoplados no fim. O vigia só ouve `/missao/estado`; se o pulso calar por 15 s, ou o prazo encostar, ele leva o robô à doca. No real, roda dentro da Raspberry, com o mesmo `ROS_DOMAIN_ID`:

```bash
python3 missao/vigia.py missao/config/lab.yaml robotN
```

- Testado com `kill -9` no coordenador só no Gazebo, em 02/12 [medido 02/12]. No robô real nunca rodou [pendente E8].
- Risco novo no Wi-Fi, ainda hipótese: uma queda de rede maior que 15 s entre o PC e a Raspberry é indistinguível de "o coordenador morreu", e o vigia cancelaria a busca. Por isso, desde 10/12, o vigia faz duas checagens de 15 s (30 s) antes de assumir, a não ser que o prazo esteja encostando [código]. Falta medir a perda do Wi-Fi com três robôs [pendente B2].
- A volta automática por prazo está desligada desde 02/12; o enunciado exige os três nas docas no prazo, então é preciso decidir [pendente E3].

### 4.3 Ela só diz, ou executa?

Só diz. A LLM devolve um JSON com ações e um texto, sem acesso a ROS, Nav2 ou robô. Quem converte o JSON em movimento é o `ciclo.py`, que passa cada ação por `validar` e a executa em `_executar`. Quando ela responde `seguir_plano`, o código troca essa ação pelas rotas que o planejador já calculou e as valida do mesmo jeito. Ela não recebe confirmação de execução: só vê o resultado na próxima consulta, pelo ESTADO atualizado [código].

### 4.4 Exemplo: "Encontre a garrafa amarela e o cubo mágico", com e sem resposta da LLM

"Sem resposta" aqui significa que a consulta deu timeout, não que a LLM esteja desligada.

Antes da missão: `llm.interpretar_pedido` devolve `["garrafa", "cubo"]`, e a cor "amarela" fica guardada para o nó de visão. Se o servidor não responde, `alvos_por_palavras` faz o casamento por palavras.

Em t=0, consulta "início da missão". A LLM recebe MISSAO e ESTADO.
- Com resposta: devolve `seguir_plano` para todos; o `Ciclo` troca pelas rotas do planejador, valida e executa.
- Sem resposta: os robôs que já saíram não esperam; a escolha do próximo ponto é local (`proxima_na_area`).

Em t=95 s, o robot1 vê o cubo. A observação chega ao coordenador, o objeto vira `localizado` e o motivo entra na fila de consultas. O ESTADO traz `pode_confirmar: ["robot2", "robot3"]`.
- Com resposta: a LLM aprova o plano ou escolhe o verificador da lista.
- Sem resposta: depois de 25 s com o objeto localizado e sem verificador, a regra de reserva escolhe o elegível de menor tempo de ida cuja viagem ainda caiba no prazo; o log registra `regra_reserva`.

Limite a conhecer: enquanto há consulta pendente, nenhuma outra abre. A reserva cobre confirmações e robôs sem rota, mas não o que só a LLM faria, como reagir a uma pista no pedido. Esse exemplo é o comportamento do código; no robô real nunca rodou [código] [pendente H1].

### 4.5 Resumo: quem recebe o quê

- Pedido inicial: `main()` e LLM; volta como lista de ids para `criar_missao`.
- Ações: LLM para `Ciclo` (valida e converte), depois `Executor`, depois Nav2 e Create 3 pelo Wi-Fi.
- Texto `resposta`: LLM, `Ciclo.responder`, `/missao/resposta`.
- Resultado das ações: nunca volta direto à LLM; ela o vê no ESTADO seguinte.
- Sem resposta: a regra de reserva e o prazo mantêm a rodada válida; só se perde o raciocínio semântico e a conversa.
- Efeito prático: no laboratório, a qualidade da LLM depende dos setores com nome (C2); a latência no PC do lab foi medida e baixada em 10/12 (E4, E5).

---

## 5. Parte de visão e percepção

Esta é a seção que mais muda. Resposta direta: na simulação, um detector de vocabulário aberto (YOLOE) roda no PC sobre RGB e profundidade; no real, um YOLO11n próprio roda no chip da câmera OAK-D de cada robô, sem profundidade, e a posição vem de geometria no chão. Cada robô tem o seu nó na Raspberry (`visao/no_camera.py`), e só o JSON do que foi visto atravessa o Wi-Fi.

Diferenças, uma a uma:
- Quem roda o detector: na simulação, o PC (`percepcao_camera.py`, um nó para os três robôs). No real, o chip Myriad X da OAK-D-PRO de cada robô, cerca de 10 detecções por segundo [medido 07/12, robot3]; o pós-processamento roda na Raspberry.
- Modelo: na simulação, `yoloe-11s-seg`, vocabulário aberto, com máscara. No real, YOLO11n ajustado (`fase1_ep30`), 80 classes do COCO com a 78 trocada por `rubiks_cube`, sem máscara, convertido para `.blob` (RVC2, entrada 640, 6 shaves).
- Classes: na simulação, qualquer frase em inglês no YAML. No real, só as 4 da prova: `bottle`, `sports ball`, `rubiks_cube`, `teddy bear`.
- Entrada: na simulação, RGB, profundidade e `camera_info`. No real, caixas e a imagem de passagem; sem profundidade.
- Cor: na simulação, HSV dentro da máscara. No real, HSV dentro da caixa, só para a garrafa, com a cor do pedido.
- Posição: na simulação, mediana da profundidade na máscara. No real, projeção no chão pela base da caixa.
- Registro por detecção: na simulação, `logs/percepcao-*.jsonl`. No real, só o tópico `/robotN/visao/deteccoes`; não há `.jsonl` [pendente H4].

### 5.1 O que entra

Para cada robô, o nó `visao_cor` (no namespace do robô) assina duas coisas sincronizadas por `ApproximateTimeSynchronizer`, com tolerância de 0,05 s: a lista de detecções da câmera (`oakd/nn/detections`: classe, confiança e caixa) e a imagem de passagem (`oakd/nn/passthrough/image_raw`), que é o quadro exato em que a rede olhou. Ele também lê o TF do robô e o `/missao/estado`, de onde tira a cor pedida da garrafa [código].

Por que sem profundidade: com rede neural e profundidade ligadas juntas, a Raspberry cortou a porta USB por excesso de corrente (`over-current`) nos robôs 2 e 3, tanto em USB 2 quanto em USB 3, e a câmera desconectou; só com a rede, sem corte [medido 07/12]. Obter distância pela câmera exigiria alimentação externa (cabo em Y ou hub alimentado), ainda não testada [pendente D2]. Em 09/12, no robot3, `RGBD` mais a rede, com o IR desligado e o estéreo na menor resolução nativa (400P), ainda gerou 9 eventos de `over-current` em cerca de 40 s e a câmera caiu (`X_LINK_ERROR`); reduzir a resolução do estéreo não resolve, porque o limite é a energia da porta USB [medido 09/12]. A entrada de 640x320 não foi testada e não é recomendada: o chão fica na metade de baixo da imagem [código].

### 5.2 O detector: da imagem a "tem uma garrafa aqui"

A cadeia no `no_camera.py`, para cada detecção:
1. Descarta classes fora de `NOMES`: `bottle` vira `garrafa`, `sports ball` vira `bola`, `rubiks_cube` vira `cubo`, `teddy bear` vira `urso`.
2. Descarta confiança abaixo do limiar da classe: `rubiks_cube` 0,10 e `bottle` 0,20, medidos na OAK-D; as demais (bola e urso) usam 0,25, valor padrão ainda não medido. A câmera já corta em 0,10 no `.json` [medido 07/12].
3. Na garrafa, se há cor pedida, mede a fração dos pixels da caixa dentro da faixa HSV da cor; `confere` se a fração for de 0,30 ou mais.
4. Além de `bottle`, a classe `skateboard` vale como garrafa quando a confiança é de 0,30 ou mais e a cor pedida confere. Sem cor pedida, só `bottle` vale; `skateboard` é rejeitado [código] [medido 09/12]. **Mudado em 16/12 (D13, decisão do operador):** sem cor pedida, `skateboard` vale a partir de 0,50; ⚠️ provisório, a revisar na prévia de 250 px ([pendências](entregas/entrega-final-pendencias.md)).
5. Pedido "transparente" (ou "incolor"): `cor_do_objeto` devolve `transparent`, constante `TRANSPARENTE` em `missao/detectores.py`, que não é uma faixa HSV. Só `bottle` vale, e é preciso que nenhuma cor da tabela passe de 0,30 na caixa [código] [medido 09/12].

O que o modelo faz bem e mal [medido 07/12, robot1, `fase1_ep30`]:
- Cubo com face colorida, de 0,5 a 2 m: detectado em 95 a 100% dos quadros, confiança mediana de 0,71 a 0,87.
- Cubo com face quase branca, a 2 m: 100% dos quadros passam de 0,10, mas só 21% passam de 0,20 (mediana 0,17).
- Garrafa preta lisa: 100% dos quadros, 0,81.
- Garrafa preta com adesivos e garrafa vermelha: não foram publicadas. O modelo chamou a preta de `parking meter` (0,31), e a vermelha era `bottle` com mediana de 0,08, abaixo do limiar.
- Bola de vôlei e urso de pelúcia: não testados [pendente D5].

A garrafa é o ponto fraco, e em 09/12 foi medida com 4 garrafas (vermelha térmica, bege, de plástico transparente e preta) nos 3 robôs, com `visao/medir.py garrafas 20` [medido 09/12]:
- A garrafa de plástico transparente vira `bottle` com 0,85 a 0,89 nos três robôs.
- A térmica vermelha vira `bottle` com 0,68 de frente e `skateboard` com 0,23 quando está cortada na borda.
- A bege vira `bottle` com 0,56 ou `skateboard` com 0,78.
- A preta vira `skateboard` com 0,33 a 0,56 e nunca `bottle`.
- A classe vizinha é `skateboard`, e não `parking meter`, que só apareceu na medição de 07/12. Sem garrafas na cena, `skateboard` com 0,30 ou mais apareceu em 4 de 157 quadros (robot1), 17 de 143 (robot2) e 4 de 146 (robot3); com 0,50 ou mais, só em 2 quadros do robot2.

Decisão do Roberto, implementada em `visao/no_camera.py` [código]: `skateboard` com 0,30 ou mais vale como garrafa só com a cor pedida conferida; sem cor pedida, só `bottle` vale. Testada nos 3 robôs com o nó real, cada cor por 10 s [medido 09/12]: a vermelha confere no `bottle` (robot1 e robot3, 0,59 a 0,61); a preta confere no `skateboard` do robot2 (74 detecções, 0,45); a bege confere no `bottle` do robot3 (60 de 60 quadros, 0,65) e no `skateboard` do robot1 (19 de 82 quadros, 0,37); `skateboard` de outra cor ficou `confere=False`. Fracos: a preta no robot1 (0,34, perto do limiar) e a bege no robot1 (poucos quadros). A decisão ainda depende de mais cenas com falsos positivos [pendente D3]. O fallback segue sendo o YOLOE no PC (opção B), e a decisão pela cor sozinha é a menos desejável. O nó só avalia o que o modelo detecta e não recupera objeto perdido.

A cor bege entrou na tabela `CORES` (radical `beg`, H 8 a 28, S 20 a 90, V 120 a 255). Pega cerca de 70% da garrafa bege nas fotos dos robôs 1 e 3 e no máximo 2% de chão, parede e das garrafas vermelha, preta e transparente. Foi calibrada com uma garrafa só; refazer com outra bege [medido 09/12] [pendente D3].

A garrafa transparente é um pedido sem cor: troca a cor do pedido anterior, em vez de herdá-la (antes, um pedido vermelho seguido de "transparente" continuaria vermelho). No robô, com o nó real por 12 s, passou em 95 de 95 quadros no robot1 (0,88) e em 71 de 71 no robot2 (0,91); a vermelha, a preta e a bege ficaram `confere=False` [medido 09/12]. Risco: contra fundo escuro, a caixa pode ter `pret` acima de 0,30 e a garrafa ser recusada; só foi medida contra o chão claro [pendente D3]. "Sem cor" dito por extenso não é reconhecido, só "transparente" e "incolor" [código].

O que se perde em relação à simulação é o vocabulário aberto: objeto fora das 4 classes não é visto, nem como avistamento. Para a prova isso basta, desde que `teddy bear` valha para qualquer urso.

Limite da cor por HSV (matiz, saturação e valor): cinza e prata não existem na tabela de cores, então sem cor reconhecida qualquer garrafa é aceita. O bege entrou na tabela e o transparente tem tratamento próprio, descrito acima [medido 09/12]. Amarelo, azul, verde, laranja, branco, marrom e rosa ainda não foram medidos na câmera real [pendente D6]. Cadeiras escuras e uma tela passaram como `preta`, de modo que a classe, e não a cor, decide o objeto [medido 07/12].

### 5.3 Do pixel ao ponto no mapa

Sem profundidade, a posição vem de uma hipótese: todos os objetos da prova ficam no chão (confirmado com o coordenador em 07/12). Então a linha de baixo da caixa toca o chão, e a distância sai da geometria da câmera, pelo modelo pinhole (a câmera como um furo, em que a altura da imagem varia com o inverso da distância). Em pixels da imagem 640 por 640 da rede, com origem no chão abaixo da lente:

```text
frente (m)  = 220 / (v_base - 313)             # 220 = focal 894 px x altura da câmera 0,246 m
lateral (m) = (u_centro - 321) x frente / 894   # negativo = esquerda
```

Parâmetros e origem [medido 07/12, robot1]:
- Focal 894 px, calibrada com um cubo de 5 cm a 1 m (base na linha 533) e a 2 m (linha 423).
- Horizonte na linha 313 da imagem, o que corresponde a 0,7 grau de inclinação; o TF informa 0,55 grau.
- Altura da câmera 0,246 m, lida do TF do robô.
- Cada câmera tem inclinação própria, então o horizonte é um parâmetro por robô: `horizonte` (padrão 313; robot2 = 270), aplicado por `com_horizonte()` em `missao/percepcao_camera.py` e lido pelo `no_camera.py` como parâmetro ROS [código]. A tabela `horizontes` fica em `scripts/robos.sh`, e o `implantar_visao.sh` a imprime no comando de rodar o nó. O `visao/medir.py` aceita `HORIZONTE=`.
- Por que o robot2: com as distâncias reais (cubo 1,31 m, bola 1,82 m e urso 2,14 m), o horizonte implícito saiu em 262, 258 e 259 px contra os 313 usados. O modelo de projeção está certo; a câmera do robot2 está cerca de 3,4 graus mais inclinada para cima do que o TF informa. O erro de distância do robot2 era de 0,43, 1,48 e 1,75 m e passou a −7, +11 e −6 cm, ou cerca de 0,1 m, com o horizonte 266 (ótimo do ajuste offline: 266,5). O robot3 bate com 313 [medido 09/12].
- Os três pontos de trena do robot2 foram usados no próprio ajuste, então ainda não há ponto independente: a confirmação em campo está pendente [pendente D4].
- O `camera_info` da prévia não deve ser usado: informa focal de 512 px porque supõe a imagem cobrindo toda a largura do sensor, e o recorte quadrado não bate com isso.

Como o ponto cai no mapa (funções `ponto_no_chao` e `transformar`, em `missao/percepcao_camera.py`): o ponto no chão sai no frame `base_footprint`; o TF `map` para `base_footprint` consultado no instante do carimbo da foto, e não no instante atual, o leva para `map`, porque o robô se mexe entre a captura e o processamento. Só x e y interessam. Sem localização ligada (AMCL ativo e pose inicial dada) não existe o frame `map`, e o nó publica só a posição relativa, sem observação [código].

Precisão e limites [medido 07/12, só robot1]:
- Teste às cegas, com um ponto fora do ajuste: calculado 1,23 m, medido 1,17 m, erro de 6 cm. A 2 m, 1 pixel na base vale cerca de 1,8 cm.
- Alcance mínimo de cerca de 0,68 m: mais perto, a base sai da imagem. Uma caixa colada na borda inferior (`v_base` de 636 ou mais) não serve para posição.
- Não verificado: precisão lateral com trena, o horizonte do robot2 em um ponto independente, o robot1 (sem `base_footprint` no TF, ver a seção 8) e robô em movimento [pendente D2, D4 e D7].
- Alternativas guardadas se a projeção falhar: opção B (PC do laboratório com YOLOE e profundidade lida na Raspberry) e opção C (CPU da Raspberry, 2 a 4 quadros por segundo estimados, com a temperatura já em 72 a 75 graus).

### 5.4 Registro e supervisão

Na simulação, toda detecção vai para `logs/percepcao-*.jsonl` com o motivo do descarte. No real, o equivalente é só o tópico `/robotN/visao/deteccoes`: uma lista JSON publicada a cada quadro, mesmo vazia, com classe, confiança, caixa, `x`, `y`, `x_mapa`, `y_mapa`, `cor`, `fracao_cor` e `confere` [código]. O que o coordenador conclui continua indo para `logs/missao-*.jsonl` (`localizado`, `concluido`, `avistado`, `retratado`). Gravar e conferir o registro numa rodada real é tarefa aberta [pendente H4].

### 5.5 Como se relaciona com o resto

O contrato com o coordenador é o mesmo da simulação: `{"robo", "objeto", "x", "y", "confianca"}` em `/missao/observacao`, com a posição no frame do mapa. Por isso `percepcao_simulada.py`, `percepcao_camera.py` e `no_camera.py` são intercambiáveis: o coordenador só lê `robo`, `objeto`, `x` e `y`. A diferença é que cada Raspberry publica com o seu próprio `robo` [código].

Filtros que o nó real aplica antes de publicar:
- Alcance de até 2,5 m (parâmetro `alcance`, o mesmo de `percepcao.alcance` no `lab.yaml`): obriga a busca a ser distribuída e evita detecções pequenas demais; o 2,5 foi medido no robot2 em 09/12 (antes era 2,0, por conta de pixels). O alcance mínimo é ~0,7 m, porque abaixo disso a base do objeto sai da imagem e não há posição [medido 09/12].
- Cor da garrafa: fração de 0,30 ou mais, o que descarta a garrafa da cor errada.
- Três quadros seguidos (`QUADROS_SEGUIDOS`): o mesmo objeto precisa aparecer em 3 quadros consecutivos válidos para a observação sair; segura falso positivo de um quadro. É uma sugestão ainda não testada no robô, e o atraso e a perda de recall não foram medidos [pendente D7].
- TF: quadro sem TF não conta nem zera a sequência; sem posição no mapa não há observação.

A volta de "não ver" é a mesma da simulação: o verificador chega ao ponto e espera 10 s; sem observação, o objeto volta a `localizado` e o robô é marcado como "falhou" para ele; se dois robôs diferentes não o veem, o objeto é retratado como possível falso positivo. Efeito novo no real: pelo alcance e pelos 3 quadros, o verificador tem que chegar a 2 m ou menos e manter o objeto à vista por cerca de 0,3 a 0,5 s (3 quadros a 6 a 10 por segundo) para a observação sair; não medido [pendente D4].

A LLM continua sem ver imagem: a percepção a afeta só porque `localizado` e `concluido` viram motivos de consulta.

### 5.6 Exemplo

Os números de calibração são medidos; os da cena são ilustrativos. Pedido: "Encontre a garrafa preta e o cubo mágico". O robot1 está na sala, a cerca de 1,2 m de um cubo no chão.

1. A câmera roda o YOLO e envia, a cerca de 10 por segundo, uma caixa `rubiks_cube` com confiança 0,86 e a imagem de passagem.
2. O nó confere: a classe está em `NOMES`, 0,86 passa de 0,10, e o cubo não tem cor a conferir.
3. A base da caixa está na linha 497 e o centro em u=360. Frente = 220 / (497 - 313) = 1,20 m; lateral = (360 - 321) x 1,20 / 894 = +0,05 m. Ponto em `base_footprint`: (1,20; +0,05).
4. O TF no instante da foto diz que o robô está em (-18,0; -1,0) com yaw 0. O ponto fica em (-16,8; -0,95) no mapa.
5. A distância 1,20 m é menor que 2,0 m. Depois de 3 quadros seguidos, o nó publica `{"robo": "robot1", "objeto": "cubo", "x": -16.8, "y": -0.95, "confianca": 0.86}`.
6. O coordenador marca `cubo` como `localizado` e designa o robot3. Quando ele chega a 2 m ou menos e vê o cubo, calcula (-16,6; -1,10). A distância ao primeiro relato é 0,25 m, menor que 0,5 m, e o cubo vira `concluido`. Se desse (-15,6; -1,0), a distância de 1,2 m geraria `divergente`.
7. Se a garrafa preta fosse vista como `skateboard`, como em 09/12, e não houvesse cor pedida, a observação nunca sairia; com a cor "preta" pedida, o `skateboard` de 0,30 ou mais vale como garrafa e a observação sai [medido 09/12].

### 5.7 Resumo

- Um detector por robô, no chip da câmera; o PC não processa imagem. Só viajam caixas (do chip à Raspberry) e o JSON do nó (ao PC).
- Quatro classes fixas, limiar por classe, cor por HSV só na garrafa, vinda do pedido.
- Posição pela projeção no chão, sem profundidade (limite de energia da USB), válida de cerca de 0,68 m a 2 m, calibrada em um robô.
- Mesmo contrato `/missao/observacao`: o coordenador não sabe se o dado é simulado.
- Pontos fracos: garrafa (D3), cubo de face clara, bola e urso por medir (D5), cores por medir (D6), robô em movimento (D7) e, acima de tudo, o alcance real, a medição mais importante que falta, porque define espaçamento dos pontos, olhar em volta e o `percepcao.alcance` (D4).

---

## 6. Namespaces, rede e IPs

### 6.1 Por que existem

Já explicado em estudo_equipe_t7_humano.md (seção 6); no mundo real não mudou.

Um namespace do ROS 2 é um prefixo em todos os nomes de um robô: tópicos, serviços, ações e nós. O TurtleBot 4 publica sempre os mesmos nomes (`/scan`, `/odom`, `/dock_status`...), pensados para um robô só. Com três robôs no mesmo domínio DDS (o barramento de mensagens do ROS 2), todos publicariam em `/scan` e ninguém saberia de quem é cada mensagem. O namespace empurra cada robô para o seu espaço de nomes: `/robot1/scan`, `/robot2/scan`, `/robot3/scan`.

### 6.2 O que fica dentro do namespace de cada robô

Tudo o que é físico ou de navegação: os servidores de ação `navigate_to_pose`, `undock` e `dock`; `amcl_pose`, `dock_status` e o serviço `set_initial_pose` (usado pelo `preparar.sh`); os sensores (`scan`, `odom`) e a câmera; o AMCL e o Nav2 de cada robô. No real há ainda dois tópicos novos por robô: `oakd/nn/detections`, publicado pela câmera, e `visao/deteccoes`, publicado pelo `no_camera.py`. Os nomes são montados por concatenação (`f'/{nome}/navigate_to_pose'`), e os tópicos da câmera ficam no YAML sem o prefixo, porque variam entre o TurtleBot 4 e o Lite [código].

### 6.3 O que fica fora: `/missao`

`/missao` não é um tópico: é um prefixo que agrupa os tópicos da missão. Os de verdade são `/missao/comando` (o operador fala), `/missao/resposta`, `/missao/observacao` (o que foi visto), `/missao/estado` (resumo a 1 Hz, também o pulso dos vigias) e `/missao/marcadores` (o que o RViz desenha). A diferença no real é quem publica `/missao/observacao`: cada Raspberry, com o próprio `robo` na mensagem. O `/missao/estado` agora também é lido pelos três `no_camera.py`, para a cor da garrafa. A identidade de quem observou viaja dentro da mensagem, no campo `robo`, não no nome do tópico. A mesma string `robot1`, `robot2`, `robot3` é namespace, `nome` no YAML, chave dos dicionários do código, campo `robo` das mensagens e argumento do vigia; não há tabela de tradução entre esses usos [código].

### 6.4 Como entra no laboratório

- O namespace de cada robô vem da ferramenta `turtlebot4-setup` (variável `ROBOT_NAMESPACE`). Conferido em 09/12: o IP `.59` é `/robot1`, o `.60` é `/robot2` e o `.57` é `/robot3` [medido 09/12]. O YAML precisa usar exatamente esses nomes.
- Todos usam ROS 2 Humble, Fast DDS, domínio 0 e Discovery Server no próprio robô, com IDs 1, 2 e 3. O `lab.sh` monta o `ROS_DISCOVERY_SERVER` com o IP de cada robô na posição do seu ID e abre o container `isac-lab` [código].
- A Create 3 fala com a Raspberry pela sub-rede USB `192.168.186.0/24`, com o mesmo endereço em todos os robôs. O robot2 entregou `scan`, `odom` e `dock_status` ao PC sem rotas, pelo republicador `create3_repub` [medido 07/12]; falta confirmar o mesmo nos robôs 1 e 3 [pendente A6].
- O namespace separa nomes, não rede. Quem conecta os robôs ao PC é o Discovery Server. Medido: câmera crua de um robô cerca de 4 MB/s, comprimida cerca de 0,7 MB/s, e SLAM mais RViz e teleop de um robô cerca de 0,2 MB/s [medido 07/12]; o Nav2 no PC chegou a 1 a 3,6 MB/s em 26/11 e derrubou a navegação [pendente B1 e B2].

### 6.5 IPs, acesso e relógios

- Fatos de 09/12: os IPs são robot1 192.168.68.59, robot2 192.168.68.60 e robot3 192.168.68.57. Vêm de DHCP (o roteador entrega um IP por empréstimo) e mudam: a tabela de 07/12 já estava errada em 09/12 [medido 09/12]. A tabela fica numa fonte só, `scripts/robos.sh`, lida por `lab.sh` e `implantar_visao.sh`. Para um uso pontual: `ISAC_IP=<ip>` (implantação) ou `ISAC_IP_robotN` (`lab.sh`).
- Os robôs têm usuário `ubuntu`. Desde 09/12 há chave SSH instalada nos três a partir do notebook, e o `implantar_visao.sh` não pede senha [medido 09/12].
- Relógio: o TF casa o instante da imagem com a pose, então relógios diferentes quebram a projeção. Em 09/12 os três robôs e o PC do laboratório estavam certos; o atrasado, por 3 minutos, era o do notebook, que não tem serviço NTP instalado. O relógio atrasado era o do notebook, não dos robôs [medido 09/12]. O `implantar_visao.sh` imprime a hora do robô ao lado da do PC para essa conferência.

### 6.6 Resumo

- O namespace é o nome do robô e a mesma string serve a vários papéis; o YAML precisa coincidir com o `ROBOT_NAMESPACE` de cada robô, senão o coordenador falha na partida.
- Dentro do namespace ficam navegação, doca, AMCL, sensores, câmera e visão; sob `/missao` ficam os tópicos compartilhados.
- Quem conecta tudo é o Discovery Server; os IPs são DHCP e se conferem em `robos.sh`.
- Efeito prático: antes de qualquer teste, conferir IP, namespace e relógio; um IP velho em `robos.sh` aparece como robô "fora do ar".

---

## 7. Do modelo treinado ao robô

Resposta direta: o modelo é treinado no Kaggle, convertido para o formato da câmera (`.blob`), copiado para a Raspberry pelo `scripts/implantar_visao.sh` e carregado no driver da OAK-D pelo `visao/carregar_modelo.sh`; depois o `no_camera.py` completa cada detecção com cor e posição. A sequência, em etapas:

1. Treino (Kaggle, com GPU) gera os pesos `.pt`.
2. Pesos: `fase1_ep30.pt` é o candidato principal (decisão de 08/12); `versao2_final_ep40.pt` é a reserva.
3. Conversão para `ep30.blob` e `ep30.json`.
4. `./scripts/implantar_visao.sh robotN ep30` copia tudo para `~/isac_visao/` da Raspberry.
5. `carregar_modelo.sh` recarrega o driver da OAK-D com a rede.
6. `visao/no_camera.py` roda na Raspberry e publica em `visao/deteccoes` e `/missao/observacao`.

Detalhes de cada etapa:
- Pesos, fatos de 09/12: o `fase1_ep30.pt` agora é o enxuto, de 5,5 MB, igual ao publicado; o `fase1_ep30_treino.pt` é o completo, de 15,7 MB, com o estado do otimizador. O Ultralytics grava um checkpoint completo a cada época (pesos em EMA, estado do AdamW e argumentos de treino); o `strip_optimizer` apaga o otimizador e guarda os pesos em meia precisão. Inferência, webcam e conversão usam só os pesos; o completo só serve para retomar o treino no mesmo ponto [medido 09/12]. O `fase1_ep30` não cumpre a meta de mAP no COCO fixada no plano, mas foi o único que viu o cubo na câmera; o `versao2_final_ep40` cumpre (mAP 0,3872 no COCO) e fica de reserva [medido 07/12 e 08/12].
- Conversão: manual, uma vez por modelo, em tools.luxonis.com (YOLO11, RVC2, entrada 640, 6 shaves). No `.json` baixado ajustam-se três campos: o caminho do blob, os nomes das classes tirados do `.pt` (o site grava os do COCO, sem `rubiks_cube` na posição 78) e `confidence_threshold` 0,10. Fidelidade no robot3: câmera e `.pt` deram as mesmas 5 detecções, com confiança a no máximo 0,02 de diferença e caixas a no máximo 2 px [medido 07/12].
- Publicação: `huggingface.co/Roberto2799/yolo11n-rubiks-cube`, pasta `oakd/`, com SHA-256 no README. Os `.blob` e `.json` também estão no PC do laboratório, com os hashes conferidos [medido 09/12].
- Implantar: o script copia o `.blob`, o `.json`, o `carregar_modelo.sh`, o `no_camera.py` e cinco arquivos de `missao/` (`__init__`, `config`, `detectores`, `llm`, `percepcao_camera`) para `~/isac_visao`, mostra a hora do robô contra a do PC e chama o carregamento, numa única conexão SSH. Rodou no robot3 em 09/12: `/robot3/oakd/nn/detections` chegou a cerca de 10 Hz, e o retorno ao driver de fábrica deu código 0 [medido 09/12]. No robot1 e no robot2 foi conferido sem rodar (dependências presentes, 18 GB livres) [pendente D9].
- Medir: o `visao/medir.py <rótulo> [segundos] [cor]` roda na Raspberry depois do carregamento e grava, em `~/isac_visao/medicoes/`, um `.json` com as caixas quadro a quadro; imprime por classe a confiança mediana e máxima, a fração da cor e a distância no chão. Foi a ferramenta das medições de garrafa (D3) e de alcance (D4) de 09/12 [código]. Nele, `HORIZONTE=` ajusta o horizonte do robô.
- Carregar: o `carregar_modelo.sh` aceita parâmetros extras depois do modelo, repassados ao driver [código]. Ele roda o driver da câmera num container nosso (`isac_oakd_container`), para que uma queda da câmera não derrube o container do TurtleBot. Usa USB 2 (`HIGH`), prévia de 640 px, 10 quadros por segundo e só a rede. Ele encerra o container inteiro em vez de descarregar o driver, porque descarregar terminou em falha de segmentação no robot1 [medido 07/12].
- Voltar ao normal: `./scripts/implantar_visao.sh robotN original` recarrega o driver de fábrica (pipeline RGB, prévia 250). Reiniciar o robô também desfaz.
- Fotografar: o `no_camera.py` com `-p fotos:=...` grava uma foto por aviso, com a caixa, a confiança e a posição no mapa. É o único jeito; o `scripts/camera.sh`, que só funcionava com o driver de fábrica, saiu em 10/12.
- Rodar o nó, na Raspberry, depois do carregamento:

```bash
cd ~/isac_visao && source /etc/turtlebot4/setup.bash; export ROS_SUPER_CLIENT=True
python3 visao/no_camera.py --ros-args -r __ns:=$ROBOT_NAMESPACE -p modelo:=$HOME/isac_visao/ep30.json -p cor:=preta
```

- No robot2, acrescentar `-p horizonte:=270` ao comando; o `implantar_visao.sh` já imprime o comando com o horizonte de cada robô, lido de `scripts/robos.sh` [código].
- Falta rodar o `no_camera.py` no robot3 e ver `/robot3/visao/deteccoes` [pendente D9]. A ligação `/missao/observacao` até o coordenador a partir do robô também nunca rodou [código].

Resumo: o caminho do treino ao robô está escrito num script; a última milha (nó rodando nos três robôs e falando com o coordenador) é o que falta. O modelo está publicado no Hugging Face e pode ser baixado de novo se o notebook falhar.

---

## 8. O que o robô real ainda não provou

Resposta direta: quase tudo que roda no robô real foi provado em partes (rede, câmera, projeção, implantação); nada foi provado de ponta a ponta numa rodada com os três robôs [pendente H1]. Por requisito do enunciado:

1. Mapa e localização. Existe: mapa `lab_final_editado` e docas provisórias [medido 07/12 e 08/12]. Falta: docas com incerteza abaixo de 0,1 m [pendente A2] e os três AMCL ao mesmo tempo [pendente A6].
2. Percepção visual. Existe: YOLO11n na câmera, HSV e projeção no chão no robot1 [medido 07/12]. Falta: garrafa com a regra do `skateboard`, o bege e o transparente, que já rodaram nos robôs mas ainda sem fundos variados [pendente D3], bola e urso [pendente D5], cores [pendente D6], alcance real, a medição mais importante, incluindo a confirmação em campo do horizonte do robot2 [pendente D4], calibração por robô [pendente D2] e robô em movimento [pendente D7]. O robot1 não tem `base_footprint` nem `base_link` no TF: a Create 3 dele não entrega `odom` nem TF da base, mesmo depois de reiniciada pela API (`/api/reboot`) e respondendo a ping, então ele não dá distância nem posição no mapa; falta o reinício físico [pendente D4] [medido 09/12]. Os IPs e as chaves SSH dos três robôs já estão registrados [medido 09/12].
3. Multiagente. Existe: coordenador e agentes por robô no PC, vigia previsto na Raspberry [código]. Falta: vigia no robô com o coordenador derrubado e o Wi-Fi não derrubando o pulso [pendente E8]; agente por robô como processo próprio, se for exigido [pendente E6].
4. Reasoning. Existe: LLM com planejador e ordens diretas [código]. Latência no PC do laboratório medida e baixada para ~5 s [medido 10/12]. Falta: áreas com nome de lugar [pendente C2].
5. Memória e comunicação. Existe: `logica.Missao` na RAM e registro `.jsonl`. Falta: conferir o registro numa rodada real [pendente H4].
6. Execução. Existe: `Undock`, Nav2 e `Dock` no Gazebo. Falta: Nav2 com três robôs e a porta [pendente B1 a B4] e docas a cerca de 0,6 m [pendente A7].
7. Confirmação cruzada. Existe: tolerância por par de relatos, com teto de 1,5 m (E7, 10/12). Falta: medir o AMCL com o robô andando e confirmar a regra com o professor [pendente E7/H7].
8. Supervisão. Existe: RViz com marcadores. Falta: ferramenta única de mapa e chat [pendente F].

Verificado em 09/12: `implantar_visao.sh` no robot3 (carregou e voltou ao original); `/robot3/oakd/nn/detections` a cerca de 10 Hz; SHA-256 dos `.blob`, `.json` e `.pt` iguais no notebook, no laboratório e no Hugging Face; namespaces e IPs lidos do `ROBOT_NAMESPACE` de cada robô [medido 09/12].

Verificado também em 09/12: a regra do `skateboard`, o bege e o transparente com o nó real nos robôs; o parâmetro `horizonte` do robot2, só offline com os três pontos de trena; 153 testes no contêiner [medido 09/12].

Não verificado: o `no_camera.py` rodando nos três robôs nesta versão, a ligação `/missao/observacao` até o coordenador, a precisão lateral, o Nav2 no PC com a rede atual, o vigia no robô e uma rodada de 10 minutos.

Efeito prático: a ordem sugerida em entrega-final-pendencias é Nav2 e docas primeiro (B1, A2), depois um robô fazendo a missão inteira, depois três, depois a busca boa (C e D).

---

## 9. Uma rodada real, passo a passo

Resposta direta: uma rodada real é o que o código prescreve do comando de início até os três robôs acoplados, em 600 s. Nenhuma rodada completa rodou nos robôs físicos; esta é a sequência esperada, marcada pelo que roda onde, com os pontos em que o laboratório já difere da simulação [código] [pendente H1].

Preparação, antes do cronômetro:
1. No PC, `./scripts/lab.sh robot1 robot2 robot3` abre o container `isac-lab` com o Discovery Server de cada robô. Os IPs vêm de `scripts/robos.sh`.
2. Em cada robô, câmera carregada com `ep30` (`implantar_visao.sh`) e `no_camera.py` rodando na Raspberry, com o namespace do robô.
3. No PC, localização e Nav2 de cada robô (decisão de onde rodam aberta [pendente B1]). O `preparar.sh` confere que cada robô está acoplado, dá a pose da doca ao AMCL e ativa o Nav2; ele recusa rodar com doca provisória [pendente A2 e A4].
4. No PC, a LLM no ar (`scripts/llm.sh`) e o coordenador no container.

Linha do tempo da rodada:
1. t=0, o operador dá o pedido. PC: `llm.interpretar_pedido` devolve ids do catálogo (garrafa, bola, cubo, urso); `criar_missao` calcula as distâncias pelo mapa; `iniciar()` marca o instante zero. A cor da garrafa vai no `/missao/estado`, que a rede Wi-Fi leva aos três `no_camera.py`.
2. Saída das docas. PC: como as docas estão a menos de `docas_vizinhas` (3 m), os robôs desacoplam um por vez. Create 3: executa `Undock` e o robô se afasta 1,2 m. A Raspberry só repassa as ações pela rede.
3. Primeira consulta à LLM. PC: ela recebe MISSAO e ESTADO e normalmente responde `seguir_plano`; o `Ciclo` expande nas rotas do planejador e valida. Enquanto isso, os robôs que já saíram escolhem pontos pela regra local.
4. Busca. PC: o `Ciclo` manda `NavigateToPose` ao Nav2 de cada robô. Raspberry: lê o lidar e a Create 3 (odometria). Câmera: a cada quadro roda o YOLO no chip Myriad X. Ao chegar a cada ponto, o robô deveria olhar em volta (~10 s por volta, a medir) [pendente C6].
5. Detecção. Câmera: envia caixas e a imagem de passagem à Raspberry a cerca de 10 por segundo. Raspberry: o `no_camera.py` descarta classes e confianças baixas, confere a cor da garrafa, projeta a base da caixa no chão e leva o ponto ao frame `map` pelo TF do instante da foto. Com 3 quadros seguidos, a até 2 m, publica `{robo, objeto, x, y, confianca}` em `/missao/observacao`. Só esse JSON atravessa o Wi-Fi.
6. Localizado. PC: `Missao.observar` põe o objeto em `localizado`, guarda o relato e o motivo entra na fila de consultas; a LLM, com timeout de 60 s e reserva em 25 s, designa outro robô como verificador (`escolher_verificador`).
7. Confirmação. PC: o `Ciclo` manda o verificador navegar até a pose de verificação, com visada para o objeto, e espera até 10 s a observação. Câmera e Raspberry do verificador: repetem o passo 5 com o erro do próprio AMCL. Se a observação vier a 0,5 m ou menos do relato, o objeto vira `concluido`; a mais, `divergente`; sem observação, volta a `localizado` e o verificador é marcado como "falhou". Os outros dois robôs seguem buscando.
8. Ordens do operador, se houver. PC: `falar` (no laboratório, hoje só dentro do `isac-lab`, porque o `scripts/falar.sh` confere o container `isac-sim` e sai com "Simulação fora do ar") publica em `/missao/comando`; o `Ciclo` obedece sem LLM e a LLM replaneja os outros. Decisão do Roberto em 09/12: o `falar.sh` passará a aceitar os dois containers, `isac-sim` e `isac-lab`; a implementação ainda não foi feita [pendente E11].
9. Retorno. PC: com todos os objetos concluídos (ou por ordem do operador; por prazo está desligado [pendente E3]), o `Ciclo` manda cada robô à pose de aproximação da doca. Os robôs voltam em fila, um acopla por vez (docas coladas). Create 3: executa `Dock`; falha leva a até 3 tentativas.
10. Fim. PC: quando os três estão `acoplado`, o `fim` é registrado com `valido: true` se o tempo restante é de 0 ou mais. Se o coordenador cair no meio, o vigia de cada robô (processo no PC, subido pelo `rodada.sh`) assume a volta depois de duas checagens de 15 s (30 s) sem `/missao/estado`, ou já na primeira se o prazo encostar [código; derrubar o coordenador no robô real: pendente E8].

Quem faz o quê, resumido: o PC decide (coordenador, LLM, validação e, hoje, provavelmente Nav2); a Raspberry roda o nó de visão e o vigia; a câmera detecta; a Create 3 move, desacopla e acopla. Efeito prático: o tempo de uma rodada real depende de itens ainda não medidos (velocidade de 0,2 m/s, acoplar em 40 s, volta em cada ponto, margem de 60 s).

---

## 10. Glossário de siglas

- HSV: espaço de cor com matiz (cor), saturação e valor (brilho); usado para conferir se a caixa tem a cor pedida.
- AMCL: localização probabilística de Monte Carlo adaptativa, que estima a pose do robô no mapa comparando o lidar com o mapa.
- TF: biblioteca do ROS que mantém a árvore de transformações entre frames (câmera, `base_footprint`, `map`) com carimbo de tempo.
- DDS: padrão de comunicação por publicação e assinatura sobre o qual o ROS 2 é construído.
- Discovery Server: servidor do Fast DDS que centraliza a descoberta entre nós; no TurtleBot 4 roda no próprio robô, porta 11811.
- RVC2: geração de chips Myriad X da Luxonis, usada na OAK-D-PRO, para a qual o modelo é compilado.
- blob: arquivo da rede neural compilado para o chip da câmera (`.blob`).
- shaves: núcleos vetoriais do Myriad X; o modelo é compilado para usar 6.
- strip_optimizer: função do Ultralytics que remove o estado do otimizador do checkpoint e guarda os pesos em meia precisão.
- EMA: média móvel exponencial dos pesos durante o treino, que costuma generalizar melhor que o último passo.
- mAP: precisão média por classe, calculada sobre vários limiares de sobreposição; mede a qualidade do detector.
- Nav2: pilha de navegação do ROS 2 (planejador de rota, controle e costmaps).
- SLAM: mapeamento e localização simultâneos; usado no laboratório para gerar o mapa com o `slam_toolbox`.
- Horizonte: linha da imagem, em pixels, onde o plano do chão chega ao infinito; depende da inclinação da câmera e entra na fórmula da distância. Parâmetro `horizonte` do `no_camera.py`, por robô.
- USB over-current: proteção que corta a energia de uma porta USB quando o consumo passa do limite; é o que derrubou a câmera com rede e profundidade ligadas.
- YOLO: família de detectores de objetos de passada única; o YOLO11n é a versão menor da geração 11.
- COCO: conjunto de dados com 80 classes usado para o pré-treino do YOLO.
- OAK-D-PRO: câmera da Luxonis com RGB, par estéreo e chip Myriad X que executa a rede neural.
- Create 3: base móvel da iRobot do TurtleBot 4, que cuida de rodas, odometria e doca.
- Raspberry Pi: computador de bordo do TurtleBot 4, que roda o ROS 2 e, aqui, o nó de visão e o vigia.
- Namespace: prefixo de nomes do ROS 2 que separa os robôs.
- DHCP: serviço do roteador que entrega IPs por empréstimo; por isso os IPs dos robôs mudam.
- SSH: acesso remoto por terminal; usado para copiar arquivos e carregar o modelo.
- Pinhole: modelo de câmera em que a posição na imagem depende da distância por semelhança de triângulos.
- Frame: sistema de coordenadas do ROS 2 (por exemplo `map` e `base_footprint`).
- Yaw: ângulo de giro em torno do eixo vertical.
- Pass-through: imagem exata em que a rede neural olhou, reenviada pela câmera junto às caixas.
- Fine-tuning: continuar o treino de um modelo já treinado com dados novos; foi como o cubo entrou.
- `freeze`: número de camadas congeladas no ajuste; `freeze=11` e `freeze=23` são as duas versões do treino.
- NTP: protocolo de acerto de relógio pela rede; o notebook não tem serviço instalado.
- k-means: algoritmo de agrupamento usado para dividir os pontos de busca em áreas.
- jsonl: arquivo com um JSON por linha, o formato dos registros da missão.
- Hugging Face: repositório onde o modelo está publicado.

---

## 11. Estrutura de pastas do projeto

Resposta direta: a raiz do projeto separa o que roda (`missao/`, `visao/`, `sim/`, `scripts/`), o que configura o ambiente (`docker/`, `config/`), os dados fixos (`mapas/`, `contexto/`), o treino do modelo (`treino_visao/`) e a documentação (`docs/`). Cada pasta de código tem um `README.md` com uma linha por arquivo.

- `config/`: arquivos de configuração do ambiente, fora da missão: `cyclonedds-sim.xml` (rede DDS da simulação), `rotas-maze.json` (rotas da patrulha do `maze`) e `slam-lab.yaml` (cópia do `slam.yaml` do TurtleBot 4 com `minimum_travel_distance` e `minimum_travel_heading` em 0,2, porque com 0,0 o SLAM acumulou fila e o mapa parou de crescer em 07/12).
- `contexto/`: o enunciado do desafio (`enunciado-desafio.png`), a análise geral e as referências em `.md` e `.docx`. É o ponto de partida; não muda.
- `docker/`: a receita do ambiente (Dockerfile, ROS 2 Humble e Gazebo Fortress) e dois patches da simulação (`create3-sensors.patch`, `simulacao-frota.patch`). A imagem se constrói com `scripts/build.sh` e se chama `isac-tb4:humble`.
- `docs/`: toda a documentação em Markdown. Arquivos soltos: `README.md` (sumário), `guia-de-leitura.md`, `roberto_sugestoes.md` e os estudos `estudo_equipe_t7_humano.md` (simulação) e este, `estudo_task_real.md`. Subpastas:
  - `docs/entregas/`: o que entregar e o que falta: `entrega-1-relatorio.md`, `semana-1-plano-e-diario.md` e `entrega-final-pendencias.md`, a lista viva com os ids A a I.
  - `docs/guias/`: passo a passo na ordem de uso: `1-ambiente-docker.md`, `2-gazebo-e-video.md`, `3-navegacao-um-robo.md`, `4-patrulha-e-llm.md`, `5-frota-simulada.md`, `6-coordenacao-ensaio-dia-4.md`, `como-rodar-simulacao.md` e `como-rodar-real.md` (a missão completa na simulação e no laboratório).
  - `docs/laboratorio/`: robôs físicos: `um-robo-no-laboratorio.md`, `rede-e-docas-da-frota.md` (rede, câmera, energia da USB), `mapa-do-laboratorio.md`, `docas-no-mapa.md` e `pc-do-laboratorio.md` (ASUS NUC 14 Pro, Intel Core Ultra 7 155H, 15 GiB de RAM, GPU Intel Arc, sem NVIDIA).
  - `docs/referencias/`: fontes externas: `analise-das-fontes.md`, `roberto-e-vidal.md` e `trabalhar-com-codex.md`.
  - `docs/registros/`: fotografias datadas, que não se editam depois. Cada uma vive em arquivo ou pasta com a data no nome: balanço da orquestração e lacunas da simulação (01/12), spec de visão e ordem (01/12), revisão de visão, ordens e docas (02/12), testes de objetos de visão (02/12), setores do mapa (07/12) e ronda e visão (09/12, com o estudo de alcance e de olhar em volta).
  - `docs/sistema/`: como a missão funciona hoje: `arquitetura.md` (com `arquitetura.png` e `.svg`), `missao-completa.md`, `vida-de-uma-rodada.md`, `visao.md` (visão na simulação), `registro-e-supervisao.md`, `requisitos-do-enunciado.md` e `glossario.md`.
- `mapas/`: mapas do laboratório em par `.yaml` mais `.pgm`, formato do `map_server` do Nav2. `lab_final_editado` é o mapa da missão (cópia do `lab_final` com parede virtual no limite do corredor); `lab_final` é o original do SLAM (cerca de 37 por 17 m, robot2, 07/12) e não se edita; `mapa_lab_novo` é o antigo, só histórico; `pontos_doca.md` guarda as docas provisórias de 08/12. O mapa editado vem de `missao/editar_mapa.py` com `missao/config/lab-edicoes.yaml`.
- `missao/`: o sistema da missão, o mesmo código para simulação e laboratório; muda só o YAML de `config/`. Nós ROS: `coordenador.py`, `vigia.py`, `percepcao_camera.py`, `percepcao_simulada.py` e `falar.py`. Lógica sem ROS: `logica.py`, `ciclo.py`, `orquestrador.py`, `ordem.py`, `llm.py`, `mapa.py`, `detectores.py`, `medir_detector.py` e `config.py`. Ferramentas: `rodada.sh`, `preparar.sh`, `avaliar.py`, `gerar_pontos.py`, `editar_mapa.py`, `testar_docas.sh` e `testar_llm.py`. Testes: `test_*.py`, rodados com `pytest` no container. `config/` guarda os YAML: `maze.yaml` e derivados (simulação) e `lab.yaml`, `lab-edicoes.yaml` e `lab-pontos.yaml` (laboratório).
- `scripts/`: comandos do host, rodados da raiz. Simulação: `subir.sh`, `rodada.sh`, `falar.sh`, `estado.sh`, `descer.sh`, `llm.sh` e `baixar_visao.sh`. Ambiente: `build.sh`, `check.sh` e `sim.sh`. Laboratório: `lab.sh` (terminal no `isac-lab`), `robos.sh` (tabela de IPs e de horizontes por robô, só lida por outros scripts) e `implantar_visao.sh` (modelo e nó de visão para a Raspberry). Utilitários: `marcar_mapa.py`, `pose_atual.py`, `capturar_janela.py` e `patrulha.py`.
- `sim/`: o que a simulação acrescenta aos pacotes oficiais: `sim.launch.py` (frota com namespaces), `esperar_robo.py`, `retomar_nav2.py`, `coordenar.py` e `preparar_coordenacao.sh` (ensaio do dia 4) e as configurações do RViz (`frota.rviz`, `frota-visao.rviz`, `mapa-lab.rviz`, `localizacao-lab.rviz`, `camera-mapa.rviz`). Os `.rviz` com `lab` no nome servem aos robôs físicos.
- `treino_visao/`: treino do YOLO11n com o cubo mágico. `como-rodar.md` (webcam, clipes, avaliação, versões dos modelos), `plano.md`, `progresso.md`, `estudo_do_treino.md`; `implementacao/` (scripts de preparo, treino, avaliação e `webcam.py`); `resultados/` (execuções e métricas); `huggingface/README.md` (o mesmo texto publicado no Hugging Face); e as pastas de dados e pesos, que o Git ignora.
- `visao/`: tudo da visão no robô real. `visao.md` (como converter e rodar, medições e decisões), `proximos-passos.md`, `carregar_modelo.sh` (na Raspberry), `no_camera.py` (na Raspberry) e `medir.py` (na Raspberry, mede o que a câmera detecta numa cena parada). O `implantar_visao.sh`, que as usa, fica em `scripts/`.

O que o Git ignora (`.gitignore`) e por quê:
- `logs/`: os registros `.jsonl` de cada rodada. Cada máquina gera os seus.
- `.cache/`: pesos do YOLOE e modelos baixados por `baixar_visao.sh`, recriáveis.
- `treino_visao/dados/`: fotos, clipes e conjuntos de treino (pesados e pessoais).
- `treino_visao/pesos/`: os `.pt` (e `.blob` e `.json` em `pesos/oakd/`); o `*.pt` é ignorado em qualquer pasta. Os modelos estão no Hugging Face e se baixam de novo.
- `treino_visao/**/runs/`, `treino_visao/**/*.mp4` e `treino_visao/resultados/listas/`: saídas de treino e vídeos.
- `mapas/*.posegraph` e `mapas/*.data`: o estado do SLAM (cerca de 25 MB), que fica só no PC do laboratório e permite continuar o mesmo mapa.
- Ambientes e caches: `.venv/`, `build/`, `install/`, `log/`, `__pycache__/` e `.pytest_cache/`.
- Segredos e rascunhos: `.env` e `.env.*` (menos `.env.example`) e `ref_arquitetura.jpeg`.

Efeito prático: para reproduzir o robô real num computador novo, o clone traz o código, os mapas e a documentação; faltam `logs/`, os pesos e os dados, que se baixam do Hugging Face ou se geram de novo, e os IPs dos robôs, que se confirmam em `scripts/robos.sh`.
