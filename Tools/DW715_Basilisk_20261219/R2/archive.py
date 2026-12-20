"""Record the standalone R2 recipe, animation, camera and review outputs."""
from paths715 import *
import shutil,hashlib,json
def stamp(p):
    with p.open('rb') as f:return dict(file=p.relative_to(production.parent).as_posix(),size=p.stat().st_size,sha256=hashlib.file_digest(f,'sha256').hexdigest())
batch.mkdir(exist_ok=True,parents=True)
folder=batch/'Tools'/tool.name/'R2';folder.mkdir(exist_ok=True,parents=True)
for f in (tool/'R2').iterdir():
    if f.suffix in ('.md','.py'):shutil.copy2(f,folder/f.name)
shutil.copy2(job/'Film'/'framing.json',batch/'framing.json')
shutil.copy2(tool/'R2'/'README.md',assets/'README.md')
(assets/'Calibration').mkdir(exist_ok=True)
for n in ['target.npz','Contact.npz']:shutil.copy2(job/n,assets/'Calibration'/n)
info=dict(version='R2',prior=stamp(previous/'R1.json'),source_root='Tools/'+tool.name+'/R2',game='offline projection, no UE changes, no PIE',nas='pending',camera=json.loads((assets/'Timeline.json').read_text())['game_camera'],media=[stamp(p) for root in (assets,review,batch) for p in sorted(root.rglob('*')) if p.is_file() and p.name!='R2.json'])
for root in (batch,assets):(root/'R2.json').write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding='utf8')
print('Recipe',batch,'entries',len(info['media']))
