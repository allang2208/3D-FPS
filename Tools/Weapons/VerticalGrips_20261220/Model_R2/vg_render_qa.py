"""Vertical Foregrips Duo (VGR-90S & SVF-4K) Model R2 | Step 5: Blender Cycles CPU 4K PBR Low-Poly LOD0 QA Studio Renderer."""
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

    bpy.ops.wm.open_mainfile(filepath=str(dst / 'VerticalGrips_Master.blend'))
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

    w = bpy.data.worlds.new('VG_QA')
    w.use_nodes = True
    bg = w.node_tree.nodes['Background']
    bg.inputs['Color'].default_value = (0.044, 0.050, 0.062, 1.0)
    bg.inputs['Strength'].default_value = 0.72
    sc.world = w

    ctr = Vector((0.0, 0.0, -52.0))
    add_area(sc, 'Key',   ( 160,  185,  105), ctr, 310000, 200, 150, (1.0, 0.98, 0.95))
    add_area(sc, 'Fill',  (-170, -175,   70), ctr, 235000, 210, 150, (0.88, 0.94, 1.0))
    add_area(sc, 'Rim',   (-110,  195,  -90), ctr, 200000, 190, 120, (0.94, 0.97, 1.0))
    add_area(sc, 'Top',   (   5,   15,  190), ctr, 160000, 200, 190, (1.0, 1.0, 1.0))
    add_area(sc, 'Under', ( 110, -110, -165), ctr, 165000, 170, 140, (0.92, 0.95, 1.0))

    cd = bpy.data.cameras.new('Cam')
    cam = bpy.data.objects.new('Cam', cd)
    sc.collection.objects.link(cam)
    sc.camera = cam
    sc.render.resolution_x = 1200
    sc.render.resolution_y = 750
    sc.render.image_settings.file_format = 'PNG'

    v0, v1, v2 = (bpy.data.objects[f'SM_VGR90S_LOD{k}'] for k in range(3))
    s0, s1, s2 = (bpy.data.objects[f'SM_SVF4K_LOD{k}']  for k in range(3))
    all_obs = (v0, v1, v2, s0, s1, s2)

    def show(*obs):
        for o in all_obs:
            o.hide_render = o not in obs

    def reset_loc():
        for o in all_obs:
            o.location = (0.0, 0.0, 0.0)

    def snap(fname, loc, tgt, lens=54.0):
        aim(cam, loc, tgt, lens)
        sc.render.filepath = str(work / fname)
        bpy.ops.render.render(write_still=True)

    # 1) Port 3/4 Duo Hero (Game-Ready LOD0 wearing 4K PBR!)
    reset_loc()
    v0.location = ( 40.0, 0.0, 0.0)
    s0.location = (-40.0, 0.0, 0.0)
    show(v0, s0)
    snap('qa_01_Duo_Port.png', (-130,  265,   22), (0, 0, -48), 46.0)

    # 2) Starboard 3/4 Duo Hero (Game-Ready LOD0 wearing 4K PBR!)
    v0.location = (-40.0, 0.0, 0.0)
    s0.location = ( 40.0, 0.0, 0.0)
    show(v0, s0)
    snap('qa_02_Duo_Stbd.png', ( 130, -265,   22), (0, 0, -48), 46.0)

    # 3) Macro VGR-90S Top: Port /// VGR-90S, QD Lever, Bronze Collar & 4K Baked Waffle (384-tri low!)
    reset_loc()
    show(v0)
    snap('qa_03_Mac_VGR_Port.png', (-42,  136,   10), (0, 10, -26), 54.0)

    # 4) Macro VGR-90S Stbd: MIL-STD-1913 / HD-7075, Star-Nut, Baked Waffle & 12-Flute Cap
    show(v0)
    snap('qa_04_Mac_VGR_Stbd.png', ( 52, -172,   12), (0, -8, -28), 50.0)

    # 5) Macro SVF-4K Top/Port: 51.4mm Titanium Clamp, /// SVF-4K, POLY-7075 & 4K Baked Micro-Diamond Panel!
    show(s0)
    snap('qa_05_Mac_SVF_Port.png', (-46,  166,    8), (0, 10, -34), 50.0)

    # 6) Macro SVF-4K Stbd: MIL-STD-1913 / T25 3.5NM, Baked Torx T25 Star Sockets & Baked Stbd Diamond Panel
    show(s0)
    snap('qa_06_Mac_SVF_Stbd.png', ( 46, -166,   14), (0, -10, -28), 50.0)

    # 7) Bonus 6-piece LOD Chain Proof (VGR LOD0/1/2 + SVF LOD0/1/2)
    reset_loc()
    v0.location = ( 120, 0, 0); v1.location = ( 72, 0, 0); v2.location = ( 24, 0, 0)
    s0.location = ( -24, 0, 0); s1.location = (-78, 0, 0); s2.location = (-132, 0, 0)
    show(v0, v1, v2, s0, s1, s2)
    sc.render.resolution_x = 2400
    sc.render.resolution_y = 700
    snap('qa_07_LOD_Chains.png', (-32,  520,   14), (-6, 0, -49), 34.0)

    reset_loc()
    print('VG_QA_RAW_RENDER_DONE', flush=True)
