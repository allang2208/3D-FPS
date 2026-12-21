"""Ergonomic Resonance Foregrip Concept R1 (HRX-8M) — Cycles CPU OIDN Raw Shot Renderer.
Renders 12 studio shots (including 1:1 Legacy Comparison & real 4-finger gloved-hand fit proof) into work_dir;
compose_concept.py stitches & labels the 4 review plates.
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
    sc.view_settings.exposure = 0.38

    w = bpy.data.worlds.new('ERG_Studio')
    w.use_nodes = True
    bg = w.node_tree.nodes['Background']
    bg.inputs['Color'].default_value = (0.044, 0.050, 0.062, 1.0)
    bg.inputs['Strength'].default_value = 0.72
    sc.world = w

    ctr = Vector((0.0, 0.0, -64.0))
    add_area(sc, 'Key',   ( 195,  240,  135), ctr, 440000, 260, 180, (1.0, 0.98, 0.95))
    add_area(sc, 'Fill',  (-195, -240,   90), ctr, 340000, 260, 180, (0.88, 0.94, 1.0))
    add_area(sc, 'Rim',   (-130,  210, -145), ctr, 260000, 240, 140, (0.94, 0.97, 1.0))
    add_area(sc, 'Front', ( 240,   50,  -45), ctr, 220000, 180, 160, (0.96, 0.98, 1.0))
    add_area(sc, 'Top',   (   0,    0,  260), ctr, 210000, 260, 240, (1.0, 1.0, 1.0))
    add_area(sc, 'Under', ( 140, -150, -235), ctr, 230000, 200, 180, (0.92, 0.95, 1.0))

    cd = bpy.data.cameras.new('Cam')
    cam = bpy.data.objects.new('Cam', cd)
    sc.collection.objects.link(cam)
    sc.camera = cam
    sc.render.image_settings.file_format = 'PNG'

    col_hrx = bpy.data.collections['HRX8M_Concept']
    leg_ob  = bpy.data.objects['Legacy_RG_M4']
    glv_ob  = bpy.data.objects['Ref_Glove_4F']
    arm_ob  = bpy.data.objects['Ref_Arm_4F']

    ORIG_LOC = {o: o.location.copy() for o in list(col_hrx.objects) + [leg_ob, glv_ob, arm_ob]}

    def shift_col(col, dx=0.0, dy=0.0, dz=0.0):
        off = Vector((dx, dy, dz))
        for o in col.objects:
            o.location = ORIG_LOC[o] + off

    def set_vis(hrx=True, leg=False, glv=False, arm=False):
        for o in col_hrx.objects:
            o.hide_render = not hrx
        leg_ob.hide_render = not leg
        glv_ob.hide_render = not glv
        arm_ob.hide_render = not arm

    def snap(fname, rx, ry, loc, tgt, lens=55.0, ortho=None):
        sc.render.resolution_x = rx
        sc.render.resolution_y = ry
        aim(cam, loc, tgt, lens=lens, ortho_scale=ortho)
        sc.render.filepath = str(work_dir / fname)
        bpy.ops.render.render(write_still=True)

    # --- PLATE 1: Hero Dual Angle (Port 3/4 + Starboard 3/4) ---
    shift_col(col_hrx, 0.0, 0.0, 0.0)
    set_vis(hrx=True)
    snap('r_hero_port.png', 1120, 840, (-125,  310,   -18), ( 0, 0, -64), lens=50.0)
    snap('r_hero_stbd.png', 1120, 840, ( 125, -310,   -18), ( 0, 0, -64), lens=50.0)

    # --- PLATE 2: 4-View Orthographic Engineering Sheet ---
    snap('r_ortho_port.png',  960, 720, (   0,  340,  -66), ( 0, 0, -66), ortho=215.0)
    snap('r_ortho_stbd.png',  960, 720, (   0, -340,  -66), ( 0, 0, -66), ortho=215.0)
    snap('r_ortho_front.png', 960, 720, ( 340,    0,  -66), ( 0, 0, -66), ortho=212.0)
    snap('r_ortho_bot.png',   960, 720, (-155,   88, -325), ( 5, 0, -68), ortho=240.0)

    # --- PLATE 3: 1:1 Legacy Comparison + Real 4-Finger Gloved Hand Fit Proof ---
    leg_ob.location = ORIG_LOC[leg_ob] + Vector(( 92.0, 0.0, 0.0))
    shift_col(col_hrx, -92.0, 0.0, 0.0)
    set_vis(hrx=True, leg=True, glv=False)
    snap('r_cmp_legacy.png', 1120, 840, (0, 420, -66), (0, 0, -66), ortho=365.0)

    shift_col(col_hrx, 0.0, 0.0, 0.0)
    glv_ob.location = ORIG_LOC[glv_ob]
    set_vis(hrx=True, leg=False, glv=True)
    snap('r_cmp_glove.png', 1120, 840, (-125, -265, -45), (-5, 5, -64), lens=48.0)

    # --- PLATE 4: 4 Macro Craftsmanship Close-ups ---
    set_vis(hrx=True, leg=False, glv=False)
    # 04A: Port Hero Plaque '/// HRX-8M' + Upper Bronze Harmonic Damper + Full 8-Notch Bronze QD Socket
    snap('r_mac_qd_plaque.png', 960, 720, (-34,  182,    0), (-30, 8, -18), lens=62.0)
    # 04B: Starboard Satin Titanium MIL-STD-1913 Clamp Jaw + Torx T25 Bolts + CNC Slots
    snap('r_mac_stbd_clamp.png', 960, 720, ( 22, -155,   2), ( -2, -10, -13), lens=62.0)
    # 04C: 20.8-deg Ergonomic Grip + 3D Micro-Diamond Panel + CNC Collar Strap + 7 Rear Palm Ribs
    snap('r_mac_grip_scale.png', 960, 720, (-92,  135, -62), (-10, 4, -71), lens=60.0)
    # 04D: Front 5-Tooth Barricade Nose + Stepped Titanium Plate + Lower Bronze Harmonic Bar + DLC Skid Pad
    snap('r_mac_barricade.png', 960, 720, ( 185,  145, -70), ( 44, 0, -78), lens=54.0)

    print('ERG_CONCEPT_RENDERS_OK', flush=True)
