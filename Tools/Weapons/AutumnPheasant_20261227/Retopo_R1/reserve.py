"""Restore whole authored shells under the BL01 relief. Never splice open boundaries."""
import sys, numpy as np
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths_r import *
import scipy.sparse as sp
def split(d,high):
    v,f=d['v'],d['f']
    e=sp.coo_matrix((np.ones(f.size), (f.flatten(),np.roll(f,-1,axis=1).flatten())),shape=(len(v),len(v)))
    count,lab=sp.csgraph.connected_components(e,directed=False)
    idx=lab[f[:,0]]
    reserve=[]
    for num in range(count):
        pts=v[lab==num]
        if not len(pts):continue
        size=np.ptp(pts,axis=0)*1000;mid=(pts.min(0)+pts.max(0))*500
        rail=mid[2]>-20 and abs(mid[1])>12 and size[0]>40 and size[2]>14
        housing=mid[2]<-55 and abs(mid[1])>13.79 and size[0]>52 and size[2]>18
        diamond=abs(mid[1])>13.92 and abs(mid[0]-438.6)<.24 and abs(mid[2]+8.7)<.30 and size[0]<12
        relief=abs(mid[1])>13.92 and abs(mid[0]-434.16)<.25 and abs(mid[2]+68.33)<.25 and size[0]>15
        strip=abs(mid[1])<1 and -41<mid[2]<-32 and size[0]>72
        if housing or rail or diamond or relief or strip:reserve.append(num)
    print('Retained side plates',len(reserve),np.sum(np.isin(idx,reserve)),flush=True)
    if len(reserve)!=19:raise RuntimeError(str(reserve))
    keep=np.isin(idx,reserve)==high
    out={k:a[keep] for k,a in d.items() if k!='v'}
    used,inds=np.unique(out['f'],return_inverse=True)
    out['f']=inds.reshape(-1,3).astype('i');out['v']=v[used]
    return out
path=W/'BL01-lo.npz'
new=split(dict(np.load(path)),False)
# Keep the broad planes of the blue facets and rail flat across the chamfer edges.
ps=new['v'][new['f']]
n=np.cross(ps[:,1]-ps[:,0],ps[:,2]-ps[:,0])
n/=np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1.e-12)
side=(np.max(abs(n),axis=1)>.9999)&(np.max(np.ptp(ps,axis=1),axis=1)>.004)
new['n'][side]=n[side,None,:]
old=split(dict(np.load(W/'BL01-hi.npz')),True)
old['f']+=len(new['v'])
final={k:np.concatenate([new[k],old[k]]) for k in new}
print('BL01 revised triangles',len(final['f']))
np.savez(path,**final)
