import sys, glob, csv, os
from ultralytics import YOLO
m = YOLO('/w/treino_visao/pesos/fase1_ep30.pt')
out = csv.writer(open('/o/deteccoes.csv','w'))
out.writerow(['pasta','arquivo','classe','conf','x1','y1','x2','y2'])
for pasta in sys.argv[1:]:
    fs = sorted(glob.glob(f'/w/logs/{pasta}/*.jpg'))
    for i in range(0, len(fs), 32):
        for f, r in zip(fs[i:i+32], m.predict(fs[i:i+32], imgsz=640, conf=0.05, verbose=False)):
            for b in r.boxes:
                out.writerow([pasta, os.path.basename(f), m.names[int(b.cls)], round(float(b.conf),3)] + [round(float(v)) for v in b.xyxy[0]])
print('ok')
