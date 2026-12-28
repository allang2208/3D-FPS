"""Step 4c (Game R3): High-contrast, luminous studio re-render of standalone SB2 Micro-Reflex Optic icon.
Makes the frameless rounded sapphire glass silhouette, electric ice-blue bevel rim, glowing cyan chevron,
and brushed DLC mounting base read super crisp on transparent 1024x1024 RGBA (and 1254x1254 ColdSteel frame).
Does NOT overwrite the master .blend file!
"""
import math
from pathlib import Path
import bpy
from mathutils import Vector

PROD = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911SplitBolt_20261227")
BAKED_BLEND = PROD / "Model_R2" / "M1911_SB2_Baked4K_Master.blend"
OUT_PNG = PROD / "Game_R3" / "IconsRaw" / "raw_icon_optic.png"
OPTIC_NAMES = {"SB2_07_BuiltinOptic_Base", "SB2_08a_BuiltinOptic_Lens", "SB2_08b_BuiltinOptic_Reticle"}

bpy.ops.wm.open_mainfile(filepath=str(BAKED_BLEND))
scene = bpy.context.scene
for o in list(bpy.data.objects):
    if o.type in ("LIGHT", "CAMERA"):
        bpy.data.objects.remove(o, do_unlink=True)
    elif o.type == "MESH":
        o.hide_render = (o.name not in OPTIC_NAMES)

# Upgrade optic-icon-only materials (in-memory only!) so dark DLC housing & electric ice-blue sapphire glass shine!
m_glass = bpy.data.materials.get("M_SB2_OpticGlass")
if m_glass and m_glass.use_nodes:
    nt = m_glass.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    mix = nt.nodes.new("ShaderNodeMixShader")
    lw  = nt.nodes.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.25
    pw  = nt.nodes.new("ShaderNodeMath"); pw.operation = "POWER"; pw.inputs[1].default_value = 2.2
    # Center: crystal-tinted sapphire glass (translucent cyan-blue, NOT opaque frosted grey!)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (0.02, 0.24, 0.46, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.04
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Alpha"].default_value = 0.36
    bsdf.inputs["Emission Color"].default_value = (0.04, 0.45, 0.82, 1.0)
    bsdf.inputs["Emission Strength"].default_value = 0.55
    # Rim: electric ice-blue sapphire bevel edge!
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (0.14, 0.84, 1.00, 1.0)
    em.inputs["Strength"].default_value = 4.5
    nt.links.new(lw.outputs["Facing"], pw.inputs[0])
    nt.links.new(pw.outputs["Value"], mix.inputs["Fac"])
    nt.links.new(bsdf.outputs["BSDF"], mix.inputs[1])
    nt.links.new(em.outputs["Emission"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])

m_ret = bpy.data.materials.get("M_SB2_OpticReticle")
if m_ret and m_ret.use_nodes:
    nt = m_ret.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (0.35, 0.94, 1.00, 1.0)
    em.inputs["Strength"].default_value = 7.5
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])

scene.render.engine = "CYCLES"
try:
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"; prefs.get_devices()
    for d in prefs.devices:
        d.use = (d.type == "OPTIX")
    scene.cycles.device = "GPU"
except Exception:
    scene.cycles.device = "CPU"

scene.cycles.samples = 64
scene.cycles.max_bounces = 6
scene.cycles.transparent_max_bounces = 8
scene.cycles.use_denoising = True
scene.render.film_transparent = True
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
scene.view_settings.view_transform = "AgX"
try:
    scene.view_settings.look = "AgX - Medium High Contrast"
except Exception:
    pass
scene.view_settings.exposure = -0.10

world = bpy.data.worlds.new("OpticIconWorld")
scene.world = world
world.use_nodes = True
wn = world.node_tree.nodes; wn.clear()
wout = wn.new("ShaderNodeOutputWorld")
bg = wn.new("ShaderNodeBackground")
bg.inputs["Color"].default_value = (0.04, 0.06, 0.09, 1.0)
bg.inputs["Strength"].default_value = 0.45
world.node_tree.links.new(bg.outputs["Background"], wout.inputs["Surface"])

def add_area(name, loc, tgt, energy, size, col=(1, 1, 1)):
    ld = bpy.data.lights.new(name, type="AREA")
    ld.energy = energy; ld.size = size; ld.color = col
    lo = bpy.data.objects.new(name, ld)
    lo.location = loc
    lo.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(lo)

# Measure actual world bounding box of the 3 optic objects so camera framing is 100% exact!
pts = []
for o in bpy.data.objects:
    if o.name in OPTIC_NAMES and o.type == "MESH":
        o.hide_render = False
        o.hide_viewport = False
        for co in o.bound_box:
            pts.append(o.matrix_world @ Vector(co))
assert pts, "No optic mesh points found!"
bmin = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
bmax = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
center = 0.5 * (bmin + bmax)
size = (bmax - bmin).length
print(f"OPTIC_BBOX min={tuple(round(v,4) for v in bmin)} max={tuple(round(v,4) for v in bmax)} center={tuple(round(v,4) for v in center)} diag={size:.4f}", flush=True)

tgt = center
# Calibrated close-range studio lights (0.14m away -> subtle 0.4-0.9 W keeps dark DLC matte black with crisp silver chamfers!)
add_area("Key",  center + Vector(( 0.12,  0.10, 0.14)), tgt, 0.75, 0.14, (0.98, 0.99, 1.00))
add_area("Fill", center + Vector((-0.12,  0.09, 0.10)), tgt, 0.35, 0.16, (0.76, 0.92, 1.00))
add_area("Rim",  center + Vector(( 0.02, -0.14, 0.12)), tgt, 1.15, 0.10, (0.62, 0.92, 1.00))
add_area("Low",  center + Vector(( 0.09,  0.11,-0.04)), tgt, 0.22, 0.12, (0.86, 0.94, 1.00))

cam_d = bpy.data.cameras.new("OpticCam")
cam_d.clip_start = 0.002
cam_d.clip_end = 10.0
cam_o = bpy.data.objects.new("OpticCam", cam_d)
scene.collection.objects.link(cam_o); scene.camera = cam_o
scene.render.resolution_x = 1024; scene.render.resolution_y = 1024

# Hero 3/4 rear-left product angle so BOTH chamfered housing, rounded sapphire glass, AND glowing chevron shine!
cam_o.location = center + Vector((0.068, 0.078, 0.032))
cam_o.rotation_euler = (tgt - cam_o.location).to_track_quat("-Z", "Y").to_euler()
cam_d.lens = 82.0
scene.render.filepath = str(OUT_PNG)
bpy.ops.render.render(write_still=True)
print("STEP4C_OPTIC_ICON_RERENDER_OK", OUT_PNG, flush=True)
