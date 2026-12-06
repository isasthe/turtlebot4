# Progresso: fine-tuning do YOLO11n com o cubo mágico

**Plano:** plano.md (versão de 06/12/2026) · **Modo:** projeto completo

## Blocos

| # | Etapa | Onde | Estado | Evidência |
| --- | --- | --- | --- | --- |
| 0 | Plano, estudo em paralelo, downloads do Roboflow | local | concluído (zips pendentes) | `plano.md`; estudo em `physical_ai/estudo/fine-tuning-cnns/` |
| 1 | Ambiente + baseline na webcam | CPU | concluído (falta regravar `vazio`) | yolo11n nos clipes de 06/12 12:12-12:16: urso 88/98/12%, garrafa 99/100/6%, bola 0/0/0% (0,5/1/2 m); 65-72 ms/quadro |
| 2 | Dados do cubo | CPU | pendente | contagens por origem/split, grade de 16 imagens |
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

## Conceitos já explicados

reuso de vaga de classe; kite × luminária (fora de distribuição); `intersect_dicts`; ramo `cv3`; `freeze=11`; replay; rótulos parciais e pseudo-rótulos

## Próximo passo

Regravar `vazio`; decidir bola no fine-tune; bloco 2 quando os zips do Roboflow chegarem.
