# Plano: fine-tuning do YOLO11n com o cubo mágico (Kaggle) e teste na webcam

Versão de 06/12/2026, aprovada pelo Roberto. Os valores marcados como provisórios são medidos no bloco indicado; toda troca entra em "Mudanças".

## Contexto

O `docs/roberto_sugestoes.md` (seção 6) conclui que o detector da OAK-D precisa reconhecer o cubo mágico, que não está no COCO, sem perder as 80 classes (bola de vôlei → `sports ball`, garrafinha → `bottle`, urso → `teddy bear`). Hoje, domingo, sem robô, o objetivo é treinar a primeira versão no Kaggle e comparar o `yolo11n.pt` base com o fine-tunado na webcam do notebook. Em paralelo, gerar material de estudo sobre fine-tuning de CNNs no vault `physical_ai/estudo/`.

Decisões já tomadas com o Roberto:
- **Reusar uma vaga do COCO** (nc continua 80): a classe 78 `hair drier` vira `rubiks_cube`.
- Ele tem conta no Roboflow (faz os forks e os exports).
- Em casa ele tem **urso, garrafinha, bola e um cubo mágico** (o cubo apareceu depois da aprovação). O cubo entra nos clipes da webcam: no base deve dar ~0%, e no ajustado é a medida do conceito novo em fotos que não vêm de nenhum dataset de treino.
- O estudo vai em `physical_ai/estudo/fine-tuning-cnns/`.

Execução em blocos, um por vez, cada um com evidência executada (progresso em `progresso.md`).

## Achados da pesquisa (com origem)

| Achado | Origem |
| --- | --- |
| `c2, c3 = ..., max(ch[0], min(self.nc, 100))`; o cv3 tem `DWConv(x,x)`, `Conv(x,c3,1)`, `DWConv(c3,c3)`, `Conv(c3,c3,1)` e `Conv2d(c3,nc,1)` | `ultralytics/nn/modules/head.py:123-137` (main, 06/12/2026) |
| No yolo11n, ch[0]=64. Com nc=80, c3=80; com nc=81, c3=81. **Todo o ramo de classificação muda de formato**, nas 3 escalas, e não só a última conv | conta a partir da linha acima e de `yolo11.yaml` (escala n: largura 0,25) |
| A carga dos pesos usa `intersect_dicts`, que só copia chaves de formato igual. O que mudou fica aleatório | `ultralytics/utils/torch_utils.py`, `BaseModel.load` em `nn/tasks.py` |
| `freeze=N` congela `model.0.` até `model.{N-1}.`. O backbone do YOLO11 vai de 0 a 10 (C2PSA no 10), então **`freeze=11` congela o backbone inteiro**. O `freeze=10` do doc deixa o C2PSA treinável. O BN das camadas congeladas fica em `eval()` | `engine/trainer.py:389-397`; `cfg/models/11/yolo11.yaml:30` |
| `optimizer=auto`: com menos de 10 mil iterações, AdamW com `lr = 0.002·5/(4+nc)` ≈ 1,19e-4 para nc=80 | `engine/trainer.py` `build_optimizer` (relato do subagente) e **medido no bloco 4**: `lr/pg0` = 0,000119 no `results.csv` do smoke |
| Mantenedor da Ultralytics: treinar só com a classe nova causa esquecimento catastrófico; misturar com um subconjunto do COCO | issue #12697 e fórum community.ultralytics.com/t/…/1854 (snippet, não lido inteiro) |
| A ultralytics 8.4.228 é a última no PyPI; o Docker do projeto usa a 8.4.225. A Luxonis (`luxonis/tools`, ModelConverter) lista o YOLO11 n–x para RVC2 | pypi.org/project/ultralytics; github.com/luxonis/tools |
| Kaggle: T4×2 ou P100, ~30 h/semana, sessão de ~12 h, 20 GB em `/kaggle/working` | fontes secundárias: **conferir na tela da conta** |

## Por que reusar uma vaga e não fazer 81 classes

