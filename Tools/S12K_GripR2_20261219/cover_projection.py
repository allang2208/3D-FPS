import bpy, numpy as np,json
from pathlib import Path
from mathutils import Vector
from collections import Counter
o=Path(__file__).resolve().parents[2]/'Work'/'S12K_GripR2_20261219'/'Photo05';cfg=json.loads((o.parent/'Photo04'/'crop_registration.json').read_text())
H=np.array(cfg['H']);sc=bpy.context.scene;cam=sc.camera;dg=bpy.context.evaluated_depsgraph_get()
w,h=sc.render.resolution_x,sc.render.resolution_y
inv=(cam.calc_matrix_camera(dg,x=w,y=h)@cam.matrix_world.inverted()).inverted()
def ray(u,v):
 x,y=H@[u+.5,v+.5,1.]
 pt=inv@Vector([2*x/w-1,1-2*y/h,0.,1.])
 eye=cam.matrix_world.translation
 return eye,(pt.xyz/pt.w-eye).normalized()
def hits(x,y,multi=False):
 org,d=ray(x,y);out=[]
 for j in range(12 if multi else 1):
  ok,pos,n,idx,ob,M=sc.ray_cast(dg,org,d);org=pos+d*.002
  if not ok:break
  key=ob.name
  if 0<=idx<len(ob.data.polygons) and key=='Saiga12K_SurfaceRebuilt':
   key=['Body','StockPad','Fasteners','Barrel','GasTube','ReceiverCover','ReceiverInterior','Bolt','Handguard','MagRelease','Magazine','RearGrip','Safety','ShellBrass','ShellPlastic','Stock','Trigger','LaserMark'][ob.data.polygons[idx].material_index]
  out.append([key,[round(float(v),3) for v in pos]])
  if key.startswith(('Canvas','Plank')):break
 return out
print('CAM',cam.name,w,h)
before=json.loads((o.parent/'Photo04/opening_hits.json').read_text('utf8'))
tally=Counter();pairs=[]
for x,y,previous_hit in before['hits']:
 z=hits(x,y)
 label=z[0][0] if z else 'empty'
 tally[label]+=1
 pairs.append([x,y,label])
(o/'closed_projection.json').write_text(json.dumps(dict(tally=tally,n=len(pairs),points=pairs),indent=1),'utf8')
print('VISIBLE',len(pairs),tally)
