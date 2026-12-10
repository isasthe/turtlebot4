# Estudo do treino: como o fine-tuning do YOLO11n funciona, peça por peça

Este documento explica **o sistema de treino que estamos construindo** em `treino_visao/`: o que cada peça é, como funciona por dentro, por que existe e o que cada bloco produz.

| Documento | O que traz |
| --- | --- |
| `plano.md` | As decisões, com os valores e as origens |
| `progresso.md` | Onde estamos |
| este | O funcionamento, para estudar e defender |

A teoria geral (transfer learning, esquecimento, detectores) está em `physical_ai/estudo/fine-tuning-cnns/`. Aqui ela aparece aplicada a este caso.

**Objetivo de aprendizado.** Ao fim da leitura, você consegue:
- desenhar o pipeline de cor, dos datasets brutos até o modelo que vai para a OAK-D;
- explicar o que acontece dentro do YOLO11n quando ele aprende o cubo;
- defender cada escolha (reuso de vaga, replay, 3 datasets, pseudo-rótulos, `freeze=11`) contra a alternativa descartada;
- dizer que número prova que cada bloco funcionou.

Os números marcados como **medido** saem dos nossos registros (`progresso.md`, `dados/clipes/`). Os marcados como **estimativa** ainda serão medidos.

---

## 1. O problema, em números

O detector que vai rodar na OAK-D                        é o `yolo11n.pt`: um YOLO11 nano treinado no COCO 2017, com 80 classes e 2.624.080 parâmetros (**medido** no bloco 1). Dos 4 objetos da prova:

| Objeto | Classe no COCO | O que o modelo base fez na webcam (**medido**, bloco 1) |
| --- | --- | --- |
| Urso de pelúcia | `teddy bear` (77) | 88% e 98% dos quadros a 0,5 e 1 m; 12% a 2 m |
| Garrafinha | `bottle` (39) | 99% e 100% a 0,5 e 1 m; 6% a 2 m |
| Bola | `sports ball` (32) | **0%** nas três distâncias (vira `handbag` a 0,5 m) |
| Cubo mágico | não existe | **não tem como detectar**: nenhuma das 80 saídas significa "cubo" |

No clipe vazio, a mesma cena sem objetos, houve 0 detecções dessas classes (**medido**).

Daí os dois objetivos do treino:
1. **ensinar uma classe nova** (o cubo);
2. **reforçar uma classe existente** num domínio que o COCO cobre mal: bola grande, de perto, em ambiente interno.

Tudo isso sem estragar as outras 78 classes, porque a arquitetura escolhida (seção 6 do `roberto_sugestoes.md`) depende delas para absorver distratores. Uma mochila precisa continuar sendo `backpack`, e não virar cubo.

---

## 2. Visão geral do pipeline

```
 datasets brutos                     preparação (CPU, local)                 treino (GPU, Kaggle)           uso
 ───────────────                     ───────────────────────                 ────────────────────           ───
 3 zips Roboflow (cubo) ──┐
                          ├─► juntar, classe→78, dedup, split ─┐
 Open Images (bolas) ─────┘   pseudo-rótulos yolo11m (79 cl.)  ├─► dataset "novo" ─┐
                                                               │                   ├─► yolo train ─► best.pt ─► avaliar.py (COCO val, teste cubo, bolas)
 COCO train2017 (Kaggle) ─────────────────────────────────────►│ replay ~12 mil ───┘   freeze=11            └─► webcam.py nos clipes fixos
                                                               │
 yolo11n.pt (pesos COCO) ──────────────────────────────────────┴──────────────────► ponto de partida (todas as camadas transferidas)
```

| Bloco | Onde | Entra | Sai | Evidência que fecha o bloco |
| --- | --- | --- | --- | --- |
| 0 | local | pedido, pesquisa | `plano.md`, estudo, zips | plano aprovado |
| 1 | CPU | `yolo11n.pt`, webcam | `webcam.py`, 4 clipes | taxa de detecção por classe e distância (**feito**) |
| 2 | CPU | 3 zips, Open Images | dataset do cubo e das bolas | contagens por origem e split, grade de 16 imagens |
| 3 | CPU | código e dados | `testes.py` | 4 testes passando |
| 4 | GPU | COCO, dataset novo | baseline + smoke | mAP do base; s/época; memória |
| 5 | GPU | tudo | `best.pt` | `results.csv` |
| 6 | GPU + CPU | `best.pt`, clipes | `execucoes.csv` | tabela base × ajustado |
| 7 | GPU | condicional | `relatorio.md` | metas atingidas ou não |

A ordem é deliberada:
- **o baseline vem antes do treino:** sem ele, não há como dizer se o treino ajudou;
- **os testes e o smoke test vêm antes do treino longo:** um rótulo errado descoberto depois de 2 h de T4 custa a cota da semana.

---

## 3. O modelo: o que é uma "vaga" de classe

O YOLO11n tem três partes:

| Parte | Camadas (índice no `yolo11.yaml`) | O que produz |
| --- | --- | --- |
| **Backbone** | 0 a 10 (convoluções, C3k2, SPPF, C2PSA) | mapas de características em 3 resoluções: 1/8, 1/16 e 1/32 da imagem — **1.365.472 parâmetros (52%)** |
| **Neck** (PAN-FPN) | 11 a 22 | mistura as 3 resoluções, para que cada escala tenha contexto das outras — **793.696 (30%)** |
| **Cabeça `Detect`** | 23 | em cada posição de cada escala, uma caixa (ramo `cv2`) e um vetor de classes (ramo `cv3`) — **464.912 (18%)** |

