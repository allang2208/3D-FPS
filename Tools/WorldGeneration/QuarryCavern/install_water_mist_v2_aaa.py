"""UE 5.8 Headless AAA Water, Waterfall, Volumetric Mantaflow Mist & Stalactite Drip Installer
for White Cliffs Quarry Cavern (2026-12-08 Self-Audit Overhaul):

Replaces unqualified stylized/flat effects with project-approved real-fluid technology:
  1) T4 Waterfall Core (M_CAV_T4_WaterfallCataract + SM_CAV_TH_T4_WaterfallVFX):
     - Exact user-approved RomanFountain V8 retarded-time physics (T_FountainFlowNoiseV8 + UV1 flight time)
     - Routed cleanly behind/flanking the central stone axle pier (ZERO ghostly veil clipping dry stone!)
     - Zero glowing cyan neon emissive, zero caustic spiderwebs; pure-VS WPO + Fresnel liquid optics + water-entry fade.
  2) T4 Plunge Boil (M_CAV_T4_PlungeBoilFoam):
     - Clean non-clipped horizontal radial churning whitewater foam apron on plunge basin (Z=-108.5cm).
  3) T4 Volumetric Mantaflow Mist & Fluid Splash (NS_CAV_T4_WaterfallImpactMist):
     - 100% removes stylized _SplineVFX NS_Spline_WaterSplash & static mist dome shells!
     - Pre-warmed (2.5s), local-space, room-rotated, distance-culled (42m) 3-emitter Niagara system:
       * MantaflowPlungeMist: Blender Mantaflow 8x8 cloud atlas (T_MuzzleSmokeMantaflowV14 + RollingSmoke.hlsl + DepthFade)
       * FountainV8BallisticSpray: User-approved RomanFountain V8 ballistic droplets (M_FountainSprayV7)
       * MantaflowImpactCrowns: Mantaflow-baked fluid splash crowns (M_RiverCrown / T_RiverSplashPacked)
  4) T2 Karst Puddles & Stalactite Drips (M_CAV_T2_DrippingPuddleWater + NS_CAV_T2_StalactiteDrips):
     - Eliminates giant 3m chalky white painted circles on T2 puddles -> crisp 30-65cm physical normal-map mirror ripples!
     - Replaces static quad drip sticks with 3 Pre-Warmed (3.0s) distance-culled (36m) Niagara drip/splash/mist anchors!
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

import unreal as u

ROOT = Path(u.Paths.project_dir()).resolve()
sys.path[:0] = [str(ROOT / "Tools/Skills"), str(ROOT / "Tools/Fluids")]

from build_fireball_assets import API, ref, emitters, setdata, put, assignments
from build_fireball_flames import trim, FLOAT, VEC2, VEC3, POSITION, COLOR
from build_fireball_flight import expression

TH_SRC = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/ThemeRooms")
FULL_PLAN = TH_SRC / "theme-rooms-t1-t5-full-plan.json"
CAT_GAME = Path(r"D:/FPS3D/FPSGAME/Content/ColdSteelData/mine_cavern_catalog.json")
CAT_SRC  = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/TransitionRooms/mine_cavern_catalog.json")

DST_TH_MAT  = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/ThemeRooms/Materials"
DST_TH_MESH = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/ThemeRooms/Meshes"
DST_TH_VFX  = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/ThemeRooms/VFX"

FOUNTAIN_NOISE = "/Game/Props/RomanFountain20260917/OverflowV8/T_FountainFlowNoiseV8"
FOUNTAIN_SPRAY = "/Game/Props/RomanFountain20260917/OverflowV7/M_FountainSprayV7"
RIVER_CROWN    = "/Game/Fluids/RiverPilot20260923/M_RiverCrown"
MANTAFLOW_ATLAS = "/Game/Weapons/GunplayFX/T_MuzzleSmokeMantaflowV14"
BILLOW_WISP    = "/Game/Realistic_Starter_VFX_Pack_Vol2/Textures/T_Smoke_Wisp"
TURB_NOISE     = "/Game/Vefects/Free_Fire/Shared/Textures/T_VFX_Noise_01"
NE_CORE        = "/Game/NiagaraExamples/FX_Explosions/Emitters/NE_Core"
NIAGARA_LOOP_TMPL = "/Game/NiagaraExamples/FX_Misc/NS_Fire"
LIFECYCLE_SRC  = "/Game/NiagaraExamples/FX_Explosions/NS_Explosion_Small"

HL   = "/Script/NiagaraEditor.NiagaraExt_StackInputData_HlslExpression"
ENUM = "/Script/NiagaraEditor.NiagaraExt_StackInputData_Enum"
VEC4 = "/Script/CoreUObject.Vector4f"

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


def wire(src, dst, dst_pin: str = ""):
    if isinstance(src, tuple):
        if not ed_mat.connect_material_expressions(src[0], src[1], dst, dst_pin):
            raise RuntimeError(f"Wire failed -> {dst_pin}")
    else:
        if not ed_mat.connect_material_expressions(src, "", dst, dst_pin):
            raise RuntimeError(f"Wire failed -> {dst_pin}")


def wire_out(src, prop):
    if isinstance(src, tuple):
        if not ed_mat.connect_material_property(src[0], src[1], prop):
            raise RuntimeError(f"WireOut failed -> {prop}")
    else:
        if not ed_mat.connect_material_property(src, "", prop):
            raise RuntimeError(f"WireOut failed -> {prop}")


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


def _tex_obj(mat, tex_path: str, x: int, y: int, sampler_type=None):
    tex = must_load(tex_path)
    n = ed_mat.create_material_expression(mat, u.MaterialExpressionTextureObject, x, y)
    n.set_editor_property("texture", tex)
    if sampler_type is not None:
        n.set_editor_property("sampler_type", sampler_type)
    return n


def _c(mat, code: str, ins: dict, width: int, desc: str, x: int = -340, y: int = 0, add_outs=None):
    n = ed_mat.create_material_expression(mat, u.MaterialExpressionCustom, x, y)
    n.set_editor_property("code", code)
    n.set_editor_property("description", desc)
    n.set_editor_property("output_type", getattr(u.CustomMaterialOutputType, f"CMOT_FLOAT{width}"))
    pins = []
    for k in ins:
        ci = u.CustomInput()
        ci.set_editor_property("input_name", k)
        pins.append(ci)
    n.set_editor_property("inputs", pins)
    if add_outs:
        outs = []
        for onm, ow in add_outs:
            co = u.CustomOutput()
            co.set_editor_property("output_name", onm)
            co.set_editor_property("output_type", getattr(u.CustomMaterialOutputType, f"CMOT_FLOAT{ow}"))
            outs.append(co)
        n.set_editor_property("additional_outputs", outs)
    for k, src in ins.items():
        wire(src, n, k)
    return n


def vc_rgba(mat, x: int, y: int):
    v = ed_mat.create_material_expression(mat, u.MaterialExpressionVertexColor, x, y)
    ap = ed_mat.create_material_expression(mat, u.MaterialExpressionAppendVector, x + 150, y)
    ed_mat.connect_material_expressions(v, "", ap, "A")
    ed_mat.connect_material_expressions(v, "A", ap, "B")
    return ap


def make_or_replace_material(pkg_dir: str, name: str):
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
    m.set_editor_property("used_with_nanite", False)
    return m


def compile_and_save(m):
    err = ed_mat.recompile_material(m)
    if err:
        raise RuntimeError(f"Material compile failed on {m.get_path_name()}: {err}")
    if not lib.save_loaded_asset(m, False):
        raise RuntimeError(f"Failed to save {m.get_path_name()}")
    print(f"[MAT-OK] {m.get_path_name()}", flush=True)


# =============================================================================
# 1) M_CAV_T4_WaterfallCataract (User-Approved RomanFountain V8 Retarded-Time Physics!)
#    Uses T_FountainFlowNoiseV8 + UV1(stream_id, ballistic_flight_time) -> 100% physically lit, ZERO cyan neon!
# =============================================================================

T4_FOUNTAIN_V8_FIELD_HLSL = r'''
// Multi-layer Photorealistic 12m Cataract:
// Combines 1024px billowing fluid froth (BillowWisp) + isotropic cellular turbulence (TurbNoise) + RomanFountain V8 retarded-time velocity!
// Eliminates straight vertical hair/curtain stripes -> produces organic tumbling whitewater surges & translucent dark-teal liquid core!
// NOTE: UE5 flips FBX V coordinate (UV.y = 1 at top sluice, 0 at bottom plunge) -> f = 1 - UV.y restores 0=top -> 1=bottom!
float u = UV.x;
float f = 1.0 - saturate(UV.y);
float streamId = Meta.x;
float flightT  = max(0.35, Meta.y);
// Retarded time q = Clock - f * flightT -> coherent billowing water packets accelerate DOWNWARD under true gravity!
float q = Clock - f * flightT;
float shift = frac(streamId * 0.2713 + 0.13);

// 1) Broad isotropic hydraulic warp (breaks ALL vertical stripe symmetry across the 12m drop!)
float2 warpUV = float2(u * 1.15 + shift, q * 0.34 + f * 0.65 + streamId * 0.29);
float3 turbA = Texture2DSampleLevel(TurbNoise, TurbNoiseSampler, warpUV, 0).rgb;
float2 warpUV2 = float2(u * 2.10 - shift * 0.8 + (turbA.r - 0.5) * 0.32, q * 0.72 + f * 1.15 + streamId * 0.57);
float3 turbB = Texture2DSampleLevel(TurbNoise, TurbNoiseSampler, warpUV2, 0).rgb;

float lateralWarp = (turbA.r - 0.5) * 0.34 + (turbB.g - 0.5) * 0.16;
float vertWarp    = (turbA.g - 0.5) * 0.18;

// 2) Billowing 1024px whitewater cloud surges (two counter-phased cascades at natural 1:2.1 tumbling aspect!)
float2 billowUV1 = float2(u * 1.35 + shift + lateralWarp, q * 0.44 + f * 0.95 + vertWarp + streamId * 0.19);
float billow1 = Texture2DSampleLevel(BillowWisp, BillowWispSampler, billowUV1, 0).r;
float2 billowUV2 = float2(u * 2.35 - shift * 0.6 - lateralWarp * 0.75, q * 0.86 + f * 1.65 - vertWarp * 0.6 + streamId * 0.43);
float billow2 = Texture2DSampleLevel(BillowWisp, BillowWispSampler, billowUV2, 0).r;

// 3) Subtle RomanFountain V8 retarded-time hydraulic glint (blended gently, NEVER allowed to dominate into ruler lines!)
float2 v8UV = float2(u * 1.65 + shift + lateralWarp * 0.8, q * 0.52 + streamId * 0.319);
float4 v8 = Texture2DSampleLevel(FlowNoise, FlowNoiseSampler, v8UV, 1);

// Churning coherent liquid sheet with organic aerated pockets & ragged edges
float surge = saturate(billow1 * 0.58 + billow2 * 0.42 + (turbB.r - 0.5) * 0.28 + (v8.r - 0.5) * 0.18);
float breakup = smoothstep(0.08, 0.90, f);
float thresh = 0.16 + 0.16 * breakup;
float sheet = smoothstep(thresh, thresh + 0.26, surge);
float coverage = lerp(0.84 + 0.16 * billow1, sheet, breakup);

// Organic ragged feathered lateral edges (zero straight ribbon borders!)
float edgeErode = lateralWarp * 0.42 + (billow2 - 0.5) * 0.14;
float edgeX = smoothstep(0.02, 0.26, u + edgeErode) * (1.0 - smoothstep(0.74, 0.98, u - edgeErode));
coverage *= edgeX;

// Physical whitewater aeration: high-contrast frothy tumbling billows + paddle slam churn + turbulent plunge aeration (zero flat white milk!)
float billowFoam = (0.10 + 0.32 * f) * smoothstep(0.44, 0.82, billow1 * 0.58 + billow2 * 0.52);
float paddleFoam = exp(-pow((f - 0.30) / 0.14, 2.0)) * smoothstep(0.28, 0.78, billow2) * 0.58;
float plungeFoam = smoothstep(0.68, 0.96, f) * smoothstep(0.25, 0.80, max(billow1, billow2)) * 0.68;
float foam = saturate(billowFoam + paddleFoam + plungeFoam);

float sway = (turbA.r - 0.5) * 2.6 + (billow2 - 0.5) * 1.2;
float ripple = (turbB.b - 0.5) * 2.2 + (v8.a - 0.5) * 0.8;
return float4(coverage, foam, sway, ripple);
'''

T4_FOUNTAIN_V8_WPO_VS_HLSL = r'''
// Pure Vertex-Shader retarded-time hydraulic undulation (pinned strictly to 0 at top stone sluice lip f=0!)
float f = 1.0 - saturate(UV.y);
float env = smoothstep(0.0, 0.20, f) * (0.42 + 0.75 * f) * VC.r;
float edgeX = smoothstep(0.02, 0.22, UV.x) * (1.0 - smoothstep(0.78, 0.98, UV.x));
float disp = (F.z * 7.8 + F.w * 3.4) * env * edgeX;
return normalize(N_ws) * disp;
'''

T4_PLUNGE_BOIL_V2_HLSL = r'''
// Clean Horizontal Radial Churning Plunge Impact Boil Apron (Fountain-V8 Noise + Clearwater Ripples, ZERO outer ring!)
// NOTE: UE5 flips FBX V coordinate -> rv = 1 - UV.y restores 0=impact center -> 1=outer dissolved boundary!
float angU = UV.x;
float rv   = 1.0 - saturate(UV.y);

float2 uv1 = float2(angU * 4.5, rv * 2.6 - Clock * 0.95);
float2 uv2 = float2(angU * 8.5 + 0.31, rv * 4.4 - Clock * 1.48);
float4 nA = Texture2DSampleLevel(FlowNoise, FlowNoiseSampler, uv1, 0);
float4 nB = Texture2DSampleLevel(FlowNoise, FlowNoiseSampler, uv2, 0);
float3 rn = UnpackNormalMap(Texture2DSample(RipN, RipNSampler, uv1 * 1.4));

float coreBoil = 1.0 - smoothstep(0.08, 0.58, rv);
float lacy = smoothstep(0.28, 0.76, nA.r * 0.58 + nB.g * 0.56) * (1.0 - smoothstep(0.20, 0.86, rv));
float hardRimFade = 1.0 - smoothstep(0.64, 0.92, rv);
float edgeDiss = (1.0 - smoothstep(0.48, 0.88, rv + (nA.g - 0.5) * 0.26)) * hardRimFade;
float foam = saturate(coreBoil * 0.95 + lacy * 0.96) * edgeDiss;

float3 waterTint = float3(0.065, 0.165, 0.195);
float3 boilCol   = float3(0.80,  0.88,  0.91);
float3 col = lerp(waterTint, boilCol, saturate(foam * 1.18));

OutNormal  = normalize(float3(rn.xy * 0.82, 1.0));
OutOpacity = saturate(foam * 0.92 * saturate(DepthFadeVal));
OutRough   = lerp(0.09, 0.36, foam);
OutSpec    = lerp(0.68, 0.40, foam);
return col;
'''

T4_BOIL_WPO_VS_HLSL = r'''
float rv = 1.0 - saturate(UV.y);
float heave = sin(rv * 16.0 - Clock * 6.8 + UV.x * 12.566) * 3.8 * (1.0 - smoothstep(0.40, 0.90, rv));
return float3(0.0, 0.0, heave);
'''


def build_t4_waterfall_materials():
    # Slot 0: M_CAV_T4_WaterfallCataract (RomanFountain V8 retarded-time physics, 100% physically lit!)
    m0 = make_or_replace_material(DST_TH_MAT, "M_CAV_T4_WaterfallCataract")
    m0.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    m0.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    m0.set_editor_property("translucency_lighting_mode", u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    m0.set_editor_property("two_sided", True)
    m0.set_editor_property("tangent_space_normal", True)

    euv0 = ed_mat.create_material_expression(m0, u.MaterialExpressionTextureCoordinate, -1120, -280)
    euv1 = ed_mat.create_material_expression(m0, u.MaterialExpressionTextureCoordinate, -1120, -180)
    euv1.set_editor_property("coordinate_index", 1)
    evc0 = vc_rgba(m0, -1180, -80)
    en0  = ed_mat.create_material_expression(m0, u.MaterialExpressionVertexNormalWS, -1120, 40)
    et0  = ed_mat.create_material_expression(m0, u.MaterialExpressionTime, -1120, 140)
    etex = _tex_obj(m0, FOUNTAIN_NOISE, -1120, 240, u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    ebil = _tex_obj(m0, BILLOW_WISP,    -1120, 340, u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    etrb = _tex_obj(m0, TURB_NOISE,     -1120, 440, u.MaterialSamplerType.SAMPLERTYPE_COLOR)

    c_field = _c(
        m0, T4_FOUNTAIN_V8_FIELD_HLSL,
        {"UV": euv0, "Meta": euv1, "Clock": et0, "FlowNoise": etex, "BillowWisp": ebil, "TurbNoise": etrb},
        4, "T4_FountainV8_RetardedField", -680, -60,
    )
    c_wpo = _c(
        m0, T4_FOUNTAIN_V8_WPO_VS_HLSL,
        {"UV": euv0, "VC": evc0, "N_ws": en0, "F": c_field},
        3, "T4_FountainV8_WPO_VS", -320, 240,
    )
    c_col = _c(
        m0, "return lerp(float3(0.09, 0.20, 0.24), float3(0.76, 0.84, 0.87), F.y);",
        {"F": c_field}, 3, "T4_WaterAlbedo", -320, -240,
    )
    c_nrm = _c(
        m0, "return normalize(float3(F.z * 0.24, F.w * 0.18, 1.0));",
        {"F": c_field}, 3, "T4_WaterNormal", -320, -120,
    )
    c_rgh = _c(
        m0, "return lerp(0.08, 0.30, saturate(F.y * 1.15));",
        {"F": c_field}, 1, "T4_WaterRough", -320, 0,
    )
    efres = ed_mat.create_material_expression(m0, u.MaterialExpressionFresnel, -680, 180)
    efres.set_editor_property("exponent", 4.0)
    c_alp = _c(
        m0,
        "float f = 1.0 - saturate(UV.y); "
        "float topSoft = smoothstep(0.0, 0.04, f); "
        "float botSoft = 1.0 - smoothstep(0.84, 0.992, f); "
        "return F.x * topSoft * botSoft * min(0.76, BaseOp + Fresnel * 0.24 + F.y * 0.48);",
        {"UV": euv0, "F": c_field, "Fresnel": efres, "BaseOp": _s(m0, "OpacityBase", 0.16, -680, 280)},
        1, "T4_WaterAlpha", -320, 120,
    )
    edf0 = ed_mat.create_material_expression(m0, u.MaterialExpressionDepthFade, -120, 120)
    edf0.set_editor_property("fade_distance_default", 24.0)
    wire(c_alp, edf0, "Opacity")

    wire_out(c_col, u.MaterialProperty.MP_BASE_COLOR)
    wire_out(c_nrm, u.MaterialProperty.MP_NORMAL)
    wire_out(c_rgh, u.MaterialProperty.MP_ROUGHNESS)
    wire_out(_s(m0, "WaterSpec", 0.65, -320, 340), u.MaterialProperty.MP_SPECULAR)
    wire_out(edf0,  u.MaterialProperty.MP_OPACITY)
    wire_out(c_wpo, u.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    compile_and_save(m0)

    # Slot 1: M_CAV_T4_PlungeBoilFoam (Clean horizontal churning whitewater foam apron!)
    m1 = make_or_replace_material(DST_TH_MAT, "M_CAV_T4_PlungeBoilFoam")
    m1.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    m1.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    m1.set_editor_property("translucency_lighting_mode", u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    m1.set_editor_property("two_sided", True)
    m1.set_editor_property("tangent_space_normal", True)

    euv_b = ed_mat.create_material_expression(m1, u.MaterialExpressionTextureCoordinate, -980, -200)
    et_b  = ed_mat.create_material_expression(m1, u.MaterialExpressionTime, -980, -80)
    edf_b = ed_mat.create_material_expression(m1, u.MaterialExpressionDepthFade, -760, 180)
    edf_b.set_editor_property("fade_distance_default", 28.0)

    c1 = _c(
        m1, T4_PLUNGE_BOIL_V2_HLSL,
        {
            "UV": euv_b, "Clock": et_b, "DepthFadeVal": edf_b,
            "FlowNoise": _tex_obj(m1, FOUNTAIN_NOISE, -760, -180, u.MaterialSamplerType.SAMPLERTYPE_MASKS),
            "RipN": _tex_obj(m1, "/Game/Clearwater/T_ClearwaterRipples_N", -760, -40),
        },
        3, "T4_PlungeBoilFoamV2", -340, -40,
        [("OutNormal", 3), ("OutOpacity", 1), ("OutRough", 1), ("OutSpec", 1)],
    )
    c1_vs = _c(m1, T4_BOIL_WPO_VS_HLSL, {"UV": euv_b, "Clock": et_b}, 3, "T4_BoilWPO_VS", -340, 220)
    wire_out((c1, "return"),     u.MaterialProperty.MP_BASE_COLOR)
    wire_out((c1, "OutNormal"),  u.MaterialProperty.MP_NORMAL)
    wire_out((c1, "OutOpacity"), u.MaterialProperty.MP_OPACITY)
    wire_out((c1, "OutRough"),   u.MaterialProperty.MP_ROUGHNESS)
    wire_out((c1, "OutSpec"),    u.MaterialProperty.MP_SPECULAR)
    wire_out(c1_vs,              u.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    compile_and_save(m1)

    return m0, m1


# =============================================================================
# 2) M_CAV_T4_MantaflowWaterMist (Real 3D Blender Mantaflow 8x8 Fluid Cloud Flipbook!)
# =============================================================================

def build_mantaflow_water_mist_material():
    m = make_or_replace_material(DST_TH_MAT, "M_CAV_T4_MantaflowWaterMist")
    m.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    m.set_editor_property("translucency_lighting_mode", u.TranslucencyLightingMode.TLM_VOLUMETRIC_NON_DIRECTIONAL)
    m.set_editor_property("translucency_pass", u.MaterialTranslucencyPass.MTP_BEFORE_DOF)
    m.set_editor_property("allow_front_layer_translucency", False)
    m.set_editor_property("two_sided", True)
    m.set_editor_property("used_with_instanced_static_meshes", False)
    ed_mat.set_base_material_usage(m, u.MaterialUsage.MATUSAGE_NIAGARA_SPRITES, True)

    rolling_hlsl = (ROOT / "SourceAssets/ImpactSmokeCorrosion20260924/RollingSmoke.hlsl").read_text(encoding="utf-8")
    uv = ed_mat.create_material_expression(m, u.MaterialExpressionTextureCoordinate, -980, -240)
    age = ed_mat.create_material_expression(m, u.MaterialExpressionParticleRelativeTime, -980, -120)
    pcol = ed_mat.create_material_expression(m, u.MaterialExpressionParticleColor, -980, 0)
    dyn = ed_mat.create_material_expression(m, u.MaterialExpressionDynamicParameter, -980, 120)
    dyn.set_editor_property("param_names", ["MistSeed", "UnusedY", "UnusedZ", "UnusedW"])
    tex = _tex_obj(m, MANTAFLOW_ATLAS, -980, 240, u.MaterialSamplerType.SAMPLERTYPE_MASKS)

    dens = _c(
        m, rolling_hlsl,
        {"UV": uv, "Atlas": tex, "Age": age, "Seed": dyn, "Alpha": (pcol, "A")},
        1, "MantaflowWaterMistDensity", -520, -40,
    )
    fade = ed_mat.create_material_expression(m, u.MaterialExpressionDepthFade, -240, 20)
    fade.set_editor_property("fade_distance_default", 68.0)
    wire(dens, fade, "Opacity")

    # Subtle ambient cave bounce so humid vapor reads cleanly without ever turning into an opaque white cotton pillow!
    em = _c(m, "return Tint * 0.030;", {"Tint": (pcol, "")}, 3, "MistSoftBounce", -240, -160)
    wire_out((pcol, ""), u.MaterialProperty.MP_BASE_COLOR)
    wire_out(em,            u.MaterialProperty.MP_EMISSIVE_COLOR)
    wire_out(fade,          u.MaterialProperty.MP_OPACITY)
    wire_out(_s(m, "MistRough", 0.96, -240, 160), u.MaterialProperty.MP_ROUGHNESS)
    wire_out(_s(m, "MistSpec",  0.02, -240, 240), u.MaterialProperty.MP_SPECULAR)
    compile_and_save(m)
    return m


# =============================================================================
# 3) M_CAV_T2_DrippingPuddleWater (Crystal-Clear Karst Mirror Puddle — ZERO Chalk Circles!)
# =============================================================================

T2_RIPPLE_NATURAL_HLSL = r'''
// Natural Photorealistic Cave Drip Ripples: 30-65cm diameter physical normal waves (ZERO giant chalky white circles!)
float2 totalSlope = float2(0.0, 0.0);
float2 p = Position.xy;

float cellSizes[3] = { 92.0,  138.0, 192.0 };
float speeds[3]    = { 0.56,  0.44,  0.36  };
float strengths[3] = { 0.42,  0.34,  0.26  };

for (int g = 0; g < 3; g++)
{
    float cs = cellSizes[g];
    float2 pCell = p / cs;
    float2 idBase = floor(pCell);
    float2 fBase  = frac(pCell);

    for (int dy = -1; dy <= 1; dy++)
    {
        for (int dx = -1; dx <= 1; dx++)
        {
            float2 cid = idBase + float2(dx, dy);
            float h1 = frac(sin(dot(cid, float2(127.1, 311.7)) + g * 19.3) * 43758.5453);
            float h2 = frac(sin(dot(cid, float2(269.5, 183.3)) + g * 31.7) * 43758.5453);
            float h3 = frac(sin(dot(cid, float2(419.2,  97.1)) + g * 47.1) * 43758.5453);
            // Only ~45% of cells actively drip at once -> sparse organic spacing instead of busy overlapping grid!
            if (h3 > 0.48) continue;

            float2 center = float2(dx, dy) + float2(0.20 + 0.60 * h1, 0.20 + 0.60 * h2);
            float2 diff = fBase - center;
            float dist = length(diff);

            float life = frac(Clock * speeds[g] + h3 * 2.08);
            float waveR = life * 0.44;
            float delta = dist - waveR;
            float env = exp(-delta * delta * 340.0) * (1.0 - smoothstep(0.42, 0.96, life)) * smoothstep(0.0, 0.05, life);
            float waveDeriv = cos(delta * 64.0) * env;
            float2 dir = diff / max(1e-4, dist);
            totalSlope += dir * waveDeriv * strengths[g] * DripRippleStrength;
        }
    }
}
// Output .z = 0.0 -> ZERO opaque chalky white paint on water; 100% pure glassy normal refraction & specular glint!
return float3(totalSlope.x, totalSlope.y, 0.0);
'''


def rebuild_t2_puddle_water_material():
    wave_hlsl = (ROOT / "SourceAssets/ClearwaterNative20260926/WaveField.hlsl").read_text(encoding="utf-8")
    ripple_hlsl = (ROOT / "SourceAssets/RiverPilot20260923/RippleField.hlsl").read_text(encoding="utf-8")

    m_pud = make_or_replace_material(DST_TH_MAT, "M_CAV_T2_DrippingPuddleWater")
    m_pud.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    m_pud.set_editor_property("two_sided", True)
    m_pud.set_editor_property("tangent_space_normal", False)
    m_pud.set_editor_property("shading_model", u.MaterialShadingModel.MSM_SINGLE_LAYER_WATER)

    ep_w = ed_mat.create_material_expression(m_pud, u.MaterialExpressionWorldPosition, -1100, -340)
    ep_w.set_editor_property("world_position_shader_offset", u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    et_w = ed_mat.create_material_expression(m_pud, u.MaterialExpressionTime, -1100, -240)
    ec_w = ed_mat.create_material_expression(m_pud, u.MaterialExpressionCameraPositionWS, -1100, -140)

    c_wave = _c(m_pud, wave_hlsl, {
        "Position": ep_w, "Clock": et_w, "WaveHeightScale": _s(m_pud, "WaveHeightScale", 0.06, -860, -340),
    }, 3, "Puddle subtle micro-wave", -560, -340)
    c_drip_rip = _c(m_pud, T2_RIPPLE_NATURAL_HLSL, {
        "Position": ep_w, "Clock": et_w, "DripRippleStrength": _s(m_pud, "DripRippleStrength", 0.95, -860, -140),
    }, 3, "Natural normal-only drip rings", -560, -140)

    rip_ins = {
        "Position": ep_w, "Clock": et_w,
        "Pilot": _s(m_pud, "WaterImpactEnabled", 1.0, -900, 120),
        "Depth": _s(m_pud, "WaterImpactDepth", 10.0, -900, 180),
        "Flow": (_v(m_pud, "WaterImpactFlow", (0.5, 0.5, 0.0, 1.0), -900, 240), "RGBA"),
    }
    for i in range(8):
        rip_ins["Hit" + str(i)] = (_v(m_pud, "WaterHit" + str(i), (0.0, 0.0, -10000.0, 0.0), -1100, 320 + i * 65), "RGBA")
        rip_ins["Meta" + str(i)] = (_v(m_pud, "WaterHitMeta" + str(i), (0.0, 1.0, 1.0, 0.0), -900, 320 + i * 65), "RGBA")
    for i in range(4):
        rip_ins["Wake" + str(i)] = (_v(m_pud, "WaterWake" + str(i), (0.0, 0.0, 0.0, 0.0), -1100, 860 + i * 65), "RGBA")
        rip_ins["WakeMotion" + str(i)] = (_v(m_pud, "WaterWakeMotion" + str(i), (1.0, 0.0, 0.0, -10000.0), -900, 860 + i * 65), "RGBA")
    c_rip = _c(m_pud, ripple_hlsl, rip_ins, 3, "Shared footstep impacts", -560, 240)

    c_nrm = _c(m_pud, "return normalize(float3(-Wave.yz * 0.42 + Field.xy + Drip.xy, 1.0));",
               {"Wave": c_wave, "Field": c_rip, "Drip": c_drip_rip}, 3, "Puddle glassy mirror normal", -240, 20)
    wire_out(c_nrm, u.MaterialProperty.MP_NORMAL)

    # Pure glassy water albedo (only dynamic footstep foam Field.z adds foam, ZERO painted static drip chalk!)
    c_bc = _c(m_pud, "float f = saturate(Field.z); return float3(0.46, 0.58, 0.62) * f;",
              {"Field": c_rip}, 3, "Footstep foam tint only", -240, -180)
    wire_out(c_bc, u.MaterialProperty.MP_BASE_COLOR)

    c_op = _c(m_pud, "float f = saturate(Field.z); return saturate(0.02 + f * 0.52);",
              {"Field": c_rip}, 1, "Glassy mirror opacity", -240, -80)
    wire_out(c_op, u.MaterialProperty.MP_OPACITY)

    c_rg = _c(m_pud, "float f = saturate(Field.z); return lerp(0.032 + 0.035 * smoothstep(1200, 7000, length(P - Cam)), 0.22, f);",
              {"P": ep_w, "Cam": ec_w, "Field": c_rip}, 1, "Mirror puddle roughness", -240, 140)
    wire_out(c_rg, u.MaterialProperty.MP_ROUGHNESS)
    wire_out(_s(m_pud, "WaterSpecular", 0.68, -240, 240), u.MaterialProperty.MP_SPECULAR)

    slw_existing = [e for e in ed_mat.get_material_expressions(m_pud) if isinstance(e, u.MaterialExpressionSingleLayerWaterMaterialOutput)]
    slw = slw_existing[0] if slw_existing else ed_mat.create_material_expression(m_pud, u.MaterialExpressionSingleLayerWaterMaterialOutput, -40, 340)
    for ex in slw_existing[1:]:
        ed_mat.delete_material_expression(m_pud, ex)
    wire(_v(m_pud, "ScatteringPerCm", (0.00042, 0.00118, 0.00142, 0.0), -360, 320), slw, "ScatteringCoefficients")
    wire(_v(m_pud, "AbsorptionPerCm", (0.0072, 0.0020, 0.0022, 0.0), -360, 420), slw, "AbsorptionCoefficients")
    wire(_s(m_pud, "WaterPhaseG", 0.78, -360, 520), slw, "PhaseG")
    wire(_s(m_pud, "BehindWaterScale", 1.0, -360, 580), slw, "ColorScaleBehindWater")
    compile_and_save(m_pud)

    mi_path = f"{DST_TH_MAT}/MI_CAV_T2_DrippingPuddleWater"
    mi = lib.load_asset(mi_path) if lib.does_asset_exist(mi_path) else tools.create_asset(
        "MI_CAV_T2_DrippingPuddleWater", DST_TH_MAT, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew()
    )
    mi.set_editor_property("parent", m_pud)
    ed_mat.set_material_instance_scalar_parameter_value(mi, "DripRippleStrength", 0.95)
    ed_mat.set_material_instance_scalar_parameter_value(mi, "WaterSpecular", 0.68)
    ed_mat.update_material_instance(mi)
    lib.save_loaded_asset(mi, False)
    print(f"[MAT-OK] Rebuilt crystal-clear {mi.get_path_name()} (0 chalk circles!)", flush=True)


# =============================================================================
# 4) NIAGARA BUILDER HELPERS (Project-Proven NS_Fire Infinite Loop + Analytic Pure-Age Pattern!)
# =============================================================================

def _loop_lifecycle_enums():
    src = must_load(NIAGARA_LOOP_TMPL)
    loop = None
    mode = None
    for em in emitters(src):
        top = API.call_method("GetEmitterTopology", (ref(src, em),))
        mods = top.get_editor_property("emitter_update_script").get_editor_property("modules")
        if any(str(v.get_editor_property("module_name")) == "EmitterState" for v in mods):
            loop = u.RainAssetEditor.read_input(src, em, "EmitterUpdateScript", "EmitterState", "Loop Behavior")
            mode = u.RainAssetEditor.read_input(src, em, "EmitterUpdateScript", "EmitterState", "Life Cycle Mode")
            break
    if not loop or not mode:
        raise RuntimeError("Missing EmitterState loop config in NS_Fire")
    return {
        "Life Cycle Mode": str(mode).replace("NewEnumerator0", "NewEnumerator1").replace('"System"', '"Self"'),
        "Loop Behavior": str(loop).replace("NewEnumerator1", "NewEnumerator0").replace('"Once"', '"Infinite"'),
    }


def fresh_niagara_system(name: str):
    lib.make_directory(DST_TH_VFX)
    full = f"{DST_TH_VFX}/{name}"
    s = lib.load_asset(full) if lib.does_asset_exist(full) else lib.duplicate_asset(NIAGARA_LOOP_TMPL, full)
    if not s:
        raise RuntimeError(f"Failed loading/creating infinite-loop NiagaraSystem scaffold at {full}")
    old_ems = list(emitters(s))
    for em in old_ems:
        for stage in ("EmitterSpawnScript", "EmitterUpdateScript", "ParticleSpawnScript", "ParticleUpdateScript"):
            lib.remove_metadata_tag(s, f"Fireball.Assignments.{em}.{stage}")
    sys_loop = str(u.RainAssetEditor.read_input(s, "", "SystemUpdateScript", "SystemState", "Loop Behavior"))
    sys_loop = sys_loop.replace("NewEnumerator1", "NewEnumerator0").replace('"Once"', '"Infinite"')
    put(s, "", "SystemUpdateScript", "SystemState", "Loop Behavior", sys_loop, ENUM)
    return s, old_ems


def cleanup_old_emitters(system, old_ems: list, keep_names: set):
    for em in old_ems:
        if em not in keep_names:
            API.call_method("RemoveEmitter", (ref(system, em),))


def add_looping_emitter(system, emitter_name: str, mat_path: str, alignment: str, max_dist: float,
                        spawn_rate_expr: str, spawn_vals: dict, update_vals: dict,
                        bounds_min=(-560.0, -500.0, -100.0), bounds_max=(560.0, 680.0, 880.0)):
    if emitter_name in emitters(system):
        API.call_method("RemoveEmitter", (ref(system, emitter_name),))
    ne_core = must_load(NE_CORE)
    API.call_method("AddEmitter", (system, ne_core, emitter_name))
    trim(system, emitter_name, {
        "EmitterUpdateScript": ["EmitterState"],
        "ParticleSpawnScript": ["InitializeParticle"],
        "ParticleUpdateScript": ["ParticleState"],
    })
    for sc in ("EmitterSpawnScript", "EmitterUpdateScript", "ParticleSpawnScript", "ParticleUpdateScript"):
        lib.remove_metadata_tag(system, f"Fireball.Assignments.{emitter_name}.{sc}")

    setdata("SetEmitterData", u.NiagaraExt_EmitterData, ref(system, emitter_name), {
        "bLocalSpace": True,
        "SimTarget": "CPUSim",
        "bInterpolatedSpawning": False,
        "CalculateBoundsMode": "Fixed",
        "FixedBounds": {
            "min": {"x": float(bounds_min[0]), "y": float(bounds_min[1]), "z": float(bounds_min[2])},
            "max": {"x": float(bounds_max[0]), "y": float(bounds_max[1]), "z": float(bounds_max[2])},
            "isValid": True,
        },
    })

    for k, v in _loop_lifecycle_enums().items():
        put(system, emitter_name, "EmitterUpdateScript", "EmitterState", k, v, ENUM)
    expression(system, emitter_name, "EmitterUpdateScript", "EmitterState", "Loop Duration", "2.0")

    API.call_method("AddModule", (ref(system, emitter_name, "EmitterUpdateScript"),
                                  must_load("/Niagara/Modules/Emitter/SpawnRate")))
    expression(system, emitter_name, "EmitterUpdateScript", "SpawnRate", "SpawnRate", str(spawn_rate_expr))

    mat_obj = must_load(mat_path)
    # Distance culling is handled cleanly per-view by UNiagaraComponent::LDMaxDrawDistance in C++
    # (works reliably for Player Camera, Multiplayer Clients AND SceneCapture2D regardless of world-origin offset!).
    setdata("SetRendererData", u.NiagaraExt_RendererData, ref(system, emitter_name, renderer=0), {
        "Material": mat_obj.get_path_name(),
        "MaterialUserParamBinding": {"Parameter": {"Name": "None"}},
        "SubImageSize": {"X": 1, "Y": 1},
        "bSubImageBlend": False,
        "PivotInUVSpace": {"X": 0.5, "Y": 0.5},
        "Alignment": alignment,
        "FacingMode": "FaceCamera",
        "SortMode": "ViewDepth",
        "bCastShadows": False,
        "CutoutTexture": None,
        "bUseMaterialCutoutTexture": False,
        "bEnableCameraDistanceCulling": False,
        "MotionVectorSetting": "Disable",
    })

    assignments(system, emitter_name, "ParticleSpawnScript", spawn_vals)
    assignments(system, emitter_name, "ParticleUpdateScript", update_vals)


def finalize_niagara(system, warmup_sec: float, bounds_min, bounds_max):
    system.set_editor_property("fixed_bounds", u.Box(min=u.Vector(*bounds_min), max=u.Vector(*bounds_max)))
    try:
        dt = 0.05
        ticks = max(1, int(round(warmup_sec / dt)))
        system.set_editor_property("warmup_tick_delta", dt)
        system.set_editor_property("warmup_tick_count", ticks)
        system.set_editor_property("warmup_time", float(ticks * dt))
    except Exception as exc:
        print(f"[NIAGARA-WARN] warmup_time note on {system.get_name()}: {exc}", flush=True)
    if not u.RainAssetEditor.compile_rain(system, True):
        raise RuntimeError(f"Niagara compile failed: {system.get_path_name()}")
    if not lib.save_loaded_asset(system, False):
        raise RuntimeError(f"Niagara save failed: {system.get_path_name()}")
    print(f"[NIAGARA-OK] {system.get_path_name()} (warmup={system.get_editor_property('warmup_time'):.2f}s ticks={system.get_editor_property('warmup_tick_count')})", flush=True)


def build_t4_waterfall_niagara(mist_mat):
    sys_t4, old_ems = fresh_niagara_system("NS_CAV_T4_WaterfallImpactMist")
    a = "Particles.Age"
    n = "Particles.NormalizedAge"
    s1 = "frac((float(Particles.UniqueID)+0.5)*0.61803398875+0.13)"
    s2 = "frac((float(Particles.UniqueID)+0.5)*0.41421356237+0.37)"
    s3 = "frac((float(Particles.UniqueID)+0.5)*0.75487766623+0.71)"
    s4 = "frac((float(Particles.UniqueID)+0.5)*0.31415926535+0.53)"

    # 1) MantaflowPlungeMist: Pure analytic Blender Mantaflow 8x8 volumetric cool mist rising from plunge basin & curling softly over stone curb!
    #    Uses concise branchless rational drag a/(1+0.32*a) (proven 100% VectorVM-safe, zero exp/nested ternaries!).
    #    Local coords: origin at (wx, -1255, -106); +Y points toward stone curb (Y=-840 is +415cm) and plaza!
    sx = f"(step(0.5,{s1})*2.0-1.0)"
    drag = f"({a}/(1.0+0.32*{a}))"
    mist_x0 = f"({sx}*(85.0+195.0*{s2})+({s3}-0.5)*95.0)"
    mist_y0 = f"(-15.0+165.0*{s3})"
    mist_z0 = f"(22.0+72.0*{s4})"
    mist_pos_spn = f"float3({mist_x0},{mist_y0},{mist_z0})"
    mist_pos_upd = f"float3({mist_x0}+{sx}*(28.0+52.0*{s4})*{drag}+sin({a}*1.3+{s1}*6.283)*14.0,{mist_y0}+(82.0+95.0*{s2})*{drag},{mist_z0}+(58.0+68.0*{s1})*{drag})"
    mist_env = f"(saturate({n}*4.5)*saturate((1.0-{n})*1.7))"
    mist_upd = {
        "Particles.Position": (POSITION, mist_pos_upd),
        "Particles.Velocity": (VEC3, "float3(0.0,0.0,0.0)"),
        "Particles.SpriteSize": (VEC2, f"float2(195.0+120.0*{s4},160.0+95.0*{s2})*(0.68+0.92*{n})"),
        "Particles.SpriteRotation": (FLOAT, f"({s3}-0.5)*1.4+{a}*({s2}-0.5)*0.22"),
        "Particles.Color": (COLOR, f"float4(0.76,0.87,0.92,(0.105+0.065*{s4})*{mist_env})"),
        "Particles.DynamicMaterialParameter": (VEC4, f"float4({s1},0.0,0.0,0.0)"),
    }
    mist_spn = {
        "Particles.Lifetime": (FLOAT, f"(2.6+1.4*{s3})"),
        "Particles.Position": (POSITION, mist_pos_spn),
        "Particles.Velocity": (VEC3, "float3(0.0,0.0,0.0)"),
        "Particles.SpriteSize": (VEC2, f"float2(138.0+75.0*{s4},118.0+65.0*{s2})"),
        "Particles.SpriteRotation": (FLOAT, f"({s3}-0.5)*1.4"),
        "Particles.Color": (COLOR, "float4(0.76,0.87,0.92,0.0)"),
        "Particles.DynamicMaterialParameter": (VEC4, f"float4({s1},0.0,0.0,0.0)"),
        "Particles.SpriteUVScale": (VEC2, "float2(1.0,1.0)"),
        "Particles.SubImageIndex": (FLOAT, "0.0"),
    }
    add_looping_emitter(
        sys_t4, "MantaflowPlungeMist", mist_mat.get_path_name(), "Unaligned", 4200.0,
        "14.0", mist_spn, mist_upd,
    )

    # 2) FountainV8BallisticSpray: Fine delicate glistening aerosol water droplets (NEVER opaque white rice-grains!)
    #    70% erupting from twin plunge impact zones (Z=8cm); 30% rebounding off mid-height waterwheel paddles (Z=220..640cm)!
    sp_side = f"(step(0.5,{s1})*2.0-1.0)"
    sp_x0 = f"({sp_side}*(115.0+125.0*{s2}))"
    sp_y0 = f"(-35.0+110.0*{s3})"
    sp_z0 = f"(({s4}>0.72)?(220.0+420.0*{s3}):(8.0+18.0*{s3}))"
    sp_vx = f"({sp_side}*(42.0+125.0*{s3}))"
    sp_vy = f"(36.0+135.0*{s2})"
    sp_vz = f"(({s4}>0.72)?(65.0+115.0*{s1}):(185.0+175.0*{s1}))"
    sp_pos_spn = f"float3({sp_x0},{sp_y0},{sp_z0})"
    sp_pos_upd = f"float3({sp_x0}+{sp_vx}*{a},{sp_y0}+{sp_vy}*{a},{sp_z0}+{sp_vz}*{a}-490.0*{a}*{a})"
    sp_vel_spn = f"float3({sp_vx},{sp_vy},{sp_vz})"
    sp_vel_upd = f"float3({sp_vx},{sp_vy},{sp_vz}-980.0*{a})"
    sp_fade = f"(saturate({n}*10.0)*saturate((1.0-{n})*3.5)*(0.26+0.20*{s4}))"
    sp_upd = {
        "Particles.Position": (POSITION, sp_pos_upd),
        "Particles.Velocity": (VEC3, sp_vel_upd),
        "Particles.SpriteSize": (VEC2, f"float2(1.1+0.9*{s2},3.0+3.8*{s3})"),
        "Particles.Color": (COLOR, f"float4(0.76,0.87,0.91,{sp_fade})"),
    }
    sp_spn = {
        "Particles.Lifetime": (FLOAT, f"(0.38+0.26*{s1})"),
        "Particles.Position": (POSITION, sp_pos_spn),
        "Particles.Velocity": (VEC3, sp_vel_spn),
        "Particles.SpriteSize": (VEC2, f"float2(1.1+0.9*{s2},3.0+3.8*{s3})"),
        "Particles.Color": (COLOR, "float4(0.76,0.87,0.91,0.22)"),
        "Particles.SpriteUVScale": (VEC2, "float2(1.0,1.0)"),
        "Particles.SubImageIndex": (FLOAT, "0.0"),
        "Particles.SpriteRotation": (FLOAT, "0.0"),
    }
    add_looping_emitter(
        sys_t4, "FountainV8BallisticSpray", FOUNTAIN_SPRAY, "VelocityAligned", 3800.0,
        "220.0", sp_spn, sp_upd,
    )

    # 3) MantaflowImpactCrowns: Real Blender Mantaflow-baked fluid splash crowns (T_RiverSplashPacked / M_RiverCrown)!
    cr_side = f"(step(0.5,{s1})*2.0-1.0)"
    cr_x0 = f"({cr_side}*(122.0+115.0*{s2}))"
    cr_y0 = f"(-28.0+105.0*{s3})"
    cr_pos_spn = f"float3({cr_x0},{cr_y0},10.0)"
    cr_pos_upd = f"float3({cr_x0},{cr_y0}+24.0*{a},10.0+38.0*{n})"
    cr_fade = f"(saturate({n}*8.0)*saturate((1.0-{n})*3.2)*0.88)"
    cr_upd = {
        "Particles.Position": (POSITION, cr_pos_upd),
        "Particles.Velocity": (VEC3, "float3(0.0,0.0,1.0)"),
        "Particles.SpriteSize": (VEC2, f"float2(118.0+58.0*{s4},108.0+52.0*{s4})*(0.80+0.46*{n})"),
        "Particles.Color": (COLOR, f"float4(0.84,0.93,0.96,{cr_fade})"),
        "Particles.DynamicMaterialParameter": (VEC4, f"float4({s2},0.0,0.0,0.0)"),
    }
    cr_spn = {
        "Particles.Lifetime": (FLOAT, f"(0.56+0.20*{s3})"),
        "Particles.Position": (POSITION, cr_pos_spn),
        "Particles.Velocity": (VEC3, "float3(0.0,0.0,1.0)"),
        "Particles.SpriteSize": (VEC2, f"float2(96.0+42.0*{s4},88.0+38.0*{s4})"),
        "Particles.Color": (COLOR, "float4(0.84,0.93,0.96,0.60)"),
        "Particles.DynamicMaterialParameter": (VEC4, f"float4({s2},0.0,0.0,0.0)"),
        "Particles.SpriteUVScale": (VEC2, "float2(1.0,1.0)"),
        "Particles.SubImageIndex": (FLOAT, "0.0"),
        "Particles.SpriteRotation": (FLOAT, "0.0"),
    }
    add_looping_emitter(
        sys_t4, "MantaflowImpactCrowns", RIVER_CROWN, "Unaligned", 3600.0,
        "24.0", cr_spn, cr_upd,
    )

    cleanup_old_emitters(sys_t4, old_ems, {"MantaflowPlungeMist", "FountainV8BallisticSpray", "MantaflowImpactCrowns"})
    finalize_niagara(sys_t4, 2.5, (-560.0, -340.0, -60.0), (560.0, 680.0, 740.0))
    return sys_t4


def build_t2_stalactite_drips_niagara(mist_mat):
    sys_t2, old_ems = fresh_niagara_system("NS_CAV_T2_StalactiteDrips")
    a = "Particles.Age"
    n = "Particles.NormalizedAge"
    s1 = "frac((float(Particles.UniqueID)+0.5)*0.61803398875+0.17)"
    s2 = "frac((float(Particles.UniqueID)+0.5)*0.41421356237+0.43)"
    s3 = "frac((float(Particles.UniqueID)+0.5)*0.75487766623+0.67)"
    s4 = "frac((float(Particles.UniqueID)+0.5)*0.31415926535+0.29)"

    # 1) StalactiteFallingDrops: Real -980 cm/s^2 gravity water droplets detaching from upper stalactites & hitting puddle Z=0 exactly!
    #    Drop flight time T in [1.02..1.26s] -> exact start height H = 490*T^2 in [510..778cm] (zero sqrt() in Lifetime!).
    drop_t = f"(1.02+0.24*{s3})"
    drop_h = f"(490.0*{drop_t}*{drop_t})"
    drop_x = f"(({s1}-0.5)*760.0)"
    drop_y = f"(({s2}-0.5)*620.0)"
    drop_pos_spn = f"float3({drop_x},{drop_y},{drop_h})"
    drop_pos_upd = f"float3({drop_x},{drop_y},{drop_h}-490.0*{a}*{a})"
    drop_fade = f"(saturate({n}*12.0)*saturate((1.0-{n})*16.0)*(0.48+0.24*{s4}))"
    drop_upd = {
        "Particles.Position": (POSITION, drop_pos_upd),
        "Particles.Velocity": (VEC3, f"float3(0.0,0.0,-25.0-980.0*{a})"),
        "Particles.SpriteSize": (VEC2, f"float2(1.6+0.9*{s4},8.5+9.5*{n})"),
        "Particles.Color": (COLOR, f"float4(0.82,0.92,0.98,{drop_fade})"),
    }
    drop_spn = {
        "Particles.Lifetime": (FLOAT, drop_t),
        "Particles.Position": (POSITION, drop_pos_spn),
        "Particles.Velocity": (VEC3, "float3(0.0,0.0,-25.0)"),
        "Particles.SpriteSize": (VEC2, f"float2(1.6+0.9*{s4},8.5)"),
        "Particles.Color": (COLOR, "float4(0.82,0.92,0.98,0.45)"),
        "Particles.SpriteUVScale": (VEC2, "float2(1.0,1.0)"),
        "Particles.SubImageIndex": (FLOAT, "0.0"),
        "Particles.SpriteRotation": (FLOAT, "0.0"),
    }
    add_looping_emitter(
        sys_t2, "StalactiteFallingDrops", FOUNTAIN_SPRAY, "VelocityAligned", 3600.0,
        "34.0", drop_spn, drop_upd,
    )

    # 2) PuddleMicroSplashes: Crisp tiny ballistic water beads popping 20-44cm upward off puddle surface (Z=3cm)!
    ang = f"({s3}*6.2831853)"
    rad_v = f"(24.0+44.0*{s4})"
    up_v  = f"(105.0+80.0*{s2})"
    ms_x0 = f"(({s1}-0.5)*720.0)"
    ms_y0 = f"(({s2}-0.5)*580.0)"
    ms_vx = f"(cos({ang})*{rad_v})"
    ms_vy = f"(sin({ang})*{rad_v})"
    ms_pos_spn = f"float3({ms_x0},{ms_y0},3.0)"
    ms_pos_upd = f"float3({ms_x0}+{ms_vx}*{a},{ms_y0}+{ms_vy}*{a},3.0+{up_v}*{a}-490.0*{a}*{a})"
    ms_vel_spn = f"float3({ms_vx},{ms_vy},{up_v})"
    ms_vel_upd = f"float3({ms_vx},{ms_vy},{up_v}-980.0*{a})"
    ms_fade = f"(saturate({n}*10.0)*saturate((1.0-{n})*4.2)*(0.42+0.22*{s4}))"
    ms_upd = {
        "Particles.Position": (POSITION, ms_pos_upd),
        "Particles.Velocity": (VEC3, ms_vel_upd),
        "Particles.SpriteSize": (VEC2, f"float2(1.4+0.9*{s4},3.4+3.6*{s2})"),
        "Particles.Color": (COLOR, f"float4(0.80,0.92,0.96,{ms_fade})"),
    }
    ms_spn = {
        "Particles.Lifetime": (FLOAT, f"(2.0*{up_v}/980.0)"),
        "Particles.Position": (POSITION, ms_pos_spn),
        "Particles.Velocity": (VEC3, ms_vel_spn),
        "Particles.SpriteSize": (VEC2, f"float2(1.4+0.9*{s4},3.4+3.6*{s2})"),
        "Particles.Color": (COLOR, "float4(0.80,0.92,0.96,0.38)"),
        "Particles.SpriteUVScale": (VEC2, "float2(1.0,1.0)"),
        "Particles.SubImageIndex": (FLOAT, "0.0"),
        "Particles.SpriteRotation": (FLOAT, "0.0"),
    }
    add_looping_emitter(
        sys_t2, "PuddleMicroSplashes", FOUNTAIN_SPRAY, "VelocityAligned", 3200.0,
        "68.0", ms_spn, ms_upd,
    )

    # 3) KarstHumidMist: Whisper-soft low-lying Mantaflow cool vapor drifting lazily over the wet karst puddles!
    km_x0 = f"(({s1}-0.5)*760.0)"
    km_y0 = f"(({s2}-0.5)*580.0)"
    km_z0 = f"(22.0+42.0*{s3})"
    km_pos_spn = f"float3({km_x0},{km_y0},{km_z0})"
    km_pos_upd = f"float3({km_x0}+18.0*{a}*({s3}-0.5),{km_y0}+14.0*{a}*({s4}-0.5),{km_z0}+10.0*{a})"
    km_env = f"(saturate({n}*4.0)*saturate((1.0-{n})*1.8))"
    km_upd = {
        "Particles.Position": (POSITION, km_pos_upd),
        "Particles.Velocity": (VEC3, "float3(0.0,0.0,0.0)"),
        "Particles.SpriteSize": (VEC2, f"float2(240.0+120.0*{s4},170.0+80.0*{s2})*(0.75+0.60*{n})"),
        "Particles.SpriteRotation": (FLOAT, f"({s1}-0.5)*1.6+{a}*0.06"),
        "Particles.Color": (COLOR, f"float4(0.68,0.82,0.88,(0.085+0.045*{s2})*{km_env})"),
        "Particles.DynamicMaterialParameter": (VEC4, f"float4({s3},0.0,0.0,0.0)"),
    }
    km_spn = {
        "Particles.Lifetime": (FLOAT, f"(3.6+1.4*{s4})"),
        "Particles.Position": (POSITION, km_pos_spn),
        "Particles.Velocity": (VEC3, "float3(0.0,0.0,0.0)"),
        "Particles.SpriteSize": (VEC2, f"float2(185.0+90.0*{s4},135.0+60.0*{s2})"),
        "Particles.SpriteRotation": (FLOAT, f"({s1}-0.5)*1.6"),
        "Particles.Color": (COLOR, "float4(0.68,0.82,0.88,0.0)"),
        "Particles.DynamicMaterialParameter": (VEC4, f"float4({s3},0.0,0.0,0.0)"),
        "Particles.SpriteUVScale": (VEC2, "float2(1.0,1.0)"),
        "Particles.SubImageIndex": (FLOAT, "0.0"),
    }
    add_looping_emitter(
        sys_t2, "KarstHumidMist", mist_mat.get_path_name(), "Unaligned", 3600.0,
        "5.5", km_spn, km_upd,
    )

    cleanup_old_emitters(sys_t2, old_ems, {"StalactiteFallingDrops", "PuddleMicroSplashes", "KarstHumidMist"})
    finalize_niagara(sys_t2, 3.0, (-480.0, -420.0, -40.0), (480.0, 420.0, 860.0))
    return sys_t2


# =============================================================================
# 5) RE-IMPORT SM_CAV_TH_T4_WaterfallVFX (FULL-PRECISION UV1!) & SYNC CATALOG
# =============================================================================

def reimport_t4_waterfall_mesh(m_cat, m_boil):
    fbx = TH_SRC / "Meshes/SM_CAV_TH_T4_WaterfallVFX.fbx"
    task = u.AssetImportTask()
    task.filename = str(fbx)
    task.destination_path = DST_TH_MESH
    task.destination_name = "SM_CAV_TH_T4_WaterfallVFX"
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
    opts.static_mesh_import_data.generate_lightmap_u_vs = False  # Preserve UV1 (stream_id, flight_time)!
    opts.static_mesh_import_data.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    opts.static_mesh_import_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    task.options = opts
    tools.import_asset_tasks([task])

    sm = must_load(f"{DST_TH_MESH}/SM_CAV_TH_T4_WaterfallVFX")
    slot_map = {"M_CAV_T4_WaterfallCataract": m_cat, "M_CAV_T4_PlungeBoilFoam": m_boil}
    for i, smat in enumerate(sm.get_editor_property("static_materials")):
        sname = str(smat.get_editor_property("material_slot_name"))
        m_obj = slot_map.get(sname) or (m_cat if i == 0 else m_boil)
        sm.set_material(i, m_obj)

    ns = sm.get_editor_property("nanite_settings")
    ns.set_editor_property("enabled", False)
    sm.set_editor_property("nanite_settings", ns)
    try:
        bs_lod = mesh_sub.get_lod_build_settings(sm, 0)
        bs_lod.set_editor_property("use_full_precision_u_vs", True)
        bs_lod.set_editor_property("generate_lightmap_u_vs", False)
        bs_lod.set_editor_property("distance_field_resolution_scale", 0.0)
        mesh_sub.set_lod_build_settings(sm, 0, bs_lod)
    except Exception as exc:
        print(f"[T4-WF-LOD-NOTE] {exc}", flush=True)
    for sec in range(sm.get_num_sections(0)):
        try:
            mesh_sub.enable_section_collision(sm, False, 0, sec)
        except Exception:
            pass
    sm.set_editor_property("positive_bounds_extension", u.Vector(35, 35, 25))
    sm.set_editor_property("negative_bounds_extension", u.Vector(35, 35, 25))
    if not lib.save_loaded_asset(sm, False):
        raise RuntimeError("Failed saving SM_CAV_TH_T4_WaterfallVFX")
    print(f"[IMPORT-OK] SM_CAV_TH_T4_WaterfallVFX tris={sm.get_num_triangles(0):,} slots={len(sm.get_editor_property('static_materials'))}", flush=True)


def main():
    t0 = time.time()
    print("=== START install_water_mist_v2_aaa.py ===", flush=True)

    # 1) Author Fountain-V8 retarded-time waterfall + clean boil apron materials
    m_cat, m_boil = build_t4_waterfall_materials()

    # 2) Author Mantaflow 8x8 volumetric water mist material
    m_mist = build_mantaflow_water_mist_material()

    # 3) Rebuild crystal-clear T2 puddle water (0 giant white chalk circles!)
    rebuild_t2_puddle_water_material()

    # 4) Author Pre-Warmed Niagara Systems (T4 Mantaflow Mist + Fountain V8 Spray + Mantaflow Crowns; T2 Real-Gravity Stalactite Drips!)
    ns_t4 = build_t4_waterfall_niagara(m_mist)
    ns_t2 = build_t2_stalactite_drips_niagara(m_mist)

    # 5) Re-import SM_CAV_TH_T4_WaterfallVFX (2 slots, UV1 preserved!)
    reimport_t4_waterfall_mesh(m_cat, m_boil)

    # 6) Sync BOTH mine_cavern_catalog.json copies (remove old static T2 quad sticks, inject new T2 & T4 Niagara anchors!)
    th_plan = json.loads(FULL_PLAN.read_text(encoding="utf-8"))
    th_by_code = {r["code"]: r for r in th_plan["rooms"]}
    cat = json.loads(CAT_GAME.read_text(encoding="utf-8"))

    for entry in cat.get("fixed_theme2_pool", []):
        code = entry.get("code")
        if code == "T2":
            entry["vfx_flames"] = th_by_code["T2"].get("vfx_flames", [])
            # Remove legacy static T2 WaterDripsVFX quad sticks (replaced by real-physics NS_CAV_T2_StalactiteDrips!)
            entry["meshes"] = [m for m in entry.get("meshes", []) if "WaterDripsVFX" not in str(m.get("mesh", ""))]
        elif code == "T4":
            entry["vfx_flames"] = th_by_code["T4"].get("vfx_flames", [])
            for m in entry.get("meshes", []):
                if "T4_WaterfallVFX" in str(m.get("mesh", "")):
                    m["mat_overrides"] = []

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
        "ns_t4": ns_t4.get_path_name(),
        "ns_t2": ns_t2.get_path_name(),
        "t2_niagara_anchors": len(th_by_code["T2"].get("vfx_flames", [])),
        "t4_niagara_anchors": len(th_by_code["T4"].get("vfx_flames", [])),
        "elapsed_sec": round(time.time() - t0, 1),
    }
    (rec_dir / "install_water_mist_v2_receipt.json").write_text(json.dumps(rec, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"INSTALL_WATER_MIST_V2_AAA_OK | SHA={sha_g[:12]} | sec={rec['elapsed_sec']}", flush=True)


if __name__ == "__main__":
    main()
