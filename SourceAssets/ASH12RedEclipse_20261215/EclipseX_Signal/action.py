"""Editable empty-action assembly. Use the same game hand performance, main rig and motion clock."""
from pathlib import Path
import bpy,json,sys
from mathutils import Matrix,Vector
root=Path(__file__).resolve().parents[3]
S=root/'SourceAssets'
W=root/'Work/ASH12EclipseX_Signal_20261215'
P=Path(sys.argv[sys.argv.index('--')+1])
bpy.ops.wm.open_mainfile(filepath=str(S/'ASH12RightEdgeCharge20260919/ASH12_RightEdgeCharge_Editable.blend'),load_ui=False)
sc=bpy.context.scene
long_mag='--long-mag' in sys.argv
rig=sc.objects['SK_M4_Infima']
F=Matrix(json.loads((S/'ASH12UniversalAttachments20260919/authoring_inputs.json').read_text())['rail_frame'])
sc.objects['ASH12_Export'].hide_render=True
sc.objects['ASH12_Export'].hide_set(True)
rig.hide_set(True)
# Offline equivalent of the local animation layer. Work in the same contact frame
# as the game, but keep all original clips and bone translations intact.
import math
from mathutils import Quaternion
joints=['thumb_01_l','hand_r','index_01_r','index_02_r','middle_01_r','middle_02_r','thumb_01_r','thumb_02_r','ring_01_r','ring_02_r']
bones=rig.pose.bones
rest=rig.data.bones
slider0=F.inverted()@rest['WPN_ChargingHandle'].head_local
def mask(lo,hi,d):
 t=max(0.,min(1.,(d-lo)/(hi-lo)));return 1.-t*t*(3.-2.*t)
def overlay():
 frame=bones['WPN_root'].matrix@rest['WPN_root'].matrix_local.inverted()@F
 inv=frame.inverted()
 rot=frame.to_quaternion()
 M={b.name:b.matrix.copy() for b in bones if b.name in joints or b.name in ['WPN_ChargingHandle','thumb_03_l','hand_l','index_03_r','middle_03_r','thumb_03_r','ring_03_r']}
 local={n:bones[n].matrix_basis.to_quaternion() for n in joints}
 def pt(n):return (inv@M[n].translation)*1000
 def turn(a,b,target,w,cap):
  if w<.001:return
  start=M[a].translation
  src=M[b].translation-start
  dst=frame@(Vector(target)*.001)-start
  if min(src.length,dst.length)<.000001:return
  rot=src.rotation_difference(dst)
  if rot.angle<.00001:return
  rot=Quaternion().slerp(rot,w*min(1.,math.radians(cap)/rot.angle))
  # Rotate around the joint origin, updating descendants in current pose space.
  world=Matrix.Translation(start)@rot.to_matrix().to_4x4()@Matrix.Translation(-start)
  basis=M[a].to_quaternion()
  local[a]=(local[a]@basis.inverted()@rot@basis).normalized()
  for n in M:
   if n==a or a in [p.name for p in bones[n].parent_recursive]:M[n]=world@M[n]
 err=max((pt('hand_l')-Vector((258.05,43.49,-155.54))).length,(pt('thumb_03_l')-Vector((332.17,11.95,-86.76))).length)
 turn('thumb_01_l','thumb_03_l',(339.6,33.8,-86.8),mask(4.2,22.5,err),22)
 offset=pt('WPN_ChargingHandle')-slider0*1000
 err=max((pt('hand_r')-offset-Vector((179.2,-81.6,-102.1))).length,(pt('index_01_r')-offset-Vector((201.6,-10.1,-39.7))).length)
 w=mask(4.5,41.5,err)
 c=offset+Vector((220.8,-27.2,-39.5))
 for a,b,delta,cap in [
   ('hand_r','index_01_r',(-19.2,-8.6,16.6),20),
   ('index_01_r','index_02_r',(9.8,-10,-7.4),45),
   ('index_02_r','index_03_r',(7.5,-12.3,-31),44),
   ('middle_01_r','middle_02_r',(20.3,-11.3,-9.4),42),
   ('middle_02_r','middle_03_r',(17.8,-13.5,-33.5),40),
   ('ring_01_r','ring_02_r',(34.7,-25.4,-14.9),27),
   ('ring_02_r','ring_03_r',(31,-23.7,-36.2),27),
   ('thumb_01_r','thumb_02_r',(-19.2,-16.4,-20.4),52),
   ('thumb_02_r','thumb_03_r',(-7.5,-9.6,1.9),48)]:
  turn(a,b,c+Vector(delta),w,cap)
 return local
