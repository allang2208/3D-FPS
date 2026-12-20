"""Blender --background --factory-startup --python-exit-code 1 --python build_serpent_v9.py"""
import sys,json
from pathlib import Path
import bpy,bmesh
sys.path.insert(0,str(Path(__file__).parent))
import export_chest_serpent_ue5_fbx as e
from detail_v9 import Motion,rebuild,add_forks

out=e.SRC_ROOT/'V9_20261219'
e.EXP_CHAR_DIR=out/'Exports/Character'
e.EXP_ANIM_DIR=out/'Exports/Animations'
for d in (e.EXP_CHAR_DIR,e.EXP_ANIM_DIR,out/'BlenderMaster'):d.mkdir(exist_ok=True,parents=True)
# Keep the original V6 rig. Reapply V8 oral geometry without either version of the outside collar.
bpy.ops.wm.open_mainfile(filepath=str(e.SRC_ROOT/'V6_20261219/BlenderMaster/ChestSerpent_Slither_cm.blend'))
arm=bpy.data.objects['SK_ChestSerpentMimic_Armature']
obj=bpy.data.objects['SK_ChestSerpentMimic']
arm.animation_data_clear()
arm.data.pose_position='POSE'
add_forks(arm,obj)
e.reset_pose(arm)
for im in bpy.data.images:
    tex=out/'Textures'/Path(im.filepath).name
    if tex.is_file():
        if im.packed_file:im.unpack(method='REMOVE')
        im.filepath=str(tex)
        im.reload()
rebuild(obj)
bpy.context.view_layer.update()
parts=[]
def simplify(mesh,lod):
    # Keep the tongue as one island with an independent reduction budget. No spatial cuts.
    # Group 0 is the old teeth, box and chains; group 4 includes only the new Y-shaped tongue.
    levels=[(.37,.15,.056),(.34,.145,.055),(.52,.24,.114),(.30,.123,.058),(.76,.46,.23)]
    source=mesh.data
    assembled=bmesh.new()
    counts=[]
    tongue={g.index for g in mesh.vertex_groups if g.name.startswith('tongue_')}
    for part,ratios in enumerate(levels):
        bm=bmesh.new()
        bm.from_mesh(source)
        deform=bm.verts.layers.deform.active
        uv=bm.loops.layers.uv.active
        def label(v):
            if not v.link_faces:return -1
            m=v.link_faces[0].material_index
            # Keep iron triangles together with the fused Meshy head during collapse.
            if m==3 and any(l[uv].uv.x>.75 for l in v.link_loops):return 0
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
    parts.append(counts)
    print('LOD part budgets',lod,counts,flush=True)
lods=e.export_lods(arm,obj,reduce_mesh=simplify)
clips=[]
for moving in (False,True):
    solver=Motion(moving)
    clip='A_ChestSerpent_'+('Slither' if moving else 'Idle')
    old=bpy.data.actions.get(clip)
    if old:old.name=clip+'_legacy'
    clips.append(e.bake_and_export_clip(arm,clip,solver.duration,solver.pose,True))
    arm.animation_data.action.use_fake_user=True
scene=bpy.context.scene
scene.frame_end=round(solver.duration*60)-1
scene.frame_set(0)
bpy.ops.wm.save_as_mainfile(filepath=str(out/'BlenderMaster/ChestSerpent_V9_cm.blend'),relative_remap=True)
(out/'export.json').write_text(json.dumps(dict(lods=lods,parts=parts,animations=clips),indent=2))
