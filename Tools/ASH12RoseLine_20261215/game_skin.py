"""Non-destructive game edition. Uncover the two existing right-hand decorative layers in the native action view."""
from pathlib import Path
import bpy,sys
root=Path(__file__).resolve().parents[2]
src=Path(sys.argv[sys.argv.index('--')+1])
folder=root/'Work/ASH12RoseLine_UE_20261215/Skin'
folder.mkdir(parents=True,exist_ok=True)
for label in ['ASH12_RoseLine_R3','ASH12_RoseLine_R3_Studio']:
 bpy.ops.wm.open_mainfile(filepath=str(src/(label+'.blend')),load_ui=False)
 sc=bpy.context.scene
 for key in ('15  Slider','15a  Shuttle'):
  ob=sc.objects[key]
  for vertex in ob.data.vertices:
   y=vertex.co.y
   t=min(1.,max(0.,(-y-.014)/.010))
   vertex.co.y-=.00515*t
  ob.data.update()
  ob['game_view']='Right profile • relief'
 parts=sc.objects['09  Cell'].users_collection[0]
 parts.name='02   |   REMOVABLE    /    Cell • Pillow • Tail'
 for name,part in [('09  Cell','Magazine'),('10  Tail','Stock'),('11  Pillow','CheekPad')]:
  ob=sc.objects[name]
  if ob.name not in parts.objects:
   parts.objects.link(ob)
   for col in list(ob.users_collection):
    if col!=parts:col.objects.unlink(ob)
  ob['RL_group']=part
 for image in bpy.data.images:
  if image.name.startswith('T_RL_') and not image.packed_file:
   image.filepath=bpy.path.abspath(image.filepath)
 bpy.context.preferences.filepaths.save_version=0
 bpy.ops.wm.save_as_mainfile(filepath=str(folder/(label+'.blend')),compress=True,relative_remap=False)
