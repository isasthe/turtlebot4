# Progresso: fine-tuning do YOLO11n com o cubo mágico

**Plano:** plano.md (versão de 06/12/2026) · **Modo:** projeto completo

## Blocos

| # | Etapa | Onde | Estado | Evidência |
| --- | --- | --- | --- | --- |
| 0 | Plano, estudo em paralelo, downloads do Roboflow | local | concluído (zips pendentes) | `plano.md`; estudo em `physical_ai/estudo/fine-tuning-cnns/` |
| 1 | Ambiente + baseline na webcam | CPU | concluído | yolo11n nos clipes de 06/12 12:12-12:16: urso 88/98/12%, garrafa 99/100/6%, bola 0/0/0% (0,5/1/2 m); `vazio` 0 falsos positivos nos alvos; 65-72 ms/quadro |
| 2 | Dados do cubo e das bolas | CPU | concluído (upload no Kaggle pendente) | `dados/novo`: 2.329 imagens (1.866/231/232), 2.995 caixas humanas, 4.624 pseudo-rótulos; grade de 16 conferida; pico 1.080 MiB |
| 3 | Testes de correção | CPU | concluído | `testes.py` 4/4 em 28 s, pico 1.047 MiB: 499/499 tensores e saída idêntica (diferença 0); 2.329 rótulos sem problema; 0 quase-duplicatas confirmadas entre treino e val/test; perda 7,69 → 5,65 no superajuste |
| 4 | Baseline + smoke no Kaggle | GPU | concluído | T4, ultralytics 8.4.228, torch 2.11+cu130: testes 1-3 passam com o dataset do Kaggle; `coco`: 117.266 rótulos, 189 com secador fora, replay 12.000, val 5.000 (11 caixas 78 removidas); baseline COCO val 79 classes mAP50-95 **0,3951** (publicado 39,5); smoke 10%: 1,1 it/s sem cache, 2,67 GB de GPU, AdamW 1,19e-4; com `cache=ram`, 13,2 s na 2ª época |
| 5 | Treino fase 1 | GPU | concluído | parada na época 16 (`patience`), 79 s/época; `best.pt` = época 1: COCO 79 classes 0,3951 → 0,3838 de mAP50-95, cubo mAP50 0,60/0,81/0,66, bola OI 0,64 → 0,74 (T4). `last.pt` = época 16 (CPU): cubo 0,89/0,94/1,00, bola 0,80; COCO do `last.pt` não medido |
| 6 | Avaliação base × ajustado | GPU + CPU | em andamento | fase 1 repetida com 40 checkpoints (épocas 1–16 iguais à rodada anterior); época 40: COCO 0,3695 (limite 0,3801), cubo 0,930/0,941/1,000, bola OI 0,810. Nenhuma época cumpre as duas metas. Clipes (CPU, base × época 30, `dados/clipes/fase1_ep30.csv`, local): cubo real em 74% dos quadros a 0,5 m e 61% a 1 m (base 0%), 0 falsos positivos no clipe vazio; garrafa e urso iguais ou melhores; a bola laranja e azul do clipe fica sem `sports ball` nos dois modelos (0–2% dos quadros). Opção A (`freeze=23`, versão 2 de `yolo11n-cubo-bolas1`): **época 40 aceita pela regra**, COCO 0,3872, cubo 0,866/0,865 (ai-minor/Ziad), Ayush 0,844, bolas OI 0,780 → `pesos/versao2_final_ep40.pt`. Clipes (CPU, contra a época 30 de `freeze=11`, `dados/clipes/cabeca_ep40.csv`, medido com o nome antigo do peso): cubo em 6% dos quadros a 0,5 m (ep30: 74%; escore 0,00–0,13 onde a ep30 dá 0,28–0,49) e 41% a 1 m (ep30: 61%, mas conf 0,54 contra 0,33); `sports ball` em 24% dos quadros a 0,5 m (ep30: 2%, base 0%); garrafa e urso sem perda; menos falsos positivos no clipe vazio |
| 7 | Fase 2 (condicional) e relatório | GPU | pendente | `relatorio.md` |

## Decisões tomadas durante a execução

- 06/12/2026 · Reusar a vaga 78 (`hair drier` → `rubiks_cube`) em vez de 81 classes · com nc=81 o ramo `cv3` inteiro muda de formato (`head.py:123`) e é reiniciado.
- 06/12/2026 · Sem cubo em casa: o cubo é avaliado no split de teste e em fotos na tela do celular; urso, garrafa e bola medem o esquecimento na webcam.

- 06/12/2026 · Baseline: a bola de futebol de casa sai como `handbag` (0,5 m) ou some (1 e 2 m); `kite` era a luminária do teto · decidir se `sports ball` entra no fine-tune.
- 06/12/2026 · Clipes têm pessoa da família no quadro: ficam só locais (`dados/` fora do Git), não sobem para o Kaggle.

- 06/12/2026 · Divisão por grupos de quase-duplicatas (dHash ≤ 8 bits) nas 4 origens · o Ayush reusa nomes de quadro entre vídeos e a divisão do Roboflow vazava (46 de 108 nomes em mais de uma divisão).
- 06/12/2026 · Bolas do OI com caixa pequena: 42% abaixo de 32 px a 640 (mediana 42 px), contra 0–4% nos cubos · mantidas por ora (o robô a 2 m também vê bola pequena); filtrar se a bola de perto não melhorar no bloco 6.
- 06/12/2026 · Primeira execução do bloco 2 travou o PC: o script guardava todas as imagens decodificadas (Ziad ~19 GB) e o `predict` com lista carrega tudo antes (`autocast_list`) · uma imagem por vez + cada etapa num cgroup com `MemoryMax` (2–2,5 GB).

