"""New package paths only. No V1 package is touched."""
import os,json,hashlib
from pathlib import Path
p=Path(__file__).resolve().parents[4]
h=Path(os.environ['SW_HOST'])
if not (p/'FPSGAME.uproject').is_file():raise RuntimeError('Unexpected workspace')
saved=json.loads((h/'Saved.json').read_text())
sub=Path('Content/Monsters/MineZombies/ShadowWidow/Dial')
plan=[]
for tag,key in [('mask','T_SW_Optics02'),('gold','M_SW_Filament02'),('ink','M_SW_Penumbra02')]:
 if saved[tag]!='/Game/Monsters/MineZombies/ShadowWidow/Dial/'+key+'.'+key:raise ValueError(tag)
 rel=sub/(key+'.uasset');target=p/rel
 old=h/'Host'/rel;data=old.read_bytes()
 if target.exists() and target.read_bytes()!=data:raise RuntimeError(str(target))
 plan.append(dict(path=rel.as_posix(),sha256=hashlib.sha256(data).hexdigest(),bytes=len(data)))
for q in plan:
 dest=p/q['path']
 if not dest.exists():
  with dest.open('xb') as f:f.write((h/'Host'/q['path']).read_bytes())
(h/'Published.json').write_text(json.dumps(plan,indent=2))
print('Published',len(plan),'additive packages')
