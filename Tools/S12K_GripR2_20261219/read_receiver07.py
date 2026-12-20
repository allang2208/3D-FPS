import bpy as b
import numpy as np
from mathutils import Vector
o=b.data.objects['Saiga12K_SurfaceRebuilt']
for j in range(15,38):
 y=-.5*j
 print(y,' '.join('%i/%i'%(round(-p.x*100),o.data.polygons[i].material_index) if hit else '-' for z in [1.5,1.92,2.23,2.55,2.87,3.29,3.66,4.06,4.55,4.75]for hit,p,n,i in [o.ray_cast(Vector((-6,y,z)),Vector((1,0,0)))]))
for a in b.context.scene.objects:
 if a.type not in ('CURVE','FONT','MESH') or a.hide_render or a.name.startswith(('Contact scuff','06 |','Seam','05 |')):continue
 pts=np.array([tuple(a.matrix_world@Vector(v)) for v in a.bound_box])
 if pts[:,0].min()<-1.1 and -18.7<pts[:,1].mean()<6 and .80<pts[:,2].mean()<4.68:
  print(a.name,pts.mean(0).round(3),pts.min(0).round(3),pts.max(0).round(3))
print([n.name for n in b.data.materials if 'steel' in n.name.lower()])
