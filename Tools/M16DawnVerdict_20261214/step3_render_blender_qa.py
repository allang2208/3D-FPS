"""Step 3: Render Photoreal Cycles OptiX Multi-Angle Textured Studio QA Previews of
M16_DawnVerdict_Master.blend with our 4K PBR textures, multi-layer translucent Golden-Amber Crystal
shader, warm dawn-gold glowing conduits & vents, and dark charcoal factory furniture!

Outputs to F:/FPSGAMEData/ArtReviews/M16DawnVerdict_20261214/BlenderPreview/:
  - 01_Left34_Hero.png
  - 02_Right34_Hero.png
  - 03_1P_RearQuarter.png
  - 04_Handguard_Crystal_Macro.png
  - 05_Top_Ortho.png
  - 06_CrystalCore_UltraMacro.png
"""
import math
from pathlib import Path
import bpy
from mathutils import Vector

PROD = Path(r"F:\FPSGAMEData\ArtProduction\M16DawnVerdict_20261214")
MASTER_BLEND = PROD / "Source" / "M16_DawnVerdict_Master.blend"
TEX_DIR = PROD / "Textures"
OUT_DIR = Path(r"F:\FPSGAMEData\ArtReviews\M16DawnVerdict_20261214\BlenderPreview")
OUT_DIR.mkdir(parents=True, exist_ok=True)

bpy.ops.wm.open_mainfile(filepath=str(MASTER_BLEND))
scene = bpy.context.scene


def load_tex(path: Path, colorspace="sRGB"):
    im = bpy.data.images.load(str(path), check_existing=True)
    im.colorspace_settings.name = colorspace
    return im


def build_pbr_mat(mat, prefix):
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    # BaseColor
    t_bc = nt.nodes.new("ShaderNodeTexImage")
    t_bc.image = load_tex(TEX_DIR / f"T_M16Dawn_{prefix}_BC.png", "sRGB")
    nt.links.new(t_bc.outputs["Color"], bsdf.inputs["Base Color"])

    # ORM (R=AO, G=Roughness, B=Metallic)
    t_orm = nt.nodes.new("ShaderNodeTexImage")
    t_orm.image = load_tex(TEX_DIR / f"T_M16Dawn_{prefix}_ORM.png", "Non-Color")
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    # Subtle clearcoat on satin ceramic / brushed gold for premium specular polish
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.14
        bsdf.inputs["Coat Roughness"].default_value = 0.22

    # Normal Map
    t_n = nt.nodes.new("ShaderNodeTexImage")
    t_n.image = load_tex(TEX_DIR / f"T_M16Dawn_{prefix}_N.png", "Non-Color")
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.inputs["Strength"].default_value = 0.95
    nt.links.new(t_n.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])


