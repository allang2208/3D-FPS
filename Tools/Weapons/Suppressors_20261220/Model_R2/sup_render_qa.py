"""Suppressors Model R2 | Step 6: Blender Cycles CPU 4K PBR Low-Poly LOD0 QA Studio Renderer."""
from pathlib import Path
import sys, bpy
from mathutils import Vector

sys.dont_write_bytecode = True

def aim_cam(cam, loc, tgt, lens=60.0):
    cam.location = Vector(loc)
    cam.rotation_euler = (Vector(tgt) - cam.location).to_track_quat('-Z', 'Y').to_euler()
    cam.data.lens = lens
    cam.data.clip_start = 1.0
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
    dst, work = Path(args[0]).resolve(), Path(args[1]).resolve()

    bpy.ops.wm.open_mainfile(filepath=str(dst / 'Suppressors_Master.blend'))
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
    sc.view_settings.exposure = 0.30

    w = bpy.data.worlds.new('SupQA')
    w.use_nodes = True
    bg = w.node_tree.nodes['Background']
    bg.inputs['Color'].default_value = (0.042, 0.048, 0.058, 1.0)
    bg.inputs['Strength'].default_value = 0.70
    sc.world = w

    nt = bpy.data.objects['SM_NT4S_LOD0']
    ks = bpy.data.objects['SM_KESTREL9K_LOD0']
    vx = bpy.data.objects['SM_VEX30M_LOD0']

    add_area('Key',   (-210, -290, 230), (-96, 0, 0), 620000, 280, 180, (1.0, 0.98, 0.95))
    add_area('Top',   ( -96,  -45, 290), (-96, 0, 10), 420000, 300, 180, (1.0, 1.0, 1.0))
    add_area('Fill',  ( 150, -270, 140), (-96, 0, 0), 240000, 300, 180, (0.88, 0.93, 1.0))
    add_area('Rim',   (-110,  260, 195), (-96, 0, 8), 420000, 320, 130, (0.94, 0.97, 1.0))
    add_area('Front', (-370,  -55,  45), (-194, 0, 0), 500000, 180, 160, (1.0, 0.98, 0.95))

    cd = bpy.data.cameras.new('Cam')
    cam = bpy.data.objects.new('Cam', cd)
    sc.collection.objects.link(cam)
    sc.camera = cam
    sc.render.resolution_x = 1280
    sc.render.resolution_y = 720
    sc.render.image_settings.file_format = 'PNG'

    def show(*obs):
        for o in (nt, ks, vx):
            o.hide_render = o not in obs

    # 1) Full Trio Hero (LOD0 with baked 4K PBR!)
    nt.location = (0, -56, 0); ks.location = (0, 0, 0); vx.location = (0, 56, 0)
    show(nt, ks, vx)
    aim_cam(cam, (-340, -290, 135), (-96, 0, 0), 48.0)
    sc.render.filepath = str(work / 'qa_01_Trio_Hero.png'); bpy.ops.render.render(write_still=True)

    # Reset to origin for individual macro shots
    nt.location = ks.location = vx.location = (0, 0, 0)

    # 2) NT4-S Macro (weld ribs + 6-prong crown + baked 4K stencil)
    show(nt)
    aim_cam(cam, (-250, -148, 50), (-128, -6, 0), 64.0)
    sc.render.filepath = str(work / 'qa_02_NT4S_Macro.png'); bpy.ops.render.render(write_still=True)

    # 3) KESTREL-9K Macro (4K baked 3D diamond knurl + full '/// KESTREL-9K TACTICAL QD' + QD spring latch!)
    show(ks)
    aim_cam(cam, (-82, -162, 34), (-62, -4, 0), 54.0)
    sc.render.filepath = str(work / 'qa_03_KESTREL9K_Macro.png'); bpy.ops.render.render(write_still=True)

    # 4) VEX-30M Heavy Front Flow-Through + Thermal Bleed Vent + Stencil Macro
    show(vx)
    aim_cam(cam, (-295, -135, 62), (-156, -4, 4), 68.0)
    sc.render.filepath = str(work / 'qa_04_VEX30M_Front.png'); bpy.ops.render.render(write_still=True)

    # 5) VEX-30M Heavy Rear HUB TiN Collar + 'VEX-30M HEAVY FLOW-THRU' Bevel Macro
    aim_cam(cam, ( 50, -155, 72), (-68, -4, 4), 58.0)
    sc.render.filepath = str(work / 'qa_05_VEX30M_Rear.png'); bpy.ops.render.render(write_still=True)

    # 6) All 3 Muzzle Front Faces side-by-side (full framing, zero edge cropping)
    nt.location = (0, -48, 0); ks.location = (0, 0, 0); vx.location = (0, 48, 0)
    show(nt, ks, vx)
    aim_cam(cam, (-420, -28, 30), (-192, 0, 0), 52.0)
    sc.render.filepath = str(work / 'qa_06_MuzzleFaces.png'); bpy.ops.render.render(write_still=True)

    print('SUP_QA_RAW_RENDER_DONE', flush=True)
