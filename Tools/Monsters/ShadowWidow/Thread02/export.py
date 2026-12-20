"""Centimetre bind and action exports for UE. Keep one real, motionless root above Hips."""
import bpy,os,json
from mathutils import Matrix
from pathlib import Path
r=Path(os.environ['SW_THREAD']);dst=r/'Export'
bpy.ops.wm.open_mainfile(filepath=str(r/'Master/SW_Suture02.blend'))
s=bpy.context.scene;a=bpy.data.objects['Armature'];view=bpy.context.view_layer
a.animation_data.action=None
for bone in a.pose.bones:bone.matrix_basis=Matrix.Identity(4)
s.frame_set(0);view.update()
def deselect():
 bpy.ops.object.select_all(action='DESELECT')
def active(ob):
 deselect();ob.select_set(True);view.objects.active=ob
# Metres in the source, centimetres in the engine. Uniform scale never sits on an FBX joint.
mul=Matrix.Scale(100,4)
a.data.transform(mul)
s.unit_settings.system='METRIC';s.unit_settings.scale_length=.01
active(a);bpy.ops.object.mode_set(mode='EDIT')
eb=a.data.edit_bones
base=eb.new('root');base.head=(0.,0.,0.);base.tail=(0.,10.,0.)
eb['mixamorig:Hips'].parent=base
bpy.ops.object.mode_set(mode='OBJECT')
for ac in bpy.data.actions:
 bag=ac.layers[0].strips[0].channelbag(ac.slots[0])
 for fc in bag.fcurves:
  if fc.data_path.endswith('.location'):
   for k in fc.keyframe_points:
    k.co.y*=100.;k.handle_left.y*=100.;k.handle_right.y*=100.
   fc.update()
s.frame_set(0);view.update()
def fbx(nm,mesh):
 active(a)

 bpy.ops.export_scene.fbx(filepath=str(dst/(nm+'.fbx')),use_selection=True,
  object_types={'ARMATURE','MESH'} if mesh else {'ARMATURE'},
  apply_unit_scale=True,apply_scale_options='FBX_SCALE_NONE',use_mesh_modifiers=True,add_leaf_bones=False,
  primary_bone_axis='Y',secondary_bone_axis='X',armature_nodetype='NULL',bake_anim=not mesh,
  bake_anim_use_nla_strips=False,bake_anim_use_all_actions=False,bake_anim_use_all_bones=True,
  bake_anim_simplify_factor=0.,bake_anim_force_startend_keying=True,
  axis_forward='-Y',axis_up='Z',mesh_smooth_type='FACE',path_mode='STRIP')

times={}
for ac in bpy.data.actions:
 if ac.name!='SW_Suture02':continue
 a.animation_data.action=None
 for pb in a.pose.bones:pb.matrix_basis=Matrix.Identity(4)
 a.animation_data.action=ac;a.animation_data.action_slot=ac.slots[0]
 s.frame_start=0;s.frame_end=round(ac.frame_range[1]);s.frame_set(0)
 fbx('A_'+ac.name,False)
 times[ac.name]=s.frame_end
(r/'clips.json').write_text(json.dumps(times,indent=2))
print('UE_EXPORT',times,flush=True)
