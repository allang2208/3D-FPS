"""Render the three 1x2 inventory assets directly from the shipped first LOD."""
import bpy, json, sys
from pathlib import Path
from mathutils import Vector
src=Path(sys.argv[sys.argv.index('--')+1])
def workspace(folder):
    root = folder.resolve()
    project = Path(__file__).resolve().parents[4]
    for data in (project/'Content', project/'SourceAssets', project/'Tools',
                 Path('F:/FPSGAMEData/ArtProduction/SourceAssets')):
        if root.is_relative_to(data.resolve()):
            raise ValueError('Select an empty, independent work directory')
    return root


out=workspace(src)/'Icons'
out.mkdir(parents=True,exist_ok=False)
variants=json.loads((Path(__file__).resolve().parents[1]/'bands.json').read_text(encoding='utf-8'))
bpy.ops.wm.open_mainfile(filepath=str(src/'WovenScroll.blend'), use_scripts=False)
sc=bpy.context.scene
for c in sc.collection.children:
    c.hide_render=c.hide_viewport=c.name!='LOD0'
bpy.context.view_layer.update()
scroll=bpy.data.collections['LOD0'].objects[0]
sc.render.engine='CYCLES'
sc.cycles.samples=112
sc.cycles.adaptive_threshold=.009
sc.cycles.use_denoising=True
sc.cycles.max_bounces=7
sc.render.resolution_x=512
sc.render.resolution_y=1024
sc.render.resolution_percentage=100
sc.render.film_transparent=True
sc.render.image_settings.file_format='PNG'
sc.render.image_settings.color_mode='RGBA'
sc.view_settings.view_transform='AgX'
try:
    sc.view_settings.look='AgX - Base Contrast'
except TypeError:
    sc.view_settings.look='None'
sc.view_settings.exposure=.06
sc.world=bpy.data.worlds.new('Skylight')
sc.world.use_nodes=True
env=sc.world.node_tree.nodes['Background']
env.inputs[0].default_value=(.75,.79,.86,1)
env.inputs[1].default_value=.19
focus=Vector((0,0,.12))
def point(ob):
    ob.rotation_euler=(focus-ob.location).to_track_quat('-Z','Y').to_euler()
def softbox(name,origin,power,w,h,tone):
    l=bpy.data.lights.new(name,'AREA')
    l.shape='RECTANGLE'
    l.size=w
    l.size_y=h
    l.energy=power
    l.color=tone
    obj=bpy.data.objects.new(name,l)
    sc.collection.objects.link(obj)
    obj.location=focus+Vector(origin)
    point(obj)
softbox('Key',(-.43,-.45,.45),10.4,.34,.51,(1,.95,.88))
softbox('Return',(.39,-.53,.04),4.65,.38,.52,(.84,.90,.98))
softbox('Parchment rim',(.24,.28,.43),8,.22,.44,(1,.88,.72))
lens=bpy.data.cameras.new('1x2')
lens.type='ORTHO'
lens.clip_start=.001
cam=bpy.data.objects.new('Inventory',lens)
sc.collection.objects.link(cam)
sc.camera=cam
cam.location=focus+Vector((.043,-1,.182))
point(cam)
rotation=cam.rotation_euler.to_quaternion()
for axis in [(1,0,0),(0,1,0)]:
    d=rotation@Vector(axis)
    p=[d.dot(scroll.matrix_world@v.co-focus) for v in scroll.data.vertices]
    cam.location+=d*((max(p)+min(p))*.5)
    if axis[1]:
        lens.ortho_scale=(max(p)-min(p))/.918
if {k:v['icon'] for k,v in variants.items()} != {'EnchantBlue':'magic_scroll_realistic_v1','DesignGold':'mod_blueprint_special','DesignRed':'mod_blueprint_legendary'}:
    raise ValueError("Unexpected source set")
for variant,spec in variants.items():
    scroll.data.materials[0]=bpy.data.materials['MI_'+variant]
    sc.render.filepath=str(out/(spec['icon']+'.png'))
    bpy.ops.render.render(write_still=True)
    print('INVENTORY_OUTPUT',sc.render.filepath,flush=True)
