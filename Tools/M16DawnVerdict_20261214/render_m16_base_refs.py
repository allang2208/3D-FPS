"""Render exact 1:1 neutral studio clay reference views of in-game M16A2 (SK_M16_Manny.fbx)
in WPN_root local frame for concept art generation and hardpoint comparison.

Outputs to F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/M16DawnVerdict_20261214/Concept/:
  - M16A2_BaseRef_Left34.png
  - M16A2_BaseRef_Right34.png
  - M16A2_BaseRef_1PRear.png
  - M16A2_BaseSpecs.json
"""
import json
import math
from pathlib import Path
import bpy
from mathutils import Vector

FBX_PATH = Path(r"D:\FPS3D\FPSGAME\SourceAssets\M16Gameplay20260919\Export\SK_M16_Manny.fbx")
OUT_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M16DawnVerdict_20261214\Concept")
OUT_DIR.mkdir(parents=True, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(FBX_PATH))

arm = next((o for o in bpy.data.objects if o.type == "ARMATURE"), None)
if arm is None:
    raise RuntimeError("No armature in SK_M16_Manny.fbx")

# Locate WPN_root bone
wpn_bone = arm.data.bones.get("WPN_root")
if wpn_bone is None:
    raise RuntimeError(f"No WPN_root bone; bones={[b.name for b in arm.data.bones[:15]]}")

wpn_mat = arm.matrix_world @ wpn_bone.matrix_local
wpn_inv = wpn_mat.inverted()

# Keep ONLY gun meshes (exclude Manny arms/hands/body)
ARM_TOKENS = ("manny", "arm", "hand", "skin", "body", "finger", "glove", "sleeve")
kept_objs = []
part_bounds = {}

# Neutral studio clay shader
clay_mat = bpy.data.materials.new("StudioClay")
clay_mat.use_nodes = True
nt = clay_mat.node_tree
nt.nodes.clear()
mout = nt.nodes.new("ShaderNodeOutputMaterial")
bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
bsdf.inputs["Base Color"].default_value = (0.36, 0.38, 0.42, 1.0)
bsdf.inputs["Metallic"].default_value = 0.08
bsdf.inputs["Roughness"].default_value = 0.48
ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
ao.samples = 8
ao.inputs["Distance"].default_value = 0.04
mix = nt.nodes.new("ShaderNodeMix")
mix.data_type = "RGBA"
mix.blend_type = "MULTIPLY"
mix.inputs["Factor"].default_value = 0.42
mix.inputs[6].default_value = (0.36, 0.38, 0.42, 1.0)
nt.links.new(ao.outputs["Color"], mix.inputs[7])
nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
nt.links.new(bsdf.outputs["BSDF"], mout.inputs["Surface"])

for obj in list(bpy.data.objects):
    if obj.type != "MESH":
        continue
    lname = obj.name.lower()
    mat_names = " ".join((m.name.lower() for m in obj.data.materials if m))
    # Check if this is Manny arms mesh or split mesh with arm materials
    is_pure_arm = any(t in lname for t in ARM_TOKENS) and "m16" not in lname and "wpn" not in lname
    if is_pure_arm:
        bpy.data.objects.remove(obj, do_unlink=True)
        continue

    # Transform vertices into WPN_root local space (meters in Blender)
    me = obj.data.copy()
    mw = wpn_inv @ obj.matrix_world
    for v in me.vertices:
        v.co = mw @ v.co
    me.update()

    # If a combined mesh contains Manny arm material slots, delete those polygons
    arm_mat_idxs = set()
    for i, m in enumerate(me.materials):
        if m and any(t in m.name.lower() for t in ARM_TOKENS):
            arm_mat_idxs.add(i)
    if arm_mat_idxs:
        import bmesh
        bm = bmesh.new()
        bm.from_mesh(me)
        to_del = [f for f in bm.faces if f.material_index in arm_mat_idxs]
        if to_del:
            bmesh.ops.delete(bm, geom=to_del, context="FACES")
        bm.to_mesh(me)
        bm.free()
        me.update()

    if len(me.polygons) == 0:
        bpy.data.objects.remove(obj, do_unlink=True)
        continue

    new_obj = bpy.data.objects.new(obj.name + "_WPN", me)
    bpy.context.collection.objects.link(new_obj)
    new_obj.data.materials.clear()
    new_obj.data.materials.append(clay_mat)
    kept_objs.append(new_obj)

    xs = [v.co.x for v in me.vertices]
    ys = [v.co.y for v in me.vertices]
    zs = [v.co.z for v in me.vertices]
    part_bounds[obj.name] = {
        "verts": len(me.vertices),
        "tris": sum(len(p.vertices) - 2 for p in me.polygons),
        "mats": [m.name if m else None for m in obj.data.materials],
        "min_cm": [round(min(xs) * 100, 3), round(min(ys) * 100, 3), round(min(zs) * 100, 3)],
        "max_cm": [round(max(xs) * 100, 3), round(max(ys) * 100, 3), round(max(zs) * 100, 3)],
    }
    bpy.data.objects.remove(obj, do_unlink=True)

# Remove armature now that geometry is baked in WPN_root space
bpy.data.objects.remove(arm, do_unlink=True)

# Compute overall gun bounding box
all_pts = []
for o in kept_objs:
    all_pts.extend([v.co for v in o.data.vertices])

min_v = Vector((min(p.x for p in all_pts), min(p.y for p in all_pts), min(p.z for p in all_pts)))
max_v = Vector((max(p.x for p in all_pts), max(p.y for p in all_pts), max(p.z for p in all_pts)))
center = (min_v + max_v) * 0.5
size = max_v - min_v

