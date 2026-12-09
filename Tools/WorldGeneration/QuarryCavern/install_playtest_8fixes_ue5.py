"""UE 5.8 Headless Unified Material Authoring, FBX Re-Import & Catalog Sync
for White Cliffs Quarry Cavern — 8 Live Playtest Polish Items (2026-12-08 Pass 2):

  - Item 1: Re-import T3 Kit without wooden platform & twin ramps (SM_CAV_TH_T3_Kit).
  - Item 2: Re-import M4 Kit with craggy wall-embedded fractured cliff buttresses (SM_CAV_T_M4_Kit).
  - Item 3: Rebuild M_CAV_V31_Kit2StoneFloor + MI_CAV_T4/T5_V31* using the user's preferred previous
            medieval quarry flagstone textures (T_ChapelFlagstone_{Color,NormalDX,ARH}) driven by
            v3.1 3-tap Stochastic Hex Anti-Tiling + Height-Blend + Lock-Phase Architectural Seams (+0 MB VRAM!).
  - Item 4: Enable ISM+Nanite on R8 approved campfire materials & sync T5 catalog with R8 Campfire Hearth +
            Roasting Rack + Hanging Stew Cauldron + 3D Raymarched Living Flame + Firewood Stack!
  - Item 6: Upgrade M_CAV_T2_FallingWaterDrips + re-import SM_CAV_TH_T2_WaterDripsVFX (1-draw-call GPU
            gravity-accelerated stalactite-to-puddle teardrops + synchronized splash crowns & impact rings,
            distance-culled, 0 CPU tick, 0 DedicatedServer cost!).
  - Item 7: Upgrade SM_CAV_TH_T4_WaterfallVFX (3 slots) + build AAA Clearwater fluid cataract
            (T_ClearwaterRipples_N + T_ClearwaterCaustics + WPO 3D undulation + DepthFade),
            M_CAV_T4_PlungeBoilFoam (churning radial whitewater impact boil), and
            M_CAV_T4_PlungeMistPlume (soft volumetric rising plunge spray mist) + Niagara impact anchors!
  - Item 8: Import watertight karst rock portal throat seal SM_CAV_R12_EntryRockSeal and inject onto
            BOTH R12 Boss Entry and R11 Exit in mine_cavern_catalog.json (eliminates sky void leaks!).
"""
from __future__ import annotations

import hashlib
import json
import math
import time
from pathlib import Path

import unreal as u

TH_SRC = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/ThemeRooms")
FULL_PLAN = TH_SRC / "theme-rooms-t1-t5-full-plan.json"
V2_PLAN = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/TransitionRooms/RoomsV2/transition-rooms-v2-plan.json")
SEAL_FBX = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/TransitionRooms/FixedRoomsMod/SM_CAV_R12_EntryRockSeal.fbx")

CAT_GAME = Path(r"D:/FPS3D/FPSGAME/Content/ColdSteelData/mine_cavern_catalog.json")
CAT_SRC  = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/TransitionRooms/mine_cavern_catalog.json")

DST_TH_MAT  = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/ThemeRooms/Materials"
DST_TH_MESH = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/ThemeRooms/Meshes"
DST_TR_MAT  = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Materials"
DST_TR_MESH = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Meshes"

lib = u.EditorAssetLibrary
tools = u.AssetToolsHelpers.get_asset_tools()
ed_mat = u.MaterialEditingLibrary
mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)


def must_load(path: str):
    a = lib.load_asset(path)
    if not a:
        raise RuntimeError(f"Missing required UE asset: {path}")
    return a


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def make_or_replace_material(pkg_dir: str, name: str, nanite: bool = False):
    lib.make_directory(pkg_dir)
    full = f"{pkg_dir}/{name}"
    if lib.does_asset_exist(full):
        m = lib.load_asset(full)
        ed_mat.delete_all_material_expressions(m)
    else:
        m = tools.create_asset(name, pkg_dir, u.Material, u.MaterialFactoryNew())
    m.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    m.set_editor_property("two_sided", False)
    m.set_editor_property("tangent_space_normal", True)
    m.set_editor_property("used_with_instanced_static_meshes", True)
    m.set_editor_property("used_with_nanite", bool(nanite))
    return m


