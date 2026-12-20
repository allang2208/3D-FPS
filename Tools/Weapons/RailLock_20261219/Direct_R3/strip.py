"""Extract complete islands at the original housing joint. Keep original optics and UVs."""
from common import *
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
report={}
for k in donors:
    p,t,ids=fixture(batch/'Inputs'/(k+'.bin'))
    if k=='FL':
        drop=ids==1
    else:
        v,inv=np.unique(p.round(3),axis=0,return_inverse=True)
        b=inv.ravel()[t]
        n,l=connected_components(coo_matrix((np.ones(b.size),(b.ravel(),b[:,[1,2,0]].ravel())),shape=(len(v),len(v))),directed=False)
        low=np.full(n,500.);high=np.full(n,-500.);np.minimum.at(low,l,v[:,0]);np.maximum.at(high,l,v[:,0])
        cutoff=40.48 if k=='RL' else 39.65
        parts=low<cutoff
        print(k,'joint',low[~parts].min(),high[parts].max(), 'removed islands',sum(parts))
        if high[parts].max()>42.:raise RuntimeError('Unexpected retained shell island')
        drop=parts[l[b[:,0]]]
    idx,rev=np.unique(t[~drop].ravel(),return_inverse=True)
    print(k,len(t),int(drop.sum()),p[idx].min(0),p[idx].max(0))
    np.savez(w/(k+'_bare.npz'),p=p[idx],f=rev.reshape(-1,3))
    report[k]=dict(drop=np.flatnonzero(drop).tolist(),total=len(t),retained=int((~drop).sum()))
(src/'cut.json').write_text(json.dumps(report))