Contagem **medida** no `yolo11n.pt` (soma 2.624.080). No `cv3` da escala P3, os formatos medidos são `(64,1,3,3)` → `(80,64,1,1)` → `(80,1,3,3)` → `(80,80,1,1)` → `(80,80,1,1)`: o `c3 = 80` da fórmula abaixo.

O ramo de classes `cv3` de cada escala termina numa convolução 1×1, `Conv2d(c3, 80, 1)`. Ela tem uma matriz de pesos 80 × c3 e um bias de 80.

Cada **linha** dessa matriz é um detector linear de uma classe: o produto escalar entre ela e o vetor de características daquela posição dá o logit da classe. A sigmoide desse logit dá a confiança. Uma **vaga** é uma dessas linhas, mais o bias correspondente, nas 3 escalas. A vaga 78 é a do `hair drier`.

**O número de classes não é só a última camada.** Na Ultralytics (`ultralytics/nn/modules/head.py:123`), a largura interna do ramo é:

$$c_3 = \max\big(ch_0,\ \min(n_c, 100)\big)$$

com $ch_0 = 64$ no yolo11n (canais da escala P3). Com 80 classes, $c_3 = 80$; com 81, $c_3 = 81$. O ramo `cv3` de cada escala tem 5 camadas:

```
DWConv(x, x, 3) → Conv(x, c3, 1) → DWConv(c3, c3, 3) → Conv(c3, c3, 1) → Conv2d(c3, nc, 1)
```

Quatro delas dependem de $c_3$ ou de $n_c$. Ao carregar os pesos, a função `intersect_dicts` copia só os tensores com formato idêntico. Por isso:

| | Reusar a vaga 78 (nc = 80) | Classe nova (nc = 81) |
| --- | --- | --- |
| Camadas copiadas do `yolo11n.pt` | todas | todas, menos 4 de 5 camadas do `cv3`, nas 3 escalas |
| Estado inicial das outras classes | o mesmo do COCO (mAP original) | classificação aleatória: as 80 precisam ser reaprendidas |
| O que se perde | `hair drier` | nada no papel |
| Custo de treino | baixo | alto (mais replay, mais épocas) |

**Escolhemos reusar a vaga.** Com nc = 80, o ponto de partida é o modelo COCO em tudo, menos numa linha. O que muda é o significado da linha 78: o treino ajusta essa linha (e, em menor grau, as camadas anteriores) para responder a cubos, e as outras 79 linhas continuam respondendo ao que já respondiam.

**O que o bloco 4 mostrou sobre a linha 78.** A ultralytics 8.4.228 copia as linhas do `cv3` **por nome de classe** (`nn/tasks.py`, `_remap_cls_by_names`). O log do treino diz "Remapped 79/80 cls head rows from pretrained weights by class name". Como `rubiks_cube` não existe no checkpoint, a linha 78 não recebe os pesos do secador: fica com a inicialização nova, isto é, pesos aleatórios e o **bias de prior**. O bias de prior é o valor que a Ultralytics põe no bias de cada classe para que a confiança inicial seja baixa (≈ 5 objetos esperados por imagem, divididos pelas classes e posições), por exemplo −11,5 na escala P3. Isso evita uma enxurrada de falsos positivos nos primeiros passos. Na prática, não perdemos nada importante. A linha do secador era um classificador linear afinado para secadores, e o que serve ao cubo são as características que alimentam essa linha, e essas foram todas transferidas. A diferença é só que a linha 78 aprende do zero, e não a partir do secador.

A escolha do `hair drier` tem dois critérios: é uma das classes com menos exemplos no COCO, e é irrelevante para a prova. A contagem exata é medida no bloco 4.

---

### 3.1 Estrutura do yolo11n: fluxo, formas e saída

O yolo11n é uma rede **feedforward** no sentido de que o grafo não tem ciclos: cada camada lê só saídas de camadas anteriores, e a inferência é uma passada única da entrada até a saída. Mas não é uma cadeia linear. Há conexões de salto (`Concat` lê de camadas de índice menor, como 6, 4, 13 e 10) e fusão de escalas (FPN e PAN). "Feedforward" descreve a direção do fluxo, não a forma do grafo. No treino, o gradiente percorre o caminho inverso (retropropagação).

Formas medidas com entrada 1×3×640×640 e o `yolo11n.pt` (hooks de forward, `.venv` do projeto):

