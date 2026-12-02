# Testes da visão com objetos reais (YOLOE), 02/12/2026

Branch `feat_visao_objetos`. Design e modos em [visao.md](../../sistema/visao.md). Este relatório é atualizado a cada teste.

| Teste | O quê | Estado |
| --- | --- | --- |
| T0 | Subir a simulação na imagem nova e conferir os objetos do Fuel | aprovado |
| T1 | Bancada: quadros de cada objeto a 1, 1,5 e 2 m, com a verdade no nome | aprovado |
| T2 | Medir `yoloe` e `yoloe_hsv` sobre os quadros | **reprovado**: o YOLOE quase não reconhece os modelos do Fuel |
| T3 | Busca: modelo × entrada × frases; troca da mochila | concluído: `11s`, 640 px e frases longas servem a caixa, cone e extintor; nenhuma mochila é reconhecida |
| T4 | Rodadas completas | R1, R1b (`yoloe_hsv`) e R2 (`hsv`) feitas; `yoloe` e semente 23 adiadas a pedido do usuário |
| T5 | Ordens do operador pelo `falar.sh` (4 requisitos) | **aprovado** na simulação |

Critérios:
- Fase 0 (T1–T3):
  - `yoloe` reconhece cada alvo em ≥ 80% dos quadros a ≤ 2 m;
  - `yoloe_hsv` descarta os distratores de mesma classe;
  - latência p90 ≤ 150 ms com a simulação aberta.
- T4:
  - `yoloe_hsv` conclui 4 de 4, sem concluir a partir de distrator;
  - `hsv` nas primitivas continua 4 de 4.

## Preparação

- **Imagem `isac-tb4:humble`:** reconstruída com torch 2.14.1 CPU, Ultralytics 8.4.225 e numpy 1.26.4. Duas falhas no build, ambas corrigidas no Dockerfile:
  - o import do `cv_bridge` rodava sem o ROS carregado;
  - o pip 22 do Ubuntu instalava o CLIP como "UNKNOWN". A correção foi atualizar o pip.
- **Testes:** os 132 sem simulador passam na imagem nova.
- **`./scripts/baixar_visao.sh`:** baixou os 9 modelos do Fuel e os pesos `yoloe-11s-seg.pt` e `mobileclip_blt.ts`. O YOLOE carrega em 2 s a partir do cache. Latência numa imagem 320×240, sem a simulação: p50 33 ms e p90 35 ms.

## T0. Subir a simulação na imagem nova

**Por quê:** a imagem nova precisa rodar a frota como a antiga, e os modelos do Fuel precisam aparecer em pé, no chão e em escala.

**Como:** `./scripts/descer.sh` e `./scripts/subir.sh --lidar-hz 10 --create3-hz 10 --camera-hz 10`, com o Gazebo e o RViz abertos.

**Tentativa 1 (16:30):** falhou.
- O Gazebo, o RViz e a LLM subiram, mas nenhum dos 3 robôs ficou pronto.
- No log (`logs/sim-20261202-163007.log`), a TF `odom→base_link` estava ausente.
- A simulação e a LLM foram derrubadas a pedido do usuário.

**Diagnóstico:** o servidor do Gazebo travou antes de carregar o mundo.
- Comparado com `logs/sim-20261202-154539.log`, que funcionou:
  - não há "Received world [maze.sdf]" nem `server_console.log` dessa subida;
  - o cliente gráfico repetiu "GUI requesting list of world names" por 3 min;
  - os criadores dos robôs ficaram esperando o mundo, e por isso não houve controladores nem TF `odom`.
- Não há Traceback, ImportError, numpy ou cv2 no log. O servidor (`ign gazebo`, em Ruby e C++) trava antes de qualquer nó Python.
- A máquina vinha de carga alta (load de 15 min em 6,85: build da imagem e teste do YOLOE).

**Tentativa 2 (16:40):** a mesma subida, sem mudança nenhuma, funcionou.
- Os 3 robôs ficaram com AMCL e rodas ativos, e a LLM no ar. Log: `logs/sim-20261202-164009.log`.
- Conclusão: travamento intermitente do servidor do Gazebo na subida, não causado pela imagem nova. Se repetir, `descer.sh` e `subir.sh` de novo.

