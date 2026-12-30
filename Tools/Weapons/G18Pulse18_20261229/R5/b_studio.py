"""Cycles product studio using only the saved P18 model, with a camera-relative sweep."""
from pathlib import Path
import sys,math,os,bpy
from mathutils import Vector,Matrix
sys.path.insert(0,str(Path(__file__).parent))
from paths import WORK,DEST,REVIEW
args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
draft='draft' in args
folder=WORK if draft else REVIEW
folder.mkdir(exist_ok=True,parents=True)
model=DEST/'P18_Finish.blend'
bpy.ops.wm.open_mainfile(filepath=str(model),load_ui=False)
sc=bpy.context.scene
from studio_finish import layer
layer(sc)
def ref(x,y,d=0):return Vector(((x-823.5)*.000218,-d*.000218,(300-y)*.000218))
def area(name,pos,aim,energy,width,height,c):
    a=bpy.data.lights.new(name,'AREA');a.energy=energy;a.shape='RECTANGLE';a.size=width;a.size_y=height;a.color=c
    o=bpy.data.objects.new(name,a);sc.collection.objects.link(o);o.location=Vector(pos)
    o.rotation_euler=(Vector(aim)-o.location).to_track_quat('-Z','Y').to_euler();return o
def aim(cam,center,delta,angle):
    cam.location=center+Vector(delta)
    cam.rotation_euler=((center-cam.location).to_track_quat('-Z','Y').to_matrix()@Matrix.Rotation(math.radians(angle),3,'Z')).to_euler()
cam=bpy.data.cameras.new('P18 Studio');camera=bpy.data.objects.new('P18 Studio',cam)
sc.collection.objects.link(camera);sc.camera=camera
cam.sensor_fit='HORIZONTAL';cam.sensor_width=36.;cam.clip_start=.003;cam.clip_end=20.
sc.world=bpy.data.worlds.new('Neutral studio')
sc.world.use_nodes=True;nt=sc.world.node_tree
env=nt.nodes.new('ShaderNodeTexEnvironment')
env.image=bpy.data.images.load(str(Path(bpy.utils.system_resource('DATAFILES'))/'studiolights/world/studio.exr'))
nt.links.new(env.outputs[0],nt.nodes.get('Background').inputs[0]);nt.nodes.get('Background').inputs[1].default_value=.185
area('Upper diffused strip',(-.11,-.195,.245),(-.037,0,.032),1.32,.39,.093,(1,.97,.918))
area('Long silver horizon',(.004,.065,.212),(-.036,0,.03),3.15,.335,.055,(.934,.968,1))
area('Left feather',(-.283,-.06,.066),(-.128,0,.014),.51,.086,.22,(.99,.95,.905))
area('Back edge',(.20,.04,.05),(.052,0,-.01),.69,.065,.25,(.86,.90,.97))
area('Low bounce',(-.065,-.146,-.251),(-.03,0,-.03),.24,.32,.12,(.81,.881,.99))
area('Silk',(.165,-.285,.043),(.035,0,-.035),.27,.155,.28,(1,.972,.94))
area('Card behind camera',(-.07,-.412,.022),(-.04,0,0),.147,.514,.186,(1,.964,.935))
area('Raised punch',(-.169,-.064,.147),(-.071,0,-.016),.112,.056,.158,(.944,.968,1.0))
area('Edge kicker',(.031,.014,.201),(.036,-.009,.022),.65,.222,.029,(.98,.958,.931))
# Long strip reflection for the clear-coated slide, oriented above the camera line.
area('Long gloss strip',(-.057,-.32,.086),(-.031,0,.021),.105,.376,.028,(.975,.993,1))
area('Narrow side card',(.090,-.215,-.074),(.038,0,.011),.038,.045,.178,(1,.966,.907))
# Background is an emissive-only plane in the camera's frame, invisible to non-camera paths.
bpy.ops.mesh.primitive_plane_add(size=1)
sweep=bpy.context.object;sweep.name='Charcoal cyclorama';sweep.parent=camera
for attr in ('diffuse','glossy','transmission','volume_scatter','shadow'):setattr(sweep,'visible_'+attr,False)
sm=bpy.data.materials.new('Seamless graphite');sm.use_nodes=True;nt=sm.node_tree
nt.nodes.clear();new=nt.nodes.new;link=nt.links.new
tex=new('ShaderNodeTexCoord')
dist=new('ShaderNodeVectorMath');dist.operation='DISTANCE';dist.inputs[1].default_value=(.49,.54,0);link(tex.outputs['UV'],dist.inputs[0])
r=new('ShaderNodeValToRGB');r.color_ramp.interpolation='EASE'
r.color_ramp.elements[0].position=.05;r.color_ramp.elements[0].color=(.075,.081,.087,1)
r.color_ramp.elements[1].position=.69;r.color_ramp.elements[1].color=(.041,.044,.047,1)
link(dist.outputs['Value'],r.inputs[0]);em=new('ShaderNodeEmission');link(r.outputs[0],em.inputs[0]);link(em.outputs[0],new('ShaderNodeOutputMaterial').inputs['Surface'])
sweep.data.materials.append(sm)
sc.render.engine='CYCLES'
sc.cycles.device='CPU';sc.render.threads_mode='FIXED';sc.render.threads=12
if 'gpu' in args:
    prefs=bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type='OPTIX';prefs.get_devices()
    for dev in prefs.devices:dev.use=dev.type=='OPTIX'
    if any(d.use for d in prefs.devices):sc.cycles.device='GPU'
