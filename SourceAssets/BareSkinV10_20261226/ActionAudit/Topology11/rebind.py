"""Rebase the render IDs in sparse LOD0 skin bindings. All rest points and solver data stay intact."""
from paths import *
import numpy as np
sys.path.append(str(S.parent/'LOD6'))
from parse import read
def sections(l):
    return np.array([(x.mat,x.first,x.num,x.skin)for x in l.parts],dtype='<i4')
def triangle_order(t):
    lowest=t.argmin(axis=1)
    tri=np.take_along_axis(t,(np.arange(3)[None,:]+lowest[:,None])%3,axis=1)
    return tri[np.lexsort(tri.T)]
def mapping(a,b):
    assert len(a.v)==len(b.v) and len(a.t)==len(b.t)
    attrs=['p','n','uv','j','w']
    ix=np.arange(len(a.v))
    if not all(np.array_equal(a.v[t],b.v[t])for t in attrs):
        def index(q):
            keys=np.column_stack([q.v[t] for t in attrs])
            return np.lexsort(keys.T)
        ix[index(a)]=index(b)
    for tag in attrs:assert np.array_equal(a.v[tag],b.v[tag][ix]),tag
    assert np.array_equal(triangle_order(ix[a.t]),triangle_order(b.t)),'skin indices changed'
    assert set(a.m)==set(b.m)
    for k in a.m:
        x=a.m[k];y=b.m[k]
        xids=ix[x['v']];yids=y['v']
        aa=np.argsort(xids);bb=np.argsort(yids)
        assert np.array_equal(xids[aa],yids[bb]) and np.array_equal(x['d'][aa],y['d'][bb]),k
    lookup=np.full(a.n,-1,np.int32);lookup[a.v['id']]=b.v['id'][ix]
    return lookup
def bank(src,dest,a,b,path):
    data=bytearray(src.read_bytes());p=0
    def i():
        nonlocal p
        val=struct.unpack_from('<i',data,p)[0];p+=4;return val
    def string():
        nonlocal p
        n=i();txt=data[p:p+n].decode();p+=n;return txt
    def block(stride):
        nonlocal p
        n=i();k=p;p+=stride*n
        assert n>=0 and p<=len(data)
        return k,n
    assert i()==0x31474641 and string()==path
    nv=p;assert i()==a.n
    s,count=block(16)
    table=np.ndarray((count,4),'<i4',buffer=data,offset=s)
    assert np.array_equal(table,sections(a))
    for _ in range(i()):string()
    groups=i();outputs=i()
    # ArmFold::Face consists of three vertex indices and the region identifier.
    for stride in [12,4,16,8,4]:block(stride)
    mapstart,n=block(8)
    links=np.ndarray((n,2),'<i4',buffer=data,offset=mapstart)
    assert np.unique(links[:,0]).size==outputs
    for _ in range(i()):string();block(16)
    assert p==len(data)
    lookup=mapping(a,b)
    fresh=lookup[links[:,1]]
    assert (fresh>=0).all() and (fresh<b.n).all() and len(np.unique(fresh))==n
    links[:,1]=fresh
    links[:]=links[np.argsort(fresh)]
    struct.pack_into('<i',data,nv,b.n)
    table[:]=sections(b)
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_bytes(data)
    return dict(outputs=outputs,mapped=n,old_total=a.n,new_total=b.n,old=sha(src),new=sha(dest))
def summary(x):
    return [dict(triangles=sum(s.nt for s in l.parts),vertices=l.n,handTriangles=len(l.t),handVertices=len(l.v),
        screen=l.screen,active=sum(v>0 for v in l.total.values()),joint=sum(v>0 for k,v in l.total.items() if k.startswith(('JC_Elbow','JC_Wrist'))))for l in x.lod]
def stage(n,batch,loadback):
    t=load(S/'targets.json')[n]
    before=read(V/'src1'/(n+'.skin'));d=V/batch
    assert (d/'exit.txt').read_text('utf-8-sig').strip()=='0'
    assert (V/loadback/'exit.txt').read_text('utf-8-sig').strip()=='0'
    assert sha(d/(n+'.skin'))==sha(V/loadback/(n+'.skin'))
    current=read(V/loadback/(n+'.skin'))
    assert before.path==current.path and np.array_equal(before.bones,current.bones)
    assert len(before.lod)==len(current.lod)==4
    report=dict(path=t['path'],batch=batch,loaded=loadback,old=summary(before),new=summary(current),files={})
    if n=='rose':
        from motion import support
        support_map=support(d)
        save(d/'support.json',support_map)
        assert all(s['matched'] for s in support_map.values()),'mechanical morph positions'
        report['mechanical']=support_map
    for i,(a,b) in enumerate(zip(before.lod,current.lod)):
        assert a.screen==b.screen and a.hyst==b.hyst and a.c==b.c
        assert [(s.slot,s.name,s.skin,s.mat)for s in a.parts]==[(s.slot,s.name,s.skin,s.mat)for s in b.parts],(i,'slot order')
        assert not any(s.badp or s.baduv or (s.skin and s.flat) for s in b.parts)
        assert all(v==0 or b.total[k]>0 for k,v in a.total.items()),(i,'missing original morph')
        if i==0:
            assert set(a.total)==set(b.total)
            for name,num in a.total.items():
                if num!=b.total[name]:
                    # A regenerated render wedge can add a duplicate position or a zero-position
                    # tangent correction. Any change in distinct transformed points is disallowed.
                    assert n=='rose' and name in support_map and support_map[name]['matched'] and b.total[name]>=num,(n,name,num,b.total[name])
            for x,y in zip(a.parts,b.parts):
                if any(z in x.slot.lower()for z in ('mag','box','letter','trigger','piston','resin','ink','obsidian','emissive')):
                    assert x.nt==y.nt and x.num==y.num,(n,x.slot,x.nt,y.nt)
        if i>0:assert report['new'][i]['triangles']<report['new'][i-1]['triangles']
    assert report['new'][0]['triangles']<report['old'][0]['triangles']
    rel,table=t['files'].keys()
    stage=F/'Staged'/batch
    report['binding']=bank(F/'Before'/table,stage/table,before.lod[0],current.lod[0],t['path'])
    preserve(d/(n+'.uasset'),stage/rel)
    for name,prior in t['files'].items():
        p=stage/name
        assert sha(F/'Before'/name)==prior
        report['files'][name]=dict(before=prior,after=sha(p),oldBytes=(F/'Before'/name).stat().st_size,newBytes=p.stat().st_size)
    save(stage/(n+'.json'),report)
    print(n,'LOD',[r['triangles']for r in report['new']],'bindings',report['binding']['mapped'],'saved',report['files'][rel]['oldBytes']-report['files'][rel]['newBytes'])
if __name__=='__main__':
    chosen=load(S/'selected.json')
    for n in sys.argv[3].split(','):
        if chosen.get(n)!=sys.argv[1]:
            print(n,sys.argv[1],'superseded by',chosen.get(n));continue
        stage(n,sys.argv[1],sys.argv[2])
