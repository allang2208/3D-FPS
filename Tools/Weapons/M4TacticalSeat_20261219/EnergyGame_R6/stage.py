"""Isolate the existing weapon and only its project dependencies. Assets in the live Content root are read-only here."""
from pathlib import Path
import sys,re,json,hashlib,shutil
src,tmp=map(lambda s:Path(s).resolve(),sys.argv[1:3])
root=Path(__file__).resolve().parents[4]
batch=src.parents[1]/'Game_R6'
project=batch/'Stage';content=project/'Content'
part=Path('Weapons/M4/EnergyAccelerator_20261213')
asset=part/'SK_M4_EnergyAccelerator_HK416.uasset'
policy=part/'DA_M4Energy_LODSettings.uasset'
(content/part).mkdir(exist_ok=True,parents=True)
(project/'Config').mkdir(exist_ok=True)
(project/'EnergyArt.uproject').write_text(json.dumps({'FileVersion':3,'EngineAssociation':'5.8','Plugins':[{'Name':s,'Enabled':True} for s in ('PythonScriptPlugin','EditorScriptingUtilities','GeometryScripting')]}))
(project/'Config'/'DefaultEngine.ini').write_text('[/Script/EngineSettings.GameMapsSettings]\nEditorStartupMap=/Engine/Maps/Entry\nGameDefaultMap=/Engine/Maps/Entry\n')
before=batch/'Before';before.mkdir(parents=True,exist_ok=True)
for f in [asset,policy]:
    if not (before/f.name).exists():shutil.copy2(root/'Content'/f,before/f.name)
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
queue=[asset,policy];seen=set();receipt={}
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
shutil.copy2(root/'Source/FPSGAME/Weapons/TacticalDeviceComponent.cpp',batch/'TacticalDeviceComponent.cpp')
shutil.copy2(tmp/'editor.log',batch/'editor.log')
print('Isolated input asset graph',len(receipt),'files',flush=True)
