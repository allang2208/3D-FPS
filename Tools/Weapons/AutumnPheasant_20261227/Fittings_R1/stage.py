import bpy,math,numpy as np
from mathutils import Vector, Matrix
from loc import *
def stage(motion=False):
    sc=bpy.context.scene
    bpy.context.preferences.filepaths.save_version=0
    p=bpy.context.preferences.addons['cycles'].preferences
    p.compute_device_type='OPTIX';p.refresh_devices()
    for dev in p.devices:dev.use=dev.type=='OPTIX'
    sc.render.engine='CYCLES';sc.cycles.device='GPU' if any(o.use for o in p.devices) else 'CPU'
    sc.cycles.samples=22;sc.cycles.use_denoising=True;sc.cycles.max_bounces=5
    sc.render.resolution_percentage=100;sc.render.image_settings.file_format='PNG'
    sc.render.image_settings.color_mode='RGB';sc.render.film_transparent=False
    sc.render.use_compositing=False;sc.render.use_sequencer=False
    sc.view_settings.view_transform='AgX';sc.view_settings.look='AgX - Medium High Contrast'
    sc.view_settings.exposure=-.52
    if sc.objects.get('Slate'):sc.objects['Slate'].hide_render=True
    return sc
def place(sc,target,ray,span,size,roll=0,basis=None,ortho=False):
    cam=sc.camera
    if not cam or cam.name!='AP7 • Gallery':
        cam=bpy.data.objects.new('AP7 • Gallery',bpy.data.cameras.new('AP7 • Camera'))
        sc.collection.objects.link(cam);sc.camera=cam
    ray=Vector(ray).normalized()
    cam.data.type='ORTHO' if ortho else 'PERSP';cam.data.ortho_scale=span*.001
    cam.data.lens=86;cam.data.clip_start=.001;cam.data.clip_end=40;cam.data.sensor_width=36.
    centre=Vector(target)*.001
    D=span*.001*cam.data.lens/36
    M=Matrix.Translation(centre+ray*D)@(-ray).to_track_quat('-Z','Y').to_matrix().to_4x4()@Matrix.Rotation(math.radians(roll),4,'Z')
    if basis is not None:M=basis@M
    cam.matrix_world=M
    sc.render.resolution_x,sc.render.resolution_y=size
    # View-aligned gallery background, visible only to the lens.
    ob=sc.objects.get('AP7 • Cyclorama')
    if not ob:
        mesh=bpy.data.meshes.new('Slate sweep');mesh.from_pydata([(-1,-1,0),(1,-1,0),(1,1,0),(-1,1,0)],[],[(0,1,2,3)])
        ob=bpy.data.objects.new('AP7 • Cyclorama',mesh);sc.collection.objects.link(ob)
        ob.visible_shadow=False;ob.visible_diffuse=False;ob.visible_glossy=False;ob.visible_transmission=False
        m=bpy.data.materials.new('Smoked teal • vignette');m.use_nodes=True
        n=m.node_tree.nodes;n.clear();w=m.node_tree.links.new
        tc=n.new('ShaderNodeTexCoord');tc.location=(-740,30)
        d=n.new('ShaderNodeVectorMath');d.operation='DISTANCE';d.inputs[1].default_value=(.32,.88,0);d.location=(-550,30);w(tc.outputs['Window'],d.inputs[0])
        r=n.new('ShaderNodeValToRGB');r.location=(-330,20);w(d.outputs[1],r.inputs[0])
        p=r.color_ramp;p.elements[0].color=(.085,.125,.145,1);p.elements[1].color=(.006,.011,.018,1);p.interpolation='EASE'
        e=n.new('ShaderNodeEmission');e.location=(5,0);w(r.outputs[0],e.inputs[0]);out=n.new('ShaderNodeOutputMaterial');out.location=(250,0);w(e.outputs[0],out.inputs[0])
        mesh.materials.append(m)
    ob.matrix_world=M@Matrix.Translation((0,0,-(D+1.6)))@Matrix.Scale(2,4)
    ob.hide_set(True)
def expose(sc,name,samples=24):
    sc.cycles.samples=samples
    sc.render.filepath=str(REV/(name+'.png'));bpy.ops.render.render(write_still=True)
