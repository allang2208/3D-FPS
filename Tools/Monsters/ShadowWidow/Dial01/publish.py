"""Add exactly the two unlit materials and the derivative cast. Keep V11 as the rollback."""
import os, json,hashlib
from pathlib import Path
h=Path(os.environ['SW_HOST']);p=Path(__file__).resolve().parents[4]
if not (p/'FPSGAME.uproject').is_file():raise ValueError(p)
receipt=json.loads((h/'Saved.json').read_text())
sub=Path('Content/Monsters/MineZombies/ShadowWidow')
paths=[sub/'Animations/A_SW_Dial01.uasset',sub/'Dial/M_SW_SundialGold.uasset',sub/'Dial/M_SW_SundialInk.uasset']
plan=[]
for k in paths:
 path=h/'Host'/k;dest=p/k
 payload=path.read_bytes()
 if dest.exists() and dest.read_bytes()!=payload:raise RuntimeError('Existing different package: '+str(dest))
 plan.append(dict(path=k.as_posix(),sha256=hashlib.sha256(payload).hexdigest(),bytes=len(payload)))
for k in paths:
 dest=p/k;dest.parent.mkdir(exist_ok=True,parents=True)
 if not dest.exists():
  with dest.open('xb') as f:f.write((h/'Host'/k).read_bytes())
(h/'Published.json').write_text(json.dumps(dict(files=plan,source=receipt),indent=2))
print([i['path'] for i in plan])
