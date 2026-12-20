"""Install only the new S12K motion packages. Preserve unrelated live edits and prior assets."""
from pathlib import Path
import hashlib,os,json,shutil
T=Path(__file__).resolve().parent;P=T.parents[1];U=P/'Work'/T.name
ART=Path(os.environ.get('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'))
B=ART/T.name/'R2'
stage=B/'Resampled/Native/Content'
dst=P/'Content'
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def dump(p,content):p.write_text(json.dumps(content,ensure_ascii=False,indent=1),'utf8')
catalog=json.loads((U/'catalog.json').read_text('utf8'))
saved=json.loads((U/'final_saved.json').read_text('utf8'))
todo={}
for group,b in catalog.items():
    for c in b['clips']:
        key=c['path']
        if not key.startswith('/Game/Weapons/Saiga12K/AKM_R2/'+group+'/A_S12K_') or '..' in key:raise RuntimeError(key)
        rec=saved[key]
        if rec['source']!=c['sha256'] or rec['keys']!=c['keys']:raise RuntimeError(key)
        rel=Path(key[6:]+'.uasset')
        x=stage/rel;target=dst/rel
        digest=sha(x)
        if target.exists() and sha(target)!=digest:raise RuntimeError('Existing package '+key)
        todo[key]=dict(size=x.stat().st_size,hash=digest)
if len(todo)!=192:raise ValueError('Incomplete authoring batch')
for key in todo:
    rel=Path(key[6:]+'.uasset');target=dst/rel
    target.parent.mkdir(exist_ok=True,parents=True)
    if not target.exists():
        with (stage/rel).open('rb') as src,target.open('xb') as f:shutil.copyfileobj(src,f)
    if sha(target)!=todo[key]['hash']:raise RuntimeError('Incomplete copy '+key)
dump(U/'published.json',todo)
print('S12K published',len(todo))
