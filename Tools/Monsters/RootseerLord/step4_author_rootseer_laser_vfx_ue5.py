"""UE 5.8 Headless (-NullRHI) Material Authoring for RootseerLord Purple Void-Laser VFX.

Creates & compiles 3 zero-error SM6 Additive Unlit materials under AlwaysCook /Game/Monsters/RootseerLord/Materials/:
  1. M_RootseerLord_VoidLaser   — TwoSided continuous purple-amethyst energy beam with transverse-view
                                  bright lilac-white core (head-on legible!), marching 0.25s shock crests,
                                  helical mycelial-lightning streaks, safe inside-wall attenuation & exposure clamp.
  2. M_RootseerLord_VoidOrb     — Swirling purple-magenta convergence & impact burn core (soft radial Fresnel).
  3. M_RootseerLord_VoidTendril — Tapered electric-violet energy stream material for branch-to-eye Bezier
                                  convergence filaments, helical shaft tendrils, and impact sparks (1 draw call ISM).
"""
from __future__ import annotations

import json
import time
from pathlib import Path
import unreal as u

DST_MAT = "/Game/Monsters/RootseerLord/Materials"
BATCH_DIR = Path(r"F:/FPSGAMEData/ArtProduction/RootseerLord/V2_LaserAndAI")
BATCH_DIR.mkdir(parents=True, exist_ok=True)
RECEIPT_PATH = BATCH_DIR / "laser_vfx_materials_receipt.json"

EAL = u.EditorAssetLibrary
TOOLS = u.AssetToolsHelpers.get_asset_tools()
MEL = u.MaterialEditingLibrary

VOID_LASER_HLSL = r'''
// Continuous Purple Void-Mycelium Laser (TwoSided Additive Unlit, SM6).
// Transverse-view core projection guarantees high legibility from side, oblique, AND head-on player eye height!
float3 axisWS = normalize(AxisWS);
float3 v = normalize(ToCamera);
float3 n = normalize(ShadingNormal);
float3 across = v - axisWS * dot(axisWS, v);
float align = abs(dot(n, across)) * rsqrt(max(1e-6, dot(across, across)));
float r2 = saturate(1.0 - align * align);

float axial = dot(PosWS - CenterWS, axisWS);
// Marching pulse wavefronts (one sharp shock crest every ~210 cm, driven by server FireTime via PulseOffset)
float wave = (axial + PulseOffset) * 0.02992;
float crest = pow(saturate(0.5 + 0.5 * cos(wave)), 95.0);
float trail = pow(saturate(0.5 + 0.5 * cos(wave + 0.36)), 10.0);
float band  = pow(saturate(0.5 + 0.5 * cos(wave)), 8.0);

// Counter-rotating helical mycelial-void energy veins racing down the beam shaft
float swirlA = UV.x * 37.6991 + axial * 0.024 - Seconds * 16.5;
float swirlB = UV.x * 25.1327 - axial * 0.019 - Seconds * 12.0;
float streakA = pow(saturate(0.5 + 0.5 * sin(swirlA + 1.55 * sin(swirlA * 0.5 + Seconds * 5.8))), 5.5);
float streakB = pow(saturate(0.5 + 0.5 * sin(swirlB + 1.25 * cos(swirlB * 0.5 - Seconds * 4.6))), 6.0);
float streak  = saturate(streakA * 0.72 + streakB * 0.45);

float glow  = pow(1.0 - smoothstep(0.24, 0.96, r2), 1.55) * (0.86 + 0.30 * streak + 0.22 * band);
float core  = exp2(-r2 * 10.5);
float spine = exp2(-r2 * 56.0);

// Deep royal-amethyst outer aura -> vibrant electric magenta-violet core -> hot lilac-white spine
float3 cAura   = float3(0.46, 0.04, 1.55);
float3 cPlasma = float3(1.95, 0.22, 4.65);
float3 cSpine  = float3(6.80, 4.20, 9.40);
float3 cBand   = float3(1.30, 0.16, 2.95);
float3 cCrest  = float3(3.15, 0.85, 5.65);
float3 cTrail  = float3(0.62, 0.08, 1.48);

float3 col = cAura * glow + cPlasma * core + cSpine * spine + cBand * band * glow;
col += (cCrest * crest + cTrail * trail) * smoothstep(0.08, 0.52, r2) * (1.0 - smoothstep(0.72, 0.98, r2));

// Soft end-cap integration so neither muzzle nor wall clip looks abrupt
float cap = smoothstep(0.92, 0.995, abs(dot(n, axisWS)));
col = lerp(col, float3(1.15, 0.20, 2.95), cap);

// Inside-wall view (when player is caught directly inside the beam): atmospheric violet plasma without full-screen whiteout
if (Side < 0.0)
{
    float atten = smoothstep(0.05, 0.80, abs(dot(v, axisWS))) * smoothstep(55.0, 180.0, DepthCM);
    col = float3(0.14, 0.015, 0.38) * (0.45 + 0.42 * band + 0.44 * streak);
    col += (float3(0.95, 0.22, 1.85) * crest + float3(0.24, 0.04, 0.56) * trail) * (0.76 + 0.24 * sin(swirlA));
    col *= atten;
}

float expGuard = clamp(InvExposure.x, 0.32, 3.4);
return col * max(0.0, Intensity) * smoothstep(22.0, 115.0, DepthCM) * expGuard;
'''

