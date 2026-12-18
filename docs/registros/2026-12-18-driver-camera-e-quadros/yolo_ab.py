# YOLO como no visao/no_pc.py (imgsz 640, conf 0,05) nas pastas do teste A/B; por quadro, a maior confiança de cada classe.
import sys, glob, os, statistics as st
from ultralytics import YOLO
m = YOLO('/w/treino_visao/pesos/fase1_ep30.pt')
for pasta in sys.argv[1:]:
    fs = sorted(glob.glob(f'/o/ab/{pasta}/*.jpg')); res = {'rubiks_cube': [], 'teddy bear': []}; px = []
    for r in m.predict(fs, imgsz=640, conf=0.05, verbose=False):
        best = {k: 0.0 for k in res}; w = None
        for b in r.boxes:
            c = m.names[int(b.cls)]
            if c in res and float(b.conf) > best[c]:
                best[c] = float(b.conf)
                if c == 'rubiks_cube': x1, y1, x2, y2 = [float(v) for v in b.xyxy[0]]; w = x2 - x1
        for k in res: res[k].append(best[k])
        if w: px.append(w)
    cu = res['rubiks_cube']; ur = res['teddy bear']
    print(f"{pasta:10s} n={len(fs)} cubo: mediana {st.median(cu):.2f} min {min(cu):.2f} >=0,10 {sum(c>=.1 for c in cu)} >=0,50 {sum(c>=.5 for c in cu)} | largura {st.median(px) if px else 0:.0f} px (imagem {r.orig_shape[1]}) | urso mediana {st.median(ur):.2f}")
