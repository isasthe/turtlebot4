import glob, numpy as np
from ultralytics import YOLO
m = YOLO('/w/treino_visao/pesos/fase1_ep30.pt')
p = '/o/ab2/150/640'; W = 640; s = 720 / W
r = m.predict(p + '/000.jpg', imgsz=640, conf=0.05, verbose=False)[0]
bx = {}
for b in r.boxes:
    n = m.names[int(b.cls)]
    if n in ('rubiks_cube', 'teddy bear') and (n not in bx or float(b.conf) > bx[n][0]): bx[n] = (float(b.conf), [float(v) for v in b.xyxy[0]])
d = np.median(np.stack([np.load(f)['mm'].astype(float) for f in sorted(glob.glob(p + '/prof_*.npz'))]), axis=0)
for n, (c, (x1, y1, x2, y2)) in bx.items():
    X = int(280 + (x1+x2)/2*s); Y1, Y2 = int(y1*s), int(y2*s)
    print(n, f'{c:.2f}', 'caixa prévia', [round(v) for v in (x1, y1, x2, y2)], '-> prof. coluna', X, 'linhas', Y1, Y2)
    for y in range(Y1 - 30, Y2 + 31, 6):
        faixa = d[y, X-3:X+4]; v = faixa[faixa > 0]
        print(f'   y={y:4d} {"[caixa]" if Y1 <= y <= Y2 else "       "} {np.median(v)/1000 if v.size else 0:.3f} m')
    v640 = y2; print('   dist. chão', round(220/(v640-313), 3) if v640 > 313 else None)
