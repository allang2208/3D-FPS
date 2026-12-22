"""Render the skinned R6 character using the authored actions. Falling water is a review effect."""
import sys,os,bpy,math
from pathlib import Path
from mathutils import Vector,Matrix
sys.path.insert(0,str(Path(__file__).parent))
from equip import scene as sc,rig,activate,w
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
    return o
area('Choir',(-1.98,-2.2,3.68),204,1.62,(1.,.903,.765))
area('Chapel',(1.7,-2.38,2.),83,2.2,(.62,.82,1.))
area('Spring',(.87,1.55,3.43),282,1.42,(.71,1.,1.))
area('Gilding',(-2.2,1.7,1.54),96,1.52,(1.,.75,.50))
area('Catchlight',(.22,-1.07,3.1),20,.8,(.77,.88,1.),(0,-.36,1.38),'RECTANGLE')
bpy.ops.mesh.primitive_plane_add(size=120,location=(0,0,.012))
pool=bpy.context.object
m,bs=material('Reflecting pool',(.016,.044,.052),.32,.36)
pool.data.materials.append(m);nt=m.node_tree
bump=nt.nodes.new('ShaderNodeBump');bump.inputs['Strength'].default_value=.28;bump.inputs['Distance'].default_value=.006
noise=nt.nodes.new('ShaderNodeTexNoise');noise.inputs['Scale'].default_value=11;noise.inputs['Detail'].default_value=3
coord=nt.nodes.new('ShaderNodeTexCoord');nt.links.new(coord.outputs['Object'],noise.inputs['Vector'])
nt.links.new(noise.outputs['Fac'],bump.inputs['Height']);nt.links.new(bump.outputs[0],bs.inputs['Normal'])
cam=bpy.data.objects.new('Gallery',bpy.data.cameras.new('85mm'));sc.collection.objects.link(cam);sc.camera=cam
cam.data.type='ORTHO'
# Thin ballistic jets and downstream droplets. A moving cup gives released particles initial velocity.
water,bs=material('Rills',(.518,.665,.67),.078,.23)
bs.inputs['Transmission Weight'].default_value=.68;bs.inputs['IOR'].default_value=1.333
bs.inputs['Emission Color'].default_value=(.085,.36,.33,1);bs.inputs['Emission Strength'].default_value=.046
jets=[];ripples=[]
def curve(name,r,count):
    data=bpy.data.curves.new(name,'CURVE');data.dimensions='3D';data.bevel_depth=r;data.bevel_resolution=2;data.resolution_u=1
    c=data.splines.new('POLY');c.points.add(count-1)
    o=bpy.data.objects.new(name,data);sc.collection.objects.link(o);data.materials.append(water);return c
for j in range(3):
    jets.append(curve('Rill',.0021,105))
    ripples.append([curve('Ripple',.00093,81) for _ in range(3)])
lamp=area('Reflection on hands',(0,-.37,1.45),1.78,.20,(.27,1.,.98),(0,-.08,1.69))
def streams(time,label):
    pb=rig.pose.bones['chalice'];mat=rig.matrix_world@pb.matrix
    lamp.location=mat@Vector((0,0,.342))
    for j,theta in enumerate([math.radians(q) for q in (-36.,12.,61.)]):
        r=.159/cos((theta+pi/8)%(pi/4)-pi/8)
        pt=mat@Vector((sin(theta)*r,-cos(theta)*r,.3175))
        d=mat.to_3x3()@Vector((sin(theta),-cos(theta),0.))
        for i,p in enumerate(jets[j].points):
            t=i/104.
            tm=.55*t
            wave=sin(2*pi*(time*4.-tm*4)+j*2.31)
            launch=.071*(1-math.exp(-tm*47)) if j==0 else .039*(1-math.exp(-tm*29))
            q=pt+d*(launch+.061*tm)
            q.z-=4.905*tm*tm
            q.x+=t*(.0026*wave+.003*sin(34*tm-2*pi*time*5+j))
            q.y+=t*.0021*sin(14*tm-2*pi*time*4+j)
            if label=='Move':q.y+=.026*t*t
            p.co=(*q,1)
            p.radius=(2.1*math.exp(-t*13)+.54+.29*wave+.65*(sin(4.*wave+tm*61))**6)*(1.-.23*t)
        for l,ripple in enumerate(ripples[j]):
            f=(time+l/3.)%1.
            for i,p in enumerate(ripple.points):
                ang=tau*i/80.;r=.011+.137*f
                p.co=(q.x+cos(ang)*r,q.y+sin(ang)*r,.01224,1.)
                p.radius=1.1*(1.-f)*(.59+.38*cos(ang*6+f))
def place(az,el,span,center,sz):
    cam.data.ortho_scale=span
    azi=math.radians(az);e=math.radians(el)
    cam.location=Vector(center)+Vector((sin(azi)*cos(e),-cos(azi)*cos(e),sin(e)))*5.
    point(cam,center);sc.render.resolution_x,sc.render.resolution_y=sz
def render(f):
    sc.render.filepath=str(f)
    bpy.ops.render.render(write_still=True)
for job in args[1:]:
    n,angle,height,start,end,step,spp=job.split(',')
    height=int(height);sc.cycles.samples=int(spp)
    if angle=='Front':place(7.,7.,2.146,(0,0,.945),(round(.76*height),height))
    if angle=='Walk':place(-38.,7.,2.18,(0,.055,.914),(round(.86*height),height))
    if angle=='Hands':place(7.,14.,.826,(0,-.316,1.248),(height,round(height*.836)))
    if angle=='Side':place(71.,10.,2.24,(0,.063,.934),(height,height))
    if angle=='Vessel':
        place(6.,13.,.493,(0,0,.168),(height,height))
        for ob in sc.objects:
            if ob.type=='MESH' and ob.name not in ('DN6_IrisChalice','DN6_Spring') and ob!=pool:ob.hide_render=True
        for c in bpy.data.objects:
            if c.type=='CURVE':c.hide_render=True
        rig.data.pose_position='REST';lamp.hide_render=True;pool.location.z=-.0005
    path=w/'Frames'/('R6'+n+angle);path.mkdir(exist_ok=True,parents=True)
    for f in range(int(start),int(end),int(step)):
        activate(n,f+1);bpy.context.view_layer.update()
        if angle!='Vessel':streams(f/60.,n)
        render(path/('%04d.png'%f))
