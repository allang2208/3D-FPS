"""Step 2 (Model R2 · V2 Hero Polish): Authentic 4K Triplanar Forged-Carbon & Multi-Scale Curvature
GPU Cycles PBR Baking + World-Space 4K Laser Stencils + 9-Module Triangulated MikkTSpace Split FBXs
+ 4-LOD Export + 10 High-Res Hero & Macro 4K PBR Cycles Showcase Renders!
"""
import json
import math
import sys
from pathlib import Path
import numpy as np
import bpy
import bmesh
from mathutils import Vector

MM = 0.001
GRIP_ONLY = ("--grip-only" in sys.argv)

PROD_DIR  = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911SplitBolt_20261227\Model_R2")
CAD_BLEND = PROD_DIR / "M1911_SB2_CAD_Master.blend"
BAKED_MASTER = PROD_DIR / "M1911_SB2_Baked4K_Master.blend"
SYNTH_DIR = PROD_DIR / "SynthTextures"
TEX_DIR   = PROD_DIR / "Textures_4K"
FBX_SPLIT_DIR = PROD_DIR / "FBX_Split"
FBX_LOD_DIR   = PROD_DIR / "FBX_LODs"
REV_DIR   = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\M1911SplitBolt_20261227\Model_R2")

GRIP_BLEND = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PistolGripSurfaces_20261226\Model_R1\m1911\M1911_GripSurface_HiLo.blend")
VEX_FBX    = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\Suppressors_20261220\Model_R2\FBX\VEX30M_M1911\SM_VEX30M_M1911_LOD0.fbx")
M73B_FBX   = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\MuzzleBrakes_20261220\Model_R2\FBX\M73B_M1911\SM_M73B_M1911_LOD0.fbx")
RD01_FBX   = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PanoramicRedDot_20261220\Model_R2\FBX\M1911\SM_RD01_M1911_LOD0.fbx")

for d in (TEX_DIR, FBX_SPLIT_DIR, FBX_LOD_DIR, REV_DIR):
    d.mkdir(parents=True, exist_ok=True)

if GRIP_ONLY and BAKED_MASTER.is_file():
    # Fast surgical grip-only rebuild: keep all 34 already-baked 4K MainBody objects bit-for-bit untouched,
    # swap ONLY 07_GripPanels_Overridable from fresh CAD_Master, and re-bake ONLY T_SB2_GripPanels_2K!
    bpy.ops.wm.open_mainfile(filepath=str(BAKED_MASTER))
    scene = bpy.context.scene
    gp_col = bpy.data.collections.get("07_GripPanels_Overridable")
    if gp_col:
        for o in list(gp_col.objects):
            bpy.data.objects.remove(o, do_unlink=True)
    else:
        gp_col = bpy.data.collections.new("07_GripPanels_Overridable")
        scene.collection.children.link(gp_col)
    with bpy.data.libraries.load(str(CAD_BLEND), link=False) as (df, dt):
        dt.objects = [n for n in df.objects if n.startswith("SB2_09")]
    for o in dt.objects:
        if o is not None:
            gp_col.objects.link(o)
    print(f"V4_GRIP_ONLY_SWAPPED objs={[o.name for o in gp_col.objects]}", flush=True)
else:
    bpy.ops.wm.open_mainfile(filepath=str(CAD_BLEND))
    scene = bpy.context.scene

for o in list(bpy.data.objects):
    if o.type in ("LIGHT", "CAMERA"):
        bpy.data.objects.remove(o, do_unlink=True)

# RTX 3080 Ti OptiX GPU Cycles
scene.render.engine = "CYCLES"
gpu_ok = False
try:
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for backend in ("OPTIX", "CUDA"):
        prefs.compute_device_type = backend
        prefs.get_devices()
        devs = [d for d in prefs.devices if d.type == backend]
        if devs:
            for d in prefs.devices:
                d.use = (d.type == backend)
            scene.cycles.device = "GPU"
            gpu_ok = True
            print(f"CYCLES_GPU_V2 backend={backend} devs={[d.name for d in devs]}", flush=True)
            break
except Exception as ex:
    print(f"CYCLES_GPU_FALLBACK {ex}", flush=True)
if not gpu_ok:
    scene.cycles.device = "CPU"

OLED_PATHS = {
    "07": TEX_DIR / "T_SB2_OLED_07_Normal.png",
    "02": TEX_DIR / "T_SB2_OLED_02_Overpressure.png",
    "00": TEX_DIR / "T_SB2_OLED_00_Empty.png",
}

# Pre-load synthesized authentic 2K Forged Carbon + 2K Tactile Diamond-Knurled Stippled Grip images!
IMG_FC_BC  = bpy.data.images.load(str(SYNTH_DIR / "T_Synth_ForgedCarbon_BC.png"))
IMG_FC_BC.colorspace_settings.name = "sRGB"
IMG_FC_RGH = bpy.data.images.load(str(SYNTH_DIR / "T_Synth_ForgedCarbon_RGH.png"))
IMG_FC_RGH.colorspace_settings.name = "Non-Color"
IMG_FC_MET = bpy.data.images.load(str(SYNTH_DIR / "T_Synth_ForgedCarbon_MET.png"))
IMG_FC_MET.colorspace_settings.name = "Non-Color"
IMG_FC_N   = bpy.data.images.load(str(SYNTH_DIR / "T_Synth_ForgedCarbon_N.png"))
IMG_FC_N.colorspace_settings.name = "Non-Color"

IMG_TG_BC  = bpy.data.images.load(str(SYNTH_DIR / "T_Synth_TactileGrip_BC.png"))
IMG_TG_BC.colorspace_settings.name = "sRGB"
IMG_TG_RGH = bpy.data.images.load(str(SYNTH_DIR / "T_Synth_TactileGrip_RGH.png"))
IMG_TG_RGH.colorspace_settings.name = "Non-Color"
IMG_TG_MET = bpy.data.images.load(str(SYNTH_DIR / "T_Synth_TactileGrip_MET.png"))
IMG_TG_MET.colorspace_settings.name = "Non-Color"
IMG_TG_N   = bpy.data.images.load(str(SYNTH_DIR / "T_Synth_TactileGrip_N.png"))
IMG_TG_N.colorspace_settings.name = "Non-Color"


# ===========================================================================
# 1. BUILD MUSEUM-GRADE V2 PROCEDURAL + TRIPLANAR SYNTHESIZED PBR SHADERS
#    (Includes Geometry.Pointiness CNC chamfer edge-wear catchlights!)
# ===========================================================================
def add_edge_polish(nt, base_col_sock, base_rgh_sock_or_val, edge_boost_col, rgh_drop=0.06, p_lo=0.505, p_hi=0.585):
    """Add authentic AAA CNC chamfer catchlight along convex bevels via Geometry.Pointiness!"""
    geom = nt.nodes.new("ShaderNodeNewGeometry")
    pmap = nt.nodes.new("ShaderNodeMapRange")
    pmap.clamp = True
    pmap.inputs["From Min"].default_value = p_lo
    pmap.inputs["From Max"].default_value = p_hi
    pmap.inputs["To Min"].default_value = 0.0
    pmap.inputs["To Max"].default_value = 1.0
    nt.links.new(geom.outputs["Pointiness"], pmap.inputs["Value"])

    cmix = nt.nodes.new("ShaderNodeMix")
    cmix.data_type = "RGBA"
    nt.links.new(pmap.outputs["Result"], cmix.inputs["Factor"])
    nt.links.new(base_col_sock, cmix.inputs["A"])
    cmix.inputs["B"].default_value = edge_boost_col

    rmix = nt.nodes.new("ShaderNodeMath")
    rmix.operation = "SUBTRACT"
    rmix.use_clamp = True
    r_mul = nt.nodes.new("ShaderNodeMath")
    r_mul.operation = "MULTIPLY"
    r_mul.inputs[1].default_value = rgh_drop
    nt.links.new(pmap.outputs["Result"], r_mul.inputs[0])
    if isinstance(base_rgh_sock_or_val, (int, float)):
        rmix.inputs[0].default_value = base_rgh_sock_or_val
    else:
        nt.links.new(base_rgh_sock_or_val, rmix.inputs[0])
    nt.links.new(r_mul.outputs["Value"], rmix.inputs[1])
    return cmix.outputs["Result"], rmix.outputs["Value"]


