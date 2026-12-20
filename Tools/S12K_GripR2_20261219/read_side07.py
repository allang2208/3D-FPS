import bpy as b, bmesh, numpy as np
for obj in (b.data.objects['Saiga12K_SurfaceRebuilt'],b.data.objects['05 | action exterior and original handle']):
 print(obj.name,[(i,mat.name) for i,mat in enumerate(obj.data.materials) if mat])
 bm=bmesh.new();bm.from_mesh(obj.data)
 seen=set()
 for start in bm.verts:
  if start in seen:continue
  seen.add(start);q=[start];bag=[start]
  while q:
   v=q.pop()
   for e in v.link_edges:
    t=e.other_vert(v)
    if t not in seen:seen.add(t);q.append(t);bag.append(t)
  if len(bag)>1100 or len(bag)<12:continue
  xyz=np.array([v.co[:] for v in bag]);lo=xyz.min(0);hi=xyz.max(0)
  if lo[0]>-1.06 or lo[1]<-19. or hi[1]>8.3 or lo[2]>7.2 or hi[2]<1.:continue
  fs={f for v in bag for f in v.link_faces};ids={f.material_index for f in fs}
  if hi[1]<-10. or len(bag)>350:print(ids,len(bag),lo.round(3),hi.round(3))
 bm.free()
