"""Headless UE 5.8 Polish Pass for:
  1. `M_BlueCrystalKnight_Crystal` — Deep Royal-Sapphire Gem Depth + Ethereal Breathing "悠悠蓝光"
     (translucent Fresnel ice-cyan crystal ridges + glowing Snell-refracted internal fault veins,
     eliminating flat baby-blue washout while maintaining rich glowing aura!).
  2. `M_BlueCrystalKnight_AuraMote` — Crisp Luminous Sapphire Arcane Dust Motes.
  3. `A_SeveredHand_Idle` (2.00s / 120f @ 60fps seamless haunted figure-8 float + slow menacing claw pulse),
     `A_SeveredHand_Punch` (1.067s / 64f @ 60fps TRUE inward-curled clenched-fist corkscrew rocket punch!),
     `A_SeveredHand_Death` (0.90s / 54f @ 60fps) — using UE5-verified world-axis -> bone-local curl math
     so ALL 4 fingers curl cleanly INWARD into the palm and the thumb locks across the knuckles!
"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path

import unreal as u

ROOT = "/Game/Monsters/MineZombies/BlueCrystalKnight"
MAT_DIR = f"{ROOT}/Materials"
SPIDER_TEX = "/Game/Monsters/MineZombies/BlueCrystalOreSpider/Textures"
HAND_MESH_PATH = f"{ROOT}/SeveredHand/Meshes/SK_BlueCrystalSeveredHand"
HAND_ANIM_DIR = f"{ROOT}/SeveredHand/Animations"
PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\BlueCrystalKnight\V1_20261208")
RECEIPT_PATH = PROD_DIR / "glow_and_hand_polish_receipt.json"

EAL = u.EditorAssetLibrary
TOOLS = u.AssetToolsHelpers.get_asset_tools()
MEL = u.MaterialEditingLibrary


def must_load(path: str):
    a = u.load_asset(path)
    if not a:
        raise RuntimeError(f"Missing asset: {path}")
    return a


def save_strict(asset, label: str):
    if not EAL.save_loaded_asset(asset, False):
        raise RuntimeError(f"Failed saving {label}")
    u.log_warning(f"[SAVED] {label} -> {asset.get_path_name()}")


def node(mat, cls, x: int, y: int, **props):
    e = MEL.create_material_expression(mat, cls, x, y)
    for k, v in props.items():
        e.set_editor_property(k, v)
    return e


def wire(src, dst, dst_pin: str = "", src_pin: str = ""):
    MEL.connect_material_expressions(src, src_pin, dst, dst_pin)


KNIGHT_GLOW_CRYSTAL_V3_HLSL = r'''
// Boss Anna V3 Geological Mineral-Root-Fusion Sapphire Quartz + Ethereal Breathing "悠悠蓝光"
// Directly reuses BlueCrystalOreSpider / BlueCrystalResearcher's QuarryCavern rock-to-crystal fusion design!
//   VC.r = root_proximity (1=embedded basalt seam -> 0=crystal tip)
//   VC.g = edge_sharpness (0=base -> 1=beveled crown & chisel tip)
//   VC.b = spire_seed     (0..1 per-spire sapphire hue/pulse variance)
//   VC.a = tip_thinness   (0=thick root -> 1=translucent backlit glowing tip)
// Auto-detects default unpainted white VC=(1,1,1,1) on shared volley spikes so they stay pure glowing sapphire!
float3 N0 = normalize(N_ws);
float3 V  = normalize(Cam - P);

float3 upRef = abs(N0.z) < 0.92 ? float3(0, 0, 1) : float3(1, 0, 0);
float3 T_ws  = normalize(cross(upRef, N0));
float3 B_ws  = normalize(cross(N0, T_ws));

float3 wpM = P * 0.01;
float2 uvA = UV0 * 2.4 + float2(0.17, 0.31);
float2 uvRock = UV0 * 1.15;

// Auto-guard: authored crystals have inverse r vs a (r*a <= 0.16); unpainted meshes have VC=(1,1,1,1) -> r*a=1.0!
float hasCustomVC = 1.0 - smoothstep(0.65, 0.90, VC.r * VC.a);
float rootProx  = saturate(VC.r) * hasCustomVC;
float edgeSharp = lerp(0.55, saturate(VC.g), hasCustomVC);
float spireSeed = lerp(0.50, saturate(VC.b), hasCustomVC);
float tipThin   = lerp(0.72, saturate(VC.a), hasCustomVC);

float3 R_in   = refract(-V, N0, 1.0 / 1.544);
float2 parDir = float2(dot(R_in, T_ws), dot(R_in, B_ws));

float2 u0 = uvA;
float2 u1 = uvA + parDir * 0.060 + float2(0.19,  0.31);
float2 u2 = uvA + parDir * 0.135 + float2(0.37, -0.23);
float2 u3 = uvA + parDir * 0.225 + float2(-0.21, 0.43);

float3 nMicroTS = float3(0, 0, 1);
float3 cliffColRaw = float3(0.08, 0.09, 0.10);
float3 cliffNrmTS  = float3(0, 0, 1);
float veinSurf = 0.2, veinMid = 0.3, veinDeep = 0.25;
float cloudSurf = 0.2, cloudMid = 0.3, cloudDeep = 0.25;
float facetSub = 0.5, scratchN = 0.1, grimeN = 0.35, edgeChipN = 0.2, sparkleIn = 0.0;

#if PIXELSHADER && !RAYHITGROUPSHADER
{
    nMicroTS   = UnpackNormalMap(Texture2DSampleGrad(CryNrm, CryNrmSampler, u0, ddx(u0), ddy(u0)));
    float3 nIn = UnpackNormalMap(Texture2DSampleGrad(CryNrm, CryNrmSampler, u1, ddx(u1), ddy(u1)));

    float3 f0 = Texture2DSampleGrad(CryFrac, CryFracSampler, u0, ddx(u0), ddy(u0)).rgb;
    float3 f1 = Texture2DSampleGrad(CryFrac, CryFracSampler, u1, ddx(u1), ddy(u1)).rgb;
    float3 f2 = Texture2DSampleGrad(CryFrac, CryFracSampler, u2, ddx(u2), ddy(u2)).rgb;
    float3 f3 = Texture2DSampleGrad(CryFrac, CryFracSampler, u3, ddx(u3), ddy(u3)).rgb;

    float3 w1 = Texture2DSampleGrad(CryWear, CryWearSampler, uvA * 1.15, ddx(uvA) * 1.15, ddy(uvA) * 1.15).rgb;
    scratchN  = saturate(w1.r * 0.65);
    grimeN    = saturate(w1.g);
    edgeChipN = saturate(w1.b * 0.72);

    cliffColRaw = Texture2DSampleGrad(CliffBC,  CliffBCSampler,  uvRock, ddx(uvRock), ddy(uvRock)).rgb;
    cliffNrmTS  = UnpackNormalMap(Texture2DSampleGrad(CliffNrm, CliffNrmSampler, uvRock, ddx(uvRock), ddy(uvRock)));

    veinSurf  = f0.r;
    veinMid   = f1.r;
    veinDeep  = f2.r * 0.65 + f3.r * 0.45;
    cloudSurf = f0.g;
    cloudMid  = f1.g;
    cloudDeep = saturate(f2.g * 0.58 + f3.g * 0.42);
    facetSub  = lerp(f0.b, f1.b, 0.50);

    float3 N_int   = normalize(N0 + (T_ws * nIn.x + B_ws * nIn.y) * 0.80);
    float tirGlint = pow(saturate(abs(dot(R_in, N_int))), 10.0);
    float flecks   = saturate((f1.b - 0.66) * 4.0) * tirGlint;
    sparkleIn      = saturate(flecks * 0.65 + veinMid * tirGlint * 0.90 + veinDeep * tirGlint * 0.60);
}
#endif

// 1) Organic QuarryCavern Rock-to-Crystal Mineral Collar (1:1 identical language to OreSpider & Researcher!)
float wNoise    = frac(sin(dot(floor(wpM * 28.0) * 0.0357 + wpM * 9.2, float3(12.9898, 78.233, 37.719))) * 43758.5453);
float orgBreak  = (grimeN - 0.46) * 0.28 + (cloudSurf - 0.48) * 0.22 + (wNoise - 0.5) * 0.08;
float rockCrust   = smoothstep(0.56, 0.88, rootProx + orgBreak * 0.48);
float mineralSeam = saturate(smoothstep(0.28, 0.68, rootProx + orgBreak * 0.45) * (1.0 - rockCrust * 0.78) * (0.50 + 0.50 * grimeN));
float dustHaze    = saturate(smoothstep(0.32, 0.90, rootProx) * 0.48 + grimeN * 0.18);

float3 N_cry  = normalize(N0 + (T_ws * nMicroTS.x + B_ws * nMicroTS.y) * 0.42);
float3 N_rock = normalize(N0 + (T_ws * cliffNrmTS.x + B_ws * cliffNrmTS.y) * 0.92);
float3 N_fine = normalize(lerp(N_cry, N_rock, saturate(rockCrust * 0.94 + mineralSeam * 0.36)));

float NdotV    = saturate(dot(N_fine, V));
float fresnel  = pow(1.0 - NdotV, 2.7);
float rimSharp = pow(1.0 - NdotV, 4.3);

// 2) Deep Moody Royal Sapphire Volume -> Translucent Chipped Cyan Ridges -> Exact QuarryCavern HostRock Collar!
float clarityVar = lerp(0.80, 1.22, spireSeed);
float3 deepCore = CoreDeepColor.rgb * lerp(0.75, 1.25, facetSub) * clarityVar;
float3 midBody  = BodyMidColor.rgb  * (0.45 + 0.55 * cloudMid) * clarityVar;
float3 iceCyan  = float3(0.14, 0.58, 1.00);
float3 gemCol   = lerp(deepCore, midBody, saturate(0.20 + 0.52 * fresnel + 0.28 * veinDeep + 0.16 * tipThin));
gemCol += lerp(TipTransColor.rgb, iceCyan, 0.44) * (0.36 * veinMid + 0.22 * veinSurf + 0.18 * cloudDeep) * (0.55 + 0.45 * tipThin);
gemCol += RimSpecTint.rgb * (sparkleIn * 0.46 + edgeChipN * edgeSharp * fresnel * 0.36);

// Cloudy pale-slate frosted mineral seam bridging dark volcanic crust to clean royal sapphire
float3 seamCol = lerp(float3(0.036, 0.048, 0.072), float3(0.085, 0.135, 0.210), cloudSurf * 0.55 + grimeN * 0.45);
gemCol = lerp(gemCol, seamCol, mineralSeam * 0.72);

// Exact 1:1 color-matched QuarryCavern dark volcanic basalt encrustation (identical transform to M_BlueCrystalSpider_HostRock!)
float cliffLuma    = dot(cliffColRaw, float3(0.299, 0.587, 0.114));
float3 hostRockCol = lerp(cliffColRaw, float3(cliffLuma, cliffLuma, cliffLuma), 0.58) * float3(0.46, 0.48, 0.52);
gemCol = lerp(gemCol, hostRockCol, rockCrust * 0.96);

// 3) Ethereal Breathing "悠悠蓝光" — dark & grounded in encrusted roots, glowing vividly up mid-shaft & translucent tips!
float waveZ  = sin(TimeSec * 1.85 - wpM.z * 4.5 + wpM.x * 2.0 + spireSeed * 6.283);
float breath = 0.72 + 0.28 * waveZ;
float pulse2 = 0.86 + 0.14 * sin(TimeSec * 3.20 + wpM.y * 4.8 - wpM.z * 2.2);

float lumMask  = saturate((1.0 - rockCrust * 0.98) * (1.0 - mineralSeam * 0.52) * (0.42 + 0.58 * tipThin));
float3 deepLum = float3(0.018, 0.140, 0.680) * (0.36 + 0.64 * cloudDeep) * (0.55 + 0.45 * (1.0 - NdotV));
float3 veinLum = lerp(InnerGlowColor.rgb, float3(0.32, 0.84, 1.00), 0.54) * (0.95 * pow(veinMid, 1.15) + 0.62 * veinSurf + 1.25 * sparkleIn);
float3 rimLum  = lerp(float3(0.05, 0.36, 1.00), float3(0.35, 0.84, 1.00), rimSharp) * (0.58 * fresnel + 1.22 * rimSharp * (0.55 + 0.45 * edgeSharp));

float3 outEmissive = (deepLum * 0.42 + veinLum * 0.80 + rimLum * 1.12)
                   * lumMask * breath * pulse2 * EmissiveStrength * max(0.0, GlowBoost);

// 4) Dual-Lobe MSM_CLEAR_COAT (matte 0.90 volcanic rock crust -> crisp 0.20 glassy sapphire facets!)
float cryRough = clamp(BaseRoughness + cloudSurf * 0.14 + scratchN * 0.24 - facetSub * 0.05, 0.16, 0.58);
float outRough = lerp(lerp(cryRough, 0.78, mineralSeam * 0.72), 0.90, rockCrust);
float outCoat  = saturate(1.0 - rockCrust * 1.35 - mineralSeam * 0.78) * 0.82;
float outCoatR = clamp(0.11 + cloudSurf * 0.09, 0.10, 0.26);
float outSpec  = lerp(0.62, 0.34, saturate(rockCrust + mineralSeam * 0.55));
float outAO    = clamp(1.0 - rootProx * 0.36 - dustHaze * 0.16, 0.48, 1.0);

OutNormalWS   = N_fine;
OutRough      = outRough;
OutEmissive   = outEmissive;
OutAO         = outAO;
OutSpecular   = outSpec;
OutClearCoat  = outCoat;
OutClearCoatR = outCoatR;
return saturate(gemCol);
'''


def rebuild_glow_materials():
    mpath = f"{MAT_DIR}/M_BlueCrystalKnight_Crystal"
    mat = must_load(mpath)
    mat.set_editor_property("used_with_skeletal_mesh", True)
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("tangent_space_normal", False)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_CLEAR_COAT)
    mat.set_editor_property("use_material_attributes", True)
    MEL.delete_all_material_expressions(mat)

    e_uv0  = node(mat, u.MaterialExpressionTextureCoordinate, -980, -540, coordinate_index=0)
    e_pos  = node(mat, u.MaterialExpressionWorldPosition, -980, -440)
    e_pos.set_editor_property("world_position_shader_offset", u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    e_cam  = node(mat, u.MaterialExpressionCameraPositionWS, -980, -340)
    e_nrm  = node(mat, u.MaterialExpressionVertexNormalWS, -980, -240)
    e_time = node(mat, u.MaterialExpressionTime, -980, -140)
    e_vc   = node(mat, u.MaterialExpressionVertexColor, -980, -40)
    e_vca  = node(mat, u.MaterialExpressionAppendVector, -760, -40)
    wire(e_vc, e_vca, "A", "")
    wire(e_vc, e_vca, "B", "A")

    vec_params = [
        ("CoreDeepColor",  (0.003, 0.015, 0.075),  60),
        ("BodyMidColor",   (0.012, 0.058, 0.245), 180),
        ("TipTransColor",  (0.048, 0.210, 0.620), 300),
        ("RimSpecTint",    (0.320, 0.720, 1.000), 420),
        ("InnerGlowColor", (0.045, 0.340, 1.000), 540),
    ]
    vec_nodes = {}
    for pname, rgb, py in vec_params:
        vp = node(mat, u.MaterialExpressionVectorParameter, -980, py)
        vp.set_editor_property("parameter_name", pname)
        vp.set_editor_property("default_value", u.LinearColor(rgb[0], rgb[1], rgb[2], 1.0))
        vec_nodes[pname] = vp

    scl_nodes = {}
    for pname, val, py in [("EmissiveStrength", 1.18, 680), ("GlowBoost", 1.0, 760), ("BaseRoughness", 0.22, 840)]:
        sp = node(mat, u.MaterialExpressionScalarParameter, -980, py)
        sp.set_editor_property("parameter_name", pname)
        sp.set_editor_property("default_value", float(val))
        scl_nodes[pname] = sp

    t_cry_n    = must_load(f"{SPIDER_TEX}/T_OreSpider_Crystal_N")
    t_cry_frac = must_load(f"{SPIDER_TEX}/T_OreSpider_Crystal_Fracture")
    t_cry_wear = must_load(f"{SPIDER_TEX}/T_OreSpider_Crystal_Wear")
    t_cliff_b  = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/Textures/T_cavern_dark_cliff_B")
    t_cliff_n  = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/Textures/T_cavern_dark_cliff_N")

    to_nrm = node(mat, u.MaterialExpressionTextureObject, -980, 960)
    to_nrm.set_editor_property("texture", t_cry_n)
    to_nrm.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)

    to_frc = node(mat, u.MaterialExpressionTextureObject, -980, 1080)
    to_frc.set_editor_property("texture", t_cry_frac)
    to_frc.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)

    to_wear = node(mat, u.MaterialExpressionTextureObject, -980, 1200)
    to_wear.set_editor_property("texture", t_cry_wear)
    to_wear.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)

    to_cliff_b = node(mat, u.MaterialExpressionTextureObject, -980, 1320)
    to_cliff_b.set_editor_property("texture", t_cliff_b)
    to_cliff_b.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)

    to_cliff_n = node(mat, u.MaterialExpressionTextureObject, -980, 1440)
    to_cliff_n.set_editor_property("texture", t_cliff_n)
    to_cliff_n.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)

    cust = node(mat, u.MaterialExpressionCustom, -320, 80)
    cust.set_editor_property("desc", "BlueCrystalKnight_MineralFusionGlowV3")
    cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    cust.set_editor_property("code", KNIGHT_GLOW_CRYSTAL_V3_HLSL)

    in_names = (
        "UV0", "P", "Cam", "N_ws", "TimeSec", "VC",
        "CoreDeepColor", "BodyMidColor", "TipTransColor", "RimSpecTint", "InnerGlowColor",
        "EmissiveStrength", "GlowBoost", "BaseRoughness",
        "CryNrm", "CryFrac", "CryWear", "CliffBC", "CliffNrm",
    )
    inputs = []
    for nm in in_names:
        ci = u.CustomInput()
        ci.set_editor_property("input_name", nm)
        inputs.append(ci)
    cust.set_editor_property("inputs", inputs)
    outs = []
    for onm, otype in (
        ("OutNormalWS",   u.CustomMaterialOutputType.CMOT_FLOAT3),
        ("OutRough",      u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutEmissive",   u.CustomMaterialOutputType.CMOT_FLOAT3),
        ("OutAO",         u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutSpecular",   u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutClearCoat",  u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutClearCoatR", u.CustomMaterialOutputType.CMOT_FLOAT1),
    ):
        co = u.CustomOutput()
        co.set_editor_property("output_name", onm)
        co.set_editor_property("output_type", otype)
        outs.append(co)
    cust.set_editor_property("additional_outputs", outs)

    wire(e_uv0,  cust, "UV0")
    wire(e_pos,  cust, "P")
    wire(e_cam,  cust, "Cam")
    wire(e_nrm,  cust, "N_ws")
    wire(e_time, cust, "TimeSec")
    wire(e_vca,  cust, "VC")
    for pname, n in vec_nodes.items():
        wire(n, cust, pname)
    for pname, n in scl_nodes.items():
        wire(n, cust, pname)
    wire(to_nrm,     cust, "CryNrm")
    wire(to_frc,     cust, "CryFrac")
    wire(to_wear,    cust, "CryWear")
    wire(to_cliff_b, cust, "CliffBC")
    wire(to_cliff_n, cust, "CliffNrm")

    c_met = node(mat, u.MaterialExpressionConstant, -80, 420, r=0.04)
    mma   = node(mat, u.MaterialExpressionMakeMaterialAttributes, 100, 120)
    wire(cust,  mma, "BaseColor",          "")
    wire(c_met, mma, "Metallic",           "")
    wire(cust,  mma, "Specular",           "OutSpecular")
    wire(cust,  mma, "Roughness",          "OutRough")
    wire(cust,  mma, "EmissiveColor",      "OutEmissive")
    wire(cust,  mma, "Normal",             "OutNormalWS")
    wire(cust,  mma, "AmbientOcclusion",   "OutAO")
    wire(cust,  mma, "ClearCoat",          "OutClearCoat")
    wire(cust,  mma, "ClearCoatRoughness", "OutClearCoatR")
    MEL.connect_material_property(mma, "", u.MaterialProperty.MP_MATERIAL_ATTRIBUTES)
    MEL.recompile_material(mat)
    save_strict(mat, "M_BlueCrystalKnight_Crystal")

    # Boost M_BlueCrystalKnight_AuraMote slightly so floating arcane diamond motes read crisply in both day & dark!
    m_mote = must_load(f"{MAT_DIR}/M_BlueCrystalKnight_AuraMote")
    m_mote.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
    m_mote.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    m_mote.set_editor_property("two_sided", True)
    m_mote.set_editor_property("used_with_instanced_static_meshes", True)
    MEL.delete_all_material_expressions(m_mote)
    ep = node(m_mote, u.MaterialExpressionWorldPosition, -720, -140)
    ec = node(m_mote, u.MaterialExpressionCameraPositionWS, -720, -40)
    en = node(m_mote, u.MaterialExpressionVertexNormalWS, -720, 60)
    et = node(m_mote, u.MaterialExpressionTime, -720, 160)
    ee = node(m_mote, u.MaterialExpressionEyeAdaptationInverse, -720, 260)
    es = node(m_mote, u.MaterialExpressionScalarParameter, -720, 360)
    es.set_editor_property("parameter_name", "MoteIntensity")
    es.set_editor_property("default_value", 3.8)
    hlsl_m = r'''
float3 V = normalize(Cam - P);
float3 N = normalize(N_ws);
float facing = saturate(abs(dot(N, V)));
float core = pow(facing, 1.15);
float twinkle = 0.72 + 0.28 * sin(TimeSec * 4.2 + P.x * 0.13 + P.y * 0.17 + P.z * 0.21);
float3 col = lerp(float3(0.06, 0.44, 1.00), float3(0.45, 0.90, 1.00), core);
float expGuard = clamp(EyeInv.x, 0.42, 1.65);
return col * (0.55 + 0.95 * core) * twinkle * MoteIntensity * expGuard;
'''
    cm = node(m_mote, u.MaterialExpressionCustom, -240, 40)
    cm.set_editor_property("desc", "BlueCrystalKnight_AuraMoteV2")
    cm.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    cm.set_editor_property("code", hlsl_m)
    m_inps = []
    for nm in ("P", "Cam", "N_ws", "TimeSec", "EyeInv", "MoteIntensity"):
        ci = u.CustomInput()
        ci.set_editor_property("input_name", nm)
        m_inps.append(ci)
    cm.set_editor_property("inputs", m_inps)
    wire(ep, cm, "P"); wire(ec, cm, "Cam"); wire(en, cm, "N_ws"); wire(et, cm, "TimeSec"); wire(ee, cm, "EyeInv"); wire(es, cm, "MoteIntensity")
    co = node(m_mote, u.MaterialExpressionConstant, -180, 260, r=0.90)
    MEL.connect_material_property(cm, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.connect_material_property(co, "", u.MaterialProperty.MP_OPACITY)
    MEL.recompile_material(m_mote)
    save_strict(m_mote, "M_BlueCrystalKnight_AuraMote")


def q_mul(q1: u.Quat, q2: u.Quat) -> u.Quat:
    r = u.Quat(
        q1.w * q2.x + q1.x * q2.w + q1.y * q2.z - q1.z * q2.y,
        q1.w * q2.y - q1.x * q2.z + q1.y * q2.w + q1.z * q2.x,
        q1.w * q2.z + q1.x * q2.y - q1.y * q2.x + q1.z * q2.w,
        q1.w * q2.w - q1.x * q2.x - q1.y * q2.y - q1.z * q2.z,
    )
    r.normalize()
    return r


def q_inv(q: u.Quat) -> u.Quat:
    r = u.Quat(-q.x, -q.y, -q.z, q.w)
    r.normalize()
    return r


def q_axis_angle(axis: u.Vector, deg: float) -> u.Quat:
    ax = axis.normal()
    half = math.radians(deg) * 0.5
    s = math.sin(half)
    r = u.Quat(ax.x * s, ax.y * s, ax.z * s, math.cos(half))
    r.normalize()
    return r


def reauthor_severed_hand_anims() -> dict:
    """Re-author A_SeveredHand_{Idle,Punch,Death} with UE5-verified world-to-local inward palm curl!
    Guarantees ALL 4 crystal fingers curl tightly downward into the palm (-Z) and thumb locks over knuckles
    forming a rock-solid fist during Punch, and an eerie breathing spectral claw during Idle!"""
    sk = must_load(HAND_MESH_PATH)
    skel = sk.skeleton

    dm, st = u.GeometryScript_AssetUtils.copy_mesh_from_skeletal_mesh(
        sk, u.DynamicMesh(), u.GeometryScriptCopyMeshFromAssetOptions(), u.GeometryScriptMeshReadLOD()
    )
    if st != u.GeometryScriptOutcomePins.SUCCESS:
        raise RuntimeError("Could not extract bones from SK_BlueCrystalSeveredHand")
    _, binfo = u.GeometryScript_BoneWeights.get_all_bones_info(dm)
    names = [str(b.name) for b in binfo]
    base_local = {str(b.name): (b.local_transform.translation, b.local_transform.rotation, b.local_transform.scale3d) for b in binfo}
    base_world_q = {str(b.name): b.world_transform.rotation for b in binfo}
    root_sx = float(base_local.get("root", (None, None, u.Vector(1, 1, 1)))[2].x)
    dp_div = root_sx if root_sx > 10.0 else 1.0

    # Verify which world rotation axis rotates World +X (finger tip) downward into World -Z (palm!):
    test_q = q_axis_angle(u.Vector(0, 1, 0), 90.0)
    test_v = test_q.rotate_vector(u.Vector(1, 0, 0))
    # If test_v.z < 0, +deg around World +Y curls +X -> -Z! Otherwise flip sign!
    curl_sign = 1.0 if test_v.z < 0.0 else -1.0
    u.log_warning(f"[HAND AXIS VERIFY] rotY(+90)*(1,0,0)=({test_v.x:.2f},{test_v.y:.2f},{test_v.z:.2f}) => curl_sign={curl_sign:+.1f}")

    # Verify thumb inward sweep (+X toward +Y or -Y? Thumb starts at Y=-5.5cm -> inner palm is +Y!)
    # Check rotZ(+90)*(1,0,0):
    test_z = q_axis_angle(u.Vector(0, 0, 1), 90.0).rotate_vector(u.Vector(1, 0, 0))
    # We want thumb to sweep toward +Y (inward toward index/middle palm!)
    thumb_in_sign = 1.0 if test_z.y > 0.0 else -1.0
    u.log_warning(f"[HAND AXIS VERIFY] rotZ(+90)*(1,0,0)=({test_z.x:.2f},{test_z.y:.2f},{test_z.z:.2f}) => thumb_in_sign={thumb_in_sign:+.1f}")

    def world_delta_to_local(bname: str, q_world_delta: u.Quat) -> u.Quat:
        """Convert desired world-space delta rotation into bone `bname`'s local delta:
           q_new_local = q_base_local * (inv(q_world_rest) * q_world_delta * q_world_rest)."""
        qw = base_world_q[bname]
        return q_mul(q_mul(q_inv(qw), q_world_delta), qw)

    def ss(e0: float, e1: float, x: float) -> float:
        t = max(0.0, min(1.0, (x - e0) / max(1e-5, e1 - e0)))
        return t * t * (3.0 - 2.0 * t)

    def s5(e0: float, e1: float, x: float) -> float:
        t = max(0.0, min(1.0, (x - e0) / max(1e-5, e1 - e0)))
        return t * t * t * (10.0 + t * (-15.0 + 6.0 * t))

    def finger_world_curl(bname: str, curl: float, spread_deg: float = 0.0) -> u.Quat:
        """True anatomical inward palm curl + subtle finger adduction (fingers pack tightly into fist!)."""
        # Slight natural finger-fan adduction toward middle finger when clenching into fist
        adduct_map = {"index": 6.0, "middle": 0.0, "ring": -5.0, "pinky": -11.0}
        for fname, add_deg in adduct_map.items():
            if bname.startswith(fname + "_"):
                if bname.endswith("_01"):
                    q_flx = q_axis_angle(u.Vector(0, 1, 0), curl_sign * (18.0 + 74.0 * curl))
                    q_add = q_axis_angle(u.Vector(0, 0, 1), thumb_in_sign * (add_deg * curl + spread_deg * (1.0 - curl)))
                    return q_mul(q_add, q_flx)
                if bname.endswith("_02"):
                    return q_axis_angle(u.Vector(0, 1, 0), curl_sign * (22.0 + 82.0 * curl))
                if bname.endswith("_03"):
                    return q_axis_angle(u.Vector(0, 1, 0), curl_sign * (16.0 + 58.0 * curl))
        if bname == "thumb_01":
            # Sweep thumb INWARD across palm (+Y) and DOWNWARD (-Z) to lock over clenched index/middle knuckles!
            q_in = q_axis_angle(u.Vector(0, 0, 1), thumb_in_sign * (18.0 + 52.0 * curl))
            q_dn = q_axis_angle(u.Vector(0, 1, 0), curl_sign * (10.0 + 38.0 * curl))
            return q_mul(q_in, q_dn)
        if bname == "thumb_02":
            q_in = q_axis_angle(u.Vector(0, 0, 1), thumb_in_sign * (12.0 + 36.0 * curl))
            q_dn = q_axis_angle(u.Vector(0, 1, 0), curl_sign * (12.0 + 44.0 * curl))
            return q_mul(q_in, q_dn)
        if bname == "thumb_03":
            return q_axis_angle(u.Vector(0, 1, 0), curl_sign * (10.0 + 42.0 * curl))
        return u.Quat(0.0, 0.0, 0.0, 1.0)

    def world_euler(roll_x: float, pitch_y: float, yaw_z: float) -> u.Quat:
        qx = q_axis_angle(u.Vector(1, 0, 0), roll_x)
        qy = q_axis_angle(u.Vector(0, 1, 0), pitch_y)
        qz = q_axis_angle(u.Vector(0, 0, 1), yaw_z)
        return q_mul(qz, q_mul(qy, qx))

    def build_clip(clip_name: str, n_frames: int, eval_fn) -> dict:
        cpath = f"{HAND_ANIM_DIR}/{clip_name}"
        if EAL.does_asset_exist(cpath):
            EAL.delete_asset(cpath)
        fac = u.AnimSequenceFactory()
        fac.target_skeleton = skel
        fac.preview_skeletal_mesh = sk
        aseq = TOOLS.create_asset(clip_name, HAND_ANIM_DIR, u.AnimSequence, fac)
        ctl = aseq.get_editor_property("controller")
        ctl.open_bracket(f"Polish_{clip_name}", False)
        try:
            ctl.set_frame_rate(u.FrameRate(60, 1), False)
            ctl.set_number_of_frames(u.FrameNumber(n_frames), False)
            for bname in names:
                ctl.add_bone_curve(bname, False)
                p0, q0, s0 = base_local[bname]
                pos_k, rot_k, scl_k = [], [], []
                prev_q = None
                for f in range(n_frames + 1):
                    u_t = f / float(n_frames)
                    dp_world, q_world_delta = eval_fn(bname, u_t)
                    # Note: arm_core/shard_orbit translations apply directly in parent space (divided by dp_div=100)
                    pos_k.append(u.Vector(p0.x + dp_world.x / dp_div, p0.y + dp_world.y / dp_div, p0.z + dp_world.z / dp_div))
                    dq_loc = world_delta_to_local(bname, q_world_delta)
                    qf = q_mul(q0, dq_loc)
                    if prev_q is not None and (qf.x * prev_q.x + qf.y * prev_q.y + qf.z * prev_q.z + qf.w * prev_q.w) < 0.0:
                        qf = u.Quat(-qf.x, -qf.y, -qf.z, -qf.w)
                    prev_q = qf
                    rot_k.append(qf)
                    scl_k.append(s0)
                ctl.set_bone_track_keys(bname, pos_k, rot_k, scl_k, False)
        finally:
            ctl.close_bracket(False)
        aseq.set_editor_property("enable_root_motion", False)
        aseq.set_editor_property("force_root_lock", True)
        if hasattr(u, "WeaponAnimationAuthoring") and hasattr(u.WeaponAnimationAuthoring, "finalize_authored_animation"):
            u.WeaponAnimationAuthoring.finalize_authored_animation(aseq)
        save_strict(aseq, clip_name)
        return {"path": aseq.get_path_name(), "seconds": round(float(aseq.get_play_length()), 3), "frames": n_frames}

    # 1. Haunted Floating Hover Loop (2.00s = 120f EVEN, smooth figure-8 sway + eerie pulsing spectral claw!)
    def eval_idle(bname: str, u_t: float):
        a = u_t * math.tau
        dp = u.Vector(0.0, 0.0, 0.0)
        qw = u.Quat(0.0, 0.0, 0.0, 1.0)
        if bname == "arm_core":
            dp = u.Vector(3.4 * math.sin(a), 5.2 * math.sin(a), 7.8 * math.sin(a * 2.0) * 0.55 + 4.8 * math.cos(a))
            qw = world_euler(14.0 * math.sin(a), curl_sign * (-10.0 + 7.5 * math.sin(a + 0.6)), 8.0 * math.cos(a))
        elif bname == "wrist":
            qw = world_euler(6.0 * math.cos(a), curl_sign * (12.0 + 9.0 * math.sin(a - 0.5)), 4.0 * math.sin(a))
        elif bname != "root":
            phase_off = 0.0
            if bname.startswith("index"):  phase_off = 0.0
            elif bname.startswith("middle"): phase_off = 0.45
            elif bname.startswith("ring"):   phase_off = 0.90
            elif bname.startswith("pinky"):  phase_off = 1.35
            elif bname.startswith("thumb"):  phase_off = -0.35
            curl = 0.28 + 0.16 * (0.5 + 0.5 * math.sin(a + phase_off))
            qw = finger_world_curl(bname, curl, spread_deg=3.0)
        return dp, qw

    # 2. HEAVY IMPACT Supersonic Corkscrew Punch (1.067s = 64f EVEN):
    #    Deep -38 cm coiled windup + charged vibration tremor (0.22..0.32)
    #    -> BLAZING 6-frame whip launch (+64 cm -> 102 cm total stroke!) + fierce -58°->+28° corkscrew snap
    #    -> Crisp 3-frame hit-stop shock recoil -> sweeping elliptical recovery!
    def eval_punch(bname: str, u_t: float):
        dp = u.Vector(0.0, 0.0, 0.0)
        qw = u.Quat(0.0, 0.0, 0.0, 1.0)
        if u_t < 0.33:
            w = s5(0.0, 0.27, u_t)
            # Charged coil tension shudder right before firing (0.22..0.33)
            charge_t = s5(0.20, 0.33, u_t)
            vib = math.sin(u_t * 145.0) * 1.6 * charge_t
            curl = 0.28 + 0.72 * s5(0.03, 0.24, u_t)
            if bname == "arm_core":
                dp = u.Vector(-38.0 * w + vib * 0.5, 9.5 * w + vib, 13.5 * w + vib * 0.6)
                qw = world_euler(-58.0 * w, curl_sign * (-22.0 * w), -18.0 * w)
            elif bname == "wrist":
                qw = world_euler(0.0, curl_sign * (-16.0 * w), 0.0)
        elif u_t < 0.54:
            # Blazing 6-frame supersonic punch (0.33..0.415) + punchy hit-stop shock tremor (0.415..0.54)!
            p_raw = max(0.0, min(1.0, (u_t - 0.33) / 0.085))
            # Explosive front-loaded acceleration curve (snaps forward like a piston!)
            p = 1.0 - (1.0 - p_raw) ** 3
            curl = 1.0
            hit_shock_x = 0.0
            hit_shock_z = 0.0
            if u_t >= 0.415:
                dt = (u_t - 0.415) / 0.125
                hit_shock_x = math.exp(-3.8 * dt) * math.cos(dt * 26.0) * 3.8
                hit_shock_z = math.exp(-4.2 * dt) * math.sin(dt * 32.0) * 2.2
            if bname == "arm_core":
                dp = u.Vector(-38.0 + 102.0 * p + hit_shock_x, 9.5 * (1.0 - p), 13.5 - 16.5 * p + hit_shock_z)
                qw = world_euler(-58.0 + 86.0 * p, curl_sign * (-22.0 + 28.0 * p), -18.0 + 22.0 * p)
            elif bname == "wrist":
                qw = world_euler(0.0, curl_sign * (-16.0 + 22.0 * p), 0.0)
        else:
            # Dramatic weighted lower-arc follow-through recovery & spectral claw reopen (0.54..1.00)
            r = s5(0.54, 1.0, u_t)
            arc = math.sin(r * math.pi)
            curl = 1.0 - 0.72 * s5(0.62, 0.96, u_t)
            if bname == "arm_core":
                dp = u.Vector(64.0 * (1.0 - r), -11.0 * arc, -3.0 * (1.0 - r) - 10.5 * arc)
                qw = world_euler(28.0 * (1.0 - r), curl_sign * (6.0 * (1.0 - r) - 10.0 * r), 4.0 * (1.0 - r))
            elif bname == "wrist":
                qw = world_euler(0.0, curl_sign * (6.0 * (1.0 - r) + 12.0 * r), 0.0)

        if bname not in ("root", "arm_core", "wrist"):
            qw = finger_world_curl(bname, curl, spread_deg=2.5)
        return dp, qw

    # 3. Sharp Knockback Hit Reaction (0.50s = 30f EVEN):
    #    Crisp -24 cm backward recoil jolt, snapped upward pitch & startled claw splay -> grim recovery!
    def eval_hit(bname: str, u_t: float):
        dp = u.Vector(0.0, 0.0, 0.0)
        qw = u.Quat(0.0, 0.0, 0.0, 1.0)
        # Fast snap back @ 0.16, hold/tremor @ 0.28, resilient recovery @ 1.00
        if u_t < 0.24:
            h = 1.0 - (1.0 - (u_t / 0.24)) ** 2
        else:
            h = 1.0 - s5(0.24, 1.0, u_t)
        jolt = math.sin(u_t * 58.0) * math.exp(-4.5 * u_t) * 2.4
        if bname == "arm_core":
            dp = u.Vector(-24.0 * h, -7.5 * h + jolt, 12.0 * h)
            qw = world_euler(-34.0 * h, curl_sign * (-38.0 * h), -22.0 * h)
        elif bname == "wrist":
            qw = world_euler(12.0 * h, curl_sign * (-26.0 * h), 0.0)
        elif bname != "root":
            # Startled wide-splayed fingers on hit -> regrips into menacing claw!
            curl = max(0.02, 0.30 - 0.28 * h)
            qw = finger_world_curl(bname, curl, spread_deg=12.0 * h + 2.5)
        return dp, qw

    # 4. Looping Dizzy Stagger / Toughness-Break Stun (1.60s = 96f EVEN):
    #    Drooping exhausted -18 cm downward, limp dangling fingers, woozy figure-8 sway & glitch tremor!
    def eval_stagger(bname: str, u_t: float):
        a = u_t * math.tau
        dp = u.Vector(0.0, 0.0, 0.0)
        qw = u.Quat(0.0, 0.0, 0.0, 1.0)
        glitch = math.sin(a * 6.0) * (0.5 + 0.5 * math.sin(a * 2.0)) * 1.6
        if bname == "arm_core":
            dp = u.Vector(-8.0 + 4.0 * math.cos(a), 11.5 * math.sin(a) + glitch, -18.0 + 5.5 * math.sin(a * 2.0))
            qw = world_euler(32.0 * math.sin(a) + 8.0 * math.cos(a * 2.0), curl_sign * (34.0 + 10.0 * math.cos(a)), 18.0 * math.cos(a))
        elif bname == "wrist":
            qw = world_euler(14.0 * math.cos(a), curl_sign * (28.0 + 12.0 * math.sin(a + 0.8)), 8.0 * math.sin(a))
        elif bname != "root":
            # Limp half-curled drooping fingers twitching asynchronously!
            phase = 0.55 if bname.startswith("middle") else (1.1 if bname.startswith("ring") else 0.0)
            curl = 0.44 + 0.12 * math.sin(a * 2.0 + phase)
            qw = finger_world_curl(bname, curl, spread_deg=6.0)
        return dp, qw

    # 5. Dramatic Arcane Destabilization + Tumbling Crash Death (1.00s = 60f EVEN):
    #    0.00..0.32: violent electric overload spasm rising slightly with rigid wide-splayed claw
    #    0.32..1.00: levitation fails -> tumbling corkscrew nose-dive crash (-76 cm) into shatter!
    def eval_death(bname: str, u_t: float):
        dp = u.Vector(0.0, 0.0, 0.0)
        qw = u.Quat(0.0, 0.0, 0.0, 1.0)
        if u_t < 0.34:
            sp = s5(0.0, 0.34, u_t)
            seiz = math.sin(u_t * 95.0) * (2.5 + 3.5 * sp)
            if bname == "arm_core":
                dp = u.Vector(-12.0 * sp + seiz * 0.6, seiz, 14.0 * sp + seiz * 0.4)
                qw = world_euler(-28.0 * sp + seiz * 3.5, curl_sign * (-36.0 * sp), 16.0 * sp)
            elif bname == "wrist":
                qw = world_euler(0.0, curl_sign * (-28.0 * sp), 0.0)
            elif bname != "root":
                qw = finger_world_curl(bname, 0.04, spread_deg=16.0 * sp)
        else:
            f = (u_t - 0.34) / 0.66
            fall = f * f
            curl = 0.04 + 0.62 * s5(0.38, 0.88, u_t)
            if bname == "arm_core":
                dp = u.Vector(-12.0 - 18.0 * f, 10.0 * math.sin(f * math.pi), 14.0 - 90.0 * fall)
                qw = world_euler(-28.0 + 185.0 * fall, curl_sign * (-36.0 + 105.0 * fall), 16.0 - 52.0 * f)
            elif bname == "wrist":
                qw = world_euler(0.0, curl_sign * (-28.0 + 62.0 * fall), 0.0)
            elif bname != "root":
                qw = finger_world_curl(bname, curl, spread_deg=16.0 * (1.0 - f))
        return dp, qw

    return {
        "A_SeveredHand_Idle":    build_clip("A_SeveredHand_Idle",    120, eval_idle),
        "A_SeveredHand_Punch":   build_clip("A_SeveredHand_Punch",    64, eval_punch),
        "A_SeveredHand_Hit":     build_clip("A_SeveredHand_Hit",      30, eval_hit),
        "A_SeveredHand_Stagger": build_clip("A_SeveredHand_Stagger",  96, eval_stagger),
        "A_SeveredHand_Death":   build_clip("A_SeveredHand_Death",    60, eval_death),
    }


def main():
    rebuild_glow_materials()
    anims = reauthor_severed_hand_anims()
    receipt = {
        "feature": "BlueCrystalKnight_GlowV3_MineralFusion_And_5HandAnims_20261208",
        "materials": [f"{MAT_DIR}/M_BlueCrystalKnight_Crystal", f"{MAT_DIR}/M_BlueCrystalKnight_AuraMote"],
        "hand_anims": anims,
        "timestamp": time.time(),
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log_warning(f"[POLISH GLOW V3 & 5 HAND ANIMS PASS] {json.dumps(anims)}")


if __name__ == "__main__":
    main()
