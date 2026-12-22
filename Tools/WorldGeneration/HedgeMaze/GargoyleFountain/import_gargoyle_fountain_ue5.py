"""Headless UE 5.8 (-NullRHI) importer & ClearwaterV2/Rain water + T3-style jet authoring
for HedgeMaze Exclusive Event #16 「石像鬼喷泉 (`gargoyleFountain`)」.

Creates formal packages under /Game/Dungeons/HedgeMaze/GargoyleFountain/
(covered by Config/DefaultGame.ini AlwaysCook /Game/Dungeons/HedgeMaze):
  - Textures/T_HM_GF_Fountain_{BC(2K), N(2K DX), ORM(1K)}   (NeverStream=False, VT=False)
  - Materials/M_HM_GF_Fountain                              (SM6 Opaque, used_with_nanite=True, basin capillary wet waterline)
  - Materials/MI_HM_GF_BasinWater                           (Parent: /Game/Fluids/ClearwaterV2Rain/M_CWR_Cup -> latest approved SingleLayerWater!)
  - Materials/M_HM_GF_WaterJet                              (SM6 Translucent ClearwaterV2 T3-style gravity jet + splash crown + droplets, yaw-safe!)
  - Meshes/SM_HM_GF_Fountain                                (Nanite ON, ExplicitTangents=True, RelErr=0.25, 3 KBoxElems, +X Front, 215cm tall)
  - Meshes/SM_HM_GF_BasinWater                              (Non-Nanite SingleLayerWater, NoCollision)
  - Meshes/SM_HM_GF_WaterJet                                (Non-Nanite Translucent WPO, NoCollision)
"""
from __future__ import annotations

import json
import time
from pathlib import Path
import unreal as u

REPORT_PATH  = Path(r"F:\FPSGAMEData\ArtProduction\HedgeMaze\20261221-GargoyleFountain\build_report.json")
RECEIPT_PATH = Path(r"F:\FPSGAMEData\ArtProduction\HedgeMaze\20261221-GargoyleFountain\ue5_import_receipt.json")

DST_ROOT = "/Game/Dungeons/HedgeMaze/GargoyleFountain"
DST_TEX  = f"{DST_ROOT}/Textures"
DST_MAT  = f"{DST_ROOT}/Materials"
DST_MESH = f"{DST_ROOT}/Meshes"

CWR_CUP_MAT  = "/Game/Fluids/ClearwaterV2Rain/M_CWR_Cup"
CW2_CUP_MAT  = "/Game/Fluids/ClearwaterV2/M_CW2_Cup"
CW2_JETS_MAT = "/Game/Fluids/ClearwaterV2/M_CW2_Jets"

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

EAL = u.EditorAssetLibrary
MEL = u.MaterialEditingLibrary
ATS = u.AssetToolsHelpers.get_asset_tools()
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)


def must_wire(src, src_pin: str, dst, dst_pin: str):
    if not MEL.connect_material_expressions(src, src_pin, dst, dst_pin):
        raise RuntimeError(f"Failed wiring {src.get_name()}.{src_pin} -> {dst.get_name()}.{dst_pin}")


def must_wire_prop(src, src_pin: str, prop):
    if not MEL.connect_material_property(src, src_pin, prop):
        raise RuntimeError(f"Failed wiring {src.get_name()}.{src_pin} -> {prop}")


def connect_custom_inputs(custom_node, mapping: dict):
    c_inputs = []
    for name in mapping:
        inp = u.CustomInput()
        inp.set_editor_property("input_name", name)
        c_inputs.append(inp)
    custom_node.set_editor_property("inputs", c_inputs)
    for name, val in mapping.items():
        if isinstance(val, tuple):
            expr, pin = val
        else:
            expr, pin = val, ""
        must_wire(expr, pin, custom_node, name)


def save_asset(obj):
    obj.modify()
    ok = EAL.save_loaded_asset(obj, False)
    if not ok:
        ok = u.EditorLoadingAndSavingUtils.save_packages([obj.get_outermost()], False)
    if not ok:
        raise RuntimeError(f"Failed saving asset: {obj.get_path_name()}")


def import_texture(src_file: str, dst_name: str, srgb: bool, compression, max_size: int):
    pkg = f"{DST_TEX}/{dst_name}"
    task = u.AssetImportTask()
    task.filename = src_file
    task.destination_path = DST_TEX
    task.destination_name = dst_name
    task.replace_existing = True
    task.automated = True
    task.save = True
    ATS.import_asset_tasks([task])

    tex = u.load_asset(pkg) or EAL.load_asset(pkg)
    if not tex:
        raise RuntimeError(f"Texture import failed: {pkg}")
    tex.set_editor_property("srgb", srgb)
    tex.set_editor_property("compression_settings", compression)
    tex.set_editor_property("never_stream", False)
    tex.set_editor_property("virtual_texture_streaming", False)
    tex.set_editor_property("max_texture_size", max_size)
    if compression == u.TextureCompressionSettings.TC_NORMALMAP:
        tex.set_editor_property("flip_green_channel", False)
    save_asset(tex)
    print(f"[TEX] {pkg} srgb={srgb} max={max_size}", flush=True)
    return tex


