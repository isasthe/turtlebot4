# Progresso: fine-tuning do YOLO11n com o cubo mágico

**Plano:** plano.md (versão de 06/12/2026) · **Modo:** projeto completo

## Blocos

| # | Etapa | Onde | Estado | Evidência |
| --- | --- | --- | --- | --- |
| 0 | Plano, estudo em paralelo, downloads do Roboflow | local | concluído (zips pendentes) | `plano.md`; estudo em `physical_ai/estudo/fine-tuning-cnns/` |
| 1 | Ambiente + baseline na webcam | CPU | concluído | yolo11n nos clipes de 06/12 12:12-12:16: urso 88/98/12%, garrafa 99/100/6%, bola 0/0/0% (0,5/1/2 m); `vazio` 0 falsos positivos nos alvos; 65-72 ms/quadro |
| 2 | Dados do cubo e das bolas | CPU | concluído (upload no Kaggle pendente) | `dados/novo`: 2.329 imagens (1.866/231/232), 2.995 caixas humanas, 4.624 pseudo-rótulos; grade de 16 conferida; pico 1.080 MiB |
| 3 | Testes de correção | CPU | pendente | `testes.py` 1-4 |
| 4 | Baseline + smoke no Kaggle | GPU | pendente | mAP COCO val e cubo do `yolo11n.pt`; s/época, `mem_max_gb` |
| 5 | Treino fase 1 | GPU | pendente | `results.csv`, `best.pt` |
| 6 | Avaliação base × ajustado | GPU + CPU | pendente | linhas de `resultados/execucoes.csv`, clipe fixo nos dois |
| 7 | Fase 2 (condicional) e relatório | GPU | pendente | `relatorio.md` |

## Decisões tomadas durante a execução

- 06/12/2026 · Reusar a vaga 78 (`hair drier` → `rubiks_cube`) em vez de 81 classes · com nc=81 o ramo `cv3` inteiro muda de formato (`head.py:123`) e é reiniciado.
- 06/12/2026 · Sem cubo em casa: o cubo é avaliado no split de teste e em fotos na tela do celular; urso, garrafa e bola medem o esquecimento na webcam.

- 06/12/2026 · Baseline: a bola de futebol de casa sai como `handbag` (0,5 m) ou some (1 e 2 m); `kite` era a luminária do teto · decidir se `sports ball` entra no fine-tune.
- 06/12/2026 · Clipes têm pessoa da família no quadro: ficam só locais (`dados/` fora do Git), não sobem para o Kaggle.

- 06/12/2026 · Divisão por grupos de quase-duplicatas (dHash ≤ 8 bits) nas 4 origens · o Ayush reusa nomes de quadro entre vídeos e a divisão do Roboflow vazava (46 de 108 nomes em mais de uma divisão).
- 06/12/2026 · Bolas do OI com caixa pequena: 42% abaixo de 32 px a 640 (mediana 42 px), contra 0–4% nos cubos · mantidas por ora (o robô a 2 m também vê bola pequena); filtrar se a bola de perto não melhorar no bloco 6.
- 06/12/2026 · Primeira execução do bloco 2 travou o PC: o script guardava todas as imagens decodificadas (Ziad ~19 GB) e o `predict` com lista carrega tudo antes (`autocast_list`) · uma imagem por vez + cada etapa num cgroup com `MemoryMax` (2–2,5 GB).

## Conceitos já explicados

reuso de vaga de classe; kite × luminária (fora de distribuição); `intersect_dicts`; ramo `cv3`; `freeze=11`; replay; rótulos parciais e pseudo-rótulos; dHash e divisão por grupos; IoU como critério de duplicata; cgroup com teto de memória

## Próximo passo

Roberto sobe `dados/novo/` como Kaggle Dataset privado. Bloco 3: `testes.py` (transferência N/N, rótulos 78 só no cubo, sem vazamento por hash, mini-treino).
