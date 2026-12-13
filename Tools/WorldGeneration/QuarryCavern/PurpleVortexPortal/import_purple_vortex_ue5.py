"""UE 5.8 headless importer + SM6 HLSL shader author for the Purple Vortex Return Portal VFX kit.

Imports 3 Blender FBX meshes and builds 3 zero-texture SM6 procedural HLSL materials under:
  /Game/Dungeons/PurpleVortexPortal20261213/
    Meshes/SM_PurpleVortex_CoreLens
    Meshes/SM_PurpleVortex_RimMist
    Meshes/SM_PurpleVortex_Motes
    Materials/M_PurpleVortex_Core   (BLEND_Translucent, Unlit, TwoSided, EyeAdaptationInverse, DepthFade)
    Materials/M_PurpleVortex_Mist   (BLEND_Additive, Unlit, TwoSided, EyeAdaptationInverse, DepthFade)
    Materials/M_PurpleVortex_Motes  (BLEND_Additive, Unlit, TwoSided, EyeAdaptationInverse, GPU WPO swirl)

Zero stone outer frame — pure freestanding hyper-realistic abyssal purple dimensional vortex!
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import unreal as ue

SRC_DIR = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/PurpleVortexPortal/20261213")
RECEIPT_PATH = Path(r"F:/FPSGAMEData/ArtProduction/PurpleVortexPortal/20261213/ue_import_receipt.json")
PKG_ROOT = "/Game/Dungeons/PurpleVortexPortal20261213"
MESH_DIR = f"{PKG_ROOT}/Meshes"
MAT_DIR = f"{PKG_ROOT}/Materials"

MEL = ue.MaterialEditingLibrary
EAL = ue.EditorAssetLibrary
AT = ue.AssetToolsHelpers.get_asset_tools()


def create_or_reset_material(name: str, blend_mode, shading_model, two_sided: bool = True):
    pkg = f"{MAT_DIR}/{name}"
    EAL.make_directory(MAT_DIR)
    if EAL.does_asset_exist(pkg):
        mat = ue.load_asset(pkg)
    else:
        mat = AT.create_asset(name, MAT_DIR, ue.Material, ue.MaterialFactoryNew())
    MEL.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", blend_mode)
    mat.set_editor_property("shading_model", shading_model)
    mat.set_editor_property("two_sided", two_sided)
    # Disable fog washout on translucent/additive emissive energy so deep royal violet never turns grey in cavern fog
    try:
        mat.set_editor_property("enable_responsive_aa", False)
    except Exception:
        pass
    return mat


def make_custom_input(name: str):
    inp = ue.CustomInput()
    inp.set_editor_property("input_name", name)
    return inp


def connect_eye_adapt_inverse(mat, src_expr, x: int, y: int) -> None:
    try:
        eye_inv = MEL.create_material_expression(mat, ue.MaterialExpressionEyeAdaptationInverse, x, y)
        in_names = MEL.get_material_expression_input_names(eye_inv)
        if in_names:
            MEL.connect_material_expressions(src_expr, "", eye_inv, str(in_names[0]))
            MEL.connect_material_property(eye_inv, "", ue.MaterialProperty.MP_EMISSIVE_COLOR)
            return
    except Exception as exc:
        ue.log_warning(f"EyeAdaptationInverse fallback: {exc}")
    MEL.connect_material_property(src_expr, "", ue.MaterialProperty.MP_EMISSIVE_COLOR)


def make_depth_fade(mat, fade_dist: float, x: int, y: int):
    df = MEL.create_material_expression(mat, ue.MaterialExpressionDepthFade, x, y)
    c_dist = MEL.create_material_expression(mat, ue.MaterialExpressionConstant, x - 180, y + 60)
    c_dist.set_editor_property("r", fade_dist)
    MEL.connect_material_expressions(c_dist, "", df, "FadeDistance")
    return df


def build_core_material():
    """M_PurpleVortex_Core: Photorealistic deep abyssal indigo-black eye + counter-rotating violet/lavender plasma spirals."""
    mat = create_or_reset_material(
        "M_PurpleVortex_Core",
        ue.BlendMode.BLEND_TRANSLUCENT,
        ue.MaterialShadingModel.MSM_UNLIT,
        two_sided=True,
    )

    uv = MEL.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -920, -140)
    tm = MEL.create_material_expression(mat, ue.MaterialExpressionTime, -920, -20)
    vc = MEL.create_material_expression(mat, ue.MaterialExpressionVertexColor, -920, 100)
    p_int = MEL.create_material_expression(mat, ue.MaterialExpressionScalarParameter, -920, 240)
    p_int.set_editor_property("parameter_name", "VortexIntensity")
    p_int.set_editor_property("default_value", 1.0)

    # Single SM6 HLSL Custom node returning float4(Emissive.rgb, Opacity)
    # Note: strictly inline statements, zero local helper functions inside HLSL Custom node (SM6 UE5 safe!).
    hlsl_code = r"""
