"""Step 3 (Pass 3 - AAA Machined Steel Studio Lighting + Animated Gyro VFX Shaders):
Render Photoreal Cycles OptiX Multi-Angle Textured Studio QA Previews of
M16_AstralOrrery_V4_Master.blend AND save shader setup back so step3c can render
the looping Gyro-Ring Rotation VFX GIFs seamlessly!
"""
from pathlib import Path
import bpy
from mathutils import Vector

PROD = Path(r"F:\FPSGAMEData\ArtProduction\M16AstralOrrery_20261215")
MASTER_BLEND = PROD / "Source" / "M16_AstralOrrery_V4_Master.blend"
SHADED_BLEND = PROD / "Source" / "M16_AstralOrrery_V4_Shaded.blend"
TEX_DIR = PROD / "Textures"
OUT_DIR = Path(r"F:\FPSGAMEData\ArtReviews\M16AstralOrrery_20261215\BlenderPreview")
OUT_DIR.mkdir(parents=True, exist_ok=True)

bpy.ops.wm.open_mainfile(filepath=str(MASTER_BLEND))
scene = bpy.context.scene
scene.frame_set(1)


def load_tex(path: Path, colorspace="sRGB"):
    im = bpy.data.images.load(str(path), check_existing=True)
    im.colorspace_settings.name = colorspace
    return im


def build_pbr_mat(mat, prefix, coat_weight=0.0):
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    t_bc = nt.nodes.new("ShaderNodeTexImage")
    t_bc.image = load_tex(TEX_DIR / f"T_M16Astral_{prefix}_BC.png", "sRGB")
    nt.links.new(t_bc.outputs["Color"], bsdf.inputs["Base Color"])

    t_orm = nt.nodes.new("ShaderNodeTexImage")
    t_orm.image = load_tex(TEX_DIR / f"T_M16Astral_{prefix}_ORM.png", "Non-Color")
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    # CRITICAL AAA STEEL RULE: Zero clearcoat washout on bare cold-milled Barrel/Clamps steel!
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat_weight
        bsdf.inputs["Coat Roughness"].default_value = 0.16

    t_n = nt.nodes.new("ShaderNodeTexImage")
    t_n.image = load_tex(TEX_DIR / f"T_M16Astral_{prefix}_N.png", "Non-Color")
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.inputs["Strength"].default_value = 0.85
    nt.links.new(t_n.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])


def build_starcore_outer_mat(mat):
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (0.06, 0.42, 0.98, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.018
    bsdf.inputs["IOR"].default_value = 1.62
    if "Transmission Weight" in bsdf.inputs:
        bsdf.inputs["Transmission Weight"].default_value = 0.96
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 1.0
        bsdf.inputs["Coat Roughness"].default_value = 0.012

    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.36
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.01, 0.06, 0.36, 1.0)
    e_mid = ramp.color_ramp.elements.new(0.56)
    e_mid.color = (0.05, 0.44, 0.98, 1.0)
    ramp.color_ramp.elements[2].position = 0.88
    ramp.color_ramp.elements[2].color = (0.38, 0.86, 1.0, 1.0)
    nt.links.new(lw.outputs["Fresnel"], ramp.inputs["Fac"])

    if "Emission Color" in bsdf.inputs:
        nt.links.new(ramp.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = 1.35
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])


