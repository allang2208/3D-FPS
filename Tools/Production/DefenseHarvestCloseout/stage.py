"""Stage exact content packages, following project references without loading the live editor."""
from pathlib import Path
from collections import deque
import sys,re,json,hashlib,shutil
src,root,table=map(Path,sys.argv[1:4])
stage=root/'Host/Content'
assert stage.is_dir() and stage.resolve()!=src.resolve() and (stage.parent/'Closeout.uproject').exists()
items={r['path'].split('.')[0]:r['code'] for r in json.loads(table.read_text(encoding='utf-8-sig'))}
h='WorldGeneration/TemperateHills/'
for group in [h+'HighVillageDefense',h+'HotOil',h+'VillageDefenses',h+'VillageWallRoots','Items/EngineeringMaterials','Items/StoneMaterial20261219']:
    for m in sorted((src/group).rglob('SM_*.uasset')):
        name='/Game/'+m.relative_to(src).with_suffix('').as_posix()
        items[name]=m.parent.name
for key,name in [('ShopLighting/SM_VillageLightCone','LightFX'),('WhiteCliffs/Meshes/Fractures/SM_QuarryChip04','StoneFX')]:
    items['/Game/'+h+key]=name
q=deque(list(items)+['/Game/'+h+'HighVillageDefense/Searchlight12/M_SL12_Beam','/Game/Items/ProductionTools/StoneBreakDust/M_StonePowder'])
done={};total=0;missing=[]
while q:
    key=q.popleft()
    if key in done or key in missing: continue
    assert key.startswith('/Game/') and '..' not in key
    rel=key[6:]+'.uasset'
    source=src/rel
    if not source.is_file():
        missing.append(key)
        if key in items: raise RuntimeError(key)
        continue
    target=stage/rel
    target.parent.mkdir(parents=True,exist_ok=True)
    assert target.resolve().is_relative_to(stage.resolve())
    data=source.read_bytes()
    total+=len(data)
    if total>5*1024**3:raise RuntimeError('Unexpected dependency fanout')
    digest=hashlib.sha256(data).hexdigest()
    done[key]=dict(sha256=digest,bytes=len(data))
    if not target.exists():shutil.copy2(source,target)
    if hashlib.sha256(target.read_bytes()).hexdigest()!=digest: raise ValueError(key)
    for dep in set(re.findall(rb'/Game/[a-zA-Z0-9_/]+',data)):
        name=dep.decode()
        if name.endswith('/') or name in done:continue
        if name.split('/')[-1].startswith(('BP_','SK_','L_','NS_','SC_','PS_')) and name not in items:continue
        q.append(name)
(root/'manifest.json').write_text(json.dumps(dict(items=items,files=done,bytes=total,missing=missing),indent=2),encoding='utf8')
print(len(items),'static meshes',len(done),'packages',total,'bytes. Unresolved string references',len(missing), missing[:5])
