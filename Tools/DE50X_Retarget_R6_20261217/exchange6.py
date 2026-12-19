from pathlib import Path
import bpy
here=Path(__file__).resolve().parent
out=here.parents[1]/'Work'/here.name/'Project'
bpy.ops.wm.open_mainfile(filepath=str(out/'DE50X_V9_R6.blend'))
sc=bpy.context.scene;rig=bpy.data.objects['RT_V9_DE50X']
bpy.ops.object.select_all(action='DESELECT')
sc.frame_set(181)
for ob in sc.objects:
    if ob==rig or (ob.parent==rig and ob.type=='MESH'):
        ob.hide_set(False);ob.select_set(True)
        print('select',ob.name,flush=True)
bpy.context.view_layer.objects.active=rig
# Include only the properties of the delivered take. The live reference file is not modified.
bpy.ops.export_scene.fbx(filepath=str(out/'SK_DE50X_R6_Full.fbx'),use_selection=True,object_types={'MESH','ARMATURE'},
    apply_unit_scale=True,apply_scale_options='FBX_SCALE_ALL',axis_forward='-Y',axis_up='Z',use_mesh_modifiers=False,
    mesh_smooth_type='FACE',add_leaf_bones=False,armature_nodetype='NULL',use_armature_deform_only=False,
    bake_anim=True,bake_anim_use_all_bones=True,bake_anim_use_nla_strips=False,bake_anim_use_all_actions=False,
    bake_anim_force_startend_keying=True,bake_anim_step=1.,bake_anim_simplify_factor=0.,path_mode='STRIP',embed_textures=False)
print('SAVED_FULL',flush=True)
