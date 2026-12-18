"""Studio presentation only, no changes to the artist's 191 master."""
from pathlib import Path
import bpy,sys,json
from mathutils import Matrix, Vector
t=Path(__file__).resolve().parent
batch=Path(t.parent.name)/t.name
prod=Path('F:/FPSGAMEData/ArtProduction')/batch
review=Path('F:/FPSGAMEData/ArtReviews')/batch
kit=prod.parents[1]/'QBZ191ArgentFillet_20261217'
bpy.ops.wm.open_mainfile(filepath=str(kit/'Blend/QBZ191_Argent_R3_1.blend'),load_ui=False)
sc=bpy.context.scene
for ob in sc.objects:
 if ob.get('SOURCE_SLOT','') in ('21_STOCK','22_PAD','23_BEAM','24_STOCKCAP'):ob.hide_render=True
T=Matrix(json.loads((kit/'Inputs/base_pose.json').read_text())['T'])
with bpy.data.libraries.load(str(prod/'QBZ191_Skeleton_R2.blend'),link=False) as (lib,loaded):
 loaded.objects=[n for n in lib.objects if n.startswith('SKT_')]
stock=bpy.data.collections.new('QBZ-191 / Skeleton R2')
sc.collection.children.link(stock)
for ob in loaded.objects:
 stock.objects.link(ob)
 ob.matrix_world=T@ob.matrix_world
 ob.hide_render=False;ob.hide_viewport=False
prefs=bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type='OPTIX';prefs.get_devices()
for dev in prefs.devices:dev.use=dev.type=='OPTIX'
sc.cycles.device='GPU' if any(dev.type=='OPTIX' for dev in prefs.devices) else 'CPU'
sc.cycles.samples=25;sc.cycles.use_denoising=True;sc.render.resolution_percentage=100
for shot,key,width,ratio,shift in [('Mounted','04 • Three quarter',.977,.408,.035),('Junction','07 • Frame',.365,.557,.055)]:
 cam=bpy.data.objects[key];sc.camera=cam
 cam.data.ortho_scale=width
 cam.location+=T.to_3x3()@Vector((0,shift,0))
 sc.render.resolution_x=2600 if shot=='Mounted' else 2050;sc.render.resolution_y=round(sc.render.resolution_x*ratio)
 sc.render.filepath=str(review/(shot+'.png'))
 bpy.ops.render.render(write_still=True)
