import csv, collections as C
rows=list(csv.DictReader(open('deteccoes.csv')))
for r in rows: r['conf']=float(r['conf']); r['t']=int(r['arquivo'].split('-')[1].split('.')[0]); r['robo']=r['arquivo'].split('-')[0]
nq=C.Counter()
import glob,os
for p in ['quadros-20261217-222725','quadros-20261217-184937']:
    for f in glob.glob(f'/home/robotica/physical_ai/isac/turtlebot4/logs/{p}/*.jpg'): nq[(p,os.path.basename(f).split('-')[0])]+=1
print('quadros',dict(nq))
for cls,lims in [('rubiks_cube',[.1,.2,.3,.5]),('skateboard',[.5,.7]),('bottle',[.5])]:
    print('##',cls)
    for p in ['quadros-20261217-222725','quadros-20261217-184937']:
        for rb in ['robot1','robot2','robot3']:
            d=[r for r in rows if r['pasta']==p and r['robo']==rb and r['classe']==cls]
            fr={}
            for r in d: fr[r['arquivo']]=max(fr.get(r['arquivo'],0),r['conf'])
            print(p[-6:],rb,'quadros por limiar',{l:sum(1 for v in fr.values() if v>=l) for l in lims}, 'de',nq[(p,rb)])
# skateboard >=0.5 em 3 quadros seguidos (quadros ordenados por tempo; um quadro/s)
for p in ['quadros-20261217-222725','quadros-20261217-184937']:
    for rb in ['robot1','robot2','robot3']:
        fs=sorted({r['arquivo'] for r in rows if r['pasta']==p and r['robo']==rb}|set(os.path.basename(f) for f in glob.glob(f'/home/robotica/physical_ai/isac/turtlebot4/logs/{p}/{rb}-*.jpg')),key=lambda a:int(a.split('-')[1][:-4]))
        sk={r['arquivo'] for r in rows if r['pasta']==p and r['robo']==rb and r['classe']=='skateboard' and r['conf']>=.5}
        run=best=0; ex=None
        for f in fs:
            run=run+1 if f in sk else 0
            if run>best: best,ex=run,f
        print(p[-6:],rb,'skateboard>=0,50: quadros',len(sk),'maior seq',best,ex)