# Identify major axis (barrel direction)
axes = [("X", size.x), ("Y", size.y), ("Z", size.z)]
axes.sort(key=lambda t: t[1], reverse=True)
print(f"M16_BOUNDS min={min_v*100} cm max={max_v*100} cm size={size*100} cm major={axes[0]}", flush=True)

specs = {
    "source_fbx": str(FBX_PATH),
    "overall_min_cm": [round(min_v.x * 100, 3), round(min_v.y * 100, 3), round(min_v.z * 100, 3)],
    "overall_max_cm": [round(max_v.x * 100, 3), round(max_v.y * 100, 3), round(max_v.z * 100, 3)],
    "overall_size_cm": [round(size.x * 100, 3), round(size.y * 100, 3), round(size.z * 100, 3)],
    "parts": part_bounds,
}
(OUT_DIR / "M16A2_BaseSpecs.json").write_text(json.dumps(specs, indent=2), encoding="utf-8")

# Render setup (Cycles GPU/CPU fast clean studio clay)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
prefs = bpy.context.preferences.addons["cycles"].preferences
try:
    prefs.compute_device_type = "OPTIX"
    prefs.get_devices()
    for d in prefs.devices:
        d.use = (d.type in ("OPTIX", "CUDA"))
    scene.cycles.device = "GPU"
except Exception:
    scene.cycles.device = "CPU"
scene.cycles.samples = 48
scene.cycles.use_denoising = True
scene.render.resolution_x = 1600
scene.render.resolution_y = 900
scene.render.image_settings.file_format = "PNG"
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"

# Neutral dark slate studio background matching Sheet2 style
world = bpy.data.worlds.new("StudioWorld")
scene.world = world
world.use_nodes = True
wnt = world.node_tree
wnt.nodes.clear()
wout = wnt.nodes.new("ShaderNodeOutputWorld")
wbg = wnt.nodes.new("ShaderNodeBackground")
wbg.inputs["Color"].default_value = (0.045, 0.052, 0.068, 1.0)
wbg.inputs["Strength"].default_value = 0.8
wnt.links.new(wbg.outputs["Background"], wout.inputs["Surface"])

# 3-point soft studio lighting
def add_area(name, loc, target, energy, sz, color=(1, 1, 1)):
    ld = bpy.data.lights.new(name, type="AREA")
    ld.energy = energy
    ld.size = sz
    ld.color = color
    lo = bpy.data.objects.new(name, ld)
    bpy.context.collection.objects.link(lo)
    lo.location = Vector(loc)
    lo.rotation_euler = (Vector(target) - lo.location).to_track_quat("-Z", "Y").to_euler()
    return lo

# Measured exact M16A2 WPN_root axes from M16A2_BaseSpecs.json:
#   M16A2_Muzzle: Y = -78.90..-74.79 cm  -> fwd (muzzle) = (0, -1, 0)
#   M16A2_Stock:  Y = +4.11..+32.75 cm   -> rear (stock) = (0, +1, 0)
#   M16A2_EjectionPortCover: X = -4.75..-1.81 cm -> anatomical RIGHT side = (-1, 0, 0)
#   Left side (selector / bolt catch): +X = (+1, 0, 0)
fwd = Vector((0, -1, 0))
right = Vector((-1, 0, 0))
up = Vector((0, 0, 1))

L = size.y  # ~1.116 m full M16A2 length
add_area("KeyL", center - right * (L * 1.4) + fwd * (L * 0.35) + up * (L * 1.15), center, 210, L * 1.2, (1.0, 0.98, 0.95))
add_area("KeyR", center + right * (L * 1.4) + fwd * (L * 0.35) + up * (L * 1.15), center, 210, L * 1.2, (0.95, 0.97, 1.0))
add_area("Rim", center + up * (L * 1.5) - fwd * (L * 0.6), center, 130, L * 1.1, (0.92, 0.96, 1.0))

cam_data = bpy.data.cameras.new("Cam")
cam_data.lens = 58
cam = bpy.data.objects.new("Cam", cam_data)
bpy.context.collection.objects.link(cam)
scene.camera = cam

def shoot(filename, cam_loc, target, lens=58):
    cam_data.lens = lens
    cam.location = cam_loc
    cam.rotation_euler = (target - cam_loc).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = str(OUT_DIR / filename)
    bpy.ops.render.render(write_still=True)
    print(f"RENDERED: {OUT_DIR / filename}", flush=True)

# 1. Left 3/4 (viewing from anatomical LEFT = -right = +X; muzzle points LEFT, zero crop!)
dist = L * 1.98
shoot(
    "M16A2_BaseRef_Left34.png",
    center - right * (dist * 0.94) - fwd * (dist * 0.25) + up * (L * 0.13),
    center,
    lens=58,
)

# 2. Right 3/4 (viewing from anatomical RIGHT = +right = -X; muzzle points RIGHT, ejection port visible!)
shoot(
    "M16A2_BaseRef_Right34.png",
    center + right * (dist * 0.94) - fwd * (dist * 0.25) + up * (L * 0.13),
    center,
    lens=58,
)

# 3. 1P Rear Quarter (over the stock looking forward-left along carry handle, ejection port & handguard!)
rear_target = center + fwd * (L * 0.08) + up * (L * 0.05)
shoot(
    "M16A2_BaseRef_1PRear.png",
    center - fwd * (L * 0.62) + right * (L * 0.26) + up * (L * 0.23),
    rear_target,
    lens=44,
)

print("ALL_M16_BASE_REFS_DONE", flush=True)