VOID_ORB_HLSL = r'''
// Swirling Amethyst-Violet Convergence & Impact Core Sphere (Additive Unlit, SM6, zero hard shell edge).
float f = saturate(abs(dot(normalize(ShadingNormal), normalize(ToCamera))));
float r2 = 1.0 - f * f;
float spinA = UV.x * 31.4159 + UV.y * 15.0 - Seconds * 12.5;
float spinB = UV.x * 18.8495 - UV.y * 11.0 + Seconds * 8.4;
float halo = exp2(-r2 * 4.4) * (1.0 - smoothstep(0.66, 1.0, r2));
float arc  = exp2(-260.0 * (r2 - 0.50) * (r2 - 0.50)) * (0.58 + 0.42 * sin(spinA))
           + 0.45 * exp2(-180.0 * (r2 - 0.32) * (r2 - 0.32)) * (0.55 + 0.45 * cos(spinB));

float3 cHalo  = float3(0.75, 0.08, 2.35);
float3 cMid   = float3(2.85, 0.55, 6.20);
float3 cCore  = float3(8.20, 5.40, 10.0);
float3 cArc   = float3(1.55, 0.25, 3.10);

float3 col = cHalo * halo + cMid * exp2(-r2 * 6.8) + cCore * exp2(-r2 * 26.0) + cArc * arc;
float pulse = 0.90 + 0.10 * cos(Seconds * 24.0);
float expGuard = clamp(InvExposure.x, 0.32, 3.2);
return col * pulse * max(0.0, Intensity) * smoothstep(28.0, 132.0, DepthCM) * expGuard;
'''

VOID_TENDRIL_HLSL = r'''
// Silky Electric-Violet Energy Stream / Branch Siphon Filament / Impact Spark (ISM Additive Unlit, SM6).
float u = saturate(UV.x);
float v = saturate(UV.y);
// Silky Gaussian-like taper along both ends and radial silhouette (eliminates jagged white needle look!)
float lenMask = pow(sin(u * 3.14159265), 1.40);
float radMask = pow(sin(v * 3.14159265), 2.15);
float fres = pow(saturate(abs(dot(normalize(ShadingNormal), normalize(ToCamera)))), 1.15);
float flow = 0.72 + 0.28 * sin(u * 25.1327 - Seconds * 22.0 + v * 6.2831);

float3 cEdge = float3(0.48, 0.03, 1.85);
float3 cMid  = float3(1.55, 0.16, 3.95);
float3 cHot  = float3(3.65, 1.35, 6.20);

float hotFactor = pow(lenMask * radMask, 2.4);
float3 col = lerp(cEdge, cMid, saturate(lenMask * 0.88));
col = lerp(col, cHot, hotFactor * 0.55);

float expGuard = clamp(InvExposure.x, 0.32, 2.8);
return col * (lenMask * radMask * (0.38 + 0.62 * fres) * flow * max(0.0, Intensity) * 1.18 * expGuard);
'''


def make_ci(name: str) -> u.CustomInput:
    ci = u.CustomInput()
    ci.set_editor_property("input_name", name)
    return ci


