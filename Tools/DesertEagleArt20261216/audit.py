from pathlib import Path
import bpy, bmesh, json,sys
from mathutils.bvhtree import BVHTree
from mathutils import Vector
out=Path(__file__).resolve().parents[2]/'Work'/Path(__file__).parent.name
bpy.ops.wm.open_mainfile(filepath=str(out/('Art/ArgentWing_V1.blend' if 'final' in sys.argv else 'Sculpt.blend')))
db={}
for o in bpy.context.scene.objects:
    if o.type!='MESH':continue
    b=bmesh.new();b.from_mesh(o.data)
    b.transform(o.matrix_world);b.faces.ensure_lookup_table()
    tree=BVHTree.FromBMesh(b)
    pairs=[(i,j) for i,j in tree.overlap(tree) if i<j and not set(b.faces[i].verts)&set(b.faces[j].verts)]
    if pairs:print('Self',o.name,len(pairs),[[round(x*500,1) for x in b.faces[i].calc_center_median()] for i,j in pairs[:2]])
    db[o.name]=(tree,b)
for name,(tr,b) in db.items():
    if not any(tr.overlap(t) for k,(t,other) in db.items() if name!=k):
        print('Isolated',name)
for t,b in db.values():b.free()
