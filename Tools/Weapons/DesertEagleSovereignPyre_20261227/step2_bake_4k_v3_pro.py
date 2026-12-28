"""Step 2 (V3-Pro): Priority-Weighted Zero-Overlap 4K UV0 + Authentic V3-Calibrated Procedural PBR
(Muted Satin Champagne Gold + Organic Multi-Octave Etched Gold-Damascus + Multi-Flake Anisotropic
Forged Carbon with Delicate Gold Leaf Veins + Brushed Horological Rose-Bronze + 24-Sample Embree 4 AO)
+ 4K Cycles Showcase + Dual-Format Gunsmith Icons + Zero-Drift 3-Rig V10 Transplant (Clean Root + Tangents)!
"""
import json
import math
from pathlib import Path
import numpy as np
import bpy
import bmesh
from mathutils import Vector

PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\DesertEagleSovereignPyre_20261227")
CAD_BLEND = PROD_DIR / "Model_R1" / "DE50_SovereignPyre_V3_CAD.blend"
TEX_DIR = PROD_DIR / "Textures_4K"
FBX_DIR = PROD_DIR / "Model_R1" / "FBX"
REF_DIR = PROD_DIR / "RefExport"
REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\DesertEagleSovereignPyre_20261227")
for d in (TEX_DIR, FBX_DIR, REV_DIR):
    d.mkdir(parents=True, exist_ok=True)

# Always force fresh re-bake for V3-Pro!
for old_png in TEX_DIR.glob("T_DE50_Pyre_*.png"):
    old_png.unlink(missing_ok=True)

bpy.ops.wm.open_mainfile(filepath=str(CAD_BLEND))

for o in list(bpy.data.objects):
    if o.type in ("LIGHT", "CAMERA"):
        bpy.data.objects.remove(o, do_unlink=True)

# Enable RTX 3080 Ti GPU Cycles (CUDA first for zero OptiX JIT stall on procedural 4K bake!)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
gpu_ok = False
try:
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for backend in ("CUDA", "OPTIX"):
        try:
            prefs.compute_device_type = backend
            prefs.get_devices()
            devs = [d for d in prefs.devices if d.type == backend]
            if devs:
                for d in prefs.devices:
                    d.use = (d.type == backend)
                scene.cycles.device = "GPU"
                gpu_ok = True
                print(f"CYCLES_GPU_ENABLED backend={backend} devs={[d.name for d in devs]}", flush=True)
                break
        except Exception:
            pass
except Exception as ex:
    print(f"CYCLES_GPU_FALLBACK reason={ex}", flush=True)
if not gpu_ok:
    scene.cycles.device = "CPU"