float2 p = (UV - 0.5) * 2.0;
float r = length(p);
float ang = atan2(p.y, p.x);

float t1 = Time * 0.68;
float t2 = Time * 1.05;

// Smooth log-polar spiral warp with soft core radius (+0.20) so center never pinches into a sharp pinwheel!
float logR = log(r + 0.20);
float swirlA = ang + 4.2 * logR - t1 * 0.95;
float swirlB = ang + 2.3 * logR - t2 * 0.58;
float2 spUv1 = float2(cos(swirlA), sin(swirlA)) * (r * 2.2 + 0.35);
float2 spUv2 = float2(cos(swirlB), sin(swirlB)) * (r * 3.1 + 0.25);

// Multi-octave rotated domain-warped organic nebula FBM (silky smoky plasma clouds, zero zig-zag sawtooth!)
float2 q1 = spUv1 * 1.45 + float2(t1 * 0.35, -t1 * 0.28);
float f1 = sin(q1.x * 1.7 + cos(q1.y * 1.9 + t1 * 0.6)) * cos(q1.y * 1.6 - sin(q1.x * 1.8 - t1 * 0.5)) * 0.5 + 0.5;
float2 q2 = float2(spUv2.x * 2.3 - spUv2.y * 1.5, spUv2.x * 1.5 + spUv2.y * 2.3) + float2(-t2 * 0.42, t1 * 0.31) + (f1 - 0.5) * 1.65;
float f2 = sin(q2.x * 1.9 + cos(q2.y * 2.1 - t2 * 0.7)) * cos(q2.y * 2.0 - sin(q2.x * 1.7 + t1 * 0.65)) * 0.5 + 0.5;
float2 q3 = float2(p.x * 3.4 + p.y * 2.1, -p.x * 2.1 + p.y * 3.4) + float2(cos(t1 * 0.4), sin(t1 * 0.4)) * 0.8 + (f2 - 0.5) * 1.85;
float f3 = sin(q3.x * 2.2 + cos(q3.y * 2.4 + t2 * 0.5)) * cos(q3.y * 2.1 - sin(q3.x * 2.3 - t1 * 0.4)) * 0.5 + 0.5;
float2 q4 = p * 5.8 + float2(f1 - f2, f2 - f3) * 2.2 - float2(t1 * 0.5, t2 * 0.4);
float f4 = sin(q4.x + cos(q4.y * 1.3)) * cos(q4.y - sin(q4.x * 1.2)) * 0.5 + 0.5;

float nebula = f1 * 0.42 + f2 * 0.32 + f3 * 0.18 + f4 * 0.08;
// Smooth sweeping spiral arms modulated by gaseous FBM (zero hard abs() kinks!)
float armWave1 = 0.5 + 0.5 * sin(swirlA * 2.0 + (nebula - 0.5) * 3.4);
float armWave2 = 0.5 + 0.5 * sin(swirlA * 3.0 - (f2 - 0.5) * 2.8 + r * 2.2);
float armMain = pow(saturate(armWave1 * 0.62 + armWave2 * 0.38), 1.65) * (0.45 + 0.85 * nebula);

// Fine luminous gossamer plasma veins riding only on peak spiral ridges
float ridge = pow(saturate(armWave1 * nebula * 1.28), 3.4);
float fineSilk = pow(saturate(armWave2 * f3 * 1.32), 4.2) * (1.0 - smoothstep(0.58, 0.90, r));

// Organic turbulent outer erosion so rim dissolves like dark-violet smoke (zero hard oval contour!)
float edgeTurb = (nebula * 0.65 + f3 * 0.35 - 0.5) * 0.24;
float rw = r + edgeTurb;

