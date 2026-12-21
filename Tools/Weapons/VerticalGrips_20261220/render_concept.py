"""Vertical Foregrips Concept R1 Duo (VGR-90S & SVF-4K) — Cycles CPU OIDN Raw Shot Renderer.
Renders 12 studio shots into work_dir; compose_concept.py stitches & labels the 4 review plates.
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

    w = bpy.data.worlds.new('VG_Studio')
    w.use_nodes = True
    bg = w.node_tree.nodes['Background']
    bg.inputs['Color'].default_value = (0.044, 0.050, 0.062, 1.0)
    bg.inputs['Strength'].default_value = 0.72
    sc.world = w

    ctr = Vector((0.0, 0.0, -50.0))
    add_area(sc, 'Key',   ( 150,  185,  110), ctr, 310000, 200, 150, (1.0, 0.98, 0.95))
    add_area(sc, 'Fill',  (-155, -180,   75), ctr, 230000, 220, 150, (0.88, 0.94, 1.0))
    add_area(sc, 'Rim',   (-110,  165, -110), ctr, 185000, 200, 120, (0.94, 0.97, 1.0))
    add_area(sc, 'Top',   (   0,    0,  200), ctr, 160000, 200, 200, (1.0, 1.0, 1.0))
    add_area(sc, 'Under', ( 110, -110, -180), ctr, 165000, 160, 140, (0.92, 0.95, 1.0))

    cd = bpy.data.cameras.new('Cam')
    cam = bpy.data.objects.new('Cam', cd)
    sc.collection.objects.link(cam)
    sc.camera = cam
    sc.render.image_settings.file_format = 'PNG'

    col_vg  = bpy.data.collections['VGR90S_Concept']
    col_tvg = bpy.data.collections['SVF4K_Concept']
    leg_vg  = bpy.data.objects['Legacy_VG_M4']
    leg_tvg = bpy.data.objects['Legacy_TVG_M4']

    # Preserve every part & stencil's exact authored local origin! Never overwrite with raw dx/dy!
    ORIG_LOC = {o: o.location.copy() for o in list(col_vg.objects) + list(col_tvg.objects) + [leg_vg, leg_tvg]}

    def place_col(col, dx=0.0, dy=0.0):
        off = Vector((dx, dy, 0.0))
        for o in col.objects:
            o.location = ORIG_LOC[o] + off

    def set_vis(vg, tvg, lvg, ltvg):
        for o in col_vg.objects:  o.hide_render = not vg
        for o in col_tvg.objects: o.hide_render = not tvg
        leg_vg.hide_render  = not lvg
        leg_tvg.hide_render = not ltvg

    def snap(fname, rx, ry, loc, tgt, lens=55.0, ortho=None):
        sc.render.resolution_x = rx
        sc.render.resolution_y = ry
        aim(cam, loc, tgt, lens=lens, ortho_scale=ortho)
        sc.render.filepath = str(work_dir / fname)
        bpy.ops.render.render(write_still=True)

    # --- PLATE 1: Hero Duo (Port 3/4 + Starboard 3/4) with comfortable studio margins ---
    place_col(col_vg,   36.0, 0.0)
    place_col(col_tvg, -36.0, 0.0)
    set_vis(True, True, False, False)
    snap('r_hero_port.png', 1120, 840, (-86,  265,   -6), (0, 0, -49), lens=50.0)
    place_col(col_vg,  -36.0, 0.0)
    place_col(col_tvg,  36.0, 0.0)
    snap('r_hero_stbd.png', 1120, 840, ( 86, -265,   -6), (0, 0, -49), lens=50.0)

    # --- PLATE 2: 4-View Orthographic Duo Sheet (generous blueprint margins!) ---
    place_col(col_vg,   38.0, 0.0)
    place_col(col_tvg, -38.0, 0.0)
    snap('r_ortho_port.png',  960, 720, (   0,  260,  -49), (0, 0, -49), ortho=170.0)
    place_col(col_vg,  -38.0, 0.0)
    place_col(col_tvg,  38.0, 0.0)
    snap('r_ortho_stbd.png',  960, 720, (   0, -260,  -49), (0, 0, -49), ortho=170.0)
    place_col(col_vg,   0.0, -30.0)
    place_col(col_tvg,  0.0,  30.0)
    snap('r_ortho_front.png', 960, 720, ( 260,    0,  -49), (0, 0, -49), ortho=170.0)
    place_col(col_vg,   34.0, 0.0)
    place_col(col_tvg, -34.0, 0.0)
    snap('r_ortho_bot.png',   960, 720, (   0,   65, -265), (0, 0, -68), ortho=138.0)

    # --- PLATE 3: 1:1 Legacy vs Upgraded Comparison (full top-to-bottom framing!) ---
    place_col(col_vg, -32.0, 0.0)
    leg_vg.location = ORIG_LOC[leg_vg] + Vector((32.0, 0.0, 0.0))
    set_vis(True, False, True, False)
    snap('r_cmp_vg.png',  1120, 800, (-84,  265,   -8), (0, 0, -50), lens=50.0)
    leg_vg.location = ORIG_LOC[leg_vg]

    place_col(col_tvg, -36.0, 0.0)
    leg_tvg.location = ORIG_LOC[leg_tvg] + Vector((36.0, 0.0, 0.0))
    set_vis(False, True, False, True)
    snap('r_cmp_tvg.png', 1120, 800, (-88,  275,   -8), (0, 0, -49), lens=50.0)
    leg_tvg.location = ORIG_LOC[leg_tvg]

    # --- PLATE 4: 4 Macro Craft Detail Closeups ---
    place_col(col_vg, 0.0, 0.0); place_col(col_tvg, 0.0, 0.0)
    set_vis(True, False, False, False)
    snap('r_mac_vg_top.png',  960, 640, (-46,   86,   10), (0, 2, -15), lens=58.0)
    snap('r_mac_vg_bot.png',  960, 640, (-68,  112, -118), (0, 0, -76), lens=54.0)
    set_vis(False, True, False, False)
    snap('r_mac_tvg_top.png', 960, 640, (-54,  100,   14), (0, 2, -13), lens=56.0)
    snap('r_mac_tvg_mid.png', 960, 640, ( 78, -124,  -34), (0, 0, -48), lens=52.0)

    print('VG_CONCEPT_RAW_RENDERS_DONE', flush=True)
