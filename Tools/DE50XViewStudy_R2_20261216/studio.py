import bpy, math, sys, json
from pathlib import Path
from mathutils import Vector,Quaternion
from math import radians
out=Path(__file__).resolve().parents[2]/'Work'/Path(__file__).parent.name
review=out/'Review'
art=out/'Art'
args=sys.argv[sys.argv.index('--')+1:]
source=args[0]
file={'sculpt':out/'Sculpt.blend','master':art/'DE50X_V2_1.blend','uv':out/'Layout.blend'}[source]
bpy.ops.wm.open_mainfile(filepath=str(file))
scene=bpy.context.scene
def config():
    s=scene
    s.render.engine='CYCLES'
    prefs=bpy.context.preferences.addons['cycles'].preferences
    try:
        prefs.compute_device_type='OPTIX';prefs.get_devices()
        for d in prefs.devices:d.use=d.type=='OPTIX'
        if any(d.use for d in prefs.devices): s.cycles.device='GPU'
    except Exception as e:print(e)
    s.cycles.samples=10 if source=='sculpt' else 36
    s.cycles.use_denoising=True
    s.cycles.max_bounces=4
    s.cycles.use_adaptive_sampling=True;s.cycles.adaptive_threshold=.021
    s.render.image_settings.file_format='PNG'
    s.render.resolution_percentage=100
    s.view_settings.view_transform='AgX'
    s.view_settings.look='AgX - Medium High Contrast'
    s.render.film_transparent=False
    s.render.image_settings.color_mode='RGB'
    s.render.image_settings.color_depth='8'
def studio():
    coll=bpy.data.collections.new('Studio   /   presentation only')
    scene.collection.children.link(coll)
    def light(name,loc,target,power,x,y,col):
        data=bpy.data.lights.new(name,'AREA')
        data.energy=power
        data.shape='RECTANGLE';data.size=x;data.size_y=y
        data.color=col
        ob=bpy.data.objects.new(name,data);coll.objects.link(ob)
        ob.location=loc
        ob.rotation_euler=(Vector(target)-Vector(loc)).to_track_quat('-Z','Y').to_euler()
        return ob
    light('Key  /  silk',(-1.6,-2.25,3.2),(-.4,0,.3),155,3.45,1.6,(1,.944,.88))
    light('Rim  /  porcelain',(.5,1.2,2.1),(0,0,.23),245,3.3,.55,(.89,.936,1))
    light('Low  /  ribbon',(-.15,-1.1,-1.8),(-.4,0,.1),61,3.1,.35,(.86,.9,1))
    light('Accent  /  right',(2.6,-.7,1.1),(.6,0,.2),68,.65,2.7,(1,.96,.895))
    light('Accent  /  left',(-2.1,.15,.3),(-.75,0,0),58,.7,2,(.93,.95,1))
    light('Fill  /  pearl',(.3,-4,1),(-.5,0,0),38,2,2,(1,1,1))
    w=bpy.data.worlds.new('Silver studio')
    scene.world=w;w.use_nodes=True
    nd=w.node_tree.nodes;link=w.node_tree.links.new
    nd.clear()
    env=nd.new('ShaderNodeTexEnvironment');env.location=(-860,100)
    env.image=bpy.data.images.load(str(Path(bpy.utils.resource_path('LOCAL'))/'datafiles/studiolights/world/studio.exr'))
    mp=nd.new('ShaderNodeMapping');mp.location=(-1080,100)
    mp.inputs['Rotation'].default_value[2]=radians(105)
    tc=nd.new('ShaderNodeTexCoord');tc.location=(-1290,100)
    link(tc.outputs['Generated'],mp.inputs[0]);link(mp.outputs[0],env.inputs[0])
    bg=nd.new('ShaderNodeBackground');bg.location=(-450,120)
    link(env.outputs[0],bg.inputs[0]);bg.inputs[1].default_value=.47
    lp=nd.new('ShaderNodeLightPath');lp.location=(-440,410)
    mix=nd.new('ShaderNodeMixShader');mix.location=(50,150)
    link(lp.outputs[0],mix.inputs[0]);link(bg.outputs[0],mix.inputs[1])
    backdrop=nd.new('ShaderNodeBackground');backdrop.location=(-220,-65);backdrop.name='Backdrop'
    backdrop.inputs[0].default_value=(.72,.73,.75,1);backdrop.inputs[1].default_value=1.65
    # A large, soft vignette behind the artwork, independent of reflection lighting
    falloff=nd.new('ShaderNodeVectorMath');falloff.operation='DISTANCE'
    falloff.location=(-1030,-330)
    link(tc.outputs['Window'],falloff.inputs[0]);falloff.inputs[1].default_value=(.32,.83,0)
    ramp=nd.new('ShaderNodeMapRange');ramp.location=(-690,-300);ramp.name='Studio falloff'
    ramp.interpolation_type='SMOOTHERSTEP'
    link(falloff.outputs['Value'],ramp.inputs[0])
    ramp.inputs[1].default_value=0;ramp.inputs[2].default_value=1.17
    ramp.inputs[3].default_value=1;ramp.inputs[4].default_value=.16
    link(ramp.outputs[0],backdrop.inputs[1])
    link(backdrop.outputs[0],mix.inputs[2])
    finish=nd.new('ShaderNodeOutputWorld');finish.location=(300,150);link(mix.outputs[0],finish.inputs[0])
    data=bpy.data.cameras.new('Gallery')
    ob=bpy.data.objects.new('Gallery',data);coll.objects.link(ob);scene.camera=ob
    data.type='ORTHO'
    coll.hide_select=True