**Objetos:** `percepcao_simulada.py missao/config/maze.yaml --gazebo --so-alvos`.
- Os 10 objetos (4 alvos e 6 distratores) foram criados em 9 s, a partir do cache do Fuel.
- `ign model -p` confirma a posição do YAML com z = 0.
- [Foto do Gazebo](evidencias/t0-gazebo.png): os robôs nas docas, o cone e um objeto azul apoiados no chão, simulação a 77% do tempo real.
- O cone do Fuel é **branco com faixas laranja-claras**, e não laranja liso: a fração de laranja na máscara deve sair baixa (medir no T2).
- [Foto do RViz](evidencias/t0-rviz.png).

**Resultado T0: aprovado** (com a ressalva da subida intermitente).

## T1. Bancada de captura

**Por quê:** para calcular o acerto, cada quadro precisa ter o objeto e a distância conhecidos. Com os robôs andando na missão, isso não acontece.

**Como:** `bancada.py capturar logs/fase0`, no container. O roteiro:
1. teletransporta os 3 robôs para corredores que não se enxergam, de frente para o leste: robot1 em (−8,5; −5,0), robot2 em (−8,5; 6,0) e robot3 em (−4,0; 0,5). A escolha usou `missao/mapa.py`: 2,8 m livres com folga de 0,45 m e sem linha de visada entre os corredores;
2. cobre os 10 objetos × 3 distâncias = 30 pares em 10 cenas, com 3 objetos por cena, um na frente de cada robô;
3. grava 5 quadros por robô e cena, com o nome `<cena>-<robô>-<objeto>-<distância>-<n>.png`.

**Resultado:** 150 quadros de 320×240, 1,8 MB (~12 KB por quadro), em 2 min 23 s. [Folha de contato](evidencias/t1-quadros.jpg), um quadro por par.
- Os 30 pares foram gravados. A criação da mochila azul a 2 m voltou "NÃO criado", mas o objeto aparece nos quadros: o Gazebo respondeu depois do tempo-limite. Os quadros valem.
- **O que a imagem mostra:**
  - a mochila vermelha e o hidrante ficam bem visíveis;
  - o extintor é fino e vermelho-escuro (~10 px de largura a 2 m);
  - a caixa de papelão é baixa e larga, num marrom-amarelado;
  - o cone de construção tem ~1 m, é branco com faixas salmão e quase não tem laranja;
  - **os cones azul e amarelo (`fruffers`) são miniaturas de ~10 cm**, com 5–15 px. Como distratores, testam pouco: maiores, testariam a confusão de classe que importa;
  - a cadeira tem o assento azul.

**Resultado T1: aprovado.**

## T2. Medição dos modos sobre os quadros

**Por quê:** responder as 4 perguntas da fase 0: o YOLOE reconhece? A cor separa? Os limiares servem? A latência cabe?

**Como:** `bancada.py avaliar logs/fase0`, no container, com a simulação aberta para a latência ser realista. Roda o `yoloe` e o `yoloe_hsv` com os parâmetros do `maze.yaml`.
- **Alvo:** certo se sai só o seu id.
- **Distrator:** certo se não sai nada.

**Resultado** ([tabela completa](evidencias/t2-avaliar.md)):

| | `yoloe` | `yoloe_hsv` |
| --- | --- | --- |
| Alvos certos (mochila, caixa, extintor, cone) | **0 de 60 quadros** | **0 de 60** |
| Distratores sem detecção | 90 de 90 | 90 de 90 |
| Latência (simulação aberta) | p50 57 ms, p90 71 ms | p50 56 ms, p90 67 ms |

A latência cabe na meta. O reconhecimento não: só uma detecção nos 150 quadros, o extintor a 2 m como "cone" (0,40).

**Investigação** (modelo cru, confiança mínima 0,01):
- **O código está certo.** Na foto real da Ultralytics (`bus.jpg`), o mesmo `yoloe-11s-seg` acha `bus` 0,85 e `person` 0,90.
- **É a renderização.** Nos quadros do Gazebo, as respostas foram:
  - mochila vermelha a 1 m: `traffic cone` 0,03 (com as frases descritivas, `chair` 0,11 a 0,42);
  - extintor: no máximo 0,08;
  - caixa: `cardboard box` 0,18 a 640 px, 0 a 320 px; `brown cardboard box` 0,48 no modelo grande;
  - cone de construção: `traffic cone` 0,28 a 0,54.
