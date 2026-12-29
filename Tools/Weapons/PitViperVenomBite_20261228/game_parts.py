"""Capture the R5 components and the host-local rest frame for the skin transfer."""
import bpy,sys,json,re
from pathlib import Path
from mathutils import Vector
base=Path(sys.argv[sys.argv.index('--')+1])
art=base.parent/'Model_R5/Model/PitViper2011_VenomBite_R5.blend'
bpy.ops.wm.open_mainfile(filepath=str(art),load_ui=False)
def ext(pts):
    return [list(round(fn(p[i] for p in pts),4) for i in range(3)) for fn in (min,max)]
deps=bpy.context.evaluated_depsgraph_get()
groups={}
for ob in bpy.context.scene.objects:
    if ob.type not in ('CURVE','MESH'):continue
    ev=ob.evaluated_get(deps)
    me=ev.to_mesh()
    key=re.sub(r'\.\d+$','',ob.name)
    row=groups.setdefault(key,[0,0,ext([ob.matrix_world@Vector(p) for p in ob.bound_box]),[m.name for m in me.materials if m]])
    row[0]+=1
    row[1]+=sum(len(f.vertices)-2 for f in me.polygons)
    ev.to_mesh_clear()
mats={m.name:[list(round(v,4) for v in m.diffuse_color[:3]),round(m.roughness,2),round(m.metallic,2)] for m in bpy.data.materials if m.users}
(base/'art.json').write_text(json.dumps(dict(pieces=groups,mats=mats),indent=1))
print('VB05',sum(r[1] for r in groups.values()),flush=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(base/'Hosts/single.fbx'),use_anim=False)
arm=next(o for o in bpy.context.scene.objects if o.type=='ARMATURE')
obj=max((o for o in bpy.context.scene.objects if o.type=='MESH'),key=lambda o:len(o.data.vertices))
mat=arm.matrix_world@arm.data.bones['WPN_root'].matrix_local
inv=mat.inverted()
print('VB05',arm.name,obj.name,list(mat.to_scale()),list(obj.matrix_world.to_scale()))
for b in arm.data.bones:
    if 'WPN_' in b.name:print('VB05',b.name,[round(v*1000,3) for v in (inv@mat@arm.data.bones['WPN_root'].matrix_local.inverted()@b.matrix_local).translation])
for slot in obj.material_slots:
    pts=[(inv@obj.matrix_world@obj.data.vertices[v].co)*1000 for p in obj.data.polygons if p.material_index==slot.slot_index for v in p.vertices]
    print('VB05',slot.slot_index,slot.name,ext(pts) if pts else None)
