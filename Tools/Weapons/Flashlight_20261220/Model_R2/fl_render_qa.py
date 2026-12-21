"""FL-01 Model R2 | Step 6: Render 6 finished 4K PBR Cycles studio photographs directly from saved FL01_Master.blend
(Collection 01: actual baked 4K PBR Game Low-Poly LOD0 — zero High-Poly overlay!)
and compose a high-res Multi-UV + PBR Texture Suite QA Sheet.
Run in Blender 5.1 background:
  blender --background --factory-startup --disable-autoexec --python-exit-code 1 \
    --python Tools/Weapons/Flashlight_20261220/Model_R2/fl_render_qa.py -- <dst-dir> <review-dir> [view ...]
"""
from pathlib import Path
import sys, json, bpy
from mathutils import Vector

sys.dont_write_bytecode = True
args = sys.argv[sys.argv.index('--') + 1:]
dst, review = Path(args[0]).resolve(), Path(args[1]).resolve()
req = args[2:]
review.mkdir(parents=True, exist_ok=True)
inline_dir = review / 'Inline'
inline_dir.mkdir(exist_ok=True)

bpy.ops.wm.open_mainfile(filepath=str(dst / 'FL01_Master.blend'), load_ui=False, use_scripts=False)
bpy.context.preferences.filepaths.save_version = 0
scene = bpy.context.scene

# Ensure ONLY Collection 01 (actual 4K PBR Game LOD0 components) is visible; hide LOD1/2 and High-Poly archive!
for col in scene.collection.children:
    keep = col.name.startswith('01 ')
    col.hide_render = not keep
    col.hide_viewport = not keep

# Studio sweep backdrop + broad strip lights (matching RL-01 / BL-01 Model_R2/R3 4K finish photography)
studio = bpy.data.collections.new('99  Studio Rig')
scene.collection.children.link(studio)

world = bpy.data.worlds.new('FL01 PBR Studio')
scene.world = world
world.use_nodes = True
world.node_tree.nodes['Background'].inputs[0].default_value = (0.52, 0.58, 0.66, 1.0)
world.node_tree.nodes['Background'].inputs[1].default_value = 0.52

def box(name, pos_mm, w_mm, h_mm, energy, tint, target_mm=(0, 0, -2)):
    dat = bpy.data.lights.new(name, 'AREA')
    dat.color = tint; dat.shape = 'RECTANGLE'
    dat.size = w_mm * 0.001; dat.size_y = h_mm * 0.001
    # Master blend is in meters (scale_length=1.0), so scale energy by 1e-6 from mm-space lights!
    dat.energy = energy * 1e-6
    ob = bpy.data.objects.new(name, dat)
    studio.objects.link(ob)
    ob.location = Vector(pos_mm) * 0.001
    ob.rotation_euler = (Vector(target_mm) * 0.001 - ob.location).to_track_quat('-Z', 'Y').to_euler()
    return ob

box('Key | silk',               (-72, -92, 128), 168, 68, 250000, (1.00, 0.97, 0.94))
box('Right | cool rim strip',   ( 74,  64,  88), 135, 18, 265000, (0.76, 0.88, 1.00))
box('Top | broad highlight',    ( 22,  56, 138), 130, 92, 115000, (1.00, 0.99, 0.98))
box('Side | brushed edge',      ( 68,-108,  14),  96, 86,  86000, (0.86, 0.93, 1.00))
box('Aperture | optical strip', (-115, 48,  -4),  28, 96,  52000, (0.96, 0.98, 1.00))
box('Front | soft fill',        (-140,-48,  36),  68, 92,  82000, (0.85, 0.92, 1.00))
box('Return | low kicker',      (-46, -54, -98), 138, 36,  56000, (0.88, 0.94, 1.00))
box('Heel | warm strip',        (128,  10,  26),  16, 88,  78000, (1.00, 0.93, 0.84))
box('Reflector | deep rim',     (-165,-38,  42),  44, 44,  62000, (0.94, 0.97, 1.00), (-46, 0, 0))
box('Foot | clamp accent',      ( 96, -66, -54),  42, 16,  32000, (0.95, 0.97, 1.00))

