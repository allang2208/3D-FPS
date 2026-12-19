from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import sys,subprocess,os,numpy as np
here=Path(__file__).resolve().parent
work=here.parents[1]/'Work'/here.name
blender=os.environ.get('BLENDER_EXE','E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
def task(row):
    n,start,stop=row
    with (work/n/('tri_%04d.log'%start)).open('w',encoding='utf8') as stream:
        subprocess.run([blender,'-b','--factory-startup','-t','2','--python-exit-code','1','-P',str(here/'finalcheck.py'),'--',n,str(start),str(stop)],stdout=stream,stderr=subprocess.STDOUT,check=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    print('done',row,flush=True)
rows=[]
for name in sys.argv[1:]:
    p=np.load((work/name if name!='idle' else work.parent/'DE50X_Set_R7_20261217'/'idle')/'evaluated.npy','r')
    for i in range(0,len(p),490):rows.append((name,i,min(len(p),i+490)))
with ThreadPoolExecutor(max_workers=3) as pool:list(pool.map(task,rows))
for name in sys.argv[1:]:
    chunks=[np.load(work/name/('triangle_%04d.npz'%j)) for n,j,k in rows if n==name]
    h=np.vstack([a['hits'] for a in chunks]);ab=np.concatenate([a['paircounts'] for a in chunks])
    print(name,len(h),(h>0).sum(axis=0),ab.max(),flush=True)
    np.savez(work/name/'geometry.npz',hits=h,paircounts=ab)
