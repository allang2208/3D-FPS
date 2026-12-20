"""Install only the new M16 motion packages. Preserve unrelated live edits and prior assets."""
from pathlib import Path
import hashlib,os,json,shutil
T=Path(__file__).resolve().parent;P=T.parents[2];U=P/'Work'/T.parent.name/T.name
ART=Path(os.environ.get('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'))
B=ART/T.parent.name/'Game_R1'
stage=B/'Native/Content'
dst=P/'Content'
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def dump(p,content):p.write_text(json.dumps(content,ensure_ascii=False,indent=1),'utf8')
catalog=json.loads((U/'catalog.json').read_text('utf8'))
saved=json.loads((U/'native_saved.json').read_text('utf8'))
todo={}
for group,b in catalog.items():
    for c in b['clips']:
        key=c['path']
        if not key.startswith('/Game/Weapons/M16A2/MW19_R1/'+group+'/A_M16_') or '..' in key:raise RuntimeError(key)
        rec=saved[key]
        if rec['source']!=c['sha256'] or rec['keys']!=c['keys']:raise RuntimeError(key)
        rel=Path(key[6:]+'.uasset')
        x=stage/rel;target=dst/rel
        digest=sha(x)
        if target.exists() and sha(target)!=digest:raise RuntimeError('Existing package '+key)
        todo[key]=dict(size=x.stat().st_size,hash=digest)
if len(todo)!=636:raise ValueError('Incomplete authoring batch')
for key in todo:
    rel=Path(key[6:]+'.uasset');target=dst/rel
    target.parent.mkdir(exist_ok=True,parents=True)
    if not target.exists():
        with (stage/rel).open('rb') as src,target.open('xb') as f:shutil.copyfileobj(src,f)
    if sha(target)!=todo[key]['hash']:raise RuntimeError('Incomplete copy '+key)
dump(U/'published.json',todo)
p=dst/'ColdSteelData/gunsmith.json'
raw=p.read_bytes()
s=raw.decode('utf8')
a=s.index('"id": "ue_m16a2"');end=s.index('"options"',a)
frag=s[a:end]
if '"burst_delay": 0.18,' in frag:
    if '"burst_count": 3,' not in frag or '"fire_interval": 0.08,' not in frag or '组间隔 180 ms' not in frag:raise RuntimeError('Re-read edited rifle row')
    edited=frag.replace('"burst_delay": 0.18,','"burst_delay": 0.16,').replace('组间隔 180 ms','组间隔 160 ms')
    new=(s[:a]+edited+s[end:]).encode('utf8')
    for folder,buf in [('Before',raw),('After',new)]:
        backup=U/folder/p.relative_to(P)
        backup.parent.mkdir(exist_ok=True,parents=True)
        if not backup.exists():backup.write_bytes(buf)
    if raw!=p.read_bytes():raise RuntimeError('Concurrent catalog update')
    p.write_bytes(new)
elif '"burst_delay": 0.16,' not in frag:raise RuntimeError('Unexpected interval')
print('PUBLISHED M16',len(todo),sum(v['size'] for v in todo.values()),'bytes; 80ms x 2 / 160ms recovery')