# Studio pearl-grey gradient background via compositing or clean cyclorama plane?
# Render transparent RGBA then composite cleanly on subtle pearl studio backdrop in post (fast, crisp, zero floor noise!)
scene.render.engine = 'CYCLES'
prefs = bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type = 'OPTIX'
devices = prefs.get_devices_for_type('OPTIX')
if any(d.type == 'OPTIX' for d in devices):
    for d in devices:
        d.use = (d.type == 'OPTIX')
    scene.cycles.device = 'GPU'

scene.render.film_transparent = True
scene.cycles.max_bounces = 8
scene.cycles.diffuse_bounces = 3
scene.cycles.glossy_bounces = 6
scene.cycles.transmission_bounces = 6
scene.cycles.transparent_max_bounces = 8
scene.cycles.use_denoising = True
scene.cycles.adaptive_threshold = 0.015
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_mode = 'RGBA'
scene.render.image_settings.color_depth = '8'
scene.view_settings.view_transform = 'AgX'
scene.view_settings.look = 'AgX - Medium High Contrast'
scene.view_settings.exposure = 0.12

# 6 Finished 4K PBR Studio Showcase Cameras (dir, ortho_scale_mm, target_mm, width, height, samples)
views = {
    '01_Front':     ((-1.02, -1.00,  0.46), 146, (  0.0,  0.0, -2.5), 2560, 1720, 64),
    '02_Rear':      (( 1.08,  1.00,  0.54), 146, (  2.0,  0.0, -2.5), 2560, 1720, 64),
    '03_Optics':    ((-1.00, -0.44,  0.24),  50, (-48.0, -0.5,  0.4), 2200, 1650, 64),
    '04_Nameplate': ((-0.16, -1.00,  0.22),  64, (  2.0, -8.5, -1.5), 2200, 1650, 56),
    '05_Controls':  ((-0.36, -0.68,  1.00),  76, ( -4.0, -2.0,  8.0), 2200, 1650, 56),
    '06_TailClamp': (( 0.72, -1.00,  0.28),  86, ( 26.0, -4.0, -5.5), 2200, 1650, 56),
}

cam_data = bpy.data.cameras.new('PBR_QA_Cam')
cam_obj = bpy.data.objects.new('PBR_QA_Cam', cam_data)
studio.objects.link(cam_obj)
scene.camera = cam_obj
cam_data.clip_start = 0.001; cam_data.clip_end = 50.0
cam_data.type = 'PERSP'; cam_data.sensor_fit = 'HORIZONTAL'

dist_m = 0.34
meta_frames = {}
for name, (vdir, scale_mm, target_mm, w, h, smp) in views.items():
    if req and name not in req:
        continue
    v_n = Vector(vdir).normalized()
    tgt = Vector(target_mm) * 0.001
    cam_obj.location = tgt + v_n * dist_m
    cam_obj.rotation_euler = (-v_n).to_track_quat('-Z', 'Y').to_euler()
    cam_data.lens = dist_m * 36.0 / (scale_mm * 0.001)
    scene.render.resolution_x = w; scene.render.resolution_y = h
    scene.cycles.samples = smp
    out_raw = inline_dir / f'FL01_R2_{name}_raw.png'
    scene.render.filepath = str(out_raw)
    print(f'Rendering PBR QA: {name} ({w}x{h} @ {smp} spp)', flush=True)
    bpy.ops.render.render(write_still=True)
    meta_frames[name] = {'resolution': [w, h], 'samples': smp, 'raw': out_raw.name}

(review / 'frames.json').write_text(json.dumps(meta_frames, indent=2), encoding='utf-8')
print('FL01_PBR_RENDER_DONE', flush=True)
