"""Reconcile projections on split UVs before reindexing the legacy pack's far vertices."""
from binding import *
from surface import unpack
import numpy as np
def prepare():
    jobs=aliases();table=read(cache/'donor_corners.json')
    out=cache/'Mountain'
    out.mkdir(exist_ok=True,parents=True)
    fixes=[]
    for r in jobs:
        if r['item']!=bags[0]or r.get('sex')!='Jason':continue
        b,ll=unpack(r['source_key'])
        assert len(ll)==2
        delta=np.fromfile(r['file'],'f').reshape(-1,3)
        q=delta[len(ll[0]['v']):]
        loc,inv,count=np.unique(ll[1]['v'],axis=0,return_inverse=True,return_counts=True)
        ix=inv.ravel()
        # Only reconcile a shared point on the same CPD mask. All render attributes stay separate.
        from surface import red
        m=red(r['source'],1)
        group=np.c_[ll[1]['v'],m]
        _,ix,count=np.unique(group,axis=0,return_inverse=True,return_counts=True)
        ix=ix.ravel()
        q[:]=np.column_stack([np.bincount(ix,weights=x)/count for x in q.T])[ix]
        file=out/(r['id']+'.corners')
        delta.tofile(file)
        r.update(dest=r['dest'].replace('/R1/'+r['kind']+'/','/R1/Reindex/'),file=str(file),patch=sha(file),corner_groups=len(count))
        fixes.append(r)
    assert len(fixes)==15
    save(ac/'R1/corner_jobs.json',fixes)
if __name__=='__main__':prepare()