def build_starcore_inner_plasma_mat():
    """High-contrast swirling electric star-sapphire plasma singularity heart (Object-space 3D nebula!)."""
    mat = bpy.data.materials.new("M_M16Astral_StarCore_InnerPlasma")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (0.02, 0.22, 0.88, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.08

    texc = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 260.0
    noise.inputs["Detail"].default_value = 10.0
    noise.inputs["Roughness"].default_value = 0.62
    noise.inputs["Distortion"].default_value = 2.8
    nt.links.new(texc.outputs["Object"], noise.inputs["Vector"])

    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.56

    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "FLOAT"
    mix.inputs["Factor"].default_value = 0.68
    inv = nt.nodes.new("ShaderNodeMath")
    inv.operation = "SUBTRACT"
    inv.inputs[0].default_value = 1.0
    nt.links.new(lw.outputs["Facing"], inv.inputs[1])
    nt.links.new(inv.outputs["Value"], mix.inputs["A"])
    nt.links.new(noise.outputs["Fac"], mix.inputs["B"])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.28
    ramp.color_ramp.elements[0].color = (0.004, 0.035, 0.28, 1.0)
    e1 = ramp.color_ramp.elements.new(0.52)
    e1.color = (0.02, 0.34, 0.96, 1.0)
    e2 = ramp.color_ramp.elements.new(0.72)
    e2.color = (0.18, 0.78, 1.0, 1.0)
    ramp.color_ramp.elements[3].position = 0.88
    ramp.color_ramp.elements[3].color = (0.86, 0.98, 1.0, 1.0)
    nt.links.new(mix.outputs["Result"], ramp.inputs["Fac"])

    if "Emission Color" in bsdf.inputs:
        nt.links.new(ramp.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = 3.25
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def build_waveguide_mat(mat):
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (0.04, 0.36, 0.96, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.08
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.88
        bsdf.inputs["Coat Roughness"].default_value = 0.04

    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.56
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.50, 0.92, 1.0, 1.0)
    e_mid = ramp.color_ramp.elements.new(0.32)
    e_mid.color = (0.06, 0.50, 1.0, 1.0)
    ramp.color_ramp.elements[2].position = 0.72
    ramp.color_ramp.elements[2].color = (0.01, 0.10, 0.48, 1.0)
    nt.links.new(lw.outputs["Facing"], ramp.inputs["Fac"])

    if "Emission Color" in bsdf.inputs:
        nt.links.new(ramp.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = 2.60
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])


def build_spin_trail_vfx_mat(mat):
    """Translucent additive Holographic Electric-Cyan Energy Arc Trail shader for rotating gyro rings!"""
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    trans = nt.nodes.new("ShaderNodeBsdfTransparent")
    emit = nt.nodes.new("ShaderNodeEmission")
    add = nt.nodes.new("ShaderNodeAddShader")

    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.45
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.55, 0.94, 1.0, 1.0)   # bright ice-cyan filament core
    ramp.color_ramp.elements[1].position = 0.82
    ramp.color_ramp.elements[1].color = (0.03, 0.42, 1.0, 1.0)   # soft sapphire aura halo
    nt.links.new(lw.outputs["Facing"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], emit.inputs["Color"])
    emit.inputs["Strength"].default_value = 3.4

    nt.links.new(trans.outputs["BSDF"], add.inputs[0])
    nt.links.new(emit.outputs["Emission"], add.inputs[1])
    nt.links.new(add.outputs["Shader"], out.inputs["Surface"])


if "MI_M16Astral_Chassis" in bpy.data.materials:
    build_pbr_mat(bpy.data.materials["MI_M16Astral_Chassis"], "Chassis", coat_weight=0.06)
if "MI_M16Astral_Barrel" in bpy.data.materials:
    build_pbr_mat(bpy.data.materials["MI_M16Astral_Barrel"], "Barrel", coat_weight=0.00)
if "M_M16Astral_StarCore" in bpy.data.materials:
    build_starcore_outer_mat(bpy.data.materials["M_M16Astral_StarCore"])
if "M_M16Astral_Waveguide" in bpy.data.materials:
    build_waveguide_mat(bpy.data.materials["M_M16Astral_Waveguide"])
if "M_M16Astral_SpinTrail" in bpy.data.materials:
    build_spin_trail_vfx_mat(bpy.data.materials["M_M16Astral_SpinTrail"])

if "AO_StarCore_InnerHeart" in bpy.data.objects:
    plasma_mat = build_starcore_inner_plasma_mat()
    ob_h = bpy.data.objects["AO_StarCore_InnerHeart"]
    ob_h.data.materials.clear()
    ob_h.data.materials.append(plasma_mat)

