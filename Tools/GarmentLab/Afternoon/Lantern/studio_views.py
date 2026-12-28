"""Compare the saved physical models using one camera rig. Nothing is saved to a blend."""
from pathlib import Path
import bpy,sys,os
from math import radians,cos,sin
from mathutils import Vector
job,res,samples,*shots=sys.argv[sys.argv.index('--')+1:]
out=Path(os.environ['AF_REVIEW'])/job
out.mkdir(exist_ok=True,parents=True)
sc=bpy.context.scene
sc.render.engine='CYCLES'
sc.cycles.samples=int(samples);sc.cycles.use_denoising=True;sc.cycles.max_bounces=6
sc.cycles.transparent_max_bounces=6
if os.environ.get('AF_DEVICE')=='OPTIX':
    pref=bpy.context.preferences.addons['cycles'].preferences
    pref.compute_device_type='OPTIX';pref.refresh_devices()
    if any(d.type=='OPTIX' for d in pref.devices):
        for d in pref.devices:d.use=d.type=='OPTIX'
        sc.cycles.device='GPU'
sc.view_settings.view_transform='AgX'
sc.view_settings.look='AgX - Medium High Contrast'
sc.render.resolution_x=sc.render.resolution_y=int(res)
sc.render.resolution_percentage=100
sc.render.image_settings.file_format='PNG'
sc.render.film_transparent=False
sc.render.use_compositing=False
def aim(ob,p):ob.rotation_euler=(Vector(p)-ob.location).to_track_quat('-Z','Y').to_euler()
def add(obj,p):
    ob=bpy.data.objects.new(obj.name,obj);sc.collection.objects.link(ob);ob.location=p
    return ob
for ob in sc.objects:
    if ob.type=='LIGHT':ob.hide_render=True
head=bpy.data.collections['Hood | head']
face=bpy.data.objects['Weather_sea']
w=bpy.data.worlds.new('Linen');sc.world=w;w.use_nodes=True
tree=w.node_tree;nt=tree.nodes;wire=tree.links.new
nt.clear()
lit=nt.new('ShaderNodeBackground');lit.inputs[0].default_value=(.50,.61,.79,1);lit.inputs[1].default_value=.60
bg=nt.new('ShaderNodeBackground');bg.inputs[0].default_value=(.85,.774,.708,1.);bg.inputs[1].default_value=1.32
mix=nt.new('ShaderNodeMixShader')
wire(nt.new('ShaderNodeLightPath').outputs['Is Camera Ray'],mix.inputs[0]);wire(lit.outputs[0],mix.inputs[1]);wire(bg.outputs[0],mix.inputs[2]);wire(mix.outputs[0],nt.new('ShaderNodeOutputWorld').inputs[0])
cam=add(bpy.data.cameras.new('Reference'),(0,0,0));sc.camera=cam
cam.data.type='ORTHO';cam.data.clip_start=.005
def light(name,pos,W,H,energy,col,reflection=False):
    lamp=bpy.data.lights.new(name,'AREA');lamp.energy=energy
    lamp.shape='RECTANGLE';lamp.size=W;lamp.size_y=H;lamp.color=col
    ob=add(lamp,pos);aim(ob,(0,-.038,1.57))
    ob.visible_glossy=reflection
    ob.visible_diffuse=not reflection
light('Window',(-.53,-.52,2.12),.46,.65,12.9,(1,.924,.85))
light('Silk',(.46,-.29,1.68),.24,.51,4.1,(.78,.88,1))
light('High edge',(-.18,.33,2.11),.44,.30,15.6,(.89,.92,1.))
light('Low bounce',(.02,-.44,1.22),.41,.29,1.08,(1,.805,.62))
light('Window left',(-.564,-.613,2.118),.204,.073,2.28,(.84,.92,1.),True)
light('Window right',(-.464,-.667,2.043),.211,.098,2.88,(.91,.969,1.),True)
light('Window rim',(.604,-.397,1.931),.067,.28,.89,(.59,.81,1.),True)
light('Brass edge',(-.57,-.213,1.56),.10,.62,.94,(1.,.83,.59),True)
moods={'calm':0,'joy':1,'rain':2,'aurora':3,'storm':4}
for shot in shots:
    whole=shot in ('portrait','travel','guards')
    for ob in bpy.data.collections['Traveler'].objects:
        if ob.type=='MESH':ob.hide_render=not whole
    yaw,tilt,span,target={
        'profile':(-83.,1.,.390,(0.,-.018,1.563)),
        'side':(-90.,1.,.390,(0.,-.018,1.563)),
        'oblique':(-49.,3.,.385,(0.,-.008,1.551)),
        'nap':(-24.,8.,.124,(-.048,-.127,1.651)),
        'paper':(-13.,-2.,.111,(.014,-.145,1.502)),
        'farbank':(83.,1.,.390,(0.,-.018,1.563)),
        'guards':(-23.,6.,.398,(.132,-.033,.18)),
        'portrait':(-20.,2.,.699,(0.,-.017,1.413)),
        'travel':(-15.,3.,1.94,(0.,0.,.875))
    }.get(shot,(-10.5,.2,.390,(0.,-.053,1.563)))
    face['Emotion']=moods.get(shot,0)
    if shot=='guards':
        light('Boot diffuse',(-.15,-.48,.46),.41,.56,6.2,(1.,.91,.80))
        shoe=bpy.data.objects['Boot diffuse'];aim(shoe,target)
    elif bpy.data.objects.get('Boot diffuse'):
        bpy.data.objects['Boot diffuse'].hide_render=True
    face.update_tag()
    sc.frame_set(27 if shot=='storm' else 53)
    bpy.context.view_layer.update()
    cam.data.ortho_scale=span
    ang=radians(yaw);e=radians(tilt)
    cam.location=Vector(target)+1.65*Vector((cos(e)*sin(ang),-cos(e)*cos(ang),sin(e)))
    aim(cam,target)
    sc.render.filepath=str(out/(shot+'.png'))
    print(shot,sc.cycles.device,face['Emotion'],flush=True)
    bpy.ops.render.render(write_still=True)
