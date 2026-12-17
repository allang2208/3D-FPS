"""Render FPSGAME-standard 1x2 inventory icon (320x640 RGBA PNG) for M-440 INCENDIARY / THERMITE GRENADE.

Strictly follows prop-color-contrast-standard.md (AgX - Base Contrast, transparent alpha background,
matching XM-108 icon framing & scale so both throwables look unified in the inventory grid).

Run via Blender 5.1 (writes 768x1280 RGBA supersampled intermediate), then post-process
to exact 320x640 RGBA PNG via system python + PIL.
"""
from pathlib import Path
import bpy
from mathutils import Vector

BLEND_SRC = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\Throwables\M440Incendiary\M440_Incendiary_V1.blend")
TMP_HI = Path(r"F:\FPSGAMEData\ArtReviews\Throwables\M440Incendiary_V1\_tmp_icon_hi.png")
TMP_HI.parent.mkdir(parents=True, exist_ok=True)

bpy.ops.wm.open_mainfile(filepath=str(BLEND_SRC))
scene = bpy.context.scene

# Configure Cycles GPU (RTX 3080 Ti OptiX) with transparent alpha background
scene.render.engine = "CYCLES"
prefs = bpy.context.preferences.addons["cycles"].preferences
prefs.refresh_devices()
for backend in ("OPTIX", "CUDA"):
    try:
        prefs.compute_device_type = backend
        prefs.refresh_devices()
        if any(d.type == backend for d in prefs.devices):
            for d in prefs.devices:
                d.use = (d.type == backend)
            scene.cycles.device = "GPU"
            break
    except Exception:
        pass

scene.cycles.samples = 112
scene.cycles.use_denoising = True
scene.cycles.denoiser = "OPENIMAGEDENOISE"
scene.cycles.max_bounces = 6
scene.cycles.diffuse_bounces = 2
scene.cycles.glossy_bounces = 4

scene.render.film_transparent = True
scene.render.resolution_x = 768
scene.render.resolution_y = 1280
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
scene.render.image_settings.color_depth = "8"

# Per prop-color-contrast-standard.md: ALWAYS AgX - Base Contrast to preserve deep red oxide enamel & copper vents!
scene.view_settings.view_transform = "AgX"
try:
    scene.view_settings.look = "AgX - Base Contrast"
except Exception:
    pass
scene.view_settings.exposure = 0.20

for obj in list(bpy.data.objects):
    if obj.type in ("LIGHT", "CAMERA"):
        bpy.data.objects.remove(obj, do_unlink=True)

parts = [o for o in bpy.data.objects if o.type == "MESH" and o.name.startswith("SM_M440_Incendiary_")]
for obj in bpy.data.objects:
    if obj.type == "MESH":
        keep = obj in parts
        obj.hide_render = not keep
        obj.hide_viewport = not keep

# Balanced studio world (keeps oxide-red matte barrel saturated and dark gunmetal caps legible with crisp rim)
world = scene.world or bpy.data.worlds.new("IconWorld")
scene.world = world
world.use_nodes = True
wn = world.node_tree
wn.nodes.clear()
w_out = wn.nodes.new("ShaderNodeOutputWorld")
w_bg = wn.nodes.new("ShaderNodeBackground")
w_bg.inputs["Color"].default_value = (0.12, 0.13, 0.145, 1.0)
w_bg.inputs["Strength"].default_value = 0.58
wn.links.new(w_bg.outputs["Background"], w_out.inputs["Surface"])

# Iconic 3/4 Hero Camera matching XM-108 icon angle (shows red oxide barrel, crisp INCENDIARY / THERMITE stencil,
# bronze louver vents, orange hazard stripes, dark octagonal caps, CNC hex pull-ring & side safety spoon!)
cam_data = bpy.data.cameras.new("IconCam")
cam_data.lens = 84.0
cam_data.sensor_width = 36.0
cam_data.sensor_fit = "HORIZONTAL"
cam_data.clip_start = 0.005
cam_obj = bpy.data.objects.new("IconCam", cam_data)
scene.collection.objects.link(cam_obj)
scene.camera = cam_obj
cam_obj.location = Vector((-0.188, -0.312, 0.126))
cam_obj.rotation_euler = (Vector((0.005, 0.0, 0.002)) - cam_obj.location).to_track_quat("-Z", "Y").to_euler()


def add_area(name, loc, target, energy, sx, sy, color):
    ld = bpy.data.lights.new(name, "AREA")
    ld.shape = "RECTANGLE"
    ld.size = sx
    ld.size_y = sy
    ld.energy = energy
    ld.color = color
    lo = bpy.data.objects.new(name, ld)
    lo.location = Vector(loc)
    lo.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(lo)
    return lo


# Curated military ordnance lighting: warm-neutral top key, cool-soft fill, crisp metallic rim on spoon & pull-ring
add_area("Key_TopSoftbox",   (-0.14, -0.20, 0.36), (0.0, 0.0, 0.008),  8.8, 0.32, 0.24, (1.00, 0.99, 0.97))
add_area("Fill_FrontLeft",   (-0.42, -0.14, 0.08), (0.0, 0.0, 0.000),  3.2, 0.24, 0.22, (0.92, 0.96, 1.00))
add_area("Rim_RightHero",    ( 0.30, -0.18, 0.18), (0.0, 0.0, 0.012),  8.6, 0.18, 0.30, (1.00, 0.97, 0.93))
add_area("Rim_BackLeft",     (-0.16,  0.34, 0.20), (0.0, 0.0, 0.015),  6.8, 0.26, 0.22, (0.90, 0.95, 1.00))
add_area("LowFill_Under",    (-0.08, -0.32,-0.16), (0.0, 0.0,-0.015),  2.4, 0.26, 0.16, (0.88, 0.92, 0.98))

scene.render.filepath = str(TMP_HI)
bpy.ops.render.render(write_still=True)
print(f"[ICON_BLENDER] Rendered {TMP_HI}", flush=True)
