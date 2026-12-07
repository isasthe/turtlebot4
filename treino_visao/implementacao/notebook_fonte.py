# Fonte do notebook de GPU (formato percent). Gerar o .ipynb, a partir de treino_visao/:
#   python ~/.claude/skills/ml-guiado/scripts/gerar_notebook.py implementacao/notebook_fonte.py
# O notebook do bloco 4 (baseline + smoke) está no commit a683d7c; o da fase 1 com freeze=11, no 21a1364.

# %% [markdown]
# # Fine-tuning do YOLO11n (cubo na vaga 78, bolas na 32): fase 1 só com a cabeça treinável (opção A)
#
# Este notebook só orquestra: o código é o de `treino_visao/implementacao/`, o mesmo testado na CPU.
#
# **Antes de rodar (Kaggle):**
# - Settings → Accelerator = **GPU T4 x2** (usa uma) e **Internet = On**.
# - Add Data: **COCO 2017 Dataset** (awsaf49/coco-2017-dataset) e o dataset `cubo-bolas-yolo`.
# - **Save Version → Save & Run All (Commit)**. Leva ~1h35; pode fechar o navegador.
#
# **Traga de volta** (aba Output da versão): `resultados/execucoes.csv` e `runs/cabeca/results.csv`; o `.pt` da
# época escolhida (`runs/cabeca/weights/epochN.pt`, N a partir de 0) depois da análise.

# %%
REPO_GIT = "https://github.com/isasthe/turtlebot4.git"
import glob, os, subprocess
from pathlib import Path

def achar(padrao):
    """Procura padrao até 4 níveis dentro de /kaggle/input (o caminho exato depende do nome do dataset)."""
    for n in range(1, 5):
        r = sorted(glob.glob("/kaggle/input/" + "*/" * n + padrao))
        if r:
            return Path(r[0])
    raise FileNotFoundError(padrao)

COCO_IMAGENS = achar("train2017").parent          # pasta com train2017/ e val2017/
NOVO = achar("images/train").parent.parent         # dataset do cubo e das bolas
assert any(NOVO.glob("images/test/oi_*.jpg")), f"{NOVO} não parece o dataset do cubo e das bolas"
os.environ["DADOS_NOVO"] = str(NOVO)               # preparar_dados.py, testes.py e avaliar.py leem daqui
TRABALHO = "/tmp/trabalho"                         # links e rótulos do COCO fora de /kaggle/working (não vão para o Output)
SAIDA = "/kaggle/working"                          # só runs/ e resultados/ vão para o Output
print("COCO:", COCO_IMAGENS, "| dataset novo:", NOVO)

# %%
!nvidia-smi --query-gpu=name,memory.total --format=csv
!free -g | head -2

# %%
subprocess.run(["git", "clone", "--depth", "1", REPO_GIT, "/tmp/codigo"], check=True)
os.chdir("/tmp/codigo/treino_visao")
!git log --oneline -1
!pip install -q -r implementacao/requirements.txt
!python -c "import torch, ultralytics; print(torch.__version__, torch.cuda.is_available(), ultralytics.__version__)"

# %% [markdown]
# ## Pesos e testes
# sha256 esperado do `yolo11n.pt`: `0ebbc80d4a7680d14987a577cd21342b65ecfd94632bd9a8da63ae6417644ee1`.
# O teste 1 confere a carga pelo caminho do trainer (79 classes idênticas, linha 78 nova); 2 e 3, o dataset.

# %%
!mkdir -p pesos && curl -sL -o pesos/yolo11n.pt https://github.com/ultralytics/assets/releases/download/v8.4.0/yolo11n.pt && sha256sum pesos/yolo11n.pt
!python implementacao/testes.py 1 2 3

# %% [markdown]
# ## Replay do COCO
# 12 mil imagens de train2017 sem secador (links) e val2017 sem as caixas 78.

# %%
!python implementacao/preparar_dados.py coco --coco-imagens {COCO_IMAGENS} --trabalho {TRABALHO}

# %% [markdown]
# ## Treino, fase 1, opção A
# Backbone **e neck** congelados (`freeze=23`: `model.0`–`model.22`); só a cabeça `Detect` treina. Com `freeze=11`,
# o COCO caiu 3,1 pontos nas épocas 1–5 e nenhuma época cumpriu as duas metas: aqui, as características do neck
# ficam idênticas às do COCO e o esquecimento só pode vir da cabeça. O resto é igual à rodada anterior. AdamW automático (~1,2e-4), 40 épocas, mosaic desligado nas 10 últimas.
# `patience=0`: sem parada antecipada, porque a fitness da Ultralytics (mAP50-95 médio das 80 classes) ignora o
# ganho do cubo (bloco 5). `save_period=1`: grava `epochN.pt` a cada época (N = linha N+1 do results.csv), e a
# época é escolhida pelo nosso critério: cubo ≥ 0,80 de mAP50 com COCO ≥ 0,3801. `cache=ram`: sem ele o dataloader limita a 1,1 it/s (bloco 4).
# Se aparecer "not caching images" no log, faltou RAM e o treino segue sem cache (~4,5 h).

# %%
!yolo train model=pesos/yolo11n.pt data={TRABALHO}/treino.yaml epochs=40 patience=0 save_period=1 close_mosaic=10 imgsz=640 batch=32 freeze=23 cache=ram workers=4 device=0 seed=0 project={SAIDA}/runs name=cabeca exist_ok=True

# %%
!cut -d, -f1,2,8,9 {SAIDA}/runs/cabeca/results.csv

# %% [markdown]
# ## Base × cada época, no mesmo ambiente
# Mesmos conjuntos do bloco 4, com o base e os 40 checkpoints na mesma T4 e batch (~31 min).

# %%
EPOCAS = " ".join(f"{SAIDA}/runs/cabeca/weights/epoch{i}.pt" for i in range(40))
!python implementacao/avaliar.py --modelos pesos/yolo11n.pt {EPOCAS} --coco {TRABALHO}/coco --device 0 --batch 32
!mkdir -p {SAIDA}/resultados && cp resultados/execucoes.csv {SAIDA}/resultados/
