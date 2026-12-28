"""Quick 15-second QA shot polish (re-uses already-baked M1911_SB2_Baked4K_Master.blend, zero rebake!):
  - pbr_05_1p_ads_sight.png: crystal-clear sapphire glass with Fresnel cyan bevel rim & bright chevron reticle
  - pbr_07_compat_grip_optic_brake.png: dark DLC metallic shader on live M7-3B brake & RD01 red-dot (zero clay white!)
  - pbr_08_exploded_9modules.png: cleanly framed full 9-module exploded shot (optic to magazine 100% inside frame!)
"""
import math
from pathlib import Path
import bpy
from mathutils import Vector

MM = 0.001
PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911SplitBolt_20261227\Model_R2")
REV_DIR  = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\M1911SplitBolt_20261227\Model_R2")
GRIP_BLEND = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PistolGripSurfaces_20261226\Model_R1\m1911\M1911_GripSurface_HiLo.blend")
M73B_FBX   = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\MuzzleBrakes_20261220\Model_R2\FBX\M73B_M1911\SM_M73B_M1911_LOD0.fbx")
RD01_FBX   = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PanoramicRedDot_20261220\Model_R2\FBX\M1911\SM_RD01_M1911_LOD0.fbx")

bpy.ops.wm.open_mainfile(filepath=str(PROD_DIR / "M1911_SB2_Baked4K_Master.blend"))
scene = bpy.context.scene
scene.render.engine = "CYCLES"
try:
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.get_devices()
    for d in prefs.devices:
        d.use = (d.type == "OPTIX")
    scene.cycles.device = "GPU"
except Exception:
    scene.cycles.device = "CPU"

scene.cycles.samples = 64
scene.cycles.use_denoising = True
scene.view_settings.view_transform = "AgX"

world = bpy.data.worlds.new("ShowW")
scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes.get("Background")
bg.inputs["Color"].default_value = (0.012, 0.016, 0.024, 1.0)
bg.inputs["Strength"].default_value = 0.52

