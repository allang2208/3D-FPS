"""Static disguise cut from V15, in cm: no serpent, attack bones, fangs, flesh or chains."""
import bpy,bmesh,math,json
from mathutils import Vector,Matrix
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).parent))
import export_chest_serpent_ue5_fbx as e
out=e.SRC_ROOT/'V16_20261219'
for d in [out/'BlenderMaster',out/'Exports']:d.mkdir(exist_ok=True,parents=True)
bpy.ops.wm.open_mainfile(filepath=str(e.SRC_ROOT/'V15_20261219/BlenderMaster/ChestSerpent_V15_cm.blend'))
raw=bpy.data.objects['SK_ChestSerpentMimic']
lid_group=raw.vertex_groups['chest_lid'].index
materials=[raw.data.materials[i] for i in (0,3)]
def cut(bm,p,n):
    bmesh.ops.bisect_plane(bm,geom=list(bm.verts)+list(bm.edges)+list(bm.faces),
        plane_co=Vector(p),plane_no=Vector(n),clear_outer=True,dist=.001)
def part(upper):
    bm=bmesh.new()
    bm.from_mesh(raw.data)
    dw=bm.verts.layers.deform.active
    if upper:
        rot=Matrix.Rotation(math.radians(39),3,'X')
        pivot=Vector((0,-40,148))
    reject=[]
    for f in bm.faces:
        if f.material_index!=0 or (sum(v[dw].get(lid_group,0) for v in f.verts)/len(f.verts)>.5)!=upper:
            reject.append(f)
    bmesh.ops.delete(bm,geom=reject,context='FACES')
    bmesh.ops.delete(bm,geom=[v for v in bm.verts if not v.link_faces],context='VERTS')
    if upper:
        for v in bm.verts:
            v.co=rot@(v.co-pivot)+pivot
        # Intersect the rolled iron rim; the mouth sits below and inside it.
        cut(bm,(0,0,146.1),(0,0,-1))
        cut(bm,(0,-38.4,0),(0,1,0))
        for v in bm.verts:v.co+=Vector((0,-2.0,-11.7))
    else:
        cut(bm,(0,0,133.7),(0,0,1))
        cut(bm,(0,-43.6,0),(0,1,0))
    bm.verts.layers.deform.remove(dw)
    bm.normal_update()
    return bm

body=part(False)
# Recover a repeatable plank panel from one unbroken timber bay on the donor front.
panel=body.copy()
for p,n in [((16,0,0),(-1,0,0)),((31,0,0),(1,0,0)),((0,-92,0),(0,1,0)),((0,0,96.8),(0,0,-1)),((0,0,128.4),(0,0,1))]:
    cut(panel,p,n)
def append(bm):
    tmp=bpy.data.meshes.new('ChestPart')
    bm.to_mesh(tmp)
    bm.free()
    body.from_mesh(tmp)
    bpy.data.meshes.remove(tmp)
append(part(True))
for k in range(6):
    plank=panel.copy()
    for v in plank.verts:
        x,y,z=v.co
        v.co=Vector((49.5-k*16.5-(x-16)*1.106,-40.8-.24*(y+98),94+(z-96.8)*1.17))
    append(plank)
panel.free()
# Hard back and lips cover the cut edges and use the same dark steel atlas as the neck links.
def iron(center,dimensions,bevel):
    bm=bmesh.new()
    bmesh.ops.create_cube(bm,size=1)
    for v in bm.verts:v.co=Vector([x*scale for x,scale in zip(v.co,dimensions)])
    bmesh.ops.bevel(bm,geom=list(bm.edges),offset=bevel,segments=3,affect='EDGES')
    bm.normal_update()
    layer=bm.loops.layers.uv.new(body.loops.layers.uv.active.name)
    for f in bm.faces:
        f.material_index=1
        ax=max(range(3),key=lambda j:abs(f.normal[j]))
        for lp in f.loops:
            co=lp.vert.co
            lp[layer].uv=(.87+.168*co[(ax+1)%3]/dimensions[(ax+1)%3],.5+.7*co[(ax+2)%3]/dimensions[(ax+2)%3])
    for v in bm.verts:v.co+=Vector(center)
    append(bm)
iron((0,-44,113.8),(100,5.6,39),.72)
iron((0,-69.8,133.9),(106.8,60.6,3.7),.54)
iron((0,-69.3,136.6),(105.5,59.7,2.55),.45)
iron((0,-42.2,94.6),(103,7.7,4.3),.58)
iron((0,-43,142.1),(99,6.1,10),.78)
for x in (-48.6,-16.5,16.5,48.6):
    iron((x,-41.5,113.6),(5.4,5.8,38.9),.6)
for x in (-32,32):
    iron((x,-39.9,133.55),(15.6,6.4,7.3),1.)
# Free-standing mesh with contact pivot, local +X toward the lock after UE import.
zmin=min(v.co.z for v in body.verts)
# Bake the turn in Blender: author -Y to +X. FBX import retains X, reverses Y.
turn=Matrix.Rotation(math.pi/2,3,'Z')
for v in body.verts:v.co=turn@(v.co-Vector((0,-69,zmin)))
body.normal_update()
bmesh.ops.triangulate(body,faces=list(body.faces))
name='SM_ChestSerpent_Disguise'
mesh=bpy.data.meshes.new(name)
body.to_mesh(mesh)
body.free()
for mat in materials:mesh.materials.append(mat)
obj=bpy.data.objects.new(name,mesh)
bpy.context.scene.collection.objects.link(obj)
for other in list(bpy.context.scene.objects):
    if other!=obj:bpy.data.objects.remove(other,do_unlink=True)
bpy.context.view_layer.objects.active=obj
obj.select_set(True)
bpy.context.view_layer.update()
# Reduce the original dense casing, preserving chart corners.
mod=obj.modifiers.new('Shell','DECIMATE')
mod.ratio=.32
mod.use_collapse_triangulate=True
bpy.ops.object.modifier_apply(modifier=mod.name)
# An explicit UCX volume gives interaction/weapon traces a closed simple hull without editor-only utilities.
bpy.ops.mesh.primitive_cube_add(size=1,location=(0.,0.,35.6))
box=bpy.context.object
box.name='UCX_'+name+'_00'
box.dimensions=(63.,109.,71.2)
bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
box.display_type='WIRE'
box.hide_render=True
obj.select_set(True)
bpy.context.view_layer.objects.active=obj
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(out/'BlenderMaster'/f'{name}.blend'),relative_remap=True)
bpy.ops.export_scene.fbx(filepath=str(out/'Exports'/f'{name}.fbx'),use_selection=True,object_types={'MESH'},
    global_scale=1,apply_unit_scale=True,apply_scale_options='FBX_SCALE_NONE',add_leaf_bones=False,
    bake_anim=False,axis_forward='-Y',axis_up='Z',mesh_smooth_type='FACE')
receipt=dict(mesh=name,materials=[m.name for m in materials],tris=len(obj.data.loop_triangles),size_cm=list(obj.dimensions))
(out/'closed.json').write_text(json.dumps(receipt,indent=2))
print(receipt)
