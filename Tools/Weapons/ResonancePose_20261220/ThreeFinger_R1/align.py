from core import *
from scipy.spatial import cKDTree
from itertools import permutations,product
def rigid(a,b):
    p=a.mean(0);q=b.mean(0);u,s,vt=np.linalg.svd((a-p).T@(b-q))
    r=u@vt;t=q-p@r
    return r,t
for n in NAMES:
    v,_=raw(work/n/'grip.bin');fbx=np.load(w/(n+'_fbx.npy'))
    v=np.unique(v.round(4),axis=0)
    tree=cKDTree(v)
    test=[]
    for order in permutations(range(3)):
        for mul in product([-1.,1.],repeat=3):
            a=fbx[:,order]*mul;t=v.mean(0)-a.mean(0)
            test.append((tree.query(a[::30]+t)[0].mean(),order,mul))
    err,order,mul=min(test)
    r=np.eye(3)[:,order]*mul
    for _ in range(12):
        t=v.mean(0)-fbx.mean(0)@r
        q,ii=tree.query(fbx@r+t)
        r,t=rigid(fbx,v[ii])
    print(n,err,order,mul,np.linalg.det(r),np.unique(ii).size,q.max(),r.round(6),t)
    print('max error',np.max(np.linalg.norm((fbx@r+t)-v[ii],axis=1)))
    np.savez(w/(n+'_map.npz'),r=r,t=t)
