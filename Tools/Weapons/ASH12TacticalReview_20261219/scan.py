import sys, numpy as np
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.dont_write_bytecode=True
from hands import *
from fitlib import *
def mod(tag):
    with (r3/'SavedLOD0'/('M4_1_1_'+tag+'.bin')).open('rb') as h:
        n,r=np.fromfile(h,'<i4',2);p=np.fromfile(h,'<f4',n*3).reshape(-1,3).astype('d');t=np.fromfile(h,'<i4',r).reshape(-1,3)
        ids=np.fromfile(h,'<i4')
    origin=json.loads((r3/'placements.json').read_text())['M4_1_1_'+tag]['datum']
    return p-origin,t,ids
for label in ['RL','BL','FL']:
    v,t,ids=mod(label)
    np.savez(w/(label+'_full.npz'),p=v,f=t,slots=ids)
    p,j=pack(v,t[ids==0]);np.savez(w/(label+'_bare.npz'),p=p,f=j)
for i,n in enumerate(names):
    H=[tree(*surface(i,'base',k)) for k in ['skin','gloves']]
    for s in [1,2]:
        sign=3.-2.*s
        X=[[31.94,31.42],[28.63,27.93],[28.62,27.92]][i][s-1]
        for label in ['RL','BL','FL']:
            p,t,ids=mod(label)
            p*=np.array([sign,1,sign]);p+=np.array([sign*X,0.,.69])
            alt=[]
            for y in [3.,16.,25.,36.,45.,52.,58.]:
                v=p+[0,y,0];C=tree(v,t)
                hits=[a.overlap(C) for a in H]
                z=len(hits[0])+len(hits[1]);alt.append(z)
            print(n,s,label,alt,flush=True)
    if i==2:
        for label in ['RL','BL','FL']:
            p,t,ids=mod(label);p=np.c_[p[:,2]+.35,p[:,1],-p[:,0]-55.2]
            alt=[]
            for y in (120,136,144,148,152,155,158):
                C=tree(p+[0,y,0],t)
                alt.append([len(h.overlap(C)) for h in H])
            print(n,'under',label,alt,flush=True)
