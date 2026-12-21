"""RD-01 Model R2 | Step 6a: Render 5 finished 4K PBR Cycles studio photographs directly from
RD01_Master.blend (Collection 01: actual baked 4K PBR Game Low-Poly LOD0 — ZERO high-poly overlay!)
PLUS 9 individual close-up studio adapter-fit renders directly from RD01_Fitted.blend covering
ALL 21 weapons (all 5 structural mount families & all 6 bespoke weapon adapters).
"""
from pathlib import Path
import sys, json, math
import bpy, numpy as np
from mathutils import Vector, Matrix

sys.dont_write_bytecode = True
args = sys.argv[sys.argv.index('--') + 1:]
dst, work, review = Path(args[0]).resolve(), Path(args[1]).resolve(), Path(args[2]).resolve()
review.mkdir(parents=True, exist_ok=True)
inline_dir = review / 'Inline'
inline_dir.mkdir(exist_ok=True)
fit_dir = work / 'FitRenders'
fit_dir.mkdir(exist_ok=True)

def configure_cycles(scene, exposure=0.14):
    scene.render.engine = 'CYCLES'
    # Use CPU + Embree + CPU OIDN to avoid GPU VRAM thrashing when UnrealEditor / other GPU apps are open!
    scene.cycles.device = 'CPU'
    scene.render.threads_mode = 'AUTO'
    scene.render.film_transparent = True
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 4
    scene.cycles.transmission_bounces = 4
    scene.cycles.transparent_max_bounces = 6
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = 'OPENIMAGEDENOISE'
    scene.cycles.denoising_use_gpu = False
    scene.cycles.adaptive_threshold = 0.02
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGBA'
    scene.render.image_settings.color_depth = '8'
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'
    scene.view_settings.exposure = exposure

# ==============================================================================
# PART A: 5 Hero Studio 4K PBR Renders directly from RD01_Master.blend (mm units)
# ==============================================================================
bpy.ops.wm.open_mainfile(filepath=str(dst / 'RD01_Master.blend'), load_ui=False, use_scripts=False)
bpy.context.preferences.filepaths.save_version = 0
scene = bpy.context.scene

# Ensure ONLY Collection 01 (actual baked 4K PBR LOD0) is visible!
for col in scene.collection.children:
    keep = col.name.startswith('01 ')
    col.hide_render = not keep
    col.hide_viewport = not keep

studio = bpy.data.collections.new('99  Studio Rig')
scene.collection.children.link(studio)

world = bpy.data.worlds.new('RD01 PBR Studio')
scene.world = world
world.use_nodes = True
world.node_tree.nodes['Background'].inputs[0].default_value = (0.58, 0.64, 0.72, 1.0)
world.node_tree.nodes['Background'].inputs[1].default_value = 0.58

def softbox_mm(name, pos, w, h, energy, tint, target=(0, 0, 22)):
    dat = bpy.data.lights.new(name, 'AREA')
    dat.color = tint; dat.shape = 'RECTANGLE'
    dat.size = w; dat.size_y = h; dat.energy = energy
    ob = bpy.data.objects.new(name, dat)
    studio.objects.link(ob)
    ob.location = Vector(pos)
    ob.rotation_euler = (Vector(target) - ob.location).to_track_quat('-Z', 'Y').to_euler()
    return ob

softbox_mm('Key | silk',               (-68, -88, 128), 152, 66, 230000, (1.00, 0.97, 0.94))
softbox_mm('Right | cool rim strip',   ( 68,  66,  92), 130, 22, 240000, (0.76, 0.88, 1.00))
softbox_mm('Top | broad highlight',    ( 12,  46, 146), 125, 88, 115000, (1.00, 0.99, 0.98))
softbox_mm('Port | machined edge',     ( 52,-106,  28),  92, 82,  86000, (0.86, 0.93, 1.00))
softbox_mm('Starboard | turret fill',  ( 42, 106,  36),  92, 82,  90000, (0.94, 0.96, 1.00))
softbox_mm('Front | dichroic sheen',   (-118,-36,  56),  64, 88,  94000, (0.82, 0.96, 0.98), (-21, 0, 32))
softbox_mm('Rear | ADS edge kicker',   ( 116,-24,  58),  44, 72,  76000, (0.98, 0.94, 0.88), (-15, 0, 28))
softbox_mm('Return | under clamp',     (-38, -52, -74), 124, 38,  52000, (0.88, 0.94, 1.00))
softbox_mm('Glint | glass reflection', (-92,  62,  66),  42, 16,  42000, (0.76, 1.00, 0.94), (-21, 0, 32))

