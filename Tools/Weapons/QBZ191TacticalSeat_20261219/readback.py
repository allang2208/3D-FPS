"""Recover the staged rail, lamp and plate vertices without re-solving an already encoded mount."""
import numpy as np,json,sys
from pathlib import Path
src,w=map(Path,sys.argv[1:3]);saved=w/'SavedLOD0';saved.mkdir(exist_ok=True)
tr=np.array(json.loads((src/'bind.json').read_text()))
for j,k in enumerate(['carbon','argent','lamp1','lamp2']):
    with (w/('saved_'+k+'.bin')).open('rb') as fh:
        n,t=np.fromfile(fh,'<i4',2)
        p=np.fromfile(fh,'<f4',n*3).reshape(-1,3)*[10.,-10.,10.]
        f=np.fromfile(fh,'<i4',t).reshape(-1,3)
        ids=np.fromfile(fh,'<i4',t//3)
    if j<2:p=(p-tr[:3,3]*1000.)@np.linalg.inv(tr[:3,:3]).T
    def store(name,tri):
        sel,inv=np.unique(tri.ravel(),return_inverse=True)
        v=p[sel]
        print(name,len(tri),v.min(0).round(4),v.max(0).round(4))
        np.savez(saved/(name+'.npz'),p=v,f=inv.reshape(-1,3))
    if j<2:
        store('rail'+str(j+1),f[ids==-1])
        if j==1:
            for a in range(7):store('plate'+str(a),f[ids==a])
    else:store(k,f)
