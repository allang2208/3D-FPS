from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.dont_write_bytecode=True
from fitlib import *
from hands import *
for k in ('RL','BL','FL'):
    a,t=surface(1,'base')
    d=np.load(w/('eclipse_other_'+k+'.npz'));p=d['p'];f=d['f'];n=int(d['base'])
    for m,F in [('upper',f[:n]),('shoe',f[n:])]:
        D=tree(p,F)
        gap=min((D.find_nearest(q)[3],j) for j,q in enumerate(a.tolist()))
        print(k,m,gap[0],a[gap[1]].round(2),np.array(D.find_nearest(a[gap[1]])[0]).round(2))