**Como funciona.** O `yolo11n.pt` tem, em cada uma das 3 escalas (P3, P4, P5), um ramo `cv3` que transforma o mapa de características num vetor de 80 logits por posição. A classe 78 (`hair drier`) é só um canal de saída: a linha 78 do `Conv2d(c3, 80, 1)` e o bias 78. Com um `data.yaml` de 80 nomes em que o 78 se chama `rubiks_cube`, a rede tem exatamente o mesmo formato. Todos os pesos são transferidos (o log mostra "Transferred 499/499"). As 79 classes começam com a precisão do COCO, e só o canal 78 precisa aprender um conceito novo. **Corrigido no bloco 4:** a linha 78 **não** herda os pesos do secador. A ultralytics 8.4.228 remapeia as linhas do `cv3` por nome de classe (`nn/tasks.py:384-451`, `_remap_cls_by_names`); `rubiks_cube` não existe no checkpoint, então a linha 78 fica com a inicialização nova (pesos aleatórios e o bias de prior, ~−11,5/−10,2/−8,8 nas 3 escalas), e as outras 79 são copiadas. O canal é aprendido do zero sobre características todas transferidas, pelos gradientes dos exemplos de cubo e pelos negativos (todas as caixas de COCO sem cubo).

**Por que não 81.** Com nc=81, o `c3` passa de 80 para 81, e as convoluções `Conv(x,c3,1)`, `DWConv(c3,c3)`, `Conv(c3,c3,1)` e `Conv2d(c3,81,1)` mudam de formato. O `intersect_dicts` descarta todas, nas 3 escalas, e o ramo de classificação começa aleatório. O backbone, o neck e a regressão de caixa (cv2) sobrevivem, mas as 80 classes precisam ser reaprendidas a partir do replay. Isso pede mais imagens do COCO, mais épocas e mais cota de GPU, e o resultado tende a ficar abaixo dos 39,5 de mAP originais, porque 12 mil imagens não substituem as 118 mil do treino original.

| | Reusar vaga (nc=80) | 81 classes |
| --- | --- | --- |
| Pesos transferidos | 100% | sem o ramo de classificação inteiro (3 escalas) |
| Ponto de partida das 79 classes COCO | mAP original | do zero na classificação |
| O que se perde | a classe `hair drier` (a mais rara do COCO e irrelevante para a prova) | nada em princípio, mas o mAP cai na prática |
| Custo de treino | menor | maior (mais replay e mais épocas) |
| Para a OAK-D (RVC2) | igual: 80 saídas | 81 saídas, custo desprezível |

O limite dessa estratégia: cada classe nova consome uma vaga. Para uma 2ª classe (ex.: `volleyball`, se o `sports ball` com HSV não bastar), reusa-se outra classe rara e irrelevante, como `toaster` (70). Para mais de 3 ou 4 classes novas, a perda de classes começa a pesar, e o caminho de 80+k com cópia manual das linhas antigas para a cabeça maior volta a valer a pena.

## Estratégia de fine-tuning escolhida

1. **Replay do COCO, obrigatório.** São ~12 mil imagens aleatórias do train2017 com os rótulos YOLO da Ultralytics. As imagens que contêm `hair drier` saem, para nenhum rótulo 78 antigo contradizer o cubo. Amostra uniforme, e não por distratores, para preservar a distribuição de classes que o modelo já aprendeu. O valor de 12 mil é provisório (bloco 5).
2. **Fase 1 com o backbone congelado (`freeze=11`).** O cubo é uma grade de quadrados coloridos de alto contraste, e as bordas, cantos e texturas do backbone COCO já representam isso. Congelar protege as 79 classes e reduz o backward. O neck e a cabeça treinam.
3. **Fase 2, condicional:** tudo descongelado, com lr 10× menor e ~20 épocas, só se o cubo ficar abaixo da meta com as 79 classes preservadas. É o "em duas fases" do doc, decidido pela medição e não de antemão.
4. **Sem destilação (LwF):** não é nativa na Ultralytics, e o replay já cobre o esquecimento.
5. **Augmentação:** os defaults (mosaic 1.0, scale 0.5, fliplr 0.5, `hsv_h` 0.015). O `hsv_h=0.1` do doc fica para uma 2ª rodada, para não mudar duas coisas de uma vez. O default foi calibrado no COCO, e o cubo é invariante ao matiz por construção (6 cores).
6. **Hiperparâmetros:** `imgsz=640`, `epochs=40`, `batch=32`, `optimizer=auto` (dá AdamW ~1,2e-4), `close_mosaic=10`, `patience=15`, `cache=ram`, uma T4. Medido no bloco 4: AdamW 1,19e-4 confirmado, 2,67 GB de GPU com batch 32, e o dataloader é o gargalo sem `cache=ram` (ver "Mudanças").
7. **Rótulos parciais:** as fotos de cubo recebem pseudo-rótulos das outras 79 classes pelo `yolo11m.pt` (conf ≥ 0,5). Sem isso, a mão que segura o cubo ensinaria que `person` é fundo. Hoje a correção é só por inspeção de uma grade de amostras, sem correção à mão de tudo.

