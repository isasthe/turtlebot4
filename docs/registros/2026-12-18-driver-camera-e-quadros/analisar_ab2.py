# Uso: python3 analisar_ab2.py <rótulo>... (pastas /o/ab2/<rótulo>/<250|640>). YOLO como no visao/no_pc.py; distância
# pela projeção no chão (visao.md: frente = 220 / (v_base_640 − horizonte), horizonte 313 no robot1) e pela profundidade
# alinhada (prévia = recorte central de 720×720 do quadro 1280×720; pixel u da prévia -> x = 280 + u·720/W).
import glob, json, sys, statistics as st
import numpy as np
from PIL import Image, ImageDraw
from ultralytics import YOLO
m = YOLO('/w/treino_visao/pesos/fase1_ep30.pt')
HZ, ALT_F = 313, 220.0

def melhor(r, classe):
    best, bx = 0.0, None
    for b in r.boxes:
        if m.names[int(b.cls)] == classe and float(b.conf) > best:
            best, bx = float(b.conf), [float(v) for v in b.xyxy[0]]
    return best, bx

for rot in sys.argv[1:]:
    for tam in ['250', '640', '640_barata']:
        p = f'/o/ab2/{rot}/{tam}'; fs = sorted(glob.glob(p + '/*.jpg'))
        if not fs: continue
        W = Image.open(fs[0]).size[0]; s = 720 / W
        profs = [np.load(f)['mm'].astype(float) for f in sorted(glob.glob(p + '/prof_*.npz'))]
        cubo, urso, d_chao, d_prof, larg = [], [], [], [], []
        caixa_ref = None
        for f, r in zip(fs, m.predict(fs, imgsz=640, conf=0.05, verbose=False)):
            c, bx = melhor(r, 'rubiks_cube'); u, _ = melhor(r, 'teddy bear')
            cubo.append(c); urso.append(u)
            if bx and c >= 0.10:
                caixa_ref = caixa_ref or bx; larg.append(bx[2] - bx[0])
                v640 = bx[3] * 640 / W
                if v640 > HZ: d_chao.append(ALT_F / (v640 - HZ))
        if caixa_ref and profs:   # miolo da caixa (metade central), mediana dos pixels válidos nos quadros de profundidade
            x1, y1, x2, y2 = caixa_ref; cx, cy, hw, hh = (x1+x2)/2, (y1+y2)/2, (x2-x1)/4, (y2-y1)/4
            k = profs[0].shape[1] / 1280          # profundidade em outra resolução (ex.: 640×360): mesma geometria, escala k
            X1, X2 = int((280 + (cx-hw)*s)*k), int((280 + (cx+hw)*s)*k) + 1; Y1, Y2 = int((cy-hh)*s*k), int((cy+hh)*s*k) + 1
            for d in profs:
                jan = d[Y1:Y2, X1:X2]; val = jan[jan > 0]
                if val.size: d_prof.append(float(np.median(val)) / 1000)
            # conferência visual: profundidade em cinza com a caixa mapeada
            d = profs[0]; vis = (np.clip(d, 0, 4000) / 4000 * 255).astype(np.uint8)
            im = Image.fromarray(vis).convert('RGB'); dr = ImageDraw.Draw(im)
            dr.rectangle([(280 + x1*s)*k, y1*s*k, (280 + x2*s)*k, y2*s*k], outline=(255, 0, 0), width=3)
            im.crop((280*k, 0, 1000*k, 720*k)).resize((360, 360)).save(f'/o/ab2/{rot}_{tam}_prof.jpg')
        md = lambda v: f'{st.median(v):.2f}' if v else '—'
        print(f'{rot} {tam} (prof. {profs[0].shape[1] if profs else 0}): cubo {md(cubo)} (mín {min(cubo):.2f}, ≥0,50 {sum(c>=.5 for c in cubo)}/{len(cubo)}) | urso {md(urso)} '
              f'| cubo {md(larg)} px | dist. chão {md(d_chao)} m | dist. profundidade {md(d_prof)} m ({len(d_prof)} quadros)')
