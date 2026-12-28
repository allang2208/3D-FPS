"""Resolve triangle edits against immutable source corners. Reject changes to any authored moving or protected material."""
from survey import *
def resolve(k,batch):
    folder=V/batch
    p=folder/(k+'.plan');q=folder/(k+'.json')
    h=load(q)
    assert h['plan']==sha(p) and h['source']==sha(S/'reduce.cpp')
    f=V/'src1'/(k+'.raw');assert h['raw']==sha(f)
    r=np.fromfile(f,dtype=dt)
    edits=np.fromfile(p,dtype='<i4').reshape(-1,4)
    assert len(edits)>0 and np.all(np.diff(edits[:,0])>0)
    idx=np.searchsorted(r['id'],edits[:,0])
    assert np.all(r['id'][idx]==edits[:,0])
    drop=edits[:,1]<0;remain=edits[~drop,1:]
    c=r['c'].reshape(-1)
    lookup=np.full(c['i'].max()+1,-1,np.int32)
    lookup[c['i']]=np.arange(len(c))
    refs=lookup[remain];assert refs.min()>=0
    out=c[refs]
    slots=r['slot'][idx]
    assert np.all(r['slot'][refs//3]==slots[~drop,None])
    init=r['c'][idx[~drop]]
    assert np.array_equal(init['b'],out['b'])
    assert not np.any((init['i']!=out['i']) & (init['b']<0))
    assert not np.any(r['c']['b'][idx]<0)
    protected={'hk':[7,11,12],'silent':[7,8,9,11,12],'heavy':[3,4,5,12,14,15],
               'rose':[3,4,*range(11,19)],'eclipse':[3,4,*range(11,14)],'pkm':[8,11,19,20]}
    assert not set(protected[k]).intersection(slots)
    def areas(a):
        p=np.asarray(a['p'],dtype='f8');uv=np.asarray(a['uv'],dtype='f8')
        u=uv[:,1]-uv[:,0];v=uv[:,2]-uv[:,0]
        return np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]),u[:,0]*v[:,1]-u[:,1]*v[:,0]
    normal,uv=areas(init);newn,newuv=areas(out)
    assert ((normal*newn).sum(1)>0).all()
    assert not np.any((np.abs(uv)>1.e-10)&(newuv*uv<=0))
    result=dict(**h,trianglesRemoved=int(drop.sum()),trianglesRebuilt=len(remain),
        slots=[dict(slot=int(i),before=int(sum(r['slot']==i)),removed=int(sum(slots[drop]==i)),rebuilt=int(sum(slots[~drop]==i)))for i in np.unique(r['slot'])],
        metrics=(folder/(k+'.log')).read_text().splitlines()[-2])
    print(k,result['metrics'],flush=True)
    return result
if __name__=='__main__':
    batch=sys.argv[1];save(V/batch/'selection.json',{k:resolve(k,batch)for k in names})
