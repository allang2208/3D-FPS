from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.dont_write_bytecode=True
from seat import *
for n in ('lmg201_0','svch_0'):
    R,t=grip_frame(n)
    v,b=raw(old/n/'body.bin');v,b=trim((v-t)@R,b,[-70,46,-173],[260,286,53]);B=tree(v,b)
    g,fg=shape_in_frame(n)
    route=np.load(tmp/'akm_0_route.npy')
    h=Hand(n,'gloves')
    for drop in [0,4,8,12,17,22,26]:
        z=np.array([0,0,-drop])
        hits=[]
        for k,T in enumerate(route):
            p=h.skin(T)+z
            a=tree(p,h.f)
            pairs=a.overlap(B)
            hits.append(len(pairs))
        print(n,drop,hits)
