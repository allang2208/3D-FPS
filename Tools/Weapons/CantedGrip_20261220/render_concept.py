"""Canted Foregrip Concept R1 — Cycles CPU OIDN Raw Shot Renderer (zero external cv2 dependency in Blender).
Renders all 12 raw PNG shots into work_dir; compose_concept.py stitches & labels the 4 review plates.
"""
from pathlib import Path
import sys
import bpy
from mathutils import Vector

sys.dont_write_bytecode = True

def aim(cam, loc, tgt, lens=55.0, ortho_scale=None):
    cam.location = Vector(loc)
    cam.rotation_euler = (Vector(tgt) - cam.location).to_track_quat('-Z', 'Y').to_euler()
    if ortho_scale is not None:
        cam.data.type = 'ORTHO'
        cam.data.ortho_scale = ortho_scale
    else:
        cam.data.type = 'PERSP'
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
    args = sys.argv[sys.argv.index('--') + 1:]
    blend_path, work_dir = (Path(p).resolve() for p in args[:2])
    work_dir.mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.open_mainfile(filepath=str(blend_path))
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
    sc.view_settings.exposure = 0.35

    w = bpy.data.worlds.new('CG_Studio')
    w.use_nodes = True
    bg = w.node_tree.nodes['Background']
    bg.inputs['Color'].default_value = (0.045, 0.052, 0.064, 1.0)
    bg.inputs['Strength'].default_value = 0.72
    sc.world = w

    ctr = Vector((0.0, 25.0, -40.0))
    add_area(sc, 'Key',   ( 145,  170,  110), ctr, 290000, 180, 140, (1.0, 0.98, 0.95))
    add_area(sc, 'Fill',  (-155, -160,   65), ctr, 210000, 200, 140, (0.88, 0.94, 1.0))
    add_area(sc, 'Rim',   ( -95,  175,  -95), ctr, 185000, 180, 110, (0.94, 0.97, 1.0))
    add_area(sc, 'Top',   (  10,   20,  185), ctr, 150000, 180, 180, (1.0, 1.0, 1.0))
    add_area(sc, 'Under', ( 110,  -95, -150), ctr, 150000, 150, 130, (0.92, 0.95, 1.0))

    cd = bpy.data.cameras.new('Cam')
    cam = bpy.data.objects.new('Cam', cd)
    sc.collection.objects.link(cam)
    sc.camera = cam
    sc.render.image_settings.file_format = 'PNG'

    col_new = bpy.data.collections['KAG45M_Concept']
    col_leg = bpy.data.collections['Legacy_Canted']
    leg_ob  = bpy.data.objects['Legacy_Canted_MM']

    def set_vis(show_new, show_leg):
        for o in col_new.objects: o.hide_render = not show_new
        for o in col_leg.objects: o.hide_render = not show_leg

    def snap(fname, rx, ry, loc, tgt, lens=58.0, ortho=None):
        sc.render.resolution_x = rx
        sc.render.resolution_y = ry
        aim(cam, loc, tgt, lens=lens, ortho_scale=ortho)
        sc.render.filepath = str(work_dir / fname)
        bpy.ops.render.render(write_still=True)

    # Plate 1: Hero Dual-Angle (full grip with comfortable studio margins)
    set_vis(True, False)
    snap('r_hero_port.png', 1120, 840, (-152,  195,   28), (0, 26, -42), lens=50.0)
    snap('r_hero_stbd.png', 1120, 840, ( 142, -148,   10), (0, 24, -40), lens=52.0)

    # Plate 2: 4-View Orthographic (clean engineering margins on all 4 views)
    snap('r_ortho_front.png', 960, 720, ( 220,   26,  -41), (0, 26, -41), ortho=145.0)
    snap('r_ortho_port.png',  960, 720, (   0,  220,  -41), (0,  0, -41), ortho=145.0)
    snap('r_ortho_stbd.png',  960, 720, (   0, -220,  -41), (0,  0, -41), ortho=145.0)
    snap('r_ortho_cap.png',   960, 720, (  25,  170, -195), (0, 32, -48), ortho=122.0)

    # Plate 3: 1:1 Legacy vs New Side-by-Side Comparison (full unobstructed dual framing)
    set_vis(True, True)
    leg_ob.location = Vector((-64.0, 0.0, 0.0))
    snap('r_cmp_front.png', 1120, 800, ( 185, -158,   -6), (-32, 26, -42), lens=48.0)
    snap('r_cmp_port.png',  1120, 800, (-188,  225,   32), (-32, 26, -42), lens=48.0)
    leg_ob.location = Vector((0.0, 0.0, 0.0))

    # Plate 4: 4 Macro Craft Detail Closeups
    set_vis(True, False)
    snap('r_mac_clamp.png', 960, 640, (  48, -76,   10), ( 0, -10,  -9), lens=65.0)
    snap('r_mac_cheek.png', 960, 640, ( -46,  92,   26), ( 0,  15, -13), lens=60.0)
    snap('r_mac_knurl.png', 960, 640, ( -66,  92,  -22), ( 0,  34, -47), lens=65.0)
    snap('r_mac_cap.png',   960, 640, ( -48, 128, -118), ( 0,  58, -70), lens=68.0)

    print('CG_RAW_RENDERS_DONE', flush=True)
