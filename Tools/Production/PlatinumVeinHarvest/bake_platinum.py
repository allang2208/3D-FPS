"""Bake 2K sRGB BaseColor (BC), DirectX -Y Normal (N), and packed ORM (R=AO, G=Roughness, B=Metallic)
for the 4 approved V2 Platinum Vein 1536 Blender masters, plus render a 320x320 transparent RGBA
inventory icon (Icons/platinum_ore.png) directly from D_ShearBlock_Platinum_1536.blend.
"""
import sys, math, bpy
import numpy as np
from pathlib import Path

args = sys.argv[sys.argv.index("--") + 1:]
output = Path(args[0])
variant = args[1]

ENV_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Environment\PlatinumVein_20261220")
VARIANTS = ("A_RidgeLode", "B_BandedSlab", "C_SpireVein", "D_ShearBlock")
if variant not in VARIANTS:
    raise ValueError(f"Unsupported variant: {variant}")

src_blend = ENV_ROOT / variant / f"{variant}_Platinum_1536.blend"
if not src_blend.is_file():
    raise FileNotFoundError(str(src_blend))

for part in ("FBX", "Textures", "UVBlends", "Icons"):
    (output / part).mkdir(exist_ok=True, parents=True)

bpy.ops.wm.open_mainfile(filepath=str(src_blend))
scene = bpy.context.scene
rock = next(o for o in scene.objects if o.type == "MESH" and o.get("variant") == variant)
if "job" not in rock:
    raise RuntimeError(f"Missing job metadata on {rock.name}")

scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
try:
    cp = bpy.context.preferences.addons["cycles"].preferences
    cp.compute_device_type = "OPTIX"
    cp.refresh_devices()
    for dev in cp.devices:
        dev.use = dev.type == "OPTIX"
    if any(dev.use for dev in cp.devices):
        scene.cycles.device = "GPU"
except Exception:
    pass

# Render crisp 320x320 transparent inventory icon from D_ShearBlock before stripping studio scene
if variant == "D_ShearBlock":
    for obj in list(scene.objects):
        if obj.type == "MESH" and obj != rock:
            obj.hide_render = True
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.resolution_x = 320
    scene.render.resolution_y = 320
    scene.render.resolution_percentage = 100
    scene.cycles.samples = 48
    if scene.camera and scene.camera.data.type == "ORTHO":
        scene.camera.data.ortho_scale *= 0.78
    icon_path = output / "Icons" / "platinum_ore.png"
    scene.render.filepath = str(icon_path)
    bpy.ops.render.render(write_still=True)
    print(f"PLATINUM_ICON rendered {icon_path}", flush=True)

src = rock.data
ore_mat = src.materials[0]
while len(src.materials) > 1:
    src.materials.pop(index=1)
for obj in list(scene.objects):
    if obj != rock:
        bpy.data.objects.remove(obj, do_unlink=True)


def activate(obj):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


activate(rock)
if not src.uv_layers:
    src.uv_layers.new(name="UV0")
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(
    angle_limit=math.radians(68),
    island_margin=0.0028,
    area_weight=0.6,
    correct_aspect=True,
    scale_to_bounds=True,
)
bpy.ops.object.mode_set(mode="OBJECT")
print(f"PLATINUM_BAKE UVs ready: {variant}", flush=True)

scene.render.bake.margin = 14
scene.render.bake.use_selected_to_active = False
scene.render.bake.use_clear = True
scene.render.bake.normal_space = "TANGENT"
scene.render.bake.normal_g = "NEG_Y"

tree = ore_mat.node_tree
nodes = tree.nodes
links = tree.links
shader = next((nd for nd in nodes if nd.type == "BSDF_PRINCIPLED"), None)
matout = next((nd for nd in nodes if nd.type == "OUTPUT_MATERIAL"), None)
if shader is None or matout is None:
    raise RuntimeError(f"Missing BSDF_PRINCIPLED/OUTPUT_MATERIAL in {ore_mat.name}")

emission = nodes.new("ShaderNodeEmission")
SIZE = 2048


def bake_pass(tag: str, bake_type: str, socket_name: str | None, is_srgb: bool, samples: int = 4, save_path: Path | None = None):
    scene.cycles.samples = samples
    img = bpy.data.images.new(f"tmp_Platinum_{variant}_{tag}", width=SIZE, height=SIZE, alpha=False, float_buffer=(save_path is None))
    img.colorspace_settings.name = "sRGB" if is_srgb else "Non-Color"
    tex = nodes.new("ShaderNodeTexImage")
    tex.image = img
    for nd in nodes:
        nd.select = (nd == tex)
    nodes.active = tex

    if socket_name:
        links.new(shader.inputs[socket_name].links[0].from_socket, emission.inputs[0])
        links.new(emission.outputs[0], matout.inputs[0])
    else:
        links.new(shader.outputs[0], matout.inputs[0])

    print(f"PLATINUM_BAKE {variant} {tag} ({bake_type}, {scene.cycles.device}, spp={samples})", flush=True)
    bpy.ops.object.bake(type=bake_type, margin=14, use_clear=True)

    arr = None
    if save_path is not None:
        img.filepath_raw = str(save_path)
        img.file_format = "PNG"
        img.save()
    else:
        buf = np.empty(SIZE * SIZE * 4, dtype=np.float32)
        img.pixels.foreach_get(buf)
        arr = buf.reshape(SIZE, SIZE, 4)[..., 0].copy()

    nodes.remove(tex)
    bpy.data.images.remove(img)
    return arr


prefix = f"T_HillsPlatinumVeinMV_{variant}"
bc_path = output / "Textures" / f"{prefix}_BC.png"
n_path = output / "Textures" / f"{prefix}_N.png"
orm_path = output / "Textures" / f"{prefix}_ORM.png"

bake_pass("BC", "EMIT", "Base Color", is_srgb=True, samples=4, save_path=bc_path)
bake_pass("N", "NORMAL", None, is_srgb=False, samples=2, save_path=n_path)

ao_ch = np.clip(bake_pass("AO", "AO", None, is_srgb=False, samples=16, save_path=None), 0.15, 1.0)
r_ch = np.clip(bake_pass("R", "EMIT", "Roughness", is_srgb=False, samples=2, save_path=None), 0.08, 0.98)
m_ch = np.clip(bake_pass("M", "EMIT", "Metallic", is_srgb=False, samples=2, save_path=None), 0.0, 1.0)

links.new(shader.outputs[0], matout.inputs[0])
nodes.remove(emission)

orm_rgba = np.ones((SIZE, SIZE, 4), dtype=np.float32)
orm_rgba[..., 0] = ao_ch
orm_rgba[..., 1] = r_ch
orm_rgba[..., 2] = m_ch
orm_img = bpy.data.images.new(f"{prefix}_ORM", width=SIZE, height=SIZE, alpha=False, float_buffer=False)
orm_img.colorspace_settings.name = "Non-Color"
orm_img.pixels.foreach_set(orm_rgba.ravel())
orm_img.filepath_raw = str(orm_path)
orm_img.file_format = "PNG"
orm_img.save()
bpy.data.images.remove(orm_img)

print(
    f"PLATINUM_BAKE {variant} DONE: "
    f"AO_med={float(np.median(ao_ch)):.3f}, R_p10/p90={float(np.percentile(r_ch, 10)):.3f}/{float(np.percentile(r_ch, 90)):.3f}, "
    f"M>0.5={(m_ch > 0.5).mean():.3f}",
    flush=True,
)
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(output / "UVBlends" / f"{variant}_Platinum_UV.blend"), compress=True)
