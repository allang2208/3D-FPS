"""Render the saved SL12 master, without saving any scene edits.
blender -b <master> -P render_views.py -- <output directory> [1 2 3 4 5 sheet]
"""
import sys
from math import atan2, sin, cos, pi
from pathlib import Path
import bpy

args = sys.argv[sys.argv.index('--')+1:]
out = Path(args[0]).resolve()
out.mkdir(exist_ok=True, parents=True)
jobs = args[1:] or ['1','2','3','4','5','sheet']
scene = bpy.context.scene
names = ['SL12_Angle','SL12_Front','SL12_Side','SL12_Rear','SL12_RearAngle']
w, h = 1040, 1480

def output(sc, name, width, height):
    rd = sc.render
    rd.image_settings.file_format = 'PNG'
    rd.image_settings.color_mode = 'RGB'
    rd.image_settings.color_depth = '8'
    rd.image_settings.compression = 20
    rd.resolution_percentage = 100
    rd.resolution_x, rd.resolution_y = width, height
    rd.filepath = str(out / (name+'.png'))
    print("SL12 |", name, width, height, flush=True)
    bpy.ops.render.render(write_still=True, scene=sc.name)

def setup():
    pref = bpy.context.preferences.addons['cycles'].preferences
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    for kind in ('OPTIX','CUDA'):
        try:
            pref.compute_device_type = kind
            pref.refresh_devices()
            supported = [dev for dev in pref.devices if dev.type == kind]
            if supported:
                for dev in pref.devices:
                    dev.use = dev.type == kind
                scene.cycles.device = 'GPU'
                print("SL12 |", kind, supported[0].name, flush=True)
                break
        except (TypeError, RuntimeError):
            continue
    scene.render.use_persistent_data = True
    scene.cycles.samples = 80
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = .016
    scene.cycles.adaptive_min_samples = 12
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = 'OPENIMAGEDENOISE'
    scene.cycles.sample_clamp_indirect = 7.5
    scene.render.film_transparent = False
    for item in scene.objects:
        if item.type == 'LIGHT':
            item.data.energy *= .53 if item.name.startswith(('Fill','Reflector','Rim')) else .8
    world = scene.world.node_tree
    env = world.nodes.get('Background')
    ray = world.nodes.new('ShaderNodeLightPath')
    energy = world.nodes.new('ShaderNodeMath')
    energy.operation = 'MULTIPLY_ADD'
    energy.inputs[1].default_value = .64
    energy.inputs[2].default_value = .22
    world.links.new(ray.outputs['Is Camera Ray'], energy.inputs[0])
    world.links.new(energy.outputs[0],env.inputs['Strength'])
    # Temporary neutral sweep for the two perspective views only.
    plane = bpy.data.meshes.new("Photo sweep")
    section = [(-6,0)] + [(1.08 + .92*sin(j*pi/80), .92*(1-cos(j*pi/80)))
                           for j in range(41)] + [(2,6)]
    plane.from_pydata([(x,y,z-.00015) for y,z in section for x in (-6,6)], [],
                      [(k,k+1,k+3,k+2) for k in range(0,2*len(section)-2,2)])
    for face in plane.polygons:
        face.use_smooth = True
    stage = bpy.data.objects.new("Studio floor",plane)
    scene.collection.objects.link(stage)
    grey = bpy.data.materials.new("Slate grey")
    grey.use_nodes = True
    bs = grey.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value = (.177,.19,.209,1)
    bs.inputs['Roughness'].default_value = .74
    bs.inputs['Specular IOR Level'].default_value = .2
    plane.materials.append(grey)
    return stage

def sheet():
    # Assemble three unscaled, parallel camera passes in Blender's sequencer.
    scene.frame_set(1)
    sc = bpy.data.scenes.new("SL12 orthographic views")
    sc.view_settings.view_transform = 'Standard'
    sc.view_settings.look = 'None'
    sc.render.resolution_x, sc.render.resolution_y = 3*w, h
    sc.render.resolution_percentage = 100
    sc.render.dither_intensity = 0
    sc.render.use_sequencer = True
    seq = sc.sequence_editor_create()
    for i, name in enumerate(names[1:4]):
        strip = seq.strips.new_image(name, str(out/(name+'.png')), i+1, 1)
        strip.frame_final_duration = 10
        strip.transform.scale_x = strip.transform.scale_y = 1.0
        strip.transform.offset_x = (i-1)*w
        strip.blend_type = 'ALPHA_OVER'
    sc.frame_set(1)
    output(sc, 'SL12_Orthographic', 3*w, h)

stage = setup() if any(j.isdigit() for j in jobs) else None
for job in jobs:
    if job == 'sheet':
        sheet()
        continue
    i = int(job)
    scene.frame_set(i)
    scene.camera = next(m.camera for m in scene.timeline_markers if m.frame == i)
    perspective = i in (1,5)
    stage.hide_render = not perspective
    if perspective:
        loc = scene.camera.location
        stage.rotation_euler.z = atan2(loc.x, -loc.y)
        scene.camera.data.lens = 57.0
        scene.camera.data.shift_y = -.017
    output(scene, names[i-1], *((1584,1872) if perspective else (w,h)))
