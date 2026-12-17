from pathlib import Path
import sys,subprocess,json
from nest import W
for k in sys.argv[1:]:
 src=next(p for p in W.glob(k+'_*.npz') if '_UV' not in p.stem)
 v=src.stem
 sp=W/(v+'_split.json')
 for j in range(4):
  if j or not (W/(v+'_UV.npz')).exists():subprocess.run([sys.executable,Path(__file__).with_name('nest.py'),k],check=True)
  subprocess.run([sys.executable,Path(__file__).with_name('check_uv.py'),k],check=True)
  hits=json.loads((W/(v+'_ov.json')).read_text())
  if not hits:break
  prev=json.loads(sp.read_text()) if sp.exists() else []
  sp.write_text(json.dumps(prev+hits))
 else:raise RuntimeError(v)