def build_golden_crystal_mat(mat):
    """True brilliant-cut translucent refractive Citrine / Honey-Amber Solar Gemstone Core shader!"""
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (0.98, 0.46, 0.02, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.015
    bsdf.inputs["IOR"].default_value = 1.77
    if "Transmission Weight" in bsdf.inputs:
        bsdf.inputs["Transmission Weight"].default_value = 0.96
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 1.0
        bsdf.inputs["Coat Roughness"].default_value = 0.012

    # Crisp golden fracture facets without cloudy haze
    t_fr = nt.nodes.new("ShaderNodeTexImage")
    t_fr.image = load_tex(TEX_DIR / "T_M16Dawn_Crystal_Fracture.png", "Non-Color")
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_fr.outputs["Color"], sep.inputs["Color"])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.18
    ramp.color_ramp.elements[0].color = (0.36, 0.10, 0.002, 1.0)
    e_mid = ramp.color_ramp.elements.new(0.62)
    e_mid.color = (0.96, 0.48, 0.025, 1.0)
    ramp.color_ramp.elements[2].position = 0.92
    ramp.color_ramp.elements[2].color = (1.0, 0.88, 0.34, 1.0)
    nt.links.new(sep.outputs["Red"], ramp.inputs["Fac"])
    if "Emission Color" in bsdf.inputs:
        nt.links.new(ramp.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = 0.95

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.08
    nt.links.new(sep.outputs["Blue"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])


def build_dawn_emissive_mat(mat):
    """Rich Liquid Molten-Gold Metallic Conduit & Gill shader (deep bronze cylindrical edge + bright molten golden ridge!)."""
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (0.76, 0.36, 0.025, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.96
    bsdf.inputs["Roughness"].default_value = 0.14

    # Sharp metallic cylindrical highlight: gleaming molten gold down the center axis, deep burnished bronze at edges!
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.56
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (1.0, 0.82, 0.28, 1.0)    # narrow blazing molten-gold ridge
    e_m = ramp.color_ramp.elements.new(0.32)
    e_m.color = (0.86, 0.40, 0.03, 1.0)                           # rich liquid honey-gold
    ramp.color_ramp.elements[2].position = 0.72
    ramp.color_ramp.elements[2].color = (0.16, 0.05, 0.002, 1.0)  # deep dark bronze cylindrical shadow!
    nt.links.new(lw.outputs["Facing"], ramp.inputs["Fac"])

    if "Emission Color" in bsdf.inputs:
        nt.links.new(ramp.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = 1.95
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])


# Wire custom Dawn Verdict materials
if "MI_M16Dawn_Body" in bpy.data.materials:
    build_pbr_mat(bpy.data.materials["MI_M16Dawn_Body"], "Body")
if "MI_M16Dawn_Handguard" in bpy.data.materials:
    build_pbr_mat(bpy.data.materials["MI_M16Dawn_Handguard"], "Handguard")
if "M_M16Dawn_Crystal" in bpy.data.materials:
    build_golden_crystal_mat(bpy.data.materials["M_M16Dawn_Crystal"])
if "M_M16Dawn_Emissive" in bpy.data.materials:
    build_dawn_emissive_mat(bpy.data.materials["M_M16Dawn_Emissive"])

# Assign authentic deep matte charcoal polymer/blued-steel shaders to factory removable furniture (1:1 Concept V2!)
FACTORY_SHADER_SPECS = {
    "M16A2_Stock_Ref":      ((0.011, 0.012, 0.013, 1.0), 0.08, 0.56, 0.28),
    "M16A2_PistolGrip_Ref": ((0.009, 0.010, 0.012, 1.0), 0.05, 0.64, 0.24),
    "M16A2_Magazine_Ref":   ((0.018, 0.020, 0.024, 1.0), 0.78, 0.40, 0.45),
    "M16A2_Muzzle_Ref":     ((0.022, 0.025, 0.030, 1.0), 0.88, 0.34, 0.50),
}
for ob_name, (col, met, rgh, spec) in FACTORY_SHADER_SPECS.items():
    if ob_name in bpy.data.objects:
        ob = bpy.data.objects[ob_name]
        m = bpy.data.materials.new("Mat_" + ob_name)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.inputs["Base Color"].default_value = col
        bsdf.inputs["Metallic"].default_value = met
        bsdf.inputs["Roughness"].default_value = rgh
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = spec
        # Subtle micro-noise on stock/grip/mag so they never look flat CG
        texc = nt.nodes.new("ShaderNodeTexCoord")
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 90.0
        noise.inputs["Detail"].default_value = 6.0
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.06
        nt.links.new(texc.outputs["Object"], noise.inputs["Vector"])
        nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        ob.data.materials.clear()
        ob.data.materials.append(m)
        for p in ob.data.polygons:
            p.use_smooth = True

# Cycles OptiX Studio Lighting matching Concept V2 dark obsidian vignette studio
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
scene.cycles.samples = 96
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 8
scene.cycles.transmission_bounces = 8
scene.render.resolution_x = 1600
scene.render.resolution_y = 900
scene.render.image_settings.file_format = "PNG"
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"
scene.view_settings.exposure = -0.55

world = bpy.data.worlds.new("StudioObsidian")
scene.world = world
world.use_nodes = True
wnt = world.node_tree
wnt.nodes.clear()
wout = wnt.nodes.new("ShaderNodeOutputWorld")
wbg = wnt.nodes.new("ShaderNodeBackground")
wbg.inputs["Color"].default_value = (0.012, 0.014, 0.018, 1.0)
wbg.inputs["Strength"].default_value = 0.42
wnt.links.new(wbg.outputs["Background"], wout.inputs["Surface"])

# Rifle bounds: Y in [-0.789, +0.327], Z in [-0.125, +0.175]
center = Vector((0.0, -0.231, 0.045))
fwd = Vector((0.0, -1.0, 0.0))
right = Vector((-1.0, 0.0, 0.0))
up = Vector((0.0, 0.0, 1.0))
L = 1.116

def add_area(name, loc, target, energy, sz_x, sz_y, color=(1, 1, 1)):
    ld = bpy.data.lights.new(name, type="AREA")
    ld.shape = "RECTANGLE"
    ld.size = sz_x
    ld.size_y = sz_y
    ld.energy = energy
    ld.color = color
    lo = bpy.data.objects.new(name, ld)
    bpy.context.collection.objects.link(lo)
    lo.location = Vector(loc)
    lo.rotation_euler = (Vector(target) - lo.location).to_track_quat("-Z", "Y").to_euler()
    return lo

# Moody AAA dramatic studio softboxes (carving sculptural contrast across ivory bevels, antique gold & dark charcoal!)
add_area("KeyTopLeft",   center - right * 1.40 + fwd * 0.35 + up * 1.35, center, 135, 1.5, 0.55, (1.0, 0.97, 0.92))
add_area("KeyTopRight",  center + right * 1.40 + fwd * 0.35 + up * 1.35, center, 135, 1.5, 0.55, (0.96, 0.97, 1.0))
add_area("RimOverhead",  center + up * 1.55 - fwd * 0.25, center, 110, 2.0, 0.32, (1.0, 0.96, 0.88))
add_area("FillLowFront", center + fwd * 1.25 - up * 0.65, center, 32, 1.4, 0.7, (0.86, 0.91, 1.0))
add_area("CrystalCatch", Vector((0.36, -0.22, 0.26)), Vector((0.018, -0.1465, 0.0955)), 12, 0.14, 0.14, (1.0, 0.92, 0.74))

cam_data = bpy.data.cameras.new("QACam")
cam = bpy.data.objects.new("QACam", cam_data)
bpy.context.collection.objects.link(cam)
scene.camera = cam

def shoot(filename, cam_loc, target, lens=58):
    cam_data.lens = lens
    cam.location = Vector(cam_loc)
    cam.rotation_euler = (Vector(target) - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = str(OUT_DIR / filename)
    bpy.ops.render.render(write_still=True)
    print(f"RENDERED_QA: {OUT_DIR / filename}", flush=True)

# 01 Left 3/4 Hero (EXACT same framing as M16A2_BaseRef_Left34 & Concept_V2_01!)
dist = L * 1.98
shoot(
    "01_Left34_Hero.png",
    center - right * (dist * 0.94) - fwd * (dist * 0.25) + up * (L * 0.13),
    center,
    lens=58,
)

# 02 Right 3/4 Hero (EXACT same framing as M16A2_BaseRef_Right34 & Concept_V2_02!)
shoot(
    "02_Right34_Hero.png",
    center + right * (dist * 0.94) - fwd * (dist * 0.25) + up * (L * 0.13),
    center,
    lens=58,
)

# 03 1P Rear Quarter (EXACT same framing as M16A2_BaseRef_1PRear & Concept_V2_03!)
rear_target = center + fwd * (L * 0.08) + up * (L * 0.05)
shoot(
    "03_1P_RearQuarter.png",
    center - fwd * (L * 0.62) + right * (L * 0.26) + up * (L * 0.23),
    rear_target,
    lens=44,
)

# 04 Handguard + Golden Crystal Core Macro (EXACT 1:1 framing to Concept_V2_04: full flash hider -> crystal core + magwell!)
macro_tgt = Vector((0.0, -0.460, 0.088))
shoot(
    "04_Handguard_Crystal_Macro.png",
    Vector((1.08, -0.60, 0.145)),
    macro_tgt,
    lens=50,
)

# 05 Top-Down 3/4 Overview (inspect top lancet windows, carry handle saddle & symmetry!)
shoot(
    "05_Top_Overview.png",
    center + up * 1.65 - right * 0.45,
    center,
    lens=54,
)

# 06 Ultra-Macro Close-up on Left Receiver Golden Crystal Core & Carry-Handle Arch!
crys_tgt = Vector((0.018, -0.140, 0.105))
shoot(
    "06_CrystalCore_UltraMacro.png",
    Vector((0.36, -0.200, 0.125)),
    crys_tgt,
    lens=66,
)

# 07 Ultra-Macro Close-up on Right Ejection Port, Gold Bolt Carrier, Dust Cover, Delta Ring & Magwell Gills!
ep_tgt = Vector((-0.020, -0.145, 0.072))
shoot(
    "07_EjectionPort_Gills_UltraMacro.png",
    Vector((-0.26, -0.02, 0.155)),
    ep_tgt,
    lens=66,
)

print("STEP3_BLENDER_QA_COMPLETE", flush=True)
