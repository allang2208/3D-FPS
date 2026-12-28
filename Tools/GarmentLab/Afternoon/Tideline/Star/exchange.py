"""Optional DCC exchange only. UE uses the saved native cm / XYZW tracks."""
import os,json,bpy
from pathlib import Path
src=Path(os.environ['STAR'])
arm=bpy.data.objects['Kaitlin']
bpy.ops.object.select_all(action='DESELECT')
arm.hide_set(False)
arm.select_set(True)
bpy.context.view_layer.objects.active=arm
bpy.context.scene.frame_set(0)
anchors={b.name:[list(row) for row in b.matrix_basis] for b in arm.pose.bones}
(src/'Tracks/Star_F0_basis.json').write_text(json.dumps(anchors,ensure_ascii=False),encoding='utf8')
# Match the motion pipeline's single action, 60 Hz export without a second retarget.
bpy.ops.export_scene.fbx(filepath=str(src/'Masters/A_Afternoon_StarTide_R2.fbx'),
    use_selection=True,object_types={'ARMATURE'},use_mesh_modifiers=False,
    add_leaf_bones=False,bake_anim=True,bake_anim_use_all_bones=True,
    bake_anim_use_nla_strips=False,bake_anim_use_all_actions=False,
    bake_anim_force_startend_keying=True,bake_anim_step=1.,bake_anim_simplify_factor=0.,
    axis_forward='-Y',axis_up='Z',primary_bone_axis='Y',secondary_bone_axis='X',
    apply_scale_options='FBX_SCALE_NONE')