def build_v2_pbr_shader(mat, kind: str):
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")

    if kind in ("SB2_FORGED_CARBON", "SB2_GRIP_CARBON"):
        # Authentic 2K Triplanar Razor-Sharp Chopped-Tow Forged Carbon Fiber!
        # Physical tile size: ~135 mm per 2048px tile -> crisp 5-15 mm sheared carbon chips + fine 0.25 mm filaments!
        mp = nt.nodes.new("ShaderNodeMapping")
        sc = 7.4 if kind == "SB2_FORGED_CARBON" else 8.2
        mp.inputs["Scale"].default_value = (sc, sc, sc)
        nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

        def tri_tex(img):
            t = nt.nodes.new("ShaderNodeTexImage")
            t.image = img
            t.projection = "BOX"
            t.projection_blend = 0.16
            nt.links.new(mp.outputs["Vector"], t.inputs["Vector"])
            return t

        t_bc  = tri_tex(IMG_FC_BC)
        t_rgh = tri_tex(IMG_FC_RGH)
        t_met = tri_tex(IMG_FC_MET)
        t_n   = tri_tex(IMG_FC_N)

        # Refined graphite CNC edge catchlight ONLY on convex bevels
        c_out, r_out = add_edge_polish(
            nt, t_bc.outputs["Color"], t_rgh.outputs["Color"],
            edge_boost_col=(0.048, 0.052, 0.062, 1.0), rgh_drop=0.08, p_lo=0.518, p_hi=0.61,
        )

        # Crisp 2K sheared-flake & carbon micro-filament relief (NO blurry mud, NO disco-mirror shards!)
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.18
        bump.inputs["Distance"].default_value = 0.00022
        nt.links.new(t_bc.outputs["Color"], bump.inputs["Height"])

        nrm_m = nt.nodes.new("ShaderNodeNormalMap")
        nrm_m.inputs["Strength"].default_value = 0.52
        nt.links.new(t_n.outputs["Color"], nrm_m.inputs["Color"])
        nt.links.new(nrm_m.outputs["Normal"], bump.inputs["Normal"])

        nt.links.new(c_out, bsdf.inputs["Base Color"])
        nt.links.new(t_met.outputs["Color"], bsdf.inputs["Metallic"])
        nt.links.new(r_out, bsdf.inputs["Roughness"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    elif kind == "SB2_TACTILE_G10_RUBBER":
        # Distinct High-Friction Matte Vulcanized G10/Elastomer with 2K Micro-Pyramid Diamond Knurling + Sand-Grit Stipple!
        # Oriented cleanly along the 20.8-deg grip axis so diamond pyramids align with the grip & 3D CNC traction channels!
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Rotation"].default_value = (math.radians(20.8), 0.0, 0.0)
        mp.inputs["Scale"].default_value = (21.5, 21.5, 21.5)  # ~1.28 mm crisp diamond checkering pitch!
        nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

        def tri_tg(img):
            t = nt.nodes.new("ShaderNodeTexImage")
            t.image = img
            t.projection = "BOX"
            t.projection_blend = 0.14
            nt.links.new(mp.outputs["Vector"], t.inputs["Vector"])
            return t

        t_bc  = tri_tg(IMG_TG_BC)
        t_rgh = tri_tg(IMG_TG_RGH)
        t_met = tri_tg(IMG_TG_MET)
        t_n   = tri_tg(IMG_TG_N)

        # Subtle matte-edge rub highlight ONLY on raised 3D CNC traction rib edges
        c_out, r_out = add_edge_polish(
            nt, t_bc.outputs["Color"], t_rgh.outputs["Color"],
            edge_boost_col=(0.055, 0.058, 0.064, 1.0), rgh_drop=0.06, p_lo=0.520, p_hi=0.62,
        )

        # Strong crisp micro-pyramid + granular stipple tactile normal relief!
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.28
        bump.inputs["Distance"].default_value = 0.00042
        nt.links.new(t_bc.outputs["Color"], bump.inputs["Height"])

        nrm_m = nt.nodes.new("ShaderNodeNormalMap")
        nrm_m.inputs["Strength"].default_value = 0.96
        nt.links.new(t_n.outputs["Color"], nrm_m.inputs["Color"])
        nt.links.new(nrm_m.outputs["Normal"], bump.inputs["Normal"])

        nt.links.new(c_out, bsdf.inputs["Base Color"])
        nt.links.new(t_met.outputs["Color"], bsdf.inputs["Metallic"])
        nt.links.new(r_out, bsdf.inputs["Roughness"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = 0.26

    elif kind == "SB2_DLC_STEEL":
        # Ultra-Fine Longitudinal Brushed DLC Obsidian-Black Steel + CNC Edge Sheen (matches Plate 04 middle!)
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (280.0, 11.0, 310.0)  # razor-fine longitudinal slide brushing!
        nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

        n = nt.nodes.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = 4.2
        n.inputs["Detail"].default_value = 11.0
        n.inputs["Roughness"].default_value = 0.68
        nt.links.new(mp.outputs["Vector"], n.inputs["Vector"])

        mix_c = nt.nodes.new("ShaderNodeMix")
        mix_c.data_type = "RGBA"
        mix_c.inputs["A"].default_value = (0.015, 0.017, 0.022, 1.0)
        mix_c.inputs["B"].default_value = (0.040, 0.044, 0.052, 1.0)
        nt.links.new(n.outputs["Fac"], mix_c.inputs["Factor"])

        r_map = nt.nodes.new("ShaderNodeMapRange")
        r_map.inputs["From Min"].default_value = 0.24
        r_map.inputs["From Max"].default_value = 0.78
        r_map.inputs["To Min"].default_value = 0.21
        r_map.inputs["To Max"].default_value = 0.34
        nt.links.new(n.outputs["Fac"], r_map.inputs["Value"])

        c_out, r_out = add_edge_polish(
            nt, mix_c.outputs["Result"], r_map.outputs["Result"],
            edge_boost_col=(0.095, 0.102, 0.115, 1.0), rgh_drop=0.07, p_lo=0.51, p_hi=0.59,
        )

        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.058
        bump.inputs["Distance"].default_value = 0.00024
        nt.links.new(n.outputs["Fac"], bump.inputs["Height"])

        nt.links.new(c_out, bsdf.inputs["Base Color"])
        bsdf.inputs["Metallic"].default_value = 0.90
        nt.links.new(r_out, bsdf.inputs["Roughness"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    elif kind == "SB2_TI_TUNGSTEN":
        # Rich Bead-Blasted Warm Titanium-Tungsten Frame Alloy + Edge Catchlight (matches Plate 04 sphere!)
        n = nt.nodes.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = 620.0
        n.inputs["Detail"].default_value = 9.0
        n.inputs["Roughness"].default_value = 0.72
        nt.links.new(tc.outputs["Object"], n.inputs["Vector"])

        mix_c = nt.nodes.new("ShaderNodeMix")
        mix_c.data_type = "RGBA"
        mix_c.inputs["A"].default_value = (0.082, 0.080, 0.074, 1.0)
        mix_c.inputs["B"].default_value = (0.126, 0.122, 0.114, 1.0)
        nt.links.new(n.outputs["Fac"], mix_c.inputs["Factor"])

        r_map = nt.nodes.new("ShaderNodeMapRange")
        r_map.inputs["To Min"].default_value = 0.30
        r_map.inputs["To Max"].default_value = 0.40
        nt.links.new(n.outputs["Fac"], r_map.inputs["Value"])

        c_out, r_out = add_edge_polish(
            nt, mix_c.outputs["Result"], r_map.outputs["Result"],
            edge_boost_col=(0.210, 0.206, 0.196, 1.0), rgh_drop=0.09, p_lo=0.51, p_hi=0.585,
        )

        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.048
        bump.inputs["Distance"].default_value = 0.00022
        nt.links.new(n.outputs["Fac"], bump.inputs["Height"])

        nt.links.new(c_out, bsdf.inputs["Base Color"])
        bsdf.inputs["Metallic"].default_value = 0.87
        nt.links.new(r_out, bsdf.inputs["Roughness"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    elif kind == "SB2_CHROME_PISTON":
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (20.0, 280.0, 20.0)
        nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
        n = nt.nodes.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = 4.0; n.inputs["Detail"].default_value = 6.0
        nt.links.new(mp.outputs["Vector"], n.inputs["Vector"])

        r_map = nt.nodes.new("ShaderNodeMapRange")
        r_map.inputs["To Min"].default_value = 0.055
        r_map.inputs["To Max"].default_value = 0.125
        nt.links.new(n.outputs["Fac"], r_map.inputs["Value"])

        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.025; bump.inputs["Distance"].default_value = 0.00018
        nt.links.new(n.outputs["Fac"], bump.inputs["Height"])

        bsdf.inputs["Base Color"].default_value = (0.84, 0.87, 0.90, 1.0)
        bsdf.inputs["Metallic"].default_value = 0.99
        nt.links.new(r_map.outputs["Result"], bsdf.inputs["Roughness"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    elif kind == "SB2_TI_BARREL":
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (18.0, 260.0, 18.0)
        nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
        n = nt.nodes.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = 4.5; n.inputs["Detail"].default_value = 7.0
        nt.links.new(mp.outputs["Vector"], n.inputs["Vector"])

        mix_c = nt.nodes.new("ShaderNodeMix")
        mix_c.data_type = "RGBA"
        mix_c.inputs["A"].default_value = (0.40, 0.42, 0.45, 1.0)
        mix_c.inputs["B"].default_value = (0.56, 0.58, 0.61, 1.0)
        nt.links.new(n.outputs["Fac"], mix_c.inputs["Factor"])

        r_map = nt.nodes.new("ShaderNodeMapRange")
        r_map.inputs["To Min"].default_value = 0.16
        r_map.inputs["To Max"].default_value = 0.25
        nt.links.new(n.outputs["Fac"], r_map.inputs["Value"])

        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.042; bump.inputs["Distance"].default_value = 0.00022
        nt.links.new(n.outputs["Fac"], bump.inputs["Height"])

        nt.links.new(mix_c.outputs["Result"], bsdf.inputs["Base Color"])
        bsdf.inputs["Metallic"].default_value = 0.96
        nt.links.new(r_map.outputs["Result"], bsdf.inputs["Roughness"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    elif kind == "SB2_ANODIZED_BLUE":
        n = nt.nodes.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = 440.0; n.inputs["Detail"].default_value = 7.0
        nt.links.new(tc.outputs["Object"], n.inputs["Vector"])
        mix_c = nt.nodes.new("ShaderNodeMix")
        mix_c.data_type = "RGBA"
        mix_c.inputs["A"].default_value = (0.048, 0.245, 0.460, 1.0)
        mix_c.inputs["B"].default_value = (0.105, 0.395, 0.660, 1.0)
        nt.links.new(n.outputs["Fac"], mix_c.inputs["Factor"])

        r_map = nt.nodes.new("ShaderNodeMapRange")
        r_map.inputs["To Min"].default_value = 0.19
        r_map.inputs["To Max"].default_value = 0.28
        nt.links.new(n.outputs["Fac"], r_map.inputs["Value"])

        c_out, r_out = add_edge_polish(
            nt, mix_c.outputs["Result"], r_map.outputs["Result"],
            edge_boost_col=(0.240, 0.620, 0.880, 1.0), rgh_drop=0.07, p_lo=0.51, p_hi=0.58,
        )
        nt.links.new(c_out, bsdf.inputs["Base Color"])
        bsdf.inputs["Metallic"].default_value = 0.91
        nt.links.new(r_out, bsdf.inputs["Roughness"])

    elif kind == "SB2_BRASS_CASE":
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (18.0, 220.0, 18.0)
        nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
        n = nt.nodes.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = 4.0
        nt.links.new(mp.outputs["Vector"], n.inputs["Vector"])
        mix_c = nt.nodes.new("ShaderNodeMix"); mix_c.data_type = "RGBA"
        mix_c.inputs["A"].default_value = (0.64, 0.44, 0.14, 1.0)
        mix_c.inputs["B"].default_value = (0.84, 0.62, 0.22, 1.0)
        nt.links.new(n.outputs["Fac"], mix_c.inputs["Factor"])
        nt.links.new(mix_c.outputs["Result"], bsdf.inputs["Base Color"])
        bsdf.inputs["Metallic"].default_value = 0.98
        bsdf.inputs["Roughness"].default_value = 0.18

    elif kind == "SB2_COPPER_BULLET":
        bsdf.inputs["Base Color"].default_value = (0.72, 0.34, 0.15, 1.0)
        bsdf.inputs["Metallic"].default_value = 0.97
        bsdf.inputs["Roughness"].default_value = 0.21

    elif kind == "SB2_HARDWARE_DARK":
        bsdf.inputs["Base Color"].default_value = (0.014, 0.016, 0.020, 1.0)
        bsdf.inputs["Metallic"].default_value = 0.85
        bsdf.inputs["Roughness"].default_value = 0.32

    elif kind == "SB2_CAVITY_MATTE":
        bsdf.inputs["Base Color"].default_value = (0.005, 0.006, 0.008, 1.0)
        bsdf.inputs["Metallic"].default_value = 0.20
        bsdf.inputs["Roughness"].default_value = 0.88


OPAQUE_MATS = [
    "SB2_FORGED_CARBON", "SB2_GRIP_CARBON", "SB2_TACTILE_G10_RUBBER", "SB2_DLC_STEEL", "SB2_TI_TUNGSTEN",
    "SB2_CHROME_PISTON", "SB2_TI_BARREL", "SB2_ANODIZED_BLUE", "SB2_BRASS_CASE",
    "SB2_COPPER_BULLET", "SB2_HARDWARE_DARK", "SB2_CAVITY_MATTE",
]
for mn in OPAQUE_MATS:
    if mn in bpy.data.materials:
        build_v2_pbr_shader(bpy.data.materials[mn], mn)
    # Also rebuild appended duplicate material names (e.g. SB2_GRIP_CARBON.001) in --grip-only mode!
    for m in bpy.data.materials:
        if m.name.startswith(mn + "."):
            build_v2_pbr_shader(m, mn)

# ===========================================================================
# 2. PARTITION SPLIT OBJECTS & ZERO-OVERLAP MULTI-OBJECT UV0 PACKING
# ===========================================================================
main_body_objs, grip_panel_objs, emissive_objs, oled_objs, glass_objs = [], [], [], [], []
for o in bpy.data.objects:
    if o.type != "MESH":
        continue
    m0 = o.data.materials[0].name if o.data.materials else ""
    if o.get("sb2_overridable", False):
        grip_panel_objs.append(o)
    elif m0 in ("SB2_EMISSIVE_CYAN", "SB2_EMISSIVE_TRIT", "SB2_EMISSIVE_RED"):
        emissive_objs.append(o)
    elif m0 in ("SB2_OLED_DISPLAY", "M_SB2_OLED_Display") or o.get("sb2_group") == "oled_display":
        oled_objs.append(o)
    elif m0 in ("SB2_OPTIC_GLASS", "SB2_WITNESS_GLASS", "M_SB2_OpticGlass", "M_SB2_WitnessGlass") or o.get("sb2_group") in ("glass_witness", "builtin_optic_glass"):
        glass_objs.append(o)
    else:
        main_body_objs.append(o)

print(f"V2_BUCKETS main={len(main_body_objs)} grip={len(grip_panel_objs)} emis={len(emissive_objs)} oled={len(oled_objs)} glass={len(glass_objs)}", flush=True)


HERO_TEXEL_BOOST = {
    "SB2_02a_FrontShroud_Carbon":      2.35,  # 5.5x area texel priority on muzzle shroud -> razor-crisp 2K carbon & laser text!
    "SB2_02e_FrontShroud_MuzzleCrown": 1.85,
    "SB2_06a_RearSlide_DLCSteel":      1.65,
    "SB2_01b_Frame_DustRail":          1.45,
    "SB2_01g_Frame_TriggerGuardCNC":   1.55,
    "SB2_10a_Trigger_SkeletonMatch":   1.85,
    "SB2_01a_Frame_ErgoLower":         1.25,
}
DEPRIORITIZE_UV = {
    "SB2_02c_FrontShroud_VentPlenum":  0.30,
    "SB2_05c_RecoilGuide_Base":        0.45,
    "SB2_14a_Mag_Body":                0.45,
    "SB2_01e_Frame_BackstrapCheckering": 0.55,
}


def multi_object_uv_pack(objs, margin=0.0012, is_grip=False):
    """High-efficiency hero-weighted UV0 packing:
      - Maximizes texel density on muzzle shroud, slide, frame, trigger & outer grip faces!
      - Shrinks hidden back/interior faces so visible forged carbon gets ~4x-6x more 4K/2K pixels!
    """
    for o in objs:
        if not o.data.uv_layers:
            o.data.uv_layers.new(name="UVMap")
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(
        angle_limit=math.radians(56.0), island_margin=margin,
        area_weight=0.0, correct_aspect=True, scale_to_bounds=False,
    )
    bpy.ops.object.mode_set(mode="OBJECT")

    # Apply hero texel priority scaling directly in bmesh UV space BEFORE pack_islands(scale=False)!
    for o in objs:
        scale_f = HERO_TEXEL_BOOST.get(o.name, DEPRIORITIZE_UV.get(o.name, 1.0))
        bm = bmesh.new(); bm.from_mesh(o.data)
        uv_l = bm.loops.layers.uv.active
        if uv_l:
            for f in bm.faces:
                f_scale = scale_f
                if is_grip and o.name in ("SB2_09a_GripPanels_ForgedCarbon", "SB2_09c_GripPanels_TactileInlay"):
                    # Outer sculpted tactile grip face gets 2.8x texel priority over hidden inner mount face!
                    cx = abs(f.calc_center_median().x * 1000.0)
                    f_scale = 2.80 if cx >= 12.6 else 0.32
                elif o.name == "SB2_02a_FrontShroud_Carbon":
                    # Outer visible shroud flanks & top crown get extra priority over deep internal barrel tunnel!
                    c = f.calc_center_median() * 1000.0
                    if abs(c.x) < 9.8 and 14.5 < c.z < 37.5 and c.y > -176.0:
                        f_scale = 0.40
                if abs(f_scale - 1.0) > 0.01:
                    for lp in f.loops:
                        lp[uv_l].uv.x *= f_scale
                        lp[uv_l].uv.y *= f_scale
        bm.to_mesh(o.data); bm.free()

    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    # Blender pack_islands with scale=False preserves our hero priority ratios while packing cleanly into [0,1]^2!
    bpy.ops.uv.pack_islands(margin=margin, rotate=True, scale=False)
    bpy.ops.object.mode_set(mode="OBJECT")

    # Guarantee 100% normalized [0.004, 0.996]^2 bounds across all objects in this atlas!
    umin, vmin = 1e9, 1e9
    umax, vmax = -1e9, -1e9
    for o in objs:
        uv_data = o.data.uv_layers.active.data
        for d in uv_data:
            u, v = d.uv.x, d.uv.y
            if u < umin: umin = u
            if u > umax: umax = u
            if v < vmin: vmin = v
            if v > vmax: vmax = v
    span = max(umax - umin, vmax - vmin, 1e-6)
    if umin < 0.002 or vmin < 0.002 or umax > 0.998 or vmax > 0.998 or span < 0.92:
        pad = 0.004
        k = (1.0 - 2.0 * pad) / span
        for o in objs:
            for d in o.data.uv_layers.active.data:
                d.uv.x = pad + (d.uv.x - umin) * k
                d.uv.y = pad + (d.uv.y - vmin) * k


if not GRIP_ONLY:
    multi_object_uv_pack(main_body_objs, margin=0.0012, is_grip=False)
multi_object_uv_pack(grip_panel_objs, margin=0.0020, is_grip=True)


def make_bake_proxy(objs, proxy_name):
    dups = []
    for o in objs:
        d = o.copy(); d.data = o.data.copy()
        d.hide_render = False; d.hide_viewport = False
        scene.collection.objects.link(d)
        dups.append(d)
    bpy.ops.object.select_all(action="DESELECT")
    for d in dups:
        d.select_set(True)
    bpy.context.view_layer.objects.active = dups[0]
    bpy.ops.object.join()
    proxy = bpy.context.active_object
    proxy.name = proxy_name
    proxy.hide_render = False; proxy.hide_viewport = False
    return proxy


# ===========================================================================
# 3. BAKE 4K MAINBODY & 2K GRIPPANELS PBR + WORLD-SPACE 4K LASER STENCILS
# ===========================================================================
world = bpy.data.worlds.new("BakeWorld")
scene.world = world; world.use_nodes = True
bg_n = world.node_tree.nodes.get("Background")
bg_n.inputs["Color"].default_value = (1, 1, 1, 1); bg_n.inputs["Strength"].default_value = 1.0


def bake_pass_np(obj, res: int, bake_type: str, target_input=None, samples=8, is_color=False, custom_shader_fn=None):
    img = bpy.data.images.new(f"TmpBake_{obj.name}_{bake_type}", width=res, height=res, alpha=False, float_buffer=True)
    img.colorspace_settings.name = "sRGB" if is_color else "Non-Color"
    saved_links, temp_nodes = [], []
    for mat in obj.data.materials:
        if not mat or not mat.use_nodes:
            continue
        nt = mat.node_tree
        tex_n = nt.nodes.new("ShaderNodeTexImage")
        tex_n.image = img
        for n in nt.nodes:
            n.select = False
        tex_n.select = True; nt.nodes.active = tex_n
        temp_nodes.append((nt, tex_n))

        out_n = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None)
        bsdf  = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if custom_shader_fn is not None and out_n:
            orig_from = out_n.inputs["Surface"].links[0].from_socket if out_n.inputs["Surface"].links else None
            saved_links.append((nt, out_n, orig_from))
            for an in custom_shader_fn(nt, out_n):
                temp_nodes.append((nt, an))
        elif target_input is not None and out_n and bsdf:
            orig_from = out_n.inputs["Surface"].links[0].from_socket if out_n.inputs["Surface"].links else None
            saved_links.append((nt, out_n, orig_from))
            emit = nt.nodes.new("ShaderNodeEmission"); temp_nodes.append((nt, emit))
            inp = bsdf.inputs[target_input]
            if inp.is_linked:
                nt.links.new(inp.links[0].from_socket, emit.inputs["Color"])
            else:
                dv = inp.default_value
                emit.inputs["Color"].default_value = (dv, dv, dv, 1.0) if isinstance(dv, (int, float)) else tuple(dv)
            nt.links.new(emit.outputs["Emission"], out_n.inputs["Surface"])

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True); bpy.context.view_layer.objects.active = obj
    scene.cycles.samples = samples
    scene.render.bake.margin = 14 if res >= 4096 else 8
    scene.render.bake.margin_type = "EXTEND"
    scene.render.bake.use_clear = True
    if bake_type == "NORMAL":
        scene.render.bake.normal_space = "TANGENT"
        scene.render.bake.normal_r = "POS_X"
        scene.render.bake.normal_g = "NEG_Y"  # DirectX -Y for UE 5.8!
        scene.render.bake.normal_b = "POS_Z"
        bpy.ops.object.bake(type="NORMAL")
    elif bake_type == "AO":
        bpy.ops.object.bake(type="AO")
    else:
        bpy.ops.object.bake(type="EMIT")

    arr = np.empty(res * res * 4, dtype=np.float32)
    img.pixels.foreach_get(arr)
    arr = arr.reshape((res, res, 4))
    for nt, out_n, orig_from in saved_links:
        if orig_from:
            nt.links.new(orig_from, out_n.inputs["Surface"])
    for nt, n in temp_nodes:
        try:
            nt.nodes.remove(n)
        except Exception:
            pass
    bpy.data.images.remove(img)
    return arr


def lin_to_srgb_np(lin: np.ndarray) -> np.ndarray:
    """Exact IEC 61966-2-1 linear -> sRGB transfer for physically calibrated UE 5.8 & Cycles sRGB PNGs!"""
    x = np.clip(lin, 0.0, 1.0)
    return np.where(x <= 0.0031308, 12.92 * x, 1.055 * np.power(np.maximum(x, 1e-8), 1.0 / 2.4) - 0.055)


def save_np_png(arr_lin: np.ndarray, out_path: Path, encode_srgb: bool):
    """Write exact bit-for-bit calibrated 8-bit PNG via Non-Color raw passthrough (zero Blender double/missing gamma!)."""
    h, w, _ = arr_lin.shape
    img = bpy.data.images.new(out_path.stem, width=w, height=h, alpha=False, float_buffer=False)
    img.colorspace_settings.name = "Non-Color"
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgb = lin_to_srgb_np(arr_lin[:, :, :3]) if encode_srgb else np.clip(arr_lin[:, :, :3], 0.0, 1.0)
    rgba[:, :, :3] = rgb
    img.pixels.foreach_set(rgba.ravel())
    img.filepath_raw = str(out_path); img.file_format = "PNG"
    old_vt = scene.view_settings.view_transform
    scene.view_settings.view_transform = "Standard"
    img.save()
    scene.view_settings.view_transform = old_vt
    bpy.data.images.remove(img)


def apply_world_laser_stencil(bc, rgh, met, pos_arr, nrm_w_arr):
    pos_mm = pos_arr[:, :, :3] * 500.0 - 250.0
    wn = nrm_w_arr[:, :, :3] * 2.0 - 1.0
    px, py, pz = pos_mm[:, :, 0], pos_mm[:, :, 1], pos_mm[:, :, 2]
    wn_x = wn[:, :, 0]
    mask_2d = np.load(PROD_DIR / "shroud_laser_mask.npy").astype(np.float32)
    mh, mw = mask_2d.shape
    em = np.zeros(px.shape, dtype=np.float32)

    y0, y1 = -104.0, -64.5
    z0, z1 =  27.2,  35.6
    for side in (+1.0, -1.0):
        sel = (
            ((wn_x * side) > 0.85)
            & ((px * side) >= 12.6) & ((px * side) <= 13.8)
            & (py >= y0) & (py <= y1)
            & (pz >= z0) & (pz <= z1)
        )
        if not np.any(sel):
            continue
        u = (py[sel] - y0) / (y1 - y0) if side > 0 else (y1 - py[sel]) / (y1 - y0)
        v = (z1 - pz[sel]) / (z1 - z0)
        ix = np.clip((u * (mw - 1)).astype(np.int32), 0, mw - 1)
        iy = np.clip((v * (mh - 1)).astype(np.int32), 0, mh - 1)
        em[sel] = np.maximum(em[sel], mask_2d[iy, ix])

    hit_px = int(np.sum(em > 0.1))
    print(f"V2_LASER_STENCIL hit_pixels={hit_px:,}", flush=True)
    if hit_px > 0:
        e = np.clip(em * 0.86, 0.0, 1.0)
        etch_col = np.array([0.40, 0.43, 0.48], dtype=np.float32)  # refined subtle titanium-silver laser etch
        bc[:, :, :3] = bc[:, :, :3] * (1.0 - e[:, :, None]) + etch_col * e[:, :, None]
        rgh[:, :, 0] = rgh[:, :, 0] * (1.0 - e * 0.45) + 0.44 * (e * 0.45)
        met[:, :, 0] = met[:, :, 0] * (1.0 - e * 0.40) + 0.32 * (e * 0.40)
    return bc, rgh, met


def make_pos_shader(nt, out_n):
    g = nt.nodes.new("ShaderNodeNewGeometry")
    vm = nt.nodes.new("ShaderNodeVectorMath"); vm.operation = "MULTIPLY_ADD"
    vm.inputs[1].default_value = (2.0, 2.0, 2.0); vm.inputs[2].default_value = (0.5, 0.5, 0.5)
    em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(g.outputs["Position"], vm.inputs[0])
    nt.links.new(vm.outputs["Vector"], em.inputs["Color"])
    nt.links.new(em.outputs["Emission"], out_n.inputs["Surface"])
    return [g, vm, em]


def make_wnrm_shader(nt, out_n):
    g = nt.nodes.new("ShaderNodeNewGeometry")
    vm = nt.nodes.new("ShaderNodeVectorMath"); vm.operation = "MULTIPLY_ADD"
    vm.inputs[1].default_value = (0.5, 0.5, 0.5); vm.inputs[2].default_value = (0.5, 0.5, 0.5)
    em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(g.outputs["Normal"], vm.inputs[0])
    nt.links.new(vm.outputs["Vector"], em.inputs["Color"])
    nt.links.new(em.outputs["Emission"], out_n.inputs["Surface"])
    return [g, vm, em]


def bake_atlas_group(objs, prefix: str, res: int, apply_laser: bool = False):
    print(f"V2_BAKING {prefix} res={res} objs={len(objs)}", flush=True)
    for o in objs:
        o.hide_render = True
    proxy = make_bake_proxy(objs, f"_BakeProxy_{prefix}")

    bc  = bake_pass_np(proxy, res, "EMIT", target_input="Base Color", samples=2, is_color=True)
    rgh = bake_pass_np(proxy, res, "EMIT", target_input="Roughness",  samples=2, is_color=False)
    met = bake_pass_np(proxy, res, "EMIT", target_input="Metallic",   samples=2, is_color=False)
    ao  = bake_pass_np(proxy, res, "AO",   target_input=None,         samples=20, is_color=False)
    nrm = bake_pass_np(proxy, res, "NORMAL", target_input=None,       samples=4, is_color=False)

    # Rich 38% micro-crevice AO darkening on BaseColor (deepens serrations, backstrap checkering, Torx sockets!)
    ao_fac = np.clip(ao[:, :, 0:1], 0.12, 1.0)
    bc[:, :, :3] *= (0.62 + 0.38 * ao_fac)

    if apply_laser:
        pos_w = bake_pass_np(proxy, res, "EMIT", samples=1, custom_shader_fn=make_pos_shader)
        nrm_w = bake_pass_np(proxy, res, "EMIT", samples=1, custom_shader_fn=make_wnrm_shader)
        bc, rgh, met = apply_world_laser_stencil(bc, rgh, met, pos_w, nrm_w)

    orm = np.ones_like(bc)
    orm[:, :, 0] = np.clip(ao[:, :, 0] * 0.88 + 0.12, 0.14, 1.0)
    orm[:, :, 1] = np.clip(rgh[:, :, 0], 0.05, 0.96)
    orm[:, :, 2] = np.clip(met[:, :, 0], 0.0, 1.0)

    suffix = "4K" if res >= 4096 else "2K"
    p_bc  = TEX_DIR / f"{prefix}_BC_{suffix}.png"
    p_orm = TEX_DIR / f"{prefix}_ORM_{suffix}.png"
    p_n   = TEX_DIR / f"{prefix}_N_{suffix}.png"
    save_np_png(bc,  p_bc,  encode_srgb=True)
    save_np_png(orm, p_orm, encode_srgb=False)
    save_np_png(nrm, p_n,   encode_srgb=False)

    if res >= 4096:
        bm_u = bmesh.new(); bm_u.from_mesh(proxy.data)
        bmesh.ops.triangulate(bm_u, faces=bm_u.faces)
        uv_l = bm_u.loops.layers.uv.active
        area_sum = 0.0
        if uv_l:
            for f in bm_u.faces:
                u0, u1, u2 = f.loops[0][uv_l].uv, f.loops[1][uv_l].uv, f.loops[2][uv_l].uv
                area_sum += 0.5 * abs((u1.x - u0.x) * (u2.y - u0.y) - (u2.x - u0.x) * (u1.y - u0.y))
        bm_u.free()
        util_pct = min(area_sum * 100.0, 99.9)
        (PROD_DIR / "uv_stats.json").write_text(json.dumps({"mainbody_uv_fill_pct": round(util_pct, 2), "res": res}, indent=2), encoding="utf-8")
        print(f"V2_UV_STATS util_pct={util_pct:.2f}%", flush=True)

    bpy.data.objects.remove(proxy, do_unlink=True)
    for o in objs:
        o.hide_render = False
    print(f"V2_BAKED_OK {prefix} BC={p_bc.stat().st_size:,} ORM={p_orm.stat().st_size:,} N={p_n.stat().st_size:,}", flush=True)
    return p_bc, p_orm, p_n


for o in glass_objs + emissive_objs:
    o.hide_render = True
if GRIP_ONLY:
    mb_bc  = TEX_DIR / "T_SB2_MainBody_BC_4K.png"
    mb_orm = TEX_DIR / "T_SB2_MainBody_ORM_4K.png"
    mb_n   = TEX_DIR / "T_SB2_MainBody_N_4K.png"
    print("V4_GRIP_ONLY_REUSING_4K_MAINBODY", flush=True)
else:
    mb_bc, mb_orm, mb_n = bake_atlas_group(main_body_objs, "T_SB2_MainBody", 4096, apply_laser=True)
gp_bc, gp_orm, gp_n = bake_atlas_group(grip_panel_objs, "T_SB2_GripPanels", 2048, apply_laser=False)
for o in glass_objs + emissive_objs:
    o.hide_render = False


# ===========================================================================
# 4. ASSIGN FINAL BAKED 4K PBR MATERIALS + CRYSTAL-CLEAR FRESNEL OPTIC GLASS
# ===========================================================================
def make_baked_material(mat_name: str, p_bc: Path, p_orm: Path, p_n: Path, coat=0.0):
    m = bpy.data.materials.new(mat_name)
    m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out_n = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out_n.inputs["Surface"])

    def add_tex(fp, cs):
        im = bpy.data.images.load(str(fp)); im.colorspace_settings.name = cs
        n = nt.nodes.new("ShaderNodeTexImage"); n.image = im
        return n

    n_bc = add_tex(p_bc, "sRGB"); n_orm = add_tex(p_orm, "Non-Color"); n_n = add_tex(p_n, "Non-Color")
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(n_orm.outputs["Color"], sep.inputs["Color"])

    ao_mix = nt.nodes.new("ShaderNodeMix"); ao_mix.data_type = "RGBA"; ao_mix.blend_type = "MULTIPLY"
    ao_mix.inputs["Factor"].default_value = 0.25
    nt.links.new(n_bc.outputs["Color"], ao_mix.inputs["A"])
    nt.links.new(sep.outputs["Red"], ao_mix.inputs["B"])

    nt.links.new(ao_mix.outputs["Result"], bsdf.inputs["Base Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
    if coat > 0.0 and "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
        bsdf.inputs["Coat Roughness"].default_value = 0.24

    # Flip G ONLY for Cycles preview (OpenGL), since PNG is UE 5.8 DirectX -Y!
    sep_n = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(n_n.outputs["Color"], sep_n.inputs["Color"])
    inv_g = nt.nodes.new("ShaderNodeMath"); inv_g.operation = "SUBTRACT"; inv_g.inputs[0].default_value = 1.0
    nt.links.new(sep_n.outputs["Green"], inv_g.inputs[1])
    comb_n = nt.nodes.new("ShaderNodeCombineColor")
    nt.links.new(sep_n.outputs["Red"], comb_n.inputs["Red"])
    nt.links.new(inv_g.outputs["Value"], comb_n.inputs["Green"])
    nt.links.new(sep_n.outputs["Blue"], comb_n.inputs["Blue"])
    nrm_node = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(comb_n.outputs["Color"], nrm_node.inputs["Color"])
    nt.links.new(nrm_node.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def make_oled_material(img_path: Path, name="M_SB2_OLED_Display"):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out_n = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out_n.inputs["Surface"])
    im = bpy.data.images.load(str(img_path)); im.colorspace_settings.name = "sRGB"
    t = nt.nodes.new("ShaderNodeTexImage"); t.image = im; t.extension = "CLIP"
    nt.links.new(t.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(t.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 3.0
    bsdf.inputs["Roughness"].default_value = 0.06
    bsdf.inputs["Metallic"].default_value = 0.04
    return m, t


def make_optic_glass_mat():
    """Crystal-clear frameless sapphire optic glass with glowing electric ice-blue beveled edge rim!
    Flat viewing pane is 90% transparent (ZERO milky plastic haze!), while grazing bevel edges catch neon cyan rim!
    """
    m = bpy.data.materials.new("M_SB2_OpticGlass"); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out_n = nt.nodes.new("ShaderNodeOutputMaterial")

    transp = nt.nodes.new("ShaderNodeBsdfTransparent")
    transp.inputs["Color"].default_value = (0.76, 0.93, 1.00, 1.0)

    glossy = nt.nodes.new("ShaderNodeBsdfGlossy")
    glossy.inputs["Color"].default_value = (0.45, 0.85, 1.00, 1.0)
    glossy.inputs["Roughness"].default_value = 0.025

    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.22

    # Base glass mix: almost fully transparent at normal incidence, glossy reflection at steep grazing angle
    m_glass = nt.nodes.new("ShaderNodeMixShader")
    p_refl = nt.nodes.new("ShaderNodeMath"); p_refl.operation = "POWER"; p_refl.inputs[1].default_value = 3.2
    nt.links.new(lw.outputs["Facing"], p_refl.inputs[0])
    nt.links.new(p_refl.outputs["Value"], m_glass.inputs["Fac"])
    nt.links.new(transp.outputs["BSDF"], m_glass.inputs[1])
    nt.links.new(glossy.outputs["BSDF"], m_glass.inputs[2])

    # Crisp electric ice-blue edge-lit bevel rim ONLY (Facing^5.5 stays ~0 on flat pane, glows bright cyan on curved bevel!)
    p_rim = nt.nodes.new("ShaderNodeMath"); p_rim.operation = "POWER"; p_rim.inputs[1].default_value = 5.5
    mul_rim = nt.nodes.new("ShaderNodeMath"); mul_rim.operation = "MULTIPLY"; mul_rim.inputs[1].default_value = 4.2
    nt.links.new(lw.outputs["Facing"], p_rim.inputs[0])
    nt.links.new(p_rim.outputs["Value"], mul_rim.inputs[0])

    emit = nt.nodes.new("ShaderNodeEmission")
    emit.inputs["Color"].default_value = (0.14, 0.78, 1.00, 1.0)
    nt.links.new(mul_rim.outputs["Value"], emit.inputs["Strength"])

    add_sh = nt.nodes.new("ShaderNodeAddShader")
    nt.links.new(m_glass.outputs["Shader"], add_sh.inputs[0])
    nt.links.new(emit.outputs["Emission"], add_sh.inputs[1])
    nt.links.new(add_sh.outputs["Shader"], out_n.inputs["Surface"])
    return m


def make_witness_glass_mat():
    m = bpy.data.materials.new("M_SB2_WitnessGlass"); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out_n = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out_n.inputs["Surface"])
    bsdf.inputs["Base Color"].default_value = (0.025, 0.030, 0.038, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.05
    bsdf.inputs["IOR"].default_value = 1.50
    bsdf.inputs["Alpha"].default_value = 0.22
    return m


M_MAIN = bpy.data.materials.get("M_SB2_MainBody_4K") if GRIP_ONLY else make_baked_material("M_SB2_MainBody_4K", mb_bc, mb_orm, mb_n, coat=0.04)
if M_MAIN is None:
    M_MAIN = make_baked_material("M_SB2_MainBody_4K", mb_bc, mb_orm, mb_n, coat=0.04)
# Zero glossy clearcoat on tactile grip panels so the vulcanized G10/elastomer anti-slip texture stays authentically matte & grippy!
M_GRIP = make_baked_material("M_SB2_GripPanels_2K", gp_bc, gp_orm, gp_n, coat=0.0)
for n in M_GRIP.node_tree.nodes:
    if n.type == "BSDF_PRINCIPLED" and "Specular IOR Level" in n.inputs:
        n.inputs["Specular IOR Level"].default_value = 0.28

if GRIP_ONLY and bpy.data.materials.get("M_SB2_OLED_Display"):
    M_OLED = bpy.data.materials["M_SB2_OLED_Display"]
    OLED_TEX_NODE = next(n for n in M_OLED.node_tree.nodes if n.type == "TEX_IMAGE")
    M_OPTIC_GLASS = bpy.data.materials["M_SB2_OpticGlass"]
    M_WITNESS_GLASS = bpy.data.materials["M_SB2_WitnessGlass"]
else:
    M_OLED, OLED_TEX_NODE = make_oled_material(OLED_PATHS["07"], "M_SB2_OLED_Display")
    M_OPTIC_GLASS   = make_optic_glass_mat()
    M_WITNESS_GLASS = make_witness_glass_mat()

# Refine Electric Ice-Blue Emissive Cyan (rich saturated neon cyan instead of white-clipped AgX highlight!)
if "SB2_EMISSIVE_CYAN" in bpy.data.materials:
    eb = bpy.data.materials["SB2_EMISSIVE_CYAN"].node_tree.nodes.get("Principled BSDF")
    if eb:
        eb.inputs["Base Color"].default_value = (0.14, 0.78, 1.00, 1.0)
        eb.inputs["Emission Color"].default_value = (0.12, 0.76, 1.00, 1.0)
        eb.inputs["Emission Strength"].default_value = 4.4


def assign_mat(objs, mat):
    for o in objs:
        o.data.materials.clear(); o.data.materials.append(mat)
        for p in o.data.polygons:
            p.material_index = 0


assign_mat(main_body_objs, M_MAIN)
assign_mat(grip_panel_objs, M_GRIP)
assign_mat(oled_objs, M_OLED)
for o in glass_objs:
    assign_mat([o], M_OPTIC_GLASS if "optic" in o.name.lower() else M_WITNESS_GLASS)

for o in bpy.data.objects:
    if o.type != "MESH":
        continue
    bone = o.get("sb2_bone", "WPN_root")
    o.vertex_groups.clear()
    vg = o.vertex_groups.new(name=bone)
    vg.add(list(range(len(o.data.vertices))), 1.0, "REPLACE")

BAKED_MASTER = PROD_DIR / "M1911_SB2_Baked4K_Master.blend"
bpy.ops.wm.save_as_mainfile(filepath=str(BAKED_MASTER))
print(f"V2_BAKED_MASTER_SAVED {BAKED_MASTER}", flush=True)


# ===========================================================================
# 5. EXPORT ALL 9 TRIANGULATED MIKKTSPACE SPLIT FBXs + 4 EXPLICIT LOD FBXs
# ===========================================================================
SPLIT_COLLECTIONS = [
    ("01_Frame_Fixed",             "M1911_SB2_01_Frame_Fixed.fbx"),
    ("02_FrontShroud_Fixed",       "M1911_SB2_02_FrontShroud_OptionB.fbx"),
    ("03_RearSlide_Recip",         "M1911_SB2_03_RearSlide_Recip.fbx"),
    ("04_HydraulicDamper_Split",   "M1911_SB2_04_HydraulicDampers_Split.fbx"),
    ("05_Barrel_And_Rail",         "M1911_SB2_05_Barrel_And_RecoilRail.fbx"),
    ("06_BuiltinOptic_Detachable", "M1911_SB2_06_BuiltinOptic_Detachable.fbx"),
    ("07_GripPanels_Overridable",  "M1911_SB2_07_GripPanels_Overridable.fbx"),
    ("08_Controls_Articulated",    "M1911_SB2_08_Controls_Articulated.fbx"),
    ("09_Magazine_WitnessWindow",  "M1911_SB2_09_Magazine_WitnessWindow.fbx"),
]


def export_triangulated_fbx(objs, out_path: Path, decimate_ratio: float = 1.0):
    dups, tris = [], 0
    for o in objs:
        d = o.copy(); d.data = o.data.copy(); d.name = o.name
        scene.collection.objects.link(d)
        if decimate_ratio < 1.0 and len(d.data.polygons) > 60:
            mod_d = d.modifiers.new("Dec", "DECIMATE")
            mod_d.decimate_type = "COLLAPSE"; mod_d.ratio = decimate_ratio; mod_d.use_collapse_triangulate = True
            bpy.ops.object.select_all(action="DESELECT"); d.select_set(True); bpy.context.view_layer.objects.active = d
            bpy.ops.object.modifier_apply(modifier=mod_d.name)
        mod_t = d.modifiers.new("Tri", "TRIANGULATE")
        mod_t.keep_custom_normals = True
        bpy.ops.object.select_all(action="DESELECT"); d.select_set(True); bpy.context.view_layer.objects.active = d
        bpy.ops.object.modifier_apply(modifier=mod_t.name)
        tris += len(d.data.polygons)
        dups.append(d)
    bpy.ops.object.select_all(action="DESELECT")
    for d in dups:
        d.select_set(True)
    bpy.context.view_layer.objects.active = dups[0]
    bpy.ops.export_scene.fbx(
        filepath=str(out_path), use_selection=True, use_mesh_modifiers=True,
        mesh_smooth_type="FACE", use_tspace=True, axis_forward="-Y", axis_up="Z",
        global_scale=1.0, apply_unit_scale=True, path_mode="STRIP",
    )
    for d in dups:
        me = d.data
        bpy.data.objects.remove(d, do_unlink=True); bpy.data.meshes.remove(me, do_unlink=True)
    return tris


export_manifest = {"version": "Model_R2_V2_HeroPolish", "split_fbxs": [], "lods": [], "textures": []}
for col_name, fbx_name in SPLIT_COLLECTIONS:
    col = bpy.data.collections.get(col_name)
    if not col:
        continue
    objs = [o for o in col.objects if o.type == "MESH"]
    out_p = FBX_SPLIT_DIR / fbx_name
    tris = export_triangulated_fbx(objs, out_p, decimate_ratio=1.0)
    export_manifest["split_fbxs"].append({
        "collection": col_name, "fbx": fbx_name, "objects": [o.name for o in objs],
        "bones": sorted(set(o.get("sb2_bone", "") for o in objs)), "tris": tris, "bytes": out_p.stat().st_size,
    })

all_weapon_objs = [o for o in bpy.data.objects if o.type == "MESH"]
for lod_idx, ratio in [(0, 0.56), (1, 0.28), (2, 0.14), (3, 0.06)]:
    lod_p = FBX_LOD_DIR / f"M1911_SB2_LOD{lod_idx}.fbx"
    lod_tris = export_triangulated_fbx(all_weapon_objs, lod_p, decimate_ratio=ratio)
    export_manifest["lods"].append({"lod": lod_idx, "ratio": ratio, "tris": lod_tris, "fbx": lod_p.name, "bytes": lod_p.stat().st_size})

for tp in sorted(TEX_DIR.glob("*.png")):
    export_manifest["textures"].append({"name": tp.name, "bytes": tp.stat().st_size})

(PROD_DIR / "model_r2_export_manifest.json").write_text(json.dumps(export_manifest, indent=2, ensure_ascii=False), encoding="utf-8")
print("V2_ALL_SPLIT_AND_LOD_EXPORTED", [(r["lod"], r["tris"]) for r in export_manifest["lods"]], flush=True)


# ===========================================================================
# 6. RENDER 10 STUDIO HERO, MACRO CRAFTSMANSHIP & COMPATIBILITY 4K PBR SHOTS!
# ===========================================================================
bg_n.inputs["Color"].default_value = (0.008, 0.011, 0.016, 1.0)
bg_n.inputs["Strength"].default_value = 0.26
scene.view_settings.view_transform = "AgX"
try:
    scene.view_settings.look = "AgX - Medium High Contrast"
except Exception:
    pass
scene.view_settings.exposure = -0.35
scene.cycles.samples = 48
scene.cycles.max_bounces = 6
scene.cycles.transparent_max_bounces = 8
scene.cycles.use_denoising = True


def add_area(name, loc, tgt, energy, size, col=(1, 1, 1)):
    ld = bpy.data.lights.new(name, type="AREA")
    ld.energy = energy; ld.size = size; ld.color = col
    lo = bpy.data.objects.new(name, ld)
    lo.location = loc
    lo.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(lo)


# Moody Dramatic Overhead Cinema Studio Lighting (matching Concept media_1798343547805_d16c8f40.jpg!)
# High overhead grazing key lights sculpt crisp CNC bevels while keeping forged carbon deep obsidian!
add_area("KeyTopL", ( 0.25, -0.26, 0.56), (0.0, -0.055, -0.015), 24.0, 0.28, (0.98, 0.99, 1.00))
add_area("KeyTopR", (-0.25, -0.26, 0.56), (0.0, -0.055, -0.015), 24.0, 0.28, (0.94, 0.97, 1.00))
add_area("RimBack", ( 0.00,  0.44, 0.36), (0.0, -0.055,  0.022), 34.0, 0.26, (0.86, 0.96, 1.00))
add_area("LowKick", ( 0.00, -0.18,-0.38), (0.0, -0.020, -0.055),  6.5, 0.34, (0.92, 0.96, 1.00))

cam_d = bpy.data.cameras.new("V2QACam")
cam_o = bpy.data.objects.new("V2QACam", cam_d)
scene.collection.objects.link(cam_o); scene.camera = cam_o


def snap(fname, loc, tgt, lens=54.0, rx=1440, ry=900):
    scene.render.resolution_x = rx; scene.render.resolution_y = ry
    cam_o.location = loc
    cam_o.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    cam_d.lens = lens
    scene.render.filepath = str(REV_DIR / fname)
    bpy.ops.render.render(write_still=True)


# 1-4: Hero Multi-View + 42 mm Open Lockback
snap("pbr_01_hero_left.png",      ( 0.50, -0.055, -0.018), (0.0, -0.055, -0.022), 54.0)
snap("pbr_02_hero_right.png",     (-0.50, -0.055, -0.018), (0.0, -0.055, -0.022), 54.0)
snap("pbr_03_hero_34_muzzle.png", ( 0.31, -0.330,  0.105), (0.0, -0.088, -0.008), 52.0)

OLED_TEX_NODE.image = bpy.data.images.load(str(OLED_PATHS["00"])); OLED_TEX_NODE.image.colorspace_settings.name = "sRGB"
slide_objs = [o for o in all_weapon_objs if o.get("sb2_bone") == "WPN_Slide"]
for o in slide_objs:
    o.location.y += 42.0 * MM
snap("pbr_04_open_42mm_lockback.png", (0.42, -0.042, 0.042), (0.0, -0.042, -0.006), 52.0)
for o in slide_objs:
    o.location.y -= 42.0 * MM
OLED_TEX_NODE.image = bpy.data.images.load(str(OLED_PATHS["07"])); OLED_TEX_NODE.image.colorspace_settings.name = "sRGB"

# 5-7: Dedicated High-Magnification Macro Craftsmanship Shots (skip unchanged m1/m2/05/07 in --grip-only!)
if not GRIP_ONLY:
    snap("pbr_m1_shroud_damper.png",    (0.21, -0.108,  0.032), (0.0, -0.102,  0.022), 70.0)
    snap("pbr_m2_slide_oled_optic.png", (0.21,  0.020,  0.050), (0.0,  0.024,  0.034), 70.0)
# Slightly angled raking macro on grip so BOTH the slimmed 13.68 mm thickness AND 3D traction channels + 2K diamond knurling POP!
snap("pbr_m3_grip_witness_basepad.png", (0.26, -0.068, -0.052), (0.0,  0.028, -0.066), 62.0)

if not GRIP_ONLY:
    snap("pbr_05_1p_ads_sight.png", (0.00, 0.235, 0.055), (0.0, -0.155, 0.049), 70.0, rx=1200, ry=1350)

# 9: Live Compatibility — Option B VEX-30M Suppressor + GripSurface Override & RD01 & M7-3B!
m_dlc = bpy.data.materials.new("_DarkDLCAttach"); m_dlc.use_nodes = True
b_d = m_dlc.node_tree.nodes.get("Principled BSDF")
b_d.inputs["Base Color"].default_value = (0.022, 0.025, 0.032, 1.0); b_d.inputs["Metallic"].default_value = 0.88; b_d.inputs["Roughness"].default_value = 0.30

bpy.ops.import_scene.fbx(filepath=str(VEX_FBX), use_custom_normals=True)
vex_objs = [o for o in bpy.data.objects if o.type == "MESH" and o not in all_weapon_objs]
for vo in vex_objs:
    vo.rotation_euler = (0.0, 0.0, math.pi)
    vo.location = (0.0, (-182.2 - 12.4) * MM, 29.0 * MM)
    vo.data.materials.clear(); vo.data.materials.append(m_dlc)
snap("pbr_06_optionB_suppressor.png", (0.48, -0.32, 0.105), (0.0, -0.145, 0.002), 46.0)
for vo in vex_objs:
    bpy.data.objects.remove(vo, do_unlink=True)

if not GRIP_ONLY:
    m_gs = bpy.data.materials.new("_GripRubberSurf"); m_gs.use_nodes = True
    b_g = m_gs.node_tree.nodes.get("Principled BSDF")
    b_g.inputs["Base Color"].default_value = (0.010, 0.011, 0.014, 1.0); b_g.inputs["Metallic"].default_value = 0.04; b_g.inputs["Roughness"].default_value = 0.74
    if "Specular IOR Level" in b_g.inputs:
        b_g.inputs["Specular IOR Level"].default_value = 0.22

    optic_det = [o for o in all_weapon_objs if o.get("sb2_detachable", False)]
    for o in grip_panel_objs + optic_det:
        o.hide_render = True
    temp = []
    with bpy.data.libraries.load(str(GRIP_BLEND), link=False) as (df, dt):
        if "M1911_GripSurface_LowPoly" in df.objects:
            dt.objects = ["M1911_GripSurface_LowPoly"]
    for o in dt.objects:
        if o is not None:
            scene.collection.objects.link(o); o.scale = (0.001, 0.001, 0.001)
            o.data.materials.clear(); o.data.materials.append(m_gs)
            for p in o.data.polygons:
                p.material_index = 0
            temp.append(o)

    bpy.ops.import_scene.fbx(filepath=str(M73B_FBX), use_custom_normals=True)
    for o in [x for x in bpy.data.objects if x.type == "MESH" and x not in all_weapon_objs and x not in temp]:
        o.rotation_euler = (0.0, 0.0, math.pi); o.location = (0.0, (-182.2 - 6.4) * MM, 29.0 * MM)
        o.data.materials.clear(); o.data.materials.append(m_dlc)
        for p in o.data.polygons:
            p.material_index = 0
        temp.append(o)

    bpy.ops.import_scene.fbx(filepath=str(RD01_FBX), use_custom_normals=True)
    for o in [x for x in bpy.data.objects if x.type == "MESH" and x not in all_weapon_objs and x not in temp]:
        o.rotation_euler = (0.0, 0.0, -math.pi * 0.5); o.location = (0.0, 19.0 * MM, 47.9 * MM)
        o.data.materials.clear(); o.data.materials.append(m_dlc)
        for p in o.data.polygons:
            p.material_index = 0
        temp.append(o)

    snap("pbr_07_compat_grip_optic_brake.png", (0.48, -0.18, 0.068), (0.0, -0.068, -0.015), 48.0)
    for o in temp:
        bpy.data.objects.remove(o, do_unlink=True)
    for o in grip_panel_objs + optic_det:
        o.hide_render = False

# 10: Full 9-Module Exploded Split Shot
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
print("STEP2_V2_HERO_POLISH_ALL10_DONE", flush=True)