| Camada | Módulo | Saída (C×H×W) | Stride | Papel |
| --- | --- | --- | --- | --- |
| 0 | Conv, stride 2 | 16×320×320 | 2 | primeiro filtro |
| 1 | Conv, stride 2 | 32×160×160 | 4 | |
| 2 | C3k2 | 64×160×160 | 4 | |
| 3 | Conv, stride 2 | 64×80×80 | 8 | |
| 4 | C3k2 | 128×80×80 | 8 | **P3 do backbone** |
| 5 | Conv, stride 2 | 128×40×40 | 16 | |
| 6 | C3k2 | 128×40×40 | 16 | **P4 do backbone** |
| 7 | Conv, stride 2 | 256×20×20 | 32 | |
| 8 | C3k2 | 256×20×20 | 32 | |
| 9 | SPPF | 256×20×20 | 32 | contexto espacial |
| 10 | C2PSA | 256×20×20 | 32 | **P5 do backbone** (atenção) |
| 11 | Upsample ×2 | 256×40×40 | 16 | |
| 12 | Concat com 6 | 384×40×40 | 16 | |
| 13 | C3k2 | 128×40×40 | 16 | |
| 14 | Upsample ×2 | 128×80×80 | 8 | |
| 15 | Concat com 4 | 256×80×80 | 8 | |
| 16 | C3k2 | 64×80×80 | 8 | **saída P3 do neck** |
| 17 | Conv, stride 2 | 64×40×40 | 16 | |
| 18 | Concat com 13 | 192×40×40 | 16 | |
| 19 | C3k2 | 128×40×40 | 16 | **saída P4 do neck** |
| 20 | Conv, stride 2 | 128×20×20 | 32 | |
| 21 | Concat com 10 | 384×20×20 | 32 | |
| 22 | C3k2 | 256×20×20 | 32 | **saída P5 do neck** |
| 23 | Detect | 8.400 predições | — | caixa (`cv2`) e 80 classes (`cv3`) |

Pontos a reter:
- O neck **não só junta** as saídas do backbone. Cada concatenação é seguida de um `C3k2`, que processa a união com convoluções e reduz os canais. P3 sai do backbone com 128 canais e do neck com 64. Os 64 são o `ch[0]` que entra no `cv3` da cabeça.
- O número de predições é fixo: 80² + 40² + 20² = 6.400 + 1.600 + 400 = **8.400** por imagem em 640 px. Cada predição tem 64 saídas de caixa (4 × `reg_max` = 4 × 16) e 80 escores de classe.
- O **NMS** não é camada da rede. Ele roda depois da cabeça, sobre as 8.400 predições, e remove caixas repetidas da mesma classe por IoU.

**O que o neck faz, em uma frase:** reprocessa as três escalas do backbone nos dois sentidos (FPN de cima para baixo, PAN de baixo para cima), para que P3, P4 e P5 tenham ao mesmo tempo semântica das camadas profundas e localização fina das rasas, e entrega três mapas nessas escalas à cabeça.

---

## 4. Esquecimento catastrófico e replay

**O mecanismo.** O treino atualiza os pesos por $\theta \leftarrow \theta - \eta \nabla_\theta \mathcal{L}(\theta)$, em que $\mathcal{L}$ é calculada **só nas imagens do lote**. Se o lote tem só cubos, o gradiente:
- empurra a linha 78 para cima nos cubos;
- empurra as outras 79 linhas para baixo nos cubos;
- ajusta o neck e o backbone para representar bem o cubo.

Nada nessa conta "lembra" das garrafas. Os pesos compartilhados derivam, e o mAP das classes antigas cai. É o **esquecimento catastrófico** (arquivo 03 do estudo).

**O replay.** É misturar no treino imagens do dataset original, aqui ~12 mil imagens do COCO train2017 com os rótulos originais. Cada lote passa a ter cubos, bolas e imagens COCO, e a perda soma as três fontes:

$$\mathcal{L} = \mathcal{L}_{\text{cubo}} + \mathcal{L}_{\text{bolas}} + \mathcal{L}_{\text{COCO}}$$

O gradiente de $\mathcal{L}_{\text{COCO}}$ puxa os pesos de volta para o que funciona nas 79 classes, e o equilíbrio fica num ponto bom para as três fontes.

| Decisão do replay | Por quê |
| --- | --- |
| **~12 mil imagens** (provisório) | Proporção de ~85% de COCO para ~15% de dados novos (~1.400 cubos + ~700 bolas, **estimativa**). Pouco replay deixa o novo dominar o gradiente; muito replay dilui o cubo e alonga cada época. O bloco 6 mede se a queda nas 79 classes ficou abaixo de 1,5 ponto de mAP |
| **Amostra uniforme** | Preserva a distribuição de classes que o modelo já tem. Amostrar só "distratores" mudaria as frequências e, com elas, o viés de cada linha |
| **Tirar as imagens com `hair drier`** | Elas têm rótulos 78 que significam secador. Mantê-las ensinaria que a classe 78 é "cubo **ou** secador" |
| **Avaliar no COCO val2017 (5 mil)** | É o mesmo conjunto em que o `yolo11n.pt` foi medido, o que permite comparar antes e depois |