samples=[]
for tick in range(397):
 sc.frame_set(tick//2,subframe=.5*(tick%2))
 samples.append(overlay())
new=rig.animation_data.action.copy();new.name='Eclipse Signal • Right Edge'
rig.animation_data.action=new;rig.animation_data.action_slot=new.slots[0]
for i,values in enumerate(samples):
 for name,q in values.items():
  if i and q.dot(samples[i-1][name])<0:q.negate()
  bone=bones[name];bone.rotation_mode='QUATERNION'
  bone.rotation_quaternion=q;bone.keyframe_insert('rotation_quaternion',frame=i*.5)
for layer in new.layers:
 for strip in layer.strips:
  for bag in strip.channelbags:
   for curve in bag.fcurves:
    if any('"'+n+'"' in curve.data_path for n in joints):
     for k in curve.keyframe_points:k.interpolation='LINEAR'

with bpy.data.libraries.load(str(W/'Package/EclipseSignal.blend'),link=False) as (src,dst):
 dst.objects=[n for n in src.objects if n[:2].isdigit() and int(n[:2])<=12 or n.startswith('Label ')]
selected=[ob for ob in dst.objects if ob and not (long_mag and ob.name.startswith('09  '))]
if long_mag:
 with bpy.data.libraries.load(str(P.parent/'Solar/EclipseX_Long.blend'),link=False) as (lib,items):
  items.objects=['SM_ASH12_EclipseX_Long']
 cell=items.objects[0]
 cell['atlas']='C_Trim'
 cell.vertex_groups.clear()
 cell.vertex_groups.new(name='WPN_SOCKET_Magazine').add(list(range(len(cell.data.vertices))),1.,'REPLACE')
 cell.modifiers.clear()
 cell.modifiers.new('Animated cell','ARMATURE').object=rig
 selected.append(cell)
col=bpy.data.collections.new('ECLIPSE-X   |   Solar motion')
sc.collection.children.link(col)
for ob in selected:
 if ob is None:continue
 if ob.type=='MESH' and ob.get('atlas'):
  col.objects.link(ob)
  ob.parent=rig
  ob.matrix_parent_inverse=Matrix.Identity(4);ob.matrix_basis=F
  ob.hide_render=False;ob.hide_viewport=False
  for mod in ob.modifiers:
   if mod.type=='ARMATURE':mod.object=rig
  for mat in ob.data.materials:
   if mat and mat.node_tree:
    for node in mat.node_tree.nodes:
     if node.type=='TEX_IMAGE' and node.image and 'BaseColor' in node.image.name:
      mat.node_tree.nodes.active=node
  if ob.data.shape_keys:
   for key in list(ob.data.shape_keys.key_blocks)[1:]:key.value=0
 elif ob.type=='FONT':
  col.objects.link(ob)
  ob.constraints.clear()
  ob.matrix_basis=F@ob.matrix_basis
  bind=ob.constraints.new('CHILD_OF')
  bind.target=rig;bind.subtarget='WPN_root';bind.inverse_matrix=rig.data.bones['WPN_root'].matrix_local.inverted()
sc.render.fps=60
sc.frame_start=0;sc.frame_end=198
sc.sync_mode='AUDIO_SYNC'
sc.frame_set(147)
for label,t in [('Magazine out',.36),('Insert',1.56),('Seat',1.86),('Pull',2.34),('Hold',2.54),('Release',2.60),('Return',2.65)]:
 sc.timeline_markers.new(label,frame=round(t*60))
score=sc.sequence_editor_create().strips.new_sound('ASH-12   •   five contacts',str(P/'Audio/ASH12_ReloadEmpty.wav'),1,0)
score.sound.pack()
# Open on the animated side with room for the hand, in the same pose as the original action file.
pose=rig.matrix_world @ rig.pose.bones['WPN_root'].matrix @ rig.data.bones['WPN_root'].matrix_local.inverted() @ F
focus=pose@Vector((.117,-.022,-.062))
view=(pose.to_quaternion()@Vector((.31,.98,-.31))).to_track_quat('-Z','Y')
for screen in bpy.data.screens:
 for area in screen.areas:
  if area.type=='VIEW_3D':
   space=area.spaces.active
   space.overlay.show_overlays=False
   space.shading.type='SOLID';space.shading.color_type='TEXTURE'
   space.clip_start=.002
   space.region_3d.view_location=focus;space.region_3d.view_distance=.56;space.region_3d.view_rotation=view
   space.region_3d.view_perspective='PERSP'
bpy.ops.object.select_all(action='DESELECT')
# Keep the project's linked source rig resolvable when the author file is on F:.
for lib in bpy.data.libraries:
 if lib.filepath.startswith('//') and not lib.parent:
  lib.filepath=bpy.path.abspath(lib.filepath)
for im in bpy.data.images:
 if not im.packed_file and im.filepath.startswith('//') and not im.library:
  im.filepath=bpy.path.abspath(im.filepath)
bpy.context.preferences.filepaths.save_version=0
name='EclipseSignal_ReloadLong.blend' if long_mag else 'EclipseSignal_Reload.blend'
bpy.ops.wm.save_as_mainfile(filepath=str(W/'Package'/name),compress=True,relative_remap=False)
