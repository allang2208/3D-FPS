import bpy as b,bmesh,numpy as np
from mathutils import Vector
ob=b.data.objects['Saiga12K_SurfaceRebuilt']
mesh=bmesh.new();mesh.from_mesh(ob.data)
seen=set()
for point in mesh.verts:
 if point in seen:continue
 seen.add(point);ls=[point];stack=[point]
 while stack:
  p=stack.pop()
  for ed in p.link_edges:
   v=ed.other_vert(p)
   if v not in seen:ls.append(v);stack.append(v);seen.add(v)
 v=np.array([a.co[:] for a in ls]);lo=v.min(0);hi=v.max(0)
 mi={f.material_index for a in ls for f in a.link_faces}
 if lo[0]<-.99 and hi[1]>-10 and lo[1]<8.35 and hi[2]>.55 and lo[2]<4.72:
  print('island',mi,len(ls),lo.round(3),hi.round(3))
for o in b.context.scene.objects:
 if o.hide_render or o.type not in ('MESH','CURVE','FONT'):continue
 c=np.array([tuple(o.matrix_world@Vector(v))for v in o.bound_box]);a=c.min(0);h=c.max(0)
 if a[0]<-.94 and h[0]>-2.4 and h[1]>-10 and a[1]<8.4 and h[2]>.6 and a[2]<4.74 and not o.name.startswith('Contact scuff'): print('extra',o.name,a.round(2),h.round(2))
print('proj',[(o.name,o.data.lens)for o in b.context.scene.objects if o.type=='CAMERA'])
