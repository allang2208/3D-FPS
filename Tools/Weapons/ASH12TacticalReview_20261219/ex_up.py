"""Additional trial: vertically adjust the removable secondary rail together with its device."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.dont_write_bytecode=True
from fitlib import *
from hands import *
def compact(v,f):
    used,idx=np.unique(f.ravel(),return_inverse=True);return v[used],idx.reshape(-1,3)
r={}
hand=[surface(1,'base',k) for k in ['skin','gloves']]
for k in ['RL','BL','FL']:
    kind='flashlight' if k=='FL' else 'laser'
    v,t=fetch('1_'+kind+'_skin');H=tree(v,t)
    a,b=fetch('1_'+kind+'_side2')
    p,f=fetch('eclipse_other_'+k);q={}
    for z in [0.,2.,3.,4.,5.]:
        delta=np.array([0.,0.,z])
        T=tree(p+delta,f);rail=tree(a+delta,b)
        row=dict(body=len(T.overlap(H)),rail_skin_pairs=len(rail.overlap(H)),hand=[len(T.overlap(tree(*x))) for x in hand],hand_to_rail=[len(rail.overlap(tree(*x))) for x in hand],glove_mm=round(near(T,hand[1][0][::3]),3))
        q[z]=row
        if z in (0.,4.):print(k,z,row,flush=True)
    r[k]=q
(out/'eclipse_shift.json').write_text(json.dumps(r,indent=2))
