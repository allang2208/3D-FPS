"""Isolate the existing weapon and only its project dependencies. Assets in the live Content root are read-only here."""
from pathlib import Path
import sys,re,json,hashlib,shutil
src,tmp=map(lambda s:Path(s).resolve(),sys.argv[1:3])
root=Path(__file__).resolve().parents[3]
batch=src.parent
project=batch/'Stage';content=project/'Content'
part=Path('Weapons/A762')
actors=[part/'Integrated20260920/SK_A762_Manny.uasset',part/'V2_20261209/EMRail/SK_A762_EMRail_Manny.uasset']
grips=['angled','canted','vertical','tactical_vertical','prism']
assets=actors+[part/'Accessories05/Meshes'/('SM_A762_'+key+'.uasset') for key in grips]
lights=[Path('Weapons/TacticalDevices20260913/DualFit20261008/A762')/('SM_flashlight_'+str(i)+'.uasset') for i in (1,2)]
assets+=lights
trim=Path('Weapons/QBZ191/TacticalSeat20261219/Materials/M_Q191_Seat.uasset')
(content/part).mkdir(exist_ok=True,parents=True)
(project/'Config').mkdir(exist_ok=True)
(project/'A762SeatArt.uproject').write_text(json.dumps({'FileVersion':3,'EngineAssociation':'5.8','Plugins':[{'Name':s,'Enabled':True} for s in ('PythonScriptPlugin','EditorScriptingUtilities','GeometryScripting')]}))
(project/'Config'/'DefaultEngine.ini').write_text('[/Script/EngineSettings.GameMapsSettings]\nEditorStartupMap=/Engine/Maps/Entry\nGameDefaultMap=/Engine/Maps/Entry\n')
before=batch/'Before';before.mkdir(parents=True,exist_ok=True)
for f in assets:
    if not (before/f.name).exists():shutil.copy2(root/'Content'/f,before/f.name)
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
(batch/'targets.json').write_text(json.dumps([f.as_posix() for f in assets],indent=2))
# A second pass can supply the lights after the body and grip packages were saved.
later=(batch/'seed.json').exists()
receipt=json.loads((batch/'seed.json').read_text()) if later else {}
queue=[*lights,trim] if later else [*assets,trim];seen=set()
while queue:
    rel=queue.pop()
    if rel in seen:continue
    seen.add(rel)
    source=root/'Content'/rel
    if not source.is_file():continue
    if len(seen)>700:raise RuntimeError('Unexpected non-weapon graph')
    target=content/rel;target.parent.mkdir(exist_ok=True,parents=True)
    if not target.exists():shutil.copy2(source,target)
    if sha(source)!=sha(target):raise RuntimeError('Input changed, use clean stage')
    receipt[rel.as_posix()]=sha(source)
    with target.open('rb') as handle:data=handle.read(524288)
    for m in set(re.findall(rb'/Game/([a-zA-Z0-9_/-]+)',data)):
        if m.startswith(b'/') or b'..' in m:continue
        path=Path(m.decode()+'.uasset')
        if path not in seen:queue.append(path)
(batch/'seed.json').write_text(json.dumps(receipt,indent=2))
print('Isolated input asset graph',len(receipt),'files',flush=True)
