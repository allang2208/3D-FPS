"""Export the project R5 skeleton, articulated performance and single takes headlessly."""
from pathlib import Path
import json,bpy,os,sys
base=Path(__file__).resolve().parents[2]
out=base/'Work'/Path(__file__).resolve().parent.name/'Output'
dest=out/'FBX'
dest.mkdir(parents=True,exist_ok=True)
data=json.loads((out/'Library.json').read_text(encoding='utf8'))
bpy.ops.wm.open_mainfile(filepath=str(out/data['library']))
ctx=bpy.context;scene=ctx.scene
rig=bpy.data.objects['AW5_Rig']
adt=rig.animation_data
cast=[obj for obj in scene.objects if obj.type=='MESH' and obj.parent==rig]
# This is a throw-away process. The master and prior versions are never resaved.
for obj in list(scene.objects):
    if obj!=rig and obj not in cast:bpy.data.objects.remove(obj,do_unlink=True)
ctx.view_layer.objects.active=rig
for obj in [rig]+cast:
    obj.hide_set(False);obj.hide_select=False;obj.select_set(True)
def write(path,animated):
    result=bpy.ops.export_scene.fbx(
        filepath=str(path),use_selection=True,axis_forward='-Y',axis_up='Z',
        apply_unit_scale=True,apply_scale_options='FBX_SCALE_ALL',global_scale=1.,
        use_space_transform=True,bake_space_transform=False,
        object_types={'ARMATURE','MESH'},use_mesh_modifiers=False,mesh_smooth_type='FACE',
        use_tspace=False,add_leaf_bones=False,armature_nodetype='NULL',
        use_armature_deform_only=False,primary_bone_axis='Y',secondary_bone_axis='X',
        bake_anim=animated,bake_anim_use_all_bones=True,bake_anim_use_nla_strips=False,
        bake_anim_use_all_actions=False,bake_anim_force_startend_keying=True,
        bake_anim_step=1.,bake_anim_simplify_factor=0.,path_mode='STRIP',embed_textures=False)
    if 'FINISHED' not in result:raise RuntimeError(str(path))
    print('FBX_WRITTEN',path.name,flush=True)
argv=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
if 'clips' not in argv:
    adt.use_nla=False;rig.data.pose_position='REST';scene.frame_set(1)
    write(dest/'SK_AW5_Bind.fbx',False)
    rig.data.pose_position='POSE';adt.use_nla=True;scene.frame_start=1;scene.frame_end=data['total_samples']
    # Export the entire timeline with the V9 surface. Keep the morph curves alongside bones.
    scene.frame_set(1)
    write(dest/'SK_AW5_Performance.fbx',True)
if 'full' not in argv:
    adt.use_nla=False
    for track in list(adt.nla_tracks):adt.nla_tracks.remove(track)
    for obj in cast:bpy.data.objects.remove(obj,do_unlink=True)
    rig.data.pose_position='POSE'
    for i,item in enumerate(data['entries']):
        action=bpy.data.actions[item['id']]
        adt.action=action;adt.action_slot=action.slots[0]
        scene.frame_start=1;scene.frame_end=item['samples']
        scene.frame_set(1)
        write(dest/(item['id']+'.fbx'),True)
        adt.action=None
    print('CLIPS_EXPORTED',len(data['entries']),flush=True)
