import bpy
import bmesh
from mathutils import Vector
s=bpy.context.scene
o=bpy.data.objects['Saiga12K_SurfaceRebuilt']
print('camera',s.camera.name,s.camera.data.lens)
for c in bpy.data.collections:
 if '03 ' in c.name:print(c.name, len(c.objects))
print([o.name for o in s.objects if o.type=='FONT' or 'magaz' in o.name.lower()])
print('marks',[(i,m.name)for i,m in enumerate(o.data.materials)])
for z in [-1.0,.0,.52,1.15,1.43,1.9]:
 points=[]
 for j in range(14,37):
  ok,p,n,i=o.ray_cast(Vector((-10,-j*.5,z)),Vector((1.,0.,0.)))
  if ok:
   points.append((j*.5,round(p.x,2),o.data.polygons[i].material_index))
 print(z,points)