sc.cycles.use_denoising=True;sc.cycles.denoiser='OPENIMAGEDENOISE';sc.cycles.denoising_use_gpu=False
sc.cycles.max_bounces=5;sc.cycles.transparent_max_bounces=10;sc.cycles.use_adaptive_sampling=True
sc.cycles.adaptive_threshold=.012 if not draft else .055
sc.cycles.sample_clamp_indirect=3.5;sc.cycles.samples=8 if draft else (64 if sc.cycles.device=='GPU' else 22)
sc.render.film_transparent=False;sc.render.resolution_percentage=100
sc.render.image_settings.file_format='PNG';sc.render.image_settings.color_mode='RGB'
sc.view_settings.view_transform='Khronos PBR Neutral';sc.view_settings.look='None'
sc.view_settings.exposure=-.5
sc.render.use_border=False;sc.render.use_compositing=False;sc.render.use_motion_blur=False
sc.render.use_persistent_data=True
bpy.context.preferences.filepaths.save_version=0
sc.render.pixel_aspect_x=sc.render.pixel_aspect_y=1
def shot(name,at,delta,field,width,aspect=16/9,ortho=False,roll=0):
    if name not in args:return
    center=ref(*at);aim(camera,center,delta,roll)
    cam.type='ORTHO' if ortho else 'PERSP';cam.ortho_scale=field
    distance=Vector(delta).length;cam.lens=36*distance/field
    cam.dof.use_dof=False
    sweep.location=(0,0,-distance-.45)
    w=field*1.08*(1 if ortho else (distance+.45)/distance)
    sweep.scale=(w,w/aspect,1.)
    width=min(1536,width) if draft else width
    if not draft and sc.cycles.device=='CPU' and name not in ('Controls','Hero','Left'):
        width=min(width,2160)
    sc.render.resolution_x=width;sc.render.resolution_y=round(width/aspect)
    prefix='Study' if draft else 'P18_R5'
    sc.render.filepath=str(folder/(prefix+'_'+name+'.png'))
    print('Rendering',model,sc.render.filepath,sc.cycles.device,flush=True)
    if name=='Hero' and not draft:
        for im in bpy.data.images:
            if im.source=='FILE' and im.filepath and im.users and im.packed_file is None:im.pack()
        for screen in bpy.data.screens:
            for ar in screen.areas:
                if ar.type=='VIEW_3D':
                    sp=ar.spaces.active;sp.region_3d.view_perspective='CAMERA'
                    sp.overlay.show_overlays=False
        bpy.ops.wm.save_as_mainfile(filepath=str(DEST/'P18_Studio.blend'),compress=True,copy=True)
    bpy.ops.render.render(write_still=True)
shot('Left',(672,378),[0,-.63,0],.292992,3456,ortho=True)
shot('Hero',(675,332,0),[-.258,-.548,.152],.261,3072,aspect=1.54,roll=-8)
shot('Controls',(782,277,60),[0,-.302,0],.0884,2560,aspect=1.48,ortho=True)
shot('Tabs',(794,280,61),[.069,-.269,.052],.095,2304,aspect=1.5,roll=-2)
shot('Finish',(665,315,0),[-.336,-.475,.207],.26,2880,aspect=1.52,roll=-6)
shot('Panel',(789,191,44),[.067,-.29,.044],.144,2560,aspect=1.88,roll=-3)
shot('Sensor',(408,253,40),[-.145,-.246,.031],.134,2400,aspect=1.53,roll=4)
shot('Grip',(917,451,45),[.076,-.249,.026],.143,2160,aspect=1.15,roll=-9)
shot('Reverse',(689,356),[.208,.59,.148],.268,2560,aspect=1.52,roll=3)
if 'Irons' in args:
    for ob in sc.objects:
        if ob.get('module')=='06_Reflex':ob.hide_render=True
    shot('Irons',(834,220,10),[.271,-.186,.087],.149,2400,aspect=1.84,roll=-3)
