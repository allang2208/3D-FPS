"""Blender --background --factory-startup --python-exit-code 1 --python build_serpent_v12.py"""
import sys,json
from pathlib import Path
import bpy,bmesh
sys.path.insert(0,str(Path(__file__).parent))
import export_chest_serpent_ue5_fbx as e
from serpent_v12_mesh import oral,neck,roots
import subprocess
import chain_v11

out=e.SRC_ROOT/'V12_20261219'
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
uvpaths=[[[s[6],*s[5]] for s in path] for _,path in collar]
(out/'root_locations.json').write_text(json.dumps(uvpaths))
subprocess.run([sys.argv[sys.argv.index('--')+1],'-B',str(Path(__file__).with_name('serpent_v12_root_maps.py'))],check=True)
for im in bpy.data.images:
    tex=out/'Textures'/Path(im.filepath).name
    if tex.is_file():
        if im.packed_file:im.unpack(method='REMOVE')
        im.filepath=str(tex)
        im.reload()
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
bpy.ops.wm.save_as_mainfile(filepath=str(out/'BlenderMaster/ChestSerpent_V12_cm.blend'),relative_remap=True)
(out/'export.json').write_text(json.dumps(dict(lods=lods,parts=parts,link_count=len(links)+1,root_count=len(collar),animations='V9_20261219/Exports/Animations'),indent=2))
