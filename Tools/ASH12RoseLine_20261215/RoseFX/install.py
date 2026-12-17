"""Publish only the three new effect packages from the isolated host."""
import json,sys,shutil,hashlib
from pathlib import Path
root=Path(__file__).resolve().parents[3]
work=root/'Work/ASH12RoseLine_RoseFX_20261216'
host=Path(sys.argv[1]).resolve()
folder='Weapons/ASH12/RoseLineFX_20261216'
dest=root/'Content'/folder
src=host/'Content'/folder
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
out={}
for pack in json.loads((work/'assets.json').read_text())['packs']:
    name=pack.split('/')[-1].split('.')[0]
    if pack!='/Game/'+folder+'/'+name+'.'+name or name not in ('M_RoseLineFilament','M_RoseLinePetal','SM_RoseLinePetal'):
        raise ValueError(pack)
    for asset in src.glob(name+'.*'):
        if asset.suffix not in ('.uasset','.uexp','.ubulk'):continue
        target=dest/asset.name
        out[asset.name]=digest(asset)
        if target.exists() and digest(target)!=out[asset.name]:raise RuntimeError('Existing content differs: '+str(target))
if len([f for f in out if f.endswith('.uasset')])!=3:raise RuntimeError('Incomplete authoring output')
dest.mkdir(exist_ok=True,parents=True)
for name in out:
    if not (dest/name).exists():
        with (src/name).open('rb') as read, (dest/name).open('xb') as write:shutil.copyfileobj(read,write)
(work/'installed.json').write_text(json.dumps(out,indent=2))
print('Installed',list(out),'to',dest)