- O cone também falhava no pipeline porque, a 1 m, ele **toca a borda de cima** da imagem e é descartado pelo filtro de borda.
- **Modelo grande (`yoloe-11l-seg`):** melhora a caixa e o cone, não a mochila nem o extintor, e leva ~180 ms por quadro (3×).

**Resultado T2: reprovado.** O YOLOE com as classes curtas, a 320 px, não reconhece os modelos do Fuel; o critério de 80% fica longe. O T3 deixa de ser ajuste fino e passa a ser uma busca sistemática.

## T3. Busca: modelo × entrada × frases

**Por quê:** saber se alguma combinação de modelo, tamanho de entrada e frase faz o YOLOE enxergar esses modelos, e a que custo de latência, antes de decidir entre mudar o detector e mudar os objetos.

**Como:** `bancada.py grade logs/fase0`, sobre os mesmos 150 quadros, com o YOLOE cru (sem cor nem filtro de borda). As combinações:
- modelo: `11s` e `11l`;
- entrada: 320 e 640 px;
- frases:
  - curtas;
  - curtas com "fire hydrant" e "chair" como classes de descarte;
  - longas, com cor ("red backpack", "brown cardboard box", "orange and white traffic cone").

Para cada combinação: confiança da classe certa nos alvos (mediana e % de quadros ≥ 0,10 e ≥ 0,25), a maior confiança de alvo dada a cada distrator e a latência.

**Resultado** ([tabela completa](evidencias/t3-grade.md); % de quadros com a classe certa ≥ 0,25):

| Combinação | Latência p50 | Caixa | Cone | Extintor | Mochila | Pior distrator |
| --- | --- | --- | --- | --- | --- | --- |
| `11s` curto 320 (o do `maze.yaml`) | 58 ms | 0% | 33% | 0% | 0% | 0,24 (cone amarelo) |
| `11s` curto 640 | 148 ms | 0% | 33% | 0% | 0% | 0,23 (mochila azul) |
| `11s` longo 320 | 56 ms | 33% | 100% | 0% | 0% | 0,09 |
| **`11s` longo 640** | **150 ms** | **100%** | **67%** | **67%** | **0%** | **0,05** |
| `11l` longo 640 | 486 ms | 100% | 0% | 33% | 0% | 0,06 |

- **Frases com cor e descrição, com entrada de 640 px**, resolvem a caixa, o cone e o extintor. Os distratores recebem no máximo 0,05, então a separação é limpa.
  - A cor na frase ajuda o próprio YOLOE. O HSV continua conferindo na máscara.
- **As classes de descarte** ("fire hydrant", "chair") não mudam os alvos e só reduzem um pouco a confiança dos distratores.
- **O modelo grande (`11l`)** não é melhor e custa 3×.
- **A mochila vermelha (`OpenRobotics/JanSport Backpack Red`) nunca é reconhecida**, em nenhuma combinação. A mochila azul escaneada chega no máximo a 0,23 como "backpack". O problema é o modelo 3D, não o detector.
- **Custo de 640 px:** ~150 ms por quadro. Com 3 robôs a 3 quadros/s, isso dá ~1,35 s de CPU por segundo. Pede `taxa_hz` 2 (~0,9 s/s) ou exportar para OpenVINO.

## T3b. Troca da mochila

**Por quê:** a mochila é o único alvo que nenhuma combinação reconhece.

**Como:** baixar outras mochilas do Fuel e colocar cada uma na frente dos 3 robôs ao mesmo tempo, a 1, 1,5 e 2 m. Depois, medir com a mesma busca (`bancada.py mochilas`).

**Resultado** ([folha de contato](evidencias/t3b-mochilas.jpg); % de quadros com "backpack" ou "red backpack" ≥ 0,25, modelo `11s`):

| Mochila do Fuel | Tipo | Melhor mediana | ≥ 0,25 |
| --- | --- | --- | --- |
| `OpenRobotics/Backpack` (SubT), vermelha | malha 3D | 0,00 | 0% |
| `Olive_Kids_Birdie`, estampada | escaneada | 0,00 | 0% |
| `Olive_Kids_Trains`, estampada | escaneada | 0,11 | 0% |
| `Jansport` azul | escaneada | 0,03 | 0% |
| `JanSport Backpack Red` (a do T2) | malha 3D | 0,00 | 0% |

