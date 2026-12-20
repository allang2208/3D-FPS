"""Copy only T7 assets listed in the corresponding authoring receipt."""
from pathlib import Path
import sys,shutil,json,hashlib
batch=Path(sys.argv[1]);stage=batch/sys.argv[2]
destination=Path('Content/Dungeons/HedgeMaze/BrokenWingCourtR1')
destination.mkdir(parents=True,exist_ok=True)
prev={}
receipt=batch/'published.json'
if receipt.exists():prev=json.loads(receipt.read_text())['files']
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
names=['SM_BW_'+k for k in json.loads((stage/'saved.json').read_text())]+['T_BW_D','T_BW_N','T_BW_ORM','M_BW_Bronze','M_BW_Amber','M_BW_Break']
files={}
for key in names:
 target=destination/(key+'.uasset')
 if target.exists() and sha(target)!=prev.get(key):raise ValueError(target)
 files[key]=sha(stage/target)
for key in names:
 target=destination/(key+'.uasset')
 shutil.copy2(stage/target,target)
receipt.write_text(json.dumps(dict(stage=stage.name,files=files),indent=2))
print(len(names),'T7 packages published',flush=True)
