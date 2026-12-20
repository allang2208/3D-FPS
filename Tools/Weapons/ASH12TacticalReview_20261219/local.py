from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.dont_write_bytecode=True
from fitlib import *
from hands import *
a,f=surface(0,'base');h=tree(a,f)
for m in modes(0):
 for k in ['RL','BL','FL']:
    d=np.load(w/f'factory_{m}_{k}.npz')
    p,t,n=d['p'],d['f'],int(d['base'])
    for label,z in [('body',t[:n]),('base',t[n:])]:
        q=h.overlap(tree(p,z))
        print(m,k,label,len(q),span(a,f,p,z,q))
