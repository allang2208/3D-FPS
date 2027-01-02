"""Recreate per-weapon sound, rig and control layers from isolated authoring data."""
import sys,os,struct,hashlib,json
from pathlib import Path
import numpy as np
from PIL import Image,PngImagePlugin
sys.path.insert(0,str(Path(__file__).resolve().parent))
from curve_product import rebuild
from bind_layers import build
from sound_layers import encode_wave,decode_wave
base=Path.cwd().resolve();seen=set()
def need(v,m):
    if not v:raise ValueError(m)
def digest(buf):return hashlib.sha256(buf).hexdigest()
def read(p):return json.loads(Path(p).read_bytes())
def write(p,x):
    with Path(p).open('x',encoding='utf8')as f:json.dump(x,f,ensure_ascii=False,sort_keys=True)
def load(row):
    p=Path(row['file']);need(p.resolve().is_relative_to(base),p)
    with p.open('rb')as f:need(hashlib.file_digest(f,'sha256').hexdigest()==row['sha256'],p)
    return p
def guard(event,args):
    if event in ('subprocess.Popen','os.system','socket.connect'):raise RuntimeError(event)
    if event!='open'or not isinstance(args[0],(str,bytes)):return
    p=Path(os.fsdecode(args[0])).resolve()
    if p.is_relative_to(base):seen.add(p.relative_to(base).as_posix())
    elif not p.is_relative_to(Path(sys.base_prefix)):raise PermissionError(p)
def audio(row):
    p=load(row);raw=p.read_bytes()
    code=encode_wave(raw,row['shape']);need(digest(code)==row['source_sha256'],p)
    pcm,shape=decode_wave(code)
    need(raw==pcm and shape==row['shape'],p)
    return dict(wave=digest(raw),frames=shape['frames'],rate=shape['rate'],channels=shape['channels'],original_bits=row['import_bits'])
def actor(row):
    p=load(row);bones=read(p)['bones'];raw=build(bones)
    need(digest(raw)==row['source_sha256'] and len(bones)==row['bones'],p)
    names=[t['key']for t in bones]
    need(len(set(s.casefold()for s in names))==len(names),p)
    return dict(sha=digest(raw),names=names,parents=[t['parent']for t in bones])
def track(row,actors):
    p=load(row)
    with np.load(p,allow_pickle=False)as v:a={k:v[k]for k in v.files}
    raw=rebuild(a)
    need(digest(raw)==row['section']and len(raw)==row['bytes'] and a['controls'].tolist()==row['names'],p)
    bones=actors[row['target']]['names']
    indices={s.casefold():j for j,s in enumerate(bones)}
    order=[indices[s.removesuffix('_CONTROL').casefold()]for s in row['names']]
    need(len(set(order))==len(order),p)
    need(len(a['times'])==row['keys'] and len(a['channels'])==len(order)*9,p)
    return dict(target=row['target'],control_to_bone=order,keys=len(a['times']),frames=int(row['frames']),
                source_frame_rate=row['rate'],sha=digest(raw),source=str(p.as_posix()))
def attenuation(row):
    p=load(row);v=read(p)
    raw=bytes.fromhex(v['header'])+struct.pack('<3d',*v['extents_cm'])+bytes.fromhex(v['gap'])+struct.pack('<f',v['falloff_cm'])+bytes.fromhex(v['footer'])
    need(digest(raw)==row['package_sha'],p)
    return dict(sha=digest(raw),extents_cm=v['extents_cm'],falloff_cm=v['falloff_cm'])
def icon(row):
    p=load(row)
    with Image.open(p,formats=['PNG'])as img:
        return dict(width=img.width,height=img.height,rgba=digest(img.convert('RGBA').tobytes()))
def main():
    sys.addaudithook(guard)
    a=read('live.json')
    rigs={n:actor(r)for n,r in a['rigs'].items()}
    motion={n:track(r,rigs)for n,r in a['motion'].items()}
    images={n:icon(r)for n,r in a['icons'].items()}
    sounds={n:audio(r)for n,r in a['audio'].items()}
    refs={n:attenuation(r)for n,r in a['attenuation'].items()}
    groups=read(load(a['assembly']))
    need(groups['group']==a['group'],a['group'])
    write('generated.json',dict(rigs=rigs,motion=motion,icons=images,audio=sounds,attenuation=refs,assembly=a['assembly']['sha256']))
    write('reads.json',sorted(seen))
if __name__=='__main__':main()