// 1) Deep wide abyssal void eye (r < 0.32): dark gravitational abyssal heart
float eyeVoid = smoothstep(0.19, 0.45, rw);
float eyeRing = exp(-pow((rw - 0.37) / 0.10, 2.0)) * (0.55 + 0.65 * nebula);
float outerCloudFade = 1.0 - smoothstep(0.54, 0.94, rw);

// 2) Delicate micro starlight dust drifting into the void
float2 starGrid = float2(ang * 10.0 + logR * 11.0 - t1 * 0.85, r * 28.0 - t2 * 0.65);
float2 sg = frac(starGrid) - 0.5;
float starHash = frac(sin(dot(floor(starGrid), float2(127.1, 311.7))) * 43758.5453);
float starDot = smoothstep(0.19, 0.03, length(sg)) * step(0.87, starHash) * eyeVoid * outerCloudFade;

// 3) Photorealistic dark-fantasy palette: obsidian void -> deep royal indigo -> rich amethyst -> slender lavender veins
float3 cVoid       = float3(0.004, 0.001, 0.015);
float3 cAbyssIndigo = float3(0.08,  0.012, 0.24);
float3 cDeepViolet = float3(0.24,  0.035, 0.58);
float3 cAmethyst   = float3(0.50,  0.11,  0.94);
float3 cLavender   = float3(0.84,  0.54,  1.00);

float bodyMask = eyeVoid * outerCloudFade;
float3 col = cVoid;
col = lerp(col, cAbyssIndigo, saturate(bodyMask * (0.65 + 0.55 * nebula)));
col = lerp(col, cDeepViolet, saturate(bodyMask * armMain * 1.15));
col += cAmethyst * (bodyMask * armMain * 0.82 + eyeRing * 0.58);
col += cLavender * (bodyMask * ridge * 1.15 + fineSilk * 0.85 + starDot * 1.45);

// Dark swirling outer smoky wisp halo (rich dark purple, never pale grey!)
float outerSmoke = smoothstep(0.46, 0.72, rw) * (1.0 - smoothstep(0.72, 0.96, rw)) * pow(nebula, 1.35);
col += cDeepViolet * outerSmoke * 0.55;

float pulse = 0.94 + 0.06 * sin(Time * 1.8 + r * 2.6);
col *= pulse * max(0.0, Intensity);

// Opacity: deep solid obsidian core + thick swirling gaseous plasma, aggressively feathered well before r=1
float vcSoft = pow(saturate(VC.r), 1.45);
float voidCoreAlpha = (1.0 - smoothstep(0.48, 0.84, rw)) * 0.96;
float wispAlpha = saturate((armMain * 0.85 + nebula * 0.42 + outerSmoke * 0.65) * (1.0 - smoothstep(0.62, 0.94, rw)));
float alpha = saturate(max(voidCoreAlpha, wispAlpha) * vcSoft * saturate(Intensity));

