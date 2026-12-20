import bpy as b,bmesh,os,numpy as np,math,sys,random,json
from pathlib import Path
from math import pi,tau,cos,sin,sqrt,atan2,exp
from mathutils import Vector,Matrix,Quaternion
Z=Path(__file__).resolve().parent.parent
P=Z.parents[1];O=P/'Work'/Z.name;G=O/'Game07';W=O/'Photo09'
base=Path(os.getenv('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'))
A=base/'SourceAssets/Weapons'/Z.name;dest=A/'Photo09';rev=base.parent/'ArtReviews'/Z.name/'Photo09'
b.ops.wm.open_mainfile(filepath=str(A/'Photo08/S12K_Photo08.blend'))
b.context.preferences.filepaths.save_version=0
sc=b.context.scene;sc.frame_set(1)

for c in b.data.collections:
 if not c.name.startswith('08 | 02'):continue
 for o in c.objects:
  pts=np.array([tuple(o.matrix_world@Vector(p)) for p in o.bound_box])
  if -7.7<pts[:,1].mean()<4.88 and 1.2<pts[:,2].mean()<3.6:print(o.name,pts.min(0).round(3),pts.max(0).round(3))
print('view',[(o.name,o.type,o.hide_render)for o in sc.objects if o.type=='CAMERA' or o.name.startswith('V9 |')])
print('worlds',list(b.data.worlds.keys()))
print('lights',[(o.name,tuple(round(x,2)for x in o.location))for o in sc.objects if o.type=='LIGHT' and o.users_collection[0].name.startswith('08 |')])
print('mat',[(v.name)for v in b.data.materials if v.name.startswith('08 |')])
