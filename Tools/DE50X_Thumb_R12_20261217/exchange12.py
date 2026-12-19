from pathlib import Path
import bpy
here=Path(__file__).resolve().parent
out=here.parents[1]/'Work'/here.name/'Project'
import sys
label=sys.argv[-1]
bpy.ops.wm.open_mainfile(filepath=str(out.parent/label/'scene.blend'))
sc=bpy.context.scene;rig=bpy.data.objects['RT_V9_DE50X']
bpy.ops.object.select_all(action='DESELECT')
sc.frame_set(min(181,sc.frame_end))
# The parked second prop retains its bind bones, even in clips where it stays off stage.
for name in ('DE50X_Magazine_A','DE50X_Magazine_B'):
    ob=bpy.data.objects[name];ob.animation_data_clear();ob.hide_viewport=False;ob.hide_render=False
bpy.context.view_layer.update()
for ob in sc.objects:
    if ob==rig or (ob.parent==rig and ob.type=='MESH'):
        ob.hide_set(False);ob.select_set(True)
        print('select',ob.name,flush=True)
bpy.context.view_layer.objects.active=rig
# Include only the properties of the delivered take. The live reference file is not modified.
bpy.ops.export_scene.fbx(filepath=str(out/('SK_R12_'+label.title()+'_Full.fbx')),use_selection=True,object_types={'MESH','ARMATURE'},
    apply_unit_scale=True,apply_scale_options='FBX_SCALE_ALL',axis_forward='-Y',axis_up='Z',use_mesh_modifiers=False,
    mesh_smooth_type='FACE',add_leaf_bones=False,armature_nodetype='NULL',use_armature_deform_only=False,
    bake_anim=True,bake_anim_use_all_bones=True,bake_anim_use_nla_strips=False,bake_anim_use_all_actions=False,
    bake_anim_force_startend_keying=True,bake_anim_step=1.,bake_anim_simplify_factor=0.,path_mode='STRIP',embed_textures=False)
print('SAVED_FULL',flush=True)
