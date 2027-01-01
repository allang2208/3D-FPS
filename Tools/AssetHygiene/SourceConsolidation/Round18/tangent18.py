from io_scene_fbx.parse_fbx import parse
import json,sys,numpy as np
from pathlib import Path
def data(p):
 out=[]
 def traverse(node):
  if node.id in [b'Tangents',b'Binormals']:
   for a in node.props:out.append((node.id.decode(),np.asarray(a)))
  for n in node.elems:traverse(n)
 traverse(parse(str(p))[0])
 return out
q=Path(__file__).resolve().parents[4]/'Work/RifleCloseout-20261231-2245/AR07'
s=[]
for (k,a),(j,b) in zip(data(sys.argv[-1]),data(q/'LiveSurface/Surface/SK_ASH12_Surface.fbx'),strict=True):
 assert j==k and a.shape==b.shape
 s.append(dict(key=k,count=int(a.size),maximum=float(np.abs(a-b).max()),different=int((a!=b).sum()),above1e_5=int((np.abs(a-b)>1e-5).sum())))
print(s)
(q/'final-tangents.json').write_text(json.dumps(s,indent=2))
