from parse import *
from scipy.spatial import cKDTree as Tree
from collections import Counter
def active(q):
    return {k for k,d in q.m.items() if len(d) and k.startswith('JC_') and np.max(np.abs(d['d']))>1.e-7}
def matrix(q,k):
    r=np.zeros((len(q.v),3),np.float32)
    if k in q.m:r[q.m[k]['v']]=q.m[k]['d']
    return r
def stats(q,ref):
    v=q.v;t=q.t;a=v['p'];uv=v['uv']
    sset=active(q);base=active(ref)
    boneerr=np.abs(v['w'].sum(1)-1) if len(v) else np.array([0])
    area=0;top=0;invalid=0;far=0.0
    if len(v):
        X=a[t]
        area=float(np.linalg.norm(np.cross(X[:,1]-X[:,0],X[:,2]-X[:,0]),axis=1).sum()*.5)
        invalid=int((~np.isfinite(np.c_[a,v['n'],v['w'],uv])).any(1).sum())
    if len(v)and len(ref.v)and q.l:
        dist,nearest=Tree(ref.v['p']).query(a);far=float(dist.max())
    nonempty={k:row for k,row in q.m.items()if len(row)}
    maxdelta=max((float(np.linalg.norm(d['d'],axis=1).max())for d in nonempty.values()),default=0)
    return dict(lod=q.l,n=q.n,tri=sum(s.nt for s in q.parts),verts=len(v),faces=len(q.t),area=area,
        screen=round(q.screen,5),hyst=round(q.hyst,5),base=q.base,reduced=q.auto,remap=q.remap,threshold=q.thresh,
        material=sorted(set(s.slot for s in q.parts if s.skin and s.nt)),active=len(sset),missing=sorted(base-sset),
        total_morph=sum(b>0 for b in q.total.values()),nonfinite=invalid+sum(s.baduv+s.badp for s in q.parts),
        bad_weights=int((boneerr>.0001).sum()),collapsed_sections=[s.slot for s in q.parts if s.nt and s.flat==s.nt],
        flat_uv=sum(s.flat for s in q.parts if s.skin),degenerate=sum(s.tiny for s in q.parts if s.skin),max_delta=maxdelta,nearest=far,
        invalid_morph=sum(not np.isfinite(t['d']).all()for t in nonempty.values()))
def metrics(m):
    levels=[stats(q,m.lod[0])for q in m.lod]
    return dict(path=m.path,levels=levels)
def problems(row,glove=False):
    q=row['levels'];root=q[0]
    faults=[]
    for j,x in enumerate(q):
        if x['nonfinite']or x['invalid_morph']or x['bad_weights'] or not x['verts']or not x['faces']:faults.append(f'{j}-invalid')
        if j and (x['screen']>=q[j-1]['screen']or x['screen']<0 or x['tri']>q[j-1]['tri']):faults.append(f'{j}-order')
        if j and not glove and root['active']and not x['active']:faults.append(f'{j}-no_shapes')
        if j and not glove and x['material']!=root['material']:faults.append(f'{j}-skin_sections')
        if not glove and x['collapsed_sections']:faults.append(f'{j}-no_uv')
    return faults
def compare(a,b):
    base=a.lod[0];post=b.lod[0]
    assert a.path==b.path
    out=dict(skeleton=np.array_equal(a.bones,b.bones),tier_count=len(a.lod)==len(b.lod),skin=np.array_equal(base.v,post.v),topology=np.array_equal(base.t,post.t),addresses=np.array_equal(base.v['id'],post.v['id']),
        binding=[(s.mat,s.first,s.num,s.nt,s.name)for s in base.parts]==[(s.mat,s.first,s.num,s.nt,s.name)for s in post.parts],
        morph=set(base.m)==set(post.m)and all(np.array_equal(base.m[k],post.m[k])for k in base.m))
    return out
def batch(name,other='survey',glove=False):
    out={}
    for f in sorted((V/name/'data').glob('*.bin')):
        k=f.stem
        if not f.stat().st_size:continue
        try:b=read(f)
        except (ValueError,struct.error,AssertionError):
            print('incomplete',k);continue
        r=metrics(b);r['faults']=problems(r,glove)
        if name!=other and (V/other/'data'/f.name).exists():r['preserved']=compare(read(V/other/'data'/f.name),b)
        out[k]=r
    save(V/(name+'-stats.json'),out)
    print(name,len(out),sum(len(m['levels'])for m in out.values()),Counter(f for m in out.values()for f in m['faults']))
    if name!=other:print('differences',Counter(n for r in out.values()for n,b in r.get('preserved',{}).items()if not b))
if __name__=='__main__':batch(sys.argv[1],glove=sys.argv[1].startswith('outfits'))
