"""UE 5.8 Headless (-NullRHI) Material Authoring for Boss 「镜中虚影 (AMirrorPhantomBoss)」:

Creates permanent Always-Cook SM6 materials under /Game/Dungeons/UniversalEvents/EerieMirror/Materials/:
  - M_MirrorPhantom_Shadow     (SM6 Masked + DitherTemporalAA Fresnel edge fade-out:
                                pitch-black void core -> cool smoky ash-grey Fresnel rim glow ->
                                soft misty edge fade at grazing silhouette + DissolveAlpha [0..1]
                                for spawn materialization, weapon swap & death mist dispersal +
                                HitFlash [0..1] combat impact rim pulse; zero extra textures!)
  - M_MirrorPhantom_ShadowHair (SM6 Opaque HairStrands material: pitch-black hair body with subtle
                                cool smoky-grey Fresnel sheen for copied player Groom hairstyles)
"""
from __future__ import annotations

import json
import time
from pathlib import Path
import unreal as u

SRC_DIR = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/UniversalEvents/EerieMirror")
RECEIPT_PATH = SRC_DIR / "ue5_mirror_phantom_materials_receipt.json"
DST_MAT = "/Game/Dungeons/UniversalEvents/EerieMirror/Materials"

lib   = u.EditorAssetLibrary
tools = u.AssetToolsHelpers.get_asset_tools()
ed    = u.MaterialEditingLibrary

# Procedural 3D world-space shadow-smoke Fresnel rim + DitherTemporalAA grazing edge fade & dissolve.
# Returns float4(EmissiveR, EmissiveG, EmissiveB, OpacityAlpha) where OpacityAlpha feeds DitherTemporalAA -> OpacityMask.
SHADOW_PHANTOM_HLSL = r'''
float3 N = normalize(NormalWS);
float3 V = normalize(CameraDirWS);
float ndv = saturate(abs(dot(N, V)));
float fres = 1.0 - ndv;

// Slow upward-drifting 3D world-space shadow smoke turbulence (0 extra texture memory)
float3 p = WorldPos * 0.032 + float3(0.0, 0.0, -TimeVal * 0.95);
float w1 = sin(p.x * 2.1 + cos(p.y * 1.9 + p.z * 1.3)) * 0.5 + 0.5;
float w2 = sin(p.z * 3.4 - p.x * 1.7 + sin(p.y * 2.7 + TimeVal * 0.6)) * 0.5 + 0.5;
float smoke = lerp(w1, w2, 0.52);

// Multi-stage silhouette shading:
//  - Core (ndv > 0.36): pure light-absorbing mirror-void black
//  - Mid-rim (ndv 0.14..0.44): cool smoky grey-silver Fresnel outline so posture & gear read clearly in dark dungeons
//  - Extreme grazing rim (ndv < 0.17): soft translucent grey mist fade-out via DitherTemporalAA!
float rimBand = pow(fres, 2.35) * (0.72 + 0.56 * smoke);
float rimSharp = pow(fres, 4.6) * (0.80 + 0.40 * w2);
float3 greyRimCol = float3(0.26, 0.30, 0.35) * rimBand + float3(0.42, 0.48, 0.56) * rimSharp * 0.65;

// Hit flash pulses the smoky silver-grey silhouette outline cleanly on impact
float flash = saturate(HitFlash);
greyRimCol += float3(0.55, 0.64, 0.74) * pow(fres, 1.55) * flash * 1.25;

// Grazing edge alpha fade (keeps interior 100% solid pitch-black, gently feathers outer ~15% edge into smoky grey mist!)
float edgeAlpha = smoothstep(0.035, 0.22 + 0.08 * smoke, ndv);
edgeAlpha = lerp(0.18, 1.0, edgeAlpha);

// Spawn materialization (1->0) & death dissolution (0->1) with smoky silver-grey edge glow
float diss = saturate(DissolveAlpha);
float dissField = smoke * 0.78 + fres * 0.22;
float dissAlpha = smoothstep(diss - 0.14, diss + 0.08, dissField);
// Bright cool silver-ash edge along the active dissolve frontier
float dissEdge = smoothstep(0.0, 0.12, abs(dissField - diss));
float dissGlow = (1.0 - dissEdge) * smoothstep(0.01, 0.10, diss) * smoothstep(0.99, 0.85, diss);
greyRimCol += float3(0.48, 0.56, 0.65) * dissGlow * 1.45;

// Final opacity alpha fed into DitherTemporalAA (when DissolveAlpha == 0, interior stays 1.0 solid with soft feathered rim!)
float finalAlpha = (diss > 0.002) ? (edgeAlpha * dissAlpha) : edgeAlpha;
// Guarantee full disappearance at DissolveAlpha >= 0.99
finalAlpha *= (1.0 - step(0.99, diss));

return float4(greyRimCol, saturate(finalAlpha));
'''