FACTORY_SHADER_SPECS = {
    "M16A2_Stock_Ref":      ((0.014, 0.015, 0.017, 1.0), 0.08, 0.52, 0.30),
    "M16A2_PistolGrip_Ref": ((0.011, 0.012, 0.014, 1.0), 0.05, 0.60, 0.25),
    "M16A2_Magazine_Ref":   ((0.024, 0.026, 0.030, 1.0), 0.80, 0.38, 0.48),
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
        texc = nt.nodes.new("ShaderNodeTexCoord")
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 95.0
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

# Deep Dark-Obsidian Matte Studio Floor (ZERO washed gray bright floor — matches Concept V4!)
bpy.ops.mesh.primitive_plane_add(size=40.0, location=(0.0, -0.24, -0.128))
floor_ob = bpy.context.active_object
floor_ob.name = "StudioFloor"
fm = bpy.data.materials.new("StudioFloorMat")
fm.use_nodes = True
fnt = fm.node_tree
fnt.nodes.clear()
fout = fnt.nodes.new("ShaderNodeOutputMaterial")
fbsdf = fnt.nodes.new("ShaderNodeBsdfPrincipled")
fbsdf.inputs["Base Color"].default_value = (0.0012, 0.0015, 0.0022, 1.0)
fbsdf.inputs["Roughness"].default_value = 0.68
fbsdf.inputs["Specular IOR Level"].default_value = 0.10
fnt.links.new(fbsdf.outputs["BSDF"], fout.inputs["Surface"])
floor_ob.data.materials.append(fm)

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
scene.cycles.transparent_max_bounces = 8
scene.render.resolution_x = 1600
scene.render.resolution_y = 900
scene.render.image_settings.file_format = "PNG"
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"
scene.view_settings.exposure = -0.18

world = bpy.data.worlds.new("StudioDarkSlate")
scene.world = world
world.use_nodes = True
wnt = world.node_tree
wnt.nodes.clear()
wout = wnt.nodes.new("ShaderNodeOutputWorld")
wbg = wnt.nodes.new("ShaderNodeBackground")
wbg.inputs["Color"].default_value = (0.014, 0.018, 0.028, 1.0)
wbg.inputs["Strength"].default_value = 0.56
wnt.links.new(wbg.outputs["Background"], wout.inputs["Surface"])

center = Vector((0.0, -0.255, 0.048))
fwd = Vector((0.0, -1.0, 0.0))
right = Vector((-1.0, 0.0, 0.0))
up = Vector((0.0, 0.0, 1.0))
L = 1.12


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


# Sculptural AAA steel softboxes: sharp narrow overhead metallic strip + clean side softboxes
add_area("KeyTopLeft",   center - right * 1.28 + fwd * 0.45 + up * 1.15, center, 190, 1.65, 0.42, (0.95, 0.97, 1.0))
add_area("KeyTopRight",  center + right * 1.28 + fwd * 0.45 + up * 1.15, center, 190, 1.65, 0.42, (0.95, 0.97, 1.0))
add_area("RimOverhead",  center + up * 1.48 - fwd * 0.15, center, 155, 2.30, 0.24, (0.97, 0.99, 1.0))
add_area("FillLowFront", center + fwd * 1.25 - up * 0.45, center, 44,  1.50, 0.55, (0.82, 0.90, 1.0))

# Electric-blue star core interior bounce light illuminating forged carbon & spinning steel gimbal rings!
ld_core = bpy.data.lights.new("CoreStarlightBounce", type="POINT")
ld_core.energy = 2.8
ld_core.shadow_soft_size = 0.015
ld_core.color = (0.12, 0.60, 1.0)
lo_core = bpy.data.objects.new("CoreStarlightBounce", ld_core)
bpy.context.collection.objects.link(lo_core)
lo_core.location = Vector((0.0, -0.172, 0.0935))

cam_data = bpy.data.cameras.new("QACam")
cam = bpy.data.objects.new("QACam", cam_data)
bpy.context.collection.objects.link(cam)
scene.camera = cam

# Save shaded master scene so animation renderer (step3c) reuses exact lighting & shaders!
bpy.ops.wm.save_as_mainfile(filepath=str(SHADED_BLEND))
print(f"SAVED_SHADED_BLEND: {SHADED_BLEND}", flush=True)


def shoot(filename, cam_loc, target, lens=58):
    cam_data.lens = lens
    cam.location = Vector(cam_loc)
    cam.rotation_euler = (Vector(target) - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = str(OUT_DIR / filename)
    bpy.ops.render.render(write_still=True)
    print(f"RENDERED_QA: {OUT_DIR / filename}", flush=True)


dist = L * 1.80
shoot("01_Left34_Hero.png",  center - right * (dist * 0.88) + fwd * (dist * 0.42) + up * (L * 0.17), center, lens=56)
shoot("02_Right34_Hero.png", center + right * (dist * 0.88) + fwd * (dist * 0.42) + up * (L * 0.17), center, lens=56)
shoot("03_1P_RearQuarter.png", Vector((0.38, 0.30, 0.25)), Vector((0.0, -0.24, 0.088)), lens=46)
shoot("04_Macro_SquareBarrelAndCore.png", Vector((0.52, -1.04, 0.175)), Vector((0.0, -0.52, 0.095)), lens=48)
shoot("05_Top_Overview.png", center + up * 1.50 - right * 0.38, center, lens=54)
shoot("06_UltraMacro_SquareCrownAndClamps.png", Vector((0.28, -1.01, 0.148)), Vector((0.0, -0.66, 0.0915)), lens=62)
shoot("07_UltraMacro_DiamondGyroCore.png", Vector((0.36, -0.25, 0.132)), Vector((0.0, -0.188, 0.0935)), lens=60)
print("STEP3_M16_ASTRAL_CYCLES_PASS3_COMPLETE", flush=True)