O mantenedor da Ultralytics dá a mesma orientação (issue #12697): treinar só com a classe nova causa esquecimento, e a solução é misturar um subconjunto do dataset original.

---

## 5. Rótulos parciais e pseudo-rótulos

Num detector, toda posição da imagem que **não** casa com nenhuma caixa rotulada é treinada como **fundo**: todas as 80 saídas são empurradas para 0.

Os datasets de cubo só rotulam o cubo. Numa foto do Ayush, o cubo está na mão e o rosto aparece atrás. Sem tratamento, a mão e o rosto viram exemplos de fundo, e o treino ensina que `person` não é pessoa. Isso é o **background shift**, ou problema dos rótulos parciais (arquivo 03, seção 6).

**A correção: pseudo-rótulos.** Antes do treino, um modelo maior, o `yolo11m.pt` (mesmo COCO, mAP50-95 maior que o do nano), roda nas fotos novas. As detecções dele com confiança ≥ 0,5 viram rótulos das outras 79 classes. A foto do Ayush passa a ter o cubo (78, rótulo humano) e a pessoa (0, pseudo-rótulo).

- **Por que um modelo maior:** ele erra menos que o nano, então os rótulos que ele cria são mais limpos do que os que o próprio modelo em treino criaria.
- **Por que 0,5:** abaixo disso entram mais falsos positivos (rótulo errado); acima, mais objetos ficam sem rótulo (voltam a ser fundo). É um valor provisório, conferido na grade de imagens do bloco 2.
- **Sem rótulo duplicado:** a detecção do `yolo11m` com IoU > 0,5 com uma caixa humana, de qualquer classe, é descartada. Assim, a bola do Open Images não ganha uma segunda caixa, e o cubo não ganha também a caixa de "cell phone". Uma bola que o Open Images não rotulou continua ganhando a caixa 32 do `yolo11m`.
- **Medido no bloco 2:** 2.329 imagens com 2.995 caixas humanas, recebendo 4.624 pseudo-rótulos (3.456 delas `person`) e 1.099 detecções descartadas por sobreposição. Os rótulos humanos e os finais ficam em pastas separadas (`labels/` e `labels_humanos/`), então a etapa pode ser refeita sem misturar os dois.

---

## 6. Os datasets

### 6.1 O que é o Roboflow e o que fizemos nele

O Roboflow é uma plataforma para montar datasets de visão computacional:

| Peça | O que é | Usamos |
| --- | --- | --- |
| **Universe** | repositório público (~1 milhão de datasets), cada um com licença própria | sim: fonte dos 3 datasets de cubo |
| **Projeto** | imagens + anotações num workspace | sim, via fork |
| **Versão** | snapshot congelado: fixa a divisão treino/val/teste e aplica pré-processamento e augmentação, se configurados | sim, sem nenhum dos dois |
| **Export** | converte a versão para um formato (YOLOv8 = um `.txt` por imagem) e gera um zip | sim |
| Treino e deploy hospedados | modelos treinados e servidos por eles; consomem créditos | **não** |

O export só existe para uma versão. O ai-minor já tinha versões prontas (baixamos a v4; a v5 deu erro). O Ziad e o Ayush tinham 0 versões, por isso fizemos:
1. **fork**, que copia as imagens e os rótulos para um projeto no workspace do Roberto;
2. **versão** sem augmentação;
3. **export** em YOLOv8.

Custo: 0,18 crédito de 10 do mês. O workspace não tem forma de pagamento nem fatura (portal Stripe conferido em 06/12/2026).

**Por que sem augmentação no Roboflow.** A augmentação do Roboflow grava cópias alteradas da mesma foto como imagens novas, e isso causa dois problemas:
- se cópias da mesma foto caírem no treino e no teste, o teste mede memorização;
- a Ultralytics já sorteia augmentações (mosaic, escala, matiz, espelhamento) **a cada época**, sem gravar nada.

Augmentação "online" (na hora do treino) dá variações novas a cada época; a "offline" fixa poucas.

### 6.2 O que tem em cada zip

Cada zip é um dataset de fotos de cubo mágico com 3 divisões:

| Divisão | Para que serve no treino |
| --- | --- |
| `train/` | as imagens que geram gradiente: o modelo aprende com elas |
| `valid/` | avaliadas ao fim de cada época. A Ultralytics usa essa métrica para escolher o `best.pt` e para o early stopping (`patience`). Como influenciam escolhas, já não são uma medida totalmente independente |
| `test/` | tocadas **uma vez**, no fim. É a medida honesta de generalização |

| | `ai-minor.zip` | `ziad.zip` | `ayush.zip` |
| --- | --- | --- | --- |
| Treino / val / teste | 489 / 47 / 23 | 369 / 105 / 53 | 573 / 55 / 26 |
| Resolução | 640×640, esticada | 4032×3024 (iPhone) | 1920×1080 (vídeo) |
| Rótulo | caixa | **polígono** (4 vértices) | caixa |
| Classes originais | `Scrambled`, `Solved` | `rubiks_cube`, `rubix-cube` | `Rubiks-Cube` |
| Augmentação gravada | 3 cópias por foto no treino; val e teste originais | nenhuma | nenhuma |
| Cena típica | cubos pequenos em chão, mesa e mochila, às vezes vários | cubo de perto, muitos ângulos | cubo na mão, na frente do rosto |

Formato de cada linha de rótulo: `classe cx cy w h`, com centro, largura e altura divididos pelo tamanho da imagem. Exemplo real do Ayush:

```
0 0.29583 0.51343 0.32865 0.59352
```

Numa imagem de 1920×1080, isso é uma caixa centrada em (568, 554) px com 631×641 px. O Ziad usa polígonos (`classe x1 y1 x2 y2 x3 y3 x4 y4`); no bloco 2, a caixa vira o mínimo e o máximo dos vértices.

### 6.3 Por que 3 datasets e não 1

Uma rede aprende tudo o que separa os positivos dos negativos **no dataset que vê**, incluindo o que não é o objeto: o fundo típico, a escala típica, a câmera, a iluminação. Isso é o **viés de dataset** (Torralba & Efros, 2011, *Unbiased Look at Dataset Bias*). Um classificador treinado num dataset perdia desempenho de forma consistente nos outros, mesmo com as mesmas classes.

Cada um dos nossos datasets cobre uma região diferente do espaço de imagens:

| Dataset sozinho | O que o modelo poderia aprender como atalho | Consequência no robô |
| --- | --- | --- |
| Só Ayush | "cubo = quadrado colorido na frente de um rosto, grande, em quadro de webcam" | não detectaria cubo pequeno no chão |
| Só Ziad | "cubo = objeto que ocupa metade da foto, nítido, em alta resolução" | falharia a 1–2 m, onde o cubo tem poucas dezenas de px |
| Só ai-minor | 163 fotos originais: poucos exemplos | ajuste fraco, alta variância |

Juntos, cobrem tamanhos de pequeno a grande, cenas de chão e mesa, câmera de celular e de webcam. Somam ~1.400 imagens de treino antes da deduplicação, contra 233 a 654 de cada um. O caso do robô (cubo pequeno, no chão, câmera baixa) fica mais perto do ai-minor, e os outros dois dão variedade de ângulo e de aparência.

**Isso também vira medida.** No bloco 6, o teste é reportado **por origem**. Um modelo que vai bem no teste do Ayush e mal no do ai-minor está aprendendo o atalho da webcam, e não o cubo.

### 6.4 Vazamento entre divisões

**Vazamento** é a mesma imagem, ou uma quase igual, estar no treino e no teste. O teste fica otimista porque mede memória. Há três fontes no nosso caso:
1. **Cópias aumentadas** (ai-minor): as 3 cópias de cada foto têm o mesmo nome antes de `.rf.`.
2. **Quadros vizinhos de vídeo** (Ayush): quadros a poucos centésimos de segundo são quase idênticos. Os nomes não ajudam, porque vários vídeos reusam `frame_0000`, `frame_0004`…: são 654 arquivos para 108 nomes, e 46 nomes aparecem em mais de uma divisão do Roboflow.
3. **Duplicatas exatas:** 160 no Ayush.

**A solução, a mesma para as 4 origens: divisão por grupos.**
- Cada imagem ganha um **dHash**, um hash perceptual de 64 bits. A imagem é reduzida a 9×8 em cinza, e cada bit diz se um pixel é mais claro que o vizinho da direita. Imagens quase iguais diferem em poucos bits.
- Imagens a ≤ 8 bits de distância, ou com a mesma foto original no ai-minor, são unidas num grupo (union-find).
- Cada grupo vai **inteiro** para treino, val ou teste, em ~80/10/10. Os grupos maiores vão primeiro, e cada um vai para a divisão que está mais longe da meta.

Com isso, nenhum par de quase-duplicatas atravessa divisões. Duplicatas exatas e cópias aumentadas fora do treino são descartadas.

### 6.5 Bolas do Open Images

O Open Images V7 tem caixas para `Football`, `Volleyball (Ball)` e `Ball` (nomes conferidos na lista oficial no bloco 2). As anotações são CC BY 4.0 e as imagens CC BY 2.0. As 800 imagens baixadas (das 872 elegíveis: sem caixa *group-of*, sem desenho, com rotação 0) viram exemplos da classe **32** (`sports ball`), que já existe.

Não se cria vaga: o treino só **desloca a fronteira** da linha 32, que hoje responde a bolas pequenas em cenas de esporte (a distribuição do COCO), para também responder a bolas grandes e próximas em ambiente interno, o caso medido no bloco 1.

### 6.6 Licenças

CC BY 4.0 e CC BY 2.0 permitem uso e redistribuição com **atribuição**: nome do autor, link e licença. O dataset que sobe para o Kaggle leva um README com essa lista. Os clipes da webcam, que mostram pessoas da família, ficam só locais.

---

### 6.7 Como o dataset é montado (bloco 2)

O `implementacao/preparar_dados.py` tem 4 etapas, rodadas nesta ordem a partir de `treino_visao/`. Cada uma lê o que a anterior gravou, então dá para refazer uma sem refazer as outras.

| Etapa | Entra | O que faz | Sai |
| --- | --- | --- | --- |
| `cubo` | 3 zips em `dados/brutos/` | lê cada zip sem extrair, converte os rótulos para a classe 78 (polígono → caixa pelo mínimo e máximo dos vértices), calcula o dHash, forma os grupos e divide (6.4); grava uma imagem por vez | `images/` e `labels_humanos/` com os prefixos `aiminor_`, `ziad_` e `ayush_` |
| `bolas` | CSVs de caixas e de metadados do Open Images | filtra as caixas de bola, tira *group-of*, desenhos e imagens com rotação ≠ 0, sorteia 800 (seed 0), baixa as imagens do S3 com 8 threads e aplica a mesma divisão | os mesmos diretórios com o prefixo `oi_`, mais `atribuicao_openimages.csv` |
| `pseudo` | `images/` e `labels_humanos/` | o `yolo11m` roda numa imagem por vez (conf ≥ 0,5, sem a classe 78); a previsão com IoU > 0,5 contra uma caixa humana é descartada; é retomável (pula o que já tem rótulo) | `labels/` = caixas humanas + pseudo-rótulos |
| `conferir` | tudo | contagens por origem e divisão, tamanho das caixas a 640 px, grade de 16 imagens, README com as licenças | `grade.jpg`, `README.md` |

**Estrutura de `dados/`** (fora do Git):

```text
dados/
├── brutos/            o que veio de fora, intocado: 3 zips do Roboflow e openimages/ (CSVs + imagens/ em cache)
├── clipes/            os 4 vídeos da webcam e base.csv (só locais: têm pessoas da família)
└── novo/              o dataset que sobe para o Kaggle
    ├── images/{train,val,test}/          cubos e bolas juntos; o prefixo do nome diz a origem
    ├── labels/{train,val,test}/          o que o treino lê
    ├── labels_humanos/{train,val,test}/  só os rótulos das fontes; nome diferente para a Ultralytics ignorar
    ├── atribuicao_openimages.csv
    ├── grade.jpg
    └── README.md
```

A Ultralytics acha o rótulo de cada imagem trocando `/images/` por `/labels/` no caminho. Por isso, cubos e bolas ficam nas mesmas pastas e entram no mesmo treino. O prefixo permite reportar o teste por origem no bloco 6.

**Memória.** A primeira execução travou o notebook (7,4 GiB). Havia duas causas:
- o script guardava todas as imagens decodificadas: só as fotos de 12 MP do Ziad são 527 × 36 MB ≈ 19 GB;
- o `predict` da Ultralytics, quando recebe uma lista de caminhos, carrega todas as imagens antes de começar (`autocast_list` em `data/build.py`).

A correção foi ler uma imagem por vez e calcular o dHash numa decodificação reduzida (`IMREAD_REDUCED_GRAYSCALE_4`, 1/16 dos pixels). Além disso, cada etapa roda num cgroup com teto (`systemd-run --user --scope -p MemoryMax=2G`): se passar, o kernel mata só o script. Pico medido: 915 MiB (`cubo`), 587 MiB (`bolas`) e 1.080 MiB (`pseudo`, ~17 min na CPU).

**Resultado.**
- 2.329 imagens (1.866 / 231 / 232), 2.995 caixas humanas e 4.624 pseudo-rótulos.
- Tamanho mediano da caixa a 640 px: 148–223 px nos cubos e 42 px nas bolas. 42% das caixas de bola têm menos de 32 px: são bolas em jogo, longe da câmera.

## 7. O treino

### 7.1 Fase 1 com o backbone congelado

`freeze=11` marca `requires_grad = False` nos parâmetros das camadas 0 a 10, o backbone inteiro (`ultralytics/engine/trainer.py:389-397`). Na mesma versão, os BatchNorm dessas camadas ficam em modo `eval`: as médias e variâncias acumuladas no COCO não são recalculadas.

| Efeito | Mecanismo |
| --- | --- |
| Protege as 79 classes | o backbone, que todas usam, não deriva |
| Treino mais barato | não se calcula gradiente dos pesos do backbone |
| Suficiente para o cubo (hipótese) | as primeiras camadas de uma CNN detectam bordas, cantos e contrastes de cor (arquivo 01, Zeiler & Fergus), exatamente o que descreve uma grade de quadrados coloridos |
| Teto mais baixo | se o neck e a cabeça não bastarem, falta adaptar o próprio backbone |

O `freeze=10` proposto no `roberto_sugestoes.md` deixaria o C2PSA (camada 10) treinável. Por isso usamos 11.

### 7.2 Fase 2, só se a medição pedir

Se, depois da fase 1, o cubo ficar abaixo da meta (mAP50 ≥ 0,80 no teste) **e** as 79 classes estiverem preservadas, descongelamos tudo e treinamos ~20 épocas com taxa de aprendizado 10× menor. É a estratégia "em duas fases" do arquivo 02 (próxima de LP-FT): primeiro a cabeça se ajusta com o corpo fixo, depois o corpo se ajusta pouco, sem os gradientes grandes do início. A decisão fica com o número, não com a preferência.

### 7.3 Hiperparâmetros

Os valores e as origens estão no `plano.md`. Os mecanismos:

| Parâmetro | Mecanismo |
| --- | --- |
| `optimizer=auto` | Com menos de 10 mil iterações, a Ultralytics escolhe AdamW com $lr = 0{,}002 \cdot 5/(4+n_c) \approx 1{,}2 \times 10^{-4}$. Taxa baixa porque o ponto de partida já é bom: passos grandes o tirariam de lá |
| `imgsz=640` | Resolução de entrada. O cubo a 1 m tem poucas dezenas de px na câmera do robô; reduzir a resolução o apagaria |
| `mosaic=1.0` | Cada imagem de treino é um mosaico de 4, com escalas variadas: mais objetos pequenos e mais contextos por lote. Desligado nas últimas 10 épocas (`close_mosaic`), para o modelo terminar em imagens com a distribuição real |
| `hsv_h=0.015` (default) | Variação de matiz. O `roberto_sugestoes.md` propôs 0,1; fica para uma 2ª rodada, para mudar uma coisa por vez |
| `epochs=40`, `patience=15` | Teto de épocas e parada se o mAP de validação não melhorar em 15. Provisórios até o smoke test |

---

## 8. Como saber se funcionou

Três medidas, cada uma respondendo a uma pergunta:

| Pergunta | Medida | Meta (provisória) |
| --- | --- | --- |
| Aprendeu o cubo? | mAP50 da classe 78 no teste do cubo, por origem | ≥ 0,80 |
| Melhorou a bola? | mAP da classe 32 no teste das bolas; taxa nos clipes de 0,5 e 1 m | sair de 0% |
| Esqueceu o resto? | mAP50-95 nas 79 classes do COCO val2017, base × ajustado | queda ≤ 1,5 ponto |

**Termos usados acima.**
- **IoU** (intersection over union): área da interseção entre a caixa prevista e a verdadeira, dividida pela área da união.
- **AP** (average precision): área sob a curva precisão × revocação de uma classe, com uma detecção contando como acerto se o IoU for ≥ um limiar.
- **mAP50:** média do AP entre as classes, com limiar de IoU 0,5.
- **mAP50-95:** média do AP nos limiares de 0,5 a 0,95, de 0,05 em 0,05. Exige caixas mais justas (arquivo 05).

**A webcam como teste fora de qualquer dataset.** Os 4 clipes de 06/12 (0,5 m, 1 m, 2 m e vazio) passam pelos dois modelos com o `webcam.py`. Como os quadros são os mesmos, a diferença é só o modelo. O clipe vazio mede falsos positivos. O cubo e a bola de casa não estão em nenhum dataset de treino, então são o teste mais próximo do mundo real que temos antes da OAK-D.

---

### 8.1 Testes antes da GPU (bloco 3)

`implementacao/testes.py` roda na CPU em ~30 s. Cada teste pega um erro que não gera exceção, só um modelo pior:

| Teste | O que verifica | Como | Resultado medido |
| --- | --- | --- | --- |
| 1. Transferência | o reuso da vaga não perde peso | monta um `DetectionModel` com nc=80, aplica o `intersect_dicts` com o `yolo11n.pt` e compara a saída numa imagem aleatória; repete com nc=81 para contraste | nc=80: 499/499 tensores, diferença máxima **0**. nc=81: 448/499, com 51 tensores do `cv3` reiniciados. **Limite descoberto no bloco 4:** o teste usa o `intersect_dicts` direto; o trainer passa pelo `DetectionModel.load`, que remapeia por nome e reinicia a linha 78 |
| 2. Rótulos | a classe 78 só onde deve | toda imagem `oi_` tem rótulo humano só 32; as demais, só 78; nenhum pseudo-rótulo 78; caixas dentro de [0,1]; `labels/` começa pelos rótulos humanos | 2.329 arquivos, 0 problemas |
| 3. Vazamento | nenhuma imagem de val/test repetida no treino, entre **todas** as origens | dHash ≤ 8 bits aponta candidatos; a correlação de miniaturas 32×32 em cinza > 0,9 confirma | 3 candidatos (correlação 0,28, 0,30 e 0,79), 0 confirmados |
| 4. Superajuste | o pipeline consegue aprender: rótulos, `data.yaml`, `freeze` | 16 imagens, 10 épocas, 160 px, `freeze=11`, sem warmup, lr 1e-3; a perda tem de cair ≥ 15% | 7,69 → 5,65 (−27%); congelados só `model.0`–`model.10` (+ o `dfl`, que a Ultralytics sempre congela) |

**Duas lições do bloco.**
- **Um hash perceptual de 64 bits tem falso positivo.** Um cubo do Ziad e uma quadra de tênis ficaram a 8 bits. Por isso, o teste usa duas etapas: um critério barato e frouxo aponta candidatos, e um mais caro e preciso confirma.
- **Um smoke test precisa de passos suficientes.** Com os defaults (`warmup_epochs=3` e AdamW a ~1,2e-4), 3 épocas de 4 lotes caem inteiras no warmup, em que a lr sobe de 0, e a perda só oscila. O teste certo é superajustar poucas imagens: se nem isso a rede consegue, há algo errado nos rótulos ou na configuração.

**Limitação encontrada.** O par 0,79 é a mesma pessoa no mesmo quarto, em momentos diferentes. O Ayush vem de uma sessão só, então o teste dele mede o desempenho dentro daquela cena, de forma otimista. A generalização do cubo é medida no ai-minor, no Ziad e no cubo real dos clipes.

### 8.2 Baseline e smoke no Kaggle (bloco 4)

Na T4, com o mesmo código testado na CPU, medimos o ponto de partida e o custo do treino.

| Medida | Valor | Leitura |
| --- | --- | --- |
| COCO val2017, 79 classes (sem a 78) | mAP50-95 **0,3951**, mAP50 0,5533 | bate com os 39,5 publicados pela Ultralytics nas 80: o pipeline de avaliação está certo e é a régua do esquecimento |
| Cubo, teste por origem | mAP50 0,02 / 0,00 / 0,11 (ai-minor / Ziad / Ayush) | o modelo base não conhece o cubo; o 0,11 do Ayush é o secador disparando no cubo perto do rosto |
| Bola, teste do OI | mAP50 0,64 | o OI está perto do domínio do COCO; a bola de casa (0% na webcam) é medida nos clipes |
| Smoke sem cache (10% do treino, 44 iterações) | 1,1 it/s, 2,67 GB de GPU | o gargalo é a CPU: 4 núcleos decodificando JPEG e montando mosaicos, e o COCO lido do `/kaggle/input` (aviso "Slow image access") |
| Smoke com `cache=ram`, 2ª época | 13,2 s, contra 50,3 s | as imagens já decodificadas e reduzidas a 640 ficam na RAM; a GPU deixa de esperar |
| Otimizador | AdamW, lr 1,19e-4 | o `lr/pg0` do `results.csv` bate com 0,002·5/(4+80) |

**Por que o mesmo modelo deu números diferentes na CPU e na GPU.** No Ayush, 0,1164 na CPU (batch 16) e 0,1086 na T4 (batch 32). A validação da Ultralytics agrupa imagens de proporção parecida em lotes retangulares, e o preenchimento (*padding*) de cada imagem depende do lote. Na GPU, a inferência ainda roda em fp16. A diferença é pequena, mas é do tamanho de efeitos que queremos medir; por isso base e ajustado são sempre comparados no mesmo ambiente e com o mesmo batch.

**Um sinal precoce.** Na validação do smoke de 1 época, o cubo já subiu para mAP50 0,30 (recall 0,96, precisão 0,04): a linha 78 aprendeu a disparar em cubos, mas ainda dispara em muita coisa. É o que se espera de uma linha que começou do zero (seção 3) e viu 44 lotes.

## 9. Onde cada coisa roda e por quê

| Etapa | Onde | Por quê |
| --- | --- | --- |
| Preparar dados, testes, webcam | notebook (i5-13420H, 7,4 GiB, sem GPU) | trabalho pequeno; a webcam está aqui; dados privados (clipes) não saem da máquina |
| Treino e validação no COCO | Kaggle, T4 | **medido no bloco 4**: sem cache, 6,8 min por época (~4,5 h para 40); com `cache=ram`, projeção de ~1–1,5 h. Na CPU, seriam dias. O COCO (27,6 GB) já está no Kaggle como dataset anexável, sem download |
| Conversão para a OAK-D (RVC2) | depois | fora do escopo de hoje |

O notebook do Kaggle **só chama** os scripts testados localmente. Assim, a GPU roda exatamente o código que foi conferido na CPU.

---

## 10. Perguntas e respostas possíveis 

<details><summary>Por que não treinar um detector só com os 4 objetos?</summary>

Num detector fechado, toda caixa tem de ganhar uma das classes da cabeça. Com 4 classes, uma mochila só tem 4 nomes possíveis e pode virar cubo. Com 80, ela tem `backpack` para absorvê-la. Além disso, uma troca de objeto pelo professor por algo do COCO continua detectável.
</details>

<details><summary>Por que reusar a vaga do secador e não acrescentar a 81ª classe?</summary>

Porque na Ultralytics a largura interna do ramo de classes depende de `nc` (`head.py:123`). Com 81, 4 das 5 camadas do `cv3` mudam de formato nas 3 escalas e começam aleatórias. Com 80, todas as camadas são copiadas, e só o significado da linha 78 muda.
</details>

<details><summary>Se o backbone está congelado, como o modelo aprende uma coisa nova?</summary>

O neck (camadas 11 a 22) e a cabeça continuam treináveis, 1.258.608 parâmetros, 48% do modelo (medido). Eles recombinam as características genéricas do backbone (bordas, cantos, cor) num detector de cubo. Se isso não bastar, a fase 2 descongela tudo.
</details>

<details><summary>Como você sabe que o modelo não decorou os datasets?</summary>

Por três evidências:
- o teste é reportado por origem;
- quadros de vídeo vizinhos ficam no mesmo lado da divisão;
- duplicatas são removidas por hash;
- o cubo e a bola reais nos clipes não estão em nenhum dataset.
</details>

<details><summary>Por que pseudo-rótulos e não rotular tudo à mão?</summary>

São ~2 mil imagens com dezenas de classes possíveis por imagem. O `yolo11m` rotula as 79 classes com erro baixo, e a correção humana fica na inspeção por amostragem. Sem nenhum rótulo, as pessoas e os móveis dessas fotos ensinariam fundo, e as classes `person` e `chair` piorariam.
</details>

---

## Fontes

- Código da Ultralytics, ramo `main` lido em 06/12/2026: `nn/modules/head.py:123-137` (largura `c3` e o ramo `cv3`), `utils/torch_utils.py` (`intersect_dicts`), `engine/trainer.py:389-397` (`freeze`), `cfg/models/11/yolo11.yaml` (índices das camadas), `cfg/default.yaml` (defaults).
- Orientação sobre replay: ultralytics/ultralytics issue #12697 e fórum community.ultralytics.com (snippet, não lido inteiro).
- Torralba & Efros (2011), *Unbiased Look at Dataset Bias*, CVPR: viés de dataset entre bases com as mesmas classes.
- Datasets: Roboflow Universe `ai-minor/rubiks-cube-detector` (v4), `ziads-workspace-2sz5p/cube-tracker-nihd1`, `ayush-anand-6nghe/rubiks-cube-detection-crwey` (todos CC BY 4.0); COCO 2017 (`awsaf49/coco-2017-dataset` no Kaggle); Open Images V7.
- Teoria: `physical_ai/estudo/fine-tuning-cnns/` (01 a 06).
