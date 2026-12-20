from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.dont_write_bytecode=True
from handfit import *
V,T=ref(0,'receiver');H=tree(V,T)
cases=[tree(*get(old/f'factory_{s}_{k}.npz')) for s in ['main','other'] for k in ['RL','BL','FL']]
for name0 in ['skin','gloves']:
    P,F=get(w/(name0+'_release.npz'));R=[]
    for pts in P:
        A=tree(pts,F)
        R.append([len(H.overlap(A)),sum(len(T.overlap(A)) for T in cases)])
    print(name0,R,flush=True)
