"""Collect the union of observed trouble spots, including grip poses, across shared carriers."""
from matrix import *
def mask(k,expand=()):
    dest=D/'lod_mask';dest.mkdir(exist_ok=True)
    f=k+'.npy'
    hits=np.load(D/'lod_counts'/f)
    for add in ['lod_grip_before','legacy_before']:
        c=D/(add+'_counts')/f
        if c.exists():hits+=np.load(c)
    residual=np.zeros_like(hits)
    for add in expand:
        c=D/(add+'_counts')/f
        if c.exists():residual+=np.load(c)
    if residual.sum():
        v=linked(k,k,'lod')
        wt=v.weld[v.face[:,:3]]
        hit=np.isin(wt,np.unique(wt[residual[v.faceid]>0])).any(1)
        hits[v.faceid[hit]]+=1
    np.save(dest/f,hits)
if __name__=='__main__':
    keys=[k for k in sys.argv[1:] if k in mesh_paths]
    expand=[g for g in sys.argv[1:] if g not in keys]
    if not keys:
        assert len(list((D/'lod_counts').glob('*.npy')))==len(mesh_paths)
        for log in ['lod-run','grip-run']:assert 'DONE' in (D/(log+'.log')).read_text()
    for k in keys or mesh_paths:mask(k,expand)
    print('ready',len(keys or mesh_paths),expand)
