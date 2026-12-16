"""UE 5.8 Headless (-NullRHI) Material Authoring for RootseerLord Skill 2 Purple Spore Dust Domain VFX.

Creates & compiles 4 zero-error SM6 materials under AlwaysCook /Game/Monsters/RootseerLord/Materials/:
  1. M_RootseerLord_SporeDomainField   — Translucent Unlit (TwoSided): 30m ground boundary ring + swirling purple
                                         spore-dust floor veins + 1.0s pulse ripple + RevealRadius burst expansion.
  2. M_RootseerLord_SporeDomainCurtain — Translucent Unlit (TwoSided): 30m translucent perimeter spore-mist wall
                                         with soft bottom/top gradient & drifting violet pollen bands.
  3. M_RootseerLord_SporeDomainPlume   — Translucent Unlit (TwoSided, ISM-enabled): soft volumetric-feel billowing
                                         purple spore cloud wisps distributed across the 30m zone in 1 draw call,
                                         with near-camera PixelDepth fade so 1P view inside the cloud stays clean.
  4. M_RootseerLord_SporeDustMote      — Additive Unlit (ISM-enabled): glowing amethyst/lavender floating spore
                                         dust particles (used for both branch-shake shedding & 30m drifting motes).
"""
from __future__ import annotations

import json
import time
from pathlib import Path
import unreal as u

DST_MAT = "/Game/Monsters/RootseerLord/Materials"
BATCH_DIR = Path(r"F:/FPSGAMEData/ArtProduction/RootseerLord/V3_SporeDomain")
BATCH_DIR.mkdir(parents=True, exist_ok=True)
RECEIPT_PATH = BATCH_DIR / "spore_domain_materials_receipt.json"

EAL = u.EditorAssetLibrary
TOOLS = u.AssetToolsHelpers.get_asset_tools()
MEL = u.MaterialEditingLibrary


SPORE_FIELD_HLSL = r'''
// 30m Purple Spore Dust Domain Floor Field & Perimeter Boundary (Translucent Unlit, TwoSided, SM6)
float2 p = UV * 2.0 - 1.0;
float r = length(p);
if (r > 1.0) return float4(0.0, 0.0, 0.0, 0.0);

float ang = atan2(p.y, p.x);
float rev = max(0.02, RevealRadius);
float revealMask = 1.0 - smoothstep(rev - 0.10, rev + 0.015, r);

// Organic swirling spore-dust fBM-like pattern (pure trigonometric interference, zero texture overhead)
float2 q = p * 5.2;
float swirl = sin(q.x * 2.1 + Seconds * 0.65 + sin(q.y * 2.4 - Seconds * 0.45))
            * cos(q.y * 2.3 - Seconds * 0.55 + cos(q.x * 1.9 + Seconds * 0.50));
float swirl2 = sin((q.x + q.y) * 3.4 - Seconds * 0.95) * cos((q.x - q.y) * 3.1 + Seconds * 0.72);
float mist = saturate(0.5 + 0.34 * swirl + 0.24 * swirl2);

// Crisp-yet-organic 30m perimeter boundary ring with drifting wispy edge!
float edgeJitter = 0.014 * sin(ang * 13.0 + Seconds * 1.4) + 0.009 * cos(ang * 23.0 - Seconds * 2.1);
float rEdge = r + edgeJitter;
float outerBand = smoothstep(0.885, 0.962, rEdge) * (1.0 - smoothstep(0.972, 1.00, rEdge));
float coreLine  = exp2(-pow((rEdge - 0.968) / 0.012, 2.0));
float innerVeil = smoothstep(0.70, 0.95, rEdge) * (1.0 - smoothstep(0.965, 1.00, rEdge)) * (0.45 + 0.55 * mist);

// Expanding shock-wave pulse synced with 1.0s SAN/Drunk/Magic tick!
float pR = frac(TickPulse);
float waveRing = exp2(-pow((r - pR * 0.97) / 0.038, 2.0)) * (1.0 - pR * 0.75) * (0.55 + 0.45 * mist);

// Expanding burst wavefront riding RevealRadius during initial 0.85s deployment!
float burstFront = exp2(-pow((r - rev) / 0.045, 2.0)) * (1.0 - smoothstep(0.82, 1.0, rev));

// Subtle smoky dark-violet floor spore dust interior (keeps dungeon stonework & props 100% legible!)
float interiorHaze = (0.08 + 0.16 * mist) * (1.0 - smoothstep(0.84, 0.99, r));

float3 cDeep   = float3(0.16, 0.04, 0.34);
float3 cAmeth  = float3(0.46, 0.12, 0.92);
float3 cBright = float3(0.95, 0.34, 1.75);
float3 cHot    = float3(1.55, 0.72, 2.35);

float3 col = cDeep * (0.60 + 0.50 * mist);
col = lerp(col, cAmeth, saturate(innerVeil * 0.80 + outerBand * 0.72 + waveRing * 0.65));
col += cBright * (coreLine * 0.82 + waveRing * 0.45 + burstFront * 1.05);
col += cHot * (coreLine * 0.32 * (0.7 + 0.3 * sin(ang * 19.0 - Seconds * 3.8)) + burstFront * 0.45);

float alpha = interiorHaze * 0.36 + innerVeil * 0.30 + outerBand * 0.52 + coreLine * 0.68 + waveRing * 0.26 + burstFront * 0.55;
alpha = saturate(alpha) * revealMask * saturate(Opacity);

float expGuard = clamp(InvExposure.x, 0.34, 2.4);
return float4(col * expGuard, alpha);
'''