**Conta de cômputo (estimativa):** o yolo11n faz 6,6 GFLOPs por imagem no forward; o treino custa ~3× isso, ~20 GFLOPs. ~13,5 mil imagens dão ~2,7e14 FLOPs por época. Numa T4 (65 TFLOPs fp16) com MFU de 10–20%, são 20–40 s por época só de GPU. O gargalo provável é o dataloader (mosaic na CPU, ~4 núcleos): 90–160 s por época. Com 40 épocas, **~1–2 h de T4**, mais ~5 min de validação final. Cabe numa sessão. **Medido no bloco 4:** sem cache, 1,1 it/s (6,8 min por época completa, ~4,5 h para 40); com `cache=ram`, a 2ª época do smoke (44 iterações + validação de 1.231 imagens) levou 13,2 s, o que projeta ~1,5 a 2,2 min por época e **~1–1,5 h** para 40, mais o carregamento do cache.

## Datasets confirmados

| Dataset | Licença | Uso | Motivo |
| --- | --- | --- | --- |
| COCO 2017 no Kaggle (`awsaf49/coco-2017-dataset`, 27,6 GB, train/val/annotations) | CC BY 4.0 (anotações). A página do Kaggle diz CC BY-SA 4.0 | **Usar**: anexar ao notebook (sem download) | replay e validação do esquecimento |
| Rótulos YOLO `coco2017labels.zip` (49 MB, release ultralytics/assets) | idem | Usar | evita converter o JSON |
| Roboflow `ai-minor/rubiks-cube-detector` (233 imagens, v5) | CC BY 4.0 | **Usar**: Scrambled+Solved → 78 | fotos reais, cubo pequeno no chão e em mochila, vários cubos: o domínio mais próximo do robô |
| Roboflow `ziads-workspace-2sz5p/cube-tracker-nihd1` (527 imagens, 0 versões → fork) | CC BY 4.0 | **Usar** | fotos reais de perto, de vários ângulos |
| Roboflow `ayush-anand-6nghe/rubiks-cube-detection-crwey` (654 imagens, 0 versões → fork) | CC BY 4.0 | **Usar com ressalva** | quadros de webcam com o cubo na mão. São de vídeo: divisão por grupos de quase-duplicatas, para evitar vazamento (ver "Mudanças") |
| Roboflow `rubiks-cube/rubik-s-cube-za7vo` (5,1 mil) | CC BY 4.0 | Não usar agora | renders sintéticos em fundo preto: diferença de domínio |
| Roboflow `swollens-workshop/rubik-cube-v2`, `rubix-cube-solver/rubix-cube-pypgr` | CC BY 4.0 | Não usar | rotulam padrões de face (OLL/PLL) ou só a face, não o cubo inteiro |
| Open Images V7 (`Volleyball (Ball)`, `Teddy bear`, `Bottle`) | CC BY 4.0 (anotações) / CC BY 2.0 (imagens) | Fora de hoje | só se a bola de vôlei virar classe própria |
| LVIS e Objects365 | — | Não | não têm o cubo mágico |

Licença CC BY 4.0: exige atribuição. O README do dataset no Kaggle e o `plano.md` listam os autores e as URLs.

## Onde fica cada coisa

