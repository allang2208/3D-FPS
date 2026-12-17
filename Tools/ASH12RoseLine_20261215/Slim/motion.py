"""Editable animation on the user's existing ASH source rig; no change to the shared action library."""
import sys,bpy,json,numpy as np
from pathlib import Path
from mathutils import Vector,Matrix,Quaternion
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'Contact'))
from live_source import D,S,sc,r,ob,F,ref
work=D/'Work/ASH12RoseLine_Slim_20261217'
motion=json.loads((Path('F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/ASH12RoseLine_20261215/Contact_20261216/posekeys.json')).read_text())
for q in sc.objects:
 if q.type=='MESH':
  q.hide_render=q!=ob
  if q.name in bpy.context.view_layer.objects:q.hide_set(q!=ob)
ob.hide_viewport=False;ob.hide_render=False;ob.hide_set(False)
r.hide_set(True)
act=r.animation_data.action.copy()
act.name='ROSELINE   |   Slim 08 • Empty • Arc'
r.animation_data.action=act;r.animation_data.action_slot=act.slots[0]
last={}
for tick in sorted(map(int,motion)):
 for name,data in motion[str(tick)].items():
  b=r.pose.bones[name]
  v=Quaternion(data)
  if name in last and last[name].dot(v)<0:v.negate()
  b.rotation_mode='QUATERNION';b.rotation_quaternion=v
  b.keyframe_insert('rotation_quaternion',frame=tick/2)
  last[name]=v
for layer in act.layers:
 for strip in layer.strips:
  for bag in strip.channelbags:
   for fc in bag.fcurves:
    if any('"'+name+'"' in fc.data_path for name in last):
     for p in fc.keyframe_points:
      if 0<=p.co.x<=198:p.interpolation='LINEAR'
with bpy.data.libraries.load(str((work/'Package/ASH12_RoseLine_Slim.blend')),link=False) as (lib,out):
 out.objects=[n for n in lib.objects if (n[:2].isdigit() and 1<=int(n[:2])<=16) or n.startswith('RL   •')]
collection=bpy.data.collections.new('ROSELINE • Slim 08');sc.collection.children.link(collection)
for o in out.objects:
 if o.type=='MESH' and o.get('atlas'):
  collection.objects.link(o)
  o.parent=r;o.matrix_parent_inverse=Matrix.Identity(4);o.matrix_basis=F
  for md in o.modifiers:
   if md.type=='ARMATURE':md.object=r
  for m in o.data.materials:
   if m and m.node_tree:
    for node in m.node_tree.nodes:
     if node.type=='TEX_IMAGE' and node.image and 'BaseColor' in node.image.name:m.node_tree.nodes.active=node
 elif o.type=='FONT':
  collection.objects.link(o);o.constraints.clear();o.matrix_basis=F@o.matrix_basis
  co=o.constraints.new('CHILD_OF');co.target=r;co.subtarget='WPN_root';co.inverse_matrix=r.data.bones['WPN_root'].matrix_local.inverted()
sc.render.fps=60;sc.frame_start=0;sc.frame_end=198
for label,t in [('Open',8),('Shape',14),('Close',18),('Separation',24),('Carry',65),('Place',110),('Approach',134),('Contact',141),('Follow',146),('Hold',153),('Release',156),('Clear',161),('Return',170)]:
 sc.timeline_markers.new(label,frame=t)
sc.timeline_markers.new('Finish • settle',frame=194)
sc.frame_set(18)
world=ref(18).inverted()
for s in bpy.data.screens:
 for area in s.areas:
  if area.type=='VIEW_3D':
   sp=area.spaces.active;sp.overlay.show_overlays=False;sp.shading.type='SOLID';sp.shading.color_type='TEXTURE'
   sp.clip_start=.001;sp.clip_end=50;sp.region_3d.view_distance=.325
   sp.region_3d.view_location=world@Vector((-.041,-.02,-.245))
   sp.region_3d.view_rotation=(world.to_quaternion()@Vector((-.39,1,-.23))).to_track_quat('-Z','Y')
   sp.region_3d.view_perspective='ORTHO'
for l in bpy.data.libraries:
 if l.filepath.startswith('//') and not l.parent:l.filepath=bpy.path.abspath(l.filepath)
for im in bpy.data.images:
 if not im.packed_file and im.filepath.startswith('//') and not im.library:im.filepath=bpy.path.abspath(im.filepath)
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(work/'Package/ASH12_RoseLine_Slim_Empty.blend'),compress=True,relative_remap=False)
