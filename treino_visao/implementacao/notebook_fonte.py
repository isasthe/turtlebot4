# Fonte do notebook de GPU (formato percent). Gerar o .ipynb, a partir de treino_visao/:
#   python ~/.claude/skills/ml-guiado/scripts/gerar_notebook.py implementacao/notebook_fonte.py

# %% [markdown]
# # Fine-tuning do YOLO11n (cubo na vaga 78, bolas na 32): bloco 4, baseline e smoke
#
# Este notebook só orquestra: o código é o de `treino_visao/implementacao/`, o mesmo testado na CPU.
#
# **Antes de rodar (Kaggle):**
# - Settings → Accelerator = **GPU T4 x2** (usa uma) e **Internet = On**.
# - Add Data: **COCO 2017 Dataset** (awsaf49/coco-2017-dataset) e o seu dataset do cubo e das bolas.
# - Run All. Leva ~15 min.
#
# **Traga de volta:** a saída das células de testes, `coco`, baseline e smoke (as linhas com `|`, o
# `results.csv` e a linha de progresso do treino com `GPU_mem`).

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
print("COCO:", COCO_IMAGENS, "| dataset novo:", NOVO)

# %%
!nvidia-smi --query-gpu=name,memory.total --format=csv

# %%
os.chdir("/kaggle/working")
subprocess.run(["git", "clone", "--depth", "1", REPO_GIT, "codigo"], check=True)
os.chdir("/kaggle/working/codigo/treino_visao")
!pip install -q -r implementacao/requirements.txt
!python -c "import torch, ultralytics; print(torch.__version__, torch.cuda.is_available(), ultralytics.__version__)"

# %% [markdown]
# ## Pesos e testes
# O `yolo11n.pt` vem do mesmo release do notebook local; o sha256 tem de ser
# `0ebbc80d4a7680d14987a577cd21342b65ecfd94632bd9a8da63ae6417644ee1`. Os testes 2 e 3 conferem que o
# dataset chegou inteiro ao Kaggle (o 4, mini-treino na CPU, já passou no notebook).

# %%
!mkdir -p pesos && curl -sL -o pesos/yolo11n.pt https://github.com/ultralytics/assets/releases/download/v8.4.0/yolo11n.pt && sha256sum pesos/yolo11n.pt
!python implementacao/testes.py 1 2 3

# %% [markdown]
# ## Replay do COCO
# 12 mil imagens de train2017 sem secador (links em /kaggle/working/coco) e val2017 sem as caixas 78.

# %%
!python implementacao/preparar_dados.py coco --coco-imagens {COCO_IMAGENS} --trabalho /kaggle/working

# %% [markdown]
# ## Baseline
# O `yolo11n.pt` sem ajuste: COCO val2017 (79 classes; a Ultralytics publica 39,5 de mAP50-95 nas 80) e os
# testes do cubo e das bolas. Uma linha por conjunto em `resultados/execucoes.csv`.

# %%
!python implementacao/avaliar.py --modelos pesos/yolo11n.pt --coco /kaggle/working/coco --device 0 --batch 32

# %% [markdown]
# ## Smoke: 1 época com 10% do treino
# Mede segundos por época e memória de GPU com a configuração da fase 1, para corrigir a estimativa de
# 1–2 h. Confira no log: "Transferred 499/499", o otimizador escolhido e `GPU_mem`.

# %%
!yolo train model=pesos/yolo11n.pt data=/kaggle/working/treino.yaml epochs=1 fraction=0.1 imgsz=640 batch=32 freeze=11 workers=4 device=0 plots=False project=/kaggle/working/runs name=smoke exist_ok=True
!cat /kaggle/working/runs/smoke/results.csv

# %%
!cat resultados/execucoes.csv
!mkdir -p /kaggle/working/resultados && cp resultados/execucoes.csv /kaggle/working/resultados/
