"""All poses use the current per-side mesh and the matching skinned frame-0 receiver."""
import numpy as np,json
from pathlib import Path
def raw(path):
    with path.open('rb') as h:
        n,i=np.fromfile(h,'<i4',2)
        return np.fromfile(h,'<f4',3*n).reshape(-1,3).astype('d'),np.fromfile(h,'<u4',i).reshape(-1,3)
def common(v,side):
    return v if side==1 else v*[-1.,1.,-1.]+[1.69766,0.,139.99612]
def source(base,i,s):
    return base/f'RedLaser_20261219/Game_R4/Rails/ue_qbz191__{i}_{s}'
def device(w,i,s,k):
    d=np.load(w/f'{k}_{0 if k=="light" else i}_{s}.npz')
    return d['p'],d['f']
labels=['factory','obsidian','argent']
types=['red','gold','light']
def clip(v,f,lo,hi):
    faces=v[f]
    good=((faces.min(1)<=hi)&(faces.max(1)>=lo)).all(1)
    used,idx=np.unique(f[good].ravel(),return_inverse=True)
    return v[used],idx.reshape(-1,3)
