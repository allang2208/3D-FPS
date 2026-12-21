"""Prism Handstop (PRX-7H) Model R2 | Step 5: Blender Cycles 4K PBR Low-Poly LOD0 QA Studio Renderer."""
from pathlib import Path
import sys
import bpy
from mathutils import Vector

sys.dont_write_bytecode = True

def aim(cam, loc, tgt, lens=55.0):
    cam.location = Vector(loc)
    cam.rotation_euler = (Vector(tgt) - cam.location).to_track_quat('-Z', 'Y').to_euler()
    cam.data.lens = lens
    cam.data.clip_start = 1.0
    cam.data.clip_end = 5000.0

def add_area(sc, name, loc, tgt, energy, sx, sy, color=(1.0, 1.0, 1.0)):
    ld = bpy.data.lights.new(name, 'AREA')
    ld.energy = energy; ld.shape = 'RECTANGLE'; ld.size = sx; ld.size_y = sy; ld.color = color
    ob = bpy.data.objects.new(name, ld)
    sc.collection.objects.link(ob)
    ob.location = Vector(loc)
    ob.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    return ob

if __name__ == '__main__':
    dst, work = (Path(p).resolve() for p in sys.argv[sys.argv.index('--') + 1:][:2])
    bpy.ops.wm.open_mainfile(filepath=str(dst / 'PRX7H_Master.blend'))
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
    sc.view_settings.exposure = 0.48

    w = bpy.data.worlds.new('PRX_R2_Studio')
    w.use_nodes = True
    bg = w.node_tree.nodes['Background']
    bg.inputs['Color'].default_value = (0.048, 0.054, 0.066, 1.0)
    bg.inputs['Strength'].default_value = 0.80
    sc.world = w

    ctr = Vector((0.0, 0.0, -38.2))
    add_area(sc, 'Key',   ( 118,  145,   58), ctr, 195000, 145, 115, (1.0, 0.98, 0.95))
    add_area(sc, 'Fill',  (-122, -138,   42), ctr, 165000, 145, 115, (0.90, 0.95, 1.0))
    add_area(sc, 'RimF',  ( 148,  -48,  -85), ctr, 130000, 125, 105, (0.95, 0.98, 1.0))
    add_area(sc, 'Top',   (  10,   10,  155), ctr, 135000, 135, 135, (1.0, 1.0, 1.0))
    add_area(sc, 'Under', ( -95,  100, -148), ctr, 115000, 125, 105, (0.92, 0.95, 1.0))

    cd = bpy.data.cameras.new('Cam')
    cam = bpy.data.objects.new('Cam', cd)
    sc.collection.objects.link(cam)
    sc.camera = cam
    sc.render.image_settings.file_format = 'PNG'

    def snap(fname, loc, tgt, lens=55.0, rx=960, ry=720):
        sc.render.resolution_x = rx; sc.render.resolution_y = ry
        aim(cam, loc, tgt, lens)
        sc.render.filepath = str(work / fname)
        bpy.ops.render.render(write_still=True)

    snap('qa_port.png',      ( 98,  126,  -18), ( 0,  0, -38), 54.0, 960, 740)
    snap('qa_stbd.png',      (-98, -126,  -18), ( 0,  0, -38), 54.0, 960, 740)
    snap('qa_mac_port.png',  ( 14,   72,   -7), ( 0,  8,  -8.5), 62.0, 960, 680)
    snap('qa_mac_stbd.png',  (-14,  -72,   -7), ( 0, -8,  -8.5), 62.0, 960, 680)
    snap('qa_mac_stip.png',  ( 76,   58,  -52), ( 8,  1, -50.0), 60.0, 960, 680)
    snap('qa_mac_rail.png',  (-68,   48,   50), (-2,  0, -14.0), 52.0, 960, 680)
    print('PRX_R2_QA_RENDER_DONE', flush=True)