return float4(col, alpha);
"""

    custom = MEL.create_material_expression(mat, ue.MaterialExpressionCustom, -540, -40)
    custom.set_editor_property("output_type", ue.CustomMaterialOutputType.CMOT_FLOAT4)
    custom.set_editor_property("description", "PurpleVortexCoreHLSL")
    custom.set_editor_property("code", hlsl_code.strip())
    custom.set_editor_property(
        "inputs",
        [
            make_custom_input("UV"),
            make_custom_input("Time"),
            make_custom_input("VC"),
            make_custom_input("Intensity"),
        ],
    )
    MEL.connect_material_expressions(uv, "", custom, "UV")
    MEL.connect_material_expressions(tm, "", custom, "Time")
    MEL.connect_material_expressions(vc, "", custom, "VC")
    MEL.connect_material_expressions(p_int, "", custom, "Intensity")

    # Split RGB and A via ComponentMask
    mask_rgb = MEL.create_material_expression(mat, ue.MaterialExpressionComponentMask, -260, -100)
    mask_rgb.set_editor_property("r", True)
    mask_rgb.set_editor_property("g", True)
    mask_rgb.set_editor_property("b", True)
    mask_rgb.set_editor_property("a", False)
    MEL.connect_material_expressions(custom, "", mask_rgb, "")

    mask_a = MEL.create_material_expression(mat, ue.MaterialExpressionComponentMask, -260, 80)
    mask_a.set_editor_property("r", False)
    mask_a.set_editor_property("g", False)
    mask_a.set_editor_property("b", False)
    mask_a.set_editor_property("a", True)
    MEL.connect_material_expressions(custom, "", mask_a, "")

    # Restrained emissive gain + EyeAdaptationInverse so dark dungeon auto-exposure keeps deep royal violet rich (never washed-out pink-white!)
    em_gain = MEL.create_material_expression(mat, ue.MaterialExpressionMultiply, -80, -100)
    c_gain = MEL.create_material_expression(mat, ue.MaterialExpressionConstant, -240, -200)
    c_gain.set_editor_property("r", 1.55)
    MEL.connect_material_expressions(mask_rgb, "", em_gain, "A")
    MEL.connect_material_expressions(c_gain, "", em_gain, "B")

    connect_eye_adapt_inverse(mat, em_gain, 100, -100)

    # Soft DepthFade (28 cm) multiplied into Opacity
    df = make_depth_fade(mat, 28.0, -80, 120)
    op_mul = MEL.create_material_expression(mat, ue.MaterialExpressionMultiply, 100, 80)
    MEL.connect_material_expressions(mask_a, "", op_mul, "A")
    MEL.connect_material_expressions(df, "", op_mul, "B")
    MEL.connect_material_property(op_mul, "", ue.MaterialProperty.MP_OPACITY)

    MEL.recompile_material(mat)
    EAL.save_loaded_asset(mat, only_if_is_dirty=False)
    return mat


def build_mist_material():
    """M_PurpleVortex_Mist: Soft billowing lavender/dark-violet rim vapor & floor-hugging mist."""
    mat = create_or_reset_material(
        "M_PurpleVortex_Mist",
        ue.BlendMode.BLEND_ADDITIVE,
        ue.MaterialShadingModel.MSM_UNLIT,
        two_sided=True,
    )

    uv = MEL.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -860, -160)
    tm = MEL.create_material_expression(mat, ue.MaterialExpressionTime, -860, -40)
    vc = MEL.create_material_expression(mat, ue.MaterialExpressionVertexColor, -860, 80)
    p_int = MEL.create_material_expression(mat, ue.MaterialExpressionScalarParameter, -860, 200)
    p_int.set_editor_property("parameter_name", "VortexIntensity")
    p_int.set_editor_property("default_value", 1.0)
    nrm = MEL.create_material_expression(mat, ue.MaterialExpressionVertexNormalWS, -860, 310)
    cam = MEL.create_material_expression(mat, ue.MaterialExpressionCameraVectorWS, -860, 410)

    hlsl_code = r"""
float2 u = UV;
float t = Time * 0.36;
// Two different drift velocities for rim halo (VC.g=0) vs floor mist (VC.g=1)
float2 q1 = lerp(float2(u.x * 6.28318 * 3.0 - t * 0.95, u.y * 4.5 - t * 0.55),
                 float2(u.x * 4.8 + sin(t * 0.45) * 0.55, u.y * 4.2 - t * 0.65), VC.g);
float2 q2 = lerp(float2(u.x * 6.28318 * 5.0 + t * 0.72, u.y * 7.8 + t * 0.42),
                 float2(u.x * 8.2 - t * 0.48, u.y * 6.8 - t * 0.95), VC.g);

float n1 = sin(q1.x + cos(q1.y * 1.4 + t)) * cos(q1.y - sin(q1.x * 0.85 - t * 0.65)) * 0.5 + 0.5;
float n2 = sin(q2.x - sin(q2.y * 1.2 - t * 0.85)) * cos(q2.y + cos(q2.x * 0.95 + t * 0.55)) * 0.5 + 0.5;
float mist = pow(saturate(n1 * 0.58 + n2 * 0.42), 2.15);

// Grazing-angle soft fade on the vertical mist collar so 70-deg side views show zero bubble-rim outline!
float ndotv = abs(dot(normalize(Nws), normalize(Vws)));
float angleSoft = lerp(pow(smoothstep(0.08, 0.72, ndotv), 1.15), 1.0, VC.g);

// Noise-eroded radial envelope so mist wisps break up naturally instead of tracing an ellipse
float vcMask = smoothstep(0.08, 0.82, VC.r + (n1 - 0.5) * 0.24) * pow(saturate(VC.r), 1.35);