Mochila em pé, vista de lado ou de trás a 1–2 m, não é reconhecida pelo YOLOE-11s nesta renderização, seja malha 3D ou escaneada.

**Outros objetos do mundo** (mesmos quadros do T1, `11s`):

| Objeto | Frase | 320 px | 640 px |
| --- | --- | --- | --- |
| Hidrante (`OpenRobotics/Fire hydrant`) | "red fire hydrant" | mediana **0,91**, 100% | 0,93, 100% |
| Cadeira (`OpenRobotics/Chair`) | "chair" | 0,43, 67% | 0,36, 67% |
| Caixa vermelha primitiva | "brown cardboard box" | 0,00 | 0,00 |

O hidrante é o objeto mais bem reconhecido de todos. A caixa vermelha não se confunde com a de papelão.

**Decisão do usuário:** o hidrante vermelho entra como alvo no lugar da mochila, e a mochila vermelha passa a distrator. YOLOE a 640 px e 2 quadros/s por robô.

## T3c. Pipeline completo com a configuração nova

**Como:** `bancada.py avaliar logs/fase0` (detector completo: máscara, cor e borda) com o `maze.yaml` ajustado, iterando sobre o que falhava.

**Iteração 1** (frases longas, 640 px):
- caixa 15/15;
- hidrante 10/15;
- cone 0/15;
- extintor 0/15.

Três causas:
1. **A 1 m, o hidrante e o cone passam do topo da imagem** e caíam no filtro de borda. No YOLOE, só o corte lateral estraga a posição (a coluna da máscara dá o rumo; a profundidade, a distância). O filtro passou a olhar só as laterais (`toca_a_lateral`).
2. **A cor real dentro das máscaras** (H, S, V; p10–p90 de V):

   | Objeto | H | S | V |
   | --- | --- | --- | --- |
   | Hidrante | 0 | 255 | 37–69 |
   | Extintor | 2 | 233 | 9–37 |
   | Mochila | 0 | 217 | 45–62 |
   | Caixa | 19 | 157 | 69–78 |
   | Cone | 3 | 3 | 124–156 |

   - Os modelos do Fuel renderizam escuros, por isso o vermelho passou a V ≥ 25 (era 60).
   - O cone é 89% branco ou cinza, com faixas salmão pálidas: **não há cor para o HSV conferir**. Ele ficou sem cor no catálogo ("cone de sinalização listrado"), e vale a classe.
3. **"red fire hydrant" puxava o extintor** (0,63–0,71 como hidrante). Com "fire hydrant", o extintor volta a ser extintor.

**Iteração final** ([tabela](evidencias/t3-avaliar-final.md)):

| Alvo | 1 m | 1,5 m | 2 m | Fração da cor (mediana) |
| --- | --- | --- | --- | --- |
| Caixa de papelão | 5/5 | 5/5 | 5/5 | marrom 0,95 |
| Hidrante | 5/5 | 5/5 | 5/5 | vermelho 0,93 |
| Extintor | 0/5 (vira "cone" 0,52) | 5/5 | 5/5 | vermelho 0,68 |
| Cone | 0/5 | 5/5 | 5/5 | sem cor |

- **Distratores:** 0 falsos positivos em 90 quadros, nos dois modos.
- **Latência com a simulação aberta:** p50 152 ms, p90 164 ms.
- O `yoloe` e o `yoloe_hsv` deram o mesmo resultado. Os distratores de mesma classe (mochilas e mini-cones de 10 cm) nem são detectados, então a cor não teve o que filtrar nesta bancada.
- 132 testes passam, com um caso novo para o corte no topo.

**Resultado T3:**
- a 1,5 e 2 m, os 4 alvos têm 100%;
- a 1 m, o extintor e o cone falham por enquadramento;
- o critério de ≥ 80% por classe a ≤ 2 m fica em 67% para esses dois;
- a latência p90 (164 ms) passa um pouco da meta de 150 ms; por isso a taxa de 2 quadros/s.

Segue para o T4: na missão, os robôs veem os objetos de várias distâncias.

## T4. Rodadas completas

**Por quê:** a bancada mede o detector parado. A rodada mede o conjunto: robôs andando, ângulos variados, posição no mapa, confirmação entre robôs e carga de CPU com a LLM.

