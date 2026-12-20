"""Native Cycles camera set for the M4 energy handguard. No UE or world side effects."""
import bpy,sys,math
from mathutils import Vector
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
sys.dont_write_bytecode=True
from silver_finish import calibrate
def stage(scene):
    calibrate()
    for ob in list(scene.objects):
        if ob.type in ('CAMERA','LIGHT'):bpy.data.objects.remove(ob,do_unlink=True)
    vis=bpy.data.collections.new('Studio | Energy rail');scene.collection.children.link(vis)
    for ob in scene.objects:
        if ob.type=='MESH' and ob.name.startswith('M4Energy_ArcLightning'):ob.hide_render=True;ob.hide_viewport=True
    # The preview shows the powered core at rest, without the transient discharge ribbons.
    world=bpy.data.worlds.new('Slate • V12')
    world.use_nodes=True;scene.world=world
    n=world.node_tree.nodes;link=world.node_tree.links.new
    bg=n.get('Background');bg.inputs['Color'].default_value=(.64,.713,.79,1);bg.inputs['Strength'].default_value=.57
    mix=n.new('ShaderNodeMixShader');mix.location=(550,350)
    lp=n.new('ShaderNodeLightPath');lp.location=(147,572)
    link(lp.outputs['Is Camera Ray'],mix.inputs[0]);link(bg.outputs[0],mix.inputs[1])
    img=n.new('ShaderNodeBackground');img.location=(185,100)
    tex=n.new('ShaderNodeTexCoord');tex.location=(-1120,190)
    mul=n.new('ShaderNodeVectorMath');mul.operation='MULTIPLY';mul.inputs[1].default_value=(1.,1.06,0.)
    ds=n.new('ShaderNodeVectorMath');ds.operation='DISTANCE';ds.inputs[1].default_value=(.49,.588,0)
    ramp=n.new('ShaderNodeValToRGB');ramp.location=(-215,85)
    ramp.color_ramp.elements[0].color=(.18,.213,.261,1)
    ramp.color_ramp.elements[1].position=.765;ramp.color_ramp.elements[1].color=(.036,.048,.071,1)
    link(tex.outputs['Window'],mul.inputs[0]);link(mul.outputs[0],ds.inputs[0]);link(ds.outputs['Value'],ramp.inputs[0])
    link(ramp.outputs[0],img.inputs[0]);link(img.outputs[0],mix.inputs[2]);link(mix.outputs[0],n.get('World Output').inputs[0])
    def box(name,pos,w,h,intensity,color,target=(0,-.25,.06)):
        d=bpy.data.lights.new(name,'AREA');d.shape='RECTANGLE';d.size=w;d.size_y=h;d.energy=intensity*(.105 if name=='Edge' else .056);d.color=color
        o=bpy.data.objects.new(name,d);vis.objects.link(o);o.location=pos
        o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
    box('Key',(-.48,-.18,.57),.94,.38,50,(1,.965,.91))
    box('Edge',( .30,-.32,.37),.84,.075,59,(.65,.839,1))
    box('Kicker',(-.185,-.57,.25),.30,.06,12,(.88,.95,1))
    box('Warm strip',(-.15,.29,.12),.25,.055,29,(1,.806,.595))
    box('Return',(-.55,-.15,-.24),.97,.19,20,(.762,.87,1))
    box('Lens',(-.25,-.87,.162),.25,.43,24,(1,.906,.809))
    box('Silver strip',(-.47,.04,.106),.105,.55,4,(.955,.989,1))
    box('Raking return',(-.105,-.050,.084),.031,.115,3.2,(1,.91,.8),(-.028,-.297,.072))
    for mat in bpy.data.materials:
        if mat.name in ('M_Preview_Core','M_Preview_Acc'):
            mat.node_tree.nodes.get('Emission').inputs['Strength'].default_value=2.45
    # studio material colour temperature is separate from all energy VFX
    scene.render.engine='CYCLES';scene.render.film_transparent=False
    prefs=bpy.context.preferences.addons['cycles'].preferences;prefs.compute_device_type='OPTIX'
    devices=prefs.get_devices_for_type('OPTIX')
    if any(d.type=='OPTIX' for d in devices):
        for device in devices:device.use=device.type=='OPTIX'
        scene.cycles.device='GPU'
    scene.cycles.max_bounces=6;scene.cycles.diffuse_bounces=2
    scene.cycles.transparent_max_bounces=12
    scene.cycles.samples=34;scene.cycles.adaptive_threshold=.025;scene.cycles.use_denoising=True
    scene.render.use_simplify=False;scene.render.use_compositing=False
    scene.view_settings.view_transform='AgX';scene.view_settings.look='AgX - Medium High Contrast';scene.view_settings.exposure=-.5
    # The core is already modelled and emissive. A narrow optical bloom stays
    # confined to its highlights and keeps metal edges readable.
    tree=bpy.data.node_groups.new('Core falloff','CompositorNodeTree')
    scene.compositing_node_group=tree
    tree.interface.new_socket(name='Image',in_out='OUTPUT',socket_type='NodeSocketColor')
    still=tree.nodes.new('CompositorNodeRLayers')
    glow=tree.nodes.new('CompositorNodeGlare')
    glow.inputs['Type'].default_value='Fog Glow'
    glow.inputs['Quality'].default_value='High'
    glow.inputs['Threshold'].default_value=1.28
    glow.inputs['Strength'].default_value=.42
    glow.inputs['Size'].default_value=.31
    result=tree.nodes.new('NodeGroupOutput')
    tree.links.new(still.outputs['Image'],glow.inputs['Image'])
    tree.links.new(glow.outputs['Image'],result.inputs[0])
    scene.render.use_compositing=True
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGB';scene.render.image_settings.color_depth='8'
    scene.render.image_settings.compression=21
    cam=bpy.data.cameras.new('Energy • product')
    ob=bpy.data.objects.new('Review camera',cam);vis.objects.link(ob);scene.camera=ob
    cam.clip_start=.0003;cam.clip_end=50;cam.sensor_fit='HORIZONTAL'
    vis.hide_viewport=True