- 06/12/2026 · Teste 3 em duas etapas (dHash aponta, correlação de miniaturas > 0,9 confirma) · o dHash sozinho deu falso positivo entre um cubo e uma quadra de tênis (8 bits, correlação 0,28).
- 06/12/2026 · O teste do Ayush mede a mesma cena: uma única pessoa e um único quarto em todos os quadros (par treino/teste com correlação 0,79, sem ser cópia) · ler o mAP do Ayush como otimista; as medidas de generalização do cubo são ai-minor, Ziad e o cubo real nos clipes.
- 06/12/2026 · Teste 4 virou superajuste (16 imagens, 10 épocas, sem warmup, lr 1e-3) · com os defaults, 12 iterações ficam no warmup e a perda só oscila (6,23 → 6,23 → 6,39).

- 06/12/2026 · Baseline local: o `yolo11n.pt` dá mAP50 0,12 na classe 78 no teste do Ayush (chama o cubo perto do rosto de secador) e 0,63 na bola do OI · o teste `oi` está perto do domínio do COCO (esporte) e mede pouco da bola de casa (0% na webcam); a webcam segue como medida principal da bola.

- 06/12/2026 · A linha 78 não herda o secador: a 8.4.228 remapeia o `cv3` por nome (`_remap_cls_by_names`), e `rubiks_cube` não casa com nada · Roberto escolheu manter a inicialização padrão; o teste 1 passou a usar o `DetectionModel.load` com os nomes do `data.yaml`, como o trainer.
- 06/12/2026 · Smoke sem cache a 1,1 it/s (gargalo no dataloader, 4 CPUs, COCO lido de `/kaggle/input`) · `cache=ram` no treino: 13,2 s contra 50,3 s por época do smoke.
- 06/12/2026 · Mesmo modelo, números diferentes na CPU (batch 16) e na T4 (batch 32): Ayush 0,1164 × 0,1086 · base × ajustado sempre no mesmo ambiente e batch.
- 06/12/2026 · No Kaggle, texto digitado com a célula em modo de comando virou atalhos do Jupyter (inseriu células, trocou uma para markdown) · o rascunho do Kaggle não vale como fonte; o notebook do treino é gerado de novo a partir de `notebook_fonte.py`. Comandos avulsos vão pelo console do Kaggle.

- 06/12/2026 · O `best.pt` da fase 1 é a época 1: a fitness da Ultralytics é o mAP50-95 médio das 80 classes, e o cubo pesa 1/80 · a época 16 (`last.pt`) é muito melhor no cubo; a escolha entre as duas depende do COCO do `last.pt`, ainda não medido.
- 06/12/2026 · Linhas de 15:47-15:49 no `execucoes.csv` são CPU local (batch 16) e servem para comparar época 1 × 16 entre si; as de 18:27-18:28 são da T4.
- 06/12/2026 · Fase 1 com `patience=0 save_period=1`: o esquecimento acontece nas 5 primeiras épocas (0,3951 → 0,3640) e depois fica em ~0,370, enquanto o cubo sobe até ~0,93; nenhuma época cumpre COCO ≥ 0,3801 e cubo ≥ 0,80 · a regra fixada antes foi aplicada sem olhar o teste para escolher; a decisão sobre o que mudar fica com o Roberto.
- 06/12/2026 · O val misto das épocas (1.000 COCO + 231 nossas) subiu de 0,398 para 0,401 entre as épocas 16 e 40 sem o COCO completo subir · o val misto não serve como medida de esquecimento: o ganho do cubo e da bola entra na mesma média.
- 06/12/2026 · Bola do clipe (laranja e azul, quadro 190 do `05m`, conf ≥ 0,01): o yolo11n base a chama de `handbag` 0,49 e não dá `sports ball` nenhuma; a época 30 baixa o `handbag` para 0,08 sem criar `sports ball`; o yolo11m dá `sports ball` 0,25 em cor, 0,55 em cinza e 0,29 com o matiz girado 120° · a cor muda os escores (o modelo usa os 3 canais) e o nano não tem essa aparência de bola; das 800 imagens do Open Images, só 90 são `Volleyball (Ball)` e nenhuma é de bola de perto em ambiente interno. A bola do dia é de vôlei: o teste que vale é com ela.

## Conceitos já explicados

reuso de vaga de classe; kite × luminária (fora de distribuição); `intersect_dicts`; ramo `cv3`; `freeze=11`; replay; rótulos parciais e pseudo-rótulos; dHash e divisão por grupos; IoU como critério de duplicata; cgroup com teto de memória; warmup; smoke test por superajuste; falso positivo de hash perceptual; remapeamento do `cv3` por nome de classe; bias de prior; gargalo do dataloader e `cache=ram`; validação com lotes retangulares; critério de seleção do `best.pt` (fitness); `optimizer=auto` depende das iterações

## Próximo passo

Bloco 6: clipes da webcam com `versao2_final_ep40.pt` (escolhido pela regra) e, com uma bola de vôlei, os clipes no chão a 1 e 2 m. Decidir se a bola precisa de dados próprios (vôlei do Open Images train ou fotos da bola real) antes do export para a OAK-D.