**Como:**
1. `descer.sh` e `subir.sh` (o teletransporte da bancada desfez a localização).
2. `rodada.sh 'Encontre o hidrante vermelho, a caixa de papelão marrom, o extintor vermelho e o cone de sinalização' --semente N`, com:
   - `yoloe_hsv`, sementes 11 e 23;
   - `yoloe`, semente 11;
   - `--detector hsv` nas primitivas, semente 11, como regressão.
3. Para cada rodada: alvos concluídos, concluídos a partir de distrator, erro de posição contra `logs/alvos-*.json`, latência (`ms` no registro de percepção) e fator de tempo real.

### Rodada 1: `yoloe_hsv`, semente 11 (`logs/missao-20261202-200957.jsonl`)

Comando: `./scripts/rodada.sh 'Encontre o hidrante vermelho, a caixa de papelão marrom, o extintor vermelho e o cone de sinalização' --semente 11`.

**Fim:** `FIM valido=True`. Os 4 concluídos, os 3 acoplados, em 524 s (limite de 600), com 69% do mapa coberto.

| Alvo | Localizado | Erro do relato | Concluído | Observação |
| --- | --- | --- | --- | --- |
| caixa | 44 s, robot1 | 0,25 m | 79 s | |
| cone | 41 s, robot2 | 0,26 m | 108 s | |
| hidrante | 133 s, robot1 | 0,18 m | 200 s | |
| extintor | 143 s, robot3 | **7,44 m** | 442 s | O 1º relato foi **falso positivo sobre a mochila vermelha** (distrator); depois houve relato real com erro de 0,28 m |

**Extintor, passo a passo:**
1. 143 s: o robot3 relata o extintor em (−2,64; −1,72), em cima da mochila vermelha.
2. O robot1 e o robot2 vão ao ponto, não veem nada e o relato é **retirado** (`retratado`, 222 s). A confirmação cruzada desfez o erro da visão.
3. **325 s: ordem do operador** pelo `falar.sh`: `'robot1, vá até x=-1.5 y=-8.0'`. A ordem é interpretada por regras, sem LLM. O Nav2 deu uma chegada falsa a 3,2 m, e a meta foi reenviada.
4. 369 s: o robot1 localiza o extintor real em (−1,30; −8,79), com **erro de 0,28 m**.
5. 442 s: o robot3 confirma.

Sem a ordem, o extintor talvez não fosse achado a tempo: a área sul ainda não tinha sido visitada.

**Detecções publicadas** (confiança ≥ 0,35, até 2 m):

| Objeto | Publicadas | A mais de 1 m da posição real | Perto de distrator |
| --- | --- | --- | --- |
| caixa | 24 | 0 | |
| cone | 46 | 4 | não |
| hidrante | 13 | 3 | mochila vermelha |
| extintor | 6 | 3 | mochila vermelha |

A **mochila vermelha** é o distrator que engana na missão. Ela passou na bancada (vista de frente, a 1–2 m), mas de outros ângulos vira "extintor" ou "hidrante", e a cor vermelha confirma em vez de filtrar. Na bancada, os mesmos 3 objetos não se confundiam.

**Carga:**
- Latência do YOLOE na missão: p50 194 ms, p90 **260 ms**, máximo 364 ms. Com a CPU dividida, é bem mais que os 164 ms da bancada.
- **LLM:**
  - decisões em 46–56 s, contra ~30 s na rodada com HSV das 18:47;
  - 9 consultas passaram de 60 s (`llm_indisponivel`): 2 no início (23 e 46 s) e 7 seguidas de 223 a 355 s. A regra de reserva manteve a busca e as confirmações;
  - depois voltou: 26 s e 20 s.
- O container da simulação chegou a ~15 núcleos de CPU, e o nó de percepção sozinho usou ~3,3 núcleos em média: o PyTorch usa todos os núcleos por padrão.

### Rodada 1b: a mesma rodada com o PyTorch limitado a 4 threads (`logs/missao-20261202-203812.jsonl`)

**Mudança:** `percepcao.yoloe.threads: 4` no `maze.yaml`. Antes da rodada, medi o YOLOE nos quadros da bancada, com a simulação aberta:

| Threads | p50 / p90 por quadro | Núcleos ocupados |
| --- | --- | --- |
| 16 (padrão) | 253 / 316 ms | ~14 |
| 8 | 148 / 166 ms | ~8 |
| 6 | 179 / 188 ms | ~6 |
| 4 | 209 / 235 ms | ~4 |
| 2 | 282 / 302 ms | ~2 |

