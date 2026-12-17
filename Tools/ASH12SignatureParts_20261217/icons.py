"""Produce the four inventory textures from the same hand-authored props."""
from pathlib import Path
import sys,json
root=Path(__file__).resolve().parents[2]
work=root/'Work/ASH12SignatureParts_20261217'
out=work/'Icons'
(out/'FramedFirearms').mkdir(exist_ok=True,parents=True)
assets={'SM_ASH_Pad_EX_EX':'stock_ash12_eclipse_cheek','SM_ASH_Pad_RL_RL':'stock_ash12_roseline_cheek',
        'SM_ASH_Rose20':'magazine_ash12_roseline_magazine','SM_ASH_Rose30':'magazine_ash12_roseline_long_magazine'}
def texture(code):return 'ue_ash12_'+code+'.png'
(work/'icon_keys.json').write_text(json.dumps([texture(s) for s in assets.values()]))
if '--frame' in sys.argv:
 # Use the production frame generator without invoking its unrelated source project setup.
 import ast
 plate=root/'Tools/HK416HeavyHydraulic_20261214/step4_render_gunsmith_icon.py'
 tree=ast.parse(plate.read_text(encoding='utf-8-sig'))
 make=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='compose_medallion')
 ns=dict(REV=work,ICON_BASE=out,ICON_FRAMED=out/'FramedFirearms',TPL_LEGENDARY=root/'Content/ColdSteelData/AttachmentIcons20260913/FramedFirearms/ue_ash12_magazine_ash12_eclipse_magazine.png')
 exec(compile(ast.Module([make],type_ignores=[]),str(plate),'exec'),ns)
 for key in assets.values():
  ns.update(RAW_OUT=work/('raw_'+texture(key)),ICON_NAME=texture(key))
  ns['compose_medallion']()
else:
 import bpy
 from mathutils import Vector
 for name,key in assets.items():
  pad='Pad' in name
  bpy.ops.wm.open_mainfile(filepath=str(work/'Art'/('PadFamily.blend' if pad else 'RoseCells.blend')),load_ui=False)
  sc=bpy.context.scene
  for o in sc.objects:o.hide_render=o.name!=name
  ob=sc.objects[name]
  ob.hide_set(False);ob.hide_render=False
  center=sum((Vector(q) for q in ob.bound_box),Vector())/8.
  sc.world=bpy.data.worlds.new('Diffuse studio');sc.world.use_nodes=True
  sc.world.node_tree.nodes['Background'].inputs['Strength'].default_value=.34
  for i,(pos,power,size) in enumerate([((.09,.24,.32),4.,.23),((-.12,-.19,.23),7.,.21),((.15,.25,-.09),2.5,.27)]):
   L=bpy.data.lights.new('Card light','AREA');L.energy=power;L.size=size
   v=bpy.data.objects.new('Card light',L);sc.collection.objects.link(v);v.location=center+Vector(pos);v.rotation_euler=(center-v.location).to_track_quat('-Z','Y').to_euler()
  cam=bpy.data.objects.new('Card',bpy.data.cameras.new('Card'));sc.collection.objects.link(cam)
  cam.location=center+Vector((.34,1.,.46) if pad else (.38,1.,.115))
  cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler()
  cam.data.type='ORTHO';cam.data.ortho_scale=ob.dimensions.length*1.14;sc.camera=cam
  sc.render.engine='CYCLES';sc.cycles.samples=12;sc.cycles.use_denoising=True;sc.render.film_transparent=True
  sc.render.resolution_x=1254;sc.render.resolution_y=1254;sc.render.resolution_percentage=100
  sc.render.image_settings.file_format='PNG';sc.render.image_settings.color_mode='RGBA'
  sc.render.filepath=str(work/('raw_'+texture(key)))
  bpy.ops.render.render(write_still=True)