def camera(scene,target,dir,width,w,h,dist=0):
    ob=scene.camera;cam=ob.data
    distance=dist or 1300
    ob.location=(Vector(target)+Vector(dir).normalized()*distance)/1000
    ob.rotation_euler=(-Vector(dir)).to_track_quat('-Z','Y').to_euler()
    cam.type='PERSP' if dist else 'ORTHO'
    cam.lens=distance*36/width;cam.ortho_scale=width/1000
    scene.render.resolution_x=w;scene.render.resolution_y=h
def shot(scene,out,key,inline=1480):
    dest=out/(key+'.png')
    print('ENERGY_RAIL',key,flush=True)
    scene.render.filepath=str(dest)
    bpy.ops.render.render(write_still=True)
    small=out/'Inline';small.mkdir(parents=True,exist_ok=True)
    im=bpy.data.images.load(str(dest),check_existing=False)
    im.scale(inline,round(inline*im.size[1]/im.size[0]));im.filepath_raw=str(small/dest.name);im.file_format='PNG';im.save()
    bpy.data.images.remove(im)
def source(dest):
    bpy.ops.wm.open_mainfile(filepath=str(dest.parent/'M4_EnergyAccelerator_Master.blend'),load_ui=False,use_scripts=False)
    bpy.context.preferences.filepaths.save_version=0
    sc=bpy.context.scene
    stage(sc)
    return sc
if __name__=='__main__':
    dest,work,out=[Path(v).resolve() for v in sys.argv[sys.argv.index('--')+1:][:3]]
    sc=source(dest)
    camera(sc,(-11,-302,72),(-1,0,0),207,2880,1224)
    shot(sc,out,'00_Original')
