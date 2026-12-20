"""Isolate the existing weapon and only its project dependencies. Assets in the live Content root are read-only here."""
from pathlib import Path
import sys,re,json,hashlib,shutil
src,tmp=map(lambda s:Path(s).resolve(),sys.argv[1:3])
root=Path(__file__).resolve().parents[3]
batch=src.parent
project=batch/'Stage';content=project/'Content'
part=Path('Weapons/QBZ191/TacticalSeat20261219')
assets=[part/'Materials/M_Q191_Seat.uasset']
from common import donors
assets.extend(Path('Weapons/TacticalDevices20260913')/(v+'.uasset') for v in donors.values())
assets.extend(Path('Weapons/ASH12/UniversalAttachments20260919/Meshes')/('SM_ASH12_'+k+'.uasset') for k in ['angled','vertical','canted','prism'])
assets.append(Path('Weapons/TacticalVerticalForegrip20260919/ASH12/SM_TacticalVerticalForegrip.uasset'))
(content/part).mkdir(exist_ok=True,parents=True)
(project/'Config').mkdir(exist_ok=True)
(project/'ASH12Fit.uproject').write_text(json.dumps({'FileVersion':3,'EngineAssociation':'5.8','Plugins':[{'Name':s,'Enabled':True} for s in ('PythonScriptPlugin','EditorScriptingUtilities','GeometryScripting')]}))
(project/'Config'/'DefaultEngine.ini').write_text('[/Script/EngineSettings.GameMapsSettings]\nEditorStartupMap=/Engine/Maps/Entry\nGameDefaultMap=/Engine/Maps/Entry\n')
before=batch/'Before';before.mkdir(parents=True,exist_ok=True)
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
queue=list(assets);seen=set();receipt={}
while queue:
    rel=queue.pop()
    if rel in seen:continue
    seen.add(rel)
    source=root/'Content'/rel
    if not source.is_file():continue
    if len(seen)>700:raise RuntimeError('Unexpected non-weapon graph')
    target=content/rel;target.parent.mkdir(exist_ok=True,parents=True)
    if not target.exists():shutil.copy2(source,target)
    receipt[rel.as_posix()]=sha(source)
    with target.open('rb') as handle:data=handle.read(524288)
    for m in set(re.findall(rb'/Game/([a-zA-Z0-9_/-]+)',data)):
        if m.startswith(b'/') or b'..' in m:continue
        path=Path(m.decode()+'.uasset')
        if path not in seen:queue.append(path)
(batch/'seed.json').write_text(json.dumps(receipt,indent=2))
print('Isolated input asset graph',len(receipt),'files',flush=True)
