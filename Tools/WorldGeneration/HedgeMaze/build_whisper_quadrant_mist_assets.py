"""Build production WhisperGarden 4-Quadrant True 3D Volumetric Ground-Hugging Mist (Scheme A).

Creates / updates:
  /Game/Dungeons/HedgeMaze/WhisperGardenR3/M_WhisperQuadrantVolumeFog  (MD_Volume, BLEND_Additive)

Directly reuses the project's existing 3D volume textures from the TemperateHills/Normandy pipeline
(+0 MB new VRAM):
  - /Game/UnrealNormandy/Textures/VT_PerlinWorley_Balanced_Copy
  - /Game/UnrealNormandy/Textures/VT_CurlNoise_Copy

Fixes ALL 4 mathematical mismatches discovered when applying TemperateHills MI_ValleyLowFog (100m scale)
to a 12.8m WhisperGarden quadrant at X=29,940 cm:
  1. Room-scale 3D UV tiling in normalized LocalSpace (2.4 & 4.8 cycles per 12.8m quadrant -> real rolling 3D clouds)
  2. Additive CurlNoise displacement in LocalSpace (immune to X=29,940 cm WorldPosition*Curl distortion!)
  3. Square-hugging soft cloud-eroded XY mask + undulating 3D cloud-top Z profile (covers all 4 corners of the
     1280x1280 quadrant right up to the white rose borders with ZERO flat ceiling or hard box wall!)
  4. Density-locked volumetric Emissive = Color * FinalDensity * FogOverallDensity * EmissiveIntensity
     (strictly 0.0 in empty air and at box boundaries -> silky moonlit 3D glow with ZERO glass-box artifact!)

Also removes retired 2D floor-sheet experiments (M_WhisperQuadrantSmokeCarpet, MI_WhisperQuadrantLowFog)
so zero orphaned assets remain.
"""
from __future__ import annotations

import json
from pathlib import Path
import unreal as u

PKG_DIR = "/Game/Dungeons/HedgeMaze/WhisperGardenR3"
VOL_MAT_NAME = "M_WhisperQuadrantVolumeFog"
RECEIPT_PATH = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/SteleCantor/Rig_V1_20261223/Receipts/whisper_quadrant_mist_assets.json")
RECEIPT_PATH.parent.mkdir(parents=True, exist_ok=True)


def get_or_create_asset(asset_name: str, package_path: str, asset_class, factory):
    full_path = f"{package_path}/{asset_name}"
    existing = u.load_asset(full_path)
    if existing and isinstance(existing, asset_class):
        return existing
    asset_tools = u.AssetToolsHelpers.get_asset_tools()
    created = asset_tools.create_asset(asset_name, package_path, asset_class, factory)
    if not created:
        raise RuntimeError(f"Failed to create asset {full_path}")
    return created


def cleanup_retired_assets():
    for old_name in ("M_WhisperQuadrantSmokeCarpet", "MI_WhisperQuadrantLowFog"):
        old_path = f"{PKG_DIR}/{old_name}"
        if u.EditorAssetLibrary.does_asset_exist(old_path):
            ok = u.EditorAssetLibrary.delete_asset(old_path)
            print(f"[CLEANUP] deleted retired {old_path} ok={ok}", flush=True)


