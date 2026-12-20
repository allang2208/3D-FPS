from pathlib import Path
import numpy as np,json,os,sys
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components
w=Path(__file__).resolve().parent
r=w.parents[1]/'OutpostWorkers/Refit_20261220'
sys.path.insert(0,str(r));os.chdir(r)
from fit import *
q=mesh('UE_2');b=mesh('UE_Body')
v=q.v
if __name__=='__main__':
 t=q.edges;count,idx=connected_components(csr_matrix((np.ones(len(t)),(t[:,0],t[:,1])),shape=(len(v),len(v))),directed=False)
 np.save(w/'islands.npy',idx)
 print('bones',len(q.names),[(n,q.idx[n],q.rest[q.idx[n],:3,3].round(2)) for n in ['neck_01','neck_02','head','pelvis','spine_03','calf_l','foot_r']])
 for j in range(8):
    a=q.verts([j]);p=v[a];print('part',j,q.slots[j],len(a),np.round([p.min(0),p.max(0)],1).flatten())
    if j not in [0,2,3,4]:continue
    values,cs=np.unique(idx[a],return_counts=True)
    for i,ct in sorted(zip(values,cs),key=lambda x:-x[1])[:8]:
        p=v[idx==i];print(i,ct,np.round(np.r_[p.min(0),p.max(0)],1))
 for j in [12,15,21,23,27,33,38,42,48,55,68,74,86,90,95,98,100,101,103,105,110,120,130,136,142,145,147,149,152,154]:
    p=v[(abs(v[:,2]-j)<1)&(abs(v[:,0])<(22 if j<112 else 20))];print(j,np.round(np.r_[p.min(0),p.max(0)],2) if len(p) else '-')
