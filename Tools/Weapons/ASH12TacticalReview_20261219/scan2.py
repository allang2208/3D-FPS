import sys, numpy as np
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.dont_write_bytecode=True
from hands import *
from fitlib import *
for i,n in enumerate(names):
    H=[tree(*surface(i,'base',k)) for k in ['skin','gloves']]
    for s in [1,2]:
        sign=3.-2.*s
        X=[[31.94,31.42],[28.63,27.93],[28.62,27.92]][i][s-1]
        for label in ['RL','BL','FL']:
            p,t=fetch(label+'_full')
            p=p*[sign,1,sign]+[sign*X,0.,.69]
            trials=[]
            for y,z in [(-8,0),(-3,0),(56,0),(60,0),(64,0),(56,4),(56,8),(56,12),(56,16),(56,20),(56,24),(56,28),(67,0),(72,0),(77,0),(82,0),(87,0),(92,0),(97,0),(102,0),(107,0),(112,0),(117,0),(122,0),(127,0)]:
                A=tree(p+[0,y,z],t)
                tests=[b.overlap(A) for b in H]
                if not any(tests):trials.append((y,z))
            print(n,s,label,[f for f in trials if f[0]<65],min([f[0] for f in trials if f[0]>64]+[999]),flush=True)
