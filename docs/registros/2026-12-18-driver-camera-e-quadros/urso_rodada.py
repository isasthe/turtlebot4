import glob, os, csv
from ultralytics import YOLO
m = YOLO('/w/treino_visao/pesos/fase1_ep30.pt')
fs = sorted(glob.glob('/w/logs/quadros-20261218-165819/*.jpg')); out = []
for i in range(0, len(fs), 32):
    for f, r in zip(fs[i:i+32], m.predict(fs[i:i+32], imgsz=640, conf=0.05, verbose=False)):
        for b in r.boxes:
            if m.names[int(b.cls)] == 'teddy bear': out.append((os.path.basename(f), round(float(b.conf), 2), [round(float(v)) for v in b.xyxy[0]]))
print('quadros', len(fs), 'com urso >= 0,05:', len(out))
for o in sorted(out, key=lambda x: -x[1])[:10]: print(o)
