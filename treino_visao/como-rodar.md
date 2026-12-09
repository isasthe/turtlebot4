# Como rodar: testes na webcam, gravação de clipes e avaliação

Comandos para testar os detectores fora do pipeline de treino. Todos rodam na CPU do notebook, a partir de
`treino_visao/implementacao`, com o venv do projeto:

```bash
cd ~/dev/physical_ai/turtlebot4/treino_visao/implementacao
PY=../.venv/bin/python
```

Ambiente, se o `.venv` não existir (a partir de `treino_visao/`):

```bash
python3 -m venv .venv
.venv/bin/pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
.venv/bin/pip install -r implementacao/requirements.txt      # ultralytics==8.4.228, a mesma do Kaggle
```

## Versões dos modelos

Os `.pt` ficam em `treino_visao/pesos/` (fora do Git).

| Arquivo | O que é | Classe 78 | De onde vem |
| --- | --- | --- | --- |
| `yolo11n.pt` | base COCO, 2,6 M parâmetros | `hair drier` | release v8.4.0 da Ultralytics (sha256 no notebook) |
| `yolo11m.pt` | base COCO, 20 M parâmetros; gerou os pseudo-rótulos | `hair drier` | release v8.4.0 da Ultralytics |
| **`fase1_ep30.pt`** | **ajustado, `freeze=11`, época 30, enxuto (5,5 MB); o candidato principal ao robô, o que foi convertido para `.blob` e publicado no Hugging Face** | `rubiks_cube` | `runs/fase1/weights/epoch29.pt` (versão 2 de `yolo11n-cubo-fase1-epocas`) depois do `strip_optimizer` |
| `fase1_ep30_treino.pt` | o mesmo checkpoint, completo (15,7 MB), com o estado do otimizador; serve só para retomar o treino | `rubiks_cube` | cópia exata de `runs/fase1/weights/epoch29.pt` |
| `fase1_ep40.pt` | ajustado, `freeze=11`, época 40 (fim do treino) | `rubiks_cube` | `runs/fase1/weights/epoch39.pt` |
| `versao2_final_ep40.pt` | ajustado, `freeze=23` (opção A, só a cabeça treinou), época 40; o aceito pela regra do plano | `rubiks_cube` | `runs/cabeca/weights/epoch39.pt` (versão 2 de `yolo11n-cubo-bolas1`; a pasta se chama `cabeca` no Kaggle) |

**Enxuto × de treino (09/12).** O Ultralytics grava a cada época um checkpoint completo: pesos (EMA), estado do otimizador
AdamW (`exp_avg`, `exp_avg_sq`, `step`) e os argumentos de treino. O `strip_optimizer` apaga o otimizador e guarda os
pesos em meia precisão. A inferência, a webcam e a conversão para a OAK-D usam só os pesos, então o enxuto basta e é
o que usamos (`fase1_ep30.pt`). Só o completo (`fase1_ep30_treino.pt`) deixa retomar o treino com o otimizador no mesmo
ponto; com o enxuto, um novo ajuste recomeça o otimizador do zero. Os dois têm os mesmos pesos (mesma data, versão e época).
Em `pesos/oakd/` ficam cópias enxutas usadas na conversão. O `versao2_final_ep40.pt` publicado ainda traz o otimizador
(9,3 MB); a cópia enxuta dele está em `pesos/oakd/` (5,5 MB).

O arquivo `epochK.pt` corresponde à época K+1, porque a Ultralytics numera a partir de 0. Para tirar outra época
dos checkpoints baixados, a partir de `treino_visao/`: `cp runs/fase1/weights/epoch19.pt pesos/fase1_ep20.pt`
(`freeze=11`) ou `cp runs/cabeca/weights/epoch19.pt pesos/versao2_ep20.pt` (`freeze=23`).

O **candidato principal ao robô é o `fase1_ep30.pt`** (decisão de 08/12): nos testes reais, na OAK-D e na webcam, ele
reconhece o cubo bem melhor que o `versao2_final_ep40.pt` ([medições](../visao/visao.md)). Ele não cumpre a meta de
mAP no COCO do plano; o `versao2_final_ep40.pt` cumpre (COCO 0,3872, cubo 0,866/0,865 no ai-minor/Ziad) e fica como reserva.

## Ao vivo na webcam

Roda até ser fechado: **Ctrl+C no terminal**, ou Esc ou `q` na janela. Ao fechar, imprime por classe a fração dos
quadros com detecção, a confiança e a área medianas, e os ms por quadro.