SPORE_CURTAIN_HLSL = r'''
// 30m Perimeter Billowing Spore Dust Mist Curtain (Translucent Unlit, TwoSided, SM6)
float u = UV.x;
float v = saturate(UV.y);

// Reject cylinder top/bottom caps cleanly so only the vertical perimeter wall renders!
float wallMask = 1.0 - smoothstep(0.55, 0.88, abs(ShadingNormal.z));

// Ultra-soft feathery gradient fading gently upward (zero polygon horizon ridge!)
float vertFade = smoothstep(0.0, 0.14, v) * pow(1.0 - smoothstep(0.14, 0.88, v), 1.85);
float lowDense = pow(1.0 - v, 1.80);

float ang = u * 6.2831853;
float w1 = sin(ang * 11.0 + Seconds * 0.75 + v * 6.4);
float w2 = cos(ang * 19.0 - Seconds * 1.15 + v * 9.2 + w1 * 0.90);
float w3 = sin(ang * 31.0 + Seconds * 1.55 - v * 11.0);
float plume = saturate(0.42 + 0.30 * w1 + 0.24 * w2 + 0.16 * w3);

// Soft shimmer synchronized to 1.0s domain pulse
float pulseGlow = 0.85 + 0.28 * pow(saturate(1.0 - frac(TickPulse)), 2.4);

// Soft fade when player camera passes straight through the 30m boundary curtain
float camFade = smoothstep(65.0, 260.0, DepthCM);

float3 cBase  = float3(0.20, 0.04, 0.42);
float3 cWisp  = float3(0.56, 0.16, 1.15);
float3 cCrest = float3(0.95, 0.40, 1.65);

float3 col = lerp(cBase, cWisp, plume) + cCrest * pow(plume, 3.2) * lowDense * 0.45;
float alpha = wallMask * vertFade * (0.08 + 0.20 * plume * lowDense) * camFade * saturate(Opacity);

float expGuard = clamp(InvExposure.x, 0.34, 2.2);
return float4(col * pulseGlow * expGuard, saturate(alpha));
'''