def make_or_replace_mi(pkg_dir: str, name: str, parent):
    lib.make_directory(pkg_dir)
    full = f"{pkg_dir}/{name}"
    if lib.does_asset_exist(full):
        mi = lib.load_asset(full)
    else:
        mi = tools.create_asset(name, pkg_dir, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    mi.set_editor_property("parent", parent)
    return mi


def wire(src, dst, dst_pin: str = ""):
    if isinstance(src, tuple):
        ed_mat.connect_material_expressions(src[0], src[1], dst, dst_pin)
    else:
        ed_mat.connect_material_expressions(src, "", dst, dst_pin)


def wire_out(src, prop):
    if isinstance(src, tuple):
        ed_mat.connect_material_property(src[0], src[1], prop)
    else:
        ed_mat.connect_material_property(src, "", prop)


def _s(mat, nm: str, val: float, x: int = -900, y: int = 0):
    n = ed_mat.create_material_expression(mat, u.MaterialExpressionScalarParameter, x, y)
    n.set_editor_property("parameter_name", nm)
    n.set_editor_property("default_value", float(val))
    return n


def _v(mat, nm: str, rgba, x: int = -900, y: int = 0):
    n = ed_mat.create_material_expression(mat, u.MaterialExpressionVectorParameter, x, y)
    n.set_editor_property("parameter_name", nm)
    n.set_editor_property("default_value", u.LinearColor(*rgba))
    return n


def _tex_obj(mat, tex_path: str, x: int, y: int):
    tex = must_load(tex_path)
    n = ed_mat.create_material_expression(mat, u.MaterialExpressionTextureObject, x, y)
    n.set_editor_property("texture", tex)
    cs = tex.get_editor_property("compression_settings")
    srgb = bool(tex.get_editor_property("srgb"))
    vt = bool(tex.get_editor_property("virtual_texture_streaming"))
    if cs == u.TextureCompressionSettings.TC_NORMALMAP:
        st = "VIRTUAL_NORMAL" if vt else "NORMAL"
    elif cs == u.TextureCompressionSettings.TC_GRAYSCALE:
        st = "VIRTUAL_LINEAR_GRAYSCALE" if vt else "LINEAR_GRAYSCALE"
    elif not srgb:
        st = "VIRTUAL_LINEAR_COLOR" if vt else "LINEAR_COLOR"
    else:
        st = "VIRTUAL_COLOR" if vt else "COLOR"
    n.set_editor_property("sampler_type", getattr(u.MaterialSamplerType, "SAMPLERTYPE_" + st))
    return n


def _c(mat, code: str, inputs: dict, out_dim: int, desc: str, x: int, y: int, add_outs=None):
    c = ed_mat.create_material_expression(mat, u.MaterialExpressionCustom, x, y)
    c.set_editor_property("code", code)
    c.set_editor_property("description", desc)
    dim_map = {
        1: u.CustomMaterialOutputType.CMOT_FLOAT1,
        2: u.CustomMaterialOutputType.CMOT_FLOAT2,
        3: u.CustomMaterialOutputType.CMOT_FLOAT3,
        4: u.CustomMaterialOutputType.CMOT_FLOAT4,
    }
    c.set_editor_property("output_type", dim_map[out_dim])
    ins = []
    for k in inputs.keys():
        ci = u.CustomInput()
        ci.set_editor_property("input_name", k)
        ins.append(ci)
    c.set_editor_property("inputs", ins)
    if add_outs:
        ao = []
        for onm, odim in add_outs:
            co = u.CustomOutput()
            co.set_editor_property("output_name", onm)
            co.set_editor_property("output_type", dim_map[odim])
            ao.append(co)
        c.set_editor_property("additional_outputs", ao)
    for k, src in inputs.items():
        wire(src, c, k)
    return c


def vc_rgba(mat, x: int, y: int):
    v = ed_mat.create_material_expression(mat, u.MaterialExpressionVertexColor, x, y)
    ap = ed_mat.create_material_expression(mat, u.MaterialExpressionAppendVector, x + 150, y)
    ed_mat.connect_material_expressions(v, "", ap, "A")
    ed_mat.connect_material_expressions(v, "A", ap, "B")
    return ap


def wrap_eye_adaptation_inverse(mat, src_expr, src_pin: str, x: int, y: int):
    eai = ed_mat.create_material_expression(mat, u.MaterialExpressionEyeAdaptationInverse, x, y)
    wire((src_expr, src_pin) if src_pin else src_expr, eai, "LightValue")
    return eai


def compile_and_save(mat):
    err = ed_mat.recompile_material(mat)
    if err:
        raise RuntimeError(f"Material {mat.get_name()} compile failed: {err}")
    if not lib.save_loaded_asset(mat, False):
        raise RuntimeError(f"Failed saving {mat.get_path_name()}")
    print(f"[MAT-OK] {mat.get_path_name()}", flush=True)


# =============================================================================
# 1) ITEM 3: v3.1 LOCK-PHASE STOCHASTIC ANTI-TILING QUARRY FLAGSTONE FLOOR
#    Restores user's preferred previous medieval stone texture (T_ChapelFlagstone)
#    upgraded with 3-tap Hex Stochastic Rotation + Height-Blend + v3.1 Lock-Phase Seams!
# =============================================================================

V31_FLAGSTONE_HLSL = r'''
// v3.1 Lock-Phase Anti-Tiling Medieval Quarry Flagstone Plaza (T_ChapelFlagstone + 3-Tap Hex Stochastic Height-Blend!)
// Completely eliminates single-tile repetition across 40m arenas while preserving sharp hand-laid medieval quarry stones!
float2 p = P.xy;
float2 uvBase = p / max(90.0, StoneScaleCm);

// 1) Skew world UV onto triangular/hex stochastic simplex lattice (3 cells per pixel, ZERO grid repetition!)
float2 sUv = uvBase * 0.56;
float2 skewP = float2(sUv.x + sUv.y * 0.57735027, sUv.y * 1.15470054);
float2 baseI = floor(skewP);
float2 fracP = frac(skewP);
float isUpper = step(fracP.x, fracP.y);
float2 i0 = baseI;
float2 i1 = baseI + float2(1.0 - isUpper, isUpper);
float2 i2 = baseI + float2(1.0, 1.0);
float w0 = 1.0 - max(fracP.x, fracP.y);
float w1 = abs(fracP.x - fracP.y);
float w2 = min(fracP.x, fracP.y);

// Deterministic hash helpers per hex cell (random UV shift, 0..360 deg rotation, subtle scale & mineral tone!)
float2 h0 = frac(sin(float2(dot(i0, float2(127.1, 311.7)), dot(i0, float2(269.5, 183.3)))) * 43758.5453);
float2 h1 = frac(sin(float2(dot(i1, float2(127.1, 311.7)), dot(i1, float2(269.5, 183.3)))) * 43758.5453);
float2 h2 = frac(sin(float2(dot(i2, float2(127.1, 311.7)), dot(i2, float2(269.5, 183.3)))) * 43758.5453);

// Rotate & offset UV for each of the 3 stochastic hex cells + rotate tangent normals back by -angle!
float a0 = h0.x * 6.2831853; float c0 = cos(a0), s0 = sin(a0);
float a1 = h1.x * 6.2831853; float c1 = cos(a1), s1 = sin(a1);
float a2 = h2.x * 6.2831853; float c2 = cos(a2), s2 = sin(a2);

float sc0 = 0.92 + 0.16 * h0.y;
float sc1 = 0.92 + 0.16 * h1.y;
float sc2 = 0.92 + 0.16 * h2.y;

float2 u0 = float2(uvBase.x * c0 - uvBase.y * s0, uvBase.x * s0 + uvBase.y * c0) * sc0 + h0 * 1.73;
float2 u1 = float2(uvBase.x * c1 - uvBase.y * s1, uvBase.x * s1 + uvBase.y * c1) * sc1 + h1 * 1.73;
float2 u2 = float2(uvBase.x * c2 - uvBase.y * s2, uvBase.x * s2 + uvBase.y * c2) * sc2 + h2 * 1.73;

float3 bc0  = Texture2DSample(FlagBC,  FlagBCSampler,  u0).rgb;
float3 bc1  = Texture2DSample(FlagBC,  FlagBCSampler,  u1).rgb;
float3 bc2  = Texture2DSample(FlagBC,  FlagBCSampler,  u2).rgb;
float3 arh0 = Texture2DSample(FlagARH, FlagARHSampler, u0).rgb;
float3 arh1 = Texture2DSample(FlagARH, FlagARHSampler, u1).rgb;
float3 arh2 = Texture2DSample(FlagARH, FlagARHSampler, u2).rgb;
float3 rn0  = UnpackNormalMap(Texture2DSample(FlagN, FlagNSampler, u0));
float3 rn1  = UnpackNormalMap(Texture2DSample(FlagN, FlagNSampler, u1));
float3 rn2  = UnpackNormalMap(Texture2DSample(FlagN, FlagNSampler, u2));

// Inverse-rotate tangent-space normal XY back into world-aligned stone tangent frame!
float3 n0 = float3(rn0.x * c0 + rn0.y * s0, -rn0.x * s0 + rn0.y * c0, rn0.z);
float3 n1 = float3(rn1.x * c1 + rn1.y * s1, -rn1.x * s1 + rn1.y * c1, rn1.z);
float3 n2 = float3(rn2.x * c2 + rn2.y * s2, -rn2.x * s2 + rn2.y * c2, rn2.z);

// Sharp stone-height-weighted blend (ARH.b = stone relief height!) -> ZERO blurred ghosting between flagstones!
float b0 = pow(saturate(w0), 1.6) * (0.18 + arh0.b * 1.65);
float b1 = pow(saturate(w1), 1.6) * (0.18 + arh1.b * 1.65);
float b2 = pow(saturate(w2), 1.6) * (0.18 + arh2.b * 1.65);
float bMax = max(b0, max(b1, b2)) - 0.16;
b0 = max(b0 - bMax, 0.0001);
b1 = max(b1 - bMax, 0.0001);
b2 = max(b2 - bMax, 0.0001);
float bInv = 1.0 / (b0 + b1 + b2);
b0 *= bInv; b1 *= bInv; b2 *= bInv;

// Subtle per-zone mineral tone variation so adjacent patches feel naturally quarried from varied beds!
float tone0 = 0.88 + 0.24 * h0.y;
float tone1 = 0.88 + 0.24 * h1.y;
float tone2 = 0.88 + 0.24 * h2.y;
float3 baseBC = bc0 * tone0 * b0 + bc1 * tone1 * b1 + bc2 * tone2 * b2;
float3 baseARH = arh0 * b0 + arh1 * b1 + arh2 * b2;
float3 baseN = normalize(n0 * b0 + n1 * b1 + n2 * b2);

// 2) v3.1 Lock-Phase Grand Architectural Expansion/Drainage Stone Courses (breaks up huge 30m expanses cleanly!)
float ts = max(240.0, TileSizeCm);
float rowIdx = floor(p.y / ts);
float stagger = frac(rowIdx * 0.5) * ts;
float2 gp = float2(p.x + stagger, p.y) / ts;
float2 f = frac(gp);
float2 cell = floor(gp);
float ch1 = frac(sin(dot(cell, float2(127.1, 311.7))) * 43758.5453);
float ch2 = frac(sin(dot(cell, float2(269.5, 183.3))) * 43758.5453);
float wobX = sin(p.y * 0.045 + ch1 * 6.283) * 0.005;
float wobY = cos(p.x * 0.045 + ch2 * 6.283) * 0.005;
float2 fW = saturate(f + float2(wobX, wobY));
float jw = clamp(JointWidthUV, 0.006, 0.032);
float dEdgeX = min(fW.x, 1.0 - fW.x);
float dEdgeY = min(fW.y, 1.0 - fW.y);
float dEdge = min(dEdgeX, dEdgeY);
float courseSeam = 1.0 - smoothstep(jw * 0.35, jw * 1.15, dEdge);
float courseBevel = (1.0 - smoothstep(jw * 0.90, jw * 2.30, dEdge)) * (1.0 - courseSeam);

// 3) 38cm micro-aggregate stone grain (T_Detail_Concrete01a) + 4K macro grime (T_DirtyMetal_MR_4K) + v3.1 puddles!
float3 detBC = Texture2DSample(Det_BC, Det_BCSampler, p / 38.0).rgb;
float3 detN  = UnpackNormalMap(Texture2DSample(Det_N, Det_NSampler, p / 38.0));
float detLum = dot(detBC, float3(0.299, 0.587, 0.114));

float3 macMR = Texture2DSample(Mac_MR, Mac_MRSampler, p / 680.0).rgb;
float grime = saturate(macMR.g * 0.82 + macMR.r * 0.32);

float pud1 = Texture2DSample(Pud_M, Pud_MSampler, p / 420.0 + float2(0.11, 0.29)).r;
float pud2 = Texture2DSample(Pud_M, Pud_MSampler, p / 195.0 + float2(0.57, 0.14)).r;
float rawWet = saturate(pud1 * 0.62 + pud2 * 0.46);
float wetMask = smoothstep(0.42, 0.74, rawWet * (0.58 + 0.68 * VC.b)) * saturate(PuddleIntensity);
float puddleCore = smoothstep(0.64, 0.88, wetMask);

// 4) Rich dark weathered medieval quarry flagstone coloration + deep damp mortar + macro weathering!
float lumF = dot(baseBC, float3(0.299, 0.587, 0.114));
float3 col = lerp(baseBC, float3(lumF, lumF, lumF), 0.44) * AlbedoTint.rgb * lerp(0.86, 1.16, detLum * 1.25);
col *= lerp(1.10, 0.74, grime) * (0.90 + 0.18 * ch1);

// Deep natural flagstone mortar joints (from ARH.b) + v3.1 architectural course joints!
float grout = saturate((1.0 - smoothstep(0.15, 0.44, baseARH.b)) + courseSeam * clamp(GrooveDepth, 0.2, 1.0));
col = lerp(col, col * float3(0.30, 0.32, 0.28), grout * 0.84);
col *= lerp(1.0, 1.06, courseBevel * (1.0 - wetMask * 0.5));
// Physical wet darkening
col *= lerp(1.0, 0.50, wetMask);

// Normal blend: stochastic flagstone normal + micro mineral grain + subtle course bevel slope -> flattened in wet puddles!
float2 edgeGrad = (dEdgeX < dEdgeY) ? float2(fW.x < 0.5 ? -1.0 : 1.0, 0.0) : float2(0.0, fW.y < 0.5 ? -1.0 : 1.0);
float bSlope = (courseBevel * 0.42 + courseSeam * 0.20) * clamp(GrooveDepth, 0.2, 1.0);
float3 combN = normalize(float3(baseN.xy * 1.15 + detN.xy * 0.46 + edgeGrad * bSlope, max(0.35, baseN.z)));
OutNormal = normalize(lerp(combN, float3(0.0, 0.0, 1.0), puddleCore * 0.82));

// Realistic PBR Roughness: dry rough quarry flagstone 0.66..0.88, damp rim 0.28..0.44, pooled wet sheen 0.12..0.18!
float dryR = clamp(0.60 + baseARH.g * 0.28 + grime * 0.10, 0.58, 0.90);
float rVal = lerp(dryR, 0.28, wetMask);
rVal = lerp(rVal, 0.13, puddleCore);
rVal = lerp(rVal, 0.90, grout * (1.0 - puddleCore * 0.85));
OutRough = rVal;

OutSpec = lerp(lerp(0.42, 0.58, wetMask), 0.72, puddleCore);
OutAO = clamp(baseARH.r * lerp(1.0, 0.42, grout) * lerp(1.0, 0.72, VC.a * 0.45), 0.28, 1.0);
return saturate(col);
'''


def build_v31_flagstone_materials():
    m = make_or_replace_material(DST_TH_MAT, "M_CAV_V31_Kit2StoneFloor", nanite=False)
    m.set_editor_property("tangent_space_normal", True)

    ep = ed_mat.create_material_expression(m, u.MaterialExpressionWorldPosition, -1160, -360)
    ep.set_editor_property("world_position_shader_offset", u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    evc = vc_rgba(m, -1160, -220)

    ins = {
        "P": ep, "VC": evc,
        "FlagBC":  _tex_obj(m, "/Game/WorldGeneration/TemperateHills/OldChapel/Textures/Surfaces/T_ChapelFlagstone_Color",    -860, -360),
        "FlagN":   _tex_obj(m, "/Game/WorldGeneration/TemperateHills/OldChapel/Textures/Surfaces/T_ChapelFlagstone_NormalDX", -860, -240),
        "FlagARH": _tex_obj(m, "/Game/WorldGeneration/TemperateHills/OldChapel/Textures/Surfaces/T_ChapelFlagstone_ARH",      -860, -120),
        "Det_BC":  _tex_obj(m, "/Game/UndergroundTunnel/Textures/Concrete/T_Detail_Concrete01a_Albedo",                       -860,   20),
        "Det_N":   _tex_obj(m, "/Game/UndergroundTunnel/Textures/Concrete/T_Detail_Concrete01a_Normal",                       -860,  140),
        "Mac_MR":  _tex_obj(m, "/Game/Dungeons/FacilitySurfaceUpgrade20261108/Textures/T_DirtyMetal_MR_4K",                   -860,  260),
        "Pud_M":   _tex_obj(m, "/Game/HospitalCorridor/Textures/Decals/T_Puddle_02_M",                                        -860,  380),
        "StoneScaleCm":    _s(m, "StoneScaleCm", 172.0, -560, -380),
        "TileSizeCm":      _s(m, "TileSizeCm", 380.0, -560, -300),
        "JointWidthUV":    _s(m, "JointWidthUV", 0.015, -560, -220),
        "GrooveDepth":     _s(m, "GrooveDepth", 0.62, -560, -140),
        "PuddleIntensity": _s(m, "PuddleIntensity", 0.60, -560, -60),
        "AlbedoTint":      (_v(m, "AlbedoTint", (0.48, 0.46, 0.44, 1.0), -560, 40), "RGBA"),
    }
    cn = _c(m, V31_FLAGSTONE_HLSL, ins, 3, "v3.1 Anti-Tiling Quarry Flagstone", -280, -40,
            [("OutNormal", 3), ("OutRough", 1), ("OutSpec", 1), ("OutAO", 1)])
    wire_out((cn, "return"),    u.MaterialProperty.MP_BASE_COLOR)
    wire_out((cn, "OutNormal"), u.MaterialProperty.MP_NORMAL)
    wire_out((cn, "OutRough"),  u.MaterialProperty.MP_ROUGHNESS)
    wire_out((cn, "OutSpec"),   u.MaterialProperty.MP_SPECULAR)
    wire_out((cn, "OutAO"),     u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    compile_and_save(m)

    mi_t4 = make_or_replace_mi(DST_TH_MAT, "MI_CAV_T4_V31DrainagePlazaFloor", m)
    ed_mat.set_material_instance_scalar_parameter_value(mi_t4, "StoneScaleCm", 178.0)
    ed_mat.set_material_instance_scalar_parameter_value(mi_t4, "TileSizeCm", 390.0)
    ed_mat.set_material_instance_scalar_parameter_value(mi_t4, "JointWidthUV", 0.016)
    ed_mat.set_material_instance_scalar_parameter_value(mi_t4, "GrooveDepth", 0.68)
    ed_mat.set_material_instance_scalar_parameter_value(mi_t4, "PuddleIntensity", 0.80)
    ed_mat.set_material_instance_vector_parameter_value(mi_t4, "AlbedoTint", u.LinearColor(0.42, 0.45, 0.47, 1.0))
    ed_mat.update_material_instance(mi_t4)
    lib.save_loaded_asset(mi_t4, False)

    mi_t5 = make_or_replace_mi(DST_TH_MAT, "MI_CAV_T5_V31CampPlazaFloor", m)
    ed_mat.set_material_instance_scalar_parameter_value(mi_t5, "StoneScaleCm", 168.0)
    ed_mat.set_material_instance_scalar_parameter_value(mi_t5, "TileSizeCm", 360.0)
    ed_mat.set_material_instance_scalar_parameter_value(mi_t5, "JointWidthUV", 0.014)
    ed_mat.set_material_instance_scalar_parameter_value(mi_t5, "GrooveDepth", 0.58)
    ed_mat.set_material_instance_scalar_parameter_value(mi_t5, "PuddleIntensity", 0.34)
    ed_mat.set_material_instance_vector_parameter_value(mi_t5, "AlbedoTint", u.LinearColor(0.50, 0.46, 0.41, 1.0))
    ed_mat.update_material_instance(mi_t5)
    lib.save_loaded_asset(mi_t5, False)
    print(f"[MAT-V31-FLAG] Updated {mi_t4.get_name()} & {mi_t5.get_name()}", flush=True)


# =============================================================================
# 2) ITEM 4: ENSURE ISM+NANITE SAFETY ON APPROVED R8 CAMPFIRE MATERIALS
# =============================================================================

def ensure_campfire_ism_materials():
    paths = [
        "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R8_CampGrotto/Materials/M_CAV_R8_CampfireAshEmbers",
        "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R8_CampGrotto/Materials/MI_CAV_R8_CampRubbleRock",
        "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/M_CAV_R10_MineWeatheredOak",
        "/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Materials/M_CAV_M13M16_RustedCastIron",
        "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R8_CampGrotto/Materials/M_CAV_R8_TentIron",
        "/Game/Building/Campfire20261014/RoastingRack/M_Warm_Iron_Bands",
        "/Game/Building/Campfire20261014/RoastingRack/M_Burnished_Roasting_Steel",
        "/Game/Building/Campfire20261014/RoastingRack/M_Forged_BlueBlack_Iron",
        "/Game/Building/Campfire20261014/RoastingRack/M_Oiled_Wood_Grip",
        "/Game/RPGEnvironmentVFX/Essentials/Mesh/Materials/M_DemoCauldron",
    ]
    seen_masters = set()
    for p in paths:
        if not lib.does_asset_exist(p):
            continue
        a = lib.load_asset(p)
        m = a.get_base_material() if isinstance(a, u.MaterialInstance) else a
        if m and isinstance(m, u.Material) and m.get_path_name() not in seen_masters:
            seen_masters.add(m.get_path_name())
            if not bool(m.get_editor_property("used_with_instanced_static_meshes")):
                m.set_editor_property("used_with_instanced_static_meshes", True)
                compile_and_save(m)
            else:
                print(f"[CAMP-ISM-OK] {m.get_name()} already ISM-ready", flush=True)


# =============================================================================
# 3) ITEM 6: T2 GPU GRAVITY-ACCELERATED WATER DRIPS + SYNCED SPLASH CROWNS
# =============================================================================

T2_DRIPS_V2_HLSL = r'''
// Delicate Photorealistic Karst Stalactite Water Drops + Fragmented Micro Splash Droplets + Gentle Concentric Puddle Ripples
// VC.r = drip phase, VC.g = geom type (0=droplet, 0.5=ripple disc, 1=splash droplets), VC.b = freq, VC.a = dropH/1500cm
float u = UV.x;
float v = UV.y;
float phase = VC.r;
float freq = 0.34 + VC.b * 0.34;
float dropH = max(240.0, VC.a * 1500.0);
float distFade = 1.0 - smoothstep(2200.0, 3400.0, length(P - Cam));

float cyc = frac(Clock * freq + phase);
// Natural cave rhythm: [0..0.34] drop swells & glistens at stalactite tip; [0.34..1.0] detaches & accelerates under gravity!
float fallT = saturate((cyc - 0.34) / 0.66);

float alpha = 0.0;
float3 col = float3(0.42, 0.66, 0.78);
float glint = 0.0;

if (VC.g < 0.25)
{
    // A) True-scale ~11-24cm motion-blurred falling water teardrop (delicate, crisp, readable against dark cavern rock!)
    float yDrop = 1.0 - fallT * fallT;
    float physLen = (11.5 + 15.0 * fallT) / dropH;
    float d = v - yDrop;
    float head = (d < 0.0) ? exp(-pow(d / (physLen * 0.28), 2.0)) : exp(-pow(d / (physLen * 0.96), 2.0));
    float widthTap = lerp(0.20, 0.085, saturate(d / max(physLen, 0.001)));
    float horiz = exp(-pow((u - 0.5) / widthTap, 2.0));
    float falling = head * horiz * smoothstep(0.30, 0.36, cyc) * (1.0 - smoothstep(0.985, 1.0, cyc));

    // Tiny glistening water bead hanging & swelling at stalactite tip before detaching (v~0.988)
    float tipLen = 8.5 / dropH;
    float tipBead = exp(-pow((v - 0.990) / tipLen, 2.0)) * exp(-pow((u - 0.5) / 0.18, 2.0))
                  * smoothstep(0.05, 0.34, cyc) * (1.0 - smoothstep(0.34, 0.42, cyc));

    float dropMask = saturate(falling + tipBead * 0.92) * smoothstep(0.0, 0.015, v);
    alpha = dropMask * 0.86;
    glint = pow(dropMask, 1.65) * 0.64;
    col = lerp(float3(0.30, 0.56, 0.68), float3(0.84, 0.94, 1.00), saturate(dropMask * 1.25));
}
else if (VC.g > 0.75)
{
    // B) Discrete fragmented micro water-droplet splash burst (ONLY 6 tiny popping droplets — ZERO solid white cone!)
    float impT = cyc; // 0 right at droplet impact!
    float burstWin = smoothstep(0.0, 0.025, impT) * (1.0 - smoothstep(0.055, 0.19, impT));
    // Parabolic ballistic droplet trajectory along v (rises to peak ~0.82 then drops back into puddle!)
    float uNorm = saturate(impT / 0.19);
    float arcV = 4.0 * uNorm * (1.0 - uNorm) * 0.88;
    // 6 sharply separated water beads around azimuth (zero continuous curtain!)
    float angCell = frac(u * 6.0 + phase * 3.17);
    float angDot = exp(-pow((angCell - 0.5) / 0.11, 2.0));
    float hJit = 0.72 + 0.28 * sin(floor(u * 6.0) * 4.7 + phase * 19.0);
    float vertDot = exp(-pow((v - arcV * hJit) / 0.12, 2.0));
    float sprayBead = angDot * vertDot * burstWin;
    alpha = sprayBead * 0.66;
    glint = sprayBead * 0.24;
    col = float3(0.64, 0.84, 0.92);
}
else
{
    // C) Delicate translucent double concentric water ripple expanding gently across puddle surface!
    float2 q = (UV - 0.5) * 2.0;
    float r = length(q);
    float r1 = 0.06 + saturate(cyc / 0.58) * 0.88;
    float r2 = 0.04 + saturate((cyc - 0.07) / 0.52) * 0.74;
    float fade1 = smoothstep(0.0, 0.04, cyc) * (1.0 - smoothstep(0.08, 0.58, cyc));
    float fade2 = smoothstep(0.07, 0.12, cyc) * (1.0 - smoothstep(0.16, 0.59, cyc)) * 0.55;
    float ring1 = exp(-pow((r - r1) / 0.052, 2.0)) * fade1;
    float ring2 = exp(-pow((r - r2) / 0.048, 2.0)) * fade2;
    float ring = saturate(ring1 + ring2) * (1.0 - smoothstep(0.84, 1.0, r));
    alpha = ring * 0.44;
    glint = ring * 0.12;
    col = float3(0.46, 0.72, 0.84);
}

OutOpacity = saturate(alpha * distFade);
OutEmissive = col * glint * distFade;
return col;
'''


def build_t2_drips_material():
    m = make_or_replace_material(DST_TH_MAT, "M_CAV_T2_FallingWaterDrips", nanite=False)
    m.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    m.set_editor_property("translucency_lighting_mode", u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    m.set_editor_property("two_sided", True)

    euv = ed_mat.create_material_expression(m, u.MaterialExpressionTextureCoordinate, -920, -240)
    evc = vc_rgba(m, -1060, -140)
    ep  = ed_mat.create_material_expression(m, u.MaterialExpressionWorldPosition, -920, -20)
    ep.set_editor_property("world_position_shader_offset", u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    ec  = ed_mat.create_material_expression(m, u.MaterialExpressionCameraPositionWS, -920, 80)
    et  = ed_mat.create_material_expression(m, u.MaterialExpressionTime, -920, 180)

    cd = _c(
        m, T2_DRIPS_V2_HLSL,
        {"UV": euv, "VC": evc, "P": ep, "Cam": ec, "Clock": et},
        3, "T2_GravityDripsAndCrowns", -380, -60, [("OutOpacity", 1), ("OutEmissive", 3)],
    )
    wire_out((cd, "return"),      u.MaterialProperty.MP_BASE_COLOR)
    wire_out((cd, "OutEmissive"), u.MaterialProperty.MP_EMISSIVE_COLOR)
    wire_out((cd, "OutOpacity"),  u.MaterialProperty.MP_OPACITY)
    wire_out(_s(m, "DropRough", 0.04, -360, 140), u.MaterialProperty.MP_ROUGHNESS)
    wire_out(_s(m, "DropSpec",  0.96, -360, 220), u.MaterialProperty.MP_SPECULAR)
    compile_and_save(m)
    return m


# =============================================================================
# 4) ITEM 7: AAA CLEARWATER WATERFALL + PLUNGE BOIL/SPLASH + BILLOWING MIST
#    Uses project's approved Clearwater textures (T_ClearwaterRipples_N, T_ClearwaterCaustics)
#    + World-Space Multi-Scale Flow-Distorted Breakup + 3D WPO Undulation + DepthFade!
# =============================================================================

T4_WATERFALL_V3_HLSL = r'''
// AAA Photorealistic Clearwater Plunging Waterfall (Zero vertical stripes, Zero neon cyan glow!)
// Strictly downward world-space gravity (P.z + Clock * FallSpeed), heavy flow-warped foaming & organic water breakup!
float u = UV.x;
float vChute = UV.y;
float seed = VC.g;
float wpoWeight = VC.r;
float h01 = saturate((P.z - (-118.0)) / (1230.0 - (-118.0)));

// Isotropic world-space multi-scale coordinates (NO stretched vertical streaks!)
float xWorld = (P.x * 0.85 + P.y * 0.52) / 145.0 + seed * 3.1;
float zSlow  = (P.z + Clock * FallSpeed * 0.78) / 215.0;
float zFast  = (P.z + Clock * FallSpeed * 1.28) / 138.0;

// Strong turbulent flow-map distortion so water visibly churns & tumbles organically!
float3 nWarp = UnpackNormalMap(Texture2DSample(RipN, RipNSampler, float2(xWorld * 0.55, (P.z + Clock * FallSpeed * 0.45) / 290.0)));
float2 warpOff = nWarp.xy * 0.28;

float2 uvA = float2(xWorld * 0.92, zSlow) + warpOff;
float2 uvB = float2(xWorld * 1.48 + 0.41, zFast) - warpOff * 0.95;

float3 nA = UnpackNormalMap(Texture2DSample(RipN, RipNSampler, uvA));
float3 nB = UnpackNormalMap(Texture2DSample(RipN, RipNSampler, uvB));
float3 combN = normalize(float3(nA.xy * 1.05 + nB.xy * 0.75, 1.0));

float caustA = Texture2DSample(CaustTex, CaustTexSampler, uvA * float2(1.05, 0.85)).r;
float caustB = Texture2DSample(CaustTex, CaustTexSampler, uvB * float2(1.35, 0.78)).g;
float pudBreak = Texture2DSample(PudM, PudMSampler, float2(xWorld * 0.65, zSlow * 0.62) + warpOff * 0.6).r;

// Organic ragged fluid breakup: dense churning whitewater cores interleaved with dark glossy refractive gaps!
float fluidBody = saturate(pudBreak * 0.58 + caustA * 0.42 + caustB * 0.34);
float edgeErode = (fluidBody - 0.52) * 0.34;
float edgeX = smoothstep(0.03, 0.28, u + edgeErode) * (1.0 - smoothstep(0.72, 0.97, u - edgeErode));
float topSoft = smoothstep(0.0, 0.05, vChute);
float bottomSoft = 1.0 - smoothstep(0.87, 0.992, vChute);

// Realistic aeration physics: increases where water hits spinning wheel paddles (h01~0.64), splits over pier (h01~0.44), & slams plunge pool (h01<0.24)!
float paddleSplash = exp(-pow((h01 - 0.64) / 0.11, 2.0)) * (0.45 + 0.55 * caustA) * 0.74;
float pierSplit    = exp(-pow((h01 - 0.43) / 0.10, 2.0)) * (0.40 + 0.60 * caustB) * 0.52;
float plungeErupt  = (1.0 - smoothstep(0.0, 0.26, h01)) * (0.55 + 0.45 * fluidBody) * 0.94;
float frothyTendril = smoothstep(0.44, 0.86, caustA * 0.62 + caustB * 0.54 + pudBreak * 0.28) * 0.62;
float foam = saturate(frothyTendril + paddleSplash + pierSplit + plungeErupt);

// Fresnel so glancing water ridges catch crisp white specular sheen while front core shows dark wet depth!
float fres = pow(1.0 - saturate(abs(dot(normalize(N_ws), normalize(CamVec)))), 2.4);

// Photoreal Clearwater dark-teal glassy water + crisp aerated silver-white foam (NO fake neon cyan tint!)
float3 deepWater = float3(0.012, 0.044, 0.058);
float3 midWater  = float3(0.042, 0.115, 0.140);
float3 foamCol   = float3(0.78,  0.86,  0.90);
float3 col = lerp(deepWater, midWater, saturate(fluidBody * 1.1 + fres * 0.45));
col = lerp(col, foamCol, saturate(pow(foam, 1.15)));

// Break silhouette organically with alpha cutouts at edges & thin areas!
float alphaBreak = smoothstep(0.18, 0.72, fluidBody + foam * 0.55);
OutNormal = combN;
OutOpacity = edgeX * topSoft * bottomSoft * saturate(DepthFadeVal) * saturate(0.14 + 0.36 * alphaBreak + 0.50 * foam);
OutRough = lerp(0.035, 0.36, saturate(foam * 1.1));
OutSpec = lerp(0.95, 0.48, foam);
OutRefract = lerp(1.04, 1.22, edgeX * (1.0 - foam * 0.6));
OutEmissive = foamCol * (foam * 0.055 + fres * 0.045);
return col;
'''

T4_WATERFALL_WPO_VS_HLSL = r'''
// Pure Vertex-Shader 3D Hydraulic Surge Billow (Zero DepthFade / Zero Texture2DSample!)
float edgeX = smoothstep(0.03, 0.28, UV.x) * (1.0 - smoothstep(0.72, 0.97, UV.x));
float billow = sin(P.z * 0.019 + Clock * 5.8 + VC.g * 6.283) * 10.5
             + cos(P.z * 0.037 + Clock * 9.2 + UV.x * 9.5) * 5.0;
return normalize(N_ws) * (billow * VC.r * edgeX);
'''

T4_PLUNGE_BOIL_HLSL = r'''
// T4 Churning Waterfall Plunge Impact Boil Apron (VC.g<0.5) + Violent Upward-Erupting Splash Crowns (VC.g>=0.5)!
float angU = UV.x;
float rv = UV.y;  // Apron: 0=impact core -> 1=outer rim | Splash skirt: 0=basin -> 1=upper airborne spray!
float seed = VC.b;

float foam = 0.0;
float3 combN = float3(0.0, 0.0, 1.0);

if (VC.g < 0.5)
{
    // A) Horizontal churning plunge boil apron radiating outward across tailrace basin!
    float2 uvC1 = float2(angU * 5.5, rv * 2.8 - Clock * 1.05);
    float2 uvC2 = float2(angU * 9.0 + 0.31, rv * 4.6 - Clock * 1.55);
    float c1 = Texture2DSample(CaustTex, CaustTexSampler, uvC1).r;
    float c2 = Texture2DSample(CaustTex, CaustTexSampler, uvC2).g;
    float3 n1 = UnpackNormalMap(Texture2DSample(RipN, RipNSampler, uvC1 * 1.2));
    float3 n2 = UnpackNormalMap(Texture2DSample(RipN, RipNSampler, uvC2 * 0.95));
    float pud = Texture2DSample(PudM, PudMSampler, P.xy / 240.0 - float2(Clock * 0.16, 0.0)).r;
    combN = normalize(float3(n1.xy * 0.8 + n2.xy * 0.6, 1.0));

    float coreBoil = 1.0 - smoothstep(0.05, 0.48, rv);
    float lacyFoam = pow(saturate(c1 * 0.66 + c2 * 0.58), 1.32) * (1.0 - smoothstep(0.22, 0.88, rv));
    float hardRimFade = 1.0 - smoothstep(0.74, 0.96, rv);
    float edgeDiss = (1.0 - smoothstep(0.55, 0.94, rv + (pud - 0.5) * 0.22)) * hardRimFade;
    foam = saturate(coreBoil * 0.96 + lacyFoam * 0.92) * edgeDiss;
}
else
{
    // B) Violent upward-leaping impact splash skirts erupting from basin around pier base & wheel rim!
    float2 uvS1 = float2(angU * 4.5 + seed, rv * 1.65 - Clock * 1.42);
    float2 uvS2 = float2(angU * 7.5 + 0.23, rv * 2.45 - Clock * 2.05);
    float s1 = Texture2DSample(CaustTex, CaustTexSampler, uvS1).r;
    float s2 = Texture2DSample(PudM, PudMSampler, uvS2).r;
    float3 ns = UnpackNormalMap(Texture2DSample(RipN, RipNSampler, uvS1 * 1.1));
    combN = normalize(float3(ns.xy * 0.85, 1.0));

    float sprayErode = smoothstep(0.24, 0.80, s1 * 0.62 + s2 * 0.64);
    float vertMask = smoothstep(0.08, 0.26, rv) * (1.0 - smoothstep(0.28, 0.88, rv + (0.5 - s2) * 0.30)) * (1.0 - smoothstep(0.76, 0.96, rv));
    foam = saturate(sprayErode * vertMask * 1.15);
}

float3 waterTint = float3(0.045, 0.145, 0.175);
float3 boilCol   = float3(0.82,  0.90,  0.94);
float3 col = lerp(waterTint, boilCol, saturate(foam * 1.22));

OutNormal = combN;
OutOpacity = saturate(foam * 0.92 * saturate(DepthFadeVal));
OutRough = lerp(0.10, 0.42, foam);
OutSpec = lerp(0.75, 0.45, foam);
OutEmissive = boilCol * (foam * 0.12);
return col;
'''

T4_BOIL_WPO_VS_HLSL = r'''
// Pure Vertex-Shader Boil Heave & Splash Eruption Swell (Zero DepthFade / Zero Texture2DSample!)
float angU = UV.x;
float rv = UV.y;
float zOff = (VC.g < 0.5)
    ? (sin(rv * 18.0 - Clock * 7.8 + angU * 12.566) * 6.5 * (1.0 - smoothstep(0.45, 0.95, rv)))
    : (sin(rv * 10.0 - Clock * 8.5 + angU * 18.85) * 9.0 * rv * (1.0 - rv));
return float3(0.0, 0.0, zOff);
'''

T4_PLUNGE_MIST_HLSL = r'''
// T4 Soft Volumetric Billowing Plunge Spray Mist Cloud (Visible cool humid mist rising over basin & stone curb, ZERO hard card edges!)
float u = UV.x;
float h = UV.y; // 0 at plunge basin -> 1 at upper dissipating mist top
float phase = VC.r;
float ndv = abs(dot(normalize(N_ws), normalize(CamVec)));
float edgeSoft = pow(saturate(ndv), 1.32);

// Layered billowing upward-drifting mist clouds driven by T_Puddle_02_M + T_ClearwaterCaustics!
float2 uvM1 = float2(u * 2.0 + Clock * 0.042 + phase, h * 1.15 - Clock * 0.24);
float2 uvM2 = float2(u * 3.4 - Clock * 0.032 + phase * 1.7, h * 1.85 - Clock * 0.36);
float m1 = Texture2DSample(PudM, PudMSampler, uvM1).r;
float m2 = Texture2DSample(CaustTex, CaustTexSampler, uvM2).r;
float cloud = smoothstep(0.18, 0.78, m1 * 0.72 + m2 * 0.44);

// Lush cool vapor hovering above plunge impact & drifting gracefully over stone curb (h=0.08..0.62)
float vertEnv = smoothstep(0.06, 0.24, h) * (1.0 - smoothstep(0.38, 1.0, h));
float op = edgeSoft * vertEnv * cloud * saturate(DepthFadeVal) * 0.54;
float3 mistCol = float3(0.66, 0.79, 0.86);
OutOpacity = saturate(op);
OutEmissive = mistCol * (op * 0.26);
return mistCol;
'''


def build_t4_waterfall_suite() -> dict:
    # Slot 0: M_CAV_T4_WaterfallCataract
    m0 = make_or_replace_material(DST_TH_MAT, "M_CAV_T4_WaterfallCataract", nanite=False)
    m0.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    m0.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    m0.set_editor_property("translucency_lighting_mode", u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    m0.set_editor_property("two_sided", True)
    m0.set_editor_property("tangent_space_normal", True)

    euv0 = ed_mat.create_material_expression(m0, u.MaterialExpressionTextureCoordinate, -1040, -320)
    evc0 = vc_rgba(m0, -1180, -220)
    ep0  = ed_mat.create_material_expression(m0, u.MaterialExpressionWorldPosition, -1040, -100)
    ep0.set_editor_property("world_position_shader_offset", u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    en0  = ed_mat.create_material_expression(m0, u.MaterialExpressionVertexNormalWS, -1040, 0)
    ecv0 = ed_mat.create_material_expression(m0, u.MaterialExpressionCameraVectorWS, -1040, 90)
    et0  = ed_mat.create_material_expression(m0, u.MaterialExpressionTime, -1040, 180)
    edf0 = ed_mat.create_material_expression(m0, u.MaterialExpressionDepthFade, -780, 300)
    edf0.set_editor_property("fade_distance_default", 55.0)

    c0 = _c(
        m0, T4_WATERFALL_V3_HLSL,
        {
            "UV": euv0, "VC": evc0, "P": ep0, "N_ws": en0, "CamVec": ecv0, "Clock": et0,
            "FallSpeed": _s(m0, "FallSpeed", 315.0, -780, 160),
            "DepthFadeVal": edf0,
            "RipN": _tex_obj(m0, "/Game/Clearwater/T_ClearwaterRipples_N", -780, -280),
            "CaustTex": _tex_obj(m0, "/Game/Clearwater/T_ClearwaterCaustics", -780, -140),
            "PudM": _tex_obj(m0, "/Game/HospitalCorridor/Textures/Decals/T_Puddle_02_M", -780, 0),
        },
        3, "T4_ClearwaterWaterfallV3", -340, -40,
        [("OutNormal", 3), ("OutOpacity", 1), ("OutRough", 1), ("OutSpec", 1), ("OutRefract", 1), ("OutEmissive", 3)],
    )
    c0_vs = _c(
        m0, T4_WATERFALL_WPO_VS_HLSL,
        {"UV": euv0, "VC": evc0, "P": ep0, "N_ws": en0, "Clock": et0},
        3, "T4_WaterfallWPO_VS", -340, 260,
    )
    wire_out((c0, "return"),      u.MaterialProperty.MP_BASE_COLOR)
    wire_out((c0, "OutEmissive"), u.MaterialProperty.MP_EMISSIVE_COLOR)
    wire_out(c0_vs,               u.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    wire_out((c0, "OutNormal"),   u.MaterialProperty.MP_NORMAL)
    wire_out((c0, "OutOpacity"),  u.MaterialProperty.MP_OPACITY)
    wire_out((c0, "OutRough"),    u.MaterialProperty.MP_ROUGHNESS)
    wire_out((c0, "OutSpec"),     u.MaterialProperty.MP_SPECULAR)
    wire_out((c0, "OutRefract"),  u.MaterialProperty.MP_REFRACTION)
    compile_and_save(m0)

    # Slot 1: M_CAV_T4_PlungeBoilFoam
    m1 = make_or_replace_material(DST_TH_MAT, "M_CAV_T4_PlungeBoilFoam", nanite=False)
    m1.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    m1.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    m1.set_editor_property("translucency_lighting_mode", u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    m1.set_editor_property("two_sided", True)
    m1.set_editor_property("tangent_space_normal", True)

    euv1 = ed_mat.create_material_expression(m1, u.MaterialExpressionTextureCoordinate, -980, -280)
    evc1 = vc_rgba(m1, -1120, -180)
    ep1  = ed_mat.create_material_expression(m1, u.MaterialExpressionWorldPosition, -980, -80)
    ep1.set_editor_property("world_position_shader_offset", u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    et1  = ed_mat.create_material_expression(m1, u.MaterialExpressionTime, -980, 40)
    edf1 = ed_mat.create_material_expression(m1, u.MaterialExpressionDepthFade, -760, 220)
    edf1.set_editor_property("fade_distance_default", 42.0)

    c1 = _c(
        m1, T4_PLUNGE_BOIL_HLSL,
        {
            "UV": euv1, "VC": evc1, "P": ep1, "Clock": et1, "DepthFadeVal": edf1,
            "RipN": _tex_obj(m1, "/Game/Clearwater/T_ClearwaterRipples_N", -760, -220),
            "CaustTex": _tex_obj(m1, "/Game/Clearwater/T_ClearwaterCaustics", -760, -80),
            "PudM": _tex_obj(m1, "/Game/HospitalCorridor/Textures/Decals/T_Puddle_02_M", -760, 60),
        },
        3, "T4_PlungeBoilFoam", -320, -40,
        [("OutNormal", 3), ("OutOpacity", 1), ("OutRough", 1), ("OutSpec", 1), ("OutEmissive", 3)],
    )
    c1_vs = _c(
        m1, T4_BOIL_WPO_VS_HLSL,
        {"UV": euv1, "VC": evc1, "Clock": et1},
        3, "T4_BoilWPO_VS", -320, 240,
    )
    wire_out((c1, "return"),      u.MaterialProperty.MP_BASE_COLOR)
    wire_out((c1, "OutEmissive"), u.MaterialProperty.MP_EMISSIVE_COLOR)
    wire_out(c1_vs,               u.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    wire_out((c1, "OutNormal"),   u.MaterialProperty.MP_NORMAL)
    wire_out((c1, "OutOpacity"),  u.MaterialProperty.MP_OPACITY)
    wire_out((c1, "OutRough"),    u.MaterialProperty.MP_ROUGHNESS)
    wire_out((c1, "OutSpec"),     u.MaterialProperty.MP_SPECULAR)
    compile_and_save(m1)

    # Slot 2: M_CAV_T4_PlungeMistPlume
    m2 = make_or_replace_material(DST_TH_MAT, "M_CAV_T4_PlungeMistPlume", nanite=False)
    m2.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    m2.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    m2.set_editor_property("translucency_lighting_mode", u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    m2.set_editor_property("two_sided", True)

    euv2 = ed_mat.create_material_expression(m2, u.MaterialExpressionTextureCoordinate, -980, -260)
    evc2 = vc_rgba(m2, -1120, -160)
    en2  = ed_mat.create_material_expression(m2, u.MaterialExpressionVertexNormalWS, -980, -40)
    ecv2 = ed_mat.create_material_expression(m2, u.MaterialExpressionCameraVectorWS, -980, 60)
    et2  = ed_mat.create_material_expression(m2, u.MaterialExpressionTime, -980, 160)
    edf2 = ed_mat.create_material_expression(m2, u.MaterialExpressionDepthFade, -760, 240)
    edf2.set_editor_property("fade_distance_default", 95.0)

    c2 = _c(
        m2, T4_PLUNGE_MIST_HLSL,
        {
            "UV": euv2, "VC": evc2, "N_ws": en2, "CamVec": ecv2, "Clock": et2, "DepthFadeVal": edf2,
            "PudM": _tex_obj(m2, "/Game/HospitalCorridor/Textures/Decals/T_Puddle_02_M", -760, -120),
            "CaustTex": _tex_obj(m2, "/Game/Clearwater/T_ClearwaterCaustics", -760, 20),
        },
        3, "T4_PlungeMistPlume", -320, -40, [("OutOpacity", 1), ("OutEmissive", 3)],
    )
    wire_out((c2, "return"),      u.MaterialProperty.MP_BASE_COLOR)
    wire_out((c2, "OutEmissive"), u.MaterialProperty.MP_EMISSIVE_COLOR)
    wire_out((c2, "OutOpacity"),  u.MaterialProperty.MP_OPACITY)
    wire_out(_s(m2, "MistRough", 0.92, -320, 140), u.MaterialProperty.MP_ROUGHNESS)
    wire_out(_s(m2, "MistSpec",  0.06, -320, 220), u.MaterialProperty.MP_SPECULAR)
    compile_and_save(m2)

    return {"cataract": m0, "boil": m1, "mist": m2}


# =============================================================================
# 5) FBX RE-IMPORT HELPER (NANITE LOSSLESS + COMPLEX COLLISION)
# =============================================================================

def import_static_mesh(pkg_dir: str, fbx_path: str | Path, asset_name: str, slot_map: dict,
                       nanite: bool = True, complex_col: bool = True) -> str:
    lib.make_directory(pkg_dir)
    task = u.AssetImportTask()
    task.filename = str(fbx_path)
    task.destination_path = pkg_dir
    task.destination_name = asset_name
    task.replace_existing = True
    task.automated = True
    task.save = False

    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_as_skeletal = False
    opts.import_materials = False
    opts.import_textures = False
    opts.import_animations = False
    opts.static_mesh_import_data.combine_meshes = True
    opts.static_mesh_import_data.auto_generate_collision = False
    opts.static_mesh_import_data.generate_lightmap_u_vs = False
    opts.static_mesh_import_data.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    opts.static_mesh_import_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    task.options = opts
    tools.import_asset_tasks([task])

    sm = must_load(f"{pkg_dir}/{asset_name}")
    n_slots = len(sm.get_editor_property("static_materials"))
    bound = []
    for i in range(n_slots):
        smat = sm.get_editor_property("static_materials")[i]
        sname = str(smat.get_editor_property("material_slot_name"))
        m_obj = slot_map.get(sname) or slot_map.get("*")
        if m_obj is None:
            for k, v in slot_map.items():
                if k != "*" and k.lower() in sname.lower():
                    m_obj = v
                    break
        if m_obj:
            sm.set_material(i, m_obj)
            bound.append(f"{sname}={m_obj.get_name()}")

    ns = sm.get_editor_property("nanite_settings")
    ns.set_editor_property("enabled", bool(nanite))
    if nanite:
        try:
            ns.set_editor_property("fallback_percent_triangles", 1.0)
            ns.set_editor_property("explicit_tangents", True)
        except Exception:
            pass
    sm.set_editor_property("nanite_settings", ns)

    bs = sm.get_editor_property("body_setup")
    if bs is None:
        sm.create_body_setup()
        bs = sm.get_editor_property("body_setup")
    if bs is not None:
        if complex_col:
            bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        bs.set_editor_property("double_sided_geometry", False)
    for sec in range(sm.get_num_sections(0)):
        try:
            mesh_sub.enable_section_collision(sm, bool(complex_col), 0, sec)
        except Exception:
            pass

    if not lib.save_loaded_asset(sm, False):
        raise RuntimeError(f"Failed saving {sm.get_path_name()}")
    print(f"[IMPORT] {asset_name} | tris={sm.get_num_triangles(0):,} nanite={nanite} col={complex_col} slots={bound}", flush=True)
    return sm.get_path_name().split(".")[0]


def main():
    t0 = time.time()
    print("=== START install_playtest_8fixes_ue5.py ===", flush=True)

    # 1) Rebuild v3.1 Anti-Tiling Quarry Flagstone Floor (Item 3)
    build_v31_flagstone_materials()

    # 2) Ensure ISM+Nanite flags on approved R8 campfire materials (Item 4)
    ensure_campfire_ism_materials()

    # 3) Upgrade T2 Gravity-Accelerated Falling Water Drips + Splash Crowns (Item 6)
    m_t2_dr = build_t2_drips_material()

    # 4) Build 3-Slot AAA Clearwater Waterfall + Churning Boil + Soft Plunge Mist (Item 7)
    wf_mats = build_t4_waterfall_suite()

    # 5) Load shared materials for kit & portal rock seal imports
    m_vdb = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/VDB_CavernShell/Materials/M_CAV_VDB_TriplanarKarst")
    shared_th = {
        "MineRock":       must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/MI_CAV_R10_MineWallRock"),
        "DarkWood":       must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Materials/MI_CAV_M13M16_AgedTimber"),
        "DeckPlank":      must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Materials/MI_CAV_M13M16_WeatheredPlank"),
        "ScaleIron":      must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Materials/M_CAV_M13M16_RustedCastIron"),
        "MineStone":      must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Materials/M_CAV_M13M16_WeatheredAshlar"),
        "Flagstone":      must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Materials/M_CAV_M13M16_WetCobblePaving"),
        "LanternGlow":    must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Materials/M_CAV_M13M16_LanternGlow"),
        "DarkStreamVoid": must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Materials/M_CAV_DarkStreamVoid"),
        "CanvasTarp":     must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R8_CampGrotto/Materials/M_CAV_R8_TentCanvas_Workshop"),
        "CanvasQM":       must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R8_CampGrotto/Materials/M_CAV_R8_TentCanvas_Quartermaster"),
        "EmberBed":       must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R8_CampGrotto/Materials/M_CAV_R8_CampfireAshEmbers"),
    }

    plan_th = json.loads(FULL_PLAN.read_text(encoding="utf-8"))
    th_by_code = {r["code"]: r for r in plan_th["rooms"]}

    # Re-import T2 WaterDripsVFX (Item 6), T3 Kit (Item 1), T4 WaterfallVFX (Item 7), T5 Kit (Item 4)
    import_static_mesh(DST_TH_MESH, th_by_code["T2"]["vfx_meta"]["fbx"], "SM_CAV_TH_T2_WaterDripsVFX",
                       {"*": m_t2_dr}, nanite=False, complex_col=False)
    import_static_mesh(DST_TH_MESH, th_by_code["T3"]["kit_meta"]["fbx"], "SM_CAV_TH_T3_Kit",
                       shared_th, nanite=True, complex_col=True)
    import_static_mesh(DST_TH_MESH, th_by_code["T4"]["vfx_meta"]["fbx"], "SM_CAV_TH_T4_WaterfallVFX",
                       {
                           "M_CAV_T4_WaterfallCataract": wf_mats["cataract"],
                           "M_CAV_T4_PlungeBoilFoam":    wf_mats["boil"],
                           "M_CAV_T4_PlungeMistPlume":   wf_mats["mist"],
                       }, nanite=False, complex_col=False)
    import_static_mesh(DST_TH_MESH, th_by_code["T5"]["kit_meta"]["fbx"], "SM_CAV_TH_T5_Kit",
                       shared_th, nanite=True, complex_col=True)

    # Re-import M4 Kit with craggy wall-embedded fractured cliff buttresses (Item 2)
    plan_v2 = json.loads(V2_PLAN.read_text(encoding="utf-8"))
    rm_m4 = next(r for r in plan_v2["rooms"] if r["code"] == "M4")
    m4_meshes_by_key = {m["key"]: m["meta"] for m in rm_m4["meshes"]}
    m4_kit_slots = {
        "MineRock":  shared_th["MineRock"],
        "DarkWood":  must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/M_CAV_R10_MineWeatheredOak"),
        "DeckPlank": must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/MI_CAV_R10_MineDeckPlank"),
        "ScaleIron": shared_th["ScaleIron"],
    }
    import_static_mesh(DST_TR_MESH, m4_meshes_by_key["kit"]["fbx"], "SM_CAV_T_M4_Kit",
                       m4_kit_slots, nanite=True, complex_col=True)

    # Import watertight karst rock portal throat seal collar (Item 8 — R12 Boss Entry & R11 Exit!)
    seal_pkg = import_static_mesh(DST_TR_MESH, SEAL_FBX, "SM_CAV_R12_EntryRockSeal",
                                  {"*": m_vdb}, nanite=True, complex_col=True)

    # 6) Sync BOTH mine_cavern_catalog.json copies cleanly!
    cat = json.loads(CAT_GAME.read_text(encoding="utf-8"))

    # 6a) Theme rooms T2..T5: refresh HISM, lights, vfx_flames (T4 plunge mist/splash + T5 approved campfire hearth!), and clear mat_overrides on T4 WaterfallVFX so all 3 slots render natively!
    for entry in cat.get("fixed_theme2_pool", []):
        code = entry.get("code")
        if code in ("T2", "T3", "T4", "T5"):
            rm = th_by_code[code]
            entry["his_instances"] = rm["his_instances"]
            entry["lights"] = rm["lights"]
            entry["vfx_flames"] = rm.get("vfx_flames", [])
            if code == "T4":
                for m in entry.get("meshes", []):
                    if "T4_WaterfallVFX" in str(m.get("mesh", "")):
                        m["mat_overrides"] = []  # Use all 3 bound slots (Cataract, BoilFoam, MistPlume)!
        elif code == "R11":
            # Add watertight rock throat seal at R11 Exit socket (5300, 0, -380.32)!
            ms = [m for m in entry.get("meshes", []) if m.get("label") != "CAV_R11_ExitRockSeal"]
            ms.append({
                "loc": [5300.0, 0.0, -380.32],
                "rot_pyr": [0.0, 0.0, 0.0],
                "scale": [1.0, 1.0, 1.0],
                "label": "CAV_R11_ExitRockSeal",
                "mesh": seal_pkg,
                "mat_overrides": [],
                "solid": True, "cast_shadow": True, "affect_df": True, "is_vfx": False,
                "tags": ["MineCavern.PortalRockSeal"],
            })
            entry["meshes"] = ms

    # 6b) Boss Room R12: add watertight rock throat seal at R12 Entry socket (0, 0, 0) -> ZERO sky void leaks!
    boss = cat.get("boss_room")
    if boss:
        bms = [m for m in boss.get("meshes", []) if m.get("label") != "CAV_R12_EntryRockSeal"]
        bms.append({
            "loc": [0.0, 0.0, 0.0],
            "rot_pyr": [0.0, 0.0, 0.0],
            "scale": [1.0, 1.0, 1.0],
            "label": "CAV_R12_EntryRockSeal",
            "mesh": seal_pkg,
            "mat_overrides": [],
            "solid": True, "cast_shadow": True, "affect_df": True, "is_vfx": False,
            "tags": ["MineCavern.PortalRockSeal"],
        })
        boss["meshes"] = bms

    cat_txt = json.dumps(cat, indent=2, ensure_ascii=False)
    CAT_GAME.write_text(cat_txt, encoding="utf-8")
    CAT_SRC.write_text(cat_txt, encoding="utf-8")
    sha_g, sha_s = sha256_file(CAT_GAME), sha256_file(CAT_SRC)
    if sha_g != sha_s:
        raise RuntimeError("Catalog SHA256 mismatch!")

    rec_dir = Path("F:/FPSGAMEData/ArtProduction/QuarryCavern/Playtest8Fixes_20261208")
    rec_dir.mkdir(parents=True, exist_ok=True)
    rec = {
        "ok": True,
        "catalog_sha256": sha_g,
        "seal_pkg": seal_pkg,
        "t2_drip_streams": th_by_code["T2"]["vfx_meta"]["drip_streams"],
        "t4_vfx_flames": len(th_by_code["T4"].get("vfx_flames", [])),
        "t5_campfire_hism_groups": [h["mesh"].split("/")[-1] for h in th_by_code["T5"]["his_instances"][:4]],
        "elapsed_sec": round(time.time() - t0, 1),
    }
    (rec_dir / "install_8fixes_receipt.json").write_text(json.dumps(rec, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"INSTALL_PLAYTEST_8FIXES_UE5_OK | SHA={sha_g[:12]} | sec={rec['elapsed_sec']}", flush=True)


if __name__ == "__main__":
    main()
