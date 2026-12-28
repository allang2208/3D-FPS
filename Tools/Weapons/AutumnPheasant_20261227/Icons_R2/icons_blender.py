"""Render isolated side elevations from the actual 725 masters with the project's neutral shader."""
from pathlib import Path
import sys,math,json,os,bpy
from mathutils import Matrix,Vector
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from paths725icons import *
helper=ROOT/'skills/_shared/ue5-weapon-workflow/scripts'
if not (helper/'apply_modification_icon_grayscale.py').exists():
    helper=Path.home()/'.codex/skills/ue5-weapon-workflow/scripts'
sys.path.insert(0,str(helper))
from apply_modification_icon_grayscale import apply_grayscale,neutral_output
stock=ART/'Stock_R1/Source/725_Rears.blend'
base=ART/'R6/AutumnPheasant.blend'
profile=read(ART/'Short_R1/Source/variant.json')
bpy.ops.wm.open_mainfile(filepath=str(stock),load_ui=False)
bpy.context.preferences.filepaths.save_version=0
bpy.context.preferences.filepaths.save_version=0
old=bpy.context.scene
groups={k:[] for k in ('barrel_false','barrel_725_short_barrel','stock_false','stock_725_xuanyu','stock_725_stockless')}
for o in list(old.objects):
    if o.type!='MESH':continue
    var=o.get('APX2_rear')
    if var=='xuanyu':key='stock_725_xuanyu'
    elif var in ('all common','725_stockless'):key='stock_725_stockless'
    else:continue
    o.animation_data_clear();o.hide_viewport=False;o.hide_set(False);o.hide_render=False
    groups[key].append(o)
bpy.context.view_layer.update()
dg=bpy.context.evaluated_depsgraph_get()
copies={}
for k,group in groups.items():
    copies[k]=[]
    for o in group:
        me=bpy.data.meshes.new_from_object(o.evaluated_get(dg),preserve_all_data_layers=True,depsgraph=dg)
        me.transform(o.matrix_world)
        copies[k].append((o.name,me))
with bpy.data.libraries.load(str(base),link=False) as (db,pieces):
    pieces.objects=[n for n in db.objects if n[:2] in ('01','03','04','05','06','07','08','09','10','12','21','22') and ' • ' in n]
for o in pieces.objects:
    if not o or o.type!='MESH':continue
    if o.get('joint')=='tag_stock_attach':
        copies['stock_false'].append((o.name,o.data.copy()))
    elif o.get('joint') in ('tag_barrel_attach','j_ejectortop','j_ejectorbottom'):
        copies['barrel_false'].append((o.name,o.data.copy()))
        short=o.data.copy()
        a,b=profile['rigid_tip'],profile['rigid_rear']
        for v in short.vertices:
            v.co.x+=profile['art_delta']*max(0,min(1,(b-v.co.x)/(b-a)))
        short.update()
        copies['barrel_725_short_barrel'].append((o.name,short))
scene=bpy.data.scenes.new('725 • Attachment silhouettes')
bpy.context.window.scene=scene
bpy.data.scenes.remove(old)
scene.world=bpy.data.worlds.new('Neutral gray studio')
scene.world.color=(.2,.2,.2)
scene.render.engine='CYCLES'
prefs=bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type='OPTIX';prefs.refresh_devices()
for d in prefs.devices:d.use=d.type=='OPTIX'
scene.cycles.device='GPU' if any(d.use for d in prefs.devices) else 'CPU'
scene.render.image_settings.file_format='PNG'
scene.render.image_settings.color_mode='RGBA';scene.render.image_settings.color_depth='8'
scene.render.resolution_percentage=100;scene.render.film_transparent=True
scene.render.resolution_x=scene.render.resolution_y=1024
scene.cycles.samples=48;scene.cycles.use_denoising=True;scene.cycles.max_bounces=6
scene.render.dither_intensity=0
scene.view_settings.view_transform='AgX';scene.view_settings.look='AgX - Medium High Contrast'
scene.view_settings.exposure=-.46
neutral_output(scene)
def area(label,where,watts,w,h):
    light=bpy.data.lights.new(label,'AREA');light.shape='RECTANGLE';light.size=w;light.size_y=h;light.energy=watts
    o=bpy.data.objects.new(label,light);scene.collection.objects.link(o)
    o.location=where;o.rotation_euler=(-Vector(where)).to_track_quat('-Z','Y').to_euler()
