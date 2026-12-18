# Resolve V2 inlays on the revised top surface, preserving the UV map.
from pathlib import Path
import pickle,numpy as np
import trimesh
tool=Path(__file__).resolve().parent
wk=tool.parents[1]/'Work'/tool.name
path=wk/'uv.pkl'
pk,ch,labs,pal,gps=pickle.load(open(path,'rb'))
for obj in pk:
 if obj['label'][:2] not in ['11','60'] or 'trim_registered' in obj:continue
 pts=obj['p']
 mesh=trimesh.Trimesh(pts,obj['f'],process=False)
 for vi in trimesh.graph.connected_components(mesh.edges_unique,nodes=np.arange(len(pts))):
  v=pts[vi]
  mn=v.min(0);mx=v.max(0)
  if obj['label'][:2]=='11':
   if mn[1]>288.9 and mx[1]<291.2:
    # Match the slight pitch of the two new upper carbon cheeks.
    pts[vi,1]-=(661.-pts[vi,0])/297.
  elif 1030.9<mn[0]<1031.5 and 1037.7<mx[0]<1038.4 and mx[1]<322.:
   pts[vi,1]-=1.34
 obj['trim_registered']=True
with path.open('wb') as f:pickle.dump((pk,ch,labs,pal,gps),f,protocol=4)
