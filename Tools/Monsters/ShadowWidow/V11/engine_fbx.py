"""Centimetre bind and action exports for UE. Keep one real, motionless root above Hips."""
import bpy,os,json
from mathutils import Matrix
from pathlib import Path
r=Path(os.environ['SW_DIR']);dst=r/'Export'
bpy.ops.wm.open_mainfile(filepath=str(r/'Master/SW_Fitted.blend'))
s=bpy.context.scene;a=bpy.data.objects['Armature'];view=bpy.context.view_layer
a.animation_data.action=None
for bone in a.pose.bones:bone.matrix_basis=Matrix.Identity(4)
s.frame_set(0);view.update()
def deselect():
 bpy.ops.object.select_all(action='DESELECT')
def active(ob):
 deselect();ob.select_set(True);view.objects.active=ob
# Collapse display layers into a single renderable FBX, sharing slots by name.
meshes=[o for o in s.objects if o.type=='MESH']
for ob in meshes:
 active(ob)
 for mod in list(ob.modifiers):
  if mod.type=='ARMATURE':ob.modifiers.remove(mod)
  else:bpy.ops.object.modifier_apply(modifier=mod.name)
 if not ob.data.uv_layers:ob.data.uv_layers.new(name='UVMap')
 ob.data.uv_layers.active.name='UVMap'
 m=ob.matrix_world.copy();ob.parent=None;ob.matrix_world=m
active(bpy.data.objects['SW_Ivory'])
for ob in meshes:ob.select_set(True)
bpy.ops.object.join();body=view.objects.active
body.name='SW_Body';body.data.name='SW_Body'
mats={}
for mat in body.data.materials:
 p=next((node for node in mat.node_tree.nodes if node.type=='BSDF_PRINCIPLED'),None)
 mats[mat.name]=[list(p.inputs['Base Color'].default_value),p.inputs['Roughness'].default_value,p.inputs['Metallic'].default_value] if p else [[.05,.04,.035,1.],.5,.05]
(r/'slots.json').write_text(json.dumps(mats,indent=2))
# Metres in the source, centimetres in the engine. Uniform scale never sits on an FBX joint.
mul=Matrix.Scale(100,4)
body.data.transform(mul@body.matrix_world);body.matrix_world=Matrix.Identity(4)
a.data.transform(mul)
s.unit_settings.system='METRIC';s.unit_settings.scale_length=.01
body.parent=a;body.matrix_parent_inverse.identity()
mod=body.modifiers.new('Bind','ARMATURE');mod.object=a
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
 if mesh:body.select_set(True)
 bpy.ops.export_scene.fbx(filepath=str(dst/(nm+'.fbx')),use_selection=True,
  object_types={'ARMATURE','MESH'} if mesh else {'ARMATURE'},
  apply_unit_scale=True,apply_scale_options='FBX_SCALE_NONE',use_mesh_modifiers=True,add_leaf_bones=False,
  primary_bone_axis='Y',secondary_bone_axis='X',armature_nodetype='NULL',bake_anim=not mesh,
  bake_anim_use_nla_strips=False,bake_anim_use_all_actions=False,bake_anim_use_all_bones=True,
  bake_anim_simplify_factor=0.,bake_anim_force_startend_keying=True,
  axis_forward='-Y',axis_up='Z',mesh_smooth_type='FACE',path_mode='STRIP')
fbx('SK_ShadowWidow',True)
times={}
for ac in bpy.data.actions:
 if ac.name in ('SW_Robe_Running','SW_Robe_Walking','SW_Invocation'):continue
 a.animation_data.action=None
 for pb in a.pose.bones:pb.matrix_basis=Matrix.Identity(4)
 a.animation_data.action=ac;a.animation_data.action_slot=ac.slots[0]
 s.frame_start=0;s.frame_end=round(ac.frame_range[1]);s.frame_set(0)
 fbx('A_'+ac.name,False)
 times[ac.name]=s.frame_end
(r/'clips.json').write_text(json.dumps(times,indent=2))
print('UE_EXPORT',times,flush=True)