area('Long silver top',(-.26,-.36,.68),19.,1.38,.35)
area('Window',(-.61,-.67,.12),4.2,.43,.88)
area('Top rear rim',(.04,.26,.44),18.,1.05,.215)
area('Belly seam',(.1,-.17,-.45),6.2,.9,.064)
area('Edge',(.63,-.3,.12),7.4,.21,.57)
cam=bpy.data.objects.new('Orthographic • front left',bpy.data.cameras.new('725 Icon'))
scene.collection.objects.link(cam);scene.camera=cam
cam.data.clip_start=.001;cam.data.clip_end=10;cam.data.type='ORTHO';cam.data.ortho_scale=1
cam.location=(0,-2,0);cam.rotation_euler=(math.pi/2,0,0)
raw=OUT/'Raw';raw.mkdir(exist_ok=True)
author={'masters':[str(base),str(stock)],'profile':profile,'grayscale':str(helper),'camera':'-Y orthographic, +Z up, barrel to left','look':'AgX • Medium High Contrast','samples':48,'views':{}}
mounts={}
for k,rows in copies.items():
    group=bpy.data.collections.new(k);scene.collection.children.link(group)
    members=[]
    coord=[v.co for _,mesh in rows for v in mesh.vertices]
    low=Vector([min(p[j] for p in coord) for j in range(3)])
    high=Vector([max(p[j] for p in coord) for j in range(3)])
    centre=(low+high)*.5
    scale=.862/(high.x-low.x)
    if k=='barrel_false':barrel_scale=scale
    if k.startswith('barrel'):scale=barrel_scale
    # Common master length for both barrel views, no per-part roll or 2D mirror.
    pose=Matrix.Scale(scale,4)@Matrix.Translation(-centre)
    for name,m in rows:
        obj=bpy.data.objects.new(name,m);group.objects.link(obj)
        obj.matrix_world=pose;members.append(obj)
    mats=apply_grayscale(members)
    # The 725's lacquer includes a pale reflected coat. Keep the original
    # luminance texture, with a deeper grayscale toe for the walnut and rubber.
    for name in mats:
        mat=bpy.data.materials[name]
        if not mat.use_nodes:continue
        t=name.lower()
        for node in mat.node_tree.nodes:
            if node.type!='BSDF_PRINCIPLED':continue
            inp=node.inputs['Base Color']
            if not inp.is_linked:continue
            scale_node=inp.links[0].from_node
            if scale_node.type!='MATH' or scale_node.operation!='MULTIPLY_ADD':continue
            if 'walnut' in t:
                power=scale_node.inputs[0].links[0].from_node
                if power.type=='MATH' and power.operation=='POWER':power.inputs[1].default_value=.72
                scale_node.inputs[1].default_value=1.16;scale_node.inputs[2].default_value=.018
            elif any(x in t for x in ['twill','black chrome','rubber','recess','suede']):
                scale_node.inputs[1].default_value=.24;scale_node.inputs[2].default_value=.018
            elif 'graphite' in t or 'titanium' in t:
                scale_node.inputs[1].default_value=.387;scale_node.inputs[2].default_value=.064
    author['views'][k]=dict(names=[o.name for o in members],scale=scale,box=[list(low),list(high)],raster=1024)
    mounts[k]=group
    group.hide_render=True;group.hide_viewport=True
for k,group in mounts.items():
    group.hide_render=False;group.hide_viewport=False
    scene.render.filepath=str(raw/('ue_725_'+k+'.png'))
    bpy.context.view_layer.update()
    bpy.ops.render.render(write_still=True)
    group.hide_render=True;group.hide_viewport=True
mounts['stock_725_xuanyu'].hide_render=False;mounts['stock_725_xuanyu'].hide_viewport=False
scene.render.filepath='//Raw/ue_725_stock_725_xuanyu.png'
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'725_IconStudio.blend'),compress=True)
write(OUT/'cameras.json',author)
