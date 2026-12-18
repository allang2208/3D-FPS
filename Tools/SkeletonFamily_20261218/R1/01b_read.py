import bpy,json,sys,numpy as np
from pathlib import Path
from mathutils import Vector,Matrix
tool=Path(__file__).resolve().parent;root=tool.parents[2];wk=root/'Work'/tool.parent.name/tool.name
base=wk/'Donors'
for k in json.loads((base/'donors.json').read_text()):
 bpy.ops.wm.read_factory_settings(use_empty=True)
 bpy.ops.import_scene.fbx(filepath=str(base/(k+'.fbx')),use_anim=False)
 points=[];tris=[];mat=[];off=0
 for o in bpy.context.scene.objects:
  if o.type!='MESH':continue
  o.data.calc_loop_triangles()
  p=np.array([v.co[:] for v in o.data.vertices])
  v=p@np.array(o.matrix_world.to_3x3()).T+np.array(o.matrix_world.translation)
  points.append(v*np.array([100,-100,100]))
  tris.append(np.array([f.vertices[:] for f in o.data.loop_triangles])+off)
  mat.extend([f.material_index for f in o.data.loop_triangles]);off+=len(p)
 p=np.concatenate(points);f=np.concatenate(tris)
 np.savez_compressed(base/(k+'.npz'),p=p,f=f,m=mat)
 print(k,len(f),np.round(p.min(0),2),np.round(p.max(0),2),flush=True)
