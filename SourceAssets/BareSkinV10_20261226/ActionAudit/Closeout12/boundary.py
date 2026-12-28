from manifest import *
import struct,numpy as np
sys.path.insert(0,str(S.parent/'LOD6'))
from parse import read
sys.path.pop(0)
from types import SimpleNamespace as NS
topo=S.parent/'Topology11'
def record(n):
    m=load(topo/'Results.json')[n]
    out=next(z for z in load(L/'installed.json')['by_asset']if z['path']==m['path'])
    p=P/'Content/ColdSteelData/FirstPersonArms/V10'/out['file']
    assert sha(p)==out['sha256']
    current=read(D/'Topology11'/m['loaded']/(n+'.skin'))
    data=p.read_bytes();i=0
    def integer():
        nonlocal i
        v=struct.unpack_from('<i',data,i)[0];i+=4;return v
    def string():
        nonlocal i
        l=integer();s=data[i:i+l].decode();i+=l;return s
    def block(dtype):
        nonlocal i
        n=integer();arr=np.frombuffer(data,dtype=dtype,count=n,offset=i);i+=arr.nbytes;return arr
    assert integer()==0x31474641 and string()==out['path']
    level=current.lod[0]
    assert integer()==level.n
    sections=block('4i4')
    joints=[string()for _ in range(integer())]
    start=i
    groups=integer();outputs=integer()
    points=block('3f4');weld=block('i4');face=block('4i4')
    inf=block(np.dtype([('bone','i4'),('w','f4')]))
    ends=block('i4')
    pairs=block('2i4')
    delta={string():block(np.dtype([('id','i4'),('d','3f4')]))for _ in range(integer())}
    assert len(data)==i and len(ends)==len(weld)==len(points)
    return NS(**locals())
def expand(b,contact):
    # Work from the exact saved T11 renderer indices. Map the old packet to triangles, including seam twins.
    q=b.level;v=q.v;t=q.t
    _,idx=np.unique(np.concatenate([v['p'],b.points]).astype('f8').round(4),axis=0,return_inverse=True)
    wf,wc=idx.ravel()[:len(v)],idx.ravel()[len(v):]
    lut={tuple(a):i for i,a in enumerate(wf[t])}
    source=np.array([lut[tuple(row)]for row in wc[b.face[:,:3]]])
    old=np.full(len(b.points),-1,'i4')
    old[b.face[:,:3]]=t[source]
    assert np.array_equal(t[source],old[b.face[:,:3]]) and np.array_equal(v['p'][old],b.points)
    assert (old>=0).all() and (np.diff(source)>0).all()
    order=np.empty(b.groups,'i4');order[b.weld]=wc
    assert len(np.unique(order))==b.groups
    assert np.array_equal(np.column_stack([b.weld,v['id'][old]])[b.weld<b.outputs],b.pairs)
    marks=np.zeros(int(wf.max())+1,bool)
    marks[order[:b.outputs]]=True
    wtri=wf[t]
    region=np.zeros(len(t),np.int32);region[source]=b.face[:,3]
    support=np.zeros(len(t),bool);support[source]=True
    faces=source[contact]
    if len(faces):
        assert np.all(region[faces]==-1)
        ring=np.isin(wtri,wtri[faces]).any(1)
        extra=np.zeros_like(marks)
        extra[wtri[ring]]=True
        marks|=extra
        # Include the full incident fan, its neighbors, and all contributing normal faces.
        first=extra[wtri].any(1)
        extra[wtri[first]]=True
        watch=extra[wtri].any(1)
        extra[wtri[watch]]=True
        support|=extra[wtri].any(1)
        assert np.isin(region[watch],[-1,0]).all()
        region[watch]=-1
    indices,remapped=np.unique(t[support],return_inverse=True)
    unique,inv=np.unique(wf[indices],return_inverse=True)
    ranks=np.argsort(np.argsort(~marks[unique],kind='stable'))
    weld=ranks[inv.ravel()].astype('i4')
    outputs=int(marks.sum())
    packet=np.column_stack([remapped.reshape((-1,3)),region[support]]).astype('i4')
    skin=v[indices]
    names={name.lower():index for index,name in enumerate(b.joints)}
    bones=np.array([names.get(key.lower(),-1)for key in b.current.bones])
    used=skin['w']>0
    inf=np.empty(used.sum(),dtype=b.inf.dtype)
    inf['bone']=bones[skin['j'][used]];inf['w']=skin['w'][used]
    assert np.all(inf['bone']>=0)
    ends=np.cumsum(used.sum(1)).astype('i4')
    mapped=np.column_stack([weld,skin['id']])[weld<outputs].astype('i4')
    assert len(np.unique(mapped[:,0]))==outputs
    data=[b.data[:b.start]]
    def put(*vals):data.append(struct.pack('<'+'i'*len(vals),*vals))
    def array(a):put(len(a));data.append(a.tobytes())
    put(len(unique),outputs)
    for a in (skin['p'],weld,packet,inf,ends,mapped):array(a)
    local=np.full(len(v),-1,'i4');local[indices]=np.arange(len(indices))
    channels={}
    for name,deltas in q.m.items():
        ids=local[deltas['v']]
        take=ids>=0
        if not take.any():continue
        arr=deltas[take].copy();arr['v']=ids[take];channels[name]=arr
    assert set(channels)==set(b.delta),set(channels)^set(b.delta)
    put(len(channels))
    for name in b.delta:
        text=name.encode('ascii');put(len(text));data.append(text);array(channels[name])
    return b''.join(data),dict(outputs=outputs,vertices=len(indices),triangles=len(packet),channels=len(channels),renderMap=len(mapped),
                                  observed=contact,handFaces=faces.tolist(),movableAdded=outputs-b.outputs)
def make():
    b=record('rose')
    observed=load(V/'Peers/dedicatedb/geometry.json')['residual']
    assert len(observed)==1 and observed[0]['mesh']=='SK_ASH12_RoseLine_Manny'
    original,_=expand(b,[])
    if original!=b.data:
        print('packet first diff',len(original),len(b.data),next((i for i,(a,c)in enumerate(zip(original,b.data))if a!=c),None))
    assert original==b.data
    new,stats=expand(b,observed[0]['indices'])
    assert 0<stats['movableAdded']<64
    print(stats)
    return b,new,stats
def stage():
    b,new,stats=make()
    folder=V/'Rose'
    src=folder/'Before'/b.p.name;dst=folder/'After'/b.p.name
    for f in [src,dst]:f.parent.mkdir(exist_ok=True,parents=True)
    if not src.exists():shutil.copy2(b.p,src)
    assert sha(src)==b.out['sha256']
    dst.write_bytes(new)
    doc=load(L/'installed.json')
    row=next(x for x in doc['by_asset']if x['key']==b.out['key'])
    row.update(stats,sha256=sha(dst),bytes=len(new),source='R12')
    doc['tag']='Topology11-R12'
    save(folder/'After/installed.json',doc)
    proof=dict(entry=row['key'],file=src.name,before=sha(src),after=sha(dst),priorManifest=sha(L/'installed.json'),
               newManifest=sha(folder/'After/installed.json'),inputs=stats,previous=b.outputs,model=b.m['path'])
    save(folder/'receipt.json',proof)
    print('candidate',proof['after'])
if __name__=='__main__':stage()
