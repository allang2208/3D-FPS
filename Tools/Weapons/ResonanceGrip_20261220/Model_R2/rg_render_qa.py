"""Ergonomic Resonance Foregrip (HRX-8M) Model R2 | Step 5: Blender Cycles CPU 4K PBR Low-Poly LOD0 QA Studio Renderer."""
from pathlib import Path
import sys, bpy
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
    args = sys.argv[sys.argv.index('--') + 1:]
    dst, work = Path(args[0]).resolve(), Path(args[1]).resolve()

    bpy.ops.wm.open_mainfile(filepath=str(dst / 'HRX8M_Master.blend'))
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
    sc.view_settings.exposure = 0.42

    w = bpy.data.worlds.new('HRX_QA')
    w.use_nodes = True
    bg = w.node_tree.nodes['Background']
    bg.inputs['Color'].default_value = (0.044, 0.050, 0.062, 1.0)
    bg.inputs['Strength'].default_value = 0.78
    sc.world = w

    ctr = Vector((8.0, 0.0, -64.0))
    add_area(sc, 'Key',   ( 170,  210,   95), ctr, 380000, 220, 160, (1.0, 0.98, 0.95))
    add_area(sc, 'Fill',  (-175, -200,   65), ctr, 310000, 220, 160, (0.90, 0.95, 1.0))
    add_area(sc, 'Rim',   (-115,  215, -135), ctr, 230000, 210, 140, (0.94, 0.97, 1.0))
    add_area(sc, 'Top',   (  15,   15,  210), ctr, 185000, 220, 220, (1.0, 1.0, 1.0))
    add_area(sc, 'Under', ( 120, -110, -210), ctr, 185000, 180, 150, (0.92, 0.95, 1.0))

    cd = bpy.data.cameras.new('Cam')
    cam = bpy.data.objects.new('Cam', cd)
    sc.collection.objects.link(cam)
    sc.camera = cam
    sc.render.resolution_x = 1200
    sc.render.resolution_y = 750
    sc.render.image_settings.file_format = 'PNG'

    lod0 = bpy.data.objects['SM_HRX8M_LOD0']
    lod1 = bpy.data.objects['SM_HRX8M_LOD1']
    lod2 = bpy.data.objects['SM_HRX8M_LOD2']

    def show(*obs):
        for o in (lod0, lod1, lod2):
            o.hide_render = o not in obs

    def snap(fname, loc, tgt, lens=54.0):
        aim(cam, loc, tgt, lens)
        sc.render.filepath = str(work / fname)
        bpy.ops.render.render(write_still=True)

    show(lod0)
    # 1) Port Hero 3/4 (1P primary face: /// HRX-8M, EXO-7075, QD, upper/lower floating dampers, diamond grip!)
    snap('qa_01_Hero_Port.png',  (-102,  302,  -30), (  4, 0, -66), 50.0)
    # 2) Starboard Hero 3/4 (MIL-STD-1913, T25 3.5NM, 7075-T6, scalloped clamp jaw & Torx bolts!)
    snap('qa_02_Hero_Stbd.png',  ( 108, -302,  -30), (  4, 0, -66), 50.0)
    # 3) Macro: Port Top Rail (/// HRX-8M, EXO-7075, QD, Upper Floating Bronze Damper + Thumb Arch)
    snap('qa_03_Mac_PortTop.png',( -25,  135,  -12), (-16, 8, -16), 62.0)
    # 4) Macro: Starboard Clamp Jaw (MIL-STD-1913 / T25 3.5NM / 7075-T6 / Torx T25 / Forward Pocket)
    snap('qa_04_Mac_StbdTop.png',(  22, -135,   -8), ( 12,-8, -12), 62.0)
    # 5) Macro: 4K Baked 3D Micro-Diamond Grip + Curved 5-Vent Front Truss + Lower Floating Damper
    snap('qa_05_Mac_GripBot.png',(  38,  155,  -72), ( 22, 6, -84), 60.0)
    # 6) LOD0 / LOD1 / LOD2 Side-by-Side Trio Proof
    lod0.location = (  0,  78, 0)
    lod1.location = (  0,   0, 0)
    lod2.location = (  0, -78, 0)
    show(lod0, lod1, lod2)
    snap('qa_06_LOD_Trio.png',   (-195,  310,  -20), (  6, 0, -64), 46.0)
    lod0.location = lod1.location = lod2.location = (0, 0, 0)

    print('RG_QA_RAW_RENDER_DONE', flush=True)
