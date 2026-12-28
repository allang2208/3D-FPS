"""Leave the installed edition untouched while checking alternative case dimensions."""
import os,json,shutil
from pathlib import Path
root=Path(os.environ['DN_WORK']);a=root/'Author'
out=root/'Trial/Compact'
(out/'Author').mkdir(exist_ok=True,parents=True);(out/'Game').mkdir(exist_ok=True)
for k in ('Pattern','Overlays/Pattern'):
    (out/k).mkdir(exist_ok=True,parents=True)
    shutil.copy2(root/k/'forms.json',out/k/'forms.json')
for f in ('rig.json','form.npz','motion.json'):shutil.copy2(a/f,out/'Author'/f)
config=json.loads((a/'binding.json').read_bytes())
config.update(bag_xyz=[.06,-.34,.38],carry=.852,yaw=0.,case_scale=.931,strap=.285)
(out/'Author/compact.json').write_text(json.dumps(config,indent=2))
