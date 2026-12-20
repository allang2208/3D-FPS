import bpy as b,bmesh,os,numpy as np,math,sys,random,json
from pathlib import Path
from math import pi,tau,cos,sin,sqrt,atan2,exp
from mathutils import Vector,Matrix,Quaternion
Z=Path(__file__).resolve().parent.parent
P=Z.parents[1];O=P/'Work'/Z.name;G=O/'Game07';W=O/'Photo08'
base=Path(os.getenv('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'))
A=base/'SourceAssets/Weapons'/Z.name;dest=A/'Photo08';rev=base.parent/'ArtReviews'/Z.name/'Photo08'
b.ops.wm.open_mainfile(filepath=str(A/'Photo07/S12K_Photo07.blend'))
b.context.preferences.filepaths.save_version=0
sc=b.context.scene;sc.frame_set(1)
old=b.data.objects['Saiga12K_SurfaceRebuilt']
def islands(bm):
 seen=set()
 for v in bm.verts:
  if v in seen:continue
  bag=[v];seen.add(v)
  for w in bag:
   for e in w.link_edges:
    t=e.other_vert(w)
    if t not in seen:seen.add(t);bag.append(t)
  xyz=np.array([v.co[:] for v in bag])
  yield bag,xyz.min(0),xyz.max(0),{f.material_index for v in bag for f in v.link_faces}

bm=bmesh.new();bm.from_mesh(old.data)
for i,(bag,lo,hi,ids)in enumerate(islands(bm)):
 if len(bag)>240 or (ids&{0,18,19,5,11,15,8} and len(bag)>65):print('B',i,len(bag),ids,lo.round(2),hi.round(2))
bm.free()
print('lights',[(o.name,o.data.energy,o.hide_render)for o in sc.objects if o.type=='LIGHT'])
print('materials',[m.name for m in old.data.materials])
b.ops.wm.read_factory_settings(use_empty=True)
b.ops.import_scene.fbx(filepath=str(A/'Game07/V9.fbx'),use_anim=False,use_custom_normals=False,ignore_leaf_bones=True,use_image_search=False)
import collections
for o in b.context.scene.objects:
 if o.type=='MESH':
  print(o.name,[(i,m.name)for i,m in enumerate(o.data.materials)][:12],[(i,l.name)for i,l in enumerate(o.data.uv_layers)],[(g.index,g.name)for g in o.vertex_groups][:16])
  print(collections.Counter(f.material_index for f in o.data.polygons))
