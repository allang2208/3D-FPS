"""Publish the registered artwork to loose UI RGBA and bounded brush mips under a fresh root.
No archive, historical path, current Content PNG, game launcher or workstation source is available to this process.
"""
from pathlib import Path
from PIL import Image
import sys,os,hashlib,json
root=Path(__file__).resolve().parent
def need(v,x):
    if not v:raise ValueError(x)
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def guard(event,args):
    if event in ('socket.connect','subprocess.Popen','os.system'):raise RuntimeError(event)
    if event=='open' and isinstance(args[0],(str,bytes)):
        path=Path(os.path.abspath(os.fsdecode(args[0])))
        if path.drive.lower() in ('d:','f:','y:') or path.drive.startswith(chr(92)*2):
            need(path.is_relative_to(root) and path.resolve()==path,path)
sys.addaudithook(guard)
cfg=json.loads((root/'tasks.json').read_bytes())
results={}
for k,v in cfg.items():
    src=root/v['input'];dest=root/'Products'/k
    need(sha(src)==v['digest'] and not dest.exists() and dest.resolve()==dest,k)
    with Image.open(src) as f:
        need(f.format=='PNG' and f.size==tuple(v['size']),k)
        rgba=f.convert('RGBA')
    dest.parent.mkdir(exist_ok=True,parents=True)
    rgba.save(dest,compress_level=2,format='PNG')
    mip=rgba.copy();mip.thumbnail((112,112),Image.Resampling.LANCZOS)
    brush=root/'Brush'/k;brush.parent.mkdir(exist_ok=True,parents=True)
    mip.save(brush,compress_level=3)
    with Image.open(dest)as out:
        alpha=out.getchannel('A').getbbox()
        need(alpha and out.convert('RGBA').tobytes()==rgba.tobytes(),k)
        results[k]=dict(master=v['digest'],pixels=hashlib.sha256(out.convert('RGBA').tobytes()).hexdigest(),coverage=alpha,out=sha(dest),brush=sha(brush),brushSize=mip.size)
(root/'Result.json').write_text(json.dumps(results,indent=1),encoding='utf8')
print('Regenerated',len(results),'catalog PNGs with RGBA brush chain')
