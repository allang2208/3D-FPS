"""Run with -I -B from a newly materialized folder, without project, source, or archive access."""
from pathlib import Path
import sys,os,json,hashlib,ctypes,time
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
import mesh_layers as mesh,bind_layers as rig,sound_layers as audio
def need(v,m):
    if not v:raise ValueError(m)
def read(p):return json.loads(Path(p).read_bytes())
def put(p,d):
    with Path(p).open('x',encoding='utf-8')as f:json.dump(d,f,sort_keys=True,ensure_ascii=False)
def sha(p):
    with Path(p).open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def file(item):
    p=Path(item['file']);need(sha(p)==item['sha256'],p);return p
def pause_space(level):
    if os.name!='nt':return
    while True:
        info=ctypes.create_string_buffer(64);ctypes.c_ulong.from_buffer(info).value=64
        need(ctypes.windll.kernel32.GlobalMemoryStatusEx(info),'memory')
        if ctypes.c_ulonglong.from_buffer(info,32).value>=level:break
        time.sleep(15)
def geometry(v,write):
    p=file(v)
    pause_space(v['bytes']*2+(1300<<20))
    arrays=mesh.hydrate(p);g=mesh.geometry(arrays)
    need(all(v[k]==y for k,y in g.items()),p)
    if write:
        target=Path('Editable')/p.with_suffix('.meshdescription')
        target.parent.mkdir(exist_ok=True,parents=True)
        with target.open('xb')as stream:result=mesh.rebuild(arrays,stream)
        need(sha(target)==v['source_sha256'],p)
    else:result=mesh.rebuild(arrays)
    need(result==(v['source_sha256'],v['bytes']),p)
    return dict(**g,sha=result[0],bytes=result[1],file=v['file'])
def bindings(n,r,write):
    src=file(r);b=read(src);need(n==b['package']and r['bones']==len(b['bones']),n)
    raw=rig.build(b['bones'])
    need(mesh.h(raw)==r['source_sha256']and len(raw)==r['bytes'],n)
    keys=[t['key']for t in b['bones']]
    need(len(set(keys))==len(keys),n)
    if write:
        q=Path('Editable')/src.with_suffix('.bindpose');q.parent.mkdir(exist_ok=True,parents=True)
        with q.open('xb')as f:f.write(raw)
        need(sha(q)==r['source_sha256'],n)
    return dict(sha=mesh.h(raw),bytes=len(raw),ordering=keys,bones=len(keys),consumers=sorted(r['consumers']))
def main(label,write):
    root=Path.cwd().resolve();seen=set()
    def guard(event,args):
        if event in ('subprocess.Popen','socket.connect','os.system'):raise RuntimeError(event)
        if event!='open'or not isinstance(args[0],(str,bytes)):return
        p=Path(os.fsdecode(args[0])).resolve()
        if p.is_relative_to(root):seen.add(p.relative_to(root).as_posix())
        elif not p.is_relative_to(Path(sys.base_prefix))or (len(args)>1 and str(args[1]).startswith(('w','x','a'))):raise PermissionError(p)
    sys.addaudithook(guard)
    index=read('index.json')
    result={}
    if label=='WaveSource':
        audio.export(root);result=read('result.json')
    else:
        for n,r in index.items():
            if label=='MeshSource':result[n]=[geometry(v,write)for v in r['parts']]
            elif label in ('BindSource','RIGLINK'):result[n]=bindings(n,r,write)
            else:raise ValueError(label)
    need(set(index)==set(result),'coverage')
    put('generated.json',result);put('reads.json',sorted(seen))
if __name__=='__main__':main(sys.argv[1],sys.argv[2]=='export')
