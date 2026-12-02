#!/usr/bin/env bash
# Baixa uma vez o que a visão com objetos reais precisa, num container avulso (não mexe na simulação):
#   - os modelos do Gazebo Fuel citados em `modelo:` nos YAML de missao/config, para o cache do Gazebo
#     (.cache/ignition/fuel, o mesmo que o isac-sim monta). Sem isso o Gazebo baixa durante a rodada e
#     a criação do objeto pode estourar o tempo;
#   - os pesos do YOLOE e o codificador de texto (.cache/visao), testados com as classes do maze.yaml.
# Uso: ./scripts/baixar_visao.sh   (precisa da imagem construída depois de 02/12: ./scripts/build.sh)
set -euo pipefail
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
mkdir -p "$repo/.cache/ignition" "$repo/.cache/visao"
exec docker run --rm --user "$(id -u):$(id -g)" -e HOME=/home/isac -e PYTHONDONTWRITEBYTECODE=1 \
  --mount "type=bind,src=$repo,dst=/work" \
  --mount "type=bind,src=$repo/.cache/ignition,dst=/home/isac/.ignition" \
  -w /work isac-tb4:humble bash -c '
. /opt/ros/humble/setup.bash      # antes do set -u: o setup do ROS lê variáveis não definidas
set -euo pipefail
python3 - <<"PY"
import glob, subprocess, yaml
uris = set()
for caminho in sorted(glob.glob("missao/config/*.yaml")):
    sim = (yaml.safe_load(open(caminho)) or {}).get("simulacao") or {}
    uris |= {o["modelo"] for o in [*sim.get("alvos", []), *sim.get("distratores", [])] if o.get("modelo")}
for uri in sorted(uris):
    r = subprocess.run(["ign", "fuel", "download", "-u", uri], capture_output=True, text=True)
    print(("ok   " if r.returncode == 0 else "FALHA ") + uri + ("" if r.returncode == 0 else ": " + (r.stderr or r.stdout).strip()[-200:]), flush=True)
PY
python3 - <<"PY"
import sys, time
import numpy as np
sys.path.insert(0, ".")
from missao.config import carregar_config
from missao.detectores import ModeloYoloe
y = carregar_config("missao/config/maze.yaml", aceitar_provisorio=True).percepcao["yoloe"]
inicio = time.perf_counter()
modelo = ModeloYoloe(y["pesos"], sorted(set(y["classes"].values())), y["imgsz"], y["conf_classe"])
print(f"YOLOE pronto em {time.perf_counter() - inicio:.1f} s: {modelo.nomes}", flush=True)
modelo(np.zeros((240, 320, 3), np.uint8))
PY
'
