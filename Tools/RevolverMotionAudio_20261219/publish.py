"""Publish only the fresh revolver sound packages from the isolated UE receipt."""
import shutil
from audio import *
stage=batch/'Stage/Content'
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
receipt=json.loads((work/'ue_import.json').read_text(encoding='utf-8'))
if not receipt.get('complete'):raise RuntimeError('UE import did not complete')
items=[]
for package in receipt['saved']:
    if not package.startswith('/Game/Weapons/DanWesson715/BasiliskAudioR3/') or '..' in package:raise RuntimeError(package)
    p=Path(package[6:]+'.uasset')
    for ext in ('.uasset','.uexp','.ubulk'):
        rel=p.with_suffix(ext);source=stage/rel;dest=project/'Content'/rel
        if not source.is_file():
            if ext=='.uasset':raise FileNotFoundError(source)
            continue
        h=digest(source)
        if dest.exists() and digest(dest)!=h:raise FileExistsError(dest)
        items.append((source,dest,rel,h))
for source,dest,rel,h in items:
    if not dest.exists():
        dest.parent.mkdir(parents=True,exist_ok=True)
        temp=dest.with_suffix('.audiopublish_tmp')
        with source.open('rb') as f,temp.open('xb') as o:shutil.copyfileobj(f,o)
        if digest(temp)!=h:raise IOError(temp)
        temp.rename(dest)
    if digest(dest)!=h:raise IOError(dest)
    archive=art/'Content'/rel
    archive.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,archive)
for file in ['ue_import.json']:shutil.copy2(work/file,batch/file)
(batch/'published.json').write_text(json.dumps({rel.as_posix():h for _,_,rel,h in items},indent=2))
print('Saved packages',len(receipt['saved']))