SHADOW_HAIR_HLSL = r'''
float3 N = normalize(NormalWS);
float3 V = normalize(CameraDirWS);
float fres = 1.0 - saturate(abs(dot(N, V)));
float rim = pow(fres, 2.8);
float3 em = float3(0.22, 0.26, 0.31) * rim + float3(0.45, 0.52, 0.60) * pow(fres, 1.8) * saturate(HitFlash);
return em * (1.0 - saturate(DissolveAlpha));
'''


def make_custom_input(name: str) -> u.CustomInput:
    ci = u.CustomInput()
    ci.set_editor_property("input_name", name)
    return ci


def open_or_create_material(name: str) -> u.Material:
    lib.make_directory(DST_MAT)
    full = f"{DST_MAT}/{name}"
    if lib.does_asset_exist(full):
        mat = u.load_asset(full)
        ed.delete_all_material_expressions(mat)
    else:
        mat = tools.create_asset(name, DST_MAT, u.Material, u.MaterialFactoryNew())
    if not mat:
        raise RuntimeError(f"Failed creating material {full}")
    return mat


def build_shadow_material() -> u.Material:
    mat = open_or_create_material("M_MirrorPhantom_Shadow")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_MASKED)
    mat.set_editor_property("opacity_mask_clip_value", 0.3333)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("used_with_skeletal_mesh", True)
    mat.set_editor_property("used_with_morph_targets", True)
    mat.set_editor_property("used_with_clothing", True)
    mat.set_editor_property("used_with_static_lighting", False)
    mat.set_editor_property("used_with_nanite", False)

    n_wpos = ed.create_material_expression(mat, u.MaterialExpressionWorldPosition, -860, -260)
    n_nrm  = ed.create_material_expression(mat, u.MaterialExpressionPixelNormalWS, -860, -100)
    n_cam  = ed.create_material_expression(mat, u.MaterialExpressionCameraVectorWS, -860, 40)
    n_time = ed.create_material_expression(mat, u.MaterialExpressionTime, -860, 180)

    p_diss = ed.create_material_expression(mat, u.MaterialExpressionScalarParameter, -860, 320)
    p_diss.set_editor_property("parameter_name", "DissolveAlpha")
    p_diss.set_editor_property("default_value", 0.0)

    p_hit = ed.create_material_expression(mat, u.MaterialExpressionScalarParameter, -860, 440)
    p_hit.set_editor_property("parameter_name", "HitFlash")
    p_hit.set_editor_property("default_value", 0.0)

    n_cust = ed.create_material_expression(mat, u.MaterialExpressionCustom, -460, -60)
    n_cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT4)
    n_cust.set_editor_property("description", "MirrorPhantomShadowRim")
    n_cust.set_editor_property("code", SHADOW_PHANTOM_HLSL)
    n_cust.set_editor_property("inputs", [
        make_custom_input("WorldPos"),
        make_custom_input("NormalWS"),
        make_custom_input("CameraDirWS"),
        make_custom_input("TimeVal"),
        make_custom_input("DissolveAlpha"),
        make_custom_input("HitFlash"),
    ])
    ed.connect_material_expressions(n_wpos, "", n_cust, "WorldPos")
    ed.connect_material_expressions(n_nrm, "", n_cust, "NormalWS")
    ed.connect_material_expressions(n_cam, "", n_cust, "CameraDirWS")
    ed.connect_material_expressions(n_time, "", n_cust, "TimeVal")
    ed.connect_material_expressions(p_diss, "", n_cust, "DissolveAlpha")
    ed.connect_material_expressions(p_hit, "", n_cust, "HitFlash")

    m_em = ed.create_material_expression(mat, u.MaterialExpressionComponentMask, -180, -100)
    m_em.set_editor_property("r", True)
    m_em.set_editor_property("g", True)
    m_em.set_editor_property("b", True)
    m_em.set_editor_property("a", False)
    ed.connect_material_expressions(n_cust, "", m_em, "")

    m_op = ed.create_material_expression(mat, u.MaterialExpressionComponentMask, -180, 60)
    m_op.set_editor_property("r", False)
    m_op.set_editor_property("g", False)
    m_op.set_editor_property("b", False)
    m_op.set_editor_property("a", True)
    ed.connect_material_expressions(n_cust, "", m_op, "")

    # Feed alpha through Engine DitherTemporalAA function for buttery-smooth TSR misty grey rim fadeout!
    dither_fn = u.load_asset("/Engine/Functions/Engine_MaterialFunctions02/Utility/DitherTemporalAA")
    if dither_fn:
        n_dith = ed.create_material_expression(mat, u.MaterialExpressionMaterialFunctionCall, 20, 60)
        n_dith.set_material_function(dither_fn)
        ed.connect_material_expressions(m_op, "", n_dith, "Alpha Threshold")
        ed.connect_material_property(n_dith, "", u.MaterialProperty.MP_OPACITY_MASK)
        dither_used = True
    else:
        ed.connect_material_property(m_op, "", u.MaterialProperty.MP_OPACITY_MASK)
        dither_used = False

    # Pitch-black obsidian void BaseColor + matte dark roughness so body core stays deep ink-black
    c_bc = ed.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -180, -320)
    c_bc.set_editor_property("constant", u.LinearColor(0.004, 0.005, 0.006, 1.0))

    c_met = ed.create_material_expression(mat, u.MaterialExpressionConstant, -180, -220)
    c_met.set_editor_property("r", 0.04)

    c_spec = ed.create_material_expression(mat, u.MaterialExpressionConstant, -180, -160)
    c_spec.set_editor_property("r", 0.08)

    c_rough = ed.create_material_expression(mat, u.MaterialExpressionConstant, -180, 220)
    c_rough.set_editor_property("r", 0.86)

    ed.connect_material_property(c_bc, "", u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(c_met, "", u.MaterialProperty.MP_METALLIC)
    ed.connect_material_property(c_spec, "", u.MaterialProperty.MP_SPECULAR)
    ed.connect_material_property(c_rough, "", u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(m_em, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    ed.recompile_material(mat)
    lib.save_loaded_asset(mat, False)
    print(f"[UE-MAT] Saved {DST_MAT}/M_MirrorPhantom_Shadow (Masked, DitherTemporalAA={dither_used}, Skel/Morph/Cloth=True)", flush=True)
    return mat


def build_shadow_hair_material() -> u.Material:
    mat = open_or_create_material("M_MirrorPhantom_ShadowHair")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("used_with_hair_strands", True)
    mat.set_editor_property("used_with_skeletal_mesh", True)
    mat.set_editor_property("used_with_static_lighting", False)

    n_nrm = ed.create_material_expression(mat, u.MaterialExpressionPixelNormalWS, -760, -120)
    n_cam = ed.create_material_expression(mat, u.MaterialExpressionCameraVectorWS, -760, 20)

    p_diss = ed.create_material_expression(mat, u.MaterialExpressionScalarParameter, -760, 160)
    p_diss.set_editor_property("parameter_name", "DissolveAlpha")
    p_diss.set_editor_property("default_value", 0.0)

    p_hit = ed.create_material_expression(mat, u.MaterialExpressionScalarParameter, -760, 280)
    p_hit.set_editor_property("parameter_name", "HitFlash")
    p_hit.set_editor_property("default_value", 0.0)

    n_cust = ed.create_material_expression(mat, u.MaterialExpressionCustom, -420, -40)
    n_cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    n_cust.set_editor_property("description", "MirrorPhantomHairRim")
    n_cust.set_editor_property("code", SHADOW_HAIR_HLSL)
    n_cust.set_editor_property("inputs", [
        make_custom_input("NormalWS"),
        make_custom_input("CameraDirWS"),
        make_custom_input("DissolveAlpha"),
        make_custom_input("HitFlash"),
    ])
    ed.connect_material_expressions(n_nrm, "", n_cust, "NormalWS")
    ed.connect_material_expressions(n_cam, "", n_cust, "CameraDirWS")
    ed.connect_material_expressions(p_diss, "", n_cust, "DissolveAlpha")
    ed.connect_material_expressions(p_hit, "", n_cust, "HitFlash")

    c_bc = ed.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -420, -240)
    c_bc.set_editor_property("constant", u.LinearColor(0.004, 0.005, 0.006, 1.0))

    c_rough = ed.create_material_expression(mat, u.MaterialExpressionConstant, -420, 160)
    c_rough.set_editor_property("r", 0.72)

    ed.connect_material_property(c_bc, "", u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(c_rough, "", u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(n_cust, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    ed.recompile_material(mat)
    lib.save_loaded_asset(mat, False)
    print(f"[UE-MAT] Saved {DST_MAT}/M_MirrorPhantom_ShadowHair (Opaque, HairStrands=True)", flush=True)
    return mat


def main() -> None:
    t0 = time.time()
    build_shadow_material()
    build_shadow_hair_material()
    rec = {
        "created_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "materials": [
            f"{DST_MAT}/M_MirrorPhantom_Shadow",
            f"{DST_MAT}/M_MirrorPhantom_ShadowHair",
        ],
        "elapsed_sec": round(time.time() - t0, 2),
    }
    RECEIPT_PATH.write_text(json.dumps(rec, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[UE-DONE] MirrorPhantom 2/2 SM6 materials saved ({rec['elapsed_sec']}s)", flush=True)


if __name__ == "__main__":
    main()