```bash
$PY webcam.py --modelos ../pesos/yolo11n.pt                              # base
$PY webcam.py --modelos ../pesos/yolo11m.pt                              # base maior (sem cubo)
$PY webcam.py --modelos ../pesos/versao2_final_ep40.pt                  # reserva (freeze=23)
$PY webcam.py --modelos ../pesos/fase1_ep30.pt                           # candidato ao robô (freeze=11)
$PY webcam.py --modelos ../pesos/yolo11n.pt ../pesos/versao2_final_ep40.pt          # base × final, mesmo quadro
$PY webcam.py --modelos ../pesos/fase1_ep30.pt ../pesos/versao2_final_ep40.pt       # freeze=11 × freeze=23
```

| Opção | Efeito |
| --- | --- |
| `--conf 0.15` | limiar de confiança (padrão 0,25); mais baixo mostra detecções fracas, como o cubo a 0,33 |
| `--fonte 2` | outra câmera (índice do `/dev/videoN`); padrão 0 |
| `--imgsz 320` | entrada menor: mais rápido, pior para objetos pequenos (a OAK-D usa 640 hoje) |
| `--segundos 60` | para sozinho após N s |
| `--csv ../dados/clipes/ao_vivo.csv` | grava uma linha por detecção |

Alternativa sem o nosso script, só com a CLI da Ultralytics (um modelo, sem resumo):
`../.venv/bin/yolo predict model=../pesos/versao2_final_ep40.pt source=0 show=True save=False`.

## Gravar um clipe fixo

O clipe guarda os quadros brutos, sem caixas, para comparar modelos depois sobre os mesmos pixels. Grava a 10 fps.

```bash
$PY webcam.py --gravar ../dados/clipes/chao_1m.mp4 --segundos 30                 # com o base na janela
$PY webcam.py --gravar ../dados/clipes/chao_1m.mp4 --segundos 30 --modelos ../pesos/fase1_ep30.pt
```

Clipes atuais em `dados/clipes/`: `05m`, `1m` e `2m` (cubo, bola, garrafa e urso na mesa) e `vazio` (cena sem alvo).
Eles têm pessoas da família: ficam só locais (`dados/` e `*.mp4` estão no `.gitignore`).

## Passar um clipe gravado pelos modelos

```bash
$PY webcam.py --fonte ../dados/clipes/1m.mp4 --modelos ../pesos/yolo11n.pt ../pesos/versao2_final_ep40.pt
$PY webcam.py --fonte ../dados/clipes/1m.mp4 --modelos ../pesos/yolo11n.pt ../pesos/fase1_ep30.pt \
    --sem-janela --csv ../dados/clipes/versao2_final_ep40.csv                            # sem janela, com CSV
```

Para os quatro clipes de uma vez:

```bash
for c in 05m 1m 2m vazio; do echo "### $c"
  $PY webcam.py --fonte ../dados/clipes/$c.mp4 --modelos ../pesos/yolo11n.pt ../pesos/versao2_final_ep40.pt --sem-janela
done
```

## mAP nos conjuntos de teste (CPU)

Mede o cubo por origem (ai-minor, Ziad, Ayush) e as bolas do Open Images, e acrescenta linhas em
`resultados/execucoes.csv`. O COCO val2017 só roda no Kaggle (`--coco`, montado por `preparar_dados.py coco`).
A partir de `treino_visao/`:

```bash
.venv/bin/python implementacao/avaliar.py --modelos pesos/yolo11n.pt pesos/versao2_final_ep40.pt
```

CPU e T4 dão números um pouco diferentes para o mesmo modelo (lotes retangulares, fp16): compare só modelos medidos
no mesmo ambiente.

## Testes de correção e treino no Kaggle

```bash
.venv/bin/python implementacao/testes.py            # 1 transferência, 2 rótulos, 3 vazamento, 4 mini-treino
.venv/bin/python ~/.claude/skills/ml-guiado/scripts/gerar_notebook.py implementacao/notebook_fonte.py
```

O segundo comando gera `implementacao/notebook_gpu.ipynb`. No Kaggle: File → Import Notebook, depois
Save Version → Save & Run All. Variações já rodadas:

| Notebook no Kaggle | Commit do notebook | O que roda |
| --- | --- | --- |
| `yolo11n-cubo-bloco4` | `a683d7c` | baseline e smoke test (bloco 4) |
| `yolo11n-cubo-bolas1`, versão 1 | `70d8473` | fase 1, `freeze=11`, 16 épocas, `best.pt` pela fitness geral (bloco 5) |
| `yolo11n-cubo-fase1-epocas`, versão 2 | `21a1364` | fase 1, `freeze=11`, 40 checkpoints medidos |
| `yolo11n-cubo-bolas1`, versão 2 | `1ac153e` | opção A, `freeze=23`, 40 checkpoints medidos |
