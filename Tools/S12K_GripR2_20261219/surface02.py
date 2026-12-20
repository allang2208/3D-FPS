import bpy as b
from mathutils import Vector
o=b.data.objects['Saiga12K_SurfaceRebuilt']
for y in [-39,-38,-35,-25,-20,-19,-18,-17,-16,-15,-13,-12,-10,-9,-6,-4,-2,0,1,2,4,6,12,24]:
 def x(z):
  ok,p,n,i=o.ray_cast(Vector((-10.,y,z)),Vector((1.,0,0)))
  return ('%d'%round(p.x*100) if ok else '-')
 print(y, ' '.join(x(z) for z in [-1.,.5,1.,1.5,2.,2.5,3.,4.,5.,6.,7.,7.5,7.8,8,8.5,8.75,9,9.3]))
print([m.name for m in o.data.materials])
