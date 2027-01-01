"""Recover only the three reduced engraving meshes from the approved, editable R2 single rig."""
import bpy,sys,json
from pathlib import Path
from mathutils import Matrix
source,out=map(Path,sys.argv[sys.argv.index('--')+1:])
bpy.ops.wm.open_mainfile(filepath=str(source/'VB05_Repaired_Single.blend'),load_ui=False)
arm=next(o for o in bpy.context.scene.objects if o.type=='ARMATURE')
ob=max((o for o in bpy.context.scene.objects if o.type=='MESH'),key=lambda o:len(o.data.vertices))
m=ob.data
bind=ob.matrix_world.inverted()@arm.matrix_world@arm.data.bones['WPN_root'].matrix_local@Matrix.Scale(.001,4)
inv=bind.inverted()
rotation=bind.to_quaternion().inverted()
parts=json.loads((source/'parts.json').read_text())
cursor=len(m.polygons)-sum(p[2] for p in parts.values())
data={}
for name,(bone,slot,count) in parts.items():
    start=cursor
    cursor+=count
    if not name.startswith('Etching /'):continue
    faces=[m.polygons[i] for i in range(start,cursor)]
    assert all(len(p.vertices)==3 and m.materials[p.material_index].name==slot for p in faces)
    indices=sorted({i for p in faces for i in p.vertices})
    assert all(ob.vertex_groups[bone].weight(i)>.9999 for i in indices)
    assert indices==list(range(indices[0],indices[-1]+1))
    loops=[i for p in faces for i in p.loop_indices]
    data[name]=dict(v=[tuple(inv@m.vertices[i].co) for i in indices],
                    t=[[i-indices[0] for i in p.vertices] for p in faces],
                    n=[tuple(rotation@m.corner_normals[i].vector) for i in loops],
                    uv=[tuple(m.uv_layers.active.data[i].uv) for i in loops],bone=bone,slot=slot)
    print(name,len(indices),len(faces),m.uv_layers.active.name)
assert len(data)==3
with out.open('x') as f:json.dump(data,f)
