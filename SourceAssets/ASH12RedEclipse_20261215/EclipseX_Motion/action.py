"""Editable empty-action assembly. Use the same game hand performance, main rig and motion clock."""
from pathlib import Path
import bpy,json,sys
from mathutils import Matrix,Vector
root=Path(__file__).resolve().parents[3]
S=root/'SourceAssets'
W=root/'Work/ASH12EclipseX_Motion_20261215'
P=Path(json.loads((W/'source.json').read_text())['source'])
bpy.ops.wm.open_mainfile(filepath=str(S/'ASH12RightEdgeCharge20260919/ASH12_RightEdgeCharge_Editable.blend'),load_ui=False)
sc=bpy.context.scene
long_mag='--long-mag' in sys.argv
rig=sc.objects['SK_M4_Infima']
F=Matrix(json.loads((S/'ASH12UniversalAttachments20260919/authoring_inputs.json').read_text())['rail_frame'])
sc.objects['ASH12_Export'].hide_render=True
sc.objects['ASH12_Export'].hide_set(True)
rig.hide_set(True)
with bpy.data.libraries.load(str(P/'EclipseMotion.blend'),link=False) as (src,dst):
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
name='EclipseMotion_ReloadLong.blend' if long_mag else 'EclipseMotion_Reload.blend'
bpy.ops.wm.save_as_mainfile(filepath=str(W/'Package'/name),compress=True,relative_remap=False)
