from pathlib import Path
import json,hashlib,shutil,re
here=Path(__file__).resolve().parent;root=here.parents[2]
art=Path('F:/FPSGAMEData/ArtProduction')
batch=art/here.name/'Game_R3'
stage=batch/'Stage'
review=art/'S12KTacticalReview_20261220'/'Inputs'
meshes=json.loads((review/'render_inputs.json').read_text())
jobs={k:v['path'] for k,v in meshes.items() if k!='body'}
jobs['trim']='/Game/Weapons/QBZ191/TacticalSeat20261219/Materials/M_Q191_Seat'
(batch/'jobs.json').write_text(json.dumps(jobs,indent=2))
(stage/'S12KDirect.uproject').write_text(json.dumps({'FileVersion':3,'EngineAssociation':'5.8','Plugins':[{'Name':s,'Enabled':True} for s in ('PythonScriptPlugin','EditorScriptingUtilities','GeometryScripting')]}))
(stage/'Config/DefaultEngine.ini').write_text('[/Script/EngineSettings.GameMapsSettings]\nEditorStartupMap=/Engine/Maps/Entry\nGameDefaultMap=/Engine/Maps/Entry\n')
queue=[x[6:] for x in jobs.values()];seen=set();seed={}
while queue:
    name=queue.pop()
    if name in seen:continue
    seen.add(name)
    if not re.fullmatch('[a-zA-Z0-9_][a-zA-Z0-9_/-]*',name):continue
    rel=name+'.uasset';src=root/'Content'/rel
    if not src.is_file():continue
    if len(seed)>490:raise RuntimeError('Large dependency set')
    target=stage/'Content'/rel;target.parent.mkdir(exist_ok=True,parents=True)
    if not target.exists():shutil.copy2(src,target)
    if '/Game/'+name in jobs.values() and '/Game/'+name!=jobs['trim'] and hashlib.sha256(src.read_bytes()).hexdigest()!=json.loads((review/'input_hashes.json').read_text())[name]:raise RuntimeError('Attachment changed: '+name)
    seed[rel]=hashlib.sha256(src.read_bytes()).hexdigest()
    if '/Game/'+name in jobs.values():
        dest=batch/'Before/Content'/rel
        dest.parent.mkdir(exist_ok=True,parents=True)
        if not dest.exists():shutil.copy2(src,dest)
    with src.open('rb') as f:queue.extend(x.decode() for x in set(re.findall(rb'/Game/([A-Za-z0-9_/-]+)',f.read(524288))))
(batch/'seed.json').write_text(json.dumps(seed,indent=2))
print('Stage seeded',len(seed))
