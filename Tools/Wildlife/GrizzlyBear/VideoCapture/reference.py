"""Create a capture-only +Z-facing quadruped FBX from the saved R3 bear."""
from pathlib import Path
import bpy,sys
out=Path(sys.argv[sys.argv.index('--')+1])
rig=bpy.data.objects['Armature']
mesh=bpy.data.objects['SK_GrizzlyBear_LOD1']
scene=bpy.context.scene
bpy.ops.object.select_all(action='DESELECT')
for obj in (rig,mesh):
    obj.hide_set(False)
    obj.hide_render=False
    obj.select_set(True)
bpy.context.view_layer.objects.active=rig
# The gameplay root never rotates. Make the mobile trunk the sole BVH root.
bpy.ops.object.mode_set(mode='EDIT')
rig.data.edit_bones.remove(rig.data.edit_bones['root'])
bpy.ops.object.mode_set(mode='OBJECT')
action=bpy.data.actions['A_WL_GrizzlyBear_Walk']
rig.animation_data.action=action
rig.animation_data.action_slot=action.slots[0]
scene.frame_start=0
scene.frame_end=60
scene.frame_set(0)
bpy.ops.export_scene.fbx(filepath=str(out/'Grizzly.fbx'),use_selection=True,object_types={'MESH','ARMATURE'},
    axis_forward='-Z',axis_up='Y',apply_unit_scale=True,apply_scale_options='FBX_SCALE_NONE',
    mesh_smooth_type='FACE',add_leaf_bones=False,bake_anim=True,bake_anim_use_all_actions=False,
    bake_anim_use_nla_strips=False,bake_anim_simplify_factor=0.,bake_anim_step=1.,
    path_mode='COPY',embed_textures=True)
