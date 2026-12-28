"""Map the approved retopologized core to the host's actual installed QR. All coordinates are Blender bind space."""
from comp import *
import numpy as np
from scipy.spatial import cKDTree
lib=W.parent/'Retopo_R1'
def core(level):
    name='Mapping.npz' if level=='hi' else 'QR.npz'
    source=OUT/'Meshes/Core'/name
    if not source.is_file():source=AP/HERE.name/'Source/Meshes/Core'/name
    if source.is_file():return dict(np.load(source))
    raw=dict(np.load(lib/('QR-'+level+'.npz')))
    mask=raw['g']==1
    idx,faces=np.unique(raw['f'][mask],return_inverse=True)
    return dict(v=raw['v'][idx],f=faces.reshape(-1,3).astype('i'),n=raw['n'][mask],uv0=raw['uv'][mask],mat=raw['mat'][mask]-1)
hi=core('hi');low=core('lo')
hv=hi['v'];hf=hi['f']
tree=cKDTree(hv);centers=cKDTree(hv[hf].mean(1))
samples=np.arange(0,len(hf),27)
def solve(x,y):
    # Homogeneous row-vector fit, including the authored length/axis treatment.
    return np.linalg.lstsq(np.column_stack([x,np.ones(len(x))]),y,rcond=None)[0]
def atlas(src):
    ids=src['mat'];sel=np.flatnonzero(ids==np.bincount(ids).argmax())[::17]
    def cost(ch):
        points=src[ch][sel].reshape(-1,2)
        inner=points[((points>0)&(points<1)).all(axis=1)]
        if len(inner)<len(points)*.55:return 100.
        return abs(.297-float(inner.std()))
    return min((ch for ch in src if ch.startswith('uv')),key=cost)
def fit(k,src):
    rng=np.random.default_rng(725)
    v=src['v'];f=src['f']
    uv=src[atlas(src)].reshape(-1,2)
    valid=np.flatnonzero((uv[:,0]>0)&(uv[:,0]<1)&(uv[:,1]>0)&(uv[:,1]<1))
    if not len(valid):raise RuntimeError('Missing atlas '+k)
    ds,ix=cKDTree(uv[valid]).query(hi['uv0'][samples,0],workers=3)
    ix=valid[ix]
    x=hv[hf[samples,0]];y=v[f.ravel()[ix]]
    mask=ds<.00042
    x=x[mask];y=y[mask]
    if len(x)<90:raise RuntimeError('unrecognized atlas '+k)
    best=0;keep=None
    for it in range(120):
        ids=rng.choice(len(x),5,replace=False)
        mat=solve(x[ids],y[ids])
        resid=np.sum((x@mat[:3]+mat[3]-y)**2,1)
        use=resid<.00028**2
        if use.sum()>best:best=int(use.sum());keep=use
        if best>.8*len(x):break
    if best<80:raise RuntimeError('unrecognized host '+k+' '+str(best))
    mat=solve(x[keep],y[keep])
    for tolerance in (.00014,.00006,.00002,.00001):
        resid=np.linalg.norm(x@mat[:3]+mat[3]-y,axis=1)
        if (resid<tolerance).sum()>150:
            keep=resid<tolerance
            mat=solve(x[keep],y[keep])
    print(k,'inliers',best,'/',len(x),'scale',np.linalg.svd(mat[:3],compute_uv=False).round(3),'median_um',round(np.median(resid[keep])*1e6,3),flush=True)
    return mat
def split(k,src,M):
    v=src['v'];f=src['f'];idt=src['mat']
    aligned=(v-M[3])@np.linalg.inv(M[:3])
    d,ix=tree.query(aligned,workers=3)
    center=aligned[f].mean(1)
    dist,ids=centers.query(center,workers=3)
    match=hi['mat'][ids]
    print('  delta_um',np.round(np.percentile(d,[50,87,95,99])*1e6,2),'residual_ext',sum(dist>.001),flush=True)
    print('  zones',[(int(i),int((idt==i).sum()),int(((idt==i)&(dist>.0002)).sum()))for i in np.unique(idt)],flush=True)
    return aligned,d,ix,dist,ids
if __name__=='__main__':
    for k in (sys.argv[1:] or list(qr)):
        src=dict(np.load(ORIG/(k+'.npz')))
        try:
            M=fit(k,src);np.save(ORIG/(k+'-M.npy'),M)
            split(k,src,M)
        except Exception as e:print('NEEDS FRAME',k,e,flush=True)
