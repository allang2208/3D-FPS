"""Render the actual LOD0 collection. Never rewrite the master file or generate catalog entries."""
import bpy
import sys
from math import radians
from mathutils import Vector, Quaternion
from pathlib import Path

args=sys.argv[sys.argv.index('--')+1:]
src,dest=map(Path,args[:2])
dest=dest.resolve()
if dest.is_relative_to(Path("F:/FPSGAMEData/ArtProduction/SourceAssets/Items/EngineeringMaterials").resolve()) or dest.is_relative_to(Path("F:/FPSGAMEData/Content").resolve()):
    raise ValueError("Use a separate output directory for candidates")
dest.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=str(src/'EngineeringMaterials.blend'))
sc=bpy.context.scene
for c in sc.collection.children:
    c.hide_render=c.hide_viewport=(c.name!='LOD0')
bpy.context.view_layer.update()
part=bpy.data.collections['LOD0'].objects[0]
sc.render.engine='CYCLES'
prefs=bpy.context.preferences.addons['cycles'].preferences
for backend in ['OPTIX','CUDA']:
    try:
        prefs.compute_device_type=backend
        prefs.get_devices()
        if not any(d.type==backend for d in prefs.devices):
            continue
        for d in prefs.devices:
            d.use=d.type==backend
        sc.cycles.device='GPU'
        break
    except Exception:
        sc.cycles.device='CPU'
sc.cycles.samples=88
sc.cycles.use_adaptive_sampling=True
sc.cycles.adaptive_threshold=.011
sc.cycles.use_denoising=True
sc.cycles.max_bounces=6
sc.render.resolution_percentage=100
sc.render.image_settings.file_format='PNG'
sc.render.image_settings.color_mode='RGB'
sc.view_settings.view_transform='AgX'
try:
    sc.view_settings.look='AgX - Base Contrast'
except TypeError:
    sc.view_settings.look='None'
sc.view_settings.exposure=.06
sc.world=bpy.data.worlds.new('Warm grey studio')
sc.world.use_nodes=True
sky=sc.world.node_tree.nodes['Background']
sky.inputs[0].default_value=(.72,.74,.79,1)
sky.inputs[1].default_value=.32
bpy.ops.mesh.primitive_plane_add(size=32,location=(0,0,-.00005))
floor=bpy.context.object
paper=bpy.data.materials.new('Studio paper')
paper.use_nodes=True
bs=paper.node_tree.nodes['Principled BSDF']
bs.inputs['Base Color'].default_value=(.49,.455,.42,1)
bs.inputs['Roughness'].default_value=.95
floor.data.materials.append(paper)
camera=bpy.data.cameras.new('Review lens')
cam=bpy.data.objects.new('Camera',camera)
sc.collection.objects.link(cam)
sc.camera=cam
camera.clip_start=.01
target=Vector((0,0,.064))
def aim(o,p):
    o.rotation_euler=(p-o.location).to_track_quat('-Z','Y').to_euler()
def light(name,loc,energy,w,h,color):
    lamp=bpy.data.lights.new(name,'AREA')
    obj=bpy.data.objects.new(name,lamp)
    sc.collection.objects.link(obj)
    obj.location=loc
    aim(obj,target)
    lamp.shape='RECTANGLE'
    lamp.size=w
    lamp.size_y=h
    lamp.energy=energy
    lamp.color=color
    return obj
key=light('Linen raking key',(-.54,-.62,.77),22,.59,.49,(1,.95,.88))
fill=light('Soft front fill',(.56,-.34,.36),7,.58,.65,(.84,.90,.98))
rim=light('Hide edges',(.32,.69,.63),18,.69,.31,(1,.88,.72))
def draw(name,width,height):
    sc.render.resolution_x=width
    sc.render.resolution_y=height
    output = dest/(name+'.png')
    if output.exists() or output.is_symlink():
        raise FileExistsError(output)
    sc.render.filepath=str(output)
    bpy.ops.render.render(write_still=True)
    print('REVIEW_IMAGE',sc.render.filepath,flush=True)
camera.type='PERSP'
camera.lens=95
cam.location=target+Vector((.53,-1,.485)).normalized()*1.018
aim(cam,Vector((0,0,.056)))
if 'icon' in args[2:]:
    floor.hide_render=True
    sc.render.film_transparent=True
    sc.render.image_settings.color_mode='RGBA'
    camera.type='ORTHO'
    cam.location=target+Vector((.54,-1,.57))
    aim(cam,target)
    sky.inputs[1].default_value=.18
    for lamp,power in [(key,15),(fill,4.2),(rim,10)]:
        lamp.data.energy=power
    basis=cam.rotation_euler.to_quaternion()
    spans=[]
    for unit in [(1,0,0),(0,1,0)]:
        axis=basis @ Vector(unit)
        values=[axis.dot(part.matrix_world @ v.co - target) for v in part.data.vertices]
        cam.location+=axis*((min(values)+max(values))*.5)
        spans.append(max(values)-min(values))
    camera.ortho_scale=max(spans)/.928
    draw('engineering_materials',512,512)
    sys.exit(0)
if 'raking' in args[2:]:
    # Lower ambient bounce to show the creases of the physical fold, without asset edits.
    sky.inputs[1].default_value=.115
    key.location=(-.66,-.48,.56)
    fill.location=(.62,-.46,.35)
    rim.location=(.34,.65,.48)
    for lamp,power,w,h in [(key,14,.43,.30),(fill,3.6,.44,.65),(rim,8,.51,.27)]:
        aim(lamp,target)
        lamp.data.energy=power
        lamp.data.size=w
        lamp.data.size_y=h
    cam.location=target+Vector((.59,-1,.411)).normalized()*1.03
    aim(cam,Vector((0,0,.056)))
    draw('EngineeringMaterials_03',1760,1248)
    sys.exit(0)
draw('EngineeringMaterials_01',1600,1184)

# Straight-on views at one projection scale, independent objects sharing the very same mesh.
camera.type='ORTHO'
camera.ortho_scale=.897
cam.location=(0,0,1.7)
cam.rotation_euler=(0,0,0)
for j in (0,1,2):
    prop=part if j==0 else bpy.data.objects.new('Plate '+str(j),part.data)
    if j>0:
        sc.collection.objects.link(prop)
    rot=Quaternion((1,0,0),radians(-90)) if j!=2 else Quaternion()
    if j==1:
        rot=rot @ Quaternion((0,0,1),radians(-90))
    prop.rotation_mode='QUATERNION'
    prop.rotation_quaternion=rot
    prop.location=Vector(((j-1)*.295,0,.127 if j!=2 else 0))-rot@Vector((0,0,.066 if j!=2 else 0))
key.location=(-.28,.74,1.25)
fill.location=(.34,-.79,1.19)
rim.location=(.1,.04,1.6)
for i,power in [(key,49),(fill,24),(rim,8)]:
    aim(i,target)
    i.data.energy=power
    i.data.size=1.15
    i.data.size_y=.78
draw('EngineeringMaterials_02',2160,742)
