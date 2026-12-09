"""Headless UE 5.8 Ethereal Blue Crystal Glow Material & VFX Asset Upgrade for Boss 侵蚀骑士·Анна
& Phase 2 Companion 「被侵蚀的左手」.

Creates (+0 MB VRAM, reuses existing 2K quartz normal/fracture/wear maps):
  1. /Game/Monsters/MineZombies/BlueCrystalKnight/Materials/M_BlueCrystalKnight_Crystal
     - UE 5.8 MSM_CLEAR_COAT Dual-Lobe 4-slice Snell-refracted sapphire quartz HLSL
     - Ethereal breathing "悠悠蓝光" inner luminescence + translucent ice-cyan Fresnel crystal ridges
       + subtle upward-traveling arcane energy pulse + dynamic `GlowBoost` parameter
     - Removes spider-specific UV0 BakeMask spots so Anna's crystals look razor-clean & faceted!
  2. /Game/Monsters/MineZombies/BlueCrystalKnight/Materials/M_BlueCrystalKnight_AuraMote
     - Additive Unlit luminous sapphire diamond mote with EyeAdaptationInverse night-exposure safety
       for 1-draw-call UInstancedStaticMeshComponent rising arcane dust & wisps.

Assigns `M_BlueCrystalKnight_Crystal` cleanly across:
  - SK_BlueCrystalKnight (`Anna_BreakableCrystal`, `Anna_LeftArmCrystal`)
  - SK_BlueCrystalSeveredHand (`Anna_LeftArmCrystal`)
  - SM_Anna_SwordCrystalCorruption, SM_Anna_LeftArmStump, SM_Anna_CrystalChunk_01..03
Leaves `M_BlueCrystalSpider_Crystal` 100% untouched (zero impact on OreSpider/Researcher).
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import unreal as u

ROOT = "/Game/Monsters/MineZombies/BlueCrystalKnight"
MAT_DIR = f"{ROOT}/Materials"
SPIDER_TEX = "/Game/Monsters/MineZombies/BlueCrystalOreSpider/Textures"
PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\BlueCrystalKnight\V1_20261208")
PROD_DIR.mkdir(parents=True, exist_ok=True)
RECEIPT_PATH = PROD_DIR / "glow_crystal_upgrade_receipt.json"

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
        raise RuntimeError(f"Failed saving {label}: {asset.get_path_name()}")
    u.log_warning(f"[SAVED] {label} -> {asset.get_path_name()}")


def node(mat, cls, x: int, y: int, **props):
    e = MEL.create_material_expression(mat, cls, x, y)
    for k, v in props.items():
        e.set_editor_property(k, v)
    return e


def wire(src, dst, dst_pin: str = "", src_pin: str = ""):
    MEL.connect_material_expressions(src, src_pin, dst, dst_pin)


KNIGHT_GLOW_CRYSTAL_HLSL = r'''
// Boss Anna Ethereal Glowing Sapphire Quartz (4-Slice Snell Parallax + Breathing "悠悠蓝光" + Fresnel Rim)
// Reuses existing 2K quartz normal/fracture/wear maps (+0 MB VRAM), zero spider-specific UV0 artifacts!
float3 N0 = normalize(N_ws);
float3 V  = normalize(Cam - P);

// Orthonormal tangent basis from world normal & world up
float3 upRef = abs(N0.z) < 0.92 ? float3(0, 0, 1) : float3(1, 0, 0);
float3 T_ws  = normalize(cross(upRef, N0));
float3 B_ws  = normalize(cross(N0, T_ws));

// Triplanar-stable micro crystal coordinates in meters (works seamlessly across Skeletal & Static crystal props!)
float3 wpM = P * 0.01;
float2 uvA = UV0 * 2.4 + float2(0.17, 0.31);

// Snell refraction (IOR = 1.544 quartz) for 4-slice volumetric depth inside crystal body
float3 R_in  = refract(-V, N0, 1.0 / 1.544);
float2 parDir = float2(dot(R_in, T_ws), dot(R_in, B_ws));

float2 u0 = uvA;
float2 u1 = uvA + parDir * 0.055 + float2(0.19,  0.31);
float2 u2 = uvA + parDir * 0.125 + float2(0.37, -0.23);
float2 u3 = uvA + parDir * 0.215 + float2(-0.21, 0.43);

float3 nMicroTS = float3(0, 0, 1);
float veinSurf = 0.2, veinMid = 0.3, veinDeep = 0.25;
float cloudSurf = 0.2, cloudMid = 0.3, cloudDeep = 0.25;
float facetSub = 0.5, scratchN = 0.1, edgeChipN = 0.2, sparkleIn = 0.0;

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
    edgeChipN = saturate(w1.b * 0.70);

    veinSurf  = f0.r;
    veinMid   = f1.r;
    veinDeep  = f2.r * 0.65 + f3.r * 0.45;
    cloudSurf = f0.g;
    cloudMid  = f1.g;
    cloudDeep = saturate(f2.g * 0.58 + f3.g * 0.42);
    facetSub  = lerp(f0.b, f1.b, 0.50);

    float3 N_int   = normalize(N0 + (T_ws * nIn.x + B_ws * nIn.y) * 0.75);
    float tirGlint = pow(saturate(abs(dot(R_in, N_int))), 9.0);
    float flecks   = saturate((f1.b - 0.68) * 3.8) * tirGlint;
    sparkleIn      = saturate(flecks * 0.60 + veinMid * tirGlint * 0.85 + veinDeep * tirGlint * 0.55);
}
#endif

// Crisp crystal surface normal (subtle mineral cleavage + planar facet clarity)
float3 N_fine = normalize(N0 + (T_ws * nMicroTS.x + B_ws * nMicroTS.y) * 0.34);
float NdotV   = saturate(dot(N_fine, V));
float fresnel = pow(1.0 - NdotV, 2.5);
float rimSharp = pow(1.0 - NdotV, 4.0);

// Deep royal sapphire translucent volume albedo
float3 deepCore = CoreDeepColor.rgb * lerp(0.82, 1.18, facetSub);
float3 midBody  = BodyMidColor.rgb  * (0.55 + 0.45 * cloudMid);
float3 iceCyan  = float3(0.24, 0.66, 1.00);
float3 gemCol   = lerp(deepCore, midBody, saturate(0.32 + 0.50 * fresnel + 0.25 * veinDeep));
gemCol += lerp(TipTransColor.rgb, iceCyan, 0.45) * (0.42 * veinMid + 0.28 * veinSurf + 0.22 * cloudDeep);
gemCol += RimSpecTint.rgb * (sparkleIn * 0.42 + edgeChipN * fresnel * 0.26);

// Ethereal Breathing "悠悠蓝光" (3-Channel Optical Luminescence, Eye-Comfort Calibrated!):
//  - Slow vertical arcane breathing wave undulating gently through crystal spires
//  - Deep royal-cerulean inner volume glow (NOT flat neon!)
//  - Luminous ice-cyan Fresnel facet rim & internal refractive fracture veins
float waveZ  = sin(TimeSec * 1.95 - wpM.z * 4.8 + wpM.x * 2.1 + facetSub * 3.14);
float breath = 0.76 + 0.24 * waveZ;
float pulse2 = 0.88 + 0.12 * sin(TimeSec * 3.40 + wpM.y * 5.2 - wpM.z * 2.6);

float3 coreLum = InnerGlowColor.rgb * (0.48 + 0.52 * (1.0 - NdotV * 0.55) + 0.35 * cloudDeep);
float3 veinLum = lerp(InnerGlowColor.rgb, iceCyan, 0.68) * (0.85 * veinMid + 0.55 * veinSurf + 0.95 * sparkleIn);
float3 rimLum  = lerp(float3(0.10, 0.54, 1.00), float3(0.42, 0.86, 1.00), rimSharp) * (0.44 * fresnel + 0.72 * rimSharp);

float3 outEmissive = (coreLum * 0.72 + veinLum * 0.82 + rimLum * 0.96)
                   * breath * pulse2 * EmissiveStrength * max(0.0, GlowBoost);

// Silky-gloss Dual-Lobe MSM_CLEAR_COAT wet sapphire facet polish
float outRough = clamp(BaseRoughness + cloudSurf * 0.14 + scratchN * 0.22 - facetSub * 0.05, 0.18, 0.62);
float outCoat  = 0.72;
float outCoatR = clamp(0.14 + cloudSurf * 0.10, 0.12, 0.28);

OutNormalWS   = N_fine;
OutRough      = outRough;
OutEmissive   = outEmissive;
OutAO         = 1.0;
OutSpecular   = 0.56;
OutClearCoat  = outCoat;
OutClearCoatR = outCoatR;
return saturate(gemCol);
'''


def build_knight_glow_crystal_material():
    mpath = f"{MAT_DIR}/M_BlueCrystalKnight_Crystal"
    mat = EAL.load_asset(mpath) if EAL.does_asset_exist(mpath) else TOOLS.create_asset(
        "M_BlueCrystalKnight_Crystal", MAT_DIR, u.Material, u.MaterialFactoryNew()
    )
    mat.set_editor_property("used_with_skeletal_mesh", True)
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("tangent_space_normal", False)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_CLEAR_COAT)
    mat.set_editor_property("use_material_attributes", True)
    MEL.delete_all_material_expressions(mat)

    e_uv0  = node(mat, u.MaterialExpressionTextureCoordinate, -980, -480, coordinate_index=0)
    e_pos  = node(mat, u.MaterialExpressionWorldPosition, -980, -380)
    e_pos.set_editor_property("world_position_shader_offset", u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    e_cam  = node(mat, u.MaterialExpressionCameraPositionWS, -980, -280)
    e_nrm  = node(mat, u.MaterialExpressionVertexNormalWS, -980, -180)
    e_time = node(mat, u.MaterialExpressionTime, -980, -80)

    vec_params = [
        ("CoreDeepColor",  (0.012, 0.048, 0.185),  40),
        ("BodyMidColor",   (0.032, 0.135, 0.420), 160),
        ("TipTransColor",  (0.095, 0.340, 0.780), 280),
        ("RimSpecTint",    (0.380, 0.740, 1.000), 400),
        ("InnerGlowColor", (0.055, 0.340, 1.000), 520),
    ]
    vec_nodes = {}
    for pname, rgb, py in vec_params:
        vp = node(mat, u.MaterialExpressionVectorParameter, -980, py)
        vp.set_editor_property("parameter_name", pname)
        vp.set_editor_property("default_value", u.LinearColor(rgb[0], rgb[1], rgb[2], 1.0))
        vec_nodes[pname] = vp

    scl_nodes = {}
    for pname, val, py in [("EmissiveStrength", 1.55, 660), ("GlowBoost", 1.0, 740), ("BaseRoughness", 0.24, 820)]:
        sp = node(mat, u.MaterialExpressionScalarParameter, -980, py)
        sp.set_editor_property("parameter_name", pname)
        sp.set_editor_property("default_value", float(val))
        scl_nodes[pname] = sp

    t_cry_n    = must_load(f"{SPIDER_TEX}/T_OreSpider_Crystal_N")
    t_cry_frac = must_load(f"{SPIDER_TEX}/T_OreSpider_Crystal_Fracture")
    t_cry_wear = must_load(f"{SPIDER_TEX}/T_OreSpider_Crystal_Wear")

    to_nrm = node(mat, u.MaterialExpressionTextureObject, -980, 940)
    to_nrm.set_editor_property("texture", t_cry_n)
    to_nrm.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)

    to_frc = node(mat, u.MaterialExpressionTextureObject, -980, 1060)
    to_frc.set_editor_property("texture", t_cry_frac)
    to_frc.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)

    to_wear = node(mat, u.MaterialExpressionTextureObject, -980, 1180)
    to_wear.set_editor_property("texture", t_cry_wear)
    to_wear.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)

    cust = node(mat, u.MaterialExpressionCustom, -320, 80)
    cust.set_editor_property("desc", "BlueCrystalKnight_EtherealSapphireV1")
    cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    cust.set_editor_property("code", KNIGHT_GLOW_CRYSTAL_HLSL)

    in_names = (
        "UV0", "P", "Cam", "N_ws", "TimeSec",
        "CoreDeepColor", "BodyMidColor", "TipTransColor", "RimSpecTint", "InnerGlowColor",
        "EmissiveStrength", "GlowBoost", "BaseRoughness",
        "CryNrm", "CryFrac", "CryWear",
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
    for pname, n in vec_nodes.items():
        wire(n, cust, pname)
    for pname, n in scl_nodes.items():
        wire(n, cust, pname)
    wire(to_nrm,  cust, "CryNrm")
    wire(to_frc,  cust, "CryFrac")
    wire(to_wear, cust, "CryWear")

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
    return mat


def build_aura_mote_material():
    """Soft Additive Unlit sapphire arcane crystal mote material for 1-draw-call rising motes/wisps."""
    mpath = f"{MAT_DIR}/M_BlueCrystalKnight_AuraMote"
    mat = EAL.load_asset(mpath) if EAL.does_asset_exist(mpath) else TOOLS.create_asset(
        "M_BlueCrystalKnight_AuraMote", MAT_DIR, u.Material, u.MaterialFactoryNew()
    )
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    MEL.delete_all_material_expressions(mat)

    e_pos  = node(mat, u.MaterialExpressionWorldPosition, -720, -140)
    e_cam  = node(mat, u.MaterialExpressionCameraPositionWS, -720, -40)
    e_nrm  = node(mat, u.MaterialExpressionVertexNormalWS, -720, 60)
    e_time = node(mat, u.MaterialExpressionTime, -720, 160)
    e_eyeadapt = node(mat, u.MaterialExpressionEyeAdaptationInverse, -720, 260)

    sp_str = node(mat, u.MaterialExpressionScalarParameter, -720, 360)
    sp_str.set_editor_property("parameter_name", "MoteIntensity")
    sp_str.set_editor_property("default_value", 2.4)

    hlsl = r'''
float3 V = normalize(Cam - P);
float3 N = normalize(N_ws);
float facing = saturate(abs(dot(N, V)));
float core = pow(facing, 1.35);
float twinkle = 0.68 + 0.32 * sin(TimeSec * 4.8 + P.x * 0.13 + P.y * 0.17 + P.z * 0.21);
float3 col = lerp(float3(0.08, 0.45, 1.00), float3(0.55, 0.92, 1.00), core);
// Soft exposure guard so night auto-exposure never blows motes into solid white squares
float expGuard = clamp(EyeInv.x, 0.35, 1.65);
return col * (0.45 + 0.85 * core) * twinkle * MoteIntensity * expGuard;
'''
    cust = node(mat, u.MaterialExpressionCustom, -240, 40)
    cust.set_editor_property("desc", "BlueCrystalKnight_AuraMote")
    cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    cust.set_editor_property("code", hlsl)
    inps = []
    for nm in ("P", "Cam", "N_ws", "TimeSec", "EyeInv", "MoteIntensity"):
        ci = u.CustomInput()
        ci.set_editor_property("input_name", nm)
        inps.append(ci)
    cust.set_editor_property("inputs", inps)

    wire(e_pos, cust, "P")
    wire(e_cam, cust, "Cam")
    wire(e_nrm, cust, "N_ws")
    wire(e_time, cust, "TimeSec")
    wire(e_eyeadapt, cust, "EyeInv")
    wire(sp_str, cust, "MoteIntensity")

    c_op = node(mat, u.MaterialExpressionConstant, -180, 260, r=0.82)
    MEL.connect_material_property(cust, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.connect_material_property(c_op, "", u.MaterialProperty.MP_OPACITY)

    MEL.recompile_material(mat)
    save_strict(mat, "M_BlueCrystalKnight_AuraMote")
    return mat


def rebind_skeletal_crystals(sk_path: str, glow_mat) -> list[str]:
    sk = must_load(sk_path)
    mats = list(sk.get_editor_property("materials"))
    rebound = []
    for mslot in mats:
        sname = str(mslot.material_slot_name)
        if "Crystal" in sname:
            mslot.material_interface = glow_mat
            rebound.append(sname)
    sk.set_editor_property("materials", mats)
    save_strict(sk, sk.get_name())
    return rebound


def rebind_static_crystals(sm_path: str, glow_mat) -> list[str]:
    sm = must_load(sm_path)
    smats = list(sm.get_editor_property("static_materials"))
    rebound = []
    for mslot in smats:
        sname = str(mslot.material_slot_name)
        if "Crystal" in sname or (mslot.material_interface and "CrystalSpider_Crystal" in mslot.material_interface.get_path_name()):
            mslot.material_interface = glow_mat
            rebound.append(sname)
    sm.set_editor_property("static_materials", smats)
    save_strict(sm, sm.get_name())
    return rebound


def main():
    m_glow = build_knight_glow_crystal_material()
    m_mote = build_aura_mote_material()

    rebound = {}
    rebound["SK_BlueCrystalKnight"] = rebind_skeletal_crystals(f"{ROOT}/Meshes/SK_BlueCrystalKnight", m_glow)
    rebound["SK_BlueCrystalSeveredHand"] = rebind_skeletal_crystals(f"{ROOT}/SeveredHand/Meshes/SK_BlueCrystalSeveredHand", m_glow)
    for prop_name in (
        "SM_Anna_SwordCrystalCorruption",
        "SM_Anna_LeftArmStump",
        "SM_Anna_CrystalChunk_01",
        "SM_Anna_CrystalChunk_02",
        "SM_Anna_CrystalChunk_03",
    ):
        rebound[prop_name] = rebind_static_crystals(f"{ROOT}/Props/{prop_name}", m_glow)

    receipt = {
        "feature": "BlueCrystalKnight_EtherealGlowCrystal_V1_20261208",
        "materials": {
            "M_BlueCrystalKnight_Crystal": m_glow.get_path_name(),
            "M_BlueCrystalKnight_AuraMote": m_mote.get_path_name(),
        },
        "vram_delta_mb": 0.0,
        "rebound_slots": rebound,
        "timestamp": time.time(),
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log_warning(f"[KNIGHT GLOW CRYSTAL UPGRADE PASS] {json.dumps(rebound)}")


if __name__ == "__main__":
    main()
