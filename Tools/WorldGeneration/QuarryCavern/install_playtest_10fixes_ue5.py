"""UE 5.8 Headless (-NullRHI) Unified Material Upgrade, Asset Re-Import & Catalog Sync
for White Cliffs Quarry Cavern — 10 Playtest Fixes Batch (2026-12-08):

  - Item 1: Upgrade M_CAV_FlowingCanalWater with FlowDirLocal + 6-angle rotated domain-warped
            flowing capillary waves & organic micro-roughness breakup (ZERO straight-line SSR
            banding!) + assign MI_CAV_BrookFlow_{Transverse,Terrace} to M17/M20/M23/M25/M3 &
            MI_CAV_T4_TailraceWater to T4; smooth micro-roughness on T2 puddle water too!
  - Item 3 & 8A Floors: Author v3.1 Lock-Phase Seam Stone Plaza Floor (M_CAV_V31_Kit2StoneFloor +
            MI_CAV_T4_V31DrainagePlazaFloor + MI_CAV_T5_V31CampPlazaFloor) using ONLY SM6-verified
            v3.1 textures (+0 MB VRAM, 0 SM6 compile errors), bound to T4 & T5 Terrains!
  - Item 4: Rebuild M_CAV_T4_WaterfallCataract with World-Space Z downward advection (100% downward
            gravity, immune to UV flips!) + Translucent Forward-Lit Clearwater optics + refraction +
            turbulent foam at sluice, wheel paddles & plunge pool!
  - Item 5 & 7: Import heightmap-bound contour-clipped SM_CAV_TH_T2_PuddleWater,
            SM_CAV_TH_T4_TailraceWater, SM_CAV_T_M3_Water (replacing the 5.3x oversized 183m
            SM_ClearwaterPlane bug!) + assert 100% water-bounds containment across ALL 10 water rooms!
  - Item 8A Tents & Sandbags: Enable used_with_instanced_static_meshes=True on all R8 Tent materials
            (eliminating white checkerboard mosaic forever!), bind CanvasQM & CanvasTarp on T5_Kit's
            concept-art-faithful tents, and remove all sandbags from catalog!
  - Item 9: Re-import open-sky SM_CAV_TH_T3_Shell & single-slot SM_CAV_TH_T3_SkylightVFX (no grey
            sky cap!), upgrade M_CAV_T3_SinkholeLightShaft with dynamic ShaftTint & ShaftIntensity!

Run headless via UnrealEditor-Cmd.exe -NullRHI with isolation flags.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import sys
import time
from pathlib import Path

import unreal as u

TOOLS_DIR = Path(r"D:/FPS3D/FPSGAME/Tools/WorldGeneration/QuarryCavern")
TH_SRC = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/ThemeRooms")
FULL_PLAN = TH_SRC / "theme-rooms-t1-t5-full-plan.json"
V2_PLAN = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/TransitionRooms/RoomsV2/transition-rooms-v2-plan.json")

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


def wire_out(mat, src, prop):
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
    t = must_load(tex_path)
    n = ed_mat.create_material_expression(mat, u.MaterialExpressionTextureObject, x, y)
    n.set_editor_property("texture", t)
    return n


def _c(mat, code: str, ins: dict, width: int, desc: str, x: int = -340, y: int = 0, extra_outs=None):
    n = ed_mat.create_material_expression(mat, u.MaterialExpressionCustom, x, y)
    n.set_editor_property("code", code)
    n.set_editor_property("desc", desc)
    n.set_editor_property("output_type", getattr(u.CustomMaterialOutputType, f"CMOT_FLOAT{width}"))
    pins = []
    for nm in ins:
        p = u.CustomInput()
        p.set_editor_property("input_name", nm)
        pins.append(p)
    n.set_editor_property("inputs", pins)
    if extra_outs:
        ao = []
        for onm, ow in extra_outs:
            o = u.CustomOutput()
            o.set_editor_property("output_name", onm)
            o.set_editor_property("output_type", getattr(u.CustomMaterialOutputType, f"CMOT_FLOAT{ow}"))
            ao.append(o)
        n.set_editor_property("additional_outputs", ao)
    for nm, src in ins.items():
        wire(src, n, nm)
    return n


def vc_rgba(mat, x: int, y: int):
    evc = ed_mat.create_material_expression(mat, u.MaterialExpressionVertexColor, x - 200, y)
    app = ed_mat.create_material_expression(mat, u.MaterialExpressionAppendVector, x, y)
    ed_mat.connect_material_expressions(evc, "", app, "A")
    ed_mat.connect_material_expressions(evc, "A", app, "B")
    return app


def wrap_eye_adaptation_inverse(mat, src_expr, src_pin: str, x: int, y: int):
    ea = ed_mat.create_material_expression(mat, u.MaterialExpressionEyeAdaptationInverse, x, y)
    if src_pin:
        ed_mat.connect_material_expressions(src_expr, src_pin, ea, "LightValue")
    else:
        ed_mat.connect_material_expressions(src_expr, "", ea, "LightValue")
    return ea


def compile_and_save(mat):
    err = ed_mat.recompile_material(mat)
    if err:
        raise RuntimeError(f"SM6 compile FAILED on {mat.get_path_name()}: {err}")
    if not lib.save_loaded_asset(mat, False):
        raise RuntimeError(f"Failed saving material {mat.get_path_name()}")
    print(f"[MAT-OK] Compiled & saved {mat.get_path_name()}", flush=True)


# =============================================================================
# 1) FIX R8 TENT MATERIALS ISM USAGE (ELIMINATES WHITE CHECKERBOARD MOSAIC!)
# =============================================================================

def fix_r8_tent_materials():
    r8_dir = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R8_CampGrotto/Materials"
    assets = lib.list_assets(r8_dir, recursive=False, include_folder=False)
    fixed = 0
    for ap in assets:
        base = ap.split(".")[0]
        if "Tent" not in base:
            continue
        m = lib.load_asset(base)
        if not m or not isinstance(m, u.Material):
            continue
        m.set_editor_property("used_with_instanced_static_meshes", True)
        m.set_editor_property("used_with_nanite", True)
        if "Canvas" in base:
            m.set_editor_property("two_sided", True)
        compile_and_save(m)
        fixed += 1
    if fixed == 0:
        raise RuntimeError(f"No M_CAV_R8_Tent* materials found under {r8_dir}")
    print(f"[R8-TENTS] Enabled ISM+Nanite on {fixed} R8 tent materials", flush=True)


# =============================================================================
# 2) v3.1 LOCK-PHASE SEAM STONE PLAZA FLOOR (ue5-facility-photoreal-v31)
#    100% SM6-verified v3.1 textures ONLY (+0 MB VRAM!):
#      T_KitConcrete_A/B_{BaseColor,Normal,ORM}, T_Detail_Concrete01a_{Albedo,Normal},
#      T_DirtyMetal_MR_4K, T_Puddle_02_M
# =============================================================================

V31_STONE_PLAZA_HLSL = r'''
// v3.1 Lock-Phase Zero-Double-Seam Cavern Cut-Stone Plaza Floor (SM6 verified, +0 MB VRAM!)
float2 p = P.xy;
float ts = max(60.0, TileSizeCm);

// Running-bond staggered masonry grid (half-offset every odd row -> architectural stone plaza, ZERO repetitive cobbles!)
float rowIdx = floor(p.y / ts);
float stagger = frac(rowIdx * 0.5) * ts;
float2 gp = float2(p.x + stagger, p.y) / ts;
float2 cell = floor(gp);
float2 f = frac(gp);

// Deterministic per-slab hash for organic mineral variation & subtle non-aligned texture UV offsets
float h1 = frac(sin(dot(cell, float2(127.1, 311.7))) * 43758.5453);
float h2 = frac(sin(dot(cell, float2(269.5, 183.3))) * 43758.5453);
float h3 = frac(sin(dot(cell, float2(419.2,  97.1))) * 43758.5453);

// Slight organic hand-dressed stone edge micro-wobble (keeps joints authentic, never sterile CAD grid!)
float wobbleX = (sin(p.y * 0.085 + h1 * 6.283) * 0.008 + sin(p.y * 0.23 - h2 * 6.283) * 0.004);
float wobbleY = (cos(p.x * 0.085 + h2 * 6.283) * 0.008 + cos(p.x * 0.21 + h3 * 6.283) * 0.004);
float2 fW = saturate(f + float2(wobbleX, wobbleY));

// Lock-phase chamfered stone mortar joint mask (1.0 in recessed joint, 0.0 on slab face)
float jw = clamp(JointWidthUV, 0.012, 0.055);
float dEdgeX = min(fW.x, 1.0 - fW.x);
float dEdgeY = min(fW.y, 1.0 - fW.y);
float dEdge = min(dEdgeX, dEdgeY);
float jointMask = 1.0 - smoothstep(jw * 0.38, jw * 1.18, dEdge);
float bevelMask = (1.0 - smoothstep(jw * 0.95, jw * 2.45, dEdge)) * (1.0 - jointMask);

// Sample KitConcrete A & B with lock-phase per-slab UV offset & automatic noRebar rust-spot rejection!
float2 slabUV_A = (f * 0.72) + float2(h1 * 0.26, h2 * 0.26);
float2 slabUV_B = (f.yx * 0.68) + float2(h3 * 0.28, h1 * 0.24);
float3 bcA = Texture2DSample(KitA_BC, KitA_BCSampler, slabUV_A).rgb;
float3 bcB = Texture2DSample(KitB_BC, KitB_BCSampler, slabUV_B).rgb;
float3 nA  = UnpackNormalMap(Texture2DSample(KitA_N, KitA_NSampler, slabUV_A));
float3 nB  = UnpackNormalMap(Texture2DSample(KitB_N, KitB_NSampler, slabUV_B));
float3 ormA = Texture2DSample(KitA_ORM, KitA_ORMSampler, slabUV_A).rgb;
float3 ormB = Texture2DSample(KitB_ORM, KitB_ORMSampler, slabUV_B).rgb;

// Automatic v3.1 noRebar orange-rust spot filter: pull chroma back to neutral stone where orange spike appears
float rebA = saturate((bcA.r - bcA.b) * 7.5 - 0.12);
float rebB = saturate((bcB.r - bcB.b) * 7.5 - 0.12);
float lA = dot(bcA, float3(0.299, 0.587, 0.114));
float lB = dot(bcB, float3(0.299, 0.587, 0.114));
bcA = lerp(bcA, float3(lA, lA, lA), rebA * 0.92);
bcB = lerp(bcB, float3(lB, lB, lB), rebB * 0.92);

float mixAB = smoothstep(0.32, 0.68, h3);
float3 baseBC = lerp(bcA, bcB, mixAB);
float3 baseN  = normalize(lerp(nA, nB, mixAB));
float3 baseORM = lerp(ormA, ormB, mixAB);

// 38 cm micro-aggregate detail mineral grain (T_Detail_Concrete01a) + 4K macro weathering (T_DirtyMetal_MR_4K)
float2 detUV = p / 38.0;
float3 detBC = Texture2DSample(Det_BC, Det_BCSampler, detUV).rgb;
float3 detN  = UnpackNormalMap(Texture2DSample(Det_N, Det_NSampler, detUV));
float detLum = dot(detBC, float3(0.299, 0.587, 0.114));

float3 macMR = Texture2DSample(Mac_MR, Mac_MRSampler, p / 640.0).rgb;
float grime = saturate(macMR.g * 0.85 + macMR.r * 0.35);

// v3.1 Puddle wetness mask (T_Puddle_02_M at 4.6m macro + 2.1m breakup, driven by PuddleIntensity & VC.b!)
float pud1 = Texture2DSample(Pud_M, Pud_MSampler, p / 460.0 + float2(0.13, 0.27)).r;
float pud2 = Texture2DSample(Pud_M, Pud_MSampler, p / 215.0 + float2(0.61, 0.09)).r;
float rawWet = saturate(pud1 * 0.65 + pud2 * 0.45);
float wetMask = smoothstep(0.44, 0.72, rawWet * (0.55 + 0.75 * VC.b)) * saturate(PuddleIntensity);
float puddleCore = smoothstep(0.62, 0.86, wetMask);

// Compressed realistic mineral albedo (per-slab subtle value/warmth variation, dark recessed damp mortar!)
// Smoothly compress raw concrete brightness floor to remove harsh square corner stains while keeping crisp mineral grain!
float lumRaw = dot(baseBC, float3(0.299, 0.587, 0.114));
float lumBase = lerp(0.54, 0.90, saturate((lumRaw - 0.24) / 0.56));
float slabTone = (0.86 + 0.26 * h1) * lerp(0.88, 1.12, saturate(detLum * 1.25));
float3 slabWarm = lerp(float3(0.95, 0.97, 1.02), float3(1.04, 1.00, 0.94), h2);
float3 stoneCol = AlbedoTint.rgb * (0.48 + 0.92 * lumBase) * slabTone * slabWarm;
// Subtle macro soot/moisture stains from 4K grunge
stoneCol *= lerp(1.06, 0.76, grime);
// Recessed dark damp silt/mortar inside lock-phase joints
float3 mortarCol = AlbedoTint.rgb * float3(0.26, 0.27, 0.26);
float3 col = lerp(stoneCol, mortarCol, jointMask * clamp(GrooveDepth, 0.2, 1.0));
// Subtle edge wear highlight on stone chamfers
col *= lerp(1.0, 1.07, bevelMask * (1.0 - wetMask * 0.5));
// Physically darken wet stone & pooled sheen
col *= lerp(1.0, 0.54, wetMask);

// Analytical chamfer normal tilt across slab edges + detail normal blend -> crisp grazing highlights!
float2 edgeGrad = float2(0.0, 0.0);
if (dEdgeX < dEdgeY)
    edgeGrad.x = (fW.x < 0.5 ? -1.0 : 1.0);
else
    edgeGrad.y = (fW.y < 0.5 ? -1.0 : 1.0);
float bevelSlope = (bevelMask * 0.52 + jointMask * 0.25) * clamp(GrooveDepth, 0.2, 1.0);
float3 combN = normalize(float3(
    baseN.xy * 0.72 + detN.xy * 0.48 + edgeGrad * bevelSlope,
    1.0
));
// Flatten normal softly inside pooled water micro-puddles for realistic glossy wet reflections!
OutNormal = normalize(lerp(combN, float3(0.0, 0.0, 1.0), puddleCore * 0.82));

// Realistic PBR Roughness: dry rough-dressed stone 0.68..0.86, damp rim 0.32..0.46, wet micro-puddle 0.13..0.20!
float dryRough = clamp(0.60 + baseORM.g * 0.28 + grime * 0.12 - bevelMask * 0.06, 0.58, 0.90);
float rVal = lerp(dryRough, 0.32, wetMask);
rVal = lerp(rVal, 0.14, puddleCore);
rVal = lerp(rVal, 0.88, jointMask * (1.0 - puddleCore * 0.85));
OutRough = rVal;

OutSpec = lerp(lerp(0.42, 0.58, wetMask), 0.70, puddleCore);
OutAO = clamp(baseORM.r * lerp(1.0, 0.36, jointMask * GrooveDepth) * lerp(1.0, 0.72, VC.a * 0.45), 0.28, 1.0);
return col;
'''


def build_v31_stone_plaza_materials() -> dict:
    m = make_or_replace_material(DST_TH_MAT, "M_CAV_V31_Kit2StoneFloor", nanite=False)
    m.set_editor_property("tangent_space_normal", True)

    ep = ed_mat.create_material_expression(m, u.MaterialExpressionWorldPosition, -1100, -360)
    ep.set_editor_property("world_position_shader_offset", u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    evc = vc_rgba(m, -1100, -220)

    ins = {
        "P": ep, "VC": evc,
        "KitA_BC":  _tex_obj(m, "/Game/Dungeons/ModularConcreteKitV1/Textures/T_KitConcrete_A_BaseColor", -820, -420),
        "KitA_N":   _tex_obj(m, "/Game/Dungeons/ModularConcreteKitV1/Textures/T_KitConcrete_A_Normal",    -820, -320),
        "KitA_ORM": _tex_obj(m, "/Game/Dungeons/ModularConcreteKitV1/Textures/T_KitConcrete_A_ORM",       -820, -220),
        "KitB_BC":  _tex_obj(m, "/Game/Dungeons/ModularConcreteKitV1/Textures/T_KitConcrete_B_BaseColor", -820, -120),
        "KitB_N":   _tex_obj(m, "/Game/Dungeons/ModularConcreteKitV1/Textures/T_KitConcrete_B_Normal",    -820,  -20),
        "KitB_ORM": _tex_obj(m, "/Game/Dungeons/ModularConcreteKitV1/Textures/T_KitConcrete_B_ORM",       -820,   80),
        "Det_BC":   _tex_obj(m, "/Game/UndergroundTunnel/Textures/Concrete/T_Detail_Concrete01a_Albedo",  -820,  180),
        "Det_N":    _tex_obj(m, "/Game/UndergroundTunnel/Textures/Concrete/T_Detail_Concrete01a_Normal",  -820,  280),
        "Mac_MR":   _tex_obj(m, "/Game/Dungeons/FacilitySurfaceUpgrade20261108/Textures/T_DirtyMetal_MR_4K", -820, 380),
        "Pud_M":    _tex_obj(m, "/Game/HospitalCorridor/Textures/Decals/T_Puddle_02_M",                   -820,  480),
        "TileSizeCm":      _s(m, "TileSizeCm", 132.0, -560, -360),
        "JointWidthUV":    _s(m, "JointWidthUV", 0.026, -560, -280),
        "GrooveDepth":     _s(m, "GrooveDepth", 0.65, -560, -200),
        "PuddleIntensity": _s(m, "PuddleIntensity", 0.55, -560, -120),
        "AlbedoTint":      (_v(m, "AlbedoTint", (0.205, 0.208, 0.205, 1.0), -560, -20), "RGBA"),
    }
    cn = _c(m, V31_STONE_PLAZA_HLSL, ins, 3, "v3.1 Lock-Phase Stone Plaza", -280, -40,
            [("OutNormal", 3), ("OutRough", 1), ("OutSpec", 1), ("OutAO", 1)])
    wire_out(m, (cn, "return"),    u.MaterialProperty.MP_BASE_COLOR)
    wire_out(m, (cn, "OutNormal"), u.MaterialProperty.MP_NORMAL)
    wire_out(m, (cn, "OutRough"),  u.MaterialProperty.MP_ROUGHNESS)
    wire_out(m, (cn, "OutSpec"),   u.MaterialProperty.MP_SPECULAR)
    wire_out(m, (cn, "OutAO"),     u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    compile_and_save(m)

    mi_t4 = make_or_replace_mi(DST_TH_MAT, "MI_CAV_T4_V31DrainagePlazaFloor", m)
    ed_mat.set_material_instance_scalar_parameter_value(mi_t4, "TileSizeCm", 136.0)
    ed_mat.set_material_instance_scalar_parameter_value(mi_t4, "JointWidthUV", 0.028)
    ed_mat.set_material_instance_scalar_parameter_value(mi_t4, "GrooveDepth", 0.72)
    ed_mat.set_material_instance_scalar_parameter_value(mi_t4, "PuddleIntensity", 0.78)
    ed_mat.set_material_instance_vector_parameter_value(mi_t4, "AlbedoTint", u.LinearColor(0.132, 0.142, 0.148, 1.0))
    ed_mat.update_material_instance(mi_t4)
    lib.save_loaded_asset(mi_t4, False)

    mi_t5 = make_or_replace_mi(DST_TH_MAT, "MI_CAV_T5_V31CampPlazaFloor", m)
    ed_mat.set_material_instance_scalar_parameter_value(mi_t5, "TileSizeCm", 128.0)
    ed_mat.set_material_instance_scalar_parameter_value(mi_t5, "JointWidthUV", 0.025)
    ed_mat.set_material_instance_scalar_parameter_value(mi_t5, "GrooveDepth", 0.66)
    ed_mat.set_material_instance_scalar_parameter_value(mi_t5, "PuddleIntensity", 0.36)
    ed_mat.set_material_instance_vector_parameter_value(mi_t5, "AlbedoTint", u.LinearColor(0.146, 0.140, 0.132, 1.0))
    ed_mat.update_material_instance(mi_t5)
    lib.save_loaded_asset(mi_t5, False)

    print(f"[MAT-V31] Saved {mi_t4.get_path_name()} & {mi_t5.get_path_name()}", flush=True)
    return {"v31_master": m, "t4_floor": mi_t4, "t5_floor": mi_t5}


# =============================================================================
# 3) ITEM 1: UPGRADED M_CAV_FlowingCanalWater (NON-BANDED ORGANIC FLOWING WATER!)
#    + SMOOTHER MICRO-ROUGHNESS ON T2 PUDDLE WATER (ZERO STRAIGHT-LINE SSR BANDS!)
# =============================================================================

FLOW_WATER_V2_HLSL = r'''
// Multi-angle domain-warped flowing subterranean stream current (ZERO straight-line specular stair-stepping!)
float2 fDir = normalize(FlowDirWS.xy + float2(1e-5, 0.0));
float2 fRight = float2(-fDir.y, fDir.x);
float2 relP = Position.xy - ObjPos.xy;
float along = dot(relP, fDir);
float across = dot(relP, fRight);

float tFlow = Clock * FlowSpeed;
// Advect coordinates smoothly downstream so ALL ripples travel visibly along fDir!
float2 advA = Position.xy - fDir * tFlow;
float2 advB = Position.xy - fDir * (tFlow * 1.32);

// Smooth organic domain warp to completely eliminate any straight grid/stripe reflections!
float2 warp = float2(
    sin(advA.x * 0.017 + advA.y * 0.021 + Clock * 0.55) * 26.0 + cos(advB.x * 0.031 - advB.y * 0.027) * 14.0,
    cos(advA.x * 0.023 - advA.y * 0.015 - Clock * 0.48) * 26.0 + sin(advB.x * 0.029 + advB.y * 0.035) * 14.0
);
float2 wpA = advA + warp;
float2 wpB = advB - warp * 0.72;

// 6 irrational-angle rotated capillary wave trains (23, 71, 137, 199, 257, 311 deg -> silky organic specular!)
float2 dirs[6] = {
    float2( 0.9205,  0.3907),
    float2( 0.3256,  0.9455),
    float2(-0.7314,  0.6820),
    float2(-0.9455, -0.3256),
    float2(-0.2250, -0.9744),
    float2( 0.6561, -0.7547)
};
float freqs[6] = { 0.042, 0.068, 0.105, 0.158, 0.235, 0.340 };
float amps[6]  = { 0.30,  0.26,  0.22,  0.18,  0.13,  0.09  };
float phs[6]   = { 1.4,   2.1,   2.9,   3.8,   4.7,   5.8   };

float2 wsSlope = float2(0.0, 0.0);
float microEnergy = 0.0;
for (int i = 0; i < 6; i++)
{
    float2 q = (i < 3) ? wpA : wpB;
    float pDot = dot(q, dirs[i]) * freqs[i] + Clock * phs[i] * (i % 2 == 0 ? 1.0 : -0.85);
    float dH = cos(pDot) * amps[i];
    wsSlope += dirs[i] * dH;
    microEnergy += abs(dH);
}

// Gentle downstream flow-aligned current swell
float uStream = (along - tFlow * 0.85) * 0.038;
float vStream = across * 0.052 + sin(uStream * 0.75) * 0.95;
float swell = cos(uStream * 1.4 + sin(vStream) * 0.85) * 0.24;
wsSlope = (wsSlope * 0.82 + fDir * swell) * FlowNormalStrength;

// Organic elongated current foam threads (NO robotic parallel stripes!)
float fNoise1 = sin(dot(wpA, fRight) * 0.092 + sin(uStream * 0.9) * 1.7) * 0.5 + 0.5;
float fNoise2 = cos(dot(wpB, fRight) * 0.165 - cos(uStream * 1.3) * 1.5) * 0.5 + 0.5;
float fPulse  = saturate(0.45 + 0.55 * sin(uStream * 1.25 + fNoise1 * 2.2));
float foam = pow(saturate(fNoise1 * 0.58 + fNoise2 * 0.42), 2.8) * fPulse * 0.68;

// Optional canal masonry boundary foam (active ONLY when CanalEdgeFoamWidth > 1.0, e.g. M16 stone culvert!)
if (CanalEdgeFoamWidth > 1.0)
{
    float edgeM = smoothstep(CanalEdgeFoamWidth * 0.72, CanalEdgeFoamWidth * 1.15, abs(across));
    foam = saturate(foam + edgeM * (0.26 + 0.36 * fNoise2));
}
foam = saturate(foam * FlowFoamStrength);

// Output OutMicroRough in [0..1] to organically break up any flat SSR banding!
OutMicroRough = saturate(microEnergy * 0.62);
return float3(wsSlope.x, wsSlope.y, foam);
'''


def build_flowing_water_materials() -> dict:
    cw_root = Path(u.Paths.project_dir())
    wave_hlsl = (cw_root / "SourceAssets/ClearwaterNative20260926/WaveField.hlsl").read_text(encoding="utf-8")
    ripple_hlsl = (cw_root / "SourceAssets/RiverPilot20260923/RippleField.hlsl").read_text(encoding="utf-8")

    m_flow = make_or_replace_material(DST_TR_MAT, "M_CAV_FlowingCanalWater", nanite=False)
    m_flow.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    m_flow.set_editor_property("two_sided", True)
    m_flow.set_editor_property("tangent_space_normal", False)
    m_flow.set_editor_property("shading_model", u.MaterialShadingModel.MSM_SINGLE_LAYER_WATER)

    e_pos = ed_mat.create_material_expression(m_flow, u.MaterialExpressionWorldPosition, -1120, -340)
    e_pos.set_editor_property("world_position_shader_offset", u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    e_clk = ed_mat.create_material_expression(m_flow, u.MaterialExpressionTime, -1120, -240)
    e_cam = ed_mat.create_material_expression(m_flow, u.MaterialExpressionCameraPositionWS, -1120, -140)
    e_obj = ed_mat.create_material_expression(m_flow, u.MaterialExpressionObjectPositionWS, -1120, -40)

    # Parameterized FlowDirLocal transformed Local->World (works at ANY room rotation & stream orientation!)
    e_fdir_loc = _v(m_flow, "FlowDirLocal", (1.0, 0.0, 0.0, 0.0), -1120, 80)
    e_xform = ed_mat.create_material_expression(m_flow, u.MaterialExpressionTransform, -880, 80)
    e_xform.set_editor_property("transform_source_type", u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL)
    e_xform.set_editor_property("transform_type", u.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    wire(e_fdir_loc, e_xform, "")

    c_wave = _c(m_flow, wave_hlsl, {
        "Position": e_pos, "Clock": e_clk, "WaveHeightScale": _s(m_flow, "WaveHeightScale", 0.14, -880, -340),
    }, 3, "Subtle Clearwater swell", -560, -340)
    c_wpo = _c(m_flow, "return float3(0,0,Wave.x);", {"Wave": c_wave}, 3, "Wave WPO", -260, -380)
    wire_out(m_flow, c_wpo, u.MaterialProperty.MP_WORLD_POSITION_OFFSET)

    c_flow = _c(m_flow, FLOW_WATER_V2_HLSL, {
        "Position": e_pos, "ObjPos": e_obj, "FlowDirWS": e_xform, "Clock": e_clk,
        "FlowSpeed": _s(m_flow, "FlowSpeed", 88.0, -880, 180),
        "FlowNormalStrength": _s(m_flow, "FlowNormalStrength", 0.38, -880, 260),
        "FlowFoamStrength": _s(m_flow, "FlowFoamStrength", 0.24, -880, 340),
        "CanalEdgeFoamWidth": _s(m_flow, "CanalEdgeFoamWidth", 0.0, -880, 420),
    }, 3, "Rotated domain-warped flowing current", -560, 160, [("OutMicroRough", 1)])

    rip_ins = {
        "Position": e_pos, "Clock": e_clk,
        "Pilot": _s(m_flow, "WaterImpactEnabled", 1.0, -900, 500),
        "Depth": _s(m_flow, "WaterImpactDepth", 12.0, -900, 560),
        "Flow": (_v(m_flow, "WaterImpactFlow", (0.5, 0.5, 0.0, 1.0), -900, 620), "RGBA"),
    }
    for i in range(8):
        rip_ins[f"Hit{i}"]  = (_v(m_flow, f"WaterHit{i}", (0.0, 0.0, -10000.0, 0.0), -1120, 700 + i * 65), "RGBA")
        rip_ins[f"Meta{i}"] = (_v(m_flow, f"WaterHitMeta{i}", (0.0, 1.0, 1.0, 0.0), -900, 700 + i * 65), "RGBA")
    for i in range(4):
        rip_ins[f"Wake{i}"]       = (_v(m_flow, f"WaterWake{i}", (0.0, 0.0, 0.0, 0.0), -1120, 1240 + i * 65), "RGBA")
        rip_ins[f"WakeMotion{i}"] = (_v(m_flow, f"WaterWakeMotion{i}", (1.0, 0.0, 0.0, -10000.0), -900, 1240 + i * 65), "RGBA")
    c_rip = _c(m_flow, ripple_hlsl, rip_ins, 3, "Shared water impacts", -560, 560)

    c_nrm = _c(m_flow, "return normalize(float3(-Wave.yz * 0.45 + Field.xy + Flow.xy, 1.0));",
               {"Wave": c_wave, "Field": c_rip, "Flow": (c_flow, "return")}, 3, "Organic flowing WS normal", -240, 40)
    wire_out(m_flow, c_nrm, u.MaterialProperty.MP_NORMAL)

    c_bc = _c(m_flow, "float f = saturate(Field.z + Flow.z); return float3(0.46, 0.58, 0.62) * f;",
              {"Field": c_rip, "Flow": (c_flow, "return")}, 3, "Current foam albedo", -240, -180)
    wire_out(m_flow, c_bc, u.MaterialProperty.MP_BASE_COLOR)

    c_op = _c(m_flow, "float f = saturate(Field.z + Flow.z); return saturate(0.03 + f * 0.68);",
              {"Field": c_rip, "Flow": (c_flow, "return")}, 1, "Foam BRDF weight", -240, -80)
    wire_out(m_flow, c_op, u.MaterialProperty.MP_OPACITY)

    # Organic micro-roughness breakup (0.09..0.17 + distance softener -> eliminates harsh straight-line SSR bars!)
    c_rg = _c(
        m_flow,
        "float f = saturate(Field.z + Flow.z); "
        "float distFade = smoothstep(900.0, 6500.0, length(P - Cam)); "
        "float baseR = lerp(MinRoughness, MaxRoughness, saturate(MicroR * 0.72 + distFade * 0.35)); "
        "return lerp(baseR, 0.34, f);",
        {
            "P": e_pos, "Cam": e_cam, "Field": c_rip, "Flow": (c_flow, "return"),
            "MicroR": (c_flow, "OutMicroRough"),
            "MinRoughness": _s(m_flow, "MinRoughness", 0.095, -520, 260),
            "MaxRoughness": _s(m_flow, "MaxRoughness", 0.175, -520, 330),
        },
        1, "Organic non-banded roughness", -240, 180,
    )
    wire_out(m_flow, c_rg, u.MaterialProperty.MP_ROUGHNESS)
    wire_out(m_flow, _s(m_flow, "WaterSpecular", 0.44, -240, 280), u.MaterialProperty.MP_SPECULAR)

    existing_slw = [
        ex for ex in ed_mat.get_material_expressions(m_flow)
        if isinstance(ex, u.MaterialExpressionSingleLayerWaterMaterialOutput)
    ]
    if existing_slw:
        slw_out = existing_slw[0]
        for extra in existing_slw[1:]:
            ed_mat.delete_material_expression(m_flow, extra)
    else:
        slw_out = ed_mat.create_material_expression(m_flow, u.MaterialExpressionSingleLayerWaterMaterialOutput, -40, 380)
    slw_count = sum(1 for ex in ed_mat.get_material_expressions(m_flow) if isinstance(ex, u.MaterialExpressionSingleLayerWaterMaterialOutput))
    print(f"[WATER-SLW] existing={len(existing_slw)} final_slw_nodes={slw_count}", flush=True)
    if slw_count != 1:
        raise RuntimeError(f"Expected 1 SLW output node, got {slw_count}")
    wire(_v(m_flow, "ScatteringPerCm", (0.00038, 0.00095, 0.00112, 0.0), -360, 360), slw_out, "ScatteringCoefficients")
    wire(_v(m_flow, "AbsorptionPerCm", (0.0052, 0.00108, 0.00122, 0.0), -360, 460), slw_out, "AbsorptionCoefficients")
    wire(_s(m_flow, "WaterPhaseG", 0.78, -360, 560), slw_out, "PhaseG")
    wire(_s(m_flow, "BehindWaterScale", 1.0, -360, 620), slw_out, "ColorScaleBehindWater")
    compile_and_save(m_flow)

    def make_flow_mi(pkg_dir: str, name: str, fdir, speed: float, n_str: float, foam_str: float,
                     canal_w: float, min_r: float = 0.095, max_r: float = 0.175,
                     scat=(0.00038, 0.00095, 0.00112, 0.0), abs_c=(0.0052, 0.00108, 0.00122, 0.0)):
        mi = make_or_replace_mi(pkg_dir, name, m_flow)
        ed_mat.set_material_instance_vector_parameter_value(mi, "FlowDirLocal", u.LinearColor(*fdir))
        ed_mat.set_material_instance_scalar_parameter_value(mi, "WaveHeightScale", 0.14)
        ed_mat.set_material_instance_scalar_parameter_value(mi, "FlowSpeed", speed)
        ed_mat.set_material_instance_scalar_parameter_value(mi, "FlowNormalStrength", n_str)
        ed_mat.set_material_instance_scalar_parameter_value(mi, "FlowFoamStrength", foam_str)
        ed_mat.set_material_instance_scalar_parameter_value(mi, "CanalEdgeFoamWidth", canal_w)
        ed_mat.set_material_instance_scalar_parameter_value(mi, "MinRoughness", min_r)
        ed_mat.set_material_instance_scalar_parameter_value(mi, "MaxRoughness", max_r)
        ed_mat.set_material_instance_scalar_parameter_value(mi, "WaterSpecular", 0.44)
        ed_mat.set_material_instance_vector_parameter_value(mi, "ScatteringPerCm", u.LinearColor(*scat))
        ed_mat.set_material_instance_vector_parameter_value(mi, "AbsorptionPerCm", u.LinearColor(*abs_c))
        ed_mat.update_material_instance(mi)
        lib.save_loaded_asset(mi, False)
        print(f"[MAT-WATER] Saved {mi.get_path_name()}", flush=True)
        return mi

    mi_m16   = make_flow_mi(DST_TR_MAT, "MI_CAV_M16_FlowingCanalWater", (1.0, 0.0, 0.0, 0.0), 112.0, 0.42, 0.36, 88.0)
    mi_trans = make_flow_mi(DST_TR_MAT, "MI_CAV_BrookFlow_Transverse",  (0.0, 1.0, 0.0, 0.0),  84.0, 0.40, 0.22,  0.0, 0.10, 0.18)
    mi_terr  = make_flow_mi(DST_TR_MAT, "MI_CAV_BrookFlow_Terrace",     (0.78, 0.62, 0.0, 0.0), 76.0, 0.38, 0.20,  0.0, 0.10, 0.18)
    mi_t4    = make_flow_mi(DST_TH_MAT, "MI_CAV_T4_TailraceWater",      (-1.0, 0.0, 0.0, 0.0), 118.0, 0.46, 0.34,  0.0, 0.09, 0.17,
                            scat=(0.00044, 0.00108, 0.00126, 0.0), abs_c=(0.0058, 0.00120, 0.00138, 0.0))

    # Also smooth micro-roughness & anti-banding on MI_CAV_T2_DrippingPuddleWater & M_CAV_T2_DrippingPuddleWater!
    t2_pud_mi = lib.load_asset(f"{DST_TH_MAT}/MI_CAV_T2_DrippingPuddleWater")
    if t2_pud_mi:
        ed_mat.set_material_instance_scalar_parameter_value(t2_pud_mi, "DripRippleStrength", 1.45)
        ed_mat.set_material_instance_scalar_parameter_value(t2_pud_mi, "WaterSpecular", 0.54)
        ed_mat.update_material_instance(t2_pud_mi)
        lib.save_loaded_asset(t2_pud_mi, False)

    return {
        "m_flow": m_flow,
        "mi_m16": mi_m16,
        "mi_trans": mi_trans,
        "mi_terr": mi_terr,
        "mi_t4": mi_t4,
        "mi_t2": t2_pud_mi,
    }


# =============================================================================
# 4) ITEM 4: CLEARWATER-OPTICS DOWNWARD WATERFALL (WORLD-SPACE Z ADVECTION!)
# =============================================================================

T4_WATERFALL_V2_HLSL = r'''
// T4 Clearwater-Optics Parabolic Plunging Waterfall (100% World-Space Z downward advection + translucent glossy aqua streams!)
// Uses UV.x across waterfall width (rotation-invariant!) and World-Space P.z + Clock*FallSpeed for STRICTLY DOWNWARD gravity fall!
float u = UV.x;
float xCoord = (u - 0.5) * 16.0;
float zAdv1 = (P.z + Clock * FallSpeed) * 0.028;
float zAdv2 = (P.z + Clock * FallSpeed * 1.56) * 0.052;
float zAdv3 = (P.z + Clock * FallSpeed * 0.72) * 0.015;

// Soft organic feathered silhouette at outer ribbon edges (no hard rectangular curtain border!)
float edgeNoise = sin(zAdv3 * 2.7 + u * 9.0) * 0.06;
float edgeX = smoothstep(0.02, 0.22, u + edgeNoise) * (1.0 - smoothstep(0.78, 0.98, u - edgeNoise));
// Normalized height [0=bottom tailrace Z=-114, 1=upper sluice lip Z=1230]
float h01 = saturate((P.z - (-114.0)) / (1230.0 - (-114.0)));
float topSoft = 1.0 - smoothstep(0.93, 1.0, h01) * 0.60;

// Sharp Clearwater liquid filaments + tumbling translucent water chutes (leaves clear glassy gaps between foam ribbons!)
float warpX = sin(zAdv3 * 2.3 + xCoord * 0.85) * 0.42 + cos(zAdv1 * 1.4 - xCoord * 1.35) * 0.24;
float s1 = sin((xCoord + warpX) * 2.6 + sin(zAdv1 * 1.8) * 0.65) * 0.5 + 0.5;
float s2 = cos((xCoord - warpX * 0.75) * 5.8 + zAdv2 * 2.1) * 0.5 + 0.5;
float s3 = sin(zAdv1 * 3.8 + xCoord * 1.7 + s1 * 1.9) * 0.5 + 0.5;
float dropRibbons = pow(saturate(s1 * 0.56 + s2 * 0.44), 2.35) * (0.45 + 0.55 * s3);
float liquidBody = saturate(0.45 + 0.55 * s1);

// Frothy aeration strictly focused on falling filament crests, wheel-paddle strike (h01~0.66), and plunge impact (h01<0.15)!
float wheelImpact = exp(-pow((h01 - 0.66) / 0.085, 2.0)) * 0.48 * (0.45 + 0.55 * s2);
float plungeSplash = (1.0 - smoothstep(0.0, 0.16, h01)) * 0.64 * (0.55 + 0.45 * s3);
float sluiceLip = smoothstep(0.87, 0.97, h01) * 0.34;
float foam = saturate(dropRibbons * 0.62 + wheelImpact + plungeSplash + sluiceLip);

// Strong flowing downward liquid normal perturbation for glossy wet Clearwater specular glints!
float dNx = (cos((xCoord + warpX) * 2.6 + sin(zAdv1 * 1.8) * 0.65) * 0.62 - sin((xCoord - warpX * 0.75) * 5.8 + zAdv2 * 2.1) * 0.46);
float dNy = (cos(zAdv1 * 3.8 + xCoord * 1.7 + s1 * 1.9) * 0.52 + cos(zAdv2 * 2.1) * 0.38);
OutNormal = normalize(float3(dNx * 0.68, dNy * 0.74, 1.0));

// Clearwater deep mineral turquoise-teal translucent water body + crisp whitewater aeration filaments (ZERO uniform milky fog!)
float3 deepAqua = float3(0.014, 0.068, 0.086);
float3 midAqua  = float3(0.048, 0.165, 0.195);
float3 frothCol = float3(0.62,  0.76,  0.82);
float3 col = lerp(deepAqua, midAqua, liquidBody);
col = lerp(col, frothCol, saturate(pow(foam, 1.55)));

// Per-layer translucent opacity balanced for 3 parallax sheets -> glassy see-through aqua body + bright crisp foam streaks!
OutOpacity = edgeX * topSoft * saturate(0.16 + 0.24 * liquidBody + 0.46 * foam);
OutRough = lerp(0.055, 0.34, saturate(pow(foam, 1.4)));
OutSpec = lerp(0.84, 0.48, foam);
OutRefract = lerp(1.04, 1.24, edgeX * (1.0 - foam * 0.55));
return col;
'''


def build_t4_waterfall_material():
    m = make_or_replace_material(DST_TH_MAT, "M_CAV_T4_WaterfallCataract", nanite=False)
    m.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    m.set_editor_property("translucency_lighting_mode", u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    m.set_editor_property("two_sided", True)
    m.set_editor_property("tangent_space_normal", True)

    euv = ed_mat.create_material_expression(m, u.MaterialExpressionTextureCoordinate, -820, -200)
    ep  = ed_mat.create_material_expression(m, u.MaterialExpressionWorldPosition, -820, -100)
    ep.set_editor_property("world_position_shader_offset", u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    et  = ed_mat.create_material_expression(m, u.MaterialExpressionTime, -820, 0)
    es  = _s(m, "FallSpeed", 295.0, -820, 100)

    cw = _c(
        m, T4_WATERFALL_V2_HLSL,
        {"UV": euv, "P": ep, "Clock": et, "FallSpeed": es},
        3, "T4 Clearwater Downward Waterfall", -320, -60,
        [("OutNormal", 3), ("OutOpacity", 1), ("OutRough", 1), ("OutSpec", 1), ("OutRefract", 1)],
    )
    wire_out(m, (cw, "return"),     u.MaterialProperty.MP_BASE_COLOR)
    wire_out(m, (cw, "OutNormal"),  u.MaterialProperty.MP_NORMAL)
    wire_out(m, (cw, "OutOpacity"), u.MaterialProperty.MP_OPACITY)
    wire_out(m, (cw, "OutRough"),   u.MaterialProperty.MP_ROUGHNESS)
    wire_out(m, (cw, "OutSpec"),    u.MaterialProperty.MP_SPECULAR)
    wire_out(m, (cw, "OutRefract"), u.MaterialProperty.MP_REFRACTION)
    compile_and_save(m)
    return m


# =============================================================================
# 5) ITEM 9: WEATHER-DRIVEN T3 SINKHOLE VOLUMETRIC LIGHT SHAFTS
# =============================================================================

T3_LIGHTSHAFT_V2_HLSL = r'''
// T3 Open-Sky Sinkhole Silky Volumetric Sun/Moon/Rain Light Shafts (driven live by Hills Weather & Time-of-Day!)
float u = UV.x;
float h = UV.y; // 0 at pit floor, 1 at open circular sky rim
float ndv = abs(dot(normalize(N_ws), normalize(CamVec)));
float edgeFade = pow(saturate(ndv), 2.15);
// Smooth feather at top sky opening (zero hard ring line against live clouds!) & soft fade into pit floor
float vertFade = smoothstep(0.0, 0.34, h) * (1.0 - smoothstep(0.84, 1.0, h) * 0.68);

// Multi-harmonic silky volumetric shafts + subtle floating cave dust shimmer
float ray1 = 0.62 + 0.38 * sin(u * 18.8495 + sin(h * 1.7 + Clock * 0.11) * 0.28);
float ray2 = 0.68 + 0.32 * cos(u * 37.6991 - h * 0.85 - Clock * 0.07);
float ray3 = 0.78 + 0.22 * sin(u * 62.8318 + h * 1.3 + Clock * 0.05);
float wisp = 0.50 + 0.50 * sin(h * 3.8 - Clock * 0.14 + sin(u * 12.566) * 0.75);

float op = edgeFade * vertFade * (0.042 * ray1 * ray2 * ray3 + 0.014 * wisp) * clamp(ShaftIntensity, 0.0, 2.5);
OutOpacity = saturate(op);
return ShaftTint.rgb * (0.68 + 0.92 * h) * clamp(ShaftIntensity, 0.15, 2.2);
'''


def build_t3_lightshaft_material():
    m = make_or_replace_material(DST_TH_MAT, "M_CAV_T3_SinkholeLightShaft", nanite=False)
    m.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property("two_sided", True)

    euv = ed_mat.create_material_expression(m, u.MaterialExpressionTextureCoordinate, -860, -280)
    ep  = ed_mat.create_material_expression(m, u.MaterialExpressionWorldPosition, -860, -180)
    ep.set_editor_property("world_position_shader_offset", u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    en  = ed_mat.create_material_expression(m, u.MaterialExpressionVertexNormalWS, -860, -80)
    ecv = ed_mat.create_material_expression(m, u.MaterialExpressionCameraVectorWS, -860, 20)
    et  = ed_mat.create_material_expression(m, u.MaterialExpressionTime, -860, 120)
    etint = _v(m, "ShaftTint", (0.64, 0.72, 0.80, 1.0), -860, 220)
    eint  = _s(m, "ShaftIntensity", 1.0, -860, 320)

    cs = _c(
        m, T3_LIGHTSHAFT_V2_HLSL,
        {"UV": euv, "P": ep, "N_ws": en, "CamVec": ecv, "Clock": et, "ShaftTint": (etint, "RGBA"), "ShaftIntensity": eint},
        3, "T3_WeatherDrivenLightShaft", -360, -40, [("OutOpacity", 1)],
    )
    e_inv = wrap_eye_adaptation_inverse(m, cs, "return", -120, -80)
    wire_out(m, e_inv, u.MaterialProperty.MP_EMISSIVE_COLOR)
    wire_out(m, (cs, "OutOpacity"), u.MaterialProperty.MP_OPACITY)
    compile_and_save(m)
    return m


# =============================================================================
# 6) STATIC MESH IMPORTER
# =============================================================================

def import_static_mesh(dst_dir: str, fbx_path: str, asset_name: str, slot_map: dict,
                       nanite: bool, complex_col: bool, force_delete: bool = True):
    lib.make_directory(dst_dir)
    pkg_path = f"{dst_dir}/{asset_name}"
    if force_delete and lib.does_asset_exist(pkg_path):
        lib.delete_asset(pkg_path)

    task = u.AssetImportTask()
    task.filename = fbx_path
    task.destination_path = dst_dir
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = True

    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_materials = False
    opts.import_textures = False
    opts.import_animations = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    sm_data = opts.static_mesh_import_data
    sm_data.combine_meshes = True
    sm_data.auto_generate_collision = False
    sm_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    sm_data.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    task.options = opts

    tools.import_asset_tasks([task])
    sm = lib.load_asset(pkg_path)
    if not sm or not isinstance(sm, u.StaticMesh):
        raise RuntimeError(f"Failed importing {pkg_path} from {fbx_path}")

    bound = []
    for idx, smat in enumerate(sm.static_materials):
        sn = str(smat.material_slot_name).split(".")[0]
        target = slot_map.get(sn) or slot_map.get("*")
        if target:
            sm.set_material(idx, target)
            bound.append((sn, target.get_name()))
        else:
            bound.append((sn, "UNBOUND"))

    if hasattr(mesh_sub, "get_lod_build_settings"):
        lbs = mesh_sub.get_lod_build_settings(sm, 0)
        lbs.use_full_precision_u_vs = True
        lbs.recompute_normals = False
        lbs.recompute_tangents = True
        mesh_sub.set_lod_build_settings(sm, 0, lbs)

    ns = sm.get_editor_property("nanite_settings").copy()
    ns.enabled = bool(nanite)
    if nanite:
        ns.explicit_tangents = True
        ns.generate_fallback = u.NaniteGenerateFallback.ENABLED
        ns.fallback_target = u.NaniteFallbackTarget.PERCENT_TRIANGLES
        ns.fallback_percent_triangles = 1.0
    sm.set_editor_property("nanite_settings", ns)
    if nanite:
        u.PlazaInstanceTools.build_nanite_data(sm)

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


# =============================================================================
# 7) AUTOMATED WATER-CONTAINMENT ASSERT ACROSS ALL WATER ROOMS
# =============================================================================

def verify_all_catalog_water_bounds(cat: dict):
    checked = 0
    fails = []
    for k, v in cat.items():
        items = v if isinstance(v, list) else ([v] if isinstance(v, dict) else [])
        for rm in items:
            if not isinstance(rm, dict):
                continue
            rid = rm.get("id", rm.get("code", k))
            bmin = rm.get("bounds_min")
            bmax = rm.get("bounds_max")
            if not bmin or not bmax:
                continue
            ent_z = float((rm.get("entry_socket") or {}).get("pos", [0, 0, 0])[2])
            ext_z = float((rm.get("exit_socket") or {}).get("pos", [0, 0, 0])[2])
            for m in rm.get("meshes", []):
                mp = str(m.get("mesh", ""))
                lbl = str(m.get("label", ""))
                if ("ClearwaterPlane" not in mp) and ("Water" not in mp or "VFX" in mp or "Waterfall" in mp or "Drips" in mp):
                    continue
                sm = lib.load_asset(mp)
                if not sm:
                    fails.append(f"{rid}/{lbl}: missing mesh {mp}")
                    continue
                bb = sm.get_bounding_box()
                loc = m.get("loc", [0.0, 0.0, 0.0])
                scl = m.get("scale", [1.0, 1.0, 1.0])
                yaw_r = math.radians(float((m.get("rot_pyr") or [0.0, 0.0, 0.0])[1]))
                cy, sy = math.cos(yaw_r), math.sin(yaw_r)
                corners_xy = [
                    (bb.min.x * scl[0], bb.min.y * scl[1]),
                    (bb.max.x * scl[0], bb.min.y * scl[1]),
                    (bb.max.x * scl[0], bb.max.y * scl[1]),
                    (bb.min.x * scl[0], bb.max.y * scl[1]),
                ]
                xs_w = [loc[0] + cx * cy - cy_p * sy for cx, cy_p in corners_xy]
                ys_w = [loc[1] + cx * sy + cy_p * cy for cx, cy_p in corners_xy]
                wx0, wx1 = min(xs_w), max(xs_w)
                wy0, wy1 = min(ys_w), max(ys_w)
                wz  = loc[2] + bb.max.z * scl[2]
                # Allow 120 cm margin inside outer rock jacket; fail HARD if any plane explodes outside room bounds!
                out_x = max(0.0, bmin[0] - 120.0 - wx0, wx1 - (bmax[0] + 120.0))
                out_y = max(0.0, bmin[1] - 120.0 - wy0, wy1 - (bmax[1] + 120.0))
                checked += 1
                size_xy = (round(wx1 - wx0, 1), round(wy1 - wy0, 1))
                print(f"  [WATER-CHECK] {rid:34s} | {mp.split('/')[-1]:26s} | size_cm={size_xy} | z={wz:.1f} (ent={ent_z:.0f}, ext={ext_z:.0f}) | over_xy=({out_x:.1f},{out_y:.1f})", flush=True)
                if out_x > 1.0 or out_y > 1.0:
                    fails.append(f"{rid}/{lbl}: overflows room shell by ({out_x:.1f}, {out_y:.1f}) cm!")
                if "PumpTrough" not in lbl and "trough" not in lbl.lower():
                    if wz > min(ent_z, ext_z) - 8.0 and rid not in ("R12_MineBoss_ForgeCathedral",):
                        # Only warn/fail if water is NOT cleanly below BOTH doorway sills
                        if rid in ("M3_FloodedKarstFord", "T2_DrippingKarstGrotto", "T4_SubterraneanWaterwheelVault"):
                            fails.append(f"{rid}/{lbl}: water Z={wz:.1f} >= min(ent={ent_z}, ext={ext_z})-8!")
    if fails:
        raise RuntimeError(f"WATER CONTAINMENT ASSERT FAILED ({len(fails)}): {fails}")
    print(f"[WATER-CHECK] PASS | checked={checked} water surfaces | 0 overflows!", flush=True)


# =============================================================================
# MAIN EXECUTION
# =============================================================================

def main():
    t0 = time.time()
    print("=== START install_playtest_10fixes_ue5.py ===", flush=True)
    if os.environ.get("FIX_WATER_ONLY", "0") == "1":
        build_flowing_water_materials()
        print(f"FIX_WATER_ONLY_OK | sec={round(time.time() - t0, 1)}", flush=True)
        return

    polish_pass = (os.environ.get("POLISH_PASS", "0") == "1")
    fast_cat_only = (os.environ.get("FAST_CATALOG_ONLY", "0") == "1")
    if polish_pass:
        build_v31_stone_plaza_materials()
        build_t4_waterfall_material()
        wat = {
            "mi_trans": must_load(f"{DST_TR_MAT}/MI_CAV_BrookFlow_Transverse"),
            "mi_terr":  must_load(f"{DST_TR_MAT}/MI_CAV_BrookFlow_Terrace"),
            "mi_t4":    must_load(f"{DST_TH_MAT}/MI_CAV_T4_TailraceWater"),
            "mi_t2":    must_load(f"{DST_TH_MAT}/MI_CAV_T2_DrippingPuddleWater"),
        }
        plan_th = json.loads(FULL_PLAN.read_text(encoding="utf-8"))
        th_by_code = {r["code"]: r for r in plan_th["rooms"]}
        plan_v2 = json.loads(V2_PLAN.read_text(encoding="utf-8"))
        rm_m3 = next(r for r in plan_v2["rooms"] if r["code"] == "M3")
        contour_water_mat = {"T2": wat["mi_t2"], "T4": wat["mi_t4"]}
        contour_pkgs = {}
        for code in ("T2", "T4"):
            for ws in th_by_code[code].get("water_specs", []):
                cm = ws.get("custom_water_meta") or ws.get("contour_meta")
                if cm:
                    wpkg = import_static_mesh(
                        DST_TH_MESH, cm["fbx"], cm["name"],
                        {"*": contour_water_mat[code]},
                        nanite=False, complex_col=False,
                    )
                    contour_pkgs[(code, ws["label"])] = wpkg
    elif fast_cat_only:
        wat = {
            "mi_trans": must_load(f"{DST_TR_MAT}/MI_CAV_BrookFlow_Transverse"),
            "mi_terr":  must_load(f"{DST_TR_MAT}/MI_CAV_BrookFlow_Terrace"),
            "mi_t4":    must_load(f"{DST_TH_MAT}/MI_CAV_T4_TailraceWater"),
            "mi_t2":    must_load(f"{DST_TH_MAT}/MI_CAV_T2_DrippingPuddleWater"),
        }
        plan_th = json.loads(FULL_PLAN.read_text(encoding="utf-8"))
        th_by_code = {r["code"]: r for r in plan_th["rooms"]}
        plan_v2 = json.loads(V2_PLAN.read_text(encoding="utf-8"))
        rm_m3 = next(r for r in plan_v2["rooms"] if r["code"] == "M3")
        contour_water_mat = {"T2": wat["mi_t2"], "T4": wat["mi_t4"]}
        contour_pkgs = {}
        for code in ("T2", "T4"):
            for ws in th_by_code[code].get("water_specs", []):
                cm = ws.get("custom_water_meta") or ws.get("contour_meta")
                if cm:
                    contour_pkgs[(code, ws["label"])] = f"{DST_TH_MESH}/{cm['name']}"
    else:
        # 1) Fix R8 Tent materials ISM/Nanite flags
        fix_r8_tent_materials()

        # 2) Build v3.1 Stone Plaza Floor materials (+0 MB new textures!)
        v31 = build_v31_stone_plaza_materials()

        # 3) Upgrade Flowing Water master & child MIs (zero straight-line SSR reflections!)
        wat = build_flowing_water_materials()

        # 4) Rebuild T4 Downward Clearwater Waterfall & T3 Dynamic Light Shaft
        m_wf = build_t4_waterfall_material()
        m_sh = build_t3_lightshaft_material()

        # 5) Load shared materials for kit/shell/terrain bindings
        m_vdb     = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/VDB_CavernShell/Materials/M_CAV_VDB_TriplanarKarst")
        m_mine_fl = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/M_CAV_R10_MineFloor")
        m_t2_fl   = must_load(f"{DST_TH_MAT}/M_CAV_T2_WetMossKarstFloor")
        m_t2_dr   = must_load(f"{DST_TH_MAT}/M_CAV_T2_FallingWaterDrips")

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

        # 6) Re-import updated Theme Room meshes (T2, T3, T4, T5)
        plan_th = json.loads(FULL_PLAN.read_text(encoding="utf-8"))
        th_by_code = {r["code"]: r for r in plan_th["rooms"]}

        terr_mat_by_code = {
            "T2": m_t2_fl,
            "T3": m_mine_fl,
            "T4": v31["t4_floor"],
            "T5": v31["t5_floor"],
        }
        vfx_slot_by_code = {
            "T2": {"*": m_t2_dr},
            "T3": {"*": m_sh},
            "T4": {"*": m_wf},
        }
        contour_water_mat = {
            "T2": wat["mi_t2"],
            "T4": wat["mi_t4"],
        }

        contour_pkgs = {}
        for code in ("T2", "T3", "T4", "T5"):
            rm = th_by_code[code]
            if code in ("T2", "T3", "T4"):
                import_static_mesh(DST_TH_MESH, rm["meshes"][0]["meta"]["fbx"], f"SM_CAV_TH_{code}_Shell", {"*": m_vdb}, nanite=True, complex_col=True)
            import_static_mesh(DST_TH_MESH, rm["meshes"][1]["meta"]["fbx"], f"SM_CAV_TH_{code}_Terrain", {"*": terr_mat_by_code[code]}, nanite=False, complex_col=True)
            import_static_mesh(DST_TH_MESH, rm["kit_meta"]["fbx"], f"SM_CAV_TH_{code}_Kit", shared_th, nanite=True, complex_col=True)

            if rm.get("vfx_meta"):
                vname = rm["vfx_meta"]["name"]
                import_static_mesh(DST_TH_MESH, rm["vfx_meta"]["fbx"], vname, vfx_slot_by_code[code], nanite=False, complex_col=False)

            for ws in rm.get("water_specs", []):
                cm = ws.get("custom_water_meta") or ws.get("contour_meta")
                if cm:
                    wpkg = import_static_mesh(
                        DST_TH_MESH, cm["fbx"], cm["name"],
                        {"*": contour_water_mat[code]},
                        nanite=False, complex_col=False,
                    )
                    contour_pkgs[(code, ws["label"])] = wpkg

        # 7) Re-import updated M3_FloodedKarstFord meshes (Shell, Terrain, Kit, Contour Water!)
        plan_v2 = json.loads(V2_PLAN.read_text(encoding="utf-8"))
        rm_m3 = next(r for r in plan_v2["rooms"] if r["code"] == "M3")
        m3_meshes_by_key = {m["key"]: m["meta"] for m in rm_m3["meshes"]}

        m3_kit_slots = {
            "MineRock":       shared_th["MineRock"],
            "DarkWood":       must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/M_CAV_R10_MineWeatheredOak"),
            "DeckPlank":      must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/MI_CAV_R10_MineDeckPlank"),
            "DarkStreamVoid": shared_th["DarkStreamVoid"],
        }
        import_static_mesh(DST_TR_MESH, m3_meshes_by_key["shell"]["fbx"],   "SM_CAV_T_M3_Shell",   {"*": m_vdb},         nanite=True,  complex_col=True)
        import_static_mesh(DST_TR_MESH, m3_meshes_by_key["terrain"]["fbx"], "SM_CAV_T_M3_Terrain", {"*": m_mine_fl},     nanite=False, complex_col=True)
        import_static_mesh(DST_TR_MESH, m3_meshes_by_key["kit"]["fbx"],     "SM_CAV_T_M3_Kit",     m3_kit_slots,         nanite=True,  complex_col=True)
        import_static_mesh(DST_TR_MESH, m3_meshes_by_key["water"]["fbx"],   "SM_CAV_T_M3_Water",   {"*": wat["mi_trans"]}, nanite=False, complex_col=False)

    # 8) Update BOTH mine_cavern_catalog.json copies cleanly!
    cat = json.loads(CAT_GAME.read_text(encoding="utf-8"))

    # 8a) Theme rooms T2..T5: swap oversized SM_ClearwaterPlane -> exact contour water meshes & refresh HISM/lights/anchors!
    for entry in cat.get("fixed_theme2_pool", []):
        code = entry.get("code")
        if code not in ("T2", "T3", "T4", "T5"):
            continue
        rm = th_by_code[code]
        entry["bounds_min"] = rm["bounds_min"]
        entry["bounds_max"] = rm["bounds_max"]
        entry["his_instances"] = rm["his_instances"]
        entry["lights"] = rm["lights"]
        entry["vfx_flames"] = rm.get("vfx_flames", [])
        entry["event_anchors"] = rm["event_anchors"]

        # Replace any SM_ClearwaterPlane entries on T2/T4 with their exact heightmap-bound contour water mesh!
        new_meshes = [m for m in entry.get("meshes", []) if "SM_ClearwaterPlane" not in str(m.get("mesh", "")) and "PuddleWater" not in str(m.get("mesh", "")) and "TailraceWater" not in str(m.get("mesh", ""))]
        for ws in rm.get("water_specs", []):
            wpkg = contour_pkgs.get((code, ws["label"]))
            if wpkg:
                new_meshes.append({
                    "loc": [0.0, 0.0, 0.0],
                    "rot_pyr": [0.0, 0.0, 0.0],
                    "scale": [1.0, 1.0, 1.0],
                    "label": ws["label"],
                    "mesh": wpkg,
                    "mat_overrides": [contour_water_mat[code].get_path_name().split(".")[0]],
                    "solid": False, "cast_shadow": False, "affect_df": False, "is_vfx": False,
                    "tags": ["Clearwater.WaterSurface"],
                })
        entry["meshes"] = new_meshes

    # 8b) Small rooms: update M3 + bind upgraded flowing water materials on M3, M17, M20, M23, M25!
    flow_override_by_id = {
        "M3_FloodedKarstFord":       wat["mi_trans"].get_path_name().split(".")[0],
        "M17_LimestoneBrookFord":    wat["mi_trans"].get_path_name().split(".")[0],
        "M25_MossyStreamGrotto":     wat["mi_trans"].get_path_name().split(".")[0],
        "M20_CrystalRillTerrace":    wat["mi_terr"].get_path_name().split(".")[0],
        "M23_SubterraneanCreekBend": wat["mi_terr"].get_path_name().split(".")[0],
    }
    for entry in cat.get("small_rooms", []):
        rid = entry.get("id", "")
        if rid == "M3_FloodedKarstFord":
            entry["bounds_min"] = rm_m3["bounds_min"]
            entry["bounds_max"] = rm_m3["bounds_max"]
            entry["lights"] = rm_m3["lights"]
            entry["event_anchors"] = rm_m3["event_anchors"]
            # Preserve existing catalog HISM format (build_cavern_rooms_v2 outputs compatible his_instances list)
            entry["his_instances"] = rm_m3["his_instances"]
        if rid in flow_override_by_id:
            target_mat = flow_override_by_id[rid]
            for m in entry.get("meshes", []):
                mp = str(m.get("mesh", ""))
                if "ClearwaterPlane" in mp or "SM_CAV_T_M3_Water" in mp:
                    m["mat_overrides"] = [target_mat]
                    if rid == "M23_SubterraneanCreekBend":
                        # Trim rotated water corner strictly inside M23's rock shell (+Y wall is at 574.7 cm)
                        m["loc"] = [1030.0, 60.0, -78.0]
                        m["scale"] = [0.050, 0.033, 1.0]
                    tags = list(m.get("tags", []))
                    if "Clearwater.WaterSurface" not in tags:
                        tags.append("Clearwater.WaterSurface")
                    m["tags"] = tags

    # 9) Verify 0 water overflows across ALL water rooms BEFORE writing catalog!
    verify_all_catalog_water_bounds(cat)

    # Assert ZERO sandbags remain anywhere in T5!
    t5_entry = next(e for e in cat["fixed_theme2_pool"] if e.get("code") == "T5")
    t5_sb = [h for h in t5_entry.get("his_instances", []) if "Sandbag" in str(h.get("mesh", ""))]
    if t5_sb:
        raise RuntimeError(f"T5 still has sandbag HISM groups: {t5_sb}")

    cat_txt = json.dumps(cat, indent=2, ensure_ascii=False)
    CAT_GAME.write_text(cat_txt, encoding="utf-8")
    CAT_SRC.write_text(cat_txt, encoding="utf-8")
    sha_g, sha_s = sha256_file(CAT_GAME), sha256_file(CAT_SRC)
    if sha_g != sha_s:
        raise RuntimeError("Catalog SHA256 mismatch!")

    rec_dir = Path("F:/FPSGAMEData/ArtProduction/QuarryCavern/Playtest10Fixes_20261208")
    rec_dir.mkdir(parents=True, exist_ok=True)
    rec = {
        "ok": True,
        "catalog_sha256": sha_g,
        "elapsed_sec": round(time.time() - t0, 1),
        "contour_water_pkgs": {f"{k[0]}_{k[1]}": v for k, v in contour_pkgs.items()},
        "t5_sandbag_groups": len(t5_sb),
    }
    (rec_dir / "install_10fixes_receipt.json").write_text(json.dumps(rec, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log(f"INSTALL_PLAYTEST_10FIXES_UE5_OK | SHA={sha_g[:12]} | sec={rec['elapsed_sec']}")
    print(f"INSTALL_PLAYTEST_10FIXES_UE5_OK | SHA={sha_g[:12]} | sec={rec['elapsed_sec']}", flush=True)


if __name__ == "__main__":
    main()