def framing(key):
    s=scene
    cam=s.camera
    v,target,roll,width,w,h={
    'Profile':((0,-1,0),(0,0,0),0,2.74,2400,1480),
    'Front':((-1,0,0),(0,0,0),0,.81,820,1800),
    'Top':((0,0,1),(0,0,.24),0,2.74,2400,620),
    'Hero':((-.49,-1,.395),(.02,0,.032),7,2.83,2400,1620),
    'Reverse':((.61,1,.44),(.05,0,.02),8,2.82,2200,1450),
    'Inlay':((-.37,-1,.21),(.717,-.113,-.277),0,1.37,1660,1230),
    'Foot':((-.64,-1.0,-.41),(.686,-.015,-.613),-3,.975,1800,1100),
    'Heel':((.79,-1,-.34),(.785,0,-.6),0,.94,1600,990),
    'End':((-1,0,-.18),(.632,0,-.655),0,.635,1152,960),
    'Detail':((-.63,-1,.48),(-.56,0,.497),4,1.58,1720,1050)
    }[key]
    cam.location=Vector(v).normalized()*6+Vector(target)
    rot=(Vector(target)-cam.location).to_track_quat('-Z','Y')
    cam.rotation_euler=(rot@Quaternion((0,0,1),radians(roll))).to_euler()
    cam.data.ortho_scale=max(1,h/w)*width
    s.render.resolution_x=w;s.render.resolution_y=h
    if source=='sculpt':s.render.resolution_percentage=58
    back=s.world.node_tree.nodes['Backdrop']
    back.inputs[0].default_value=(.83,.855,.91,1) if key in ('Profile','Front','Top') else (.18,.211,.25,1)
    plain=key in ('Profile','Front','Top')
    ramp=s.world.node_tree.nodes['Studio falloff']
    ramp.inputs[3].default_value=3.65 if plain else .82
    ramp.inputs[4].default_value=3.65 if plain else .108
    s.view_settings.exposure=-.25 if key!='Front' else -.7
def render(key):
    framing(key)
    scene.render.filepath=str((out if source=='sculpt' else review)/(key+'.png'))
    bpy.ops.render.render(write_still=True)
config()
if source!='master':studio()
if __name__=='__main__':
    for key in args[1:]:render(key)
