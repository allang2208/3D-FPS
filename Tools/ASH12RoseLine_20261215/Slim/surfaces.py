"""Local domains for a one-axis silhouette correction; shared grip data is read-only."""
from pathlib import Path
import bpy, numpy as np, json
src=Path('F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/ASH12RoseLine_20261215/Hex_20261216')
bpy.ops.wm.open_mainfile(filepath=str(src/'ASH12_RoseLine_Hex_Studio.blend'),load_ui=False)
for o in sorted(bpy.context.scene.objects,key=lambda q:q.name):
 if o.type=='FONT' and o.name.startswith('RL '): print(o.name,o.data.body[:18],np.round(np.array(o.location)*1000,2),np.array(o.dimensions).round(3))
 if not o.get('atlas'):continue
 m=o.data
 def coords(vertices):
  p=np.empty(len(vertices)*3,np.float32);vertices.foreach_get('co',p)
  return p.reshape(-1,3)*1000.
 v=coords(m.vertices)
 print(o.name,'uv',len(m.uv_layers),'customNormals',m.has_custom_normals,'xform',o.matrix_world.is_identity,'modifiers',[k.type for k in o.modifiers])
 if m.shape_keys:
  for k in list(m.shape_keys.key_blocks)[1:]:
   a=coords(k.data);d=(abs(a-v)>.0001).any(1)
   if d.any():print('  ',k.name,d.sum(),v[d].min(0).round(1),v[d].max(0).round(1))
 if o.name.split()[0] in ['03','04','05','06','08','15','16','10','11']:
  print('bands',[(i,int(np.max(abs(q[:,1]-.35))*100)/100) for i in range(-350,400,50) if (q:=v[(v[:,0]>=i)&(v[:,0]<i+50)]).size])
