# Sugestões de Roberto para a fase 2: LLM, visão e HSV

Registro de 05/12/2026. Junta um levantamento feito sem rodar nada (pesquisa na web, leitura do código e dos registros do projeto) e as conclusões da conversa que veio depois. **Nada aqui foi medido por nós**, salvo os números marcados como "medido" e tirados dos nossos registros. São propostas para testar no laboratório, com o critério de cada teste.

Situação de partida:
- A fase 1 (simulação) funcionou. O gargalo foi a máquina dividida entre Gazebo, LLM e YOLOE: com a simulação aberta, a decisão da LLM passou de 4,9 s para 13–18 s (mediana medida em 02/12), e o YOLOE chegou a 3 s por quadro.
- A fase 2 vai para os robôs reais. O time decidiu (escopo nosso, não exigência do enunciado) rodar a visão em cada robô, para tirar carga do PC e não mandar imagem pelo Wi-Fi.
- O modelo atual é o **Qwen3.5-4B** Q4_K_M no `llama-server` (`scripts/llm.sh`), com saída presa por JSON schema. Outro time usa o Qwen3 0.6B.
- Os objetos da prova estão em [requisitos do enunciado](sistema/requisitos-do-enunciado.md#objetos-da-prova-no-mundo-real-informados-em-05122026): bola de vôlei, garrafinha de cor definida na hora, cubo mágico e um urso de pelúcia de forma e cor desconhecidas.

Termos usados abaixo:
- **Raspberry (Pi):** a Raspberry Pi 4 de 4 GB do TurtleBot 4, o computador do robô (Ubuntu, ROS 2, driver da câmera, lidar, Discovery Server). O robô tem mais dois processadores: o da base Create 3 (odometria, doca) e o **Myriad X** dentro da câmera OAK-D-Pro, dedicado a redes neurais.
- **Prefill:** a fase em que a LLM processa os tokens do prompt antes de gerar o primeiro token da resposta.
- **COCO:** o dataset Microsoft COCO 2017, ~118 mil imagens de treino rotuladas em 80 classes. Os pesos prontos da Ultralytics (`yolo11n.pt`, `yolov8n.pt`) foram treinados nele.

## 1. Latência da LLM sem trocar o modelo

### O que custa tempo

Cada decisão manda ~500–950 tokens novos e recebe 40–70 tokens de JSON. Antes de gerar, o modelo calcula, para cada token de entrada e em cada camada, os vetores de atenção (chaves e valores). O conjunto deles é o **KV cache**, e o tempo desse cálculo cresce quase linearmente com o número de tokens novos. Na CPU, ~45 tokens/s (medido): 900 tokens são ~20 s antes do primeiro token de resposta. O contexto enxuto de 02/12 cortou de 954 para 516 tokens novos e levou a decisão de 8,2 s para 4,9 s na GPU (medido). **O gargalo é a entrada, não a saída.**

### Como o cache de prefixo funciona hoje

O `llama-server` guarda o KV cache do último prompt de cada slot. Num pedido novo, compara os tokens um a um com os do anterior, reaproveita tudo até a primeira diferença e recalcula tudo dali em diante. O prompt tem três partes: `SISTEMA` e `MISSAO`, que são fixas e reaproveitadas, e `ESTADO`.

O `ESTADO` (`orquestrador.contexto`, em [`missao/orquestrador.py`](../missao/orquestrador.py)) começa com `tempo_restante_s`, que muda a cada consulta. Logo, **o `ESTADO` inteiro é recalculado sempre**, inclusive as partes que não mudaram.

### As alavancas, da maior para a menor

| Técnica | Mecanismo | Efeito esperado | Risco para a qualidade |
| --- | --- | --- | --- |
| **1. Cortar tokens do `ESTADO`** | Menos tokens novos dão prefill proporcionalmente menor. Primeiro medir quanto pesa cada campo pelo endpoint `POST /tokenize` do `llama-server`. `plano_sugerido` e `robos` são os suspeitos | O maior | Nenhum, se o campo cortado não era usado pela LLM. Conferir no avaliador |
| **2. Campos estáveis antes dos voláteis** | O prefixo reaproveitado vai até o primeiro campo que mudou. Ordem proposta: `areas_sem_visita` e `objetos` primeiro; `robos`, `tempo_restante_s` e `motivos` no fim | Pequeno a médio: só ganha a parte que de fato não mudou entre duas consultas | Zero: muda só a ordem das chaves |
| **3. `--cache-reuse 64–256`** no `llm.sh` (hoje 0, desligado) | Depois da primeira diferença, procura trechos de ≥ N tokens iguais ao prompt anterior e os reaproveita, reposicionando o KV cache | Ajuda quando um campo do meio muda e o resto não. Complementa a técnica 2 | Zero em princípio; medir |
| **4. Menos consultas** | A revisão periódica (`REVISAO_PERIODICA`, 60 s em `ciclo.py`) consulta mesmo sem mudança relevante | Cada consulta evitada libera o slot para as que importam: achado, confirmação, ordem | Baixo: pular a revisão se nada mudou desde a última |
| **5. `-ub 1024`** (padrão 512) | Tamanho do lote que a GPU processa por passada no prefill. Com ~950 tokens, são duas passadas | Incerto na iGPU. Medir com `llama-bench -p 1024 -ub 512,1024` | Nenhum; usa um pouco mais de memória |
| **6. Aliviar a máquina na simulação** | A diferença entre 4,9 s e 13–18 s é disputa de CPU e GPU | Trocar o YOLOE-11s (~22,7 GFLOPs por quadro) por um YOLO nano (~8,7) libera recurso para a LLM | Ver a seção 5: depende de o nano reconhecer os objetos do Gazebo |

Não recomendados:
- **Speculative decoding:** um modelo menor propõe tokens e o grande confere. Acelera a geração, e o nosso gargalo é o prefill. Com a saída presa por gramática, a taxa de aceitação também cai.
- **Mandar o estado como diferença em relação ao anterior:** cada consulta é independente, sem histórico de conversa. O modelo receberia só o que mudou, sem o estado completo. Para ele ter a base, seria preciso manter o histórico, e o contexto cresceria a cada consulta: o efeito contrário.
- **KV cache quantizado (`-ctk q8_0`):** economiza memória, mas não há dado de ganho de velocidade. Só se faltar RAM.

### Como testar sem perder qualidade

Uma técnica por vez, sempre com o mesmo modelo, comparando antes e depois:
1. `python3 missao/testar_llm.py missao/config/maze.yaml`: tem que continuar 10/10.
2. `python3 missao/avaliar.py missao/config/maze.yaml --cenarios 8 --estrategias plano llm --atraso-llm 12 --pista`: objetos e cobertura iguais ou melhores, recusas iguais ou menores.
3. A latência (`segundos` no registro) numa rodada no Gazebo.

## 2. Plano B da simulação: modelo menor

### Escolha

| Ordem | Modelo | Por quê | Dados publicados |
| --- | --- | --- | --- |
| 1º | **Qwen3.5-2B** Q4_K_M | Mesma família do atual: tokenizer, template e `enable_thinking: false` iguais. Troca só `ISAC_LLM_MODELO`; prompt e esquema não mudam. Com metade dos parâmetros, o prefill deve ser ~2x mais rápido (estimativa, proporcional ao tamanho) | BFCL-V4 43,6 (4B: 50,3); IFEval 78,6 (4B: 89,8) |
| 2º | Qwen3-1.7B | Se o 2B errar demais: tem o melhor tool use publicado entre os pequenos | BFCL-v3 56,6, em versão do benchmark diferente, sem comparação direta com o V4 |
| Referência | Qwen3 0.6B | Só para comparar com o outro time. Deve servir para interpretar o pedido, não para orquestrar | IFEval do Qwen3.5-0.8B: 44; Multi-IF do Qwen3 0.6B: 36,1 |

O BFCL (Berkeley Function Calling Leaderboard) mede chamada de ferramentas; o IFEval mede seguir instruções escritas. Fontes no fim.

### A ideia central: regra no esquema, não no prompt

O 2B cai mais justamente no IFEval: de 89,8 para 78,6. Ele segue pior o que está **escrito** no prompt.

A saída presa por JSON schema não depende do modelo. O `llama-server` converte o esquema numa gramática e, a cada token gerado, zera a probabilidade dos tokens que a violariam. **O que está no esquema o modelo não consegue violar, de nenhum tamanho; o que está só no texto do prompt, um modelo pequeno ignora com mais frequência.** Para modelos menores, a melhor opção é mover regras do texto para o esquema.

Hoje o `esquema()` já restringe parte disso: só entram objetos confirmáveis, áreas com pontos e `voltar`/`parar` com comando ou tudo concluído. Mas as listas são **globais**: o enum de `robo` vale para qualquer ação. As três causas de recusa medidas em 02/12 (35 em 135 decisões) estão em regras que ficam só como informação no `ESTADO`:

| Regra | Hoje | No plano B | Recusas por essa causa (02/12) |
| --- | --- | --- | --- |
| Quem localizou não confirma o próprio achado | Campo `pode_confirmar` no `ESTADO` | Para `confirmar`, uma variante do item por objeto, cujo enum de `robo` só tem os robôs de `quem_pode_confirmar` | 13 |
| Área tem que caber no prazo do robô | Campo `areas_que_cabem` no `ESTADO` | Para `planejar` e `buscar`, uma variante por robô, com o enum de `area` e `rota` só com as áreas que cabem para ele | 10 |
| Robô sob ordem do operador não recebe tarefa | Prompt + `validar` | Esse robô sai do enum de `robo` | (parte das restantes) |

Na prática, `items` passa a ser um `anyOf` de variantes, uma por combinação (ação, robô) ou (ação, objeto). Com 3 robôs e até 4 objetos, a gramática continua pequena. O `validar` continua como última barreira. A causa restante, a decisão velha (12 de 35), é efeito da latência e cai com a seção 1.

O que **continua com a LLM**, porque o enunciado pede raciocínio da LLM central (requisito 4):
- interpretar o pedido (classe e cores de cada objeto);
- responder ao operador;
- escolher entre aprovar o plano do planejador (`seguir_plano`) ou desviar por um motivo semântico (pista no pedido, nome do lugar).

O prompt `SISTEMA` pode encolher, porque as regras que viram esquema saem do texto. Isso também corta prefill.

### Critérios de teste (no laboratório)

Rodar primeiro com o 4B e as regras no esquema, para separar o efeito do esquema do efeito do modelo. Depois trocar o modelo.

| Medida | Comando | Passa se |
| --- | --- | --- |
| Pedidos | `ISAC_LLM_MODELO=unsloth/Qwen3.5-2B-GGUF:Q4_K_M ./scripts/llm.sh` (conferir o nome do repositório no Hugging Face), depois `python3 missao/testar_llm.py missao/config/maze.yaml` | ≥ 9/10 (o 4B fez 10/10; o Qwen2.5-1.5B, 8/10) |
| Orquestração | `python3 missao/avaliar.py missao/config/maze.yaml --cenarios 8 --estrategias plano llm --atraso-llm 12 --pista` | Objetos ≥ os da estratégia `plano` sem LLM (3,62) e recusas ≤ 3,9 por cenário (o 4B em 01/12) |
| Latência | Rodada no Gazebo com câmeras, campo `segundos` do registro | Mediana bem abaixo dos 13–18 s do 4B |
| Respostas ao operador | `./scripts/falar.sh` com perguntas de estado durante a rodada | Sem detalhes inventados (o O3 do 4B) |

Se o 2B passar, ele vira o padrão da simulação. Se falhar só na orquestração, testar o Qwen3-1.7B antes de desistir.

## 3. LLM no mundo real

- **Onde roda:** no PC do laboratório. No mundo real não há Gazebo, e com a visão nos robôs também não há YOLOE no PC. Sem disputa, o 4B ficou em 4,9 s por decisão na Radeon 680M (medido). Isso precisa ser medido no PC do laboratório, cuja GPU ainda não foi confirmada.
- **Qwen3.5-9B** (BFCL-V4 66,1, IFEval 91,5) é o maior salto de qualidade da família e ataca as ações recusadas. Fica como opção se o PC tiver RAM ou GPU para ele; não é o caminho principal.
- **GPU Intel no PC:** testar o backend OpenVINO do llama.cpp, que usa o mesmo GGUF. Há um único dado, autorrelatado numa iGPU Intel mais nova (Panther Lake), com prefill de 3,9 a 5x o do Vulkan (2989 contra 770 tokens/s, Qwen2.5-7B). O mesmo backend travou num modelo MoE grande. Na Radeon, o Vulkan continua sendo o caminho.
- **LLM na Raspberry: não.** O Qwen3 0.6B gera ~5 tokens/s numa Pi 4 e não há número de prefill. A Raspberry já está ocupada com o ROS, e o enunciado pede uma LLM central.
- **Modelos do Hugging Face ajustados para chamada de ferramentas** (xLAM-2, Hammer, ToolACE): os benchmarks são antigos ou fracos (xLAM-2-1B: BFCL v4 30,4), e o treino foi em inglês. Com a nossa saída já presa por esquema, o ganho sobre o Qwen3.5 é incerto. Não priorizar.
- **Sem LLM grande:** as técnicas da seção 1 e as regras no esquema da seção 2 valem igual no mundo real.

## 4. Visão: o detector roda na câmera

### Onde rodar

| Onde | YOLO nano | Situação |
| --- | --- | --- |
| **OAK-D-Pro (Myriad X)** | YOLO11n: 28 quadros/s a 416 px, 12,8 a 640 px. YOLOv8n: 31 e 14 | Tabela oficial da Luxonis, melhor caso. Um usuário do fórum mediu metade, e a profundidade estéreo divide o mesmo processador. Mesmo assim sobra muito para 1–2 quadros/s |
| CPU da Raspberry Pi 4 | YOLOv8n NCNN a 640 px: 3,1 quadros/s (~320 ms), só a inferência | Única fonte real para a Pi 4 (Qengineering). Há relatos de Pi 4 do TB4 perto de 100% de CPU com navegação. Benchmarks de Pi 5 são 4–6,5x mais rápidos e não valem para a Pi 4 |
| PC (como hoje) | YOLOE-11s: ~150 ms na bancada; até 3 s com a CPU disputada (medido) | Exige mandar imagem dos três robôs pelo Wi-Fi |

**Proposta:** o detector roda na OAK-D. O nó oficial `depthai_ros_driver`, que o TurtleBot 4 já usa para a câmera, faz detecção espacial: devolve a caixa do objeto e o XYZ calculado pela profundidade dentro da própria câmera. A Raspberry não gasta CPU com inferência, e nenhuma imagem precisa ir pelo Wi-Fi.

### YOLOE e YOLO-World não servem na OAK-D-Pro

A Luxonis só publica esses modelos de vocabulário aberto para a câmera mais nova (OAK 4, RVC4). Para o Myriad X (RVC2) não há relato de conversão bem-sucedida nem de falha. O processador só aceita os operadores oficiais, e a rede do YOLOE recebe embeddings de texto como segunda entrada. Com os quatro objetos definidos, um detector de **classes fixas** basta, e ele converte para RVC2 pelo caminho já documentado.

### Arquitetura que isso desenha

| Peça | Onde roda | O que faz |
| --- | --- | --- |
| YOLO nano com 4 classes + profundidade | OAK-D de cada robô | Caixa, classe, confiança e XYZ no frame da câmera |
| Nó pequeno de visão | Raspberry de cada robô | Junta a detecção com o horário da imagem; HSV no recorte (seção 5); publica classe, confiança, XYZ, fração de cor e assinatura de cor |
| `percepcao_camera.py`, enxuto | PC | TF até o `map` (com a ancoragem no `odom` que já existe), filtro de tamanho mínimo, contrato `/missao/observacao` igual |
| Coordenador, Nav2, AMCL, LLM | PC | Sem mudança |

O coordenador não muda, porque o contrato de `/missao/observacao` é o mesmo. O `yolo_ros` (mgonzs13) roda ONNX na CPU ou GPU de quem o executa, não no Myriad X; só faria sentido se a visão ficasse no PC.

**Primeiro teste (~1 h):** converter um YOLOv8n ou YOLO11n do COCO para RVC2 (Luxonis HubAI ou `modelconverter`) e medir no robô os quadros/s com a profundidade ligada e a CPU da Raspberry com o bringup padrão. Ao mesmo tempo, conferir qual versão do `depthai_ros_driver` está instalada. Esse teste confirma ou derruba a arquitetura inteira.

## 5. HSV: em todos os objetos, na Raspberry

### Para todos, guiado pelo pedido

A regra é **conferir a cor que o pedido disser, para qualquer classe**. Não é "HSV na garrafa": se a rodada disser "urso marrom" ou "bola azul e amarela", essa cor tem que ser conferida. Pôr a cor no texto do detector não basta; foi o que fez a mochila vermelha virar extintor na simulação.

- **Cada cor citada:** a fração dos pixels do recorte nessa faixa de matiz tem que passar de um mínimo. Com duas cores, as duas precisam aparecer. É o que o `yoloe_hsv` já faz, generalizado para várias cores.
- **Sem cor no pedido:** não filtra, mas registra a **assinatura de cor** do recorte (histograma de matiz). Na confirmação, o segundo robô deve ver uma assinatura compatível com a do primeiro. É uma checagem a mais que não depende de classe.
- **Caixa em vez de máscara:** um nano de detecção dá só a caixa, que inclui fundo e dilui a fração de cor. Há duas saídas: usar o recorte central da caixa, ou testar se o `yolo11n-seg` converte para RVC2. Os limiares atuais foram calibrados com máscara e terão que ser refeitos.

### Na Raspberry

A Raspberry já recebe a imagem RGB da OAK-D. Converter um recorte pequeno para HSV e contar pixels custa da ordem de 1 ms; é estimativa, não medida, e precisa ser medida com um recorte real. Fazer no PC obrigaria a mandar imagem pelo Wi-Fi, que é o que se quer evitar.

## 6. Fine-tuning do detector

### Por que é necessário

O `yolo11n.pt` pronto foi treinado no COCO. A última camada da rede tem exatamente 80 saídas, uma por classe do COCO, e o modelo só consegue responder com uma delas. Ele generaliza para **exemplares novos de classes que conhece** (uma garrafa que nunca viu), mas não para **classes novas**. "Cubo mágico" não está entre as 80, nem no LVIS (só "cube/square block"), nem no Open Images.

Fine-tuning é continuar o treino a partir desses pesos, com uma camada de saída nova para as nossas classes e imagens rotuladas delas. As camadas anteriores já sabem extrair bordas, texturas e formas, e são reaproveitadas. Por isso bastam centenas de imagens, e não as ~118 mil do COCO.

### Para quais objetos

| Objeto | Classe COCO | Precisa de fine-tune? |
| --- | --- | --- |
| Cubo mágico | Nenhuma | **Sim.** Sem fine-tune, só com YOLOE no PC |
| Bola de vôlei | `sports ball` (id 32), uma classe só para qualquer bola | Recomendado: com outras bolas como distrator, uma classe `volleyball` própria evita confusão |
| Garrafinha | `bottle` (id 39) | Não, em princípio; entra no treino pelo motivo abaixo |
| Urso de pelúcia | `teddy bear` (id 77) | Não, em princípio; entra no treino pelo motivo abaixo |

As quatro classes são treinadas **juntas**. Treinar só com fotos do cubo faz o modelo esquecer as outras classes, o que se chama *esquecimento catastrófico*: os pesos se ajustam só aos exemplos novos. O treino também ajusta o modelo ao domínio real: imagens da OAK-D, luz do laboratório, objetos pequenos.

Antes de treinar, vale medir o que o COCO puro já acerta com fotos reais da OAK-D. Se garrafa e urso forem bem, o fine-tune é obrigatório só por causa do cubo.

### Como faríamos

1. **Dados:**
   - cubo: datasets do Roboflow Universe (há de 300 a 700 imagens; conferir licença e qualidade dos rótulos);
   - garrafa e urso: imagens dessas classes no COCO, com garrafas de várias cores e ursos de várias formas;
   - bola de vôlei: a classe "Volleyball (Ball)" do Open Images, ou fotos próprias;
   - fotos próprias com a OAK-D no laboratório, ~100–200 por objeto, de 0,5 a 2 m, em ângulos e iluminações variados, com oclusão parcial;
   - imagens **sem alvo** e com distratores (mochila, outras bolas, caixas), para o modelo aprender a não responder.
2. **Rótulos:** Roboflow, CVAT ou Label Studio. Uma primeira passada automática com YOLOE ("rubik's cube") ou com o modelo COCO, corrigida à mão.
3. **Treino** numa GPU gratuita (Kaggle ou Colab; não temos NVIDIA local):

   ```bash
   yolo train model=yolo11n.pt data=isac4.yaml imgsz=640 epochs=100 hsv_h=0.1
   ```

   O `hsv_h` alto varia o matiz das imagens no treino. A classe passa a não depender da cor, e isso é o que queremos, porque a cor é trabalho do HSV (seção 5). O tempo de treino de um nano com ~2 mil imagens é estimativa (minutos a poucas horas), não medido.
4. **Validação** com fotos do laboratório que não entraram no treino (outro dia, outras posições): acerto por classe e por distância, e falsos positivos nos distratores.
5. **Conversão para RVC2** (FP16) uma única vez. Entre rodadas muda só a cor esperada, que é parâmetro do HSV, não do modelo.

**Alternativa sem fine-tune:** COCO puro na OAK-D para bola, garrafa e urso, e YOLOE no PC só para o cubo. Isso exige mandar recortes ou quadros para o PC.

## 7. Evitar regra específica de uma classe

O sistema não deve ser desenhado em torno de um objeto conhecido. Onde isso aparece hoje:

| Parte | O que ficou específico | Regra genérica |
| --- | --- | --- |
| **Alcance de 2 m** | Calculado para um objeto de 30 cm, que ocupa ~69/d pixels de altura na imagem de preview 320×240 | Ver a tabela abaixo |
| Interpretação do pedido | `interpretar_pedido` escolhe ids de um catálogo fechado | Extrair classe e cores de qualquer descrição; o catálogo só traduz a classe para o detector |
| Detector de 4 classes | Um detector fechado força o que vê numa das 4 classes: uma mochila pode virar urso | Imagens sem alvo e distratores no treino; HSV e confirmação por outro robô como filtros |
| Fine-tune | Treinar só com a garrafa e o urso do laboratório faz o modelo decorar aquela unidade | Instâncias variadas (seção 6) |
| Limiares de cor | Calibrados no Gazebo (vermelho a partir de V 25, porque os modelos do Fuel renderizam escuros) | Recalibrar com quadros reais da OAK-D na luz do laboratório, por cor e não por objeto |
| Limiar de confiança | A pesquisa sugeriu um limiar mais baixo só para o urso | Um limiar único até haver medição que justifique outro |
| Prompt da LLM | Exemplos citam hidrante e extintor | Exemplos genéricos |

**O alcance com objeto pequeno.** Altura em pixels na imagem de preview (240 px de altura, ~55° na vertical): 240 × tamanho / (2 × d × tan 27,5°).

| Objeto | 0,5 m | 1 m | 2 m |
| --- | --- | --- | --- |
| Objeto de 30 cm (base do cálculo atual) | 138 px | 69 px | 35 px |
| Bola de vôlei (~21 cm) | 97 px | 48 px | 24 px |
| **Cubo mágico (~5,7 cm)** | 26 px | 13 px | **7 px** |

O COCO chama de "pequeno" o objeto com menos de 32×32 px de área, e é onde os modelos nano têm a pior precisão. A 2 m, o cubo tem 7 px: não será detectado.

A regra genérica tem duas partes:
- **Filtro:** descartar detecções pelo tamanho mínimo da caixa em pixels, e não pela distância.
- **Planejador:** espaçar os pontos de observação pelo alcance do menor objeto pedido.

Também vale alimentar a rede com uma resolução maior que o preview. A OAK-D-Pro tem sensor de 12 MP, e dobrar a resolução dobra os pixels do cubo. **Medir com o cubo real a quantos metros ele é detectado.**

## 8. Ordem sugerida de testes

1. **Conversão para RVC2** e quadros/s no robô (seção 4). Decide a arquitetura.
2. **Fotos dos quatro objetos com a OAK-D:** o que o COCO puro acerta, e a distância máxima de detecção do cubo (seção 7).
3. **Latência sem trocar o modelo,** técnica por técnica, com os critérios da seção 1.
4. **Regras no esquema com o 4B,** depois o **Qwen3.5-2B** (seção 2).
5. **LLM no PC do laboratório:** `llama-bench` com 4B (e 9B, se couber; OpenVINO, se a GPU for Intel) e os mesmos scripts.
6. **Fine-tune** das 4 classes (seção 6), se o passo 2 confirmar a necessidade.

## Verificado e não verificado

- **Medido por nós (registros do projeto):** as latências da LLM (4,9 s sem Gazebo, 13–18 s com), os ~45 tokens/s de prefill na CPU, o corte de 954 para 516 tokens, os 10/10 do 4B, as 35 recusas em 135 decisões e os tempos do YOLOE.
- **De fonte externa, não medido por nós:** os BFCL e IFEval (model cards), os quadros/s da OAK-D (Luxonis) e da Pi 4 (Qengineering), o ganho do OpenVINO (relato único), os ids do COCO.
- **Estimativa:** o ganho de ~2x de prefill do 2B, o custo do HSV na Raspberry, o tempo de treino, o ganho de cada técnica da seção 1 e a avaliação de que o Qwen3 0.6B não orquestra.

## Fontes principais

- Qwen3.5: [Qwen3.5-4B](https://huggingface.co/Qwen/Qwen3.5-4B), [Qwen3.5-0.8B e 2B](https://huggingface.co/Qwen/Qwen3.5-0.8B), [GGUF da unsloth](https://unsloth.ai/docs/models/qwen3.5)
- Qwen3: [relatório técnico](https://arxiv.org/pdf/2505.09388), [Qwen3-4B-Instruct-2507](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507)
- Qwen3 0.6B na Pi 4: [ICCVW 2025, suplemento](https://openaccess.thecvf.com/content/ICCV2025W/AIM/supplemental/Yoon_LiteRT-Optimized_INT8_LLM_ICCVW_2025_supplemental.pdf)
- `llama-server` (cache, `--cache-reuse`, `-ub`): [README](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md); OpenVINO no llama.cpp: [doc](https://github.com/ggml-org/llama.cpp/blob/master/docs/backend/OPENVINO.md), [comparativo](https://github.com/ggml-org/llama.cpp/discussions/23313)
- OAK-D (RVC2), quadros/s de YOLO: [Luxonis RVC2](https://docs.luxonis.com/hardware/platform/rvc/rvc2); Ultralytics e Luxonis: [integração](https://docs.ultralytics.com/integrations/luxonis)
- Pi 4 com YOLOv8n NCNN: [Qengineering](https://github.com/Qengineering/YoloV8-ncnn-Raspberry-Pi-4)
- `yolo_ros`: [mgonzs13/yolo_ros](https://github.com/mgonzs13/yolo_ros)
- Classes: [COCO na Ultralytics](https://raw.githubusercontent.com/ultralytics/ultralytics/main/ultralytics/cfg/datasets/coco.yaml), [LVIS](https://raw.githubusercontent.com/ultralytics/ultralytics/main/ultralytics/cfg/datasets/lvis.yaml), [Open Images](https://storage.googleapis.com/openimages/v6/oidv6-class-descriptions.csv)
- Datasets de cubo: [Rubik Cube V2](https://universe.roboflow.com/swollens-workshop/rubik-cube-v2/model/7), [Rubiks cube detector](https://universe.roboflow.com/ai-minor/rubiks-cube-detector)
- Treino na Ultralytics: [train](https://docs.ultralytics.com/modes/train/)
