"""Offline clean-room production. Input = local, hashed edition only. Output = new, local build folder."""
import sys,os,json,hashlib,ctypes,struct,runpy,gzip,math,io
if '--' not in sys.argv:
    # Query the installed interpreter's OS architecture once before locking
    # subprocesses down. NumPy's lazy import otherwise invokes Windows ver.
    import platform
    platform.uname()
from pathlib import Path
def need(ok,what):
    if not ok:raise RuntimeError(str(what))
def load(p):return json.loads(p.read_bytes())
def dump(p,v):
    with p.open('x',encoding='utf8') as f:json.dump(v,f,ensure_ascii=False,indent=1)
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def digest(b):return hashlib.sha256(b).hexdigest()
BASE=Path(sys.argv[-1]).resolve(strict=True)
OUT=BASE/'Products'
OUT.mkdir()
seen=set();denied=[]
def guard(event,args):
    if event.startswith('socket.connect') or event in ('os.system','subprocess.Popen'):
        raise RuntimeError('external tool or network blocked')
    if event!='open' or not isinstance(args[0],(bytes,str)):return
    q=os.path.normcase(os.path.abspath(os.fsdecode(args[0])))
    if q.startswith(os.path.normcase(str(BASE))+'\\'):
        seen.add(os.path.relpath(q,BASE).replace('\\','/'));return
    if not q.startswith(('d:\\','f:\\','y:\\','\\\\')):return
    denied.append(q)
    raise RuntimeError('outside clean room: '+q)
sys.addaudithook(guard)
m=load(BASE/'edition.json')
g=m['group']
for n,x in m['sources'].items():
    p=BASE/n
    need(p.is_relative_to(BASE) and p.resolve(strict=True)==p and sha(p)==x['hash'],n)
def icons():
    from PIL import Image
    records={}
    for key,job in m['jobs'].items():
        p=BASE/job['input'];out=OUT/(key+'.png')
        with Image.open(p) as im:
            im.load();rgba=im.convert('RGBA')
            need(im.format=='PNG' and min(im.size)>0 and rgba.getbbox(),key)
            rgba.save(out,format='PNG',compress_level=6)
        with Image.open(out) as test:
            need(test.size==rgba.size and test.convert('RGBA').tobytes()==rgba.tobytes(),key)
            pixels=digest(test.convert('RGBA').tobytes())
        records[key]=dict(size=rgba.size,pixels=pixels)
    need(len(records)==130,g)
    return records
def tracks():
    import numpy as np
    result={}
    for key,job in m['jobs'].items():
        with np.load(BASE/job['input'],allow_pickle=False) as z:
            names=z['bone_names'].tolist();fps=float(z['fps'][0]);N=len(names)
            need(N==len(set(names))==101 and int(fps)==job['fps'],key)
            frames=job['keys']
            a=[z[k]for k in ('pos','rot','scl')]
            need([t.shape for t in a]==[(frames,N,3),(frames,N,4),(frames,N,3)],key)
            need(all(np.isfinite(t).all() for t in a) and float(np.max(abs(np.linalg.norm(a[1],axis=-1)-1)))<.001,key)
            # Generate UE controller bone-major transform channels, including untouched endpoints.
            bones=np.stack([np.concatenate([v[:,i] for v in a],axis=1) for i in range(N)]).astype('<f4')
            raw=OUT/(key+'.tracks.f32');bones.tofile(raw)
            data=np.fromfile(raw,dtype='<f4').reshape(N,frames,10).transpose(1,0,2)
            pos,rot,scl=np.split(data,[3,7],axis=-1)
            need(all(np.array_equal(v,w)for v,w in zip(a,(pos,rot,scl))),key)
            # Re-export the native input consumed by the project import tool.
            dest=OUT/(key+'.npz')
            np.savez_compressed(dest,**{k:dict(pos=pos,rot=rot,scl=scl,bone_names=z['bone_names'],fps=z['fps'])[k] for k in z.files})
            with np.load(dest,allow_pickle=False) as c:
                need(set(z.files)==set(c.files) and all(np.array_equal(z[k],c[k])for k in z.files),key)
            result[key]=dict(names=names,keys=frames,rate=fps,hash=sha(raw),seconds=(frames-1)/fps,target=job['ue_path'])
    return result
def arms():
    import numpy as np
    p=BASE/'RigAuthor'
    # Use the active restart list, never the v1 inputs or any archived animation package.
    entries=m['jobs']
    local={}
    for gun in ('201','PKM'):
        local[gun]={'clips':{k:dict(file=str(BASE/v['input']),sha256=v['source'])for k,v in entries.items()if v['gun']==gun}}
    dump(p/'inputs.json',local)
    sys.argv=[str(p/'author.py'),'201','PKM']
    runpy.run_path(str(p/'author.py'),run_name='__main__')
    new=load(p/'authoring.json');need(set(new)==set(entries),'track coverage')
    results={}
    for k,r in new.items():
        path=Path(r['tracks'])
        need(path.parent==p/'Tracks',k)
        with gzip.open(path,'rb')as f:raw=f.read()
        obj=json.loads(raw)
        need(obj['asset']==k and obj['source_sha256']==entries[k]['source'],k)
        need(obj['keys']==entries[k]['keys'],k)
        results[k]=dict(keys=obj['keys'],bones=len(obj['tracks']),hash=digest(raw))
    return results
if g=='Icons':result=icons()
elif g=='M4':result=tracks()
elif g=='LMG':result=arms()
else:
    sys.path.insert(0,str(BASE))
    from local_blender import produce
    result=produce(BASE,OUT,m)
need(not denied,denied)
dump(OUT/'evidence.json',dict(group=g,inputs=sorted(seen),blocked=denied,results=result))
print('ISOLATED BUILD',g,len(result),flush=True)
