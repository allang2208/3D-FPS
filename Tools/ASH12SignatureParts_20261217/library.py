"""Prepare an editable contact-space library plus four offset display instances."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from sources import *
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
sc.unit_settings.system='METRIC'
sc.unit_settings.scale_length=1.
sc.name='ASH-12  /  Signatures'
def coll(name):
 c=bpy.data.collections.new(name);sc.collection.children.link(c);return c
show=coll('01  ·  Signature parts')
fixed={code:coll(k) for code,k in [('OT','02  ·  Fit   /   Factory'),('EX','03  ·  Fit   /   Eclipse'),('RL','04  ·  Fit   /   RoseLine')]}
stored=coll('05  ·  Reload   /   Original pivot')
offsets={'SM_ASH_Pad_EX_EX':(.235,0,.145),'SM_ASH_Pad_RL_RL':(.246,0,.067),'SM_ASH_Rose20':(.245,0,.252),'SM_ASH_Rose30':(.398,0,.252)}
for name in ('RoseCells','PadFamily'):
 with bpy.data.libraries.load(str(pkg/(name+'.blend')),link=False) as (a,b):
  b.objects=[s for s in a.objects if s.startswith('SM_ASH_')]
 for o in b.objects:
  (fixed[o.name[-2:]] if 'Pad_' in o.name else stored).objects.link(o)
  o.hide_render=False;o.hide_viewport=False;o.hide_set(False)
  if o.name in offsets:
   copy=o.copy();show.objects.link(copy);copy.name='Display  /  '+o.name
   copy.location=offsets[o.name]
for c in list(fixed.values())+[stored]:
 c.hide_viewport=True;c.hide_render=True
for m in bpy.data.materials:
 if m.node_tree:
  for n in m.node_tree.nodes:
   if n.type=='TEX_IMAGE' and n.image and 'BaseColor' in n.image.name:m.node_tree.nodes.active=n
for im in bpy.data.images:
 if not im.library and not im.packed_file and im.filepath.startswith('//'):im.filepath=bpy.path.abspath(im.filepath)
for screen in bpy.data.screens:
 for area in screen.areas:
  if area.type=='VIEW_3D':
   sp=area.spaces.active;sp.overlay.show_overlays=False;sp.shading.type='SOLID';sp.shading.color_type='TEXTURE'
   sp.clip_start=.001;sp.clip_end=25
   sp.region_3d.view_location=Vector((.195,0,-.02))
   sp.region_3d.view_rotation=Vector((-.19,-1.,-.23)).to_track_quat('-Z','Y')
   sp.region_3d.view_distance=.44;sp.region_3d.view_perspective='ORTHO'
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(pkg/'ASH12_Signature_Parts.blend'),compress=True,relative_remap=False)