configure_cycles(scene, exposure=0.14)

cam_d = bpy.data.cameras.new('RD01_QA_Cam')
cam_o = bpy.data.objects.new('RD01_QA_Cam', cam_d)
studio.objects.link(cam_o)
scene.camera = cam_o
cam_d.clip_start = 0.4; cam_d.clip_end = 2500.0
cam_d.type = 'PERSP'; cam_d.sensor_fit = 'HORIZONTAL'

master_views = {
    '01_Front':     ((-0.96, -1.08, 0.40), 102.0, (  0.0,   0.0, 19.8), 2000, 1440, 44),
    '02_Rear':      (( 1.04,  1.02, 0.46), 102.0, (  0.0,   0.0, 19.8), 2000, 1440, 44),
    '03_Optics':    ((-0.86, -0.56, 0.38),  54.0, (-12.5,   0.0, 26.8), 1800, 1350, 44),
    '04_Nameplate': ((-0.08, -1.00, 0.16),  52.0, (  5.5, -13.0,  8.6), 1800, 1350, 44),
    # True 1P ADS optical eye-line aligned directly through (-21.25, 0.0, +32.50) mm ballistic reticle center!
    '05_ADS':       (( 1.00,  0.00, 0.00),  66.0, (-21.25,  0.0, 32.50), 1800, 1350, 44),
}

dist = 320.0
for vname, (vdir, sc_mm, tgt_mm, w, h, smp) in master_views.items():
    vn = Vector(vdir).normalized()
    tgt = Vector(tgt_mm)
    cam_o.location = tgt + vn * dist
    cam_o.rotation_euler = (-vn).to_track_quat('-Z', 'Y').to_euler()
    cam_d.lens = dist * 36.0 / sc_mm
    scene.render.resolution_x = w; scene.render.resolution_y = h
    scene.cycles.samples = smp
    out_raw = inline_dir / f'RD01_R2_{vname}_raw.png'
    scene.render.filepath = str(out_raw)
    print(f'Rendering Master PBR QA: {vname} ({w}x{h} @ {smp} spp)', flush=True)
    bpy.ops.render.render(write_still=True)

# ==============================================================================
# PART B: 9 Weapon Rail & Bespoke Adapter Fit Close-ups from RD01_Fitted.blend (m units)
# ==============================================================================
bpy.ops.wm.open_mainfile(filepath=str(dst / 'RD01_Fitted.blend'), load_ui=False, use_scripts=False)
bpy.context.preferences.filepaths.save_version = 0
scene = bpy.context.scene

# Hide all weapon collections first
for col in scene.collection.children:
    col.hide_render = True
    col.hide_viewport = True

studio_f = bpy.data.collections.new('99  Fit Studio Rig')
scene.collection.children.link(studio_f)

world_f = bpy.data.worlds.new('RD01 Fit Studio')
scene.world = world_f
world_f.use_nodes = True
world_f.node_tree.nodes['Background'].inputs[0].default_value = (0.58, 0.64, 0.72, 1.0)
world_f.node_tree.nodes['Background'].inputs[1].default_value = 0.60

def softbox_m(name, pos_mm, w_mm, h_mm, energy_mm, tint, target_mm=(0, 0, 18)):
    dat = bpy.data.lights.new(name, 'AREA')
    dat.color = tint; dat.shape = 'RECTANGLE'
    dat.size = w_mm * 0.001; dat.size_y = h_mm * 0.001
    dat.energy = energy_mm * 1e-6
    ob = bpy.data.objects.new(name, dat)
    studio_f.objects.link(ob)
    ob.location = Vector(pos_mm) * 0.001
    ob.rotation_euler = (Vector(target_mm) * 0.001 - ob.location).to_track_quat('-Z', 'Y').to_euler()
    return ob

# In RD01_Fitted.blend: +X is forward, +Y is port (left side of weapon), +Z is up!
softbox_m('Key | silk',         ( 72,  92, 130), 160, 70, 240000, (1.00, 0.97, 0.94))
softbox_m('Rim | cool strip',   (-70, -68,  92), 135, 24, 240000, (0.76, 0.88, 1.00))
softbox_m('Top | fill',         (-12, -46, 146), 125, 88, 120000, (1.00, 0.99, 0.98))
softbox_m('Port | adapter rim', (-45, 108,  10),  92, 82,  95000, (0.86, 0.93, 1.00))
softbox_m('Under | rail fill',  ( 36,  52, -78), 130, 44,  78000, (0.90, 0.95, 1.00))
softbox_m('Front | sheen',      (118,  36,  56),  64, 88,  90000, (0.84, 0.96, 0.98))

