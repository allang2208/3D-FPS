import bpy as b,bmesh,os,json,sys,math,numpy as np,collections
from pathlib import Path
from mathutils import Vector,Matrix
O=Path(os.environ['S12K_WORK']);A=Path(os.environ['S12K_ART']);P=Path(os.environ['S12K_ROOT'])
b.ops.wm.open_mainfile(filepath=str(A.parent/'Photo09/S12K_Photo09.blend'))
sc=b.context.scene;sc.frame_set(1);b.context.view_layer.update()
def selected(o):
 return o.type in ('FONT','MESH','CURVE') and any(c.name.startswith(('08 | 01','08 | 02','08 | 03','08 | 04','08 | 05','08 | 06','09 | Side','09 | Fastener'))for c in o.users_collection)

counts={}
dg=b.context.evaluated_depsgraph_get()
for o in sc.objects:
 if not selected(o):continue
 ob=o.evaluated_get(dg);me=ob.to_mesh();me.calc_loop_triangles()
 k=o.name.split('.')[0]
 key=(o.users_collection[0].name[:7],k)
 if key not in counts:counts[key]=[0,0,'/'.join(m.name.split('|')[-1].strip() for m in me.materials)]
 counts[key][0]+=1;counts[key][1]+=len(me.loop_triangles)
 ob.to_mesh_clear()
for (k,n),v in sorted(counts.items()):print(k,n,*v)
print(sum(t[1]for t in counts.values()),'tris')
