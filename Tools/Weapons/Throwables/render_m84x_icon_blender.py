"""Render FPSGAME-standard 1x2 inventory icon (320x640 RGBA PNG) for M-84X 震撼弹 (Stun Grenade).

Strictly follows prop-color-contrast-standard.md (AgX - Base Contrast, transparent alpha background,
matching XM-108 & M-440 icon framing & scale so all throwables look unified in the inventory grid).

Run via Blender 5.1 (writes 768x1280 RGBA supersampled intermediate), then post-process
to exact 320x640 RGBA PNG at D:/FPS3D/FPSGAME/Content/ColdSteelData/Icons/ue_m84x_stun_grenade.png.
"""
from pathlib import Path
import bpy
from mathutils import Vector

BLEND_SRC = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\Throwables\M84XStun\M84X_Stun_V1.blend")
TMP_HI = Path(r"F:\FPSGAMEData\ArtReviews\Throwables\M84XStun_V1\_tmp_icon_hi.png")
TMP_HI.parent.mkdir(parents=True, exist_ok=True)

bpy.ops.wm.open_mainfile(filepath=str(BLEND_SRC))
scene = bpy.context.scene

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

scene.view_settings.view_transform = "AgX"
try:
    scene.view_settings.look = "AgX - Base Contrast"
except Exception:
    pass
scene.view_settings.exposure = 0.24

for obj in list(bpy.data.objects):
    if obj.type in ("LIGHT", "CAMERA"):
        bpy.data.objects.remove(obj, do_unlink=True)

parts = [o for o in bpy.data.objects if o.type == "MESH" and o.name.startswith("SM_M84X_Stun_")]
for obj in bpy.data.objects:
    if obj.type == "MESH":
        keep = obj in parts
        obj.hide_render = not keep
        obj.hide_viewport = not keep

world = scene.world or bpy.data.worlds.new("IconWorld")
scene.world = world
world.use_nodes = True
wn = world.node_tree
wn.nodes.clear()
w_out = wn.nodes.new("ShaderNodeOutputWorld")
w_bg = wn.nodes.new("ShaderNodeBackground")
w_bg.inputs["Color"].default_value = (0.14, 0.15, 0.17, 1.0)
w_bg.inputs["Strength"].default_value = 0.65
wn.links.new(w_bg.outputs["Background"], w_out.inputs["Surface"])

# Iconic 3/4 Hero Camera matching XM-108 & M-440 icon angle (shows STUN GRENADE stencil, perforated core,
# diagonal silver hazard stripes, chevron-truss cage, CNC hex pull-ring & safety spoon!)
cam_data = bpy.data.cameras.new("IconCam")
cam_data.lens = 84.0
cam_data.sensor_width = 36.0
cam_data.sensor_fit = "HORIZONTAL"
cam_data.clip_start = 0.005
cam_obj = bpy.data.objects.new("IconCam", cam_data)
scene.collection.objects.link(cam_obj)
scene.camera = cam_obj
cam_obj.location = Vector((-0.194, -0.320, 0.124))
cam_obj.rotation_euler = (Vector((0.004, 0.0, -0.001)) - cam_obj.location).to_track_quat("-Z", "Y").to_euler()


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


# High-clarity dark gunmetal inventory lighting: crisp rim separation & sharp specular on cage chamfers & inner cylinder!
add_area("Key_TopSoftbox",   (-0.14, -0.20, 0.36), (0.0, 0.0, 0.006), 10.5, 0.34, 0.26, (0.98, 0.99, 1.00))
add_area("Fill_FrontLeft",   (-0.42, -0.14, 0.08), (0.0, 0.0, -0.002), 4.4, 0.26, 0.24, (0.90, 0.96, 1.00))
add_area("Rim_RightHero",    ( 0.30, -0.18, 0.18), (0.0, 0.0, 0.010), 10.2, 0.20, 0.32, (0.98, 0.99, 1.00))
add_area("Rim_BackLeft",     (-0.16,  0.34, 0.20), (0.0, 0.0, 0.012),  8.4, 0.28, 0.24, (0.88, 0.95, 1.00))
add_area("LowFill_Under",    (-0.08, -0.32,-0.16), (0.0, 0.0,-0.018),  3.2, 0.28, 0.18, (0.88, 0.93, 1.00))

scene.render.filepath = str(TMP_HI)
bpy.ops.render.render(write_still=True)
print(f"[ICON_BLENDER] Rendered {TMP_HI}", flush=True)