`turtlebot4/treino_visao/` (repositório isac, conforme o AGENTS.md):
- `plano.md`: o conteúdo deste plano, no template da skill ml-guiado; `progresso.md`; `relatorio.md` (no fim).
- `implementacao/`:
  - `README.md` e `requirements.txt` (`ultralytics==8.4.228`);
  - `preparar_dados.py`: `cubo` (local: junta os zips do Roboflow, mapeia para 78, deduplica por hash, divide treino/val/teste por origem, pseudo-rótulos, grade de conferência) e `coco` (Kaggle: subconjunto com symlinks + rótulos, sem as imagens de `hair drier`, val de 1.000 para as épocas);
  - `avaliar.py`: `model.val` nos dois modelos (COCO val sem a classe 78 e teste do cubo), mAP por classe e por tamanho, uma linha por execução em `resultados/execucoes.csv`;
  - `webcam.py`: os dois modelos no **mesmo quadro**, lado a lado, com ms por quadro. Aceita `--fonte 0` ou um vídeo gravado. `--gravar` salva o clipe fixo e um CSV por quadro (modelo, classe, conf, área em px);
  - `testes.py`;
  - `notebook_fonte.py` → `notebook_gpu.ipynb`, gerado por `~/.claude/skills/ml-guiado/scripts/gerar_notebook.py`.
- Orçamento: a referência é o CLI da Ultralytics (`yolo train`/`val`/`predict source=0 show=True`, 0 linhas). Nosso código, ~350–450 linhas no total, só para o que a biblioteca não faz: juntar e deduplicar datasets, pseudo-rótulos, subconjunto do COCO, comparação lado a lado e CSV. O treino em si é o `yolo train` chamado pelo notebook.
- No `.gitignore`: `treino_visao/dados/`, `runs/`, `*.pt`, vídeos.
- Ambiente local: venv `treino_visao/.venv` (torch CPU + `implementacao/requirements.txt`), ignorado pelo Git. A imagem Docker fica intocada.

## Blocos (um por resposta, parando depois de cada um)

0. **Em paralelo, no início:** 2 subagentes de estudo em segundo plano (seção abaixo). Roberto faz os 3 downloads do Roboflow (passo a passo: ai-minor → Download Dataset v5, formato YOLOv8; Ziad e Ayush → Fork → Generate Version sem augmentação → Export YOLOv8). Os zips vão para `treino_visao/dados/brutos/`. Eu escrevo o `plano.md` e o `progresso.md`.
1. **Ambiente + baseline na webcam (CPU).** Venv, `webcam.py` só com o `yolo11n.pt`. Roberto mostra urso, garrafa e bola a 0,5, 1 e 2 m. Gravar o **clipe fixo** (~60 s, os 3 objetos + trechos sem alvo). Evidência: a taxa de detecção por classe no clipe, as confs e os ms por quadro na i5-13420H.
2. **Dados do cubo (CPU).** `preparar_dados.py cubo`. Evidência: as contagens por origem e por split, as duplicatas removidas, a grade de 16 imagens com caixas (cubo + pseudo-rótulos) e a distribuição do tamanho das caixas em px. Roberto sobe `dados/cubo/` como Kaggle Dataset privado.
3. **Testes (CPU):**
   - (1) troca de nome da vaga: "Transferred N/N" e saídas idênticas ao `yolo11n.pt` nas classes ≠ 78;
   - (2) os rótulos do COCO-subset não têm a classe 78 e os do cubo têm 78;
   - (3) nenhuma imagem do teste está no treino (hash);
   - (4) mini-treino de 3 épocas em 32 imagens, `imgsz=160`: a perda cai.
