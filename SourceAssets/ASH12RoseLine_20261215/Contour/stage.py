from pathlib import Path
import sys,bpy,math,os
sys.path.insert(0,str(Path(__file__).parent))
from source import *
sc=bpy.context.scene
P=WORK/'Package'
R=WORK/'Gallery'
P.mkdir(exist_ok=True,parents=True)
R.mkdir(exist_ok=True,parents=True)
bpy.context.preferences.filepaths.save_version=0
def clean():
 bpy.ops.wm.read_factory_settings(use_empty=True)
def coll(name,parent=None):
 c=bpy.data.collections.new(name);(parent or sc.collection).children.link(c);return c
def renderinit():
 global cam
 sc.render.engine='CYCLES';sc.cycles.samples=8
 sc.cycles.use_denoising=True;sc.cycles.max_bounces=3;sc.cycles.transparent_max_bounces=8
 pref=bpy.context.preferences.addons['cycles'].preferences
 try:
  pref.compute_device_type='OPTIX';pref.get_devices()
  for d in pref.devices:d.use=d.type=='OPTIX'
  if any(d.use for d in pref.devices):sc.cycles.device='GPU'
 except Exception as e:print(e)
 sc.render.resolution_percentage=100;sc.render.image_settings.file_format='PNG'
 sc.view_settings.view_transform='AgX'
 sc.view_settings.look='AgX - Medium High Contrast'
 sc.world=bpy.data.worlds.new('Gallery');sc.world.use_nodes=True
 sc.world.node_tree.nodes['Background'].inputs[0].default_value=(.18,.18,.20,1)
 sc.world.node_tree.nodes['Background'].inputs[1].default_value=.6
 cd=bpy.data.cameras.new('Portrait');cam=bpy.data.objects.new('Portrait',cd);sc.collection.objects.link(cam);sc.camera=cam;cd.type='ORTHO';cd.clip_start=.005
def pix(u,v,d=0):return Vector(((944-u)/1085,d/1000,(226-v)/1220))
def view(u=672,v=378,w=1344,h=756,scale=1,ray=(0,1,0),lookd=0):
 focus=pix(u,v,lookd)
 cam=sc.camera
 cam.location=focus+Vector(ray).normalized()*6.5
 cam.rotation_euler=(focus-cam.location).to_track_quat('-Z','Y').to_euler()
 cam.data.ortho_scale=w/1085
 sc.render.pixel_aspect_y=1.;sc.render.pixel_aspect_x=1220./1085 if abs(ray[2])<.12 else 1.;sc.render.resolution_x=int(w*scale);sc.render.resolution_y=int(h*scale)
def lamp(n,xyz,pow,dim,c=(1,1,1),target=(.19,0,-.11)):
 l=bpy.data.lights.new(n,'AREA');l.energy=pow;l.shape='RECTANGLE';l.size=dim[0];l.size_y=dim[1];l.color=c
 o=bpy.data.objects.new(n,l);sc.collection.objects.link(o);o.location=xyz;o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
def lighting():
 lamp('01 North softbox',(.21,.44,.78),15,(1.1,.32),(1,.98,.95))
 lamp('02 Frost rim',(-.23,-.4,.39),21,(.94,.18),(.8,.89,1))
 lamp('03 Strip',(.83,.31,.18),6,(.42,.14))
 lamp('04 Warm fill',(-.62,.18,.14),6,(.42,.32),(1,.9,.86))
 lamp('05 Bounce',(.0,.58,-.38),6,(.95,.28),(.92,.95,1))
 lamp('06 Reverse',(.05,-.56,-.08),8,(.86,.28))
def render(n,s=8):
 sc.cycles.samples=s;sc.render.filepath=str(R/(n+'.png'));bpy.ops.render.render(write_still=True)
def mat(n,col,m=.5,r=.43):
 t=bpy.data.materials.new(n);t.use_nodes=True;p=t.node_tree.nodes.get('Principled BSDF')
 p.inputs[0].default_value=(*col,1);p.inputs['Metallic'].default_value=m;p.inputs['Roughness'].default_value=r
 t.diffuse_color=(*col,1);t.metallic=m;t.roughness=r;return t
def init():
 for ob in list(bpy.context.scene.objects):bpy.data.objects.remove(ob,do_unlink=True)
 renderinit();lighting();view()
