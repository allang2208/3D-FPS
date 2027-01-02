"""Offline image data roundtrip. No renders."""
from PIL import Image
from pathlib import Path
import os,hashlib,json,sys
Image.init()
root=Path.cwd()
def guard(event,args):
    if event in ('socket.connect','os.system','subprocess.Popen'):raise PermissionError(event)
    if event=='open'and isinstance(args[0],(str,bytes)):
        p=Path(os.fsdecode(args[0])).resolve()
        if not p.is_relative_to(root)and not p.is_relative_to(Path(sys.base_prefix)):raise PermissionError(p)
sys.addaudithook(guard)
def require(ok,path):
    if not ok:raise ValueError(path)
digest=lambda b:hashlib.sha256(b).hexdigest()
job=json.loads(Path('icons.json').read_bytes());refs={}
for n,h in job['sources'].items():
    require(digest(Path(n).read_bytes())==h,n)
    if not n.endswith('.png'):continue
    target=Path('Layers')/Path(n).relative_to('FData/Content/ColdSteelData/AttachmentIcons20260913')
    target.parent.mkdir(exist_ok=True,parents=True)
    with Image.open(n)as f:v=f.convert('RGBA')
    v.save(target,compress_level=4)
    with Image.open(target)as check:require(check.tobytes()==v.tobytes(),n)
    refs[n]=dict(pixels=digest(v.tobytes()),size=v.size,variants=[t for t,q in job['slots'].items() if n in q])
    require(refs[n]['variants'],n)
with Path('pixels.json').open('x',encoding='utf-8')as f:json.dump(refs,f,sort_keys=True,ensure_ascii=False)
