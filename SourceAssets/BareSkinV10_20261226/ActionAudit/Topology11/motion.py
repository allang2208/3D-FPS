"""Map morph support to actual render-section positions for the RoseLine front assembly."""
from paths import *
import numpy as np
sys.path.append(str(S.parent/'LOD6'))
from parse import read
def components(level,key):
    d=level.m[key]
    moving=np.any(d['d']!=0,axis=1)
    v=d['v'][moving]
    mat=np.array([s.mat for s in level.parts])
    sect=np.searchsorted([s.first for s in level.parts],v,side='right')-1
    # Distinct corner normals may split the same position. Keep the material and skin joint in the identity.
    x=level.v[v]
    weights=np.sort(np.where(x['w']>0, x['j'].astype('i8')*65536+np.rint(x['w']*65535).astype('i8'),0),axis=1)
    table=np.column_stack((mat[sect],x['p'],weights,d['d'][moving]))
    uniq=np.unique(table,axis=0)
    return uniq,dict(renderDeltas=len(d),moving=len(v),points=len(uniq),slots=sorted(map(int,np.unique(mat[sect]))),hash=hashlib.sha256(uniq.tobytes()).hexdigest())
def support(d):
    a=read(d/'rose.before');b=read(d/'rose.after')
    assert a.path==b.path and np.array_equal(a.bones,b.bones)
    before=a.lod[0];after=b.lod[0]
    assert set(before.m)==set(after.m)
    report={}
    for k in sorted(before.m):
        if not k.startswith('RL_'):continue
        x,p=components(before,k)
        y,q=components(after,k)
        match=np.array_equal(x,y)
        if not match or p!=q:print(k,p,q,match,flush=True)
        report[k]=dict(before=p,after=q,matched=match)
    assert report and 'RL_extended'in report
    return report
if __name__=='__main__':
    p=V/sys.argv[1]
    rec=support(p)
    print('channels',len(rec),'matched',sum(r['matched'] for r in rec.values()))
    save(p/'support.json',rec)
    assert all(r['matched']for r in rec.values())
