"""Package sparse neighbourhoods only, with fail-closed LOD and section identity."""
from guarded import *
from concurrent.futures import ThreadPoolExecutor
import hashlib,zlib
def packet(k,mask=None,output=None):
    v=compact(k,k,'lod',mask);m=v.m;path=mesh_paths[k]
    if not v.no:return dict(key=k,path=path,outputs=0)
    pieces=[]
    def ints(*x):pieces.append(struct.pack('<'+'i'*len(x),*x))
    def string(s):
        b=s.encode('ascii');ints(len(b));pieces.append(b)
    def array(a):
        a=np.ascontiguousarray(a)
        ints(len(a));pieces.append(a.tobytes())
    ints(0x31474641);string(path);ints(m.numverts);array(m.sections)
    w=v.skin;nonzero=w['w']>0
    bones,inv=np.unique(w['i'][nonzero],return_inverse=True)
    ints(len(bones))
    for i in bones:string(str(m.names[i]))
    ints(int(v.weld.max())+1,v.no)
    array(v.p.astype('f4'));array(v.weld);array(v.face)
    skin=np.empty(len(inv),dtype=[('b','i4'),('w','f4')])
    skin['b']=inv;skin['w']=w['w'][nonzero]
    array(skin);array(np.cumsum(nonzero.sum(1)).astype('i4'))
    ix=np.flatnonzero(v.weld<v.no)
    link=np.column_stack((v.weld[ix],m.v['id'][v.ids[ix]])).astype('i4')
    assert len(np.unique(link[:,0]))==v.no
    array(link[np.argsort(link[:,1])])
    channels=[]
    mapper=np.full(len(m.v),-1,'i4');mapper[v.ids]=np.arange(len(v.ids))
    for name,dd in m.morph.items():
        ix=mapper[m.lookup[dd['v']]];ok=ix>=0
        if not ok.any():continue
        a=dd[ok].copy();a['v']=ix[ok]
        channels.append((name,a))
    ints(len(channels))
    for n,a in channels:string(n);array(a)
    data=b''.join(pieces)
    file=(output or D/'packets')/(hashlib.md5(path.encode('ascii')).hexdigest()+'.bin')
    file.write_bytes(data)
    return dict(key=k,path=path,file=file.name,outputs=v.no,vertices=len(v.p),triangles=len(v.face),channels=len(channels),bytes=len(data),sha256=sha(file))
if __name__=='__main__':
    (D/'packets').mkdir(exist_ok=True)
    ks=list(group('main'))if len(sys.argv)<2 else sys.argv[1:]
    # independent readers, no UObject references in worker threads
    with ThreadPoolExecutor(4)as pool:
        rows=list(pool.map(packet,ks))
    save(D/'packets.json',rows)
    print('ready',len(rows),sum(r.get('bytes',0) for r in rows),max(x['outputs']for x in rows))
