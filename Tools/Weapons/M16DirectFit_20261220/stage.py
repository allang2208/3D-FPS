from pathlib import Path
import json,hashlib,shutil,re
here=Path(__file__).resolve().parent;root=here.parents[2]
art=Path('F:/FPSGAMEData/ArtProduction')
batch=art/here.name/'Game_R3'
stage=batch/'Stage'
plan=json.loads((art/'ResonancePose_20261220/Game_R2/plan.json').read_text())['catalog']
review=root/'Work/M16TacticalReview_20261220'
meshes=json.loads((review/'render_inputs.json').read_text())
jobs={k:v['path'] for k,v in meshes.items() if not k.startswith(('Spin','Orb','Ring'))}
jobs.update({f'SK{k}':plan[f'm16a2_{k}']['mesh'] for k in range(3)})
jobs['trim']='/Game/Weapons/QBZ191/TacticalSeat20261219/Materials/M_Q191_Seat'
(batch/'jobs.json').write_text(json.dumps(jobs,indent=2))
(stage/'M16Direct.uproject').write_text(json.dumps({'FileVersion':3,'EngineAssociation':'5.8','Plugins':[{'Name':s,'Enabled':True} for s in ('PythonScriptPlugin','EditorScriptingUtilities','GeometryScripting')]}))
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
    seed[rel]=hashlib.sha256(src.read_bytes()).hexdigest()
    if '/Game/'+name in jobs.values():
        dest=batch/'Before/Content'/rel
        dest.parent.mkdir(exist_ok=True,parents=True)
        if not dest.exists():shutil.copy2(src,dest)
    with src.open('rb') as f:queue.extend(x.decode() for x in set(re.findall(rb'/Game/([A-Za-z0-9_/-]+)',f.read(524288))))
(batch/'seed.json').write_text(json.dumps(seed,indent=2))
print('Stage seeded',len(seed))