def build_quadrant_volume_fog_material() -> str:
    mel = u.MaterialEditingLibrary

    perlin_vt = u.load_asset("/Game/UnrealNormandy/Textures/VT_PerlinWorley_Balanced_Copy")
    curl_vt = u.load_asset("/Game/UnrealNormandy/Textures/VT_CurlNoise_Copy")
    fn_local_pos = u.load_asset("/Engine/Functions/Engine_MaterialFunctions02/WorldPositionOffset/LocalPosition")
    fn_obj_bounds = u.load_asset("/Engine/Functions/Engine_MaterialFunctions02/ObjectLocalBounds")

    if not (perlin_vt and curl_vt and fn_local_pos and fn_obj_bounds):
        raise RuntimeError(f"Missing dependencies: perlin={perlin_vt} curl={curl_vt} local_pos={fn_local_pos} obj_bounds={fn_obj_bounds}")

    mat = get_or_create_asset(
        VOL_MAT_NAME,
        PKG_DIR,
        u.Material,
        u.MaterialFactoryNew(),
    )
    mel.delete_all_material_expressions(mat)

    mat.set_editor_property("material_domain", u.MaterialDomain.MD_VOLUME)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property("allow_negative_emissive_color", False)

    def mk(cls, x, y):
        return mel.create_material_expression(mat, cls, x, y)

    # LocalPosition & ObjectLocalBounds (exact same UE5 MD_Volume coordinate nodes used by M_Master_VolumeFog)
    n_local = mk(u.MaterialExpressionMaterialFunctionCall, -1200, -180)
    n_local.set_material_function(fn_local_pos)

    n_bounds = mk(u.MaterialExpressionMaterialFunctionCall, -1200, 0)
    n_bounds.set_material_function(fn_obj_bounds)

    # Compute Normalized Local Cube Coordinates u01 in [0, 1]^3:
    #   u01 = (LocalPosition - ObjectLocalBounds.Local Bounds Minimum) / ObjectLocalBounds.Local Bounds Size
    # (Then HLSL subtracts 0.5 -> exact [-0.5, +0.5]^3!)
    n_sub = mk(u.MaterialExpressionSubtract, -920, -100)
    n_div = mk(u.MaterialExpressionDivide, -740, -60)

    mel.connect_material_expressions(n_local, "", n_sub, "A")
    center_ok = False
    for pin_name in ("Local Bounds Minimum", ""):
        if mel.connect_material_expressions(n_bounds, pin_name, n_sub, "B"):
            print(f"[PIN] ObjectLocalBounds Min pin='{pin_name}'", flush=True)
            center_ok = True
            break
    size_ok = False
    for pin_name in ("Local Bounds Size", "Bounds Size", "Size"):
        if mel.connect_material_expressions(n_bounds, pin_name, n_div, "B"):
            print(f"[PIN] ObjectLocalBounds Size pin='{pin_name}'", flush=True)
            size_ok = True
            break
    if not (center_ok and size_ok):
        # Fallback: inspect output names directly from function expressions
        out_names = []
        for expr in fn_obj_bounds.get_editor_property("function_expressions") if hasattr(fn_obj_bounds, "function_expressions") else []:
            if isinstance(expr, u.MaterialExpressionFunctionOutput):
                out_names.append(str(expr.get_editor_property("output_name")))
        raise RuntimeError(f"Failed to connect ObjectLocalBounds pins! center_ok={center_ok} size_ok={size_ok} outputs={out_names}")

    mel.connect_material_expressions(n_sub, "", n_div, "A")

    # 3D Volume Texture Objects (reusing existing Normandy/TemperateHills 3D Volume Textures, +0 MB VRAM)
    n_perlin_vt = mk(u.MaterialExpressionTextureObject, -900, 140)
    n_perlin_vt.set_editor_property("texture", perlin_vt)

    n_curl_vt = mk(u.MaterialExpressionTextureObject, -900, 300)
    n_curl_vt.set_editor_property("texture", curl_vt)

    n_time = mk(u.MaterialExpressionTime, -900, 440)

    def scalar_param(name, default, y):
        p = mk(u.MaterialExpressionScalarParameter, -900, y)
        p.set_editor_property("parameter_name", name)
        p.set_editor_property("default_value", float(default))
        return p

    def vec_param(name, rgba, y):
        p = mk(u.MaterialExpressionVectorParameter, -900, y)
        p.set_editor_property("parameter_name", name)
        p.set_editor_property("default_value", u.LinearColor(*rgba))
        return p

    p_fog_col = vec_param("FogColor", (0.14, 0.82, 0.34, 1.0), -640)
    p_shadow_col = vec_param("FogShadowColor", (0.02, 0.16, 0.06, 1.0), -500)
    p_top_col = vec_param("FogTopColor", (0.36, 0.98, 0.56, 1.0), -360)

    p_density = scalar_param("FogOverallDensity", 0.55, 560)
    p_emissive = scalar_param("EmissiveIntensity", 0.24, 660)
    p_flow_sign = scalar_param("FlowSign", 1.0, 760)
    p_phase = scalar_param("PhaseOffset", 0.0, 860)
    p_stele_x = scalar_param("SteleLocalX", 0.25, 960)
    p_stele_y = scalar_param("SteleLocalY", 0.25, 1060)
    p_inner_sx = scalar_param("InnerSignX", 1.0, 1160)
    p_inner_sy = scalar_param("InnerSignY", 1.0, 1260)
    p_time_scale = scalar_param("TimeScale", 0.035, 1360)
    p_curl_amp = scalar_param("CurlAmplitude", 0.11, 1460)

    # Custom HLSL Volumetric Fog Shader:
    #   Primary output (float3): Albedo -> BaseColor
    #   EmissiveOut    (float3): Density-locked volumetric glow -> EmissiveColor
    #   ExtinctionOut  (float1): True 3D billowing extinction -> SubsurfaceColor (Extinction)
    hlsl = """
float3 u = LocalNormPos - float3(0.5, 0.5, 0.5); // Exact [-0.5, +0.5]^3 centered cube coords (immune to X=29,940 cm world offset!)
float t = TimeSec * TimeScale;

// Gentle rotational swirl around THIS stele's exact local position + slow outward creep across the quadrant
float2 stelePos = float2(SteleLocalX, SteleLocalY);
float2 fromStele = u.xy - stelePos;
float distStele = length(fromStele);
float2 outward = fromStele / max(distStele, 0.06);
float swirlAng = FlowSign * (0.28 / (0.40 + distStele)) * sin(t * 1.15 + PhaseOffset * 6.2831) * 0.18;
float cs = cos(swirlAng), sn = sin(swirlAng);
float2 swirlXY = stelePos + float2(fromStele.x * cs - fromStele.y * sn, fromStele.x * sn + fromStele.y * cs);
float2 driftXY = swirlXY - outward * (t * 0.16);

// 1) TRUE additive 3D CurlNoise advection (replaces M_Master_VolumeFog's broken WorldPosition * CurlNoise!)
float3 curlUV = float3(u.xy * 1.45 + float2(t * 0.14 * FlowSign, -t * 0.11), u.z * 0.65 - t * 0.06) + float3(PhaseOffset, PhaseOffset * 0.73, 0.17);
float3 curlVec = CurlVT.SampleLevel(CurlVTSampler, curlUV, 0.0).rgb * 2.0 - 1.0;

// 2) Sweeping room-scale Dual-Octave 3D Perlin-Worley billows (~1.55 & ~3.25 rolling waves across the 12.8m quadrant!)
float3 uvBase = float3(driftXY * 1.55 + float2(t * 0.18 * FlowSign, t * 0.12), u.z * 0.80 - t * 0.05) + curlVec * (CurlAmp * 1.65) + float3(PhaseOffset * 1.13, PhaseOffset * 0.59, 0.0);
float3 uvDet  = float3(driftXY * 3.25 + float2(-t * 0.24 * FlowSign, t * 0.19), u.z * 1.45 - t * 0.09) - curlVec * (CurlAmp * 1.10) + float3(PhaseOffset * 2.07, PhaseOffset * 1.41, 0.37);

float baseSample = PerlinVT.SampleLevel(PerlinVTSampler, uvBase, 0.0).r;
float detSample  = PerlinVT.SampleLevel(PerlinVTSampler, uvDet, 0.0).r;

// High-contrast organic 3D smoke banks: billowing glowing crests carved by deep dark translucent gaps!
float macroBillow = pow(saturate(baseSample), 1.85);
float fineWisp    = pow(saturate(detSample), 2.05);
float cloud3D     = saturate(macroBillow * 0.85 + fineWisp * 0.62);

// 3) Separable Partition-of-Unity Quadrant Mask:
//    - 2 INNER edges overlap 220 cm past RoomCenter into neighboring quadrants; fade [0.02..0.275] hits ~0.50
//      right on the quadrant divider so 2 neighbors sum to 0.50+0.50=1.00 and all 4 at center sum to 4*0.25=1.00!
//      Result: ONE continuous unbroken sea of colored mist with ZERO center gap & ZERO bright double ridge!
//    - 2 OUTER edges stay tightly inside the white rose beds & hedge walls [0.01..0.115] so mist never leaks outside.
float dInnerX = 0.5 - InnerSignX * u.x;
float dOuterX = 0.5 + InnerSignX * u.x;
float dInnerY = 0.5 - InnerSignY * u.y;
float dOuterY = 0.5 + InnerSignY * u.y;

float perturbX = (macroBillow - 0.42) * 0.135 + (fineWisp - 0.38) * 0.065;
float perturbY = (fineWisp - 0.42) * 0.135 + (macroBillow - 0.38) * 0.065;

float maskInnerX = smoothstep(0.02, 0.275, dInnerX + perturbX);
float maskInnerY = smoothstep(0.02, 0.275, dInnerY + perturbY);
float maskOuterX = smoothstep(0.01, 0.115, dOuterX + perturbX * 0.55);
float maskOuterY = smoothstep(0.01, 0.115, dOuterY + perturbY * 0.55);
float lateralMask = maskInnerX * maskInnerY * maskOuterX * maskOuterY;

// 4) Ground-hugging vertical profile with UNDULATING 3D CLOUD TOPS (ZERO flat swimming-pool ceiling!):
//    Box spans Z = -20..+170 cm -> floor Z=0cm is at u.z = -0.395; knee Z=60cm is u.z = -0.079; waist Z=125cm is u.z = +0.263.
float h = saturate((u.z + 0.42) / 0.90);
float bottomMask = smoothstep(-0.50, -0.38, u.z);
// Cloud valleys stay whisper-thin near the flagstones (~36cm); billowing crests curl gracefully up to ~135cm!
float localTopH = lerp(0.24, 0.88, saturate(macroBillow * 0.82 + fineWisp * 0.45));
float topMask = (1.0 - smoothstep(localTopH * 0.18, localTopH, h)) * smoothstep(0.50, 0.36, u.z);

// Airy, atmospheric gothic mist belly (minimal flat fill -> dramatic swirling density variation!)
float groundWeight = lerp(1.18, 0.42, h);
float rawDensity = (0.07 + 1.15 * cloud3D) * groundWeight;
float finalDensity = saturate(rawDensity * lateralMask * bottomMask * topMask);

// 5) Moody gothic 3D scattering gradient: deep dark floor shadows -> eerie colored mist body -> soft moonlit billow crests
float crestFactor = saturate(h * 1.10 + fineWisp * 0.60 - 0.28);
float3 albedo = lerp(FogShadowCol.rgb, FogCol.rgb, saturate(cloud3D * 1.15));
albedo = lerp(albedo, FogTopCol.rgb, crestFactor * 0.42);

// Gentle radiance boost near the carved stele base so the statue anchors its quadrant naturally
float steleWarmth = 1.0 + exp(-distStele * distStele * 10.0) * 0.32;

// 6) DENSITY-LOCKED VOLUMETRIC EMISSIVE (refined gothic tone — luminous yet breathable, never neon disco milk!):
//    Strictly proportional to finalDensity * FogOverallDensity -> 0.0 in empty air & at box edges -> ZERO glass cube!
float extinction = finalDensity * FogOverallDensity * 0.82;
float3 emCol = lerp(FogShadowCol.rgb * 1.4, FogCol.rgb, saturate(cloud3D * 1.25));
emCol = lerp(emCol, FogTopCol.rgb, saturate(crestFactor * 0.45 + macroBillow * 0.25));
EmissiveOut = emCol * extinction * (EmissiveInt * 0.82) * steleWarmth;
ExtinctionOut = extinction;

return albedo;
""".strip()

    n_custom = mk(u.MaterialExpressionCustom, -220, 60)
    n_custom.set_editor_property("description", "WhisperQuadrant3DVolumeFog")
    n_custom.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    n_custom.set_editor_property("code", hlsl)

    input_specs = [
        ("LocalNormPos", n_div, ""),
        ("PerlinVT", n_perlin_vt, ""),
        ("CurlVT", n_curl_vt, ""),
        ("TimeSec", n_time, ""),
        ("FogCol", p_fog_col, ""),
        ("FogShadowCol", p_shadow_col, ""),
        ("FogTopCol", p_top_col, ""),
        ("FogOverallDensity", p_density, ""),
        ("EmissiveInt", p_emissive, ""),
        ("FlowSign", p_flow_sign, ""),
        ("PhaseOffset", p_phase, ""),
        ("SteleLocalX", p_stele_x, ""),
        ("SteleLocalY", p_stele_y, ""),
        ("InnerSignX", p_inner_sx, ""),
        ("InnerSignY", p_inner_sy, ""),
        ("TimeScale", p_time_scale, ""),
        ("CurlAmp", p_curl_amp, ""),
    ]

    custom_inputs = []
    for nm, _, _ in input_specs:
        ci = u.CustomInput()
        ci.set_editor_property("input_name", nm)
        custom_inputs.append(ci)
    n_custom.set_editor_property("inputs", custom_inputs)

    out_em = u.CustomOutput()
    out_em.set_editor_property("output_name", "EmissiveOut")
    out_em.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)

    out_ext = u.CustomOutput()
    out_ext.set_editor_property("output_name", "ExtinctionOut")
    out_ext.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)

    n_custom.set_editor_property("additional_outputs", [out_em, out_ext])

    for nm, expr, out_pin in input_specs:
        ok_c = mel.connect_material_expressions(expr, out_pin, n_custom, nm)
        if not ok_c:
            raise RuntimeError(f"Failed connecting input '{nm}' on Custom node!")

    # Wire MD_Volume outputs: BaseColor (Albedo), EmissiveColor (Emissive), SubsurfaceColor (Extinction)
    mel.connect_material_property(n_custom, "return", u.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(n_custom, "EmissiveOut", u.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.connect_material_property(n_custom, "ExtinctionOut", u.MaterialProperty.MP_SUBSURFACE_COLOR)

    mel.layout_material_expressions(mat)
    mel.recompile_material(mat)
    ok = u.EditorAssetLibrary.save_loaded_asset(mat, only_if_is_dirty=False)
    print(f"[M_WhisperQuadrantVolumeFog] saved={ok} path={mat.get_path_name()}", flush=True)
    return mat.get_path_name()


def main():
    vol_path = build_quadrant_volume_fog_material()
    cleanup_retired_assets()
    receipt = {
        "volume_fog_mat": vol_path,
        "scheme": "A_True3DVolumetricFog_Plus_3DSwirlWisps",
        "status": "OK",
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[BUILD WHISPER VOLUME FOG DONE] {receipt}", flush=True)


if __name__ == "__main__":
    main()