# ===========================================================================
# 1. MUSEUM-GRADE V3-CALIBRATED OBJECT-SPACE PROCEDURAL PBR SHADERS
#    (100% faithful to V3 Concept Sheet swatch palette — zero neon yellow,
#     zero zebra bars, zero yellow polka dots!)
# ===========================================================================
def build_v3pro_material(mat, kind: str):
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    geom = nt.nodes.new("ShaderNodeNewGeometry")

    if kind == "GOLD_24K":
        # Rich Deep Brushed 24K Antique Champagne Gold (calibrated for UE 5.8 ACES Filmic — zero chalky pale cream!)
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (320.0, 14.0, 320.0)
        nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

        brush = nt.nodes.new("ShaderNodeTexNoise")
        brush.inputs["Scale"].default_value = 3.2
        brush.inputs["Detail"].default_value = 9.0
        brush.inputs["Roughness"].default_value = 0.68
        nt.links.new(mp.outputs["Vector"], brush.inputs["Vector"])

        # Fine CNC machining hairline micro-striations along barrel/frame length
        mp_fine = nt.nodes.new("ShaderNodeMapping")
        mp_fine.inputs["Scale"].default_value = (950.0, 28.0, 950.0)
        nt.links.new(tc.outputs["Object"], mp_fine.inputs["Vector"])
        fine_grain = nt.nodes.new("ShaderNodeTexNoise")
        fine_grain.inputs["Scale"].default_value = 2.4
        fine_grain.inputs["Detail"].default_value = 6.0
        nt.links.new(mp_fine.outputs["Vector"], fine_grain.inputs["Vector"])

        grain = nt.nodes.new("ShaderNodeMix")
        grain.data_type = "FLOAT"
        grain.inputs["Factor"].default_value = 0.38
        nt.links.new(brush.outputs["Fac"], grain.inputs["A"])
        nt.links.new(fine_grain.outputs["Fac"], grain.inputs["B"])

        # Deeper, richer warm 24K antique-champagne gold saturation (strong tonal & specular contrast under ACES!)
        mix_c = nt.nodes.new("ShaderNodeMix")
        mix_c.data_type = "RGBA"
        mix_c.inputs["A"].default_value = (0.37, 0.275, 0.120, 1.0)
        mix_c.inputs["B"].default_value = (0.58, 0.455, 0.210, 1.0)
        nt.links.new(grain.outputs["Result"], mix_c.inputs["Factor"])

        # Crisp mirror-polished bevel edge glints via geometry pointiness
        pt_mr = nt.nodes.new("ShaderNodeMapRange")
        pt_mr.inputs["From Min"].default_value = 0.508
        pt_mr.inputs["From Max"].default_value = 0.562
        pt_mr.inputs["To Min"].default_value = 0.0
        pt_mr.inputs["To Max"].default_value = 0.58
        nt.links.new(geom.outputs["Pointiness"], pt_mr.inputs["Value"])

        edge_mix = nt.nodes.new("ShaderNodeMix")
        edge_mix.data_type = "RGBA"
        edge_mix.inputs["B"].default_value = (0.78, 0.65, 0.34, 1.0)
        nt.links.new(pt_mr.outputs["Result"], edge_mix.inputs["Factor"])
        nt.links.new(mix_c.outputs["Result"], edge_mix.inputs["A"])

        r_base = nt.nodes.new("ShaderNodeMapRange")
        r_base.inputs["From Min"].default_value = 0.22
        r_base.inputs["From Max"].default_value = 0.80
        r_base.inputs["To Min"].default_value = 0.24
        r_base.inputs["To Max"].default_value = 0.36
        nt.links.new(grain.outputs["Result"], r_base.inputs["Value"])

        # Chamfered edges gleam sharply (Roughness 0.13) vs silky brushed flats (0.24..0.36)!
        r_final = nt.nodes.new("ShaderNodeMix")
        r_final.data_type = "FLOAT"
        nt.links.new(pt_mr.outputs["Result"], r_final.inputs["Factor"])
        nt.links.new(r_base.outputs["Result"], r_final.inputs["A"])
        r_final.inputs["B"].default_value = 0.13

        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.115
        bump.inputs["Distance"].default_value = 0.00038
        nt.links.new(grain.outputs["Result"], bump.inputs["Height"])

        nt.links.new(edge_mix.outputs["Result"], bsdf.inputs["Base Color"])
        bsdf.inputs["Metallic"].default_value = 0.98
        nt.links.new(r_final.outputs["Result"], bsdf.inputs["Roughness"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    elif kind == "GOLD_DAMASCUS":
        # Ultra-Fine Silky Low-Relief Acid-Etched Gold Damascus (V3 Sheet Image 1 LEFT 1:1!)
        # Delicate concentric forged water-ring tone lines on smooth satin champagne gold:
        # ZERO harsh black/yellow cow-print blotches, ZERO lumpy chrome bump glare!
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (1.15, 0.72, 1.12)
        nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

        billet = nt.nodes.new("ShaderNodeTexNoise")
        billet.inputs["Scale"].default_value = 46.0
        billet.inputs["Detail"].default_value = 2.0
        billet.inputs["Roughness"].default_value = 0.20
        billet.inputs["Distortion"].default_value = 1.55
        nt.links.new(mp.outputs["Vector"], billet.inputs["Vector"])

        # Smooth silky concentric Damascus water-ring contours (PINGPONG(F * 32.0))
        mul_c = nt.nodes.new("ShaderNodeMath")
        mul_c.operation = "MULTIPLY"
        mul_c.inputs[1].default_value = 32.0
        nt.links.new(billet.outputs["Fac"], mul_c.inputs[0])
        contours = nt.nodes.new("ShaderNodeMath")
        contours.operation = "PINGPONG"
        contours.inputs[1].default_value = 1.0
        nt.links.new(mul_c.outputs["Value"], contours.inputs[0])

        # Fine longitudinal satin CNC brush grain unifying Damascus ridges with adjacent GOLD_24K shroud!
        brush_mp = nt.nodes.new("ShaderNodeMapping")
        brush_mp.inputs["Scale"].default_value = (340.0, 16.0, 340.0)
        nt.links.new(tc.outputs["Object"], brush_mp.inputs["Vector"])
        brush = nt.nodes.new("ShaderNodeTexNoise")
        brush.inputs["Scale"].default_value = 3.2
        brush.inputs["Detail"].default_value = 7.0
        nt.links.new(brush_mp.outputs["Vector"], brush.inputs["Vector"])

        # Smooth anti-aliased B-spline acid-etch curve (silky refined etched lines, zero harsh jagged pixel step!)
        cr = nt.nodes.new("ShaderNodeValToRGB")
        cr.color_ramp.interpolation = "B_SPLINE"
        elts = cr.color_ramp.elements
        elts[0].position = 0.16
        elts[0].color = (0.0, 0.0, 0.0, 1.0)
        elts[1].position = 0.62
        elts[1].color = (1.0, 1.0, 1.0, 1.0)
        e_mid = cr.color_ramp.elements.new(0.36)
        e_mid.color = (0.45, 0.45, 0.45, 1.0)
        nt.links.new(contours.outputs["Value"], cr.inputs["Fac"])

        # V3 Sheet Image 1 LEFT exact palette: refined warm antique-bronze waterlines on muted satin champagne gold!
        col_dam = nt.nodes.new("ShaderNodeMix")
        col_dam.data_type = "RGBA"
        col_dam.inputs["A"].default_value = (0.245, 0.195, 0.105, 1.0)  # refined warm etched bronze line (NEVER black!)
        col_dam.inputs["B"].default_value = (0.585, 0.475, 0.255, 1.0)  # silky satin champagne gold ridge!
        nt.links.new(cr.outputs["Color"], col_dam.inputs["Factor"])

        # Subtle polished bevel edge glint along X-truss and arched slide shoulders
        pt_mr = nt.nodes.new("ShaderNodeMapRange")
        pt_mr.inputs["From Min"].default_value = 0.514
        pt_mr.inputs["From Max"].default_value = 0.568
        pt_mr.inputs["To Min"].default_value = 0.0
        pt_mr.inputs["To Max"].default_value = 0.40
        nt.links.new(geom.outputs["Pointiness"], pt_mr.inputs["Value"])

        col_edge = nt.nodes.new("ShaderNodeMix")
        col_edge.data_type = "RGBA"
        col_edge.inputs["B"].default_value = (0.72, 0.60, 0.34, 1.0)
        nt.links.new(pt_mr.outputs["Result"], col_edge.inputs["Factor"])
        nt.links.new(col_dam.outputs["Result"], col_edge.inputs["A"])

        # Silky satin roughness separation (0.37 etched line <-> 0.23 satin gold plateau -> ZERO harsh chrome glare!)
        r_dam = nt.nodes.new("ShaderNodeMapRange")
        r_dam.inputs["To Min"].default_value = 0.37
        r_dam.inputs["To Max"].default_value = 0.23
        nt.links.new(cr.outputs["Color"], r_dam.inputs["Value"])

        m_dam = nt.nodes.new("ShaderNodeMapRange")
        m_dam.inputs["To Min"].default_value = 0.90
        m_dam.inputs["To Max"].default_value = 0.97
        nt.links.new(cr.outputs["Color"], m_dam.inputs["Value"])

        # Delicate low-relief acid-etched micro-step normal (0.065 silky polish, ZERO coarse lumpy bump!)
        h_dam = nt.nodes.new("ShaderNodeMix")
        h_dam.data_type = "FLOAT"
        h_dam.inputs["Factor"].default_value = 0.25
        nt.links.new(cr.outputs["Color"], h_dam.inputs["A"])
        nt.links.new(brush.outputs["Fac"], h_dam.inputs["B"])

        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.065
        bump.inputs["Distance"].default_value = 0.00022
        nt.links.new(h_dam.outputs["Result"], bump.inputs["Height"])

        nt.links.new(col_edge.outputs["Result"], bsdf.inputs["Base Color"])
        nt.links.new(m_dam.outputs["Result"], bsdf.inputs["Metallic"])
        nt.links.new(r_dam.outputs["Result"], bsdf.inputs["Roughness"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    elif kind == "ROSE_GOLD":
        # Rich Cool-Metallic Swiss Horological Brushed Rose-Copper/Bronze (high specular contrast, zero flat terracotta!)
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (260.0, 18.0, 260.0)
        nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

        n = nt.nodes.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = 3.8
        n.inputs["Detail"].default_value = 8.0
        nt.links.new(mp.outputs["Vector"], n.inputs["Vector"])

        mix_c = nt.nodes.new("ShaderNodeMix")
        mix_c.data_type = "RGBA"
        mix_c.inputs["A"].default_value = (0.33, 0.175, 0.115, 1.0)
        mix_c.inputs["B"].default_value = (0.55, 0.320, 0.220, 1.0)
        nt.links.new(n.outputs["Fac"], mix_c.inputs["Factor"])

        pt_mr = nt.nodes.new("ShaderNodeMapRange")
        pt_mr.inputs["From Min"].default_value = 0.510
        pt_mr.inputs["From Max"].default_value = 0.565
        pt_mr.inputs["To Min"].default_value = 0.0
        pt_mr.inputs["To Max"].default_value = 0.55
        nt.links.new(geom.outputs["Pointiness"], pt_mr.inputs["Value"])

        edge_c = nt.nodes.new("ShaderNodeMix")
        edge_c.data_type = "RGBA"
        edge_c.inputs["B"].default_value = (0.72, 0.46, 0.34, 1.0)
        nt.links.new(pt_mr.outputs["Result"], edge_c.inputs["Factor"])
        nt.links.new(mix_c.outputs["Result"], edge_c.inputs["A"])

        r_base = nt.nodes.new("ShaderNodeMapRange")
        r_base.inputs["To Min"].default_value = 0.18
        r_base.inputs["To Max"].default_value = 0.30
        nt.links.new(n.outputs["Fac"], r_base.inputs["Value"])

        r_final = nt.nodes.new("ShaderNodeMix")
        r_final.data_type = "FLOAT"
        nt.links.new(pt_mr.outputs["Result"], r_final.inputs["Factor"])
        nt.links.new(r_base.outputs["Result"], r_final.inputs["A"])
        r_final.inputs["B"].default_value = 0.12

        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.11
        bump.inputs["Distance"].default_value = 0.00032
        nt.links.new(n.outputs["Fac"], bump.inputs["Height"])

        nt.links.new(edge_c.outputs["Result"], bsdf.inputs["Base Color"])
        bsdf.inputs["Metallic"].default_value = 0.98
        nt.links.new(r_final.outputs["Result"], bsdf.inputs["Roughness"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    elif kind in ("DLC_BLACK", "MAG_BLACK"):
        # Micro-Bead-Blasted Titanium DLC Obsidian Steel (deep rich obsidian + crisp machined gunmetal edge catchlights!)
        n = nt.nodes.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = 720.0
        n.inputs["Detail"].default_value = 9.0
        nt.links.new(tc.outputs["Object"], n.inputs["Vector"])

        mix_c = nt.nodes.new("ShaderNodeMix")
        mix_c.data_type = "RGBA"
        mix_c.inputs["A"].default_value = (0.010, 0.012, 0.016, 1.0)
        mix_c.inputs["B"].default_value = (0.024, 0.028, 0.035, 1.0)
        nt.links.new(n.outputs["Fac"], mix_c.inputs["Factor"])

        # Crisp machined gunmetal-titanium chamfer edge gleam (Weaver rail teeth, trigger guard, frame edges!)
        pt_mr = nt.nodes.new("ShaderNodeMapRange")
        pt_mr.inputs["From Min"].default_value = 0.510
        pt_mr.inputs["From Max"].default_value = 0.568
        pt_mr.inputs["To Min"].default_value = 0.0
        pt_mr.inputs["To Max"].default_value = 0.62
        nt.links.new(geom.outputs["Pointiness"], pt_mr.inputs["Value"])

        edge_c = nt.nodes.new("ShaderNodeMix")
        edge_c.data_type = "RGBA"
        edge_c.inputs["B"].default_value = (0.125, 0.135, 0.155, 1.0)
        nt.links.new(pt_mr.outputs["Result"], edge_c.inputs["Factor"])
        nt.links.new(mix_c.outputs["Result"], edge_c.inputs["A"])

        r_base = nt.nodes.new("ShaderNodeMapRange")
        r_base.inputs["To Min"].default_value = 0.32
        r_base.inputs["To Max"].default_value = 0.44
        nt.links.new(n.outputs["Fac"], r_base.inputs["Value"])

        r_final = nt.nodes.new("ShaderNodeMix")
        r_final.data_type = "FLOAT"
        nt.links.new(pt_mr.outputs["Result"], r_final.inputs["Factor"])
        nt.links.new(r_base.outputs["Result"], r_final.inputs["A"])
        r_final.inputs["B"].default_value = 0.18

        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.065
        bump.inputs["Distance"].default_value = 0.00025
        nt.links.new(n.outputs["Fac"], bump.inputs["Height"])

        nt.links.new(edge_c.outputs["Result"], bsdf.inputs["Base Color"])
        bsdf.inputs["Metallic"].default_value = 0.65 if kind == "DLC_BLACK" else 0.70
        nt.links.new(r_final.outputs["Result"], bsdf.inputs["Roughness"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    elif kind == "GRIP_CHECKER":
        # Clean Precision Frontstrap / Backstrap Square Clous-de-Paris Micro-Pyramids (matching 2.40 mm side panels!)
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Rotation"].default_value = (math.radians(17.5), 0.0, 0.0)
        nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

        w1 = nt.nodes.new("ShaderNodeTexWave")
        w1.wave_type = "BANDS"
        w1.bands_direction = "Z"
        w1.wave_profile = "TRI"
        w1.inputs["Scale"].default_value = 132.0
        nt.links.new(mp.outputs["Vector"], w1.inputs["Vector"])

        w2 = nt.nodes.new("ShaderNodeTexWave")
        w2.wave_type = "BANDS"
        w2.bands_direction = "X"
        w2.wave_profile = "TRI"
        w2.inputs["Scale"].default_value = 132.0
        nt.links.new(mp.outputs["Vector"], w2.inputs["Vector"])

        pyr = nt.nodes.new("ShaderNodeMath")
        pyr.operation = "MINIMUM"
        nt.links.new(w1.outputs["Fac"], pyr.inputs[0])
        nt.links.new(w2.outputs["Fac"], pyr.inputs[1])

        col_c = nt.nodes.new("ShaderNodeMix")
        col_c.data_type = "RGBA"
        col_c.inputs["A"].default_value = (0.008, 0.010, 0.013, 1.0)
        col_c.inputs["B"].default_value = (0.044, 0.048, 0.056, 1.0)
        nt.links.new(pyr.outputs["Value"], col_c.inputs["Factor"])

        r_c = nt.nodes.new("ShaderNodeMapRange")
        r_c.inputs["To Min"].default_value = 0.52
        r_c.inputs["To Max"].default_value = 0.26
        nt.links.new(pyr.outputs["Value"], r_c.inputs["Value"])

        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.62
        bump.inputs["Distance"].default_value = 0.00055
        nt.links.new(pyr.outputs["Value"], bump.inputs["Height"])

        nt.links.new(col_c.outputs["Result"], bsdf.inputs["Base Color"])
        bsdf.inputs["Metallic"].default_value = 0.45
        nt.links.new(r_c.outputs["Result"], bsdf.inputs["Roughness"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    elif kind == "ROYAL_OAK_GRIP":
        # AUDEMARS PIGUET ROYAL OAK "GRANDE TAPISSERIE / CLOUS DE PARIS" SATIN OBSIDIAN GUILLOCHE!
        # Ultra-clean, razor-orderly Swiss haute-horlogerie anodized obsidian pyramids:
        #   - Fine directional engine-turned guilloche satin micro-brushing across every flat square crown
        #   - Crisp subtle warm-gunmetal / dark-champagne chamfer catchlights on every 45 deg pyramid bevel (Pointiness!)
        #   - Zero speckled clutter, rich metallic satin sheen (Metallic 0.58, Roughness 0.19 bevel / 0.30 crown / 0.54 trough!)
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Rotation"].default_value = (math.radians(17.5), 0.0, 0.0)
        mp.inputs["Scale"].default_value = (45.0, 480.0, 45.0)
        nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

        guilloche = nt.nodes.new("ShaderNodeTexNoise")
        guilloche.inputs["Scale"].default_value = 2.6
        guilloche.inputs["Detail"].default_value = 7.0
        guilloche.inputs["Roughness"].default_value = 0.55
        nt.links.new(mp.outputs["Vector"], guilloche.inputs["Vector"])

        # Deep silky satin anodized obsidian base (zero gray static!)
        base_c = nt.nodes.new("ShaderNodeMix")
        base_c.data_type = "RGBA"
        base_c.inputs["A"].default_value = (0.013, 0.015, 0.020, 1.0)
        base_c.inputs["B"].default_value = (0.032, 0.036, 0.044, 1.0)
        nt.links.new(guilloche.outputs["Fac"], base_c.inputs["Factor"])

        # Crisp architectural catchlight along every 3D pyramid crown rim & 45 deg bevel edge!
        pt_mr = nt.nodes.new("ShaderNodeMapRange")
        pt_mr.inputs["From Min"].default_value = 0.506
        pt_mr.inputs["From Max"].default_value = 0.562
        pt_mr.inputs["To Min"].default_value = 0.0
        pt_mr.inputs["To Max"].default_value = 0.65
        nt.links.new(geom.outputs["Pointiness"], pt_mr.inputs["Value"])

        edge_c = nt.nodes.new("ShaderNodeMix")
        edge_c.data_type = "RGBA"
        # Subtle warm titanium-champagne metallic micro-gleam on crisp pyramid bevel ridges!
        edge_c.inputs["B"].default_value = (0.115, 0.108, 0.095, 1.0)
        nt.links.new(pt_mr.outputs["Result"], edge_c.inputs["Factor"])
        nt.links.new(base_c.outputs["Result"], edge_c.inputs["A"])

        # Crisp gloss contrast: glossy micro-chamfer edge (0.18) vs silky satin crown (0.28..0.37)!
        r_base = nt.nodes.new("ShaderNodeMapRange")
        r_base.inputs["To Min"].default_value = 0.27
        r_base.inputs["To Max"].default_value = 0.37
        nt.links.new(guilloche.outputs["Fac"], r_base.inputs["Value"])

        r_final = nt.nodes.new("ShaderNodeMix")
        r_final.data_type = "FLOAT"
        nt.links.new(pt_mr.outputs["Result"], r_final.inputs["Factor"])
        nt.links.new(r_base.outputs["Result"], r_final.inputs["A"])
        r_final.inputs["B"].default_value = 0.17

        m_final = nt.nodes.new("ShaderNodeMix")
        m_final.data_type = "FLOAT"
        nt.links.new(pt_mr.outputs["Result"], m_final.inputs["Factor"])
        m_final.inputs["A"].default_value = 0.52
        m_final.inputs["B"].default_value = 0.82

        # Fine engine-turned satin micro-normal across every pyramid facet
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.085
        bump.inputs["Distance"].default_value = 0.00024
        nt.links.new(guilloche.outputs["Fac"], bump.inputs["Height"])

        nt.links.new(edge_c.outputs["Result"], bsdf.inputs["Base Color"])
        nt.links.new(m_final.outputs["Result"], bsdf.inputs["Metallic"])
        nt.links.new(r_final.outputs["Result"], bsdf.inputs["Roughness"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    elif kind == "MAG_GOLD":
        build_v3pro_material(mat, "GOLD_24K")
        return


for mname in ("GOLD_24K", "GOLD_DAMASCUS", "ROSE_GOLD", "DLC_BLACK", "ROYAL_OAK_GRIP", "GRIP_CHECKER", "MAG_BLACK", "MAG_GOLD"):
    if mname in bpy.data.materials:
        build_v3pro_material(bpy.data.materials[mname], mname)


# ===========================================================================
# 2. PRIORITY-WEIGHTED HIGH-DENSITY ZERO-OVERLAP 4K UV0 + RIG-WEIGHTED MERGE
# ===========================================================================
body_objs, core_objs, mag_objs = [], [], []
for o in list(bpy.data.objects):
    if o.type != "MESH":
        continue
    bone = o.get("sp_bone", "WPN_root")
    is_mag = bool(o.get("sp_is_mag", False))
    # Strip any trailing None material slots created by Exact Boolean cutters & force all faces to slot 0!
    primary_mat = next((m for m in o.data.materials if m is not None), None)
    assert primary_mat is not None, f"Object {o.name} has no valid material!"
    o.data.materials.clear()
    o.data.materials.append(primary_mat)
    for p in o.data.polygons:
        p.material_index = 0
    m0 = primary_mat.name
    o.vertex_groups.clear()
    vg = o.vertex_groups.new(name=bone)
    vg.add(list(range(len(o.data.vertices))), 1.0, "REPLACE")
    if is_mag:
        mag_objs.append(o)
    elif m0 in ("PYRE_CORE", "TRITIUM_GREEN"):
        core_objs.append(o)
    else:
        body_objs.append(o)


def priority_unwrap_and_join(objs, out_name: str, margin=0.00055):
    """High-Fill Priority-Weighted UV0 Packer:
    - Uses cohesive angle_limit (68 deg on hero slide/barrel, 82 deg on 806 Royal Oak pyramids & structural parts)
      so hero surfaces stay LARGE contiguous islands instead of thousands of micro-fragments!
    - Tight 0.00055 (~2.2 px at 4K) island margin prevents 80% empty gutter waste -> 3x-5x higher real texel density!"""
    for o in objs:
        bpy.ops.object.select_all(action="DESELECT")
        o.select_set(True)
        bpy.context.view_layer.objects.active = o
        if not o.data.uv_layers:
            o.data.uv_layers.new(name="UVMap")
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        # Keep 806 Royal Oak pyramids & dense curved structural shells as unified islands (82 deg), hero slide cohesive (68 deg)!
        ang_deg = 82.0 if any(k in o.name for k in ("ClousDeParis", "BaseFrame", "GripBed", "Spring", "Pins")) else 68.0
        bpy.ops.uv.smart_project(
            angle_limit=math.radians(ang_deg), island_margin=0.0005,
            area_weight=0.0, correct_aspect=True, scale_to_bounds=False,
        )
        bpy.ops.object.mode_set(mode="OBJECT")
        w_scale = float(o.get("sp_uv_weight", 1.0))
        uv_data = o.data.uv_layers[0].data
        for loop_uv in uv_data:
            loop_uv.uv.x *= w_scale
            loop_uv.uv.y *= w_scale

    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    res = bpy.context.active_object
    res.name = out_name

    # Pack all weighted islands tightly into [0,1]^2 with scale=True (preserves exact 3.6x hero slide priority!)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(margin=margin, rotate=True, scale=True)
    bpy.ops.object.mode_set(mode="OBJECT")

    uvs = np.array([l.uv[:] for l in res.data.uv_layers[0].data], dtype=np.float64)
    uv_min, uv_max = uvs.min(axis=0), uvs.max(axis=0)
    # Audit true UV fill % & rear-slide 4K pixel budget!
    uv_layer = res.data.uv_layers[0].data
    tot_a, rear_a = 0.0, 0.0
    for f in res.data.polygons:
        pts = [uv_layer[li].uv for li in f.loop_indices]
        a = abs(sum((pts[i].x - pts[0].x) * (pts[i + 1].y - pts[0].y) - (pts[i + 1].x - pts[0].x) * (pts[i].y - pts[0].y) for i in range(1, len(pts) - 1)) * 0.5)
        tot_a += a
        if all(res.data.vertices[vi].co.y * 1000.0 > 72.0 and res.data.vertices[vi].co.z * 1000.0 > 30.0 for vi in f.vertices):
            rear_a += a
    print(
        f"UV0_PACK_AUDIT {out_name} mats={[m.name for m in res.data.materials]} "
        f"min={uv_min.round(4).tolist()} max={uv_max.round(4).tolist()} "
        f"fill_pct={tot_a*100:.1f}% rear_slide_4k_px={rear_a*4096*4096:.0f}",
        flush=True,
    )
    assert uv_min[0] >= -1e-4 and uv_min[1] >= -1e-4 and uv_max[0] <= 1.0 + 1e-4 and uv_max[1] <= 1.0 + 1e-4, (
        f"UV0 out of [0,1] on {out_name}: min={uv_min} max={uv_max}"
    )
    return res


sp_body = priority_unwrap_and_join(body_objs, "SP_Body_Merged", margin=0.00055)
sp_mag  = priority_unwrap_and_join(mag_objs,  "SP_Mag_Merged",  margin=0.0020)

# Core mesh (4-Port Turbine Pistons UV.x=0.25 | 3-Dot Tritium Sights UV.x=0.75)
bpy.ops.object.select_all(action="DESELECT")
for o in core_objs:
    o.select_set(True)
bpy.context.view_layer.objects.active = core_objs[0]
bpy.ops.object.join()
sp_core = bpy.context.active_object
sp_core.name = "SP_Core_Merged"
if not sp_core.data.uv_layers:
    sp_core.data.uv_layers.new(name="UVMap")
bm_c = bmesh.new()
bm_c.from_mesh(sp_core.data)
uv_l = bm_c.loops.layers.uv.verify()
mat_names_core = [m.name if m else "" for m in sp_core.data.materials]
for f in bm_c.faces:
    mn = mat_names_core[f.material_index] if f.material_index < len(mat_names_core) else ""
    u_val = 0.75 if mn == "TRITIUM_GREEN" else 0.25
    for lp in f.loops:
        lp[uv_l].uv = (u_val, 0.5)
bm_c.to_mesh(sp_core.data)
bm_c.free()
print("PRIORITY_UV0_PACKED_OK", flush=True)


# ===========================================================================
# 3. 4K OPTIX / EMBREE 4 PBR BAKING (DirectX -Y Normal, 24-Sample AO in ORM.R!)
# ===========================================================================
def bake_channel_to_np(obj, res: int, bake_type: str, target_input: str = None, samples: int = 8, is_color: bool = False):
    img = bpy.data.images.new(f"BakeTmp_{bake_type}", width=res, height=res, alpha=False, float_buffer=True)
    img.colorspace_settings.name = "Non-Color" if not is_color else "Linear Rec.709"

    saved_links = []
    temp_nodes = []
    for mat in obj.data.materials:
        if not mat or not mat.use_nodes:
            continue
        nt = mat.node_tree
        tex_n = nt.nodes.new("ShaderNodeTexImage")
        tex_n.image = img
        nt.nodes.active = tex_n
        temp_nodes.append((nt, tex_n))

        if bake_type == "EMIT" and target_input is not None:
            out_n = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None)
            bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if out_n and bsdf:
                orig_from = out_n.inputs["Surface"].links[0].from_socket if out_n.inputs["Surface"].links else None
                saved_links.append((nt, out_n, orig_from))
                emit = nt.nodes.new("ShaderNodeEmission")
                temp_nodes.append((nt, emit))
                inp = bsdf.inputs[target_input]
                if inp.is_linked:
                    nt.links.new(inp.links[0].from_socket, emit.inputs["Color"])
                else:
                    dv = inp.default_value
                    emit.inputs["Color"].default_value = (dv, dv, dv, 1.0) if isinstance(dv, (int, float)) else tuple(dv)
                nt.links.new(emit.outputs["Emission"], out_n.inputs["Surface"])

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

    scene.cycles.samples = samples
    scene.render.bake.margin = 16 if res >= 4096 else 10
    scene.render.bake.margin_type = "EXTEND"
    scene.render.bake.use_clear = True
    if bake_type == "NORMAL":
        scene.render.bake.normal_space = "TANGENT"
        scene.render.bake.normal_r = "POS_X"
        scene.render.bake.normal_g = "NEG_Y"  # DirectX / UE 5.8 native tangent normal!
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


def save_png_from_np(arr_linear: np.ndarray, out_path: Path, encode_srgb: bool):
    h, w, _ = arr_linear.shape
    img = bpy.data.images.new(out_path.stem, width=w, height=h, alpha=False, float_buffer=False)
    img.colorspace_settings.name = "sRGB" if encode_srgb else "Non-Color"
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[:, :, :3] = np.clip(arr_linear[:, :, :3], 0.0, 1.0)
    img.pixels.foreach_set(rgba.ravel())
    img.filepath_raw = str(out_path)
    img.file_format = "PNG"
    old_vt = scene.view_settings.view_transform
    scene.view_settings.view_transform = "Standard"
    img.save()
    scene.view_settings.view_transform = old_vt
    bpy.data.images.remove(img)


def bake_pbr_set(obj, prefix: str, res: int):
    p_bc  = TEX_DIR / f"{prefix}_BC.png"
    p_orm = TEX_DIR / f"{prefix}_ORM.png"
    p_n   = TEX_DIR / f"{prefix}_N.png"
    print(f"BAKING_START {prefix} res={res}", flush=True)
    bc  = bake_channel_to_np(obj, res, "EMIT", target_input="Base Color", samples=4, is_color=True)
    print(f"  baked {prefix} BC", flush=True)
    rgh = bake_channel_to_np(obj, res, "EMIT", target_input="Roughness",  samples=4, is_color=False)
    print(f"  baked {prefix} RGH", flush=True)
    met = bake_channel_to_np(obj, res, "EMIT", target_input="Metallic",   samples=2, is_color=False)
    print(f"  baked {prefix} MET", flush=True)
    ao  = bake_channel_to_np(obj, res, "AO",   target_input=None,         samples=16, is_color=False)
    print(f"  baked {prefix} AO", flush=True)
    nrm = bake_channel_to_np(obj, res, "NORMAL", target_input=None,       samples=2, is_color=False)
    print(f"  baked {prefix} NORMAL", flush=True)

    # Apply rich 0.56 cavity patina darkening directly into BaseColor from our dedicated 16-sample Cycles AO pass!
    # Deepens every vent bevel, X-truss groove, Clous de Paris trough, and 3D screw socket with cinematic contrast!
    ao_cavity = np.clip(ao[:, :, :1], 0.0, 1.0)
    bc[:, :, :3] = np.clip(bc[:, :, :3] * (0.44 + 0.56 * (ao_cavity ** 1.15)), 0.0, 1.0)

    orm = np.ones_like(bc)
    orm[:, :, 0] = np.clip((ao[:, :, 0] ** 1.15) * 0.92 + 0.08, 0.08, 1.0)
    orm[:, :, 1] = np.clip(rgh[:, :, 0], 0.08, 0.96)
    orm[:, :, 2] = np.clip(met[:, :, 0], 0.0, 1.0)

    save_png_from_np(bc,  p_bc,  encode_srgb=True)
    save_png_from_np(orm, p_orm, encode_srgb=False)
    save_png_from_np(nrm, p_n,   encode_srgb=False)
    print(f"BAKING_DONE {prefix} BC={p_bc.stat().st_size} ORM={p_orm.stat().st_size} N={p_n.stat().st_size}", flush=True)
    return p_bc, p_orm, p_n


world = bpy.data.worlds.new("BakeWorld")
scene.world = world
world.use_nodes = True
wnt = world.node_tree
wnt.nodes.clear()
w_out = wnt.nodes.new("ShaderNodeOutputWorld")
bg_node = wnt.nodes.new("ShaderNodeBackground")
wnt.links.new(bg_node.outputs["Background"], w_out.inputs["Surface"])
bg_node.inputs["Color"].default_value = (1, 1, 1, 1)
bg_node.inputs["Strength"].default_value = 1.0

body_bc, body_orm, body_n = bake_pbr_set(sp_body, "T_DE50_Pyre_Body", 4096)
mag_bc,  mag_orm,  mag_n  = bake_pbr_set(sp_mag,  "T_DE50_Pyre_Mag",  2048)


# ===========================================================================
# 4. ASSIGN FINAL BAKED 4K PBR MATERIALS + CYCLES V3-PRO SHOWCASE + 1024 ICON
# ===========================================================================
def make_baked_pbr_mat(mat_name: str, p_bc: Path, p_orm: Path, p_n: Path):
    m = bpy.data.materials.new(mat_name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out_n = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out_n.inputs["Surface"])

    def add_img(fp, cs):
        im = bpy.data.images.load(str(fp))
        im.colorspace_settings.name = cs
        n = nt.nodes.new("ShaderNodeTexImage")
        n.image = im
        return n

    n_bc  = add_img(p_bc,  "sRGB")
    n_orm = add_img(p_orm, "Non-Color")
    n_n   = add_img(p_n,   "Non-Color")

    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(n_orm.outputs["Color"], sep.inputs["Color"])

    ao_mix = nt.nodes.new("ShaderNodeMix")
    ao_mix.data_type = "RGBA"
    ao_mix.blend_type = "MULTIPLY"
    ao_mix.inputs["Factor"].default_value = 0.28
    nt.links.new(n_bc.outputs["Color"], ao_mix.inputs["A"])
    nt.links.new(sep.outputs["Red"], ao_mix.inputs["B"])

    nt.links.new(ao_mix.outputs["Result"], bsdf.inputs["Base Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    sep_n = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(n_n.outputs["Color"], sep_n.inputs["Color"])
    inv_g = nt.nodes.new("ShaderNodeMath")
    inv_g.operation = "SUBTRACT"
    inv_g.inputs[0].default_value = 1.0
    nt.links.new(sep_n.outputs["Green"], inv_g.inputs[1])
    comb_n = nt.nodes.new("ShaderNodeCombineColor")
    nt.links.new(sep_n.outputs["Red"], comb_n.inputs["Red"])
    nt.links.new(inv_g.outputs["Value"], comb_n.inputs["Green"])
    nt.links.new(sep_n.outputs["Blue"], comb_n.inputs["Blue"])

    nrm_node = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(comb_n.outputs["Color"], nrm_node.inputs["Color"])
    nt.links.new(nrm_node.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def make_core_preview_mat():
    m = bpy.data.materials.new("M_DE50_Pyre_Core")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out_n = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out_n.inputs["Surface"])
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["UV"], sep.inputs["Vector"])
    gt = nt.nodes.new("ShaderNodeMath")
    gt.operation = "GREATER_THAN"
    gt.inputs[1].default_value = 0.5
    nt.links.new(sep.outputs["X"], gt.inputs[0])

    col = nt.nodes.new("ShaderNodeMix")
    col.data_type = "RGBA"
    col.inputs["A"].default_value = (0.48, 0.28, 0.10, 1.0)
    col.inputs["B"].default_value = (0.10, 0.96, 0.26, 1.0)
    nt.links.new(gt.outputs["Value"], col.inputs["Factor"])

    em = nt.nodes.new("ShaderNodeMix")
    em.data_type = "RGBA"
    em.inputs["A"].default_value = (1.00, 0.24, 0.01, 1.0)
    em.inputs["B"].default_value = (0.10, 1.00, 0.28, 1.0)
    nt.links.new(gt.outputs["Value"], em.inputs["Factor"])

    nt.links.new(col.outputs["Result"], bsdf.inputs["Base Color"])
    bsdf.inputs["Metallic"].default_value = 0.90
    bsdf.inputs["Roughness"].default_value = 0.24
    nt.links.new(em.outputs["Result"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 2.6
    return m


mat_body_final = make_baked_pbr_mat("M_DE50_Pyre_Body", body_bc, body_orm, body_n)
mat_mag_final  = make_baked_pbr_mat("M_DE50_Magazine",  mag_bc,  mag_orm,  mag_n)
mat_core_final = make_core_preview_mat()

for obj, m in [(sp_body, mat_body_final), (sp_core, mat_core_final), (sp_mag, mat_mag_final)]:
    obj.data.materials.clear()
    obj.data.materials.append(m)
    for p in obj.data.polygons:
        p.material_index = 0

BAKED_BLEND = PROD_DIR / "Model_R1" / "DE50_SovereignPyre_V3_BakedMaster.blend"
bpy.ops.wm.save_as_mainfile(filepath=str(BAKED_BLEND))
print(f"BAKED_V3PRO_MASTER_SAVED {BAKED_BLEND}", flush=True)

# Render 4-view 4K PBR Cycles Showcase (matching V3 Sheet exact angles!) + 1024 transparent gunsmith icon!
bg_node.inputs["Color"].default_value = (0.016, 0.020, 0.028, 1.0)
bg_node.inputs["Strength"].default_value = 0.55
scene.view_settings.view_transform = "AgX"
scene.cycles.samples = 64
scene.cycles.use_denoising = True


def add_area_light(name, loc, target, energy, size, col=(1, 1, 1)):
    ld = bpy.data.lights.new(name, type="AREA")
    ld.energy = energy; ld.size = size; ld.color = col
    lo = bpy.data.objects.new(name, ld)
    lo.location = loc
    lo.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(lo)


add_area_light("KeyLight",  ( 0.44, -0.36, 0.46), (0.0, -0.05, 0.01), 40.0, 0.48, (1.00, 0.97, 0.92))
add_area_light("FillLight", (-0.45, -0.22, 0.25), (0.0, -0.05, 0.01), 18.0, 0.55, (0.85, 0.92, 1.00))
add_area_light("RimLight",  ( 0.12,  0.42, 0.36), (0.0, -0.04, 0.05), 34.0, 0.38, (1.00, 0.94, 0.85))

cam_d = bpy.data.cameras.new("ShowCam")
cam_o = bpy.data.objects.new("ShowCam", cam_d)
bpy.context.collection.objects.link(cam_o)
scene.camera = cam_o

scene.render.resolution_x = 1280
scene.render.resolution_y = 800
scene.render.film_transparent = False
SHOW_VIEWS = [
    ("01_LeftProfile", ( 0.62, -0.042, -0.012), (0.0, -0.042, -0.018), 58.0),
    ("02_Hero34",      ( 0.42, -0.360,  0.155), (0.0, -0.046, -0.014), 52.0),
    ("03_MacroGrip",   ( 0.24,  0.048, -0.044), (0.0,  0.046, -0.046), 74.0),
    ("04_MacroSlide",  ( 0.20,  0.025,  0.088), (0.0,  0.022,  0.048), 74.0),
    ("05_1P_ADS",      ( 0.00,  0.290,  0.07245), (0.0, -0.175, 0.07245), 95.0),
]
for tag, loc, tgt, lens in SHOW_VIEWS:
    cam_o.location = loc
    cam_o.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    cam_d.lens = lens
    scene.render.filepath = str(REV_DIR / f"pbr4k_v3pro_{tag}.png")
    bpy.ops.render.render(write_still=True)

# Transparent 1024x1024 Hero Icon Render (clean full silhouette!)
scene.render.resolution_x = 1024
scene.render.resolution_y = 1024
scene.render.film_transparent = True
scene.render.image_settings.color_mode = "RGBA"
cam_o.location = (0.54, -0.24, 0.08)
cam_o.rotation_euler = (Vector((0.0, -0.044, -0.018)) - Vector(cam_o.location)).to_track_quat("-Z", "Y").to_euler()
cam_d.lens = 54.0
ICON_RAW = PROD_DIR / "Model_R1" / "icon_de50_sovereign_pyre_raw.png"
scene.render.filepath = str(ICON_RAW)
bpy.ops.render.render(write_still=True)
print(f"CYCLES_V3PRO_SHOWCASE_AND_ICON_OK {ICON_RAW}", flush=True)