def build_additive_material(name: str, hlsl_code: str, two_sided: bool, is_shaft: bool) -> str:
    path = f"{DST_MAT}/{name}"
    EAL.make_directory(DST_MAT)
    if EAL.does_asset_exist(path):
        mat = EAL.load_asset(path)
    else:
        mat = TOOLS.create_asset(name, DST_MAT, u.Material, u.MaterialFactoryNew())
    if not mat:
        raise RuntimeError(f"Failed creating/loading material {path}")

    MEL.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", two_sided)
    # Allow use on InstancedStaticMeshComponent cleanly (VoidTendril)
    try:
        mat.set_editor_property("bUsedWithInstancedStaticMeshes", True)
    except Exception:
        pass

    sources: dict[str, type] = {
        "ShadingNormal": u.MaterialExpressionPixelNormalWS,
        "ToCamera": u.MaterialExpressionCameraVectorWS,
        "UV": u.MaterialExpressionTextureCoordinate,
        "Seconds": u.MaterialExpressionTime,
        "DepthCM": u.MaterialExpressionPixelDepth,
        "InvExposure": u.MaterialExpressionEyeAdaptationInverse,
        "Intensity": u.MaterialExpressionScalarParameter,
    }
    if is_shaft:
        sources.update({
            "PulseOffset": u.MaterialExpressionScalarParameter,
            "AxisWS": u.MaterialExpressionObjectOrientation,
            "Side": u.MaterialExpressionTwoSidedSign,
            "PosWS": u.MaterialExpressionWorldPosition,
            "CenterWS": u.MaterialExpressionObjectPositionWS,
        })

    custom = MEL.create_material_expression(mat, u.MaterialExpressionCustom, -420, -100)
    custom.set_editor_property("desc", f"RootseerLord | {name}")
    custom.set_editor_property("code", hlsl_code)
    custom.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    custom.set_editor_property("inputs", [make_ci(k) for k in sources.keys()])

    for i, (key, cls) in enumerate(sources.items()):
        expr = MEL.create_material_expression(mat, cls, -960, 140 * i - 420)
        if key == "Intensity":
            expr.set_editor_property("parameter_name", "Intensity")
            expr.set_editor_property("default_value", 1.0)
        elif key == "PulseOffset":
            expr.set_editor_property("parameter_name", "PulseOffset")
            expr.set_editor_property("default_value", 0.0)
        elif key == "InvExposure":
            white = MEL.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -1240, 140 * i - 420)
            white.set_editor_property("constant", u.LinearColor(1.0, 1.0, 1.0, 1.0))
            if not MEL.connect_material_expressions(white, "", expr, "LightValueInput"):
                raise RuntimeError(f"Failed wiring InvExposure for {name}")
        if not MEL.connect_material_expressions(expr, "", custom, key):
            raise RuntimeError(f"Failed wiring {name}.{key}")

    if not MEL.connect_material_property(custom, "", u.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError(f"Failed wiring EmissiveColor for {name}")
    op = MEL.create_material_expression(mat, u.MaterialExpressionConstant, -420, 380)
    op.set_editor_property("r", 1.0)
    MEL.connect_material_property(op, "", u.MaterialProperty.MP_OPACITY)

    MEL.recompile_material(mat)
    if not EAL.save_loaded_asset(mat, False):
        raise RuntimeError(f"Failed saving {path}")
    print(f"[UE-SAVED] {name:32s} -> {mat.get_path_name()}", flush=True)
    return mat.get_path_name()


def main() -> None:
    t0 = time.time()
    saved = {
        "M_RootseerLord_VoidLaser":   build_additive_material("M_RootseerLord_VoidLaser",   VOID_LASER_HLSL,   two_sided=True,  is_shaft=True),
        "M_RootseerLord_VoidOrb":     build_additive_material("M_RootseerLord_VoidOrb",     VOID_ORB_HLSL,     two_sided=False, is_shaft=False),
        "M_RootseerLord_VoidTendril": build_additive_material("M_RootseerLord_VoidTendril", VOID_TENDRIL_HLSL, two_sided=True,  is_shaft=False),
    }
    receipt = {
        "batch": "RootseerLord_V2_LaserVFX_20261215",
        "elapsed_s": round(time.time() - t0, 2),
        "materials": saved,
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[ROOTSEER-LASER-MATS] DONE in {receipt['elapsed_s']}s -> {RECEIPT_PATH}", flush=True)


if __name__ == "__main__":
    main()