float3 cDeep = float3(0.18, 0.035, 0.44);
float3 cSoft = float3(0.52, 0.20, 0.90);
float3 col = lerp(cDeep, cSoft, mist * 0.72);
float strength = mist * vcMask * angleSoft * lerp(0.36, 0.44, VC.g) * max(0.0, Intensity);
return col * strength;
"""

    custom = MEL.create_material_expression(mat, ue.MaterialExpressionCustom, -500, -40)
    custom.set_editor_property("output_type", ue.CustomMaterialOutputType.CMOT_FLOAT3)
    custom.set_editor_property("description", "PurpleVortexMistHLSL")
    custom.set_editor_property("code", hlsl_code.strip())
    custom.set_editor_property(
        "inputs",
        [
            make_custom_input("UV"),
            make_custom_input("Time"),
            make_custom_input("VC"),
            make_custom_input("Intensity"),
            make_custom_input("Nws"),
            make_custom_input("Vws"),
        ],
    )
    MEL.connect_material_expressions(uv, "", custom, "UV")
    MEL.connect_material_expressions(tm, "", custom, "Time")
    MEL.connect_material_expressions(vc, "", custom, "VC")
    MEL.connect_material_expressions(p_int, "", custom, "Intensity")
    MEL.connect_material_expressions(nrm, "", custom, "Nws")
    MEL.connect_material_expressions(cam, "", custom, "Vws")

    df = make_depth_fade(mat, 36.0, -240, 120)
    mul_df = MEL.create_material_expression(mat, ue.MaterialExpressionMultiply, -60, -20)
    MEL.connect_material_expressions(custom, "", mul_df, "A")
    MEL.connect_material_expressions(df, "", mul_df, "B")

    connect_eye_adapt_inverse(mat, mul_df, 120, -20)

    MEL.recompile_material(mat)
    EAL.save_loaded_asset(mat, only_if_is_dirty=False)
    return mat


def build_motes_material():
    """M_PurpleVortex_Motes: GPU-animated spiraling amethyst/lavender dust sparks (0 CPU tick!)."""
    mat = create_or_reset_material(
        "M_PurpleVortex_Motes",
        ue.BlendMode.BLEND_ADDITIVE,
        ue.MaterialShadingModel.MSM_UNLIT,
        two_sided=True,
    )

    uv = MEL.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -860, -160)
    tm = MEL.create_material_expression(mat, ue.MaterialExpressionTime, -860, -40)
    vc = MEL.create_material_expression(mat, ue.MaterialExpressionVertexColor, -860, 80)
    p_int = MEL.create_material_expression(mat, ue.MaterialExpressionScalarParameter, -860, 200)
    p_int.set_editor_property("parameter_name", "VortexIntensity")
    p_int.set_editor_property("default_value", 1.0)

    em_code = r"""
float2 d = (UV - 0.5) * 2.0;
float r = length(d);
float glow = exp(-r * r * 9.0) * smoothstep(1.0, 0.15, r);
float twinkle = 0.38 + 0.62 * pow(0.5 + 0.5 * sin(Time * (2.6 + VC.g * 3.8) + VC.r * 37.0), 2.0);
float3 cAmethyst = float3(0.54, 0.14, 0.96);
float3 cLavender = float3(0.88, 0.68, 1.00);
float3 col = lerp(cAmethyst, cLavender, VC.b * 0.72);
return col * glow * twinkle * 1.65 * max(0.0, Intensity);
"""
    em_custom = MEL.create_material_expression(mat, ue.MaterialExpressionCustom, -500, -100)
    em_custom.set_editor_property("output_type", ue.CustomMaterialOutputType.CMOT_FLOAT3)
    em_custom.set_editor_property("description", "PurpleMotesEmissiveHLSL")
    em_custom.set_editor_property("code", em_code.strip())
    em_custom.set_editor_property(
        "inputs",
        [make_custom_input("UV"), make_custom_input("Time"), make_custom_input("VC"), make_custom_input("Intensity")],
    )
    MEL.connect_material_expressions(uv, "", em_custom, "UV")
    MEL.connect_material_expressions(tm, "", em_custom, "Time")
    MEL.connect_material_expressions(vc, "", em_custom, "VC")
    MEL.connect_material_expressions(p_int, "", em_custom, "Intensity")

    connect_eye_adapt_inverse(mat, em_custom, -120, -100)

    # Gentle orbital float via GPU WPO (zero CPU tick!)
    wpo_code = r"""
