"""Canted Foregrip (KAG-45M) Model R2 | Step 5: Blender Cycles CPU 4K PBR Low-Poly LOD0 QA Studio Renderer."""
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

    bpy.ops.wm.open_mainfile(filepath=str(dst / 'KAG45M_Master.blend'))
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

    w = bpy.data.worlds.new('KAG_QA')
    w.use_nodes = True
    bg = w.node_tree.nodes['Background']
    bg.inputs['Color'].default_value = (0.044, 0.050, 0.062, 1.0)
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
    sc.render.resolution_x = 1200
    sc.render.resolution_y = 750
    sc.render.image_settings.file_format = 'PNG'

    lod0 = bpy.data.objects['SM_KAG45M_LOD0']
    lod1 = bpy.data.objects['SM_KAG45M_LOD1']
    lod2 = bpy.data.objects['SM_KAG45M_LOD2']

    def show(*obs):
        for o in (lod0, lod1, lod2):
            o.hide_render = o not in obs

    def snap(fname, loc, tgt, lens=54.0):
        aim(cam, loc, tgt, lens)
        sc.render.filepath = str(work / fname)
        bpy.ops.render.render(write_still=True)

    # 1) Port Hero (LOD0 wearing baked 4K PBR!)
    show(lod0)
    snap('qa_01_Hero_Port.png',  (-152,  195,   28), (0, 26, -42), 50.0)
    # 2) Starboard Hero (LOD0 wearing baked 4K PBR!)
    snap('qa_02_Hero_Stbd.png',  ( 142, -148,   10), (0, 24, -40), 52.0)
    # 3) Macro: Starboard MIL-STD-1913 Clamp Jaw & Baked Torx T25 Star Sockets
    snap('qa_03_Mac_Clamp.png',  (  48,  -76,   10), (0, -10, -9), 65.0)
    # 4) Macro: Port /// KAG-45M Plaque + 45D CANT Cheek + Lock Collar
    snap('qa_04_Mac_Cheek.png',  ( -46,   92,   26), (0,  15,-13), 60.0)
    # 5) Macro: 4K Baked 3D Diamond Polymer Stipple (Smooth 384-tri Sleeve!) + Billet Spine + 5 Rings
    snap('qa_05_Mac_Knurl.png',  ( -64,   90,  -22), (0,  34,-47), 66.0)
    # 6) LOD0 / LOD1 / LOD2 Side-by-Side Trio Proof
    lod0.location = ( 56, 0, 0)
    lod1.location = (  0, 0, 0)
    lod2.location = (-56, 0, 0)
    show(lod0, lod1, lod2)
    snap('qa_06_LOD_Trio.png',   (-165,  255,   38), (0,  26,-42), 46.0)
    lod0.location = lod1.location = lod2.location = (0, 0, 0)

    print('CG_QA_RAW_RENDER_DONE', flush=True)