4. **Kaggle: baseline + smoke (GPU).** Conferir as GPUs e a cota. `avaliar.py` no `yolo11n.pt`: COCO val (esperado ~39,5 de mAP50-95, segundo a Ultralytics) e teste do cubo (esperado ~0). 1 época com `fraction` pequena: s/época, `mem_max_gb` e o otimizador escolhido. Atualizar as estimativas no `plano.md`.
5. **Treino fase 1 (GPU, Save & Run All).** O `yolo train` com a configuração acima. Evidência: o `results.csv` (loss e mAP por época) e o `best.pt` no output.
6. **Avaliação.** `avaliar.py` base × fine-tunado. **Metas provisórias:**
   - queda de ≤ 1,5 ponto de mAP50-95 nas 79 classes;
   - cubo com mAP50 ≥ 0,80 no teste;
   - mAP de objetos pequenos reportado à parte.

   **Regra de escolha da época (fixada em 06/12/2026, antes de ver o teste por época):**
   1. Candidata: a **época 40** (`epoch39.pt`), o fim planejado do treino.
   2. Ela é aceita se, na T4 com batch 32: COCO val2017, 79 classes, mAP50-95 **≥ 0,3801** (base 0,3951 − 1,5) **e** cubo com mAP50 **≥ 0,80 no ai-minor e no Ziad**. O Ayush é só reportado (mesma cena no treino e no teste, bloco 3).
   3. Se falhar: medir os 40 checkpoints no split **val** do cubo e da bola (231 imagens, nunca usado para ajustar pesos) e escolher a **última época** que cumpre as mesmas duas metas, com o cubo medido no val. O teste é reportado só para a época escolhida.
   4. A tabela do teste por época serve para mostrar a curva, nunca para escolher. Motivo: escolher o máximo entre 40 medidas num teste de 34–53 imagens seleciona também o ruído favorável (viés de seleção; Cawley e Talbot, JMLR 2010).

   Na webcam: o **mesmo clipe** pelos dois modelos (urso, garrafa e bola sem piora de mais de 10 p.p.), mais fotos de teste do cubo na tela do celular, só como checagem qualitativa. Decide se a fase 2 roda.
7. **(Condicional) fase 2** e **relatório** (`relatorio.md` a partir do CSV). Fora de hoje: export para RVC2 e fotos com a OAK-D.

Execução no Kaggle: o notebook clona o repositório público `isasthe/turtlebot4` (o push precisa do seu OK antes) e anexa o COCO e o dataset do cubo. Roberto roda e traz de volta as linhas do CSV e o `best.pt`. Commits pequenos no repositório isac, um por bloco.

## Estudo relacionado

Material de teoria (transfer learning, estratégias, esquecimento, detectores, dados, Kaggle) em `physical_ai/estudo/fine-tuning-cnns/`, fora deste repositório.

## Verificação

- O bloco só termina com a evidência executada no formato da skill (Feito / Evidência / Como funciona / Por que assim / Conceitos novos / Sinal de erro / Mudou no plano / Próximo).
- `python implementacao/testes.py` passa na CPU antes de qualquer GPU.
- No fim de cada bloco de código, `git diff --stat` e as listas "Verificado" e "Não verificado".
- Os números do relatório saem do `resultados/execucoes.csv`, nunca digitados.

## Riscos

- O Roboflow exige um fork e uma versão gerada para 2 dos 3 datasets → passo a passo no bloco 0. Se travar, o treino segue só com o ai-minor + Ziad.
- Pseudo-rótulos ruins (mão como `person` com conf baixa) → a grade de inspeção no bloco 2. Se for o caso, subir o conf ou usar o `yolo11l`.
- Cubo a mais de 1 m vira objeto pequeno (13 px a 1 m na prévia 320×240, seção 7 do doc) → reportar o mAP small. Isso só se mede de verdade com a OAK-D.
- Cota do Kaggle → smoke test antes; checkpoints a cada época (padrão da Ultralytics, `last.pt`); `resume=True` se a sessão cair.

## Mudanças