# Upgrade M_SB2_OpticGlass to crystal-clear sapphire glass with crisp cyan Fresnel rim glow!
m_og = bpy.data.materials.get("M_SB2_OpticGlass")
if m_og:
    nt = m_og.node_tree
    nt.nodes.clear()
    out_n = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out_n.inputs["Surface"])
    bsdf.inputs["Base Color"].default_value = (0.12, 0.55, 0.78, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.02
    bsdf.inputs["IOR"].default_value = 1.48
    bsdf.inputs["Alpha"].default_value = 0.13
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.22
    pw = nt.nodes.new("ShaderNodeMath"); pw.operation = "POWER"; pw.inputs[1].default_value = 2.8
    mul = nt.nodes.new("ShaderNodeMath"); mul.operation = "MULTIPLY"; mul.inputs[1].default_value = 2.8
    nt.links.new(lw.outputs["Fresnel"], pw.inputs[0])
    nt.links.new(pw.outputs["Value"], mul.inputs[0])
    bsdf.inputs["Emission Color"].default_value = (0.20, 0.85, 1.00, 1.0)
    nt.links.new(mul.outputs["Value"], bsdf.inputs["Emission Strength"])


def add_area(name, loc, tgt, energy, size, col=(1, 1, 1)):
    ld = bpy.data.lights.new(name, type="AREA")
    ld.energy = energy; ld.size = size; ld.color = col
    lo = bpy.data.objects.new(name, ld)
    lo.location = loc
    lo.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(lo)


add_area("Key",  ( 0.44, -0.34, 0.42), (0.0, -0.055, -0.015), 46.0, 0.44, (0.98, 0.99, 1.00))
add_area("Fill", (-0.46, -0.26, 0.24), (0.0, -0.055, -0.015), 24.0, 0.56, (0.85, 0.93, 1.00))
add_area("Rim",  ( 0.12,  0.40, 0.36), (0.0, -0.055,  0.025), 36.0, 0.36, (0.86, 0.96, 1.00))
add_area("Under",( 0.18, -0.18, -0.30),(0.0, -0.040, -0.055), 14.0, 0.40, (0.92, 0.95, 1.00))

cam_d = bpy.data.cameras.new("PolCam")
cam_o = bpy.data.objects.new("PolCam", cam_d)
scene.collection.objects.link(cam_o)
scene.camera = cam_o
all_weapon_objs = [o for o in bpy.data.objects if o.type == "MESH"]


def snap(fname, loc, tgt, lens, rx=1440, ry=900):
    scene.render.resolution_x = rx; scene.render.resolution_y = ry
    cam_o.location = loc
    cam_o.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    cam_d.lens = lens
    scene.render.filepath = str(REV_DIR / fname)
    bpy.ops.render.render(write_still=True)


# 1. Crystal-clear 1P ADS Sight Picture (square-ish portrait matching Plate 03 left column!)
snap("pbr_05_1p_ads_sight.png", (0.00, 0.235, 0.055), (0.0, -0.155, 0.049), 70.0, rx=1200, ry=1350)

# 2. Compat Shot (GripSurface Override + Dark DLC M7-3B Brake + Dark DLC RD01 Red-Dot!)
m_dlc = bpy.data.materials.new("_DarkDLCAttach")
m_dlc.use_nodes = True
b_d = m_dlc.node_tree.nodes.get("Principled BSDF")
b_d.inputs["Base Color"].default_value = (0.022, 0.025, 0.032, 1.0)
b_d.inputs["Metallic"].default_value = 0.88
b_d.inputs["Roughness"].default_value = 0.30

m_gs = bpy.data.materials.new("_GripRubberSurf")
m_gs.use_nodes = True
b_g = m_gs.node_tree.nodes.get("Principled BSDF")
b_g.inputs["Base Color"].default_value = (0.012, 0.014, 0.017, 1.0)
b_g.inputs["Metallic"].default_value = 0.12
b_g.inputs["Roughness"].default_value = 0.64

grip_ov = [o for o in all_weapon_objs if o.get("sb2_overridable", False)]
opt_det = [o for o in all_weapon_objs if o.get("sb2_detachable", False)]
for o in grip_ov + opt_det:
    o.hide_render = True

temp = []
with bpy.data.libraries.load(str(GRIP_BLEND), link=False) as (df, dt):
    if "M1911_GripSurface_LowPoly" in df.objects:
        dt.objects = ["M1911_GripSurface_LowPoly"]
for o in dt.objects:
    if o is not None:
        scene.collection.objects.link(o)
        o.scale = (0.001, 0.001, 0.001)
        o.data.materials.clear(); o.data.materials.append(m_gs)
        temp.append(o)

bpy.ops.import_scene.fbx(filepath=str(M73B_FBX), use_custom_normals=True)
for o in [x for x in bpy.data.objects if x.type == "MESH" and x not in all_weapon_objs and x not in temp]:
    o.rotation_euler = (0.0, 0.0, math.pi)
    o.location = (0.0, (-182.2 - 6.4) * MM, 29.0 * MM)
    o.data.materials.clear(); o.data.materials.append(m_dlc)
    temp.append(o)

bpy.ops.import_scene.fbx(filepath=str(RD01_FBX), use_custom_normals=True)
for o in [x for x in bpy.data.objects if x.type == "MESH" and x not in all_weapon_objs and x not in temp]:
    o.rotation_euler = (0.0, 0.0, -math.pi * 0.5)
    o.location = (0.0, 19.0 * MM, 47.9 * MM)
    o.data.materials.clear(); o.data.materials.append(m_dlc)
    temp.append(o)

snap("pbr_07_compat_grip_optic_brake.png", (0.48, -0.18, 0.068), (0.0, -0.068, -0.015), 48.0, rx=1440, ry=900)
for o in temp:
    bpy.data.objects.remove(o, do_unlink=True)
for o in grip_ov + opt_det:
    o.hide_render = False

# 3. Full 9-Module Exploded Split Shot — Framed 100% cleanly inside frame (optic to basepad!)
offsets = {
    "front_shroud":          (0.0,   -0.056,  0.022),
    "emissive_fixed":        (0.0,   -0.044,  0.020),
    "hydraulic_fixed":       (0.036, -0.044,  0.002),
    "hydraulic_recip":       (0.036,  0.010,  0.002),
    "barrel_rail":           (0.0,   -0.010,  0.046),
    "rear_slide":            (0.0,    0.042,  0.024),
    "oled_display":          (0.0,    0.042,  0.024),
    "emissive_slide":        (0.0,    0.042,  0.024),
    "builtin_optic":         (0.0,    0.042,  0.062),
    "builtin_optic_glass":   (0.0,    0.042,  0.062),
    "builtin_optic_reticle": (0.0,    0.042,  0.062),
    "grip_overridable":      (0.042,  0.000, -0.010),
    "magazine":              (0.0,    0.018, -0.048),
    "magazine_rounds":       (0.0,    0.018, -0.048),
}
for o in all_weapon_objs:
    g = o.get("sb2_group", "")
    if g in offsets:
        o.location = offsets[g]
snap("pbr_08_exploded_9modules.png", (0.64, -0.26, 0.140), (0.0, -0.032, -0.018), 44.0, rx=1680, ry=1440)
print("STEP2B_POLISH_3SHOTS_DONE")
