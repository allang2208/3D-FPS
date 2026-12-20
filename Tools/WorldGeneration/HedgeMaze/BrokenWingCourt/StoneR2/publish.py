"""Publish the T7 stones only. Run from the project root. Revert only the two mesh paths with --rollback."""
import json,sys,hashlib,shutil
from pathlib import Path
project=Path.cwd()
batch=Path(sys.argv[1])
stage=batch/'Stone'
catalog=project/'Content/ColdSteelData/hedgemaze_catalog.json'
r1='/Game/Dungeons/HedgeMaze/BrokenWingCourtR1/'
r2='/Game/Dungeons/HedgeMaze/BrokenWingCourtR2/'
reverse='--rollback' in sys.argv[2:]
names={'raven7_plinth':'SM_BW_Plinth','raven7_scree':'SM_BW_Scree'}
start,end=(r2,r1) if reverse else (r1,r2)
if not reverse:
    saved=json.loads((stage/'saved.json').read_text())
    directory=Path('Content')/r2.removeprefix('/Game/')
    receipt={}
    for name in list(saved['meshes'])+saved['materials']:
        part=directory/(name+'.uasset')
        payload=stage/part
        receipt[name]=hashlib.sha256(payload.read_bytes()).hexdigest()
        if part.exists() and hashlib.sha256(part.read_bytes()).hexdigest()!=receipt[name]:
            raise RuntimeError(f'{part} is from another publication')
    directory.mkdir(exist_ok=True,parents=True)
    for name in receipt:
        part=directory/(name+'.uasset')
        if not part.exists():shutil.copy2(stage/part,part)
    (batch/'packages.json').write_text(json.dumps(receipt,indent=2))
# Read after staging so that unrelated catalog edits also survive.
original=catalog.read_bytes()
updated=original
active=json.loads(original.decode('utf-8-sig'))['meshes']
for key,name in names.items():
    if active[key]==end+name:continue
    if active[key]!=start+name:raise RuntimeError('Unrelated path change at '+key)
    old=('"'+key+'": "'+start+name+'"').encode()
    new=('"'+key+'": "'+end+name+'"').encode()
    if updated.count(old)!=1:raise RuntimeError('Catalog entry changed outside this batch: '+key)
    updated=updated.replace(old,new)
if original!=updated:
    before=batch/'Before'/('rollback-input.json' if reverse else 'before-publish.json')
    if not before.exists():before.write_bytes(original)
    if catalog.read_bytes()!=original:raise RuntimeError('Concurrent edit. Retry with current catalog.')
    catalog.write_bytes(updated)
(batch/('rollback.json' if reverse else 'published.json')).write_text(json.dumps(dict(meshes={k:end+n for k,n in names.items()},stage='Stone',runtime_tested=False),indent=2))
print('T7 stone paths:',end)
