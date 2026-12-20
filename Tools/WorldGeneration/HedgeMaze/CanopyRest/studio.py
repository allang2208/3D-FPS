"""Shared Blender 5.1 studio. Metres, Z up. Uses no active interactive file."""
import os,sys,bpy,math,mathutils,bmesh,json,random
from pathlib import Path
from math import sin,cos,radians,pi
from mathutils import Vector
import numpy as np
src=Path(os.environ['T8SRC']);work=Path(os.environ['T8WORK']);out=Path(os.environ['T8OUT'])
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system='METRIC'
def raw():
    bpy.ops.import_scene.gltf(filepath=str(next((src/'Original').glob('*.glb'))))
    ob=next(o for o in bpy.context.selected_objects if o.type=='MESH')
    me=ob.data
    co=np.empty(len(me.vertices)*3,np.float32)
    me.vertices.foreach_get('co',co);co=co.reshape(-1,3)
    low=co[:,2].min(); slab=co[co[:,2]<low+.080]
    mid=(slab.min(0)+slab.max(0))*.5;mid[2]=low
    sc=5.1/np.ptp(slab[:,0])
    print('raw base',mid,sc,co.min(0),co.max(0),ob.matrix_world,flush=True)
    co=(co-mid)*sc;me.vertices.foreach_set('co',co.flatten());me.update()
    return ob
def link(o):
    bpy.context.scene.collection.objects.link(o);return o
def studio():
    s=bpy.context.scene
    s.render.engine='CYCLES'
    pref=bpy.context.preferences.addons['cycles'].preferences
    try:
        pref.compute_device_type='OPTIX';pref.refresh_devices()
        for d in pref.devices:d.use=d.type=='OPTIX'
        if any(d.use for d in pref.devices):s.cycles.device='GPU'
        print([(d.name,d.type,d.use) for d in pref.devices],flush=True)
    except Exception as err:print('CPU',err)
    s.cycles.samples=12;s.cycles.use_denoising=True;s.cycles.max_bounces=5
    s.cycles.diffuse_bounces=2;s.cycles.glossy_bounces=2;s.cycles.transparent_max_bounces=14
    s.cycles.use_adaptive_sampling=True;s.cycles.adaptive_threshold=.045
    s.render.image_settings.file_format='PNG';s.render.resolution_percentage=100
    s.render.use_persistent_data=True;s.view_settings.view_transform='AgX';s.view_settings.look='AgX - Medium High Contrast'
    s.view_settings.exposure=0
    wr=bpy.data.worlds.new('Soft skylight');s.world=wr;wr.use_nodes=True
    wr.node_tree.nodes.get('Background').inputs[0].default_value=(.72,.8,.98,1)
    wr.node_tree.nodes.get('Background').inputs[1].default_value=.46
    bpy.ops.mesh.primitive_plane_add(size=400,location=(0,0,-.003))
    ground=bpy.context.object;ground.name='Studio | seamless';mat=bpy.data.materials.new('Studio | neutral')
    mat.use_nodes=True;b=mat.node_tree.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value=(.26,.26,.255,1);b.inputs['Roughness'].default_value=.89
    b.inputs['Emission Color'].default_value=(.30,.295,.28,1);b.inputs['Emission Strength'].default_value=.47
    ground.data.materials.append(mat)
    def lamp(name,loc,watts,sz,tint,aim=(0,0,1.25)):
        data=bpy.data.lights.new(name,'AREA');data.energy=watts;data.shape='DISK';data.size=sz;data.color=tint
        ob=link(bpy.data.objects.new(name,data));ob.location=loc;ob.rotation_euler=(Vector(aim)-ob.location).to_track_quat('-Z','Y').to_euler()
    lamp('Daylight',(-4.4,-4,7.7),1230,4.5,(1,.89,.72))
    lamp('Skylight',(4.8,-3,4.4),540,5.5,(.78,.88,1.))
    lamp('Rim',(1,4.1,6.8),1430,3.5,(1,.91,.72))
    cam=link(bpy.data.objects.new('Front',bpy.data.cameras.new('Front')));s.camera=cam
    return s
def frame(cam,az,el,width,target=(0,0,1.8),lens=88):
    az=radians(az);el=radians(el)
    v=Vector((sin(az)*cos(el),-cos(az)*cos(el),sin(el)))
    cam.data.type='PERSP';cam.data.lens=lens;cam.data.sensor_fit='HORIZONTAL'
    cam.location=Vector(target)+v*(width*lens/36)
    cam.rotation_euler=(-v).to_track_quat('-Z','Y').to_euler()
def render(s,path,w,h,samples):
    s.render.resolution_x=w;s.render.resolution_y=h;s.cycles.samples=samples
    s.render.filepath=str(path);bpy.ops.render.render(write_still=True)
