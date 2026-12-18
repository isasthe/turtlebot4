# Uso: rode antes yolo_quadros.py nas pastas quadros-teste-loc-20261217-* e renomeie /o/deteccoes.csv para /o/deteccoes_teste_loc.csv.
# docker run --rm --network none -v $PWD:/w:ro -v <pasta>:/o isac-tb4:visao python3 -I /o/encolher.py
import csv, statistics as st
from PIL import Image, ImageStat
from ultralytics import YOLO
m = YOLO('/w/treino_visao/pesos/fase1_ep30.pt')
P='/w/logs/quadros-teste-loc-20261217-163836/'
alvos=[]
for r in csv.DictReader(open('/o/deteccoes_teste_loc.csv')):
    if r['classe']=='rubiks_cube' and float(r['conf'])>=0.9 and r['pasta'].endswith('163836') and int(r['y2'])>=234 and int(r['y2'])<=242:
        alvos.append((r['arquivo'], tuple(int(r[x]) for x in ('x1','y1','x2','y2'))))
alvos=sorted(set(alvos)); print('quadros-base', len(alvos))
d0=0.76
print('dist_m cubo_px  mediana  min  >=0.10  >=0.25  >=0.50  (de N)')
for d in [0.76,1.0,1.25,1.5,1.75,2.0,2.5,3.0]:
    k=d0/d; confs=[]; px=[]
    for a,b in alvos:
        im=Image.open(P+a).convert('RGB'); W=250; w=round(W*k)
        peq=im.resize((w,w), Image.BILINEAR)
        # canvas com a cor média da imagem; a base do cubo cai no mesmo ponto relativo (perto do chão)
        can=Image.new('RGB',(W,W),tuple(int(v) for v in ImageStat.Stat(im).mean))
        ox=(W-w)//2; oy=W-w   # imagem encolhida colada embaixo, centrada
        can.paste(peq,(ox,oy))
        bx=[b[0]*k+ox,b[1]*k+oy,b[2]*k+ox,b[3]*k+oy]; px.append(bx[2]-bx[0])
        r=m.predict(can,imgsz=640,conf=0.01,verbose=False)[0]
        best=0
        for bb in r.boxes:
            if m.names[int(bb.cls)]!='rubiks_cube': continue
            x1,y1,x2,y2=[float(v) for v in bb.xyxy[0]]
            cx,cy=(x1+x2)/2,(y1+y2)/2
            if bx[0]-5<=cx<=bx[2]+5 and bx[1]-5<=cy<=bx[3]+5: best=max(best,float(bb.conf))
        confs.append(best)
    n=len(confs)
    print(f'{d:5.2f} {st.median(px):6.1f} {st.median(confs):8.2f} {min(confs):5.2f} {sum(c>=.10 for c in confs):5d} {sum(c>=.25 for c in confs):6d} {sum(c>=.5 for c in confs):6d}   ({n})')
