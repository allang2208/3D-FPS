"""Recompose the actual imported source data and cue references without an editor or content path."""
from pathlib import Path
from PIL import Image,PngImagePlugin
import sys,json,hashlib,os,wave,io
import numpy as np
def require(ok,v):
    if not ok:raise ValueError(v)
def digest(b):return hashlib.sha256(b).hexdigest()
def read(p):return json.loads(Path(p).read_bytes())
def filename(r):
    p=Path(r['file']);require(digest(p.read_bytes())==r['sha256'],p);return p
def icon(source):
    p=filename(source['art'])
    with Image.open(p,formats=['PNG'])as f:
        im=f.convert('RGBA');require(im.size==(1254,1254),im.size)
        bgra=np.frombuffer(im.tobytes('raw','BGRA'),'u1').reshape(1254,1254,4)
    # This specific UE Delta asset resets its two independent strips every 53 and 55 rows.
    raw=np.empty_like(bgra)
    for start,end,period in source['delta_strips']:
        for row in range(0,len(bgra),period):
            a=bgra[row:row+period,start:end];q=raw[row:row+period,start:end]
            q[0]=a[0];q[1:]=np.diff(a,axis=0)
            require(np.array_equal(np.cumsum(q,axis=0,dtype=np.uint8),a),row)
    require(digest(raw)==source['texture'],p)
    return dict(art=digest(p.read_bytes()),pixels=digest(bgra),delta=digest(raw),active=source['active'])
def cues(source):
    waves={};tokens={}
    for package,x in source['waves'].items():
        p=filename(x);raw=p.read_bytes()
        with wave.open(io.BytesIO(raw),'rb')as f:
            require(f.getsampwidth()==2 and f.getframerate()==44100,package)
            audio=f.readframes(f.getnframes());channels=f.getnchannels()
            require(len(audio)==f.getnframes()*channels*2,package)
            waves[package]=dict(pcm=digest(audio),rate=f.getframerate(),channels=channels,frames=f.getnframes())
        built=bytes.fromhex(x['prefix'])+raw+bytes.fromhex(x['suffix'])
        require(digest(built)==x['package_sha'],p)
        tokens[package]=0
    buf=bytearray()
    for k in source['graph']:
        if 'node'in k:
            name=k['node'];tokens[name]+=1
            buf.extend(name.encode('ascii'))
        else:buf.extend(bytes.fromhex(k['bytes']))
    require(digest(buf)==source['package_sha']and all(n>0 for n in tokens.values())and len(waves)==4,source['asset'])
    return dict(graph=digest(buf),references=tokens,waves=waves)
def run():
    root=Path.cwd().resolve();opened=set()
    def guard(k,args):
        if k in ('subprocess.Popen','os.system','socket.connect'):raise RuntimeError(k)
        if k!='open'or not isinstance(args[0],(str,bytes)):return
        p=Path(os.fsdecode(args[0])).resolve()
        if p.is_relative_to(root):opened.add(p.relative_to(root).as_posix())
        elif not p.is_relative_to(Path(sys.base_prefix)):raise PermissionError(p)
    sys.addaudithook(guard)
    t=read('source.json')
    report=icon(t)if t['id']=='SW04ICON'else cues(t)
    with Path('rebuilt.json').open('x')as f:json.dump(dict(**report,opened=sorted(opened)),f,sort_keys=True)
if __name__=='__main__':run()