SPORE_PLUME_HLSL = r'''
// Low-Hugging Atmospheric Smoky-Violet Spore Dust Plumes (Translucent Unlit, TwoSided, ISM-enabled, SM6)
float u = UV.x;
float v = saturate(UV.y);

float ndv = saturate(abs(dot(normalize(ShadingNormal), normalize(ToCamera))));
float fresSoft = pow(ndv, 2.10);
float edgeSoft = smoothstep(0.02, 0.26, v) * pow(1.0 - smoothstep(0.35, 0.96, v), 1.65);

float wA = sin(u * 18.8495 + Seconds * 1.05 + v * 6.2 + PosWS.x * 0.005);
float wB = cos(u * 12.5663 - Seconds * 0.82 - v * 4.8 + PosWS.y * 0.005);
float wC = sin((PosWS.x - PosWS.y) * 0.008 + Seconds * 1.35 + v * 7.5);
float cloud = saturate(0.45 + 0.28 * wA + 0.22 * wB + 0.16 * wC);

// Generous camera-proximity fade so 1P view inside the 30m spore cloud stays atmospheric, moody & zero-clutter!
float camFade = smoothstep(140.0, 480.0, DepthCM);

float3 cShadow = float3(0.14, 0.04, 0.28);
float3 cViolet = float3(0.36, 0.11, 0.72);
float3 cSpore  = float3(0.68, 0.28, 1.18);

float3 col = lerp(cShadow, cViolet, cloud);
col = lerp(col, cSpore, pow(cloud, 2.6) * 0.48);

float alpha = fresSoft * edgeSoft * (0.10 + 0.22 * cloud) * camFade * saturate(Opacity);
float expGuard = clamp(InvExposure.x, 0.34, 2.1);
return float4(col * expGuard, saturate(alpha));
'''

SPORE_MOTE_HLSL = r'''
// Delicate Powdery Violet-Amethyst Spore Dust Grain (Additive Unlit, ISM-enabled, SM6)
float f = saturate(abs(dot(normalize(ShadingNormal), normalize(ToCamera))));
float r2 = 1.0 - f * f;

// Soft feathery Gaussian pollen-dust falloff (zero hard ping-pong orb edges!)
float core = exp2(-r2 * 14.0);
float halo = exp2(-r2 * 4.2) * pow(1.0 - smoothstep(0.35, 0.96, r2), 1.6);

// Twinkling per-world-position bioluminescent spore dust shimmer
float phase = PosWS.x * 0.019 + PosWS.y * 0.027 + PosWS.z * 0.037;
float twinkle = 0.52 + 0.48 * sin(Seconds * 5.2 + phase);

float3 cHalo = float3(0.52, 0.07, 1.35);
float3 cCore = float3(1.65, 0.58, 2.85);
float3 col = (cHalo * halo + cCore * core) * twinkle;

// Near-camera soft fade avoids foreground blobs when drifting past the player's visor
float camFade = smoothstep(32.0, 145.0, DepthCM);
float expGuard = clamp(InvExposure.x, 0.34, 2.3);
return col * max(0.0, Intensity) * camFade * expGuard;
'''


def make_ci(name: str) -> u.CustomInput:
    ci = u.CustomInput()
    ci.set_editor_property("input_name", name)
    return ci


def get_or_create_material(name: str) -> u.Material:
    path = f"{DST_MAT}/{name}"
    EAL.make_directory(DST_MAT)
    if EAL.does_asset_exist(path):
        mat = EAL.load_asset(path)
    else:
        mat = TOOLS.create_asset(name, DST_MAT, u.Material, u.MaterialFactoryNew())
    if not mat:
        raise RuntimeError(f"Failed creating/loading material {path}")
    MEL.delete_all_material_expressions(mat)
    return mat


def wire_inputs(mat: u.Material, custom: u.MaterialExpressionCustom, sources: dict[str, tuple[type, dict]]) -> None:
    custom.set_editor_property("inputs", [make_ci(k) for k in sources.keys()])
    for i, (key, (cls, props)) in enumerate(sources.items()):
        expr = MEL.create_material_expression(mat, cls, -980, 130 * i - 420)
        for pk, pv in props.items():
            expr.set_editor_property(pk, pv)
        if key == "InvExposure":
            white = MEL.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -1260, 130 * i - 420)
            white.set_editor_property("constant", u.LinearColor(1.0, 1.0, 1.0, 1.0))
            if not MEL.connect_material_expressions(white, "", expr, "LightValueInput"):
                raise RuntimeError(f"Failed wiring InvExposure for {mat.get_name()}")
        if not MEL.connect_material_expressions(expr, "", custom, key):
            raise RuntimeError(f"Failed wiring {mat.get_name()}.{key}")