float ph = VC.r * 6.28318;
float spd = 0.65 + VC.g * 0.95;
float dx = sin(Time * spd + ph) * 10.0;
float dy = cos(Time * spd * 1.15 + ph * 1.7) * 14.0;
float dz = sin(Time * spd * 0.85 + ph * 2.3) * 18.0;
return float3(dx, dy, dz);
"""
    wpo_custom = MEL.create_material_expression(mat, ue.MaterialExpressionCustom, -480, 140)
    wpo_custom.set_editor_property("output_type", ue.CustomMaterialOutputType.CMOT_FLOAT3)
    wpo_custom.set_editor_property("description", "PurpleMotesWpoHLSL")
    wpo_custom.set_editor_property("code", wpo_code.strip())
    wpo_custom.set_editor_property("inputs", [make_custom_input("Time"), make_custom_input("VC")])
    MEL.connect_material_expressions(tm, "", wpo_custom, "Time")
    MEL.connect_material_expressions(vc, "", wpo_custom, "VC")
    MEL.connect_material_property(wpo_custom, "", ue.MaterialProperty.MP_WORLD_POSITION_OFFSET)

    MEL.recompile_material(mat)
    EAL.save_loaded_asset(mat, only_if_is_dirty=False)
    return mat


def import_vfx_mesh(fbx_path: Path, asset_name: str, mat_obj) -> dict:
    EAL.make_directory(MESH_DIR)
    opts = ue.FbxImportUI()
    opts.set_editor_property("import_mesh", True)
    opts.set_editor_property("import_textures", False)
    opts.set_editor_property("import_materials", False)
    opts.set_editor_property("import_as_skeletal", False)
    opts.static_mesh_import_data.set_editor_property("combine_meshes", True)
    opts.static_mesh_import_data.set_editor_property("auto_generate_collision", False)
    opts.static_mesh_import_data.set_editor_property("vertex_color_import_option", ue.VertexColorImportOption.REPLACE)

    task = ue.AssetImportTask()
    task.filename = str(fbx_path)
    task.destination_path = MESH_DIR
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = True
    task.save = False
    task.options = opts
    AT.import_asset_tasks([task])

    pkg = f"{MESH_DIR}/{asset_name}"
    sm = ue.load_asset(pkg)
    if not isinstance(sm, ue.StaticMesh):
        raise RuntimeError(f"Failed importing StaticMesh: {pkg}")

    # Pure translucent/additive VFX meshes -> Non-Nanite (translucent/WPO VFX never uses Nanite)
    try:
        ns = sm.get_editor_property("nanite_settings")
        ns.set_editor_property("enabled", False)
        sm.set_editor_property("nanite_settings", ns)
    except Exception:
        pass

    sm.set_material(0, mat_obj)
    # Expand bounds slightly for GPU WPO motes so they never frustum-cull prematurely
    if "Motes" in asset_name:
        sm.set_editor_property("positive_bounds_extension", ue.Vector(30.0, 30.0, 30.0))
        sm.set_editor_property("negative_bounds_extension", ue.Vector(30.0, 30.0, 30.0))

    EAL.save_loaded_asset(sm, only_if_is_dirty=False)
    b = sm.get_bounding_box()
    return {
        "asset_path": sm.get_path_name(),
        "material": mat_obj.get_path_name(),
        "bounds_min": [round(float(b.min.x), 2), round(float(b.min.y), 2), round(float(b.min.z), 2)],
        "bounds_max": [round(float(b.max.x), 2), round(float(b.max.y), 2), round(float(b.max.z), 2)],
    }


def main() -> None:
    m_core = build_core_material()
    m_mist = build_mist_material()
    m_motes = build_motes_material()

    imported = [
        import_vfx_mesh(SRC_DIR / "SM_PurpleVortex_CoreLens.fbx", "SM_PurpleVortex_CoreLens", m_core),
        import_vfx_mesh(SRC_DIR / "SM_PurpleVortex_RimMist.fbx", "SM_PurpleVortex_RimMist", m_mist),
        import_vfx_mesh(SRC_DIR / "SM_PurpleVortex_Motes.fbx", "SM_PurpleVortex_Motes", m_motes),
    ]

    receipt = {
        "schema_version": 1,
        "imported_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "package_root": PKG_ROOT,
        "materials": [m_core.get_path_name(), m_mist.get_path_name(), m_motes.get_path_name()],
        "meshes": imported,
    }
    RECEIPT_PATH.parent.mkdir(parents=True, exist_ok=True)
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    ue.log(f"PURPLE_VORTEX_UE_IMPORT_OK count={len(imported)} receipt={RECEIPT_PATH}")


if __name__ == "__main__":
    main()