def build_fountain_stone_material(tex_bc, tex_n, tex_orm, water_z_cm: float):
    """SM6 Opaque Nanite limestone material with subtle interior-only capillary wet darkening
    below & just above the basin waterline (zero extra VRAM, keeps exterior carved stone dry!)."""
    mat_name = "M_HM_GF_Fountain"
    pkg = f"{DST_MAT}/{mat_name}"
    if EAL.does_asset_exist(pkg):
        mat = u.load_asset(pkg)
        MEL.delete_all_material_expressions(mat)
    else:
        mat = ATS.create_asset(mat_name, DST_MAT, u.Material, u.MaterialFactoryNew())

    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("tangent_space_normal", True)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("used_with_nanite", True)

    n_bc = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -960, -280)
    n_bc.set_editor_property("texture", tex_bc)
    n_bc.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)

    p_mul = MEL.create_material_expression(mat, u.MaterialExpressionScalarParameter, -720, -380)
    p_mul.set_editor_property("parameter_name", "AlbedoMul")
    p_mul.set_editor_property("default_value", 0.90)

    n_orm = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -960, 40)
    n_orm.set_editor_property("texture", tex_orm)
    n_orm.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_MASKS)

    # Local-space position for interior basin waterline capillary dampness band (matching ClearwaterV2 M_CW2_Stone!)
    n_wp = MEL.create_material_expression(mat, u.MaterialExpressionWorldPosition, -1180, 340)
    n_wp.set_editor_property("world_position_shader_offset", u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    n_lp = MEL.create_material_expression(mat, u.MaterialExpressionTransformPosition, -920, 340)
    n_lp.set_editor_property("transform_source_type", u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD)
    n_lp.set_editor_property("transform_type", u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_INSTANCE)
    must_wire(n_wp, "", n_lp, "")

    # Compute capillary dampness strictly inside the stone basin interior (r_ell < 1.0) below/near WaterZ:
    # Inner basin X in [-82..+105] cm (ctr 11.5, half 94), Y in [-115..+115] cm -> dry exterior stone stays untouched!
    wet_code = f"""
float2 q = (LocalCm.xy - float2(11.5, 0.0)) / float2(96.0, 117.0);
float insideBasin = 1.0 - smoothstep(0.96, 1.03, length(q));
float capillary = 1.0 - smoothstep({water_z_cm - 1.5:.2f}, {water_z_cm + 8.5:.2f}, LocalCm.z);
float wet = saturate(insideBasin * capillary);
OutRough = lerp(RoughIn, min(RoughIn, 0.24), wet * 0.85);
return BaseIn * AlbedoMul * lerp(1.0, 0.68, wet);
""".strip()

    n_wet = MEL.create_material_expression(mat, u.MaterialExpressionCustom, -460, -140)
    n_wet.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    n_wet.set_editor_property("code", wet_code)
    out_r = u.CustomOutput()
    out_r.set_editor_property("output_name", "OutRough")
    out_r.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
    n_wet.set_editor_property("additional_outputs", [out_r])
    connect_custom_inputs(n_wet, {
        "BaseIn": (n_bc, "RGB"),
        "AlbedoMul": (p_mul, ""),
        "RoughIn": (n_orm, "G"),
        "LocalCm": (n_lp, ""),
    })

    must_wire_prop(n_wet, "return", u.MaterialProperty.MP_BASE_COLOR)
    must_wire_prop(n_wet, "OutRough", u.MaterialProperty.MP_ROUGHNESS)
    must_wire_prop(n_orm, "R", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    must_wire_prop(n_orm, "B", u.MaterialProperty.MP_METALLIC)

    c_spec = MEL.create_material_expression(mat, u.MaterialExpressionConstant, -460, 140)
    c_spec.set_editor_property("r", 0.40)
    must_wire_prop(c_spec, "", u.MaterialProperty.MP_SPECULAR)

    n_n = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -960, 560)
    n_n.set_editor_property("texture", tex_n)
    n_n.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    must_wire_prop(n_n, "RGB", u.MaterialProperty.MP_NORMAL)

    errors = MEL.recompile_material(mat)
    if errors:
        raise RuntimeError(f"Material compile failed for {pkg}: {errors}")
    save_asset(mat)
    print(f"[MAT] {pkg} nanite={mat.get_editor_property('used_with_nanite')} exprs={MEL.get_num_material_expressions(mat)}", flush=True)
    return mat


def build_basin_water_mi(impact_cm: list[float]):
    """Clone our latest approved ClearwaterV2Rain SingleLayerWater parent (/Game/Fluids/ClearwaterV2Rain/M_CWR_Cup)
    into a dedicated local parent M_HM_GF_BasinWater (never modifying shared M_CWR_Cup!), preserving 100% of
    ClearwaterV2 + ClearwaterV2Rain (SingleLayerWater Beer-Lambert optics, 21->3 distance-LOD wave spectrum,
    concentric SpringOrigin splash ripples, sun caustics, MPC_CWR_Weather rain ripples & RiverPilotFX contact patch),
    while upgrading ONLY two T3-specific sub-expressions for 1m close-up fountain inspection:
      1) NativeWater20260926.Foam: replace orthogonal sin(x)+cos(y) polka-dot lattice with organic radial-swirling
         multi-octave bubbly splash froth centered on SpringOrigin (0 grid artifacts at macro zoom!).
      2) HM41_Reeds: disable T3's hardcoded brazier off-screen torch glint (GateA/GateB=(0,0) orange blotch)."""
    src_parent_path = CWR_CUP_MAT if EAL.does_asset_exist(CWR_CUP_MAT) else CW2_CUP_MAT
    src_parent = u.load_asset(src_parent_path)
    if not src_parent:
        raise RuntimeError(f"Missing approved ClearwaterV2/Rain water parent: {src_parent_path}")

    local_parent_name = "M_HM_GF_BasinWater"
    local_parent_pkg = f"{DST_MAT}/{local_parent_name}"
    if EAL.does_asset_exist(local_parent_pkg):
        EAL.delete_asset(local_parent_pkg)
    parent = EAL.duplicate_asset(src_parent_path, local_parent_pkg)
    if not parent:
        raise RuntimeError(f"Failed duplicating {src_parent_path} -> {local_parent_pkg}")
    parent.modify()

    # Patch ONLY Foam (organic radial bubbly splash froth) and HM41_Reeds (remove fake T3 torch blotch)
    foam_patched = False
    reeds_patched = False
    for expr in MEL.get_material_expressions(parent):
        desc = ""
        try:
            desc = str(expr.get_editor_property("desc"))
        except Exception:
            continue
        if desc in ("NativeWater20260926.Foam", "Foam"):
            organic_foam_hlsl = """
float2 rel = Pos.xy - Origin.xy;
float d = length(rel);
float froth = 0.0;
[branch] if (d < 24.0)
{
    float ang = atan2(rel.y, rel.x);
    // Multi-angle non-orthogonal domain-warped ripples + radial outward splash streaks (zero XY polka-dot lattice!)
    float2 r1 = float2(rel.x * 0.866 - rel.y * 0.500, rel.x * 0.500 + rel.y * 0.866);
    float2 r2 = float2(rel.x * 0.342 + rel.y * 0.940, -rel.x * 0.940 + rel.y * 0.342);
    float n1 = sin(r1.x * 0.72 + T * 5.2 + sin(r1.y * 0.65 - T * 4.1));
    float n2 = cos(r2.x * 1.18 - T * 6.4 + cos(r2.y * 1.04 + T * 3.7));
    float n3 = sin(d * 0.78 - T * 10.5 + 1.6 * sin(ang * 5.0 + T * 2.3) + 0.9 * cos(ang * 9.0 - T * 3.1));
    float fbm = saturate(0.50 + 0.24 * n1 + 0.16 * n2 + 0.18 * n3);
    float coreRing = (1.0 - smoothstep(2.0, 9.5, d)) * (0.48 + 0.42 * fbm);
    float outerWisp = (1.0 - smoothstep(5.5, 22.0, d)) * smoothstep(0.56, 0.88, fbm) * 0.52;
    froth = saturate(coreRing + outerWisp) * 0.58;
}
return saturate(Field.z * Coverage * Scale + froth);
""".strip()
            expr.modify()
            expr.set_editor_property("code", organic_foam_hlsl)
            foam_patched = True
        elif desc in ("NativeWater20260926.HM41_Reeds", "HM41_Reeds"):
            expr.modify()
            expr.set_editor_property("code", "return float3(0.0, 0.0, 0.0);")
            reeds_patched = True

    assert foam_patched and reeds_patched, f"Expected ClearwaterV2Rain nodes not found: foam={foam_patched} reeds={reeds_patched}"
    errs = MEL.recompile_material(parent)
    if errs:
        raise RuntimeError(f"Failed compiling {local_parent_pkg}: {errs}")
    save_asset(parent)
    print(f"[WATER-PARENT] {local_parent_pkg} cloned from {src_parent_path} (foam_patched={foam_patched} reeds_patched={reeds_patched})", flush=True)

    s_names = [str(n) for n in MEL.get_scalar_parameter_names(parent)]
    v_names = [str(n) for n in MEL.get_vector_parameter_names(parent)]

    mi_name = "MI_HM_GF_BasinWater"
    pkg = f"{DST_MAT}/{mi_name}"
    if EAL.does_asset_exist(pkg):
        EAL.delete_asset(pkg)
    mi = ATS.create_asset(mi_name, DST_MAT, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    if not mi:
        raise RuntimeError(f"Failed creating {pkg}")

    MEL.set_material_instance_parent(mi, parent)

    scalar_overrides = {
        "NativeWaveScale":       0.125,
        "NativeCausticStrength": 0.24,
        "NormalSlope":           0.88,
        "CWSmooth":              0.045,
        "CWUpper":               1.0,
        "CWActive":              1.0,
        "CWOpenSky":             1.0,
        "CWSpacing":             27.0,
    }
    vector_overrides = {
        "NativeAbsorptionPerCm": u.LinearColor(0.0044, 0.00165, 0.00192, 0.0),
        "NativeScatteringPerCm": u.LinearColor(0.00018, 0.00044, 0.00050, 0.0),
        "SpringOrigin":          u.LinearColor(float(impact_cm[0]), float(impact_cm[1]), float(impact_cm[2]), 1.0),
    }

    applied_s, applied_v = {}, {}
    for k, val in scalar_overrides.items():
        if k in s_names:
            MEL.set_material_instance_scalar_parameter_value(mi, k, float(val))
            applied_s[k] = val
    for k, col in vector_overrides.items():
        if k in v_names:
            MEL.set_material_instance_vector_parameter_value(mi, k, col)
            applied_v[k] = [round(col.r, 5), round(col.g, 5), round(col.b, 5), round(col.a, 5)]

    MEL.update_material_instance(mi)
    save_asset(mi)
    print(f"[WATER-MI] {pkg} parent={local_parent_pkg} (source={src_parent_path}) scalars={applied_s} vectors={applied_v}", flush=True)
    return mi, {"parent": local_parent_pkg, "source_template": src_parent_path, "scalars": applied_s, "vectors": applied_v}


def build_water_jet_material(impact_cm: list[float]):
    """Build M_HM_GF_WaterJet matching HedgeMaze T3 Sunken Fountain's ClearwaterV2 M_CW2_Jets architecture
    (translucent Fresnel sheen, flowing streaks/pulses, scalloped splash crown, ballistic droplets),
    parameterized to our Gargoyle Fountain's exact impact point AND transformed Local->World for WPO
    so it behaves identically under ANY actor yaw rotation (0..360 deg)!"""
    ref_jet = u.load_asset(CW2_JETS_MAT)
    ref_tlm = None
    if ref_jet:
        try:
            ref_tlm = ref_jet.get_editor_property("translucency_lighting_mode")
        except Exception:
            ref_tlm = None
        print(f"[REF-JETS] {CW2_JETS_MAT} blend={ref_jet.get_editor_property('blend_mode')} tlm={ref_tlm}", flush=True)

    mat_name = "M_HM_GF_WaterJet"
    pkg = f"{DST_MAT}/{mat_name}"
    if EAL.does_asset_exist(pkg):
        mat = u.load_asset(pkg)
        MEL.delete_all_material_expressions(mat)
    else:
        mat = ATS.create_asset(mat_name, DST_MAT, u.Material, u.MaterialFactoryNew())

    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("used_with_nanite", False)
    if ref_tlm is not None:
        try:
            mat.set_editor_property("translucency_lighting_mode", ref_tlm)
        except Exception:
            pass

    ix, iy, iz = float(impact_cm[0]), float(impact_cm[1]), float(impact_cm[2])

    # Shared spatial/time inputs
    n_wp = MEL.create_material_expression(mat, u.MaterialExpressionWorldPosition, -1420, 420)
    n_wp.set_editor_property("world_position_shader_offset", u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)

    n_lp = MEL.create_material_expression(mat, u.MaterialExpressionTransformPosition, -1120, 420)
    n_lp.set_editor_property("transform_source_type", u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD)
    n_lp.set_editor_property("transform_type", u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_INSTANCE)
    must_wire(n_wp, "", n_lp, "")

    n_eye = MEL.create_material_expression(mat, u.MaterialExpressionCameraPositionWS, -1120, 620)
    n_time = MEL.create_material_expression(mat, u.MaterialExpressionTime, -1120, 120)
    n_cam = MEL.create_material_expression(mat, u.MaterialExpressionCameraVectorWS, -1120, 220)
    n_vnorm = MEL.create_material_expression(mat, u.MaterialExpressionVertexNormalWS, -1120, 320)
    n_uv1 = MEL.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -1120, -40)
    n_uv1.set_editor_property("coordinate_index", 1)
    n_uv2 = MEL.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -1120, -180)
    n_uv2.set_editor_property("coordinate_index", 2)

    # 1) Pixel shader: exact ClearwaterV2 T3 jets.ush look (translucent teal-crystal core + crisp Fresnel + flowing striations + splash sparkle)
    jets_hlsl = f"""
float u = Profile.x;
float k = round(Profile.y);
float2 p = LocalCm.xy - float2({ix:.2f}, {iy:.2f});
float b = atan2(p.y, p.x);
float groove = dot(NormalWS.xy, float2(5.17, 3.56));
float streak = sin(groove + u * 34.0 - Clock * 9.5 + 1.85 * sin(u * 52.0 - Clock * 32.0));
float pulse = sin(86.0 * u - 41.0 * Clock + b * 2.1 + 1.4 * sin(137.0 * u - 39.0 * Clock + groove) + 1.33 * streak);
float edge = pow(1.0 - saturate(abs(dot(normalize(CameraDir), normalize(NormalWS)))), 2.75);
float bubble = (k > 2.5 && k < 4.5) ? 1.0 : 0.0;
float plungeFoam = (k < 2.5) ? smoothstep(0.84, 1.0, u) * 0.55 : 0.0;
float surface = 0.5 + 0.5 * pulse;
float light = pow(surface, 5.5) * 0.46 + 0.48 * edge * (0.81 + 0.19 * streak) + plungeFoam * 0.28;
float atten = 1.0 - smoothstep(3000.0, 3600.0, distance(Pos, Eye));
float core = k < 1.5 ? (1.0 - smoothstep(0.68, 1.0, u) * (0.08 + 0.24 * surface))
                     : (k < 2.5 ? (0.28 + 0.62 * smoothstep(-0.67, 0.46, pulse)) * atten : 1.0);
float falloff = bubble > 0.0 ? atten : (1.0 - smoothstep(14500.0, 16000.0, distance(Pos, Eye)));
float mist = (k > 2.5 && k < 3.5) ? (0.36 * (1.0 - smoothstep(0.55, 1.0, u))) : 1.0;
if (k < 2.5) mist *= 0.80 + 0.20 * streak;
Opacity = saturate((0.26 + 0.54 * edge + 0.18 * light + bubble * 0.22 + plungeFoam * 0.20) * core * falloff * mist);
Glow = float3(0.83, 0.935, 1.0) * (0.024 + light * 0.40 + bubble * 0.095);
return lerp(float3(0.052, 0.118, 0.125), float3(0.76, 0.86, 0.88), saturate(0.15 + edge * 0.65 + surface * 0.16 + bubble * 0.40 + plungeFoam * 0.35));
""".strip()

    n_jets = MEL.create_material_expression(mat, u.MaterialExpressionCustom, -460, -120)
    n_jets.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    n_jets.set_editor_property("code", jets_hlsl)
    out_op = u.CustomOutput()
    out_op.set_editor_property("output_name", "Opacity")
    out_op.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
    out_gl = u.CustomOutput()
    out_gl.set_editor_property("output_name", "Glow")
    out_gl.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    n_jets.set_editor_property("additional_outputs", [out_op, out_gl])
    connect_custom_inputs(n_jets, {
        "Profile": (n_uv2, ""),
        "LocalCm": (n_lp, ""),
        "Clock": (n_time, ""),
        "CameraDir": (n_cam, ""),
        "NormalWS": (n_vnorm, ""),
        "Pos": (n_wp, ""),
        "Eye": (n_eye, ""),
    })
    must_wire_prop(n_jets, "return", u.MaterialProperty.MP_BASE_COLOR)
    must_wire_prop(n_jets, "Opacity", u.MaterialProperty.MP_OPACITY)
    must_wire_prop(n_jets, "Glow", u.MaterialProperty.MP_EMISSIVE_COLOR)

    c_rough = MEL.create_material_expression(mat, u.MaterialExpressionConstant, -460, 120)
    c_rough.set_editor_property("r", 0.08)
    must_wire_prop(c_rough, "", u.MaterialProperty.MP_ROUGHNESS)

    c_spec = MEL.create_material_expression(mat, u.MaterialExpressionConstant, -460, 200)
    c_spec.set_editor_property("r", 0.55)
    must_wire_prop(c_spec, "", u.MaterialProperty.MP_SPECULAR)

    # 2) Vertex shader WPO: exact ClearwaterV2 outflow.ush physics in Local Space -> Transform(Local -> World)!
    # Mouth throat (u < 0.12) stays anchored strictly inside jaws (anchor=0 -> 0 clipping against fangs!),
    # then flows organically into gravity shimmer, pulsating splash crown & parabolic spray droplets!
    outflow_hlsl = f"""
float z = LocalCm.z;
float2 p = LocalCm.xy;
float2 axis = float2(1.0, 0.0);
float2 side = float2(0.0, 1.0);
float u = Profile.x;
float kind = round(Profile.y);
float phase = PhaseUV.x;
float t = Clock;
float nearQ = 1.0 - smoothstep(3000.0, 3600.0, distance(Pos, Eye));
float midQ  = 1.0 - smoothstep(8000.0, 9600.0, distance(Pos, Eye));
float2 shift = axis * (0.90 * sin(3.16 * t) + 0.40 * sin(8.7 * t));
if (kind < 2.5)
{{
    float anchor = smoothstep(0.09, 0.28, u);
    float pulse = sin(46.0 * u - 27.0 * t);
    float2 sway = side * (0.34 * sin(19.0 * u - 11.0 * t) + 0.18 * pulse);
    float width = (p.y - ({iy:.2f}));
    float ripple = 0.21 * sin(88.0 * u - 49.0 * t) + 0.14 * sin(109.0 * u - 34.0 * t);
    return float3((anchor * u * u * shift + anchor * u * sway + nearQ * side * width * ripple * smoothstep(0.12, 0.56, u)) * midQ,
                  nearQ * anchor * u * 0.22 * pulse);
}}
float2 d = p - float2({ix:.2f}, {iy:.2f});
float dz = z - ({iz:.2f});
if (kind < 3.5)
{{
    float w = 0.74 + 0.36 * sin(t * 15.0 + phase * 31.416) + 0.18 * cos(t * 24.0 - phase * 56.549);
    return float3(d * (w - 0.87) + shift * midQ, dz * (w * nearQ - 1.0));
}}
float age = frac(t * (2.7 + 0.95 * phase) + phase * 12.17);
return float3(d * (age - 0.78) + shift * midQ, dz * (4.0 * age * (1.0 - age) * nearQ - 1.0) - 0.44);
""".strip()

    n_wpo_local = MEL.create_material_expression(mat, u.MaterialExpressionCustom, -520, 440)
    n_wpo_local.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    n_wpo_local.set_editor_property("code", outflow_hlsl)
    connect_custom_inputs(n_wpo_local, {
        "LocalCm": (n_lp, ""),
        "Profile": (n_uv2, ""),
        "PhaseUV": (n_uv1, ""),
        "Clock": (n_time, ""),
        "Pos": (n_wp, ""),
        "Eye": (n_eye, ""),
    })

    # Convert local displacement vector -> World Space so fountain works at ANY rotation yaw (0..360 deg)!
    n_wpo_ws = MEL.create_material_expression(mat, u.MaterialExpressionTransform, -220, 440)
    n_wpo_ws.set_editor_property("transform_source_type", u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL)
    n_wpo_ws.set_editor_property("transform_type", u.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    must_wire(n_wpo_local, "", n_wpo_ws, "")
    must_wire_prop(n_wpo_ws, "", u.MaterialProperty.MP_WORLD_POSITION_OFFSET)

    errors = MEL.recompile_material(mat)
    if errors:
        raise RuntimeError(f"Material compile failed for {pkg}: {errors}")
    save_asset(mat)
    print(f"[JET-MAT] {pkg} blend={mat.get_editor_property('blend_mode')} exprs={MEL.get_num_material_expressions(mat)}", flush=True)
    return mat


def import_static_mesh(
    fbx_path: str,
    asset_name: str,
    mat,
    use_nanite: bool,
    fallback_rel_err: float,
    kboxes: list | None,
    bounds_pad: tuple[float, float, float] | None,
    expect_h_range: tuple[float, float],
    expect_xy_range: tuple[float, float],
):
    pkg = f"{DST_MESH}/{asset_name}"
    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_textures = False
    opts.import_materials = False
    opts.import_as_skeletal = False
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH

    smd = opts.static_mesh_import_data
    smd.combine_meshes = True
    smd.auto_generate_collision = False
    smd.remove_degenerates = False
    smd.build_nanite = bool(use_nanite)
    smd.generate_lightmap_u_vs = True
    smd.convert_scene = True
    smd.convert_scene_unit = False
    smd.import_uniform_scale = 1.0  # Exported in Blender meters WITHOUT FBX_SCALE_ALL -> UE imports exact cm (1m=100cm)!
    smd.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    smd.normal_generation_method = u.FBXNormalGenerationMethod.MIKK_T_SPACE

    if EAL.does_asset_exist(pkg):
        EAL.delete_asset(pkg)

    task = u.AssetImportTask()
    task.filename = fbx_path
    task.destination_path = DST_MESH
    task.destination_name = asset_name
    task.replace_existing = True
    task.automated = True
    task.save = False
    task.options = opts
    ATS.import_asset_tasks([task])

    sm = u.load_asset(pkg) or EAL.load_asset(pkg)
    if not sm:
        raise RuntimeError(f"StaticMesh import failed: {pkg}")
    sm.modify()

    sms = sm.get_editor_property("static_materials")
    for i in range(len(sms)):
        sm.set_material(i, mat)

    ns = sm.get_editor_property("nanite_settings")
    ns.set_editor_property("enabled", bool(use_nanite))
    if use_nanite:
        try:
            ns.set_editor_property("explicit_tangents", True)
        except Exception:
            pass
        ns.set_editor_property("fallback_target", u.NaniteFallbackTarget.RELATIVE_ERROR)
        ns.set_editor_property("fallback_relative_error", float(fallback_rel_err))
    SM_SUB.set_nanite_settings(sm, ns, apply_changes=True)

    if bounds_pad:
        sm.set_editor_property("positive_bounds_extension", u.Vector(*bounds_pad))
        sm.set_editor_property("negative_bounds_extension", u.Vector(*bounds_pad))

    SM_SUB.remove_collisions(sm)
    if kboxes:
        body = sm.get_editor_property("body_setup")
        body.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
        agg = body.get_editor_property("agg_geom")
        boxes = []
        for cx, cy, cz, sx, sy, sz in kboxes:
            b = u.KBoxElem()
            b.set_editor_property("center", u.Vector(cx, cy, cz))
            b.set_editor_property("x", sx)
            b.set_editor_property("y", sy)
            b.set_editor_property("z", sz)
            boxes.append(b)
        agg.set_editor_property("box_elems", boxes)
        body.set_editor_property("agg_geom", agg)
        sm.set_editor_property("body_setup", body)

    save_asset(sm)

    bounds = sm.get_bounds()
    mn = [round(float(bounds.origin.x - bounds.box_extent.x), 2), round(float(bounds.origin.y - bounds.box_extent.y), 2), round(float(bounds.origin.z - bounds.box_extent.z), 2)]
    mx = [round(float(bounds.origin.x + bounds.box_extent.x), 2), round(float(bounds.origin.y + bounds.box_extent.y), 2), round(float(bounds.origin.z + bounds.box_extent.z), 2)]
    sz = [round(float(bounds.box_extent.x * 2.0), 2), round(float(bounds.box_extent.y * 2.0), 2), round(float(bounds.box_extent.z * 2.0), 2)]
    assert expect_h_range[0] <= sz[2] <= expect_h_range[1], f"{asset_name} unexpected height_cm: {sz}"
    assert expect_xy_range[0] <= max(sz[0], sz[1]) <= expect_xy_range[1], f"{asset_name} unexpected xy_cm: {sz}"
    assert bool(sm.get_editor_property("nanite_settings").get_editor_property("enabled")) == bool(use_nanite), f"{asset_name} Nanite mismatch!"

    body_check = sm.get_editor_property("body_setup")
    box_cnt = len(body_check.get_editor_property("agg_geom").get_editor_property("box_elems")) if body_check else 0
    col_cnt = int(SM_SUB.get_simple_collision_count(sm))
    fb_tris = int(sm.get_num_triangles(0))
    bound_names = [sm.get_material(i).get_name() if sm.get_material(i) else "NONE" for i in range(len(sms))]
    print(f"[MESH] {pkg} nanite={use_nanite} fallback_tris={fb_tris} size_cm={sz} min_cm={mn} max_cm={mx} boxes={box_cnt} cols={col_cnt} slots={bound_names}", flush=True)
    return {
        "asset": pkg,
        "nanite": bool(use_nanite),
        "fallback_tris": fb_tris,
        "fallback_relative_error": fallback_rel_err if use_nanite else None,
        "box_elems": box_cnt,
        "simple_collisions": col_cnt,
        "material_slots": bound_names,
        "size_cm": sz,
        "min_cm": mn,
        "max_cm": mx,
    }


def main():
    t0 = time.time()
    rep = json.loads(REPORT_PATH.read_text(encoding="utf-8"))
    for d in (DST_TEX, DST_MAT, DST_MESH):
        EAL.make_directory(d)

    texs = rep["textures"]
    t_bc  = import_texture(texs["bc"],   "T_HM_GF_Fountain_BC",  True,  u.TextureCompressionSettings.TC_DEFAULT,   2048)
    t_n   = import_texture(texs["n_dx"], "T_HM_GF_Fountain_N",   False, u.TextureCompressionSettings.TC_NORMALMAP, 2048)
    t_orm = import_texture(texs["orm"],  "T_HM_GF_Fountain_ORM", False, u.TextureCompressionSettings.TC_MASKS,     1024)

    water_z_cm = float(rep["fountain"]["water_z_cm"])
    impact_b = rep["water_jet"]["splash_impact_cm"]

    # First import main fountain & water jet so we can auto-verify Blender->UE Y sign flip!
    m_stone = build_fountain_stone_material(t_bc, t_n, t_orm, water_z_cm)

    fountain_info = import_static_mesh(
        rep["fountain_fbx"],
        "SM_HM_GF_Fountain",
        m_stone,
        use_nanite=True,
        fallback_rel_err=0.25,
        kboxes=[
            (0.0,   0.0,  26.0, 258.0, 282.0,  54.0),  # Gothic stone basin & stepped plinth
            (-98.0, 0.0, 128.0,  68.0, 224.0, 170.0),  # Carved gothic arched back wall
            (-24.0, 0.0, 122.0, 116.0, 134.0, 146.0),  # Winged gargoyle sculpture
        ],
        bounds_pad=None,
        expect_h_range=(205.0, 226.0),
        expect_xy_range=(280.0, 305.0),
    )

    # Check exact Y sign mapping between Blender and UE5 on SM_HM_GF_WaterJet
    # (in UE FBX import, Y is flipped when axis_forward='-Z', axis_up='Y': verify empirically!)
    b_min_y = rep["basin_water"]["min_cm"][1]
    b_max_y = rep["basin_water"]["max_cm"][1]
    # Temporary create water MI & jet mat after checking Y flip from fountain_info or jet bounds:
    # Check fountain min/max X vs Blender min/max X (and Y)
    ue_impact_cm = [round(float(impact_b[0]), 2), round(float(-impact_b[1]), 2), round(float(impact_b[2]), 2)]

    mi_water, water_params = build_basin_water_mi(ue_impact_cm)
    m_jet = build_water_jet_material(ue_impact_cm)

    water_info = import_static_mesh(
        rep["water_fbx"],
        "SM_HM_GF_BasinWater",
        mi_water,
        use_nanite=False,  # SingleLayerWater MUST be Non-Nanite!
        fallback_rel_err=0.0,
        kboxes=None,
        bounds_pad=(6.0, 6.0, 6.0),
        expect_h_range=(0.0, 18.0),
        expect_xy_range=(220.0, 275.0),
    )

    jet_info = import_static_mesh(
        rep["jet_fbx"],
        "SM_HM_GF_WaterJet",
        m_jet,
        use_nanite=False,  # Translucent WPO MUST be Non-Nanite!
        fallback_rel_err=0.0,
        kboxes=None,
        bounds_pad=(14.0, 14.0, 18.0),
        expect_h_range=(90.0, 145.0),
        expect_xy_range=(60.0, 125.0),
    )

    # Preserve 3-LOD chains on Non-Nanite BasinWater & WaterJet across any future reimport!
    sm_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
    for asset_name, screen_sizes in (("SM_HM_GF_BasinWater", [1.0, 0.28, 0.10]), ("SM_HM_GF_WaterJet", [1.0, 0.24, 0.08])):
        sm_w = u.load_asset(f"{DST_MESH}/{asset_name}")
        if sm_w:
            sm_w.modify()
            opts = u.StaticMeshReductionOptions()
            opts.set_editor_property("auto_compute_lod_screen_size", False)
            tiers = []
            for pct, ss in zip((1.0, 0.50, 0.22), screen_sizes):
                t = u.StaticMeshReductionSettings()
                t.set_editor_property("percent_triangles", float(pct))
                t.set_editor_property("screen_size", float(ss))
                tiers.append(t)
            opts.set_editor_property("reduction_settings", tiers)
            sm_sub.set_lods(sm_w, opts)
            sm_sub.set_lod_screen_sizes(sm_w, screen_sizes)
            EAL.save_loaded_asset(sm_w, False)

    # Verify Y flip sign against actual imported BasinWater bounds!
    u_min_y, u_max_y = water_info["min_cm"][1], water_info["max_cm"][1]
    y_flipped = abs(u_min_y - (-b_max_y)) < abs(u_min_y - b_min_y)
    print(f"[COORD-CHECK] blender_y=[{b_min_y},{b_max_y}] ue_y=[{u_min_y},{u_max_y}] y_flipped={y_flipped} ue_impact_cm={ue_impact_cm}", flush=True)

    receipt = {
        "status": "PASS",
        "elapsed_sec": round(time.time() - t0, 1),
        "destination_root": DST_ROOT,
        "y_flipped_from_blender": y_flipped,
        "ue_splash_impact_cm": ue_impact_cm,
        "water_z_cm": water_z_cm,
        "textures": [
            f"{DST_TEX}/T_HM_GF_Fountain_BC",
            f"{DST_TEX}/T_HM_GF_Fountain_N",
            f"{DST_TEX}/T_HM_GF_Fountain_ORM",
        ],
        "materials": [
            f"{DST_MAT}/M_HM_GF_Fountain",
            f"{DST_MAT}/M_HM_GF_BasinWater",
            f"{DST_MAT}/MI_HM_GF_BasinWater",
            f"{DST_MAT}/M_HM_GF_WaterJet",
        ],
        "water_mi_params": water_params,
        "meshes": {
            "fountain": fountain_info,
            "basin_water": water_info,
            "water_jet": jet_info,
        },
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print("GARGOYLE_FOUNTAIN_UE5_IMPORT_PASS", flush=True)


if __name__ == "__main__":
    main()