A medição com 1 thread saiu idêntica à de 8 (a troca não tinha pegado) e foi descartada. **Mais threads não é mais rápido:** com 16, as threads disputam os núcleos com o Gazebo e a LLM.

**Mesmo comando, mesma semente:** as posições dos alvos são idênticas às da rodada 1 (`logs/alvos-*.json` conferidos).

**Fim:** `FIM valido=True`. Os 4 concluídos, os 3 acoplados, em **441 s** (a rodada 1 levou 524 s), com 55% do mapa coberto.

| Alvo | Localizado | Erro do relato | Concluído | Observação |
| --- | --- | --- | --- | --- |
| cone | 23 s, robot2 | 0,14 m | 59 s | |
| caixa | 69 s, robot3 | 0,25 m | 118 s | |
| extintor | 232 s, robot3 | 0,04 m | 307 s | achado sem ordem do operador |
| hidrante | 143 s, robot3 | **3,74 m** | 341 s | o 1º relato foi **falso positivo sobre a mochila vermelha**, retirado; depois veio o relato real |

**Detecções publicadas:**

| Objeto | Publicadas | A mais de 1 m da posição real | Perto de distrator |
| --- | --- | --- | --- |
| caixa | 14 | 0 | |
| cone | 45 | 14 | cone amarelo (o mini-cone virou "cone" de perto) |
| extintor | 8 | 2 | mochila vermelha |
| hidrante | 15 | 7 | mochila vermelha |

**Latência do YOLOE na missão:** p50 202 ms, p90 255 ms (antes 194 e 260 ms). Na prática, igual.

## Uso da LLM durante o teste

**Onde a LLM entrou:** só nas rodadas da missão (T4). A bancada (T0–T3) não usa LLM. A LLM (Qwen local, container `isac-llm`) foi reiniciada pelo `subir.sh` no T0 e ficou no ar o tempo todo (`/health` ok).

**Para que foi consultada:**
- interpretar o pedido em linguagem natural: nas duas rodadas, os 4 alvos foram entendidos pela LLM (`interpretacao origem=llm`);
- orquestrar a frota a cada evento (objeto localizado, concluído ou retirado, robô que terminou a área, revisão periódica do plano).

**Ordens do operador** (o `falar.sh` com "vá até x= y=") e o resto da missão (confirmação, retratação, prazo, docas, vigias) **não passam pela LLM**.

| | Rodada 1 (16 threads) | Rodada 1b (4 threads) |
| --- | --- | --- |
| Consultas | 19 | 15 |
| Decisões dentro de 60 s | 10 | 11 |
| **Timeouts (> 60 s)** | **9** (23, 46 s e 7 seguidas de 223 a 355 s) | **4** (226, 250, 315 e 338 s) |
| Tempo das decisões: mín / **mediana** / máx | 20 / **47** / 57 s | 18 / **37** / 55 s |
| Ações decididas | 8 confirmar, 7 buscar, 5 seguir_plano, 2 voltar | 9 buscar, 5 confirmar, 5 seguir_plano, 1 voltar |
| Ações recusadas pelo código | 2: "confirmar" o próprio relato (quem localiza não confirma) | 3: "buscar" com todos já concluídos |
| Ações obsoletas | 0 | 1: "confirmar" um objeto já concluído |
| Regra de reserva (sem LLM a tempo) | 3 vezes | 4 vezes |

Referência: na rodada com HSV das 18:47, as decisões levavam ~30 s (mediana).

**Leitura:**
- **Com 4 threads, a LLM melhorou, mas não voltou ao normal.** A mediana caiu de 47 s para 37 s, e os timeouts de 9 para 4. Os ~30 s da rodada sem YOLOE não foram alcançados.
- **Os timeouts se concentram nos momentos de mais eventos** (220–360 s): localizados, retratados e confirmações chegam juntos, a consulta leva mais motivos, e a resposta passa de 60 s.
- **A LLM nunca fez falta para a correção da missão.** Nas duas rodadas, a regra de reserva cobriu as lacunas, e as recusas mostram o código barrando ações inválidas ou atrasadas.
- **O custo real é a estratégia atrasada.** Uma decisão de 50 s chega quando a situação já mudou: daí as ações obsoletas e recusadas no fim da rodada 1b.
- **CPU:** o `docker stats` no fim da rodada 1b mostrou o container da simulação em ~10,6 núcleos e a LLM ociosa. Durante as consultas, a LLM disputa com o Gazebo, que roda 3 robôs com câmeras, e com o YOLOE.

