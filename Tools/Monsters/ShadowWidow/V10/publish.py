"""Install only the new skin, skeleton, physics and matching actions. Preserve prior bytes."""
from pathlib import Path
import shutil,os,hashlib,json
host=Path(os.environ['SW_HOST'])
proj=Path(__file__).resolve().parents[4]
prior=Path(os.environ['SW_PRIOR_HOST'])
rel=Path('Content/Monsters/MineZombies/ShadowWidow')
def digest(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
if not (proj/'FPSGAME.uproject').is_file():raise RuntimeError('Unknown production root')
imported=json.loads((host/'Imported.json').read_text())
if imported['mesh']!='/Game/Monsters/MineZombies/ShadowWidow/Meshes/SK_ShadowWidow.SK_ShadowWidow':raise RuntimeError('Wrong import scope')
published=json.loads((prior/'Published.json').read_text())
targets=[Path(q['file']) for q in published['packages'] if Path(q['file']).parent in [rel/'Meshes',rel/'Animations']]
plan=[]
for key in targets:
 v9=prior/'Host'/key
 before=digest(v9)
 if digest(proj/key)!=before:raise RuntimeError(f'Protect parallel asset: {key}')
 h=digest(host/'Host'/key)
 plan.append(dict(file=key.as_posix(),old=before,new=h))
for row in plan:
 k=Path(row['file']);bak=host/'Before'/k
 bak.parent.mkdir(exist_ok=True,parents=True)
 if not bak.exists():shutil.copy2(proj/k,bak)
 if digest(bak)!=row['old']:raise RuntimeError(str(bak))
(host/'Plan.json').write_text(json.dumps(plan,indent=2))
for row in plan:
 k=Path(row['file'])
 if digest(proj/k)!=row['old']:raise RuntimeError(f'Changed: {k}')
 new=host/'Staging'/k
 new.parent.mkdir(exist_ok=True,parents=True)
 shutil.copy2(host/'Host'/k,new)
 # Host and Content junction both resolve on the project F volume.
 os.replace(new,(proj/k).resolve())
(host/'Published.json').write_text(json.dumps(dict(files=plan,receipt=imported),indent=2))
print('Published',len(plan),'matched packages; untouched materials and textures.')
