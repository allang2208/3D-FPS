"""Review the actual production FBX assembly against the original Game_R2 725 bridge."""
import bpy,sys
from pathlib import Path
from mathutils import Vector, Matrix
import json,os,math
here=Path(__file__).resolve().parent
w=here.parents[3]/'Work/HX10_Stepped_20261228'
art=Path(os.environ.get('FPS_ART_WEAPONS','F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons'))
r4=art/'Holographic_20261223/CAD_R4_20261228/HX10_R4_Study.blend'
key=next(k for k,d in json.loads((w/'plan.json').read_text()).items() if '725__0' in d.get('cases',[])) if (w/'Input_assembly.json').exists() else 'Picatinny_R5'
bpy.ops.wm.open_mainfile(filepath=str(r4),load_ui=False)
sc=bpy.context.scene
for ob in list(sc.objects):
    if ob.type=='MESH':
        if ob.name.startswith('725 rail'):
            ob.hide_render=False;ob.hide_viewport=False
        else:ob.hide_render=True
with bpy.data.libraries.load(str(w/'HX10_R5_Fitted.blend'),link=False) as (a,b):
    b.objects=['SM_HX10_'+key+'_LOD0']
ob=b.objects[0]
sc.collection.objects.link(ob);ob.hide_render=False;ob.hide_viewport=False
ob.matrix_world=Matrix.Diagonal((-1000,-1000,1000,1))
sc.render.engine='CYCLES';sc.cycles.device='CPU';sc.cycles.samples=15
sc.render.film_transparent=False
sc.world.node_tree.nodes.get('Background').inputs[0].default_value=(.85,.91,1.,1)
sc.world.node_tree.nodes.get('Background').inputs[1].default_value=1.1
sc.view_settings.exposure=.12
sc.render.resolution_x=1750;sc.render.resolution_y=945
cam=sc.camera;cam.data.type='ORTHO'
for tag,direction,width,target in [('725_side',(0,-1,0),183,(5,0,25.8)),('725_rear',(.52,-1,.32),191,(6,0,25))]:
    d=Vector(direction).normalized()
    cam.data.ortho_scale=width;cam.location=Vector(target)+420*d;cam.rotation_euler=(-d).to_track_quat('-Z','Y').to_euler()
    sc.render.filepath=str(w/(tag+'.png'))
    bpy.ops.render.render(write_still=True)
