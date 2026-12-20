"""Bake 2K sRGB BaseColor (BC), DirectX -Y Normal (N), and packed ORM (R=AO, G=Roughness, B=Metallic)
from each approved IronVein_20261220 Blender master without modifying the source .blend.
"""
import sys, math, bpy
import numpy as np
from pathlib import Path

args = sys.argv[sys.argv.index("--") + 1:]
output = Path(args[0])
variant = args[1]
if variant not in ("A_RidgeLode", "B_BandedSlab", "C_SpireVein", "D_ShearBlock"):
    raise ValueError(f"Unsupported IronVein variant: {variant}")

for part in ("FBX", "Textures"):
    (output / part).mkdir(exist_ok=True, parents=True)

scene = bpy.context.scene
rock = next(o for o in scene.objects if o.type == "MESH" and "job" in o)
if rock.get("variant") != variant:
    raise RuntimeError(f"Wrong selected blend: expected {variant}, got {rock.get('variant')}")

src = rock.data
iron_mat = src.materials[0]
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
print("IRONVEIN_BAKE UVs ready:", variant, flush=True)

scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 4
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

scene.render.bake.margin = 14
scene.render.bake.use_selected_to_active = False
scene.render.bake.use_clear = True
scene.render.bake.normal_space = "TANGENT"
scene.render.bake.normal_g = "NEG_Y"  # DirectX tangent-space green channel for UE5

# Clean AgX / Standard raw bake: Blender EMIT bake writes raw linear shader values into the image buffer;
# saving an sRGB image converts linear->sRGB cleanly, Non-Color saves linear directly!
tree = iron_mat.node_tree
nodes = tree.nodes
links = tree.links
shader = nodes.get("Principled BSDF")
matout = nodes.get("Material Output")
emission = nodes.new("ShaderNodeEmission")
SIZE = 2048


def bake_pass(tag: str, bake_type: str, socket_name: str | None, is_srgb: bool, samples: int = 4, save_path: Path | None = None):
    scene.cycles.samples = samples
    img = bpy.data.images.new(f"tmp_{variant}_{tag}", width=SIZE, height=SIZE, alpha=False, float_buffer=(save_path is None))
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

    print(f"IRONVEIN_BAKE {variant} {tag} ({bake_type}, {scene.cycles.device}, spp={samples})", flush=True)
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


bc_path = output / "Textures" / f"T_HillsIronVeinMV_{variant}_BC.png"
n_path = output / "Textures" / f"T_HillsIronVeinMV_{variant}_N.png"
orm_path = output / "Textures" / f"T_HillsIronVeinMV_{variant}_ORM.png"

bake_pass("BC", "EMIT", "Base Color", is_srgb=True, samples=4, save_path=bc_path)
bake_pass("N", "NORMAL", None, is_srgb=False, samples=2, save_path=n_path)

# Bake linear AO, Roughness, Metallic and pack cleanly into ORM (R=AO, G=Roughness, B=Metallic)
ao_ch = np.clip(bake_pass("AO", "AO", None, is_srgb=False, samples=16, save_path=None), 0.15, 1.0)
r_ch = np.clip(bake_pass("R", "EMIT", "Roughness", is_srgb=False, samples=2, save_path=None), 0.08, 0.98)
m_ch = np.clip(bake_pass("M", "EMIT", "Metallic", is_srgb=False, samples=2, save_path=None), 0.0, 1.0)

# Restore BSDF output connection before saving UV blend
links.new(shader.outputs[0], matout.inputs[0])
nodes.remove(emission)

orm_rgba = np.ones((SIZE, SIZE, 4), dtype=np.float32)
orm_rgba[..., 0] = ao_ch
orm_rgba[..., 1] = r_ch
orm_rgba[..., 2] = m_ch
orm_img = bpy.data.images.new(f"T_HillsIronVeinMV_{variant}_ORM", width=SIZE, height=SIZE, alpha=False, float_buffer=False)
orm_img.colorspace_settings.name = "Non-Color"
orm_img.pixels.foreach_set(orm_rgba.ravel())
orm_img.filepath_raw = str(orm_path)
orm_img.file_format = "PNG"
orm_img.save()
bpy.data.images.remove(orm_img)

print(
    f"IRONVEIN_BAKE {variant} DONE: "
    f"AO_med={float(np.median(ao_ch)):.3f}, R_p10/p90={float(np.percentile(r_ch,10)):.3f}/{float(np.percentile(r_ch,90)):.3f}, "
    f"M>0.5={(m_ch > 0.5).mean():.3f}",
    flush=True,
)
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(output / f"{variant}_UV.blend"), compress=True)