**Possíveis próximos passos:**
- testar 2 threads no YOLOE, ou exportar para OpenVINO para levá-lo à iGPU ou à NPU;
- reduzir o texto enviado à LLM por consulta;
- aumentar o limite de 60 s.

Nenhum foi testado.

### Rodada 2: `hsv` nas primitivas, semente 11 (regressão; `logs/missao-20261202-210427.jsonl`)

Comando: `./scripts/rodada.sh 'Encontre a garrafa amarela, a caixa vermelha, a mochila azul e o cone laranja' --detector hsv --semente 11`.
- A rodada trocou sozinha os objetos do Fuel pelas primitivas no Gazebo (10 criados).
- A taxa agora é 2 quadros/s, herdada do `maze.yaml`; as rodadas HSV anteriores usavam 3.

**Fim:** `FIM valido=True`, mas **3 de 4**: caixa, mochila e cone concluídos, a garrafa não. Os 3 robôs acoplaram, em 542 s, com 75% do mapa coberto. Detector: p50 2 ms.

| Alvo | Localizado | Erro do relato | Concluído |
| --- | --- | --- | --- |
| cone | 23 s, robot2 | 0,11 m | 64 s |
| caixa | 67 s, robot3 | 0,16 m | 116 s |
| mochila | 176 s, robot3 | 0,27 m | 243 s |
| garrafa | 360 s, robot1 | **3,65 m**: era a caixa amarela (distrator) | não |

**Por que a garrafa não foi concluída** (o motivo não é a visão):
1. 360 s: o robot1 relata a garrafa sobre a caixa amarela. Vista de lado, a caixa passou no filtro de forma.
2. ~18 s depois, **o próprio robot1 vê a garrafa real**: 10 detecções em (−6,28; −1,77), contra a real (−6,30; −1,73). **O coordenador as descarta**, porque a garrafa já estava `localizado` com o relato falso.
3. 431 s: dois robôs não veem nada no ponto falso, e o relato é retirado. A garrafa volta a `nao_encontrado`, mas ninguém passa por ela de novo até o fim.

**Lacuna da lógica, anterior a esta branch:** com um objeto em `localizado`, uma observação nova, longe do relato pendente (acima da tolerância), deveria virar um relato alternativo em vez de ser descartada. Ela custou um alvo nesta rodada. Na rodada 1b, o hidrante passou pelo mesmo ciclo (relato falso e retirado), mas foi reencontrado depois.

**Regressão do HSV:** o detector continua funcionando (34, 36 e 20 detecções corretas da caixa, do cone e da mochila; 10 da garrafa real). O falso positivo da caixa amarela vista de lado já era conhecido (o filtro de forma depende do ângulo). A mudança do vermelho para V ≥ 25 não gerou falsos positivos vermelhos: 1 detecção de "caixa" perto da caixa vermelha distratora, sem relato.

### Correção sobre a LLM

Na seção "Uso da LLM" acima, atribuí a lentidão da LLM sobretudo ao YOLOE. **A comparação com as rodadas HSV mostra que os timeouts já existiam sem ele:**

| Rodada | Detector | Decisões (mediana) | Timeouts (> 60 s) | Onde |
| --- | --- | --- | --- | --- |
| HSV das 18:47 (antes desta branch) | cor, ~2 ms | 33 s | **10** | 158–369 s |
| R1 `yoloe_hsv`, 16 threads | YOLOE | 47 s | 9 | 23, 46 e 223–355 s |
| R1b `yoloe_hsv`, 4 threads | YOLOE | 37 s | 4 | 226–338 s |
| R2 `hsv` | cor, ~2 ms | 42 s | 7 | 225–382 s |

- **Os timeouts são anteriores ao YOLOE** e aparecem sempre no meio da missão, quando há mais eventos e o estado enviado à LLM cresce.
- **O YOLOE parece alongar as decisões** (33 s para 37–47 s), e o limite de 4 threads parece ajudar. Mas com uma rodada por configuração, a variação entre rodadas (37 s contra 42 s, ambas sem o YOLOE pesando) não permite separar os efeitos.
- **A causa principal fica em aberto:** é preciso medir o tamanho do texto de cada consulta e o tempo do `llama-server` por token. Os próximos passos da LLM (enxugar o estado enviado, aumentar o limite) valem com ou sem o YOLOE.

