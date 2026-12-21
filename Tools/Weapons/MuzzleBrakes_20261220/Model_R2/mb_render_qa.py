"""M7-3B & KRS-42 Model R2 | Step 6: Blender Cycles CPU 4K PBR Model QA Overview & UV Atlas Renderer.
Renders M7-3B and KRS-42 low-poly LOD0 with the baked 4K PBR textures (BaseColor + NormalGL + ORM)
to verify crisp cut-stencil lettering, 36-tooth knurl normal depth, hex-socket grub screws, and TiN/heat-anodized patina!
Uses CPU Embree + OpenImageDenoise (zero GPU VRAM contention).
"""
from math import radians
from pathlib import Path
import json, sys
import bpy
from mathutils import Vector

sys.dont_write_bytecode = True

def aim_cam(cam, loc, tgt, lens=85.0):
    cam.location = Vector(loc)
    d = Vector(tgt) - cam.location
    cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    cam.data.lens = lens
    cam.data.clip_start = 0.5
    cam.data.clip_end = 10000.0

def add_area(name, loc, tgt, energy, sx, sy, color=(1.0, 1.0, 1.0)):
    ld = bpy.data.lights.new(name, 'AREA')
    ld.energy = energy; ld.shape = 'RECTANGLE'; ld.size = sx; ld.size_y = sy; ld.color = color
    ob = bpy.data.objects.new(name, ld)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = Vector(loc)
    ob.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    return ob

if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--') + 1:]
    dst, work, review = (Path(p).resolve() for p in args[:3])
    review.mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.open_mainfile(filepath=str(dst / 'MuzzleBrakes_Master.blend'))
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = 64
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = 0.02
    sc.cycles.use_denoising = True
    sc.cycles.denoiser = 'OPENIMAGEDENOISE'
    sc.cycles.denoising_use_gpu = False
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Medium High Contrast'
    sc.view_settings.exposure = 0.25

    w = bpy.data.worlds.new('StudioQA')
    w.use_nodes = True
    bg = w.node_tree.nodes['Background']
    bg.inputs['Color'].default_value = (0.045, 0.052, 0.062, 1.0)
    bg.inputs['Strength'].default_value = 0.65
    sc.world = w

    # Offset M7-3B and KRS-42 side-by-side cleanly for duo hero shot + individual macro shots
    m7 = bpy.data.objects['SM_M73B_LOD0']
    krs = bpy.data.objects['SM_KRS42_LOD0']
    m7.location = (0.0, -24.0, 0.0)
    krs.location = (0.0, +24.0, 0.0)

    add_area('Key',  (-120, -180, 145), (-32, 0, 4), 260000, 160, 110, (1.0, 0.98, 0.95))
    add_area('Fill', ( 110, -165,  85), (-32, 0, 2),  85000, 180, 120, (0.86, 0.92, 1.0))
    add_area('Rim',  ( -80,  160, 130), (-32, 0, 6), 190000, 190,  90, (0.94, 0.97, 1.0))
    add_area('Top',  ( -32,  -10, 210), (-32, 0, 12), 110000, 150, 110, (1.0, 1.0, 1.0))

    cd = bpy.data.cameras.new('Cam')
    cam = bpy.data.objects.new('Cam', cd)
    sc.collection.objects.link(cam)
    sc.camera = cam
    sc.render.resolution_x = 1280
    sc.render.resolution_y = 720
    sc.render.image_settings.file_format = 'PNG'

    shots = [
        ('01_Duo_Hero',       (-145, -135, 76),  (-32, 0, 2),   68.0),
        ('02_M73B_Macro',     (-88, -110, 48),   (-33, -24, 3), 92.0),
        ('03_KRS42_Macro',    (-94, -84, 52),    (-37,  24, 3), 92.0),
        ('04_Top_Crown_Rear', ( 58, -128, 92),   (-28,  0,  4), 68.0),
    ]
    for name, loc, tgt, lens in shots:
        aim_cam(cam, loc, tgt, lens)
        out = work / f'qa_{name}.png'
        sc.render.filepath = str(out)
        bpy.ops.render.render(write_still=True)
    print('MB_QA_RAW_RENDER_DONE', flush=True)
