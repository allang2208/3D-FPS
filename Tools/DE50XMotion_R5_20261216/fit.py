"""Build a compact animation basis from the project's V9 performance, never from reference poses."""
from pathlib import Path
import os
os.environ['OPENBLAS_NUM_THREADS']='4'
os.environ['OMP_NUM_THREADS']='4'
import numpy as np, json
from scipy.spatial.transform import Rotation
from scipy.sparse import coo_matrix

root=Path(__file__).resolve().parents[2]
out=root/'Work'/Path(__file__).resolve().parent.name
work=out/'Bake'
base=Path(os.getenv('FPS_DE50X_R4_CACHE',str(root/'Work/DE50XViewStudy_R4_20261216')))
work.mkdir(exist_ok=True,parents=True)

def fit():
    d=np.load(base/'motion.npz')
    X=d['pos'].astype(np.float64)
    V=np.einsum('fvi,fij->fvj',X-d['off'][:,None],d['rot'])
    bind=np.load(base/'bind.npz',allow_pickle=True)
    groups=bind['weights'].tolist()
    refs=V[76].copy()
    # Keep actual production weights and the approved corrected silhouette as the rest surface.
    names=sorted({k for g in groups for k,w in g.items() if w>0})
    parent={}
    for s in ('l','r'):
        parent['clavicle_'+s]='root'
        parent['upperarm_'+s]='clavicle_'+s
        parent['lowerarm_'+s]='upperarm_'+s
        parent['hand_'+s]='lowerarm_'+s
        for arm in ['lowerarm','upperarm']:
            for num in (1,2):parent[f'{arm}_twist_0{num}_{s}']=arm+'_'+s
        for finger in ('index','middle','ring','pinky','thumb'):
            prev='hand_'+s
            if finger!='thumb':
                key=finger+'_metacarpal_'+s;parent[key]=prev;prev=key
            for n in (1,2,3):
                key=f'{finger}_0{n}_{s}';parent[key]=prev;prev=key
    names=[k for k in parent if k in names]
    weights=np.zeros((len(refs),len(names)))
    for i,g in enumerate(groups):
        for k,w in g.items():
            if k in names:weights[i,names.index(k)]=w
    weights/=np.maximum(weights.sum(1)[:,None],1e-9)
    nf=len(V)
    transforms=np.zeros((nf,len(names),3,4))
    centers=[]
    for j,key in enumerate(names):
        ix=weights[:,j]>.002
        w=weights[ix,j]**2
        if w.sum()<1e-9:raise ValueError('Empty V9 group '+key)
        w/=w.sum()
        v=V[:,ix]
        p=refs[ix]
        x=w@p;centers.append(x)
        y=np.einsum('v,fvj->fj',w,v)
        mat=np.einsum('vi,fvj->fji',(p-x)*w[:,None],v-y[:,None])
        u,_,vh=np.linalg.svd(mat)
        u[:,:,2]*=np.sign(np.linalg.det(u@vh))[:,None]
        r=u@vh
        transforms[:,j,:,:3]=r
        transforms[:,j,:,3]=y-r@x
    # Sparse linear blend skinning and a regularized inverse for pose-space correctives.
    W=coo_matrix(weights).tocsr()
    residual=np.zeros(V.shape,dtype='f')
    for i,m in enumerate(transforms):
        mix=(W@m.reshape(len(names),12)).reshape(-1,3,4)
        r=mix[:,:,:3];tr=mix[:,:,3]
        err=V[i]-tr-np.einsum('nij,nj->ni',r,refs)
        rt=np.transpose(r,(0,2,1))
        offsets=np.linalg.solve(rt@r+.004*np.eye(3),rt@err[:,:,None])[:,:,0]
        residual[i]=offsets*np.minimum(1.,1.35/np.maximum(np.linalg.norm(offsets,axis=1),1.e-8))[:,None]
    # Compress separately so upper-body variants can borrow just the near arm.
    modes=[];values=[]
    for s in ('l','r'):
        which=d['sideR'] if s=='r' else ~d['sideR']
        x=residual[:,which,:].reshape(nf,-1)
        gram=x@x.T
        _,u=np.linalg.eigh(gram.astype('d'))
        u=u[:,-24:][:,::-1]
        gain=np.maximum(abs(u).max(0),.001)
        basis=((u.T@x)*gain[:,None]).reshape(24,-1,3)
        w=np.zeros((24,len(refs),3),'f');w[:,which]=basis
        modes.append(w)
        values.append(u/gain)
    np.savez(work/'skin.npz',base=refs.astype('f'),faces=d['faces'],uv=d['uv'],weights=weights.astype('f'),
             names=names,centers=centers,correctives=np.vstack(modes),parents=[parent[k] for k in names])
    np.savez(work/'poses.npz',motion=transforms,coeff=np.hstack(values),names=names,
             rot=d['rot'],off=d['off'],cam=d['cam'],carry=d['carried'],turn=d['turn'])
    print('V9 control basis',len(names),'bones /',len(modes)*24,'corrective shapes',flush=True)
if __name__=='__main__':fit()
