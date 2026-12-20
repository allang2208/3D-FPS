"""Blender --background --factory-startup --python-exit-code 1 --python build_serpent_v14.py"""
import subprocess,sys,json
from pathlib import Path
import bpy,bmesh
sys.path.insert(0,str(Path(__file__).parent))
import export_chest_serpent_ue5_fbx as e
from serpent_v12_mesh import oral,neck,roots
import joint_v13 as joint
import chain_v11

out=e.SRC_ROOT/'V14_20261219'
e.EXP_CHAR_DIR=out/'Exports/Character'

for d in (e.EXP_CHAR_DIR,out/'BlenderMaster'):d.mkdir(exist_ok=True,parents=True)
# Retain V11 iron, V9 animations and shaft. Fit soft tissues to the actual scales.
bpy.ops.wm.open_mainfile(filepath=str(e.SRC_ROOT/'V11_20261219/BlenderMaster/ChestSerpent_V11_cm.blend'))
arm=bpy.data.objects['SK_ChestSerpentMimic_Armature']
obj=bpy.data.objects['SK_ChestSerpentMimic']
clip=arm.animation_data.action
arm.animation_data.action=None
arm.data.pose_position='POSE'

e.reset_pose(arm)
field=out/'mouth_cm.npz'
oral(obj,field)
collar,links=neck(obj)
links=joint.bind(arm,obj,links,out)
joint.rig_master(obj,links)
for im in bpy.data.images:
    tex=e.SRC_ROOT/'V12_20261219/Textures'/Path(im.filepath).name
    if (out/'Textures'/tex.name).is_file():tex=out/'Textures'/tex.name
    if tex.is_file():
        if im.packed_file:im.unpack(method='REMOVE')
        im.filepath=str(tex)
        im.reload()
# Use the actual outer gum's per-corner UVs, including the mirrored side.
import numpy as np
from detail_v8_anatomy import smooth
# Soften the sharp specular turn on the old rim. Do not move hardware, gums or fangs.
from mathutils import Vector
cuff=bmesh.new()
cuff.from_mesh(obj.data)
for _ in range(4):
    to_move={}
    for v in cuff.verts:
        x,y,z=v.co
        if not (36<abs(x)<46 and -65<y<-52 and 136<z<158 and v.link_faces and v.link_faces[0].material_index==0):continue
        alpha=smooth(36,41,abs(x))*(1-smooth(44,46,abs(x)))*smooth(-65,-59,y)*(1-smooth(-57,-52,y))*smooth(136,141,z)*(1-smooth(154,158,z))
        average=sum((e.other_vert(v).co for e in v.link_edges),Vector())/len(v.link_edges)
        to_move[v]=v.co.lerp(average,.62*alpha)
    for v,co in to_move.items():v.co=co
cuff.normal_update()
cuff.to_mesh(obj.data)
cuff.free()
obj.data.update()
triangles=[]
uv=obj.data.uv_layers.active.data
for poly in obj.data.polygons:
    if poly.material_index!=0 or abs(poly.center.x)<34 or abs(poly.center.y+58)>12:continue
    values=[]
    for j in poly.loop_indices:
        x,y,z=obj.data.vertices[obj.data.loops[j].vertex_index].co
        w=smooth(36,40,abs(x))*(1-smooth(43.9,46,abs(x)))*smooth(-64,-59,y)*(1-smooth(-57,-52,y))*smooth(135,141,z)*(1-smooth(154,160,z))
        values.append((*uv[j].uv,w))
    for k in range(1,len(values)-1):triangles.append([values[0],values[k],values[k+1]])
np.save(out/'cheek_uv.npy',np.asarray(triangles))
subprocess.run([sys.argv[sys.argv.index('--')+1],'-B',str(Path(__file__).with_name('lip_bake_v14.py'))],check=True)
for node in obj.data.materials[0].node_tree.nodes:
    if node.type!='TEX_IMAGE':continue
    kind={'texture_0':'BC','texture_0_metallic_roughness':'ORM'}.get(node.image.name)
    if kind:
        node.image=bpy.data.images.load(str(out/'Textures'/f'T_ChestSerpent_Chest_{kind}.png'))
        node.image.colorspace_settings.name='sRGB' if kind=='BC' else 'Non-Color'
bpy.context.view_layer.update()
parts=[]
def simplify(mesh,lod):
    # Keep the tongue as one island with an independent reduction budget. No spatial cuts.
    # Group 0 is teeth and chest; group 4 includes only the new Y-shaped tongue.
    levels=[(.37,.15,.056),(.34,.145,.055),(.52,.27,.145),(.30,.123,.058),(.76,.46,.23)]
    source=mesh.data
    assembled=bmesh.new()
    counts=[]
    tongue={g.index for g in mesh.vertex_groups if g.name.startswith('tongue_')}
    for part,ratios in enumerate(levels):
        if part in (2,3):
            counts.append(0)
            continue
        bm=bmesh.new()
        bm.from_mesh(source)
        deform=bm.verts.layers.deform.active
        uv=bm.loops.layers.uv.active
        def label(v):
            if not v.link_faces:return -1
            m=v.link_faces[0].material_index
            # Skip the master iron. Re-tessellate the continuous link paths after reduction.
            if m==3 and any(l[uv].uv.x>.75 for l in v.link_loops):return 5
            return 4 if m==2 and tongue.intersection(v[deform].keys()) else m
        cut=[v for v in bm.verts if label(v)!=part]
        bmesh.ops.delete(bm,geom=cut,context='VERTS')
        temp=source.copy()
        bm.to_mesh(temp)
        bm.free()
        mesh.data=temp
        dec=mesh.modifiers.new('Local budget','DECIMATE')
        dec.ratio=ratios[lod]
        dec.decimate_type='COLLAPSE'
        dec.use_collapse_triangulate=True
        bpy.ops.object.modifier_apply(modifier=dec.name)
        assembled.from_mesh(mesh.data)
        counts.append(len(mesh.data.loop_triangles))
        used=mesh.data
        mesh.data=source
        bpy.data.meshes.remove(used)
    assembled.normal_update()
    assembled.to_mesh(source)
    assembled.free()
    source.update()
    oral(mesh,field,lod)
    counts[2]=len(source.loop_triangles)-sum(counts)
    roots(mesh,collar,lod)
    counts[3]=len(source.loop_triangles)-sum(counts)
    chain_v11.emit(mesh,links,lod)
    counts.append(len(source.loop_triangles)-sum(counts))
    parts.append(counts)
    print('LOD part budgets',lod,counts,flush=True)
lods=e.export_lods(arm,obj,reduce_mesh=simplify)
arm.animation_data.action=clip
if hasattr(clip,'slots') and len(clip.slots):arm.animation_data.action_slot=clip.slots[0]
bpy.context.scene.frame_set(0)
bpy.context.preferences.filepaths.save_version=0
bpy.context.preferences.filepaths.save_version=0
with bpy.data.libraries.load(str(e.SRC_ROOT/'Bite_R2_20261219/BlenderMaster/ChestSerpent_Bite_R2_cm.blend'),link=False) as (lib,dest):
    dest.actions=['A_ChestSerpent_JawBite','A_ChestSerpent_LungeBite']
for act in dest.actions:act.use_fake_user=True
from attacks_v14 import bake
records=bake(arm,out,e)
bpy.ops.wm.save_as_mainfile(filepath=str(out/'BlenderMaster/ChestSerpent_V14_cm.blend'),relative_remap=True)
(out/'export.json').write_text(json.dumps(dict(lods=lods,parts=parts,link_count=len(links)+1,root_count=len(collar),animations=records),indent=2))