| Data | Mudança | Motivo (medição ou decisão) |
| --- | --- | --- |
| 06/12/2026 | Plano aprovado | — |
| 06/12/2026 | Venv local passa a ser `treino_visao/.venv` | Roberto criou o venv ali; o VS Code usa esse. Um só ambiente |
| 06/12/2026 | Clipes: 4 de 15 s (0,5 m, 1 m, 2 m, vazio) com urso, garrafa, bola **e cubo** | com o objeto presente em todo quadro, a fração de quadros com detecção é a taxa de detecção; o cubo real de casa vira teste fora dos datasets |
| 06/12/2026 | Bolas entram no fine-tune como **`sports ball` (classe 32)**: ~500–1.000 imagens do Open Images V7 (`Football`, `Volleyball (Ball)`, `Ball`; anotações CC BY 4.0, imagens CC BY 2.0), com pseudo-rótulos do `yolo11m` nas outras classes e as caixas de bola do Open Images como verdade. Avaliação: mAP da classe 32 no split de teste delas + clipes da webcam | Baseline do bloco 1: a bola de casa saiu 0% como `sports ball` a 0,5/1/2 m (`handbag` a 0,5 m). Não gasta vaga: só reforça uma classe existente. Decisão do Roberto |
| 06/12/2026 | ai-minor: **v4** (a v5 deu "Download Unavailable"). A v4 tem augmentação ×3 só no treino (rotação ±30°, brilho, ruído); valid 48 e teste 24 são originais. Ziad e Ayush: fork + v1 sem pré-processamento nem augmentação | O teste do cubo usa só imagens originais; as cópias aumentadas ficam no treino, então não vazam |
| 06/12/2026 | Divisão treino/val/teste **refeita por grupos de quase-duplicatas** nas 4 origens: dHash de 64 bits, imagens a ≤ 8 bits de distância (ou mesma foto original, no ai-minor) formam um grupo, e cada grupo vai inteiro para uma divisão (~80/10/10). Duplicatas exatas e cópias aumentadas fora do treino saem | Bloco 2: no Ayush, vários vídeos reusam os nomes `frame_NNNN`. São 654 arquivos para 108 nomes, e 46 desses nomes estão em mais de uma divisão do Roboflow, com 160 hashes repetidos. A divisão original vazava, e a divisão "por blocos de quadros" do plano não era aplicável |
| 06/12/2026 | Open Images: só as divisões `validation` e `test` do OI (1.344 imagens com bola), sem o CSV de treino de 2,2 GB. Ficam de fora as imagens com caixa *group-of* ou *depiction* e as com rotação ≠ 0. Das 872 elegíveis, 800 sorteadas (seed 0). Bolas de outros esportes presentes na mesma imagem (tênis, golfe, rúgbi, críquete) também entram como 32. A atribuição CC BY 2.0 de cada imagem fica em `atribuicao_openimages.csv` | caixa *group-of* cobre várias bolas e ensina caixa errada. Na rotação ≠ 0 a caixa vale para a imagem girada, mas o arquivo do S3 não está girado. O COCO chama de `sports ball` qualquer bola |
| 06/12/2026 | Pseudo-rótulos: descarta a detecção do `yolo11m` que tem IoU > 0,5 com uma caixa humana (de qualquer classe), em vez de descartar "a classe 32 nas imagens de bola" | uma regra cobre os dois casos: o cubo chamado de outra coisa e a bola rotulada duas vezes. Uma bola extra que o OI não rotulou continua ganhando rótulo |
| 06/12/2026 | Imagens maiores que 1280 px no lado maior são reduzidas a 1280 | o treino roda a 640; o Ziad (4032×3024) caiu de 275 MB para 105 MB. Imagens já menores são copiadas byte a byte, sem recodificar o JPEG. Dataset final: 504 MB |
| 06/12/2026 | Teste 3 confirma candidato do dHash com a correlação de miniaturas 32×32 (> 0,9). Teste 4 é um superajuste de 16 imagens (10 épocas, `warmup_epochs=0`, lr 1e-3), em vez de 3 épocas com os defaults | o dHash sozinho deu falso positivo entre cenas sem relação. Com os defaults, as 12 iterações caíam todas no warmup e a perda não saía do ruído |
| 06/12/2026 | O mAP do teste do Ayush é lido como **dentro da mesma cena** (otimista), e não como generalização | todos os quadros têm a mesma pessoa e o mesmo quarto. Nenhuma divisão separa isso |
| 06/12/2026 | A linha 78 começa da inicialização nova, não do secador | Bloco 4: o log do treino mostra "Remapped 79/80 cls head rows from pretrained weights by class name". Conferido localmente pelo caminho do trainer (`DetectionModel.load` com os nomes do `data.yaml`): 79/80 linhas iguais ao checkpoint nas 3 escalas e a 78 diferente. O teste 1 media o `intersect_dicts` direto e não pegou isso. Características (backbone, neck, `cv2` e as 4 primeiras camadas do `cv3`) continuam 100% transferidas |
| 06/12/2026 | `cache=ram` no treino | Bloco 4, smoke sem cache: 1,1 it/s com 4 CPUs (decodificar JPEG + mosaic) e leitura lenta do `/kaggle/input` no COCO (aviso "Slow image access", 6,3 MB/s). Com `cache=ram`, a 2ª época do smoke levou 13,2 s contra 50,3 s. O cache do treino pede ~2× o tamanho das imagens a 640 (margem da Ultralytics, `data/base.py:454`), ~25 GB de 29 GB livres: se não couber, a Ultralytics avisa e treina sem cache |
| 06/12/2026 | Fase 1 parou na época 16 (`patience=15`) e o `best.pt` é a **época 1**. Comparação em `resultados/execucoes.csv` usa também o `last.pt` (época 16) | Bloco 5: o critério da Ultralytics é o mAP50-95 médio das 80 classes no val das épocas (`utils/metrics.py:1074`, peso 1 no mAP50-95). O cubo é 1 de 80 classes, então a seleção acompanha o esquecimento nas outras 79 e ignora o ganho no cubo. Época 1 × 16, mAP50 do cubo: ai-minor 0,60 × 0,89, Ziad 0,81 × 0,94, Ayush 0,67 × 1,00 |
| 06/12/2026 | Medido: 79 s por época com `cache=ram` (16 épocas em 1.268 s); AdamW com pico de lr 1,13e-4 | `optimizer=auto` decide pelo nº de iterações nominais, ⌈13.866/64⌉ × épocas (`engine/trainer.py:330`): 8.680 < 10.000 dá AdamW. Com 47 épocas ou mais, a mesma configuração trocaria para MuSGD com lr 0,01; em novas rodadas, fixar `optimizer=AdamW lr0=0.000119` |
| 06/12/2026 | Base × ajustado medidos sempre no mesmo ambiente (Kaggle, GPU, batch 32) | Bloco 4: o mesmo `yolo11n.pt` deu 0,1164 (CPU, batch 16) e 0,1086 (T4, batch 32) de mAP50 no Ayush, e 0,6291 × 0,6380 na bola. A validação usa lotes retangulares (o preenchimento depende do lote) e fp16 na GPU |
| 06/12/2026 | Regra de escolha da época fixada (bloco 6): época 40 se cumprir COCO ≥ 0,3801 e cubo ≥ 0,80 no ai-minor e no Ziad; senão, a última época que cumpre as metas no split val | A fase 1 foi repetida com `patience=0 save_period=1` (40 checkpoints medidos no teste). A regra foi fixada antes de ver essa tabela, para o teste não escolher o modelo. Até então, só o val misto por época tinha sido visto no log |
| 06/12/2026 | **Nenhuma época da fase 1 cumpre as duas metas** | Medido (T4, 40 checkpoints, `resultados/execucoes.csv`): o COCO cai de 0,3951 para 0,3838 na época 1, chega a 0,3640 na 5 e se estabiliza em 0,369–0,371 da 10 à 40. Só a época 1 fica ≥ 0,3801, e ela tem cubo 0,60 no ai-minor. A época 40 tem cubo 0,930/0,941 (ai-minor/Ziad) e COCO 0,3695 (−2,56 pontos). Pela regra, a época 40 falha; o passo 3 da regra não tem candidata, porque nenhuma época depois da 1 passa no COCO. Próximo passo é decisão do Roberto |
| 07/12/2026 | **Opção A (`freeze=23`, só a cabeça treina) aceita pela regra: época 40** | Medido (T4, 40 checkpoints, `resultados/execucoes.csv`, `resultados/cabeca/`): COCO 79 classes 0,3872 (−0,79 ponto; limite 0,3801), cubo mAP50 0,866 no ai-minor e 0,865 no Ziad (meta 0,80), Ayush 0,844, bolas OI 0,780 (base 0,638). Contra a época 40 com `freeze=11`: −0,06/−0,08 no cubo, +1,8 ponto no COCO. Mesmo só com a cabeça, o COCO cai 0,5 ponto na época 1 e fica em 0,385–0,388 depois. Treino de 50,6 min (76 s/época: congelar o neck quase não acelera, o gargalo é o dataloader). Peso em `pesos/versao2_final_ep40.pt` |
| 08/12/2026 | **`fase1_ep30.pt` passa a ser o candidato principal ao robô**; `versao2_final_ep40.pt` fica como reserva | Decisão do Roberto, contra a regra do bloco 6 (a fase 1 fica em 0,369–0,371 no COCO, abaixo de 0,3801). Na OAK-D, só o `ep30` viu o cubo na cena de teste; na webcam, 08/12, nos mesmos 1145 quadros: cubo em 59% × 22%, garrafa 79% × 78%, urso 61% × 60%, bola 45% × 51% |
