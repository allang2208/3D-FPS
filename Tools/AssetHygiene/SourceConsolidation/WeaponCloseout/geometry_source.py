"""Extract native MeshDescription source arrays, preserving all serialized LOD payloads in storage order."""
from package_info import *
import mesh_layers as mesh
from blocks import blocks,decode
from streaming import room
import traceback
def read_one(buf,f,folder,pkg,g,hdr,i):
    label=token(pkg)+'_'+str(i)
    target=folder/g/(label+'.npz')
    big=f['raw']>>20
    room(1380+2*big)
    if target.exists():
        x=mesh.hydrate(target);previous=mesh.rebuild(x)
        del x
        require(previous[1]==f['raw'],target)
    v=bytearray(f['raw']);p=0
    for a in decode(buf,f):
        v[p:p+len(a)]=a;p+=len(a)
    require(p==len(v),pkg)
    arr,extras=mesh.parse(v);digest=mesh.h(v)
    require(mesh.rebuild(arr)==(digest,len(v)),pkg)
    info=mesh.geometry(arr)
    if target.exists():require(previous[0]==digest,pkg)
    else:mesh.pack(target,arr)
    return dict(sha256=sha(target),file=target.relative_to(folder).as_posix(),source_sha256=digest,bytes=len(v),
       offset=f['offset'],size=f['packed'],index=i,**info,**extras)
def acquire(folder):
    meta=load(rec('CORE')/'ControlRig/registry.json')
    out={};fail={}
    for g in CYCLE:
        for n,d in meta[g].items():
            if d['kind'] not in ('SkeletalMesh','StaticMesh'):continue
            try:
                buf=disk(n).read_bytes();require(digest(buf)==d['package_sha256'],n)
                items=[read_one(buf,v,folder,n,g,d,i)for i,v in enumerate(blocks(buf))]
                require(len(items)>0,n)
                out[n]=dict(kind=d['kind'],group=g,package_sha=d['package_sha256'],parts=items,
                    registry={k:v for k,v in d['tags'].items()if k in ['Bones','Skeleton','Triangles','Vertices','LODs','MaxBoneInfluences','UVChannels','MorphTargets']})
                del buf
            except Exception as e:
                fail[n]=str(e)[:280]
                if len(fail)<=4:traceback.print_exc()
        print(now(),g,len(out),len(fail),flush=True)
    if fail:
        print(collections.Counter(t[:42]for t in fail.values()).most_common(8))
        raise RuntimeError(len(fail))
    require(len(out)==704 and sum(len(v['parts'])for v in out.values())==750,'mesh scope')
    dump(folder/'index.json',out)
if __name__=='__main__':acquire(WORK/'MeshSource/Stage')