def build_translucent_float4_material(
    name: str,
    hlsl_code: str,
    sources: dict[str, tuple[type, dict]],
    use_ism: bool = False,
) -> str:
    mat = get_or_create_material(name)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("translucency_pass", u.MaterialTranslucencyPass.MTP_AFTER_DOF)
    mat.set_editor_property("two_sided", True)
    if use_ism:
        try:
            mat.set_editor_property("bUsedWithInstancedStaticMeshes", True)
        except Exception:
            try:
                mat.set_editor_property("used_with_instanced_static_meshes", True)
            except Exception:
                pass

    custom = MEL.create_material_expression(mat, u.MaterialExpressionCustom, -420, -40)
    custom.set_editor_property("desc", f"RootseerLord | {name}")
    custom.set_editor_property("code", hlsl_code)
    custom.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT4)
    wire_inputs(mat, custom, sources)

    mask_rgb = MEL.create_material_expression(mat, u.MaterialExpressionComponentMask, -120, -60)
    mask_rgb.set_editor_property("r", True)
    mask_rgb.set_editor_property("g", True)
    mask_rgb.set_editor_property("b", True)
    mask_rgb.set_editor_property("a", False)

    mask_a = MEL.create_material_expression(mat, u.MaterialExpressionComponentMask, -120, 110)
    mask_a.set_editor_property("r", False)
    mask_a.set_editor_property("g", False)
    mask_a.set_editor_property("b", False)
    mask_a.set_editor_property("a", True)

    in_rgb = str(MEL.get_material_expression_input_names(mask_rgb)[0])
    in_a = str(MEL.get_material_expression_input_names(mask_a)[0])
    MEL.connect_material_expressions(custom, "", mask_rgb, in_rgb)
    MEL.connect_material_expressions(custom, "", mask_a, in_a)
    if not MEL.connect_material_property(mask_rgb, "", u.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError(f"Failed wiring EmissiveColor for {name}")
    if not MEL.connect_material_property(mask_a, "", u.MaterialProperty.MP_OPACITY):
        raise RuntimeError(f"Failed wiring Opacity for {name}")

    MEL.recompile_material(mat)
    if not EAL.save_loaded_asset(mat, False):
        raise RuntimeError(f"Failed saving {name}")
    print(f"[UE-SAVED] {name:36s} -> {mat.get_path_name()}", flush=True)
    return mat.get_path_name()


def build_additive_mote_material(name: str, hlsl_code: str) -> str:
    mat = get_or_create_material(name)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", False)
    try:
        mat.set_editor_property("bUsedWithInstancedStaticMeshes", True)
    except Exception:
        try:
            mat.set_editor_property("used_with_instanced_static_meshes", True)
        except Exception:
            pass

    sources = {
        "ShadingNormal": (u.MaterialExpressionPixelNormalWS, {}),
        "ToCamera": (u.MaterialExpressionCameraVectorWS, {}),
        "Seconds": (u.MaterialExpressionTime, {}),
        "PosWS": (u.MaterialExpressionWorldPosition, {}),
        "DepthCM": (u.MaterialExpressionPixelDepth, {}),
        "InvExposure": (u.MaterialExpressionEyeAdaptationInverse, {}),
        "Intensity": (u.MaterialExpressionScalarParameter, {"parameter_name": "Intensity", "default_value": 1.0}),
    }
    custom = MEL.create_material_expression(mat, u.MaterialExpressionCustom, -420, -40)
    custom.set_editor_property("desc", f"RootseerLord | {name}")
    custom.set_editor_property("code", hlsl_code)
    custom.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    wire_inputs(mat, custom, sources)

    if not MEL.connect_material_property(custom, "", u.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError(f"Failed wiring EmissiveColor for {name}")
    op = MEL.create_material_expression(mat, u.MaterialExpressionConstant, -420, 260)
    op.set_editor_property("r", 1.0)
    MEL.connect_material_property(op, "", u.MaterialProperty.MP_OPACITY)

    MEL.recompile_material(mat)
    if not EAL.save_loaded_asset(mat, False):
        raise RuntimeError(f"Failed saving {name}")
    print(f"[UE-SAVED] {name:36s} -> {mat.get_path_name()}", flush=True)
    return mat.get_path_name()


def main() -> None:
    t0 = time.time()
    saved = {
        "M_RootseerLord_SporeDomainField": build_translucent_float4_material(
            "M_RootseerLord_SporeDomainField",
            SPORE_FIELD_HLSL,
            {
                "UV": (u.MaterialExpressionTextureCoordinate, {}),
                "Seconds": (u.MaterialExpressionTime, {}),
                "RevealRadius": (u.MaterialExpressionScalarParameter, {"parameter_name": "RevealRadius", "default_value": 1.0}),
                "TickPulse": (u.MaterialExpressionScalarParameter, {"parameter_name": "TickPulse", "default_value": 0.0}),
                "Opacity": (u.MaterialExpressionScalarParameter, {"parameter_name": "Opacity", "default_value": 0.92}),
                "InvExposure": (u.MaterialExpressionEyeAdaptationInverse, {}),
            },
            use_ism=False,
        ),
        "M_RootseerLord_SporeDomainCurtain": build_translucent_float4_material(
            "M_RootseerLord_SporeDomainCurtain",
            SPORE_CURTAIN_HLSL,
            {
                "UV": (u.MaterialExpressionTextureCoordinate, {}),
                "Seconds": (u.MaterialExpressionTime, {}),
                "ShadingNormal": (u.MaterialExpressionPixelNormalWS, {}),
                "DepthCM": (u.MaterialExpressionPixelDepth, {}),
                "TickPulse": (u.MaterialExpressionScalarParameter, {"parameter_name": "TickPulse", "default_value": 0.0}),
                "Opacity": (u.MaterialExpressionScalarParameter, {"parameter_name": "Opacity", "default_value": 0.85}),
                "InvExposure": (u.MaterialExpressionEyeAdaptationInverse, {}),
            },
            use_ism=False,
        ),
        "M_RootseerLord_SporeDomainPlume": build_translucent_float4_material(
            "M_RootseerLord_SporeDomainPlume",
            SPORE_PLUME_HLSL,
            {
                "UV": (u.MaterialExpressionTextureCoordinate, {}),
                "Seconds": (u.MaterialExpressionTime, {}),
                "ShadingNormal": (u.MaterialExpressionPixelNormalWS, {}),
                "ToCamera": (u.MaterialExpressionCameraVectorWS, {}),
                "PosWS": (u.MaterialExpressionWorldPosition, {}),
                "DepthCM": (u.MaterialExpressionPixelDepth, {}),
                "Opacity": (u.MaterialExpressionScalarParameter, {"parameter_name": "Opacity", "default_value": 0.82}),
                "InvExposure": (u.MaterialExpressionEyeAdaptationInverse, {}),
            },
            use_ism=True,
        ),
        "M_RootseerLord_SporeDustMote": build_additive_mote_material(
            "M_RootseerLord_SporeDustMote",
            SPORE_MOTE_HLSL,
        ),
    }

    receipt = {
        "batch": "RootseerLord_V3_SporeDomainVFX_20261215",
        "elapsed_s": round(time.time() - t0, 2),
        "materials": saved,
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[ROOTSEER-SPORE-MATS] DONE in {receipt['elapsed_s']}s -> {RECEIPT_PATH}", flush=True)


if __name__ == "__main__":
    main()
