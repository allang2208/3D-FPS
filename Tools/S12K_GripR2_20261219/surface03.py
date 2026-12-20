import bpy as b
from mathutils import Vector
o=b.data.objects['Saiga12K_SurfaceRebuilt']
print('mats',[(i,m.name) for i,m in enumerate(o.data.materials)])
for y in [-40,-39.,-38.,-37.5,-37.,-36.5,-35.,-33.,-30.,-28.5,-27.,-26.,-25.,-24.,-23.,-22.5,-22.]:
 def x(z):
  ok,p,n,i=o.ray_cast(Vector((-10.,y,z)),Vector((1.,0,0)))
  return ('%d'%round(-p.x*100) if ok else '-')
 print(y, ' '.join(x(i*.25) for i in range(6,26)))
print('mag (Y range,z; face depths from -Y=8..21)')
for z in [0,-1,-1.5,-2,-3,-4,-5,-6,-7,-8,-9,-10,-10.5,-11,-11.5,-12,-12.5,-13]:
 def x(y):
  ok,p,n,i=o.ray_cast(Vector((-10.,-y,z)),Vector((1.,0,0)))
  return ('%d'%round(-p.x*100) if ok else '-')
 print(z, ' '.join(x(i*.5) for i in range(16,43)))
for q in b.data.objects:
 if q.type=='FONT' and q.location.x<0:print('label',q.name,tuple(round(i,2)for i in q.location))
print([(q.name,q.data.name) for q in b.data.objects if q.type=='CAMERA'])