## T5. Ordens do operador pelo `falar.sh`

**Pedido do usuário (02/12):** o `falar.sh` é a ordem mais importante. Requisitos:
1. com todos os objetos achados e os robôs voltando à doca, o operador manda algum ou todos não irem, e eles não vão;
2. "pare" para um robô ou todos;
3. indo para um ponto, uma ordem para outro troca o destino;
4. **voltar a um objeto já encontrado** pela ordem ("vá até a mochila").

**Decisão do usuário:** a volta à doca vem **só** de ordem do operador ou de todos os objetos concluídos. O prazo não manda mais voltar nem barra tarefa, e fica só no registro (`fim valido`).

**Mudança** (commit `26b5392`, depois a proteção da volta mandada pelo operador):
- ordens e "pare" aceitos durante a volta;
- robô **retido** pelo operador fica fora do "todos concluídos → voltar" e das ações `voltar`/`parar` da LLM;
- destino "objeto encontrado ou avistado": o robô vai a um ponto de onde o vê (`pose_para_ver`);
- sem pontos por visitar, o robô para e espera em vez de voltar.

141 testes passam.

**Demonstração** (`yoloe_hsv`, semente 11, `logs/missao-20261202-213109.jsonl` e `logs/missao-rodada-20261202-213109.log`):

| Tempo | Comando (`falar.sh`) | Requisito | Resultado |
| --- | --- | --- | --- |
| 27 s | `robot1, vá até x=-1.5 y=-8.0` | 3 | aceito; `em_ordem` |
| 31 s | `robot1, vá até o ponto_leste` (ainda no caminho) | 3 | **trocou de destino na hora**; chegou aos 65 s e voltou à busca (havia objetos pendentes) |
| 63 s | `robot2, vá até o cone` (cone concluído aos 61 s) | 4 | foi a (−2,34; −0,71), **a 1,42 m do cone**, sem ir em cima dele. A câmera dele detectou o cone de 1,7 m até 1,06 m na aproximação ([RViz](evidencias/t5-robot2-no-cone-rviz.png)) |
| 544 s | (todos os 4 concluídos: os 3 robôs passam a `retornando`) | | |
| 547 s | `robot3, pare` | 1 e 2 | de `retornando` para **`parado`** em (9,0; −6,6) |
| 547 s | `robot1, vá até o cone` | 1 e 4 | de `retornando` para `em_ordem`. Chegou aos 573 s a 0,9 m do cone e **ficou `parado`, aguardando nova ordem** |
| 547–627 s | | 1 | o robot2 acoplou (601 s). O robot1 e o robot3 **ficaram fora da doca por 80 s, passando dos 600 s do prazo antigo**. A LLM tentou `parar(robot3, robot1)` e `parar(todos)`, e as 4 ações foram **recusadas** ("retido pelo operador") |
| 627 s | `voltem para as docas` | | os dois voltaram; acoplados aos 667 e 723 s |

**Fim:** `FIM valido=False`, com os 4 concluídos e os 3 acoplados, em 723 s. O `valido=False` é esperado: o registro ainda compara com o limite de 600 s, que o operador ultrapassou de propósito.

**Problema achado e corrigido durante a demonstração:**
- **O que aconteceu:** aos 698 s, um `parar(todos)` da LLM parou o robot3 **no meio da volta que o operador tinha mandado**. A ordem "voltem para as docas" soltava a retenção, e o `parar` passava. A regra "todos concluídos" mandou o robot3 de volta no mesmo ciclo, então o efeito foi só um cancelamento e uma meta reenviada.
- **O risco:** com objetos pendentes, o robô ficaria parado.
- **Correção:** a LLM também não aplica `voltar`/`parar` a quem volta por ordem do operador (`doca_por_operador`). Há um teste novo (`test_llm_nao_para_quem_volta_a_doca_por_ordem_do_operador`).
- **Não verificado na simulação:** a correção entrou depois desta rodada; está coberta só pelo teste.

**Outra observação:** sem volta por prazo, a busca continuou depois do tempo antigo, e o extintor só foi localizado aos 469 s e concluído aos 544 s.
