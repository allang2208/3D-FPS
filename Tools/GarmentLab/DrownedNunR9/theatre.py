"""R9 skinned performance with animated geometry. Offline review stage in metres."""
import sys,os,bpy,math
from pathlib import Path
from mathutils import Vector,Matrix
sys.path.insert(0,str(Path(__file__).parent))
from player import scene as sc,rig,activate,w,table,smooth
import numpy as np,json,random
from math import sin,cos,pi,tau
args=sys.argv[sys.argv.index('--')+1:]
sc.render.engine='CYCLES'
prefs=bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type='OPTIX';prefs.get_devices()
for dev in prefs.devices:dev.use=dev.type=='OPTIX'
if any(d.use for d in prefs.devices):sc.cycles.device='GPU'
sc.cycles.use_denoising=True;sc.cycles.max_bounces=5;sc.cycles.diffuse_bounces=2
sc.cycles.use_adaptive_sampling=True;sc.cycles.adaptive_threshold=.026
sc.render.image_settings.file_format='PNG';sc.render.resolution_percentage=100
sc.render.use_persistent_data=True;sc.render.film_transparent=False
sc.view_settings.view_transform='AgX';sc.view_settings.look='AgX - Medium High Contrast'
sc.view_settings.exposure=.08
sc.world=bpy.data.worlds.new('Grotto');sc.world.color=(.117,.157,.184)
def material(name,c,r,m=0.):
    mat=bpy.data.materials.new(name);mat.use_nodes=True
    p=mat.node_tree.nodes.get('Principled BSDF');p.inputs['Base Color'].default_value=(*c,1.)
    p.inputs['Roughness'].default_value=r;p.inputs['Metallic'].default_value=m;return mat,p
def point(o,target):o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
def area(name,loc,power,size,color,target=(0,0,1.1),shape='DISK'):
    d=bpy.data.lights.new(name,'AREA');d.energy=power;d.shape=shape;d.size=size;d.color=color
    o=bpy.data.objects.new(name,d);sc.collection.objects.link(o);o.location=loc;point(o,target)
    if shape=='RECTANGLE':d.size_y=size*.18
    if name in ('Gilding','Far fountain','Weir light','Spring','Skylight'):o.visible_glossy=False
    return o
area('Choir',(-1.98,-2.2,3.68),204,1.62,(1.,.903,.765))
area('Chapel',(1.7,-2.38,2.),83,2.2,(.62,.82,1.))
area('Spring',(.87,1.55,3.43),282,1.42,(.71,1.,1.))
area('Gilding',(-2.2,1.7,1.54),53,1.18,(1.,.75,.50))
area('Catchlight',(.22,-1.07,3.1),20,.8,(.77,.88,1.),(0,-.36,1.38),'RECTANGLE')
bpy.ops.mesh.primitive_plane_add(size=120,location=(0,0,.012))
pool=bpy.context.object
m,bs=material('Reflecting pool',(.017,.049,.058),.41,.21)
pool.data.materials.append(m);nt=m.node_tree
bump=nt.nodes.new('ShaderNodeBump');bump.inputs['Strength'].default_value=.28;bump.inputs['Distance'].default_value=.006
noise=nt.nodes.new('ShaderNodeTexNoise');noise.inputs['Scale'].default_value=11;noise.inputs['Detail'].default_value=3
coord=nt.nodes.new('ShaderNodeTexCoord');nt.links.new(coord.outputs['Object'],noise.inputs['Vector'])
nt.links.new(noise.outputs['Fac'],bump.inputs['Height']);nt.links.new(bump.outputs[0],bs.inputs['Normal'])
cam=bpy.data.objects.new('Gallery',bpy.data.cameras.new('85mm'));sc.collection.objects.link(cam);sc.camera=cam
cam.data.type='ORTHO'
def place(az,el,span,center,sz):
    cam.data.ortho_scale=span
    azi=math.radians(az);e=math.radians(el)
    cam.location=Vector(center)+Vector((sin(azi)*cos(e),-cos(azi)*cos(e),sin(e)))*5.
    point(cam,center);sc.render.resolution_x,sc.render.resolution_y=sz
def render(f):
    sc.render.filepath=str(f)
    bpy.ops.render.render(write_still=True)


lamp=area('Spring light',(0,-.37,1.45),1.65,.215,(.27,1.,.98),(0,-.08,1.69))
reflect=area('Skylight',(.1,-2.4,3.26),51,2.,(.71,.945,1.),(0,-1.42,.87),'RECTANGLE')
# Soft overcast reflection on the crown extending beyond the original pool.
glint=area('Far fountain',(-1.05,-5.6,5.45),235,3.0,(.73,1.,.977),(0,-5.,.52),'RECTANGLE')
backlight=area('Weir light',(1.7,-7.4,3.1),136,2.2,(.57,.9,.974),(.08,-6.4,1.15),'RECTANGLE')
for job in args[1:]:
    n,height,start,end,step,spp,key=job.split(',')
    height=int(height);sc.cycles.samples=int(spp)
    path=w/'Frames'/(key+n);path.mkdir(exist_ok=True,parents=True)
    for f in range(int(start),int(end),int(step)):
        activate(n,f+1);bpy.context.view_layer.update()
        if n=='Drive':
            drive=smooth((f-20)/18)*(1.-smooth((f-57)/30))
            place(-55.,9.,2.62+.29*drive,(0,-.156-.24*drive,.925),(round(height*1.08),height))
        if n=='Crescent':
            # Higher framing and extra lateral room as the front wraps around the caster.
            swing=smooth((f-31.)/53.)*(1.-smooth((f-97.)/46.))
            place(11.-6.*swing,16.+24.*swing,3.39+5.64*swing,(-.07*swing,-.19-1.32*swing,.945-.28*swing),(round(height*1.495),height))
        if n=='Votive':
            surge=smooth((f-86.)/101.)*(1.-smooth((f-209.)/34.))
            focus=smooth((f-97.)/91.)*(1.-smooth((f-208.)/35.))
            place(-59.+4.*surge,12.+8.75*surge,4.37+4.78*surge,(0,-.50-3.24*focus,1.04-.17*surge),(round(height*1.78),height))
        mr=rig.matrix_world@rig.pose.bones['chalice'].matrix
        lamp.location=mr@Vector((0,0,.36))
        lamp.data.energy=1.31+float(n=='Votive')*5.3*smooth((f-25)/40)*(1-smooth((f-95)/20))
        point(lamp,(0,0,1.72))
        render(path/('%04d.png'%f))
