import bpy
from mathutils import Vector
from base import *
def gpu():
    s=bpy.context.scene
    s.render.engine='CYCLES'
    prefs=bpy.context.preferences.addons['cycles'].preferences
    for bk in ['OPTIX','CUDA']:
        try:
            prefs.compute_device_type=bk;prefs.get_devices()
            if any(d.type==bk for d in prefs.devices):
                for d in prefs.devices:d.use=d.type==bk
                s.cycles.device='GPU'
                print(bk,flush=True);break
        except Exception:pass
def setup():
    s=bpy.context.scene
    gpu()
    s.cycles.max_bounces=5;s.cycles.use_denoising=True
    s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGB';s.render.resolution_percentage=100
    s.view_settings.view_transform='AgX';s.view_settings.look='AgX - Medium High Contrast'
    s.view_settings.exposure=-.55
    w=bpy.data.worlds.new('Midnight • cyclorama');s.world=w;w.use_nodes=True;t=w.node_tree;t.nodes.clear()
    def node(k,x,y):
        a=t.nodes.new(k);a.location=x,y;return a
    bg=node('ShaderNodeBackground',-30,200);bg.inputs[0].default_value=(.35,.37,.4,1);bg.inputs[1].default_value=.49
    plate=node('ShaderNodeBackground',-30,0);plate.inputs[0].default_value=(.037,.043,.052,1)
    scr=node('ShaderNodeTexCoord',-1250,-290);distance=node('ShaderNodeVectorMath',-955,-290);distance.operation='DISTANCE'
    distance.inputs[1].default_value=(.49,.54,0)
    t.links.new(scr.outputs['Window'],distance.inputs[0])
    ramp=node('ShaderNodeValToRGB',-635,-230)
    ramp.color_ramp.elements[0].color=(.058,.064,.075,1);ramp.color_ramp.elements[1].position=.74
    ramp.color_ramp.elements[1].color=(.012,.016,.021,1)
    t.links.new(distance.outputs['Value'],ramp.inputs['Fac']);t.links.new(ramp.outputs[0],plate.inputs[0])
    m=node('ShaderNodeMixShader',220,240);light=node('ShaderNodeLightPath',-300,350)
    t.links.new(light.outputs[0],m.inputs[0]);t.links.new(bg.outputs[0],m.inputs[1]);t.links.new(plate.outputs[0],m.inputs[2])
    t.links.new(m.outputs[0],node('ShaderNodeOutputWorld',440,240).inputs[0])
    col=bpy.data.collections.new('80   /   Photostage');s.collection.children.link(col)
    for n,loc,en,a,b,tint in [('Silk',(.2,-.21,.38),3.35,.43,.22,(1,.96,.9)),('Soft edge',(-.22,.12,.24),5.3,.35,.125,(.95,.96,1)),('Fill',(.37,.23,.035),1.55,.27,.28,(.84,.9,1)),('Rim',(-.12,-.26,-.19),2.75,.27,.05,(.75,.84,1)),('White card',(.4,0,.12),.39,.44,.037,(1,.98,.95)),('Strip',(.21,-.19,-.24),1.05,.32,.05,(1,.88,.73)),('Keyline',(.38,-.014,-.049),.44,.23,.025,(1,.94,.91)),('Chin',(.07,-.38,.08),2.2,.068,.27,(.88,.91,1)),('Overhead',(-.03,0,.4),1.7,.36,.11,(1,1,1))]:
        data=bpy.data.lights.new(n,'AREA');o=bpy.data.objects.new(n,data);col.objects.link(o)
        data.energy=en;data.shape='RECTANGLE';data.size=a;data.size_y=b;data.color=tint
        o.location=loc;o.rotation_euler=(Vector((0,-.04,.008))-o.location).to_track_quat('-Z','Y').to_euler();o.hide_select=True
    cam=bpy.data.objects.new('Ferro | review',bpy.data.cameras.new('Telecentric'));col.objects.link(cam);s.camera=cam
    cam.hide_set(True);cam.data.clip_start=.003;cam.data.clip_end=12
shots={'side':((1,0,0),(0,-41,-16),331,.615),'back':((-1,0,0),(0,-41,-16),331,.615),'top':((.003,0,1),(0,-41,0),328,.318),'front':((0,-1,0),(0,0,-16),145,1.45),'hero':((1,-.565,.345),(0,-41,-12),322,.735),'rear':((.81,.92,.53),(0,-38,-17),335,.81),'console':((1,.28,.21),(0,28,41),160,.555),'crown':((.71,-1,.46),(0,-126,39),170,.7),'fit':((1,-.38,.28),(0,-109,-2),476,.55)}
shots.update({'palm':((1,-.32,.19),(0,47,-56),141,1.29),'inlay':((1,-.16,.18),(0,44,-45),124,1.22),'heel':((.83,.58,-.46),(0,49,-81),128,1.08),'mag':((1,.21,.08),(0,49,-93),124,1.04),'flank':((1,0,0),(0,45,-43),114,1.29),'kit':((1,-.32,.19),(0,-63,-15),424,.708)})
# The supplied closeup is a 456 x 402 orthographic image. Keep square pixels.
shots.update({'ref':((1,0,0),(0,(228-159)*.357,30.15-201*.357),456*.357,402/456),'rake':((.81,.70,.065),(0,51,-42),130,1.32),'pattern':((1,.22,.09),(0,65,-48),88,1.15),'light':((1,-.55,-.2),(0,47,-43),126,1.26)})
# Same camera landmarks as the supplied guard crop, with clearance for the rounded shoe.
shots.update({
    'circled':((1,0,0),(0,-16.4,-7.3),88,.653),
    'sweep':((1,-.50,.21),(0,-19,-8.5),96,.682),
    'reverse':((-.97,-.38,-.33),(0,-19,-7),96,.699),
    'corner':((1,-.36,-.39),(0,-43,-20),36,.90),
    'bow':((1,.07,.03),(0,-13,-4),51,1.03),
    'detail':((1,-.18,.17),(0,6,-17),35,.78),
    'lower':((1,.39,-.52),(0,-16,-15),92,.68)})
def pose(name):
    s=bpy.context.scene;cam=s.camera
    axis,c,size,h=shots[name];t=Vector(c)*.001;cam.location=t+Vector(axis).normalized()*.74
    cam.rotation_euler=(t-cam.location).to_track_quat('-Z','Y').to_euler()
    if name=='top':
        from mathutils import Matrix
        cam.rotation_euler=Matrix(((0,-1,0),(1,0,0),(0,0,1))).to_euler()
    cam.data.type='ORTHO';cam.data.ortho_scale=size*.001*max(1,h)
    return h
def capture(pre,name,width,samples):
    s=bpy.context.scene;h=pose(name)
    s.cycles.samples=samples;s.render.resolution_x=width;s.render.resolution_y=round(width*h)
    s.render.filepath=str(REV/(pre+'_'+name+'.png'))
    bpy.ops.render.render(write_still=True)