configure_cycles(scene, exposure=0.16)

cam_fd = bpy.data.cameras.new('Fit_Cam')
cam_fo = bpy.data.objects.new('Fit_Cam', cam_fd)
studio_f.objects.link(cam_fo)
scene.camera = cam_fo
cam_fd.clip_start = 0.001; cam_fd.clip_end = 20.0
cam_fd.type = 'PERSP'; cam_fd.sensor_fit = 'HORIZONTAL'

# 9 representative fitted weapon configs covering ALL 21 weapons (all 5 mount architectures)
fit_keys = [
    'M4_SVCh',       # 13 Canonical 1.00x Picatinny rifles/shotguns/LMGs
    'HK416',         # 1.00x Picatinny baked -5 deg cant + 90 deg yaw
    'M16A2',         # 1.00x LowPlate + M16A2 Carry-Handle Rail Mount
    'ASH12',         # 1.00x LowPlate + ASH-12 OpticShoe
    'RSH12',         # 0.78x Picatinny Rail (Z=-3.50 mm)
    'M1911',         # 0.62x LowPlate + M1911 Sculpted Slide Adapter
    'G18',           # 0.62x LowPlate + G18 Slide Mount
    'PitViper2011',  # 0.62x LowPlate (Z=-3.44 mm) + PitViper2011 Adapter
    'DanWesson715',  # 0.62x LowPlate + Curved 715 Revolver Rib Mount
]

for key in fit_keys:
    col = bpy.data.collections[key]
    col.hide_render = False
    col.hide_viewport = False
    ob = next(o for o in col.objects if o.type == 'MESH')

    # Save transform so RD01_Fitted.blend is never altered (we don't save it anyway)
    orig_loc = ob.location.copy()
    orig_rot = ob.rotation_euler.copy()

    # For HK416, remove only the +90 deg Z yaw so the true -5 deg cant is visibly shown!
    if key == 'HK416':
        ob.rotation_euler = (0.0, 0.0, -math.pi * 0.5)
        bpy.context.view_layer.update()

    # Temporarily center object into the studio lighting sweet spot (0, 0, 18 mm) without altering RD01_Fitted.blend!
    pts_w0 = np.array([ob.matrix_world @ v.co for v in ob.data.vertices])
    ctr0 = Vector((pts_w0.min(axis=0) + pts_w0.max(axis=0)) * 0.5)
    ob.location += Vector((0.0, 0.0, 0.018)) - ctr0
    bpy.context.view_layer.update()

    # Compute world-space bounding box to frame tightly with generous margin!
    pts_w = np.array([ob.matrix_world @ v.co for v in ob.data.vertices])
    mn, mx = pts_w.min(axis=0), pts_w.max(axis=0)
    ctr = Vector((mn + mx) * 0.5)
    ext = mx - mn
    span_m = float(max(ext[0] * 1.05, ext[1] * 1.15, ext[2] * 1.25)) * 1.34

    # Front-port 3/4 view (in UE/Fitted coords: +X fwd, +Y port -> camera at (+0.98, +1.12, +0.34))
    vdir = Vector((0.92, 1.12, 0.32)).normalized()
    if key == 'M16A2':
        vdir = Vector((0.72, 1.18, 0.28)).normalized()
        span_m = float(max(ext[0] * 0.96, ext[2] * 1.28)) * 1.24
    elif key == 'HK416':
        # Show slight front-on 3/4 so the -5 deg cant angle is immediately readable!
        vdir = Vector((1.28, 0.55, 0.22)).normalized()
        span_m *= 1.06

    dist_m = 0.36
    cam_fo.location = ctr + vdir * dist_m
    cam_fo.rotation_euler = (-vdir).to_track_quat('-Z', 'Y').to_euler()
    cam_fd.lens = dist_m * 36.0 / span_m

    scene.render.resolution_x = 960
    scene.render.resolution_y = 700
    scene.cycles.samples = 32
    out_fit = fit_dir / f'fit_{key}.png'
    scene.render.filepath = str(out_fit)
    print(f'Rendering Fit QA: {key:14s} ext_mm={np.round(ext*1000,1).tolist()}', flush=True)
    bpy.ops.render.render(write_still=True)

    ob.location = orig_loc
    ob.rotation_euler = orig_rot
    col.hide_render = True
    col.hide_viewport = True

print('RD01_PBR_RENDER_DONE', flush=True)
