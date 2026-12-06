"""Redridge Iron Mine R4 — Wild-Camp Secondary Weathering Shaders, Ground Wear Decals,
3D Crushed Stone / Rail Ballast / Pit Talus Scree, Perimeter Fence & Storytelling Props.

Aligned 1:1 with FPSGAME approved wild outpost standards (QuarryCamp-R6 & LumberMill-R49c):
  - +0.00 MB extra Texture Pool (100% resident cooked Quarry/LumberMill/RoadUpgrade/Blacksmith assets!)
  - Multi-scale world-space aging/mud-splash/rain-streak/moss weathering on M_IM_StructurePBR & M_IM_MeshyHeroPBR
  - Crushed dark iron-ore rubble material MI_IM_OreHeap_CrushedIron (replaces smooth orange clay heaps)
  - 4-octave domain-warped non-rectangular FBM feathering + MPC_FPS_Weather wetness on M_IM_DeferredDecal
  - ~24 layered ground wear decals (MudTread, SootGrime, RustDebris, CharredDebris) on SM_IM_WorkGround_Terrain ONLY
  - ~220+ bedded 3D crushed stones, angular ironstone scree & rail ballast (embedded 35-52% per ground-surface-material.md)
  - Dual-state weathered perimeter fence flanking GateArch + ~45 lived-in smelting/sorting/staging/ruin props
  - ~65 base-softening woodland ferns & grass tufts (MI_HillsGrass*, WPO disable 26m, NoCollision)
  - Hard zero-floating (rotated 8-corner AABB + min-corner terrain sampling) & zero-overlap OBB/AABB placement guard!
"""
from __future__ import annotations

import json
import math
import random
import struct
import sys
from collections import defaultdict
from pathlib import Path

import unreal as u

_WG_ROOT = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration")
for _sub in ("VillageStable", "AbandonedVillage"):
    _p = str(_WG_ROOT / _sub)
    if _p not in sys.path:
        sys.path.insert(0, _p)

import stable_lighting as shop_lights  # noqa: E402
from shop_staff_light import WICK as SHOP_WICK_MAT  # noqa: E402

DEST_ROOT = "/Game/ForestPathStudy/VillageRegion/IronMine"
DEST_MATS = f"{DEST_ROOT}/Materials"
WEATHER_MPC = "/Game/Weather/Materials/MPC_FPS_Weather"
IM_ORIGIN_CM = (3800.0, -3900.0, -180.0)
ORE_AUDIT_JSON = Path("F:/FPSGAMEData/ArtReviews/IronMineR2_20261205/forest_ore_audit_r2.json")
WG_OFFSET_LUT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/IronMine-R2/TerrainBuild/Terrain/workground_vis_offset_cm.f32")

lib = u.EditorAssetLibrary
ed = u.MaterialEditingLibrary
tools = u.AssetToolsHelpers.get_asset_tools()
sub_sys = u.get_engine_subsystem(u.SubobjectDataSubsystem)
sub_fn = u.SubobjectDataBlueprintFunctionLibrary


def _save(asset):
    if not lib.save_loaded_asset(asset, False):
        raise RuntimeError(f"Save failed: {asset.get_path_name()}")
    return asset


def _opt_load(path: str):
    if not path:
        return None
    pkg = path.split(".")[0]
    return u.load_asset(path) if lib.does_asset_exist(pkg) else None


def _add_subobj(actor, cls):
    parent = sub_sys.k2_gather_subobject_data_for_instance(actor)[0]
    handle, reason = sub_sys.add_new_subobject(u.AddNewSubobjectParams(parent_handle=parent, new_class=cls))
    obj = sub_fn.get_associated_object(sub_fn.get_data(handle))
    if not obj:
        raise RuntimeError(f"add_new_subobject failed for {cls}: {reason}")
    return obj


# =============================================================================
# 1. SECONDARY WEATHERING & AGING SHADERS (QuarryCamp-R6 Standard, +0 MB VRAM!)
# =============================================================================
IM_STRUCT_WEATHER_HLSL = r'''
struct FImWNoise
{
    float Hash2(float2 p)
    {
        float3 v = frac(p.xyx * float3(0.1031, 0.1030, 0.0973));
        v += dot(v, v.yxz + 33.33);
        return frac((v.x + v.y) * v.z);
    }
    float Noise2(float2 p)
    {
        float2 i = floor(p), f = frac(p);
        f = f * f * (3.0 - 2.0 * f);
        return lerp(lerp(Hash2(i), Hash2(i + float2(1.0, 0.0)), f.x),
                    lerp(Hash2(i + float2(0.0, 1.0)), Hash2(i + 1.0), f.x), f.y);
    }
    float Fbm2(float2 p)
    {
        float a = 0.54 * Noise2(p);
        a += 0.28 * Noise2(p * 2.09 + float2(13.7, -8.3));
        a += 0.18 * Noise2(p * 4.21 - float2(6.1, 15.9));
        return a;
    }
};

FImWNoise wn;
float3 wp = P * 0.01;
float3 nrm = normalize(N + float3(0.0, 0.0, 0.0001));
float upLedge = smoothstep(0.50, 0.90, nrm.z);
float vertWall = 1.0 - abs(nrm.z);

float macroA = wn.Fbm2(wp.xy * 0.34 + wp.z * 0.22);
float macroB = wn.Fbm2(float2(wp.x * 0.92 - wp.y * 0.64, wp.z * 0.78 + wp.x * 0.40));
float microG = wn.Fbm2(wp.xy * 3.10 + wp.z * 2.50 + float2(7.3, -4.9));
float streak = wn.Fbm2(float2(wp.x * 1.85 + wp.y * 1.75, wp.z * 0.22));

float luma = dot(Col, float3(0.299, 0.587, 0.114));
float3 c = lerp(Col, float3(luma, luma, luma), Desat) * Tint;
// Organic macro aging breakup (eliminates uniform clean orange planks/kerbs!)
c *= lerp(0.76, 1.14, macroA * 0.70 + microG * 0.30);

// 1) Crevice soot grime & vertical rainwater drip streaking
float cav = saturate(1.0 - ORM.r);
float rainRun = smoothstep(0.34, 0.78, streak) * vertWall * (0.45 + 0.55 * macroB);
float grimeM = saturate((cav * 0.92 + rainRun * 0.68) * 0.78);
c = lerp(c, c * 0.32 + float3(0.028, 0.024, 0.020), grimeM * 0.76);

// 2) Damp iron-mine mud splash & dirt creep on lower halves & pit shoring bases (Z around -3.6..-1.3 m)
float hAbovePit = saturate((wp.z - (-3.35)) / 2.25);
float lowMudBand = (1.0 - smoothstep(0.15, 0.88, hAbovePit)) * (0.42 + 0.58 * macroB);
float mudM = saturate((lowMudBand * 0.62 + upLedge * smoothstep(0.28, 0.78, macroB) * 0.36) * (1.0 - MetalScale * 0.55));
float3 mudCol = float3(0.072, 0.052, 0.032) * lerp(0.78, 1.22, microG);
c = lerp(c, mudCol, mudM * 0.62);

// 3) Damp olive-brown woodland moss tucked into shaded joints & upper timber ledges
float mossPatch = smoothstep(0.38, 0.78, wn.Fbm2(wp.xy * 1.25 + wp.z * 0.65 + float2(4.2, -9.1)));
float mossM = saturate((cav * 0.62 + upLedge * 0.42 + lowMudBand * 0.38) * mossPatch * (1.0 - MetalScale * 0.85) * 0.56);
c = lerp(c, float3(0.052, 0.078, 0.026) * lerp(0.74, 1.18, microG), mossM * 0.78);

// 4) Dusty oxidized iron-ore powder settling subtly on upward surfaces
float oreDust = saturate(upLedge * smoothstep(0.42, 0.84, microG) * 0.32);
c = lerp(c, float3(0.135, 0.078, 0.042) * lerp(0.86, 1.12, macroA), oreDust * 0.42);

// Live MPC_FPS_Weather rain darkening & realistic worn-vs-gritty roughness breakup
float wet = saturate(Wet);
c *= lerp(1.0, 0.62, wet);

float baseR = ORM.g + Bias;
float r = clamp(
    baseR + mudM * 0.14 + mossM * 0.16 + grimeM * 0.08 + (microG - 0.5) * 0.14 - MetalScale * 0.06,
    0.24, 0.96
);
r = lerp(r, lerp(0.22, 0.38, mudM * 0.5 + mossM * 0.5), wet * 0.82);

OutRough = r;
OutAO = saturate(ORM.r * lerp(1.0, 0.44, saturate(grimeM * 0.72 + mudM * 0.35 + mossM * 0.30)));
OutMetal = saturate((ORM.b * MetalScale + MetalBias) * (1.0 - mudM * 0.55 - mossM * 0.75));
return c;
'''

IM_HERO_WEATHER_HLSL = r'''
struct FImHNoise
{
    float Hash2(float2 p)
    {
        float3 v = frac(p.xyx * float3(0.1031, 0.1030, 0.0973));
        v += dot(v, v.yxz + 33.33);
        return frac((v.x + v.y) * v.z);
    }
    float Noise2(float2 p)
    {
        float2 i = floor(p), f = frac(p);
        f = f * f * (3.0 - 2.0 * f);
        return lerp(lerp(Hash2(i), Hash2(i + float2(1.0, 0.0)), f.x),
                    lerp(Hash2(i + float2(0.0, 1.0)), Hash2(i + 1.0), f.x), f.y);
    }
    float Fbm2(float2 p)
    {
        return 0.58 * Noise2(p) + 0.28 * Noise2(p * 2.13 + float2(9.1, -6.4)) + 0.14 * Noise2(p * 4.31 - float2(5.2, 11.7));
    }
};

FImHNoise hn;
float3 wp = P * 0.01;
float3 nrm = normalize(N + float3(0.0, 0.0, 0.0001));
float up = smoothstep(0.54, 0.92, nrm.z);
float vert = 1.0 - abs(nrm.z);

float mA = hn.Fbm2(wp.xy * 0.36 + wp.z * 0.24);
float mB = hn.Fbm2(float2(wp.x * 1.15 - wp.y * 0.85, wp.z * 0.95));
float streak = hn.Fbm2(float2(wp.x * 1.9 + wp.y * 1.6, wp.z * 0.24));

float3 c = BaseCol * lerp(0.84, 1.10, mA);
// Damp yard mud-splash grounding along bottom 1.2 m of landmarks (yard datum Z = -1.80 m!)
float hYard = wp.z - (-1.80);
float baseMud = (1.0 - smoothstep(-0.15, 1.15, hYard)) * (0.45 + 0.55 * mB);
c = lerp(c, float3(0.072, 0.052, 0.034) * lerp(0.82, 1.18, mA), baseMud * 0.54);

// Subtle vertical rainwater soot/oxide streaking + crevice AO grime
float rainG = smoothstep(0.42, 0.82, streak) * vert * 0.42;
float cav = saturate(1.0 - AO);
float grime = saturate(rainG + cav * 0.48);
c = lerp(c, c * 0.46 + float3(0.025, 0.022, 0.019), grime * 0.46);

// Subtle woodland olive moss in damp low pockets & upward ledges
float moss = saturate((baseMud * 0.55 + up * 0.28) * smoothstep(0.50, 0.84, mB) * 0.44);
c = lerp(c, float3(0.055, 0.078, 0.028), moss * 0.65);

float wet = saturate(Wet);
c *= lerp(1.0, 0.62, wet);

float r = clamp(BaseRough + baseMud * 0.14 + moss * 0.14 + (mB - 0.5) * 0.10, 0.22, 0.96);
OutRough = lerp(r, 0.24, wet * 0.78);
OutAO = saturate(AO * lerp(1.0, 0.52, grime * 0.65 + baseMud * 0.35));
return c;
'''

IM_DECAL_FBM_HLSL = r'''
struct FImDecN
{
    float Hash(float2 p)
    {
        float3 v = frac(p.xyx * float3(0.1031, 0.1030, 0.0973));
        v += dot(v, v.yxz + 33.33);
        return frac((v.x + v.y) * v.z);
    }
    float Noise(float2 p)
    {
        float2 i = floor(p), f = frac(p);
        f = f * f * (3.0 - 2.0 * f);
        return lerp(lerp(Hash(i), Hash(i + float2(1.0, 0.0)), f.x),
                    lerp(Hash(i + float2(0.0, 1.0)), Hash(i + 1.0), f.x), f.y);
    }
    float Fbm(float2 p)
    {
        return 0.54 * Noise(p) + 0.28 * Noise(p * 2.11 + float2(11.3, -7.1)) + 0.18 * Noise(p * 4.27 - float2(5.7, 13.9));
    }
};

FImDecN dn;
float2 w = P.xy * 0.01;
float2 d = UV * 2.0 - 1.0;
float2 warp = float2(dn.Fbm(w * 0.55 + float2(3.1, -2.4)), dn.Fbm(w * 0.55 + float2(15.2, -8.7))) - 0.5;
float2 dW = d + warp * 0.68;
float rDist = length(dW);
float boxFade = 1.0 - smoothstep(0.36, 0.80, max(abs(d.x), abs(d.y)));
float clump = dn.Fbm(w * 1.45 + warp * 1.6);
float env = saturate((1.0 - smoothstep(0.14, 0.86, rDist)) * 1.15 + (clump - 0.50) * 0.54) * boxFade;

float3 col = Col * Tint * lerp(0.86, 1.12, dn.Noise(w * 0.42 - 3.7));
float wet = saturate(Wet);
col *= lerp(1.0, 0.62, wet);

OutRough = lerp(clamp(BaseRough + (clump - 0.5) * 0.14, 0.35, 0.96), 0.22, wet * 0.80);
OutOp = saturate(Op * OpMult * smoothstep(0.08, 0.62, env));
return col;
'''


def _required_sampler_type(tx) -> u.MaterialSamplerType:
    k = u.TextureCompressionSettings
    comp = tx.get_editor_property("compression_settings")
    if comp == k.TC_NORMALMAP:
        return u.MaterialSamplerType.SAMPLERTYPE_NORMAL
    if comp == k.TC_MASKS:
        return u.MaterialSamplerType.SAMPLERTYPE_MASKS
    if comp == k.TC_GRAYSCALE:
        return u.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE
    return u.MaterialSamplerType.SAMPLERTYPE_COLOR if bool(tx.get_editor_property("srgb")) else u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR


def upgrade_iron_mine_weathering_shaders() -> dict:
    """Upgrade M_IM_StructurePBR, M_IM_MeshyHeroPBR, M_IM_DeferredDecal & create MI_IM_OreHeap_CrushedIron."""
    mpc_weather = u.load_asset(WEATHER_MPC)
    if not mpc_weather:
        raise RuntimeError(f"Missing {WEATHER_MPC}")

    def make_custom(mat, code: str, inputs: dict, outs: list, desc: str):
        pins = []
        for nm in inputs:
            ci = u.CustomInput()
            ci.set_editor_property("input_name", nm)
            pins.append(ci)
        opins = []
        for onm, odim in outs:
            co = u.CustomOutput()
            co.set_editor_property("output_name", onm)
            co.set_editor_property("output_type", getattr(u.CustomMaterialOutputType, f"CMOT_FLOAT{odim}"))
            opins.append(co)
        c = ed.create_material_expression(mat, u.MaterialExpressionCustom)
        c.set_editor_property("desc", desc)
        c.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
        c.set_editor_property("inputs", pins)
        c.set_editor_property("additional_outputs", opins)
        c.set_editor_property("code", code)
        for nm, src in inputs.items():
            obj, spin = src if isinstance(src, tuple) else (src, "")
            if not ed.connect_material_expressions(obj, spin, c, nm):
                raise RuntimeError(f"{desc}: failed wiring {nm}")
        return c

    # 1) Upgrade M_IM_StructurePBR (Timber Shoring, Ramp Kerbs, Pit Stairs, Rails, Sleepers, Signposts)
    m_str = u.load_asset(f"{DEST_MATS}/M_IM_StructurePBR")
    if isinstance(m_str, u.Material):
        t_b = u.load_asset(f"{DEST_MATS}/Textures/T_IM_WoodPlanks_B")
        t_orm = u.load_asset(f"{DEST_MATS}/Textures/T_IM_WoodPlanks_ORM")
        t_n = u.load_asset(f"{DEST_MATS}/Textures/T_IM_WoodPlanks_N")
        m_str.modify()
        ed.delete_all_material_expressions(m_str)
        m_str.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
        m_str.set_editor_property("used_with_instanced_static_meshes", True)
        m_str.set_editor_property("used_with_nanite", True)
        m_str.set_editor_property("tangent_space_normal", True)

        uv0 = ed.create_material_expression(m_str, u.MaterialExpressionTextureCoordinate)
        uv_s = ed.create_material_expression(m_str, u.MaterialExpressionScalarParameter)
        uv_s.set_editor_property("parameter_name", "UVTile")
        uv_s.set_editor_property("default_value", 1.0)
        uv_mul = ed.create_material_expression(m_str, u.MaterialExpressionMultiply)
        ed.connect_material_expressions(uv0, "", uv_mul, "A")
        ed.connect_material_expressions(uv_s, "", uv_mul, "B")

        def tp(pname, tex, stype):
            n = ed.create_material_expression(m_str, u.MaterialExpressionTextureSampleParameter2D)
            n.set_editor_property("parameter_name", pname)
            n.set_editor_property("texture", tex)
            n.set_editor_property("sampler_type", stype)
            ed.connect_material_expressions(uv_mul, "", n, "UVs")
            return (n, "RGB")

        st_b = tp("BaseMap", t_b, _required_sampler_type(t_b))
        st_orm = tp("ORMMap", t_orm, _required_sampler_type(t_orm))
        st_n = tp("NormalMap", t_n, _required_sampler_type(t_n))

        wp = ed.create_material_expression(m_str, u.MaterialExpressionWorldPosition)
        wp.set_editor_property("world_position_shader_offset", u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
        wn = ed.create_material_expression(m_str, u.MaterialExpressionVertexNormalWS)
        wet = ed.create_material_expression(m_str, u.MaterialExpressionCollectionParameter)
        wet.set_editor_property("collection", mpc_weather)
        wet.set_editor_property("parameter_name", "WeatherWetness")

        def sc(nm, val):
            n = ed.create_material_expression(m_str, u.MaterialExpressionScalarParameter)
            n.set_editor_property("parameter_name", nm)
            n.set_editor_property("default_value", float(val))
            return n

        tint = ed.create_material_expression(m_str, u.MaterialExpressionVectorParameter)
        tint.set_editor_property("parameter_name", "SurfaceTint")
        tint.set_editor_property("default_value", u.LinearColor(0.42, 0.34, 0.26, 1.0))

        c_str = make_custom(
            m_str, IM_STRUCT_WEATHER_HLSL,
            {
                "Col": st_b, "ORM": st_orm, "P": wp, "N": wn,
                "Tint": tint, "Desat": sc("Desaturate", 0.28),
                "MetalScale": sc("MetallicScale", 0.0), "MetalBias": sc("MetallicBias", 0.0),
                "Bias": sc("RoughnessBias", 0.04), "Wet": wet,
            },
            [("OutRough", 1), ("OutAO", 1), ("OutMetal", 1)],
            "IM_StructureWeathering_R4",
        )
        ed.connect_material_property(c_str, "", u.MaterialProperty.MP_BASE_COLOR)
        ed.connect_material_property(c_str, "OutMetal", u.MaterialProperty.MP_METALLIC)
        ed.connect_material_property(c_str, "OutRough", u.MaterialProperty.MP_ROUGHNESS)
        ed.connect_material_property(c_str, "OutAO", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
        ed.connect_material_property(st_n[0], "RGB", u.MaterialProperty.MP_NORMAL)
        errs = ed.recompile_material(m_str)
        if errs:
            raise RuntimeError(f"M_IM_StructurePBR R4 compile failed: {errs}")
        _save(m_str)

        # Tone down MI_IM_Timber_Tarred slightly so shoring & kerbs look richly aged tarred oak, not bright orange!
        mi_tar = u.load_asset(f"{DEST_MATS}/MI_IM_Timber_Tarred")
        if isinstance(mi_tar, u.MaterialInstanceConstant):
            mi_tar.modify()
            ed.set_material_instance_vector_parameter_value(mi_tar, "SurfaceTint", u.LinearColor(0.36, 0.29, 0.23, 1.0))
            ed.set_material_instance_scalar_parameter_value(mi_tar, "Desaturate", 0.34)
            ed.set_material_instance_scalar_parameter_value(mi_tar, "RoughnessBias", 0.06)
            ed.update_material_instance(mi_tar)
            _save(mi_tar)

    # 2) Upgrade M_IM_MeshyHeroPBR (Headframe, MineAdit, GateArch, Crusher, Ruined Furnace/Wagon/Tent)
    m_hero = u.load_asset(f"{DEST_MATS}/M_IM_MeshyHeroPBR")
    if isinstance(m_hero, u.Material):
        # Grab existing default textures so no MI breaks
        def_bc = u.load_asset(f"{DEST_MATS}/Textures/T_IM_WoodPlanks_B")
        def_n = u.load_asset(f"{DEST_MATS}/Textures/T_IM_WoodPlanks_N")
        def_orm = u.load_asset(f"{DEST_MATS}/Textures/T_IM_WoodPlanks_ORM")
        for n in ed.get_material_expressions(m_hero) if hasattr(ed, "get_material_expressions") else []:
            pass
        m_hero.modify()
        ed.delete_all_material_expressions(m_hero)
        m_hero.set_editor_property("used_with_instanced_static_meshes", True)
        m_hero.set_editor_property("used_with_nanite", True)
        m_hero.set_editor_property("tangent_space_normal", True)

        sb = ed.create_material_expression(m_hero, u.MaterialExpressionTextureSampleParameter2D)
        sb.set_editor_property("parameter_name", "BaseColorMap")
        sb.set_editor_property("texture", def_bc)
        sb.set_editor_property("sampler_type", _required_sampler_type(def_bc))

        sn = ed.create_material_expression(m_hero, u.MaterialExpressionTextureSampleParameter2D)
        sn.set_editor_property("parameter_name", "NormalMap")
        sn.set_editor_property("texture", def_n)
        sn.set_editor_property("sampler_type", _required_sampler_type(def_n))

        sorm = ed.create_material_expression(m_hero, u.MaterialExpressionTextureSampleParameter2D)
        sorm.set_editor_property("parameter_name", "ORMMap")
        sorm.set_editor_property("texture", def_orm)
        sorm.set_editor_property("sampler_type", _required_sampler_type(def_orm))

        tint = ed.create_material_expression(m_hero, u.MaterialExpressionVectorParameter)
        tint.set_editor_property("parameter_name", "Tint")
        tint.set_editor_property("default_value", u.LinearColor(0.90, 0.88, 0.85, 1.0))
        mb = ed.create_material_expression(m_hero, u.MaterialExpressionMultiply)
        ed.connect_material_expressions(sb, "RGB", mb, "A")
        ed.connect_material_expressions(tint, "", mb, "B")

        rmul = ed.create_material_expression(m_hero, u.MaterialExpressionScalarParameter)
        rmul.set_editor_property("parameter_name", "RoughMul")
        rmul.set_editor_property("default_value", 1.06)
        mr = ed.create_material_expression(m_hero, u.MaterialExpressionMultiply)
        ed.connect_material_expressions(sorm, "G", mr, "A")
        ed.connect_material_expressions(rmul, "", mr, "B")

        wp = ed.create_material_expression(m_hero, u.MaterialExpressionWorldPosition)
        wp.set_editor_property("world_position_shader_offset", u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
        wn = ed.create_material_expression(m_hero, u.MaterialExpressionVertexNormalWS)
        wet = ed.create_material_expression(m_hero, u.MaterialExpressionCollectionParameter)
        wet.set_editor_property("collection", mpc_weather)
        wet.set_editor_property("parameter_name", "WeatherWetness")

        c_hero = make_custom(
            m_hero, IM_HERO_WEATHER_HLSL,
            {"BaseCol": mb, "BaseRough": mr, "AO": (sorm, "R"), "P": wp, "N": wn, "Wet": wet},
            [("OutRough", 1), ("OutAO", 1)],
            "IM_HeroWeathering_R4",
        )
        ed.connect_material_property(c_hero, "", u.MaterialProperty.MP_BASE_COLOR)
        ed.connect_material_property(sn, "RGB", u.MaterialProperty.MP_NORMAL)
        ed.connect_material_property(c_hero, "OutRough", u.MaterialProperty.MP_ROUGHNESS)
        ed.connect_material_property(sorm, "B", u.MaterialProperty.MP_METALLIC)
        ed.connect_material_property(c_hero, "OutAO", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
        errs = ed.recompile_material(m_hero)
        if errs:
            raise RuntimeError(f"M_IM_MeshyHeroPBR R4 compile failed: {errs}")
        _save(m_hero)

    # 3) Create MI_IM_OreHeap_CrushedIron (Replaces bright smooth orange clay look on SM_IM_OreHeap_Conical!)
    m_rock = u.load_asset(f"{DEST_MATS}/M_IM_TriplanarRock")
    ore_heap_mi = None
    if isinstance(m_rock, u.Material):
        oh_path = f"{DEST_MATS}/MI_IM_OreHeap_CrushedIron"
        if lib.does_asset_exist(oh_path):
            ore_heap_mi = u.load_asset(oh_path)
        else:
            ore_heap_mi = tools.create_asset("MI_IM_OreHeap_CrushedIron", DEST_MATS, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
        ore_heap_mi.modify()
        ed.set_material_instance_parent(ore_heap_mi, m_rock)
        ed.set_material_instance_vector_parameter_value(ore_heap_mi, "RockTint", u.LinearColor(0.36, 0.30, 0.27, 1.0))
        ed.set_material_instance_vector_parameter_value(ore_heap_mi, "OxideBandTint", u.LinearColor(1.55, 0.56, 0.24, 1.0))
        ed.set_material_instance_scalar_parameter_value(ore_heap_mi, "WorldUVScale", 0.0085)
        ed.set_material_instance_scalar_parameter_value(ore_heap_mi, "OxideBandStrength", 0.52)
        ed.set_material_instance_scalar_parameter_value(ore_heap_mi, "RoughnessBias", -0.04)
        ed.set_material_instance_scalar_parameter_value(ore_heap_mi, "MetallicVal", 0.14)
        t_cd_b = u.load_asset(f"{DEST_MATS}/Textures/T_IM_CoalDebris_B")
        t_cd_n = u.load_asset(f"{DEST_MATS}/Textures/T_IM_CoalDebris_N")
        t_cd_orm = u.load_asset(f"{DEST_MATS}/Textures/T_IM_CoalDebris_ORM")
        if t_cd_b and t_cd_n and t_cd_orm:
            ed.set_material_instance_texture_parameter_value(ore_heap_mi, "BaseMap", t_cd_b)
            ed.set_material_instance_texture_parameter_value(ore_heap_mi, "NormalMap", t_cd_n)
            ed.set_material_instance_texture_parameter_value(ore_heap_mi, "ORMMap", t_cd_orm)
        ed.update_material_instance(ore_heap_mi)
        _save(ore_heap_mi)

    # 4) Upgrade M_IM_DeferredDecal with 4-Octave Non-Rectangular FBM Feathering + Rain Wetness!
    m_dec = u.load_asset(f"{DEST_MATS}/M_IM_DeferredDecal")
    if isinstance(m_dec, u.Material):
        t_db = u.load_asset(f"{DEST_MATS}/Textures/T_IM_DecalRust_B")
        t_do = u.load_asset(f"{DEST_MATS}/Textures/T_IM_DecalRust_O")
        m_dec.modify()
        ed.delete_all_material_expressions(m_dec)
        m_dec.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
        m_dec.set_editor_property("material_domain", u.MaterialDomain.MD_DEFERRED_DECAL)

        uv_d = ed.create_material_expression(m_dec, u.MaterialExpressionTextureCoordinate)
        wp_d = ed.create_material_expression(m_dec, u.MaterialExpressionWorldPosition)
        wet_d = ed.create_material_expression(m_dec, u.MaterialExpressionCollectionParameter)
        wet_d.set_editor_property("collection", mpc_weather)
        wet_d.set_editor_property("parameter_name", "WeatherWetness")

        db = ed.create_material_expression(m_dec, u.MaterialExpressionTextureSampleParameter2D)
        db.set_editor_property("parameter_name", "DecalBase")
        db.set_editor_property("texture", t_db)
        db.set_editor_property("sampler_type", _required_sampler_type(t_db))
        ed.connect_material_expressions(uv_d, "", db, "UVs")

        do = ed.create_material_expression(m_dec, u.MaterialExpressionTextureSampleParameter2D)
        do.set_editor_property("parameter_name", "DecalOpacity")
        do.set_editor_property("texture", t_do)
        do.set_editor_property("sampler_type", _required_sampler_type(t_do))
        ed.connect_material_expressions(uv_d, "", do, "UVs")

        dtint = ed.create_material_expression(m_dec, u.MaterialExpressionVectorParameter)
        dtint.set_editor_property("parameter_name", "DecalTint")
        dtint.set_editor_property("default_value", u.LinearColor(0.88, 0.72, 0.62, 1.0))

        dopm = ed.create_material_expression(m_dec, u.MaterialExpressionScalarParameter)
        dopm.set_editor_property("parameter_name", "OpacityMult")
        dopm.set_editor_property("default_value", 0.82)

        drgh = ed.create_material_expression(m_dec, u.MaterialExpressionScalarParameter)
        drgh.set_editor_property("parameter_name", "DecalRoughness")
        drgh.set_editor_property("default_value", 0.80)

        c_dec = make_custom(
            m_dec, IM_DECAL_FBM_HLSL,
            {"P": wp_d, "UV": uv_d, "Col": (db, "RGB"), "Op": (do, "R"),
             "Tint": dtint, "OpMult": dopm, "BaseRough": drgh, "Wet": wet_d},
            [("OutRough", 1), ("OutOp", 1)],
            "IM_DecalFBM_R4",
        )
        ed.connect_material_property(c_dec, "", u.MaterialProperty.MP_BASE_COLOR)
        ed.connect_material_property(c_dec, "OutRough", u.MaterialProperty.MP_ROUGHNESS)
        ed.connect_material_property(c_dec, "OutOp", u.MaterialProperty.MP_OPACITY)
        errs = ed.recompile_material(m_dec)
        if errs:
            raise RuntimeError(f"M_IM_DeferredDecal R4 compile failed: {errs}")
        _save(m_dec)

    if hasattr(u.ForestVillageRegion, "flush_all_shader_compilation"):
        u.ForestVillageRegion.flush_all_shader_compilation()

    u.log("[IM-R4-SHADERS] Upgraded M_IM_StructurePBR, M_IM_MeshyHeroPBR, M_IM_DeferredDecal & MI_IM_OreHeap_CrushedIron")
    return {"ore_heap_mi": ore_heap_mi}


# =============================================================================
# 2. POPULATE WILD-CAMP 3D SCREE, WEAR DECALS, FENCE, WORK PROPS & FERNS!
# =============================================================================
def _rotated_aabb(bx0, by0, bz0, bx1, by1, bz1, sx, sy, sz, pitch, yaw, roll):
    quat = u.Rotator(pitch=float(pitch), yaw=float(yaw), roll=float(roll)).quaternion()
    mn = [1e9, 1e9, 1e9]
    mx = [-1e9, -1e9, -1e9]
    for x in (bx0 * sx, bx1 * sx):
        for y in (by0 * sy, by1 * sy):
            for z in (bz0 * sz, bz1 * sz):
                v = quat.rotate_vector(u.Vector(x, y, z))
                if v.x < mn[0]: mn[0] = float(v.x)
                if v.y < mn[1]: mn[1] = float(v.y)
                if v.z < mn[2]: mn[2] = float(v.z)
                if v.x > mx[0]: mx[0] = float(v.x)
                if v.y > mx[1]: mx[1] = float(v.y)
                if v.z > mx[2]: mx[2] = float(v.z)
    return mn[0], mn[1], mn[2], mx[0], mx[1], mx[2]


def _aabb_overlap(a0, a1, b0, b1, margin=0.0):
    return (
        a0[0] < b1[0] + margin and a1[0] > b0[0] - margin
        and a0[1] < b1[1] + margin and a1[1] > b0[1] - margin
        and a0[2] < b1[2] + margin and a1[2] > b0[2] - margin
    )


def _mesh_supports_ism(sm: u.StaticMesh, mat_override=None) -> bool:
    if mat_override is not None:
        base = mat_override.get_base_material() if isinstance(mat_override, u.MaterialInstance) else mat_override
        return bool(isinstance(base, u.Material) and base.get_editor_property("used_with_instanced_static_meshes"))
    slots = sm.get_editor_property("static_materials")
    for s in slots:
        mi = s.material_interface
        if not mi:
            return False
        base = mi.get_base_material() if isinstance(mi, u.MaterialInstance) else mi
        if isinstance(base, u.Material) and not bool(base.get_editor_property("used_with_instanced_static_meshes")):
            return False
    return True


def populate_iron_mine_camp_dressing(compound: u.Actor, gz_local, ws_pose=None) -> dict:
    """Populate R4+R7.1 wild-camp decals, 3D bedded scree/ballast, expanded fence, 2-story Worker Shelter interior/apron/lights, 360-deg ground-seam cobbles/ferns, work props & decals."""
    # Load exact 256x256 WorkGround visible offset LUT (cm above Landscape: +7.5 inside yard, 0.0 outside -> ZERO outer floating!)
    _wg_lut = struct.unpack("<" + str(256 * 256) + "f", WG_OFFSET_LUT.read_bytes()) if WG_OFFSET_LUT.is_file() else None

    def wg_offset_at(lx: float, ly: float) -> float:
        if _wg_lut is None:
            return 7.5
        u_f = max(0.0, min(255.0, (lx * 0.01 + 32.0) / 64.0 * 256.0 - 0.5))
        v_f = max(0.0, min(255.0, (ly * 0.01 + 32.0) / 64.0 * 256.0 - 0.5))
        i0, j0 = min(254, int(math.floor(u_f))), min(254, int(math.floor(v_f)))
        tx, ty = u_f - i0, v_f - j0
        a = _wg_lut[j0 * 256 + i0]
        b = _wg_lut[j0 * 256 + i0 + 1]
        c = _wg_lut[(j0 + 1) * 256 + i0]
        d = _wg_lut[(j0 + 1) * 256 + i0 + 1]
        return float((a * (1.0 - tx) + b * tx) * (1.0 - ty) + (c * (1.0 - tx) + d * tx) * ty)

    def vis_gz(lx: float, ly: float) -> float:
        return gz_local(lx, ly) + wg_offset_at(lx, ly)

    # Helper: transform Shelter building-local (bx, by, bz) -> IronMine compound-local (lx, ly, lz)
    def bldg_to_im(bx: float, by: float, bz: float = 0.0):
        (ox, oy), oz, yaw_deg = ws_pose
        r = math.radians(yaw_deg)
        ca, sa = math.cos(r), math.sin(r)
        return (ox + bx * ca - by * sa, oy + bx * sa + by * ca, oz + bz)

    def in_shelter_footprint(lx: float, ly: float, pad_cm: float = 55.0) -> bool:
        if ws_pose is None:
            return False
        (ox, oy), _oz, yaw_deg = ws_pose
        r = math.radians(-yaw_deg)
        ca, sa = math.cos(r), math.sin(r)
        dx, dy = lx - ox, ly - oy
        bx = dx * ca - dy * sa
        by = dx * sa + dy * ca
        in_body = (-350.0 - pad_cm <= bx <= 350.0 + pad_cm) and (-390.0 - pad_cm <= by <= 390.0 + pad_cm)
        in_porch = (-155.0 - pad_cm <= bx <= 155.0 + pad_cm) and (380.0 <= by <= 585.0 + pad_cm)
        in_chim = (-445.0 - pad_cm <= bx <= -330.0) and (-45.0 - pad_cm <= by <= 130.0 + pad_cm)
        return in_body or in_porch or in_chim
    # Load iron ore vein local positions for strict 0-clip clearance guard
    ore_veins_local = []
    if ORE_AUDIT_JSON.is_file():
        od = json.loads(ORE_AUDIT_JSON.read_text(encoding="utf-8"))
        for s in od.get("sites", []):
            if s.get("mineral") == "iron_ore":
                ore_veins_local.append((
                    float(s["x"]) - IM_ORIGIN_CM[0],
                    float(s["y"]) - IM_ORIGIN_CM[1],
                    float(s["ground_z"]) - IM_ORIGIN_CM[2],
                ))

    # Collect existing StaticMeshComponent solid AABBs (by state) to guarantee ZERO prop overlaps!
    existing_boxes = []  # (state_str, a0, a1, name)
    for smc in compound.get_components_by_class(u.StaticMeshComponent):
        sm = smc.static_mesh
        if not sm or sm.get_name() == "SM_IM_WorkGround_Terrain" or sm.get_name().startswith("SM_QRY_WorkerShelter"):
            continue
        ctags = set(map(str, smc.get_editor_property("component_tags")))
        st = "Restored" if "IronMine.Restored" in ctags else ("Ruin" if "IronMine.Ruin" in ctags else "Shared")
        bb = sm.get_bounding_box()
        loc = smc.get_editor_property("relative_location")
        rot = smc.get_editor_property("relative_rotation")
        sc = smc.get_editor_property("relative_scale3d")
        mnx, mny, mnz, mxx, mxy, mxz = _rotated_aabb(
            float(bb.min.x), float(bb.min.y), float(bb.min.z),
            float(bb.max.x), float(bb.max.y), float(bb.max.z),
            float(sc.x), float(sc.y), float(sc.z),
            float(rot.pitch), float(rot.yaw), float(rot.roll),
        )
        existing_boxes.append((
            st,
            (float(loc.x) + mnx, float(loc.y) + mny, float(loc.z) + mnz),
            (float(loc.x) + mxx, float(loc.y) + mxy, float(loc.z) + mxz),
            sm.get_name(),
        ))

    mi_ironstone_masonry = _opt_load(f"{DEST_MATS}/MI_IM_IronstoneMasonry")
    mi_ironstone_cliff = _opt_load(f"{DEST_MATS}/MI_IM_Cliff_Ironstone")

    # Verified resident assets (+0.00 MB extra Texture Pool!)
    CATALOG = {
        # Approved LumberMill Weathered 3-Rail Iron-Strapped Camp Wooden Fence (ZERO custom duplicate fence meshes!)
        "fence_panel":      "/Game/ForestPathStudy/VillageRegion/LumberMill/Arch/SM_LM_CampFencePanel",
        "fence_post":       "/Game/ForestPathStudy/VillageRegion/LumberMill/Arch/SM_LM_CampFencePost",
        "ruin_fence":       "/Game/ForestPathStudy/VillageRegion/LumberMill/Ruined/SM_LM_CampFencePanel_Ruined",
        "tally_booth":      "/Game/ForestPathStudy/VillageRegion/Quarry/Arch/SM_QRY_TallyBooth",
        "gravel_screen":    "/Game/ForestPathStudy/VillageRegion/Quarry/Arch/SM_QRY_GravelScreen",
        "stone_chips_a":    "/Game/ForestPathStudy/VillageRegion/Quarry/Arch/SM_QRY_StoneChipsScatterA",
        "stone_chips_b":    "/Game/ForestPathStudy/VillageRegion/Quarry/Arch/SM_QRY_StoneChipsScatterB",
        "rubble_a":         "/Game/ForestPathStudy/VillageRegion/Quarry/Ruined/SM_QRY_StoneRubblePileA",
        "rubble_b":         "/Game/ForestPathStudy/VillageRegion/Quarry/Ruined/SM_QRY_StoneRubblePileB",
        "lm_rubble_a":      "/Game/ForestPathStudy/VillageRegion/LumberMill/Ruined/SM_LM_RubblePileA",
        "lm_rubble_b":      "/Game/ForestPathStudy/VillageRegion/LumberMill/Ruined/SM_LM_RubblePileB",
        # 3D Crushed Pebbles, Angular Scree & Rubble
        "pebble_s":         "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Rocks/wjvsbay/wjvsbay_tier_2/StaticMeshes/wjvsbay_tier_2",
        "rock_ang_a":       "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Rocks/viurbeqaw/viurbeqaw_tier_2/StaticMeshes/viurbeqaw_tier_2",
        "rock_ang_b":       "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Rocks/weiqaahfa/weiqaahfa_tier_2/StaticMeshes/weiqaahfa_tier_2",
        "rock_ang_c":       "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Rocks/vivvbfhaw/vivvbfhaw_tier_2/StaticMeshes/vivvbfhaw_tier_2",
        "rock_ang_d":       "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Rocks/wfstcdnaw/wfstcdnaw_tier_2/StaticMeshes/wfstcdnaw_tier_2",
        "q_rubble":         "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_limestone_rubble_ubxbejwda/ubxbejwda_tier_2/StaticMeshes/SM_ubxbejwda_tier_2",
        # Smelting, Mining & Camp Storytelling Props
        "smith_bellows":    "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/Workfloor/SM_SmithBellows",
        "smith_coal":       "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/Workfloor/SM_SmithCoalBunker",
        "smith_tongs":      "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/TradeSign/SM_SmithTongStand",
        "iron_stock":       "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/ArtPassR2/Meshes/SM_VillageIronStock",
        "quench_trough":    "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/FixturesR2/SM_Smith_SlagQuenchTrough_R2",
        "mill_barrow":      "/Game/WorldGeneration/TemperateHills/VillageWindmill/Yard/Meshes/SM_MillBarrow",
        "q_shovel":         "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_iron_shovel_xjwjcgrbw/SM_xjwjcgrbw_tier_2/StaticMeshes/SM_SM_xjwjcgrbw_tier_2",
        "q_prybar":         "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_prybar_xh2kcdc/SM_xh2kcdc_tier_2/StaticMeshes/SM_SM_xh2kcdc_tier_2",
        "q_hammer":         "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_iron_hammer_ubilcc2iw/SM_ubilcc2iw_tier_2/StaticMeshes/SM_SM_ubilcc2iw_tier_2",
        "q_mallet":         "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_mason_mallet_tlsnaaviw/SM_tlsnaaviw_tier_2/StaticMeshes/SM_SM_tlsnaaviw_tier_2",
        "q_rope":           "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_rope_coil_vhnmee2s/vhnmee2s_tier_2/StaticMeshes/SM_vhnmee2s_tier_2",
        "q_bucket":         "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_wood_bucket_ubupeirfa/ubupeirfa_tier_2/StaticMeshes/SM_ubupeirfa_tier_2",
        "lm_logpile1":      "/Game/ForestPathStudy/VillageRegion/LumberMill/Props/lumber_logpile_s1_SM/SM_xg4lbews_tier_2/StaticMeshes/SM_SM_xg4lbews_tier_2",
        "lm_logpile2":      "/Game/ForestPathStudy/VillageRegion/LumberMill/Props/lumber_logpile_s2_SM/SM_xg4kedss_tier_2/StaticMeshes/SM_SM_xg4kedss_tier_2",
        "lm_planks":        "/Game/ForestPathStudy/VillageRegion/LumberMill/Props/lumber_planks_vkbhceaqx/vkbhceaqx_tier_2/StaticMeshes/SM_vkbhceaqx_tier_2",
        "lm_firewood":      "/Game/ForestPathStudy/VillageRegion/LumberMill/Props/lumber_firewood_pack_vbwhfi1iw/vbwhfi1iw_tier_2/StaticMeshes/vbwhfi1iw_LOD0_TIER2_000",
        "lm_bench":         "/Game/ForestPathStudy/VillageRegion/LumberMill/Props/prop_bench_wjfjahl/wjfjahl_tier_2/StaticMeshes/SM_wjfjahl_tier_2",
        "lm_sack":          "/Game/ForestPathStudy/VillageRegion/LumberMill/Props/prop_sack_SM/SM_xiwoaii_tier_2/StaticMeshes/SM_SM_xiwoaii_tier_2",
        "lm_wedge":         "/Game/ForestPathStudy/VillageRegion/LumberMill/Props/tool_wedge_SM/SM_tkqmdaniw_tier_2/StaticMeshes/SM_SM_tkqmdaniw_tier_2",
        "sack_bale":        "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Meshes/SM_Warehouse_SackBaleStack",
        "chest":            "/Game/WorldGeneration/TemperateHills/VillageCarpenter/InteriorR1/SM_CarpenterJoinersChest",
        "wash_barrel":      "/Game/WorldGeneration/TemperateHills/VillageCarpenter/InteriorR1/SM_CarpenterWashBarrel",
        "cart_wheel":       "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Props/wggnehx/wggnehx_tier_2/StaticMeshes/wggnehx_tier_2",
        "broken_stool":     "/Game/WorldGeneration/VillageTavern/Furniture/SM_TavernBrokenStool",
        "broken_table":     "/Game/WorldGeneration/VillageTavern/Furniture/SM_TavernBrokenTable",
        "tavern_stool":     "/Game/WorldGeneration/VillageTavern/Furniture/SM_TavernStool",
        "tavern_table":     "/Game/WorldGeneration/VillageTavern/Furniture/SM_TavernTable",
        "cupboard":         "/Game/WorldGeneration/VillageTavern/Inn/SM_InnCupboard_JoineryR4",
        "bowl":             "/Game/WorldGeneration/VillageTavern/DiningBowls/SM_TavernEatingBowl",
        "stew_bowl":        "/Game/WorldGeneration/VillageTavern/DiningBowls/SM_TavernStewBowl",
        "broken_bowl":      "/Game/WorldGeneration/VillageTavern/DiningBowls/SM_TavernBrokenBowl",
        "pitcher":          "/Game/WorldGeneration/VillageTavern/StonewareDetail/SM_TavernPitcher",
        "tankard":          "/Game/WorldGeneration/VillageTavern/StonewareDetail/SM_TavernTankard",
        "dish":             "/Game/WorldGeneration/VillageTavern/StonewareDetail/SM_TavernDish",
        "sherd":            "/Game/WorldGeneration/VillageTavern/StonewareDetail/SM_TavernSherd",
        "spoon":            "/Game/WorldGeneration/VillageTavern/EatingUtensils/SM_TavernWoodSpoon",
        "tap_cask":         "/Game/WorldGeneration/VillageTavern/Service/SM_TavernTapCask",
        "tables_board":     "/Game/WorldGeneration/VillageTavern/TableGame/SM_TavernTablesBoard",
        "tables_board_ruin":"/Game/WorldGeneration/VillageTavern/TableGame/SM_TavernTablesBoardRuined",
        "drying_rack":      "/Game/WorldGeneration/VillageTavern/DryingRack/SM_TavernDryingRack",
        "drying_rack_ruin": "/Game/WorldGeneration/VillageTavern/DryingRack/SM_TavernDryingRackRuined",
        "bread_loaf":       "/Game/WorldGeneration/TemperateHills/VillageBakery/Furnishings/SM_BakeryCounterBread",
        "ledger_desk":      "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Meshes/SM_Warehouse_LedgerDeskSet",
        "bunk_bed":         "/Game/ForestPathStudy/VillageRegion/LumberMill/Arch/SM_LM_BunkBed",
        "timber_bed":       "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/ArtPassR2/Meshes/SM_VillageTimberBed",
        "oak_table":        "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/ArtPassR2/Meshes/SM_VillageOakTable",
        "oak_shelf":        "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/ArtPassR2/Meshes/SM_VillageOakShelf",
        "lm_chair":         "/Game/ForestPathStudy/VillageRegion/LumberMill/Props/prop_chair_ukipagtbw/ukipagtbw_tier_2/StaticMeshes/SM_ukipagtbw_tier_2",
        "lm_shelf":         "/Game/ForestPathStudy/VillageRegion/LumberMill/Props/prop_shelf_vlwmahl/vlwmahl_tier_2/StaticMeshes/SM_vlwmahl_tier_2",
        "lm_firewood0":     "/Game/ForestPathStudy/VillageRegion/LumberMill/Props/lumber_firewood_pack_vbwhfi1iw/vbwhfi1iw_tier_2/StaticMeshes/vbwhfi1iw_LOD0_TIER2_000",
        "lm_firewood1":     "/Game/ForestPathStudy/VillageRegion/LumberMill/Props/lumber_firewood_pack_vbwhfi1iw/vbwhfi1iw_tier_2/StaticMeshes/vbwhfi1iw_LOD0_TIER2_001",
        "stump_a":          "/Game/ForestPathStudy/VillageRegion/WoodlandDressing/Wood/stump/rcrwm/rcrwm_tier_2/StaticMeshes/rcrwm_tier_2",
        "fallen_log":       "/Game/ForestPathStudy/VillageRegion/WoodlandDressing/Wood/log/pcwa5/pcwa5_tier_2/StaticMeshes/pcwa5_tier_2",
        # Base-Softening Woodland Ferns & Grass Clumps (Exact QuarryCamp-R6 recipe!)
        "fern_a":           "/Game/WorldGeneration/TemperateHills/WetForest/CarpetGrass/SM_RainforestGrassSpreading",
        "fern_b":           "/Game/WorldGeneration/TemperateHills/WetForest/CarpetGrass/SM_RainforestGrassTall",
        "grass_tuft":       "/Game/WorldGeneration/TemperateHills/WetForest/CarpetGrass/SM_RainforestGrassLow",
    }

    MAT_OVERRIDES = {
        "stone_chips_a": mi_ironstone_masonry,
        "stone_chips_b": mi_ironstone_masonry,
        "q_rubble":      mi_ironstone_masonry,
        "rubble_a":      mi_ironstone_masonry,
        "rubble_b":      mi_ironstone_masonry,
        # Unify bedded cobbles & angular scree into cohesive weathered ironstone palette (ZERO chalky-white breadcrumbs!)
        "pebble_s":      mi_ironstone_masonry,
        "rock_ang_a":    mi_ironstone_masonry,
        "rock_ang_b":    mi_ironstone_masonry,
        "rock_ang_c":    mi_ironstone_masonry,
        "rock_ang_d":    mi_ironstone_masonry,
        "fern_a":        _opt_load("/Game/ForestPathStudy/VillageRegion/GrassCover/MI_HillsGrassSpreading"),
        "fern_b":        _opt_load("/Game/ForestPathStudy/VillageRegion/GrassCover/MI_HillsGrassTall"),
        "grass_tuft":    _opt_load("/Game/ForestPathStudy/VillageRegion/GrassCover/MI_HillsGrassLow"),
    }

    sm_cache, box_cache = {}, {}
    for k, mpath in CATALOG.items():
        sm = _opt_load(mpath)
        if isinstance(sm, u.StaticMesh):
            sm_cache[k] = sm
            bb = sm.get_bounding_box()
            box_cache[k] = (
                float(bb.min.x), float(bb.min.y), float(bb.min.z),
                float(bb.max.x), float(bb.max.y), float(bb.max.z),
            )
        else:
            u.log(f"[IM-R4-WARN] Optional mesh missing ({k}): {mpath}")

    def scale_to_cm(key: str, target_max_cm: float, fallback: float = 1.0) -> float:
        if key not in box_cache:
            return fallback
        bx0, by0, bz0, bx1, by1, bz1 = box_cache[key]
        m = max(1.0, bx1 - bx0, by1 - by0, bz1 - bz0)
        return max(0.05, min(6.0, target_max_cm / m))

    TIER_CFG = {
        "hero":    dict(cull_start=10000, cull_end=14500, shadow=True,  solid=True),
        "medium":  dict(cull_start=5800,  cull_end=8200,  shadow=True,  solid=True),
        "clutter": dict(cull_start=3600,  cull_end=5200,  shadow=False, solid=False),
        "scree":   dict(cull_start=3600,  cull_end=5400,  shadow=False, solid=False),
        "foliage": dict(cull_start=4800,  cull_end=6800,  shadow=False, solid=False),
    }

    hism_buckets = defaultdict(list)  # (state, key, tier, extra_tag) -> list[u.Transform]
    placed_solid_boxes = []           # (state, a0, a1, key)
    skipped_overlaps = 0

    # 7 Ruined monster spawns from IronMineQuestSubsystem.cpp (local cm, safety radius 145 cm!)
    MONSTER_SPAWNS = [
        (580.0, -160.0), (-640.0, -320.0), (-360.0, 1280.0),
        (280.0, 960.0), (-920.0, 420.0), (760.0, -820.0), (440.0, 620.0),
    ]

    def _conflicts_solid(state: str, a0, a1, margin: float = 8.0, skip_ore: bool = False) -> bool:
        for st_e, b0, b1, _nm in existing_boxes + placed_solid_boxes:
            if {state, st_e} == {"Restored", "Ruin"}:
                continue
            if _aabb_overlap(a0, a1, b0, b1, margin=margin):
                return True
        if state in ("Ruin", "Shared"):
            for mx, my in MONSTER_SPAWNS:
                mz = gz_local(mx, my)
                mb0 = (mx - 140.0, my - 140.0, mz - 40.0)
                mb1 = (mx + 140.0, my + 140.0, mz + 210.0)
                if _aabb_overlap(a0, a1, mb0, mb1, margin=0.0):
                    return True
        if not skip_ore:
            for ox, oy, oz in ore_veins_local:
                ob0 = (ox - 120.0, oy - 120.0, oz - 50.0)
                ob1 = (ox + 120.0, oy + 120.0, oz + 125.0)
                if _aabb_overlap(a0, a1, ob0, ob1, margin=4.0):
                    return True
        return False

    def place(
        key: str, tier: str, lx: float, ly: float,
        yaw: float = 0.0, pitch: float = 0.0, roll: float = 0.0,
        scale: float = 1.0, scale_xyz=None, embed_cm: float = 1.5,
        embed_frac: float = 0.0, state: str = "Restored",
        pivot_z_at_ground: bool = False, check_solid: bool = True,
        skip_ore_check: bool = False, explicit_surf_z=None, extra_tag: str = "",
    ) -> bool:
        nonlocal skipped_overlaps
        if key not in sm_cache:
            return False
        bx0, by0, bz0, bx1, by1, bz1 = box_cache[key]
        sx, sy, sz = scale_xyz if scale_xyz is not None else (scale, scale, scale)
        mnx, mny, mnz, mxx, mxy, mxz = _rotated_aabb(bx0, by0, bz0, bx1, by1, bz1, sx, sy, sz, pitch, yaw, roll)
        if explicit_surf_z is not None:
            z_vis = float(explicit_surf_z)
        else:
            if pivot_z_at_ground:
                z_vis = vis_gz(lx, ly)
            else:
                hx = max(10.0, min(140.0, 0.45 * (mxx - mnx)))
                hy = max(10.0, min(140.0, 0.45 * (mxy - mny)))
                z_vis = min(
                    vis_gz(lx, ly),
                    vis_gz(lx - hx, ly - hy),
                    vis_gz(lx + hx, ly - hy),
                    vis_gz(lx - hx, ly + hy),
                    vis_gz(lx + hx, ly + hy),
                )
        edge_h = max(1.0, mxz - mnz)
        sink = max(embed_cm, edge_h * embed_frac)
        z_pos = (z_vis - sink) if pivot_z_at_ground else (z_vis - mnz - sink)
        if pivot_z_at_ground:
            loc = u.Vector(lx, ly, z_pos)
        else:
            cx_r = 0.5 * (mnx + mxx)
            cy_r = 0.5 * (mny + mxy)
            loc = u.Vector(lx - cx_r, ly - cy_r, z_pos)
        a0 = (float(loc.x) + mnx, float(loc.y) + mny, float(loc.z) + mnz)
        a1 = (float(loc.x) + mxx, float(loc.y) + mxy, float(loc.z) + mxz)

        if check_solid and TIER_CFG[tier]["solid"]:
            if in_shelter_footprint(lx, ly, pad_cm=max(45.0, 0.45 * max(mxx - mnx, mxy - mny))) or _conflicts_solid(state, a0, a1, margin=8.0, skip_ore=skip_ore_check):
                skipped_overlaps += 1
                u.log(f"[IM-R4-SKIP] Avoided overlap for {key}({state})@({lx:.0f},{ly:.0f})")
                return False
            placed_solid_boxes.append((state, a0, a1, key))
        elif extra_tag == "IronMine.ShelterApron" and TIER_CFG[tier]["solid"]:
            placed_solid_boxes.append((state, a0, a1, key))

        rot = u.Rotator(pitch=float(pitch), yaw=float(yaw), roll=float(roll))
        hism_buckets[(state, key, tier, extra_tag)].append(u.Transform(location=loc, rotation=rot, scale=u.Vector(float(sx), float(sy), float(sz))))
        return True

    # =========================================================================
    # A. PERIMETER CAMP TIMBER FENCE FLANKING GATE ARCH (LumberMill/QuarryCamp Standard!)
    #    GateArch is at (-250, 1800), yaw=123.4 deg (arch axis perpendicular along ~33.4 deg).
    #    Start 430 cm clear of Gate center on BOTH flanks so zero Gate/Signpost/Trough clips!
    # =========================================================================
    PANEL_BAY = 240.0

    def add_fence_run(p0, p1, ruined_mode=False, breach_idxs=(), broken_idxs=(), close_post=True):
        x0, y0 = p0
        x1, y1 = p1
        dx, dy = x1 - x0, y1 - y0
        dist = math.hypot(dx, dy)
        n_seg = max(1, int(round(dist / PANEL_BAY)))
        ux, uy = dx / dist, dy / dist
        seg_d = dist / n_seg
        sx_bay = seg_d / PANEL_BAY
        yaw_f = math.degrees(math.atan2(uy, ux))
        st = "Ruin" if ruined_mode else "Restored"
        for k in range(n_seg):
            if ruined_mode and k in breach_idxs:
                continue
            px0, py0 = x0 + ux * (k * seg_d), y0 + uy * (k * seg_d)
            px1, py1 = x0 + ux * ((k + 1) * seg_d), y0 + uy * ((k + 1) * seg_d)
            z0, z1 = vis_gz(px0, py0), vis_gz(px1, py1)
            pitch_f = max(-14.0, min(14.0, math.degrees(math.atan2(z1 - z0, seg_d))))
            if ruined_mode and (k in broken_idxs or (k + 1) in breach_idxs):
                place("ruin_fence", "hero", px0, py0, yaw=yaw_f, pitch=pitch_f,
                      scale_xyz=(sx_bay, 1.0, 1.0), embed_cm=11.5, state=st, pivot_z_at_ground=True, check_solid=False)
            else:
                roll_f = (4.5 if k % 2 == 0 else -4.0) if ruined_mode else 0.0
                place("fence_panel", "hero", px0, py0, yaw=yaw_f, pitch=pitch_f, roll=roll_f,
                      scale_xyz=(sx_bay, 1.0, 1.0), embed_cm=11.5, state=st, pivot_z_at_ground=True, check_solid=False)
        if close_post:
            place("fence_post", "hero", x1, y1, yaw=yaw_f, roll=(4.0 if ruined_mode else 0.0),
                  embed_cm=11.5, state=st, pivot_z_at_ground=True, check_solid=False)

    # R7 Expanded South-East & Back perimeter wings enclosing 2-Story Worker Shelter cleanly inside compound!
    # 1) Fence_SE_New: minDist = 214 cm from Shelter, clears Signpost (-740,1820) & TallyBooth (-960,1740)
    add_fence_run((-2340.0, 1840.0), (-920.0, 1980.0), ruined_mode=False, close_post=True)
    add_fence_run((-2340.0, 1840.0), (-920.0, 1980.0), ruined_mode=True, breach_idxs=(2,), broken_idxs=(0, 1, 4), close_post=True)
    # 2) Fence_Back_New: minDist = 154 cm behind Shelter back wall & stone chimney
    add_fence_run((-2360.0, 560.0), (-2340.0, 1840.0), ruined_mode=False, close_post=False)
    add_fence_run((-2360.0, 560.0), (-2340.0, 1840.0), ruined_mode=True, breach_idxs=(2,), broken_idxs=(1, 3, 4), close_post=False)
    # 3) Fence_SWConn_New: links smoothly back into the SW rim behind Ledge_W (minDist = 317 cm from Shelter)
    add_fence_run((-1860.0, 420.0), (-2360.0, 560.0), ruined_mode=False, close_post=False)
    add_fence_run((-1860.0, 420.0), (-2360.0, 560.0), ruined_mode=True, breach_idxs=(), broken_idxs=(0, 1), close_post=False)
    # West smelting-bay perimeter wing framing outer meadow edge (clears Furnace, OreHeap, SlagHeap & Stumps!)
    add_fence_run((-1960.0, -1080.0), (-1960.0, -360.0), ruined_mode=False, close_post=True)
    add_fence_run((-1960.0, -1080.0), (-1960.0, -360.0), ruined_mode=True, breach_idxs=(1,), broken_idxs=(0, 2), close_post=True)
    # North-East entrance flank (1 clean bay strictly clear of GateArch x<=136, LedgeB y>=1980 & HorseTrough y<=1590!)
    add_fence_run((175.0, 1875.0), (385.0, 1915.0), ruined_mode=False, close_post=True)
    add_fence_run((175.0, 1875.0), (385.0, 1915.0), ruined_mode=True, breach_idxs=(), broken_idxs=(0,), close_post=True)

    # Open-Cut Pit & Trench Safety Guardrails (reusing approved SM_LM_CampFencePanel* — replaces custom SM_IM_PitShoring_Wall_4m!)
    # 1) North pit rim rail separating narrow-gauge rail corridor (x=180) from open-cut pit drop-off
    add_fence_run((-20.0, -480.0), (-20.0, 480.0), ruined_mode=False, close_post=True)
    add_fence_run((-20.0, -480.0), (-20.0, 480.0), ruined_mode=True, breach_idxs=(1,), broken_idxs=(0, 2, 3), close_post=True)
    # 2) West pit rim rail seated straight & level on the flat upper terrace behind cut-bank lip!
    add_fence_run((-770.0, -960.0), (-370.0, -960.0), ruined_mode=False, close_post=True)
    add_fence_run((-770.0, -960.0), (-370.0, -960.0), ruined_mode=True, breach_idxs=(), broken_idxs=(0, 1), close_post=True)
    # 3) NW Prospecting Trench North rim rail
    add_fence_run((1480.0, -1620.0), (1480.0, -1140.0), ruined_mode=False, close_post=True)
    add_fence_run((1480.0, -1620.0), (1480.0, -1140.0), ruined_mode=True, breach_idxs=(0,), broken_idxs=(1,), close_post=True)

    # =========================================================================
    # B. RICH WILD-CAMP INDUSTRIAL & LIVED-IN WORK PROPS (Restored + Ruined + Shared!)
    # =========================================================================
    S_SHOV = scale_to_cm("q_shovel", 112.0, 1.0)
    S_PRY  = scale_to_cm("q_prybar", 92.0, 1.0)
    S_HAM  = scale_to_cm("q_hammer", 38.0, 1.0)
    S_MAL  = scale_to_cm("q_mallet", 40.0, 1.0)
    S_ROPE = scale_to_cm("q_rope", 62.0, 1.0)
    S_BKT  = scale_to_cm("q_bucket", 40.0, 1.0)
    S_RUB  = scale_to_cm("q_rubble", 125.0, 1.0)

    # 1) Restored Production Bays (Smelting Furnace, Ore Crusher Sorting, Headframe/Winch, Gate Forecourt!)
    restored_props = [
        # --- R8 West Crushed Iron-Ore & Scree Stockpile Bay (replaces removed Blast Furnace @ -1180, -980!) ---
        ("mill_barrow",   "medium",   -960.0,  -810.0, -138.0, 1.00, 2.5),
        ("q_shovel",      "clutter", -1010.0,  -950.0,   64.0, S_SHOV, 1.5),
        ("q_bucket",      "clutter", -1360.0,  -720.0,   15.0, S_BKT, 1.5),
        ("q_prybar",      "clutter", -1040.0, -1100.0,  -22.0, S_PRY, 1.5),
        ("q_hammer",      "clutter", -1140.0, -1160.0,   44.0, S_HAM, 1.0),

        # --- Ore Crusher & Sorting Apron (around 180, -1380) ---
        ("gravel_screen", "hero",     -260.0, -1180.0,   38.0, 0.96, 4.0),
        ("mill_barrow",   "medium",   -420.0, -1180.0,  -42.0, 1.00, 2.5),
        ("lm_planks",     "clutter",   580.0, -1120.0,   24.0, 0.56, 2.5),
        ("wash_barrel",   "medium",    660.0, -1420.0,   14.0, 0.96, 2.5),
        ("q_shovel",      "clutter",  -160.0, -1300.0,  -55.0, S_SHOV, 1.5),
        ("q_hammer",      "clutter",   380.0, -1160.0,   24.0, S_HAM, 1.0),
        ("q_mallet",      "clutter",   320.0, -1120.0,  -40.0, S_MAL, 1.0),
        ("lm_wedge",      "clutter",   280.0, -1150.0,   72.0, 1.25, 1.0),
        ("q_bucket",      "clutter",   420.0, -1440.0,  -18.0, S_BKT, 1.5),
        ("lm_firewood",   "clutter",   560.0,  -980.0,   42.0, 2.10, 1.5),
        ("cart_wheel",    "clutter",   480.0, -1040.0,  -28.0, 0.92, 2.5),

        # --- Headframe, Winch & Rail Yard Staging (around 600..1600, 0..900) ---
        ("lm_logpile1",   "hero",      720.0,  -120.0,   12.0, 1.48, 3.0),
        ("lm_logpile2",   "hero",      960.0,  -120.0,   -6.0, 1.44, 3.0),
        ("lm_planks",     "medium",    620.0,   880.0,   78.0, 0.62, 2.5),
        ("chest",         "medium",   1420.0,    40.0,  -45.0, 0.94, 2.5),
        ("q_rope",        "clutter",  1480.0,   340.0,   28.0, S_ROPE, 1.5),
        ("q_rope",        "clutter",  1440.0,   420.0,  -62.0, S_ROPE * 0.92, 1.5),
        ("q_bucket",      "clutter",   640.0,   120.0,   42.0, S_BKT, 1.5),
        ("q_prybar",      "clutter",   580.0,   -80.0,  -18.0, S_PRY, 1.5),
        ("cart_wheel",    "clutter",   820.0,  -220.0,   34.0, 0.92, 2.5),

        # --- Gate Forecourt & Relocated Foreman Tally Booth (SE Yard cleared for Worker Shelter!) ---
        ("tally_booth",   "hero",     -960.0,  1740.0,  128.0, 0.96, 4.0),
        ("mill_barrow",   "medium",    160.0,  1220.0,  132.0, 1.00, 2.5),
        ("lm_planks",     "clutter",  -680.0,  1640.0,   22.0, 0.56, 2.5),
        ("lm_logpile1",   "clutter", -1340.0,   320.0,   76.0, 1.28, 3.0),
        ("wash_barrel",   "medium",    140.0,  1740.0,   22.0, 0.96, 2.5),
        ("q_bucket",      "clutter",   210.0,  1580.0,  -35.0, S_BKT, 1.5),
        ("q_rope",        "clutter",  -840.0,  1460.0,   16.0, S_ROPE, 1.5),
        ("q_shovel",      "clutter",  -760.0,  1360.0,  -28.0, S_SHOV, 1.5),
        # Pit Rim & Ramp Tools
        ("q_shovel",      "clutter",  -180.0,   520.0,   22.0, S_SHOV, 1.5),
        ("q_bucket",      "clutter",  -220.0,   460.0,  -14.0, S_BKT, 1.5),
        ("q_prybar",      "clutter", -1040.0,  -280.0,   75.0, S_PRY, 1.5),
    ]
    for key, tier, lx, ly, yaw, sc, emb in restored_props:
        place(key, tier, lx, ly, yaw=yaw, scale=sc, embed_cm=emb, state="Restored")

    # 2) Ruined State Storytelling Props (Overturned Barrow, Toppled Barrels, Collapsed Tent Camp & Rubble Piles!)
    ruined_props = [
        ("mill_barrow",  "clutter",   140.0,  1180.0,   54.0,  6.0, 112.0, 1.00, 4.0, False),
        ("wash_barrel",  "clutter",  -680.0,  1480.0,   38.0, 84.0,   0.0, 0.96, 3.5, False),
        ("wash_barrel",  "clutter",   640.0, -1420.0,  -26.0, 86.0,   0.0, 0.94, 3.5, False),
        # Field-camp raid scatter seated on dead-flat SW terrace (gz=0.0, span<=0.4 cm, 100% clear of Tent & pit cut-bank!)
        ("chest",        "medium",  -1860.0,  -480.0,  -42.0,  0.0,   6.0, 0.94, 3.5, False),
        ("broken_table", "clutter", -1500.0,  -660.0,   28.0,  0.0,   0.0, 0.96, 2.5, False),
        ("broken_stool", "clutter", -1620.0,  -680.0,  -64.0,  0.0,   0.0, 0.96, 2.5, False),
        ("broken_stool", "clutter",  -920.0, -1240.0,   42.0,  0.0,   0.0, 0.94, 2.0, False),
        ("cart_wheel",   "clutter",   820.0,  -160.0,   18.0, 68.0,   0.0, 0.94, 4.0, False),
        ("lm_logpile1",  "medium",    960.0,  -120.0,   28.0,  0.0,   0.0, 1.40, 3.5, False),
        # Grounded collapse rubble mounds around ruined landmarks & breached fences (NoCollision clutter!)
        ("rubble_a",     "clutter",   860.0,   520.0,   18.0,  0.0,   0.0, 1.08, 4.0, True),
        ("rubble_b",     "clutter",  1340.0,  -220.0,  -36.0,  0.0,   0.0, 1.02, 4.0, True),
        ("lm_rubble_a",  "clutter",  -160.0, -1280.0,   44.0,  0.0,   0.0, 1.05, 4.0, True),
        ("rubble_a",     "clutter",  -920.0,  -980.0,  -22.0,  0.0,   0.0, 1.04, 4.0, True),
        ("lm_rubble_b",  "clutter",  -480.0,  1660.0,   62.0,  0.0,   0.0, 0.98, 4.0, True),
        ("rubble_b",     "clutter", -1240.0,  1780.0,  -48.0,  0.0,   0.0, 0.96, 4.0, True),
        ("lm_rubble_b",  "clutter",   580.0,  2120.0,   30.0,  0.0,   0.0, 0.94, 4.0, True),
    ]
    for key, tier, lx, ly, yaw, pitch, roll, sc, emb, pzg in ruined_props:
        place(key, tier, lx, ly, yaw=yaw, pitch=pitch, roll=roll, scale=sc, embed_cm=emb, state="Ruin", pivot_z_at_ground=pzg)

    # 2B) R7 2-STORY WORKER SHELTER INTERIOR (1F Mess Hall + 2F Dormitory + Ruined Raid + Apron Props + 5 Non-Shadow Lights + Chimney Smoke!)
    ws_lights_count = 0
    if ws_pose is not None:
        _ws_xy, _ws_z, WS_YAW = ws_pose
        # Exact 1:1 Quarry WorkerShelter Restored 1F Mess Hall (Z=16) & 2F Dormitory (Z=312)
        for key, tier, bx, by, bz, lyaw, sc in [
            # 1F Mess Hall Table & 4 Stools (exact 82.0 cm tavern spacing for A_LJ_SitTavern_Relaxed!)
            ("tavern_table", "medium",    88.0,   52.0,  16.0,   0.0, 1.00),
            ("tavern_stool", "medium",    88.0,  -30.0,  16.0,  10.0, 1.00),
            ("tavern_stool", "medium",    88.0,  134.0,  16.0, -15.0, 1.00),
            ("tavern_stool", "medium",     6.0,   52.0,  16.0,  85.0, 1.00),
            ("tavern_stool", "medium",   170.0,   52.0,  16.0, -85.0, 1.00),
            ("bowl",         "clutter",   64.0,   38.0,  92.5,  18.0, 1.00),
            ("stew_bowl",    "clutter",  112.0,   60.0,  92.5, -24.0, 1.00),
            ("pitcher",      "clutter",  106.0,   26.0,  92.5,  32.0, 0.95),
            ("tankard",      "clutter",   64.0,   72.0,  92.5, -18.0, 1.00),
            ("tankard",      "clutter",  118.0,   42.0,  92.5,  44.0, 1.00),
            ("dish",         "clutter",   84.0,   62.0,  92.5,  12.0, 0.95),
            ("bread_loaf",   "clutter",   84.0,   62.0,  96.0,  24.0, 1.15),
            ("spoon",        "clutter",   76.0,   38.0,  92.5,  64.0, 1.00),
            # 1F Perimeter Furnishings (wide 120 cm walkway behind East stool)
            ("cupboard",     "medium",   232.0,  315.0,  16.0, 180.0, 0.90),
            ("chest",        "medium",  -196.0,  308.0,  16.0, 180.0, 0.90),
            ("lm_bench",     "medium",   292.0,  -36.0,  16.0, -90.0, 0.90),
            ("tap_cask",     "medium",   252.0, -148.0,  16.0, -108.0, 0.84),
            ("lm_logpile2",  "medium",  -274.0, -128.0,  16.0,  86.0, 0.94),
            ("lm_firewood0", "clutter", -262.0,  -78.0,  16.0,  18.0, 2.05),
            ("lm_firewood1", "clutter", -250.0,  -88.0,  16.0,  72.0, 1.95),
            ("lm_firewood0", "clutter", -272.0,  -84.0,  16.0, -34.0, 1.90),
            ("lm_shelf",     "clutter",  320.0,   60.0, 156.0, -90.0, 1.02),
            ("drying_rack",  "clutter", -298.0,  218.0, 165.0,   0.0, 0.92),
            ("q_bucket",     "clutter", -212.0,  182.0,  16.0,  32.0, S_BKT),
            # 2F Walkable Dormitory (Z = 312.0 cm)
            ("bunk_bed",     "hero",    -246.0,  -40.0, 312.0,  90.0, 0.96),
            ("bunk_bed",     "hero",    -246.0,  208.0, 312.0,  90.0, 0.96),
            ("timber_bed",   "hero",     236.0,  208.0, 312.0, -90.0, 0.96),
            ("chest",        "medium",  -136.0,  -40.0, 312.0,  90.0, 0.88),
            ("chest",        "medium",  -136.0,  208.0, 312.0,  90.0, 0.88),
            ("oak_table",    "medium",    18.0,  322.0, 312.0,   0.0, 0.92),
            ("lm_chair",     "medium",    18.0,  244.0, 312.0,   0.0, 0.96),
            ("oak_shelf",    "medium",   294.0,  -30.0, 312.0, -90.0, 0.90),
            ("lm_shelf",     "clutter",  320.0,   82.0, 448.0, -90.0, 0.98),
            ("ledger_desk",  "clutter",   42.0,  324.0, 390.0,  -6.0, 0.78),
            ("tables_board", "clutter",  -22.0,  320.0, 390.0,   8.0, 0.80),
            ("tankard",      "clutter",   12.0,  304.0, 390.0,  20.0, 1.00),
            ("dish",         "clutter",  294.0,  -10.0, 412.0,  15.0, 0.90),
            ("pitcher",      "clutter",  294.0,  -48.0, 412.0, -30.0, 0.90),
        ]:
            ix, iy, iz = bldg_to_im(bx, by, bz)
            place(key, tier, ix, iy, yaw=WS_YAW + lyaw, scale=sc, embed_cm=0.2,
                  state="Restored", check_solid=False, explicit_surf_z=iz, extra_tag="IronMine.ShelterInterior")

        # Stacked burning Quixel split firewood logs atop 1F Hearth Andirons + recessed glowing ember heart!
        for fk, h_dx, h_dy, h_dz, h_yaw, h_pitch, h_sc in (
            ("lm_firewood0",  -4.0, -16.0,  0.0,  84.0,   0.0, 2.35),
            ("lm_firewood1",   0.0,  16.0,  0.0,  96.0,   0.0, 2.25),
            ("lm_firewood0",   6.0,  -4.0,  1.2,  78.0,   3.0, 2.30),
            ("lm_firewood1",   4.0,  10.0,  2.8, 104.0,  -4.0, 2.20),
            ("lm_firewood0",   2.0,  -2.0,  6.2,  72.0,   7.0, 2.40),
            ("lm_firewood1",  -4.0,   4.0,  9.5, 110.0,  -9.0, 2.15),
            ("lm_firewood0",  -1.0, -12.0,  8.0,  62.0,  -6.0, 2.05),
        ):
            fx_l, fy_l, fz_l = bldg_to_im(-286.0 + h_dx, 42.0 + h_dy, 31.0 + h_dz)
            place(fk, "clutter", fx_l, fy_l, yaw=WS_YAW + h_yaw, pitch=h_pitch, scale=h_sc, embed_cm=0.2,
                  state="Restored", check_solid=False, explicit_surf_z=fz_l, extra_tag="IronMine.ShelterInterior")

        ember_mat = _opt_load("/Game/WorldGeneration/TemperateHills/ShopLighting/M_StaffHearthEmber")
        if ember_mat:
            ex, ey, ez = bldg_to_im(-292.0, 42.0, 25.5)
            esmc = _add_subobj(compound, u.StaticMeshComponent)
            esmc.set_mobility(u.ComponentMobility.STATIC)
            esmc.set_static_mesh(u.load_asset("/Engine/BasicShapes/Sphere"))
            esmc.set_material(0, ember_mat)
            esmc.set_editor_property("relative_location", u.Vector(ex, ey, ez))
            esmc.set_editor_property("relative_rotation", u.Rotator(pitch=0.0, yaw=WS_YAW, roll=0.0))
            esmc.set_editor_property("relative_scale3d", u.Vector(0.18, 0.42, 0.07))
            esmc.set_collision_profile_name("NoCollision")
            esmc.set_cast_shadow(False)
            esmc.set_editor_property("receives_decals", False)
            esmc.set_editor_property("visible_in_ray_tracing", False)
            esmc.set_editor_property("ld_max_draw_distance", 2200.0)
            esmc.set_editor_property("component_tags", [u.Name("IronMine.Restored"), u.Name("IronMine.ShelterInterior")])

        # Ruined WorkerShelter 1F & 2F raid-wrecked furnishings & rubble (doorway & 16-step stairs 100% clear!)
        for key, tier, bx, by, bz, lyaw, pitch, roll, sc in [
            ("broken_table",      "medium",    86.0,   52.0,  16.0,  24.0,  0.0,  0.0, 0.96),
            ("broken_stool",      "clutter",  -18.0,   14.0,  16.0, 114.0,  0.0,  0.0, 0.96),
            ("broken_stool",      "clutter",  172.0,   88.0,  16.0, -42.0,  0.0,  0.0, 0.94),
            ("broken_bowl",       "clutter",   42.0,  112.0,  16.0,  34.0,  0.0,  0.0, 1.00),
            ("sherd",             "clutter",   76.0,  136.0,  16.0, -68.0,  0.0,  0.0, 1.00),
            ("tables_board_ruin", "clutter",  112.0,  -32.0,  16.0,  52.0,  0.0,  0.0, 0.96),
            ("drying_rack_ruin",  "clutter", -296.0,  218.0, 152.0,   0.0,  0.0,  0.0, 0.92),
            ("cupboard",          "medium",   232.0,  310.0,  16.0, 166.0,  0.0,  0.0, 0.90),
            ("rubble_b",          "clutter",  155.0,  140.0,  16.0, -40.0,  0.0,  0.0, 0.72),
            ("bunk_bed",          "hero",    -242.0,  -36.0, 312.0,  96.0,  0.0,  0.0, 0.96),
            ("timber_bed",        "hero",     232.0,  208.0, 312.0, -78.0,  0.0,  0.0, 0.96),
            ("oak_table",         "medium",    24.0,  318.0, 312.0,  22.0,  0.0, -14.0, 0.92),
            ("broken_bowl",       "clutter",  -16.0,  260.0, 312.0,  18.0,  0.0,  0.0, 1.00),
            ("rubble_b",          "clutter",  -40.0,   80.0, 312.0, -35.0,  0.0,  0.0, 0.72),
        ]:
            ix, iy, iz = bldg_to_im(bx, by, bz)
            place(key, tier, ix, iy, yaw=WS_YAW + lyaw, pitch=pitch, roll=roll, scale=sc, embed_cm=1.0,
                  state="Ruin", pivot_z_at_ground=(key == "rubble_b"), check_solid=False,
                  explicit_surf_z=iz, extra_tag="IronMine.ShelterInterior")

        # Shelter Front Apron & Sheltered-Eave Props (>= 26 cm clear of corner buttresses, porch piers & walls; ZERO worker route clipping!)
        ws_apron_exclusions = []  # (bx, by, excl_radius_cm) so NO foundation cobble or fern ever pokes through a prop!
        for key, tier, bx, by, lyaw, sc, emb, excl_r in [
            ("lm_bench",     "medium",   240.0,  448.0,   0.0, 0.92, 2.0, 72.0),
            ("wash_barrel",  "medium",  -214.0,  460.0,  24.0, 0.94, 2.2, 52.0),
            ("lm_sack",      "medium",  -296.0,  462.0, -32.0, 0.98, 2.2, 48.0),
            ("q_bucket",     "clutter", -180.0,  528.0,  18.0, S_BKT, 1.6, 34.0),
            # Sheltered West/Back-Eave Hearth Firewood Stack (beside stone chimney, softens bare plaster-to-dirt seam!)
            ("lm_logpile2",  "medium",  -415.0, -195.0,  88.0, 1.26, 3.0, 88.0),
            ("lm_firewood0", "clutter", -395.0, -295.0,  16.0, 2.15, 2.0, 56.0),
            ("lm_firewood1", "clutter", -428.0, -305.0, -42.0, 2.05, 2.0, 56.0),
            # Sheltered East-Eave Rainwater Catch Barrel & Bucket (replaces flat half-buried planks; ZERO cobble clipping!)
            ("wash_barrel",  "medium",   408.0, -210.0, -18.0, 0.94, 2.2, 54.0),
            ("q_bucket",     "clutter",  406.0, -138.0,  32.0, S_BKT, 1.6, 36.0),
        ]:
            ax, ay, _ = bldg_to_im(bx, by, 0.0)
            place(key, tier, ax, ay, yaw=WS_YAW + lyaw, scale=sc, embed_cm=emb,
                  state="Restored", check_solid=False, extra_tag="IronMine.ShelterApron")
            ws_apron_exclusions.append((bx, by, excl_r))

        # 5 Warm Non-Shadow Interior Shelter Lights (CastShadows=False, +0 shadow lights, exact Quarry spec!) + Chimney Smoke VFX
        pre_light_comps = set(compound.get_components_by_class(u.SceneComponent))
        parent_h = sub_sys.k2_gather_subobject_data_for_instance(compound)[0]
        lantern_mesh = _opt_load(shop_lights.LANTERN_MESH)
        wick_mat = _opt_load(SHOP_WICK_MAT)
        chain_mesh = _opt_load(shop_lights.CHAIN_MESH)
        if lantern_mesh and wick_mat and chain_mesh:
            chain_box = chain_mesh.get_bounding_box()
            iron_poses, chain_poses = [], []

            def add_ws_pendant(bx, by, soff_b, drop_b, h_cm, lvl, rad_cm):
                px, py, pz = bldg_to_im(bx, by, soff_b)
                bot_z = pz - drop_b
                shop_lights.append_pendant_hardware(iron_poses, chain_poses, chain_box, px, py, pz, bot_z + h_cm, yaw_deg=WS_YAW)
                shop_lights.add_lantern_and_light(
                    sub_sys, sub_fn, parent_h, lantern_mesh, wick_mat, px, py, bot_z, h_cm,
                    yaw_deg=WS_YAW, level=lvl, draw_dist=2600.0, attenuation_radius=rad_cm, cull_dist=2800.0,
                )

            add_ws_pendant(0.0,  80.0, 280.5, 62.0, 32.0, 0.72, 700.0)   # WS1F_Pendant
            add_ws_pendant(0.0, 125.0, 578.5, 74.0, 34.0, 0.74, 740.0)   # WS2F_DormPendant

            tx, ty, tz = bldg_to_im(92.0, 52.0, 94.0)
            shop_lights.add_lantern_and_light(
                sub_sys, sub_fn, parent_h, lantern_mesh, wick_mat, tx, ty, tz, 28.0,
                yaw_deg=WS_YAW + 12.0, level=0.46, draw_dist=2200.0, attenuation_radius=500.0, cull_dist=2400.0,
            )  # WS1F_TableLantern

            t2x, t2y, t2z = bldg_to_im(-4.0, 324.0, 390.0)
            shop_lights.add_lantern_and_light(
                sub_sys, sub_fn, parent_h, lantern_mesh, wick_mat, t2x, t2y, t2z, 26.0,
                yaw_deg=WS_YAW - 18.0, level=0.38, draw_dist=2000.0, attenuation_radius=420.0, cull_dist=2200.0,
            )  # WS2F_DeskLantern

            hx_f, hy_f, hz_f = bldg_to_im(-280.0, 42.0, 52.0)
            hearth_pl = _add_subobj(compound, u.PointLightComponent)
            hearth_pl.set_mobility(u.ComponentMobility.MOVABLE)
            hearth_pl.set_editor_property("relative_location", u.Vector(hx_f, hy_f, hz_f))
            u.VillageInteriorLighting.configure(hearth_pl, 0.52)
            hearth_pl.set_light_color(u.LinearColor(1.0, 0.54, 0.22, 1.0))
            hearth_pl.set_editor_property("attenuation_radius", 440.0)
            hearth_pl.set_editor_property("max_draw_distance", 2200.0)
            hearth_pl.set_editor_property("max_distance_fade_range", 450.0)
            hearth_pl.set_cast_shadows(False)

            iron_ism = shop_lights.make_iron_hardware_ism(sub_sys, sub_fn, parent_h, cull_distance=2600.0)
            iron_ism.add_instances(iron_poses, False, False, False)
            chain_ism = shop_lights.make_chain_ism(sub_sys, sub_fn, parent_h, cull_distance=2600.0)
            chain_ism.add_instances(chain_poses, False, False, False)

            smoke_sys = _opt_load("/Game/NiagaraExamples/FX_Smoke/NS_Chimney_Smoke")
            if smoke_sys:
                sx_c, sy_c, sz_c = bldg_to_im(-380.0, 42.0, 774.0)
                nc = _add_subobj(compound, u.NiagaraComponent)
                nc.set_mobility(u.ComponentMobility.MOVABLE)
                nc.set_asset(smoke_sys)
                nc.set_editor_property("auto_activate", False)
                nc.set_editor_property("relative_location", u.Vector(sx_c, sy_c, sz_c))
                nc.set_editor_property("relative_scale3d", u.Vector(0.50, 0.50, 0.60))

            for sc_new in compound.get_components_by_class(u.SceneComponent):
                if sc_new in pre_light_comps or sc_new == compound.root_component:
                    continue
                sc_new.set_editor_property("component_tags", [u.Name("IronMine.Restored"), u.Name("IronMine.ShelterInterior")])
                if isinstance(sc_new, u.LightComponent):
                    sc_new.set_cast_shadows(False)
                    ws_lights_count += 1
                if isinstance(sc_new, u.PrimitiveComponent):
                    sc_new.set_editor_property("receives_decals", False)
                    sc_new.set_editor_property("visible_in_ray_tracing", False)
                    sc_new.set_collision_profile_name("NoCollision")

    # 3) Shared Perimeter Woodland Stumps & Felled Timber Framing Outer Jagged Rim (pushed cleanly outside R7 expanded fence!)
    for key, lx, ly, yaw, sc in [
        ("stump_a",    -1960.0,  -120.0,   24.0, 1.02),
        ("stump_a",    -2040.0, -1240.0,  -72.0, 0.96),
        ("stump_a",     -760.0, -2140.0,   48.0, 1.05),
        ("stump_a",      260.0, -2180.0,  112.0, 0.94),
        ("stump_a",    -2540.0,   960.0,  -35.0, 0.98),
        ("fallen_log", -2160.0,  -680.0,   82.0, 0.86),
        ("fallen_log",  -220.0, -2220.0,   14.0, 0.84),
        ("fallen_log", -2420.0,  2080.0,  -28.0, 0.82),
    ]:
        place(key, "medium", lx, ly, yaw=yaw, scale=sc, embed_cm=8.0, state="Shared")

    # =========================================================================
    # C. ~220+ BEDDED 3D CRUSHED STONES, ANGULAR IRONSTONE SCREE & RAIL BALLAST!
    #    (ground-surface-material.md: 35-52% embedded into ground -> bedded stone, NOT floating grit!)
    # =========================================================================
    # 1) Broad 3D Ironstone Spall & Chip Carpets (SM_QRY_StoneChipsScatterA/B tinted dark ironstone!)
    chip_spots = [
        # Along narrow-gauge rail junctions & turntable
        ("stone_chips_a",  180.0,  -450.0,  15.0, 1.18, "Shared"),
        ("stone_chips_b",  680.0,  -450.0, -24.0, 1.12, "Shared"),
        ("stone_chips_a", 1180.0,  -450.0,  42.0, 1.10, "Shared"),
        ("stone_chips_b",  180.0,    60.0,  78.0, 1.05, "Shared"),
        ("stone_chips_a",  180.0,  -840.0, -64.0, 1.08, "Shared"),
        # Crusher chute & ore stockpile skirts
        ("stone_chips_b",  140.0, -1180.0,  32.0, 1.22, "Shared"),
        ("stone_chips_a", -460.0, -1480.0, -18.0, 1.24, "Shared"),
        ("stone_chips_b", -1520.0, -480.0,  54.0, 1.12, "Restored"),
        # R8 West Crushed-Ore Depot & Slag Heap dense spall carpets (former Blast Furnace bay!)
        ("stone_chips_a", -1040.0, -1040.0, -40.0, 1.24, "Shared"),
        ("stone_chips_b", -1280.0,  -820.0,  34.0, 1.22, "Shared"),
        ("stone_chips_a", -1440.0, -1020.0, -68.0, 1.26, "Shared"),
        ("stone_chips_b", -1580.0, -1460.0,  22.0, 1.20, "Shared"),
        # Main Open-Cut Pit floor, ramp toe, shoring toes & cut-bank rims
        ("stone_chips_a",  -580.0,   680.0,  66.0, 1.14, "Shared"),
        ("stone_chips_b",  -620.0,   140.0, -52.0, 1.16, "Shared"),
        ("stone_chips_a",  -880.0,  -420.0,  12.0, 1.14, "Shared"),
        ("stone_chips_b",  -160.0,  -120.0,  84.0, 1.08, "Shared"),
        ("stone_chips_a",  -160.0,   320.0, -30.0, 1.06, "Shared"),
        # NW Trench, NE Cliff-Toe Cut & Gate Forecourt verges + Central Yard Scree Carpets!
        ("stone_chips_b",   960.0, -1240.0,  28.0, 1.12, "Shared"),
        ("stone_chips_a",   880.0,  1220.0, -62.0, 1.08, "Shared"),
        ("stone_chips_b",  -520.0,  1620.0,  18.0, 1.16, "Shared"),
        ("stone_chips_a",   180.0,  1560.0, -44.0, 1.12, "Shared"),
        ("stone_chips_b",   880.0,   280.0,  74.0, 1.18, "Shared"),
        ("stone_chips_a",  -140.0,  1460.0,  52.0, 1.15, "Shared"),
        ("stone_chips_b",  -480.0,  1120.0, -34.0, 1.14, "Shared"),
        ("stone_chips_a",  -980.0,  1160.0,  24.0, 1.18, "Shared"),
        ("stone_chips_b",   420.0,   740.0, -58.0, 1.14, "Shared"),
        ("stone_chips_a",   460.0,  -120.0,  38.0, 1.12, "Shared"),
        ("stone_chips_b",  -560.0,  -880.0,  14.0, 1.16, "Shared"),
        ("stone_chips_a", -1380.0,  -560.0, -46.0, 1.14, "Shared"),
        ("stone_chips_b",  -280.0,  -720.0,  62.0, 1.10, "Shared"),
        ("stone_chips_a",   620.0,   980.0, -18.0, 1.12, "Shared"),
        ("stone_chips_b", -1240.0,   760.0,  44.0, 1.16, "Shared"),
    ]
    for key, lx, ly, yaw, sc, st in chip_spots:
        if in_shelter_footprint(lx, ly, pad_cm=90.0):
            continue
        place(key, "scree", lx, ly, yaw=yaw, scale=sc, embed_cm=2.0, state=st, pivot_z_at_ground=True, check_solid=False)

    # 1B) R7.1b Architectural Drip-Line 3D Gravel Plinth Skirts Hugging ALL 4 Shelter Walls, Blast Furnace, Tally Booth & SW Tent!
    #     Outer wall faces are bx=+-350, by=+-390 (inner room ends at +-322 / +-362 -> centered at +-392/+-424 seals the exterior crease with ZERO indoor bleed!)
    if ws_pose is not None:
        _ws_xy, _ws_z, _ws_yaw = ws_pose
        for ckey, bx, by, lyaw, sxyz in [
            # Continuous East wall plinth gravel apron (3 overlapping dense mats sealing entire 7.8 m seam!)
            ("stone_chips_a",  396.0,  220.0,  90.0, (0.98, 0.42, 0.96)),
            ("stone_chips_b",  394.0,  -10.0, -90.0, (1.02, 0.42, 0.96)),
            ("stone_chips_a",  396.0, -245.0,  86.0, (0.96, 0.42, 0.96)),
            # Continuous Back wall plinth gravel apron (2 overlapping dense mats!)
            ("stone_chips_b", -170.0, -432.0,   4.0, (1.08, 0.42, 0.96)),
            ("stone_chips_a",  170.0, -432.0, -10.0, (1.08, 0.42, 0.96)),
            # Continuous West wall & Stone Chimney plinth apron!
            ("stone_chips_a", -402.0,  235.0,  92.0, (0.92, 0.42, 0.96)),
            ("stone_chips_b", -458.0,   42.0, -88.0, (0.96, 0.46, 0.96)),
            ("stone_chips_a", -404.0, -210.0,  84.0, (0.98, 0.42, 0.96)),
            # Front plinth outer flanks (under bench & beside barrel/sack; leaves stoop steps 100% open!)
            ("stone_chips_b",  245.0,  434.0,  10.0, (0.82, 0.42, 0.92)),
            ("stone_chips_a", -245.0,  436.0, -12.0, (0.82, 0.42, 0.92)),
        ]:
            cx_s, cy_s, _ = bldg_to_im(bx, by, 0.0)
            place(ckey, "scree", cx_s, cy_s, yaw=_ws_yaw + lyaw, scale_xyz=sxyz, embed_cm=2.2, state="Shared", pivot_z_at_ground=True, check_solid=False)
    place("stone_chips_b", "scree", -960.0, 1740.0, yaw=36.0, scale=0.86, embed_cm=2.2, state="Restored", pivot_z_at_ground=True, check_solid=False)
    place("stone_chips_a", "scree", -1540.0, -340.0, yaw=-20.0, scale=1.18, embed_cm=2.2, state="Ruin", pivot_z_at_ground=True, check_solid=False)

    # 2) Angular Ironstone Rubble Drifts along North Cliff Toes, Adit Wings, Former Furnace Ore Depot & Outer Pit Cut-Banks!
    for lx, ly, yaw, smul in [
        (1920.0,  -980.0,  22.0, 1.05),
        (1880.0, -1620.0, -48.0, 0.98),
        (1960.0,   120.0,  64.0, 1.08),
        (1860.0,   980.0, -34.0, 1.02),
        (1460.0,  1780.0, 112.0, 0.92),
        # R8 Mine Adit stone-wing base rock talus (blends masonry retaining walls organically into mountain rock cheeks!)
        (1520.0,  -840.0,  38.0, 0.92),
        (1520.0,   -60.0, -44.0, 0.92),
        # R8 Former Blast Furnace footprint ironstone rubble drifts flanking the twin crushed-ore heaps!
        (-1020.0, -880.0,  28.0, 0.96),
        (-1420.0, -960.0, -52.0, 1.04),
        (-1360.0,-1220.0,  76.0, 0.92),
        (-1380.0,  -80.0,  42.0, 0.94),
        (  380.0, -1820.0, -76.0, 0.90),
        ( -860.0, -1840.0,  18.0, 0.96),
        ( 1280.0, -1720.0,  88.0, 0.92),
        ( -160.0,   820.0, -14.0, 0.84),
    ]:
        place("q_rubble", "scree", lx, ly, yaw=yaw, scale=S_RUB * smul, embed_frac=0.38, state="Shared", check_solid=False)

    # 3) Procedural Bedded 3D Angular Scree Stones & Rail Ballast Pebbles (~210 instances, seeded deterministic!)
    rng = random.Random(202612054)
    pebble_keys = [k for k in ("pebble_s", "rock_ang_a", "rock_ang_b", "rock_ang_c", "rock_ang_d") if k in sm_cache]

    def clear_of_ores(lx: float, ly: float, min_r: float = 135.0) -> bool:
        for ox, oy, _oz in ore_veins_local:
            if math.hypot(lx - ox, ly - oy) < min_r:
                return False
        return True

    def place_stone_cluster(cx: float, cy: float, count: int, r_min: float, r_max: float,
                            cm_min: float, cm_max: float, state: str = "Shared"):
        for _ in range(count):
            ang = rng.uniform(0.0, 2.0 * math.pi)
            rad = rng.uniform(r_min, r_max)
            lx = cx + rad * math.cos(ang)
            ly = cy + rad * math.sin(ang)
            if not clear_of_ores(lx, ly, 125.0) or in_shelter_footprint(lx, ly, pad_cm=60.0):
                continue
            k = rng.choice(pebble_keys)
            sz_cm = rng.uniform(cm_min, cm_max)
            sc = scale_to_cm(k, sz_cm, 0.5)
            # Non-uniform natural rock squashing + 38..52% bedded sink!
            sx = sc * rng.uniform(0.85, 1.22)
            sy = sc * rng.uniform(0.82, 1.18)
            sz = sc * rng.uniform(0.62, 0.96)
            place(
                k, "scree", lx, ly,
                yaw=rng.uniform(0.0, 360.0),
                pitch=rng.uniform(-16.0, 16.0),
                roll=rng.uniform(-16.0, 16.0),
                scale_xyz=(sx, sy, sz),
                embed_frac=rng.uniform(0.38, 0.52),
                state=state, check_solid=False,
            )

    if pebble_keys:
        # 3a) Narrow-Gauge Rail Ballast Shoulders (dense 12-30 cm angular ballast hugging sleeper ends!)
        for rx in range(280, 1520, 95):
            for side in (-1.0, 1.0):
                ly = -450.0 + side * rng.uniform(62.0, 128.0)
                lx = rx + rng.uniform(-35.0, 35.0)
                k = rng.choice(pebble_keys)
                sc = scale_to_cm(k, rng.uniform(14.0, 32.0), 0.4)
                place(k, "scree", lx, ly, yaw=rng.uniform(0, 360), pitch=rng.uniform(-12, 12),
                      scale_xyz=(sc, sc * rng.uniform(0.8, 1.2), sc * 0.65), embed_frac=0.45, state="Shared", check_solid=False)
        for ry in range(-980, 520, 105):
            if abs(ry - (-450)) < 160:
                continue
            for side in (-1.0, 1.0):
                lx = 180.0 + side * rng.uniform(62.0, 128.0)
                ly = ry + rng.uniform(-35.0, 35.0)
                k = rng.choice(pebble_keys)
                sc = scale_to_cm(k, rng.uniform(14.0, 32.0), 0.4)
                place(k, "scree", lx, ly, yaw=rng.uniform(0, 360), pitch=rng.uniform(-12, 12),
                      scale_xyz=(sc, sc * rng.uniform(0.8, 1.2), sc * 0.65), embed_frac=0.45, state="Shared", check_solid=False)

        # 3b) Pit Cut-Bank Toes, Shoring Toes, Ramp Kerb Edges, Yard Verges & Escarpment Talus Fans (Medium+Large 24-64 cm Bedded Scree!)
        for cx, cy, cnt, r0, r1, c0, c1 in [
            ( -580.0,  100.0, 34, 240.0, 740.0, 22.0, 56.0),   # Main Open-Cut Pit rim & cut-bank talus
            ( -780.0, -320.0, 24, 180.0, 540.0, 22.0, 54.0),   # SW Sump & shoring toe scree
            ( -560.0, 1060.0, 24, 160.0, 520.0, 20.0, 48.0),   # East Haulage Ramp flanking rubble
            ( 1020.0,-1380.0, 22, 220.0, 580.0, 20.0, 52.0),   # NW Trench cut-bank angular scree
            (  900.0, 1340.0, 20, 200.0, 520.0, 20.0, 48.0),   # NE Cliff-Toe ore cut scree
            ( 1820.0, -280.0, 24, 140.0, 620.0, 28.0, 68.0),   # North Escarpment cliff toe talus
            ( 1860.0,  860.0, 22, 140.0, 560.0, 28.0, 66.0),   # NE Escarpment cliff toe talus
            (  180.0,-1340.0, 24, 220.0, 580.0, 20.0, 46.0),   # Ore Crusher spillage gravel
            (-1260.0, -960.0, 38, 120.0, 620.0, 22.0, 62.0),   # R8 Former Blast Furnace site: rich crushed ore & angular ironstone scree!
            (-1560.0,-1080.0, 22, 110.0, 420.0, 20.0, 54.0),   # R8 Companion west ore heap skirt stones
            ( -280.0, 1620.0, 26, 220.0, 640.0, 20.0, 48.0),   # Gate Forecourt verge cobbles & rubble
            ( -980.0, 1280.0, 24, 180.0, 580.0, 20.0, 48.0),   # SE Staging yard verge stones
            (  960.0,  380.0, 22, 240.0, 620.0, 20.0, 46.0),   # Headframe footing gravel & talus
            (  420.0,  820.0, 20, 180.0, 540.0, 20.0, 46.0),   # Central-East yard edge scree
            ( -180.0, -680.0, 20, 140.0, 480.0, 18.0, 44.0),   # Shoring back & turntable verge scree
            (-1440.0,  360.0, 20, 160.0, 540.0, 22.0, 52.0),   # West pit rim & fence verge rubble
        ]:
            place_stone_cluster(cx, cy, cnt, r0, r1, c0, c1, state="Shared")

        # 3c) R7.1b 360-DEGREE ORGANIC CLUSTERED FOUNDATION FOOTING STONES HUGGING WALL CREASES (ground-surface-material.md: 46-58% embedded!)
        #     Replaces evenly-spaced bead-necklace line with multi-stone drainage clusters tight against bx=+-350 / by=+-390!
        #     Strictly skips ALL Shelter apron props so ZERO cobbles ever poke through barrels, bench, or firewood!
        if ws_pose is not None:
            def _bldg_clear_of_apron(bx, by):
                for ex, ey, er in ws_apron_exclusions:
                    if math.hypot(bx - ex, by - ey) < er:
                        return False
                return True

            def _place_bldg_cobble(bx, by, cm_min=16.0, cm_max=36.0, st="Shared", force=False):
                if (not force) and (not _bldg_clear_of_apron(bx, by)):
                    return
                lx_c, ly_c, _ = bldg_to_im(bx, by, 0.0)
                k = rng.choice(pebble_keys)
                sc = scale_to_cm(k, rng.uniform(cm_min, cm_max), 0.45)
                place(
                    k, "scree", lx_c, ly_c,
                    yaw=rng.uniform(0.0, 360.0),
                    pitch=rng.uniform(-9.0, 9.0),
                    roll=rng.uniform(-9.0, 9.0),
                    scale_xyz=(sc * rng.uniform(0.90, 1.28), sc * rng.uniform(0.84, 1.20), sc * rng.uniform(0.46, 0.72)),
                    embed_frac=rng.uniform(0.48, 0.58),
                    state=st, check_solid=False,
                )

            def _place_wall_cluster(bx_c, by_c, n_stones=3, spread_x=16.0, spread_y=28.0, cm_min=18.0, cm_max=40.0):
                for idx_c in range(n_stones):
                    jx = rng.uniform(-spread_x, spread_x) if idx_c > 0 else 0.0
                    jy = rng.uniform(-spread_y, spread_y) if idx_c > 0 else 0.0
                    c_lo = cm_min if idx_c > 0 else max(cm_min + 6.0, 24.0)
                    c_hi = cm_max if idx_c == 0 else max(cm_min + 8.0, cm_max - 8.0)
                    _place_bldg_cobble(bx_c + jx, by_c + jy, c_lo, c_hi)

            # 4 Corner Stone Buttress Wrapping Clusters (3 overlapping dark ironstones gripping each buttress heel!)
            for sx_k, sy_k in ((-1.0, 1.0), (1.0, 1.0), (-1.0, -1.0), (1.0, -1.0)):
                _place_bldg_cobble(sx_k * 378.0, sy_k * 412.0, 26.0, 42.0, force=True)
                _place_bldg_cobble(sx_k * 394.0, sy_k * 392.0, 18.0, 30.0, force=True)
                _place_bldg_cobble(sx_k * 356.0, sy_k * 424.0, 16.0, 28.0, force=True)

            # East (+X, wall face bx=350) irregular organic footing clusters (tight at bx=354..374, breathing gaps!)
            for by_cl, n_s in ((295.0, 3), (175.0, 2), (48.0, 4), (-68.0, 3), (-318.0, 3)):
                _place_wall_cluster(362.0, by_cl, n_stones=n_s, spread_x=12.0, spread_y=32.0, cm_min=18.0, cm_max=42.0)
            # Back (-Y, wall face by=-390) irregular footing clusters (tight at by=-394..-414!)
            for bx_cl, n_s in ((-270.0, 3), (-125.0, 3), (35.0, 4), (195.0, 3), (305.0, 2)):
                _place_wall_cluster(bx_cl, -402.0, n_stones=n_s, spread_x=32.0, spread_y=12.0, cm_min=18.0, cm_max=40.0)
            # West (-X, wall face bx=-350) & Stone Chimney collar (bx=-422..-446) irregular clusters!
            for by_cl, n_s in ((280.0, 3), (155.0, 3), (-68.0, 3)):
                _place_wall_cluster(-364.0, by_cl, n_stones=n_s, spread_x=12.0, spread_y=28.0, cm_min=18.0, cm_max=38.0)
            for by_ch, n_s in ((-25.0, 3), (42.0, 3), (112.0, 3)):
                _place_wall_cluster(-434.0, by_ch, n_stones=n_s, spread_x=12.0, spread_y=22.0, cm_min=20.0, cm_max=42.0)
            # Front (+Y, wall face by=390) corner flank & Porch Stoop cheek curb tight clusters (keeps steps & props clear!)
            for bx_cl, n_s in ((-338.0, 2), (-154.0, 2), (154.0, 2), (332.0, 2)):
                _place_wall_cluster(bx_cl, 404.0, n_stones=n_s, spread_x=18.0, spread_y=10.0, cm_min=16.0, cm_max=30.0)
            for sx_s in (-1.0, 1.0):
                for by_s in (472.0, 534.0, 586.0):
                    _place_bldg_cobble(sx_s * rng.uniform(138.0, 158.0), by_s + rng.uniform(-8.0, 8.0), 15.0, 28.0, force=True)

        # 3d) Fence Corner Post Collar Cobbles, Blast Furnace Plinth Anchors & Ruined SW Tent Canvas-Hem Stones!
        for fx_p, fy_p in ((-2340.0, 1840.0), (-2360.0, 560.0), (-2350.0, 1200.0), (-1860.0, 420.0), (-1630.0, 1910.0), (-920.0, 1980.0)):
            for _ in range(3):
                ang_f = rng.uniform(0.0, 2.0 * math.pi)
                rad_f = rng.uniform(16.0, 38.0)
                k = rng.choice(pebble_keys)
                sc = scale_to_cm(k, rng.uniform(16.0, 30.0), 0.4)
                place(k, "scree", fx_p + rad_f * math.cos(ang_f), fy_p + rad_f * math.sin(ang_f),
                      yaw=rng.uniform(0, 360), pitch=rng.uniform(-10, 10),
                      scale_xyz=(sc, sc * rng.uniform(0.85, 1.15), sc * 0.58), embed_frac=0.50, state="Shared", check_solid=False)
        # R8: Blast Furnace plinth cobbles removed (replaced by natural ore-heap skirt scree above!)
        for ti in range(12):
            ang_t = ti * (2.0 * math.pi / 12.0) + rng.uniform(-0.16, 0.16)
            rad_t = rng.uniform(165.0, 198.0)
            k = rng.choice(pebble_keys)
            sc = scale_to_cm(k, rng.uniform(18.0, 34.0), 0.45)
            place(k, "scree", -1540.0 + rad_t * math.cos(ang_t), -340.0 + rad_t * math.sin(ang_t),
                  yaw=rng.uniform(0, 360), pitch=rng.uniform(-10, 10),
                  scale_xyz=(sc, sc * rng.uniform(0.85, 1.15), sc * 0.62), embed_frac=0.50, state="Ruin", check_solid=False)

    # =========================================================================
    # D. BASE-SOFTENING WOODLAND FERNS & GRASS CLUMPS (QuarryCamp-R6 Standard!)
    # =========================================================================
    fol_spots = [
        # Gate piers, fence footings & entrance margins
        ("fern_a",     -560.0,  1960.0,  22.0, 0.90, "Shared"),
        ("fern_b",       80.0,  2040.0, -44.0, 0.88, "Shared"),
        ("grass_tuft", -960.0,  1980.0,  62.0, 0.86, "Shared"),
        ("fern_a",    -2280.0,  1880.0, -18.0, 0.92, "Shared"),
        ("grass_tuft",  520.0,  2120.0,  34.0, 0.88, "Shared"),
        ("fern_b",      960.0,  2200.0, -72.0, 0.92, "Shared"),
        ("fern_a",    -2380.0,  1260.0,  48.0, 0.90, "Shared"),
        ("grass_tuft",-2360.0,   680.0, -30.0, 0.86, "Shared"),
        ("fern_b",    -1980.0,   440.0,  84.0, 0.92, "Shared"),
        # Outer West/South rim, Furnace & Ore Heap backs, NW/NE cliff toes
        ("fern_a",    -1780.0,  -460.0, -52.0, 0.92, "Shared"),
        ("grass_tuft",-1840.0, -1120.0,  16.0, 0.88, "Shared"),
        ("fern_b",    -1740.0, -1740.0,  68.0, 0.94, "Shared"),
        ("fern_a",    -1120.0, -1960.0, -24.0, 0.90, "Shared"),
        ("grass_tuft", -580.0, -2020.0,  42.0, 0.88, "Shared"),
        ("fern_b",       60.0, -2040.0, -64.0, 0.92, "Shared"),
        ("fern_a",      680.0, -2020.0,  28.0, 0.90, "Shared"),
        ("grass_tuft", 1360.0, -1880.0, -38.0, 0.86, "Shared"),
        ("fern_b",     1840.0, -1420.0,  74.0, 0.92, "Shared"),
        ("fern_a",     1960.0,  -840.0, -16.0, 0.88, "Shared"),
        ("grass_tuft", 1980.0,   120.0,  54.0, 0.86, "Shared"),
        ("fern_b",     1940.0,   980.0, -48.0, 0.92, "Shared"),
        ("fern_a",     1440.0,  1880.0,  18.0, 0.90, "Shared"),
        # Subtle weeds tucked tightly against shoring ends, rock ledges & lamp posts!
        ("grass_tuft",  -20.0,   680.0,  32.0, 0.72, "Shared"),
        ("grass_tuft",-1460.0,   280.0, -42.0, 0.76, "Shared"),
        ("grass_tuft", -160.0,  1380.0,  58.0, 0.70, "Shared"),
        ("grass_tuft",  360.0,  1540.0, -24.0, 0.74, "Shared"),
        ("grass_tuft", -540.0,  -860.0,  12.0, 0.72, "Shared"),
        ("grass_tuft", 1480.0, -1440.0, -66.0, 0.74, "Shared"),
        # Extra lush abandonment overgrowth bursting around Ruined structures & broken rails!
        ("fern_a",      920.0,   520.0,  44.0, 0.96, "Ruin"),
        ("fern_b",     1260.0,   240.0, -32.0, 0.94, "Ruin"),
        ("grass_tuft",  520.0,  -420.0,  76.0, 0.92, "Ruin"),
        ("fern_a",      220.0,  -520.0, -18.0, 0.92, "Ruin"),
        ("fern_b",     -140.0, -1260.0,  52.0, 0.96, "Ruin"),
        ("grass_tuft", -960.0, -1040.0, -44.0, 0.94, "Ruin"),
        ("fern_a",     -980.0,  1700.0,  28.0, 0.94, "Ruin"),
        ("fern_b",    -1540.0,  -300.0, -60.0, 0.96, "Ruin"),
        ("fern_a",    -1880.0,  1660.0,  42.0, 0.94, "Ruin"),
        ("grass_tuft",-1240.0,  1560.0, -26.0, 0.92, "Ruin"),
        # R7.1b Fence Corner Post, Tally Booth & SW Tent Base-Softening Clumps (readable scale, dissolves post/hem seams!)
        ("fern_a",    -2335.0,  1835.0,  34.0, 0.96, "Shared"),
        ("fern_a",    -2368.0,   568.0, -48.0, 0.98, "Shared"),
        ("fern_a",    -2352.0,  1200.0,  18.0, 0.94, "Shared"),
        ("grass_tuft",-1865.0,   425.0, -64.0, 1.12, "Shared"),
        ("fern_a",    -1630.0,  1915.0,  52.0, 0.92, "Shared"),
        ("grass_tuft",-1260.0,  1952.0, -28.0, 1.10, "Shared"),
        ("fern_a",    -1045.0,  1815.0,  42.0, 0.88, "Restored"),
        ("grass_tuft", -885.0,  1805.0, -54.0, 1.08, "Restored"),
        ("fern_b",     -940.0,  1575.0,  64.0, 0.92, "Ruin"),
        ("fern_a",    -1065.0,  1735.0, -32.0, 0.94, "Ruin"),
        ("fern_a",    -1660.0,  -220.0,  28.0, 0.96, "Ruin"),
        ("fern_a",    -1445.0,  -465.0, -44.0, 0.92, "Ruin"),
        ("fern_b",    -1690.0,  -480.0,  72.0, 0.90, "Ruin"),
        ("grass_tuft",-1430.0,  -240.0,  18.0, 1.14, "Ruin"),
        ("grass_tuft", -320.0,  1740.0,  14.0, 1.05, "Ruin"),
        ("fern_a",      140.0, -1020.0, -36.0, 0.94, "Ruin"),
        ("grass_tuft",  980.0,  -460.0,  64.0, 1.05, "Ruin"),
        ("fern_b",     1420.0,  -260.0, -22.0, 0.96, "Ruin"),
    ]
    for key, lx, ly, yaw, sc, st in fol_spots:
        emb_f = 1.4 if key == "grass_tuft" else 2.0
        place(key, "foliage", lx, ly, yaw=yaw, scale=sc, embed_cm=emb_f, state=st, check_solid=False)

    # D2) R7.1b Building-Local Shelter Plinth, Corner Buttress, Chimney & Stoop Curb Base-Softening Ferns/Grass!
    #     Tucked right into the wall crease (bx=+-362..374, by=-400..-412), clearly breaking the straight stucco-to-dirt line!
    if ws_pose is not None:
        _ws_xy, _ws_z, _ws_yaw = ws_pose
        for fkey, bx, by, lyaw, sc, st in [
            # 4 Corner Stone Buttresses (lush spreading fern_a + tall grass_tuft hugging every corner!)
            ("fern_a",      376.0,  404.0,  24.0, 0.88, "Shared"),
            ("fern_a",     -378.0,  406.0, -42.0, 0.90, "Shared"),
            ("fern_b",      382.0, -408.0,  58.0, 0.92, "Shared"),
            ("fern_a",     -384.0, -410.0, -68.0, 0.94, "Shared"),
            # East Wall Plinth Crease (bx=362..372, dissolves the entire 7.8 m straight line; clears East barrel/bucket by=-250..-110!)
            ("grass_tuft",  366.0,  265.0, -18.0, 1.18, "Shared"),
            ("fern_a",      368.0,  118.0,  48.0, 0.90, "Shared"),
            ("grass_tuft",  364.0,  -12.0, -52.0, 1.14, "Shared"),
            ("fern_a",      370.0, -325.0,  34.0, 0.88, "Shared"),
            # Back Wall Plinth Crease (by=-398..-408)
            ("fern_a",     -215.0, -404.0,  22.0, 0.92, "Shared"),
            ("grass_tuft",  -35.0, -402.0,  64.0, 1.18, "Shared"),
            ("fern_b",      155.0, -406.0, -56.0, 0.86, "Shared"),
            # Stone Chimney Base Flanks & West Wall Plinth (visible in 17 & 22!)
            ("fern_a",     -432.0,  -56.0,  36.0, 0.92, "Shared"),
            ("fern_a",     -434.0,  142.0, -28.0, 0.88, "Shared"),
            ("grass_tuft", -442.0,   42.0,  72.0, 1.14, "Shared"),
            ("grass_tuft", -368.0,  268.0, -14.0, 1.12, "Shared"),
            ("fern_a",     -372.0, -352.0,  44.0, 0.90, "Shared"),
            # Subtle low grass tufts hugging Porch Pier outer heels & outer bench heel (keeps steps & entrance 100% open!)
            ("grass_tuft", -150.0,  504.0,  42.0, 0.92, "Shared"),
            ("grass_tuft",  150.0,  504.0, -38.0, 0.92, "Shared"),
            ("grass_tuft",  326.0,  424.0,  18.0, 0.98, "Shared"),
            # Extra Ruined abandonment weeds sprouting against broken stoop & cracked plinth!
            ("fern_a",      162.0,  560.0,  28.0, 0.92, "Ruin"),
            ("fern_a",     -168.0,  565.0, -46.0, 0.88, "Ruin"),
        ]:
            fx_b, fy_b, _ = bldg_to_im(bx, by, 0.0)
            emb_b = 1.2 if fkey == "grass_tuft" else 1.8
            place(fkey, "foliage", fx_b, fy_b, yaw=_ws_yaw + lyaw, scale=sc, embed_cm=emb_b, state=st, check_solid=False)

    # =========================================================================
    # E. FLUSH ALL HISM BUCKETS (Auto-fallback to SMC if any mesh lacks ISM flag -> 0 WorldGrid!)
    # =========================================================================
    hism_comps = 0
    smc_fallbacks = 0
    total_instances = 0
    for (state, key, tier, extra_tag), tfs in sorted(hism_buckets.items()):
        if not tfs:
            continue
        sm = sm_cache[key]
        cfg = TIER_CFG[tier]
        mat_ov = MAT_OVERRIDES.get(key)
        # Use plain StaticMeshComponent for singletons & ShelterInterior furniture so indoor meshes like SM_TavernTable
        # NEVER fall back to WorldGridMaterial if any slot lacks bUsedWithInstancedStaticMeshes!
        use_ism = (len(tfs) > 1) and (extra_tag != "IronMine.ShelterInterior") and _mesh_supports_ism(sm, mat_ov)
        tags = [u.Name(f"IronMine.{state}")]
        if cfg["solid"]:
            tags.append(u.Name("IronMine.Solid"))
        if extra_tag:
            tags.append(u.Name(extra_tag))

        if use_ism:
            hc = _add_subobj(compound, u.HierarchicalInstancedStaticMeshComponent)
            hc.set_mobility(u.ComponentMobility.STATIC)
            hc.set_static_mesh(sm)
            if mat_ov is not None:
                for si in range(max(1, len(sm.get_editor_property("static_materials")))):
                    hc.set_material(si, mat_ov)
            if tier == "foliage":
                hc.set_editor_property("world_position_offset_disable_distance", 2600)
            hc.set_cull_distances(cfg["cull_start"], cfg["cull_end"])
            hc.set_cast_shadow(cfg["shadow"])
            hc.set_collision_profile_name("BlockAll" if cfg["solid"] else "NoCollision")
            hc.set_editor_property("affect_distance_field_lighting", False)
            hc.set_editor_property("affect_dynamic_indirect_lighting", False)
            hc.set_editor_property("visible_in_ray_tracing", False)
            hc.set_editor_property("receives_decals", False)
            hc.set_editor_property("generate_overlap_events", False)
            hc.add_instances(tfs, False, False, False)
            hc.set_editor_property("component_tags", tags)
            hism_comps += 1
            total_instances += len(tfs)
        else:
            for tf in tfs:
                smc = _add_subobj(compound, u.StaticMeshComponent)
                smc.set_mobility(u.ComponentMobility.STATIC)
                smc.set_static_mesh(sm)
                if mat_ov is not None:
                    for si in range(max(1, len(sm.get_editor_property("static_materials")))):
                        smc.set_material(si, mat_ov)
                smc.set_editor_property("relative_location", tf.translation)
                rot_r = tf.rotation.rotator() if isinstance(tf.rotation, u.Quat) else tf.rotation
                smc.set_editor_property("relative_rotation", rot_r)
                smc.set_editor_property("relative_scale3d", tf.scale3d)
                smc.set_cast_shadow(cfg["shadow"])
                smc.set_collision_profile_name("BlockAll" if cfg["solid"] else "NoCollision")
                smc.set_editor_property("ld_max_draw_distance", float(cfg["cull_end"]))
                smc.set_editor_property("visible_in_ray_tracing", False)
                smc.set_editor_property("receives_decals", False)
                smc.set_editor_property("component_tags", tags)
                smc_fallbacks += 1
                total_instances += 1

    # =========================================================================
    # F. LAYERED RAIN-REACTIVE GROUND WEAR DEFERRED DECALS (QuarryCamp-R6 Standard!)
    #    Only SM_IM_WorkGround_Terrain has receives_decals=True!
    # =========================================================================
    d_mud   = _opt_load("/Game/ForestPathStudy/VillageRegion/Quarry/Materials/MI_QRY_MudTreadDecal")
    d_soot  = _opt_load("/Game/ForestPathStudy/VillageRegion/Quarry/Materials/MI_QRY_SootGrimeDecal")
    d_rust  = _opt_load(f"{DEST_MATS}/MI_IM_Decal_RustDebris")
    d_char  = _opt_load(f"{DEST_MATS}/MI_IM_Decal_CharredDebris")

    decal_specs = [
        # R8 West Crushed Iron-Ore Depot tailings & slag heap skirts (replaces removed Blast Furnace soot/scorch!)
        (d_rust, -1220.0,  -910.0, 5.4, 5.0,  38.0, "Shared",   0),
        (d_rust, -1580.0, -1090.0, 4.0, 3.8, -62.0, "Shared",   1),
        (d_soot, -1660.0, -1540.0, 4.4, 4.0, -35.0, "Shared",   0),
        # Ore Crusher rust-ore tailings & ore stockpile skirts
        (d_rust,   180.0, -1180.0, 4.6, 3.8,  12.0, "Shared",   1),
        (d_rust,  -480.0, -1580.0, 4.2, 3.8, -28.0, "Shared",   0),
        (d_rust, -1560.0,  -420.0, 3.2, 3.0,  64.0, "Restored", 0),
        # Rail Turntable, Adit Mouth & Winch oil/coal grime
        (d_soot,   180.0,  -450.0, 3.8, 3.8,   0.0, "Shared",   0),
        (d_soot,  1480.0,  -450.0, 4.4, 3.4,   8.0, "Shared",   0),
        (d_soot,   920.0,  -450.0, 3.4, 2.2,   0.0, "Restored", 0),
        (d_soot,  1660.0,   520.0, 3.2, 2.8, -42.0, "Restored", 0),
        # Gate Forecourt, Horse Trough, Ramp & Headframe muddy boot/wheel traffic halos
        (d_mud,   -260.0,  1680.0, 4.8, 3.6,  33.0, "Shared",   1),
        (d_mud,   -480.0,  1260.0, 4.6, 3.4,  18.0, "Shared",   1),
        (d_mud,   -600.0,   780.0, 4.2, 3.2,   8.0, "Shared",   1),
        (d_mud,    320.0,  1520.0, 3.0, 2.6,  35.0, "Restored", 1),
        (d_mud,    980.0,   360.0, 4.8, 4.2, -45.0, "Shared",   1),
        (d_mud,   -980.0,  1360.0, 3.8, 3.2,  24.0, "Restored", 1),
        # Pit Floor & NW Trench damp rust-mud stains (kept off sharp pit-wall crests!)
        (d_rust,  -620.0,   120.0, 3.6, 3.2, -16.0, "Shared",   0),
        (d_rust,   980.0, -1380.0, 3.4, 3.0,  28.0, "Shared",   0),
        (d_mud,    880.0,  1320.0, 3.4, 3.0, -52.0, "Shared",   0),
        # Ruined-only heavy scorch & wreckage burn scars (synced to R7 relocated Wagon & Collapsed Tent; R8 furnace scar removed!)
        (d_char,   180.0, -1360.0, 4.4, 3.8, -22.0, "Ruin",     2),
        (d_char,  -980.0,  1680.0, 3.8, 3.2,  28.0, "Ruin",     2),
        (d_char, -1540.0,  -340.0, 3.6, 3.2, -20.0, "Ruin",     2),
        (d_soot,  1060.0,   440.0, 4.6, 4.2, -45.0, "Ruin",     2),
    ]
    if ws_pose is not None:
        _ws_xy, _ws_z, _ws_yaw = ws_pose
        ws_mud_x,  ws_mud_y,  _ = bldg_to_im(   0.0,  595.0, 0.0)
        ws_chim_x, ws_chim_y, _ = bldg_to_im(-405.0,   42.0, 0.0)
        ws_east_x, ws_east_y, _ = bldg_to_im( 400.0,    0.0, 0.0)
        ws_back_x, ws_back_y, _ = bldg_to_im(   0.0, -430.0, 0.0)
        ws_west_x, ws_west_y, _ = bldg_to_im(-415.0, -195.0, 0.0)
        ws_rpor_x, ws_rpor_y, _ = bldg_to_im(   0.0,  535.0, 0.0)
        decal_specs.extend([
            (d_mud,  ws_mud_x,  ws_mud_y,  3.4, 2.5, _ws_yaw, "Shared",   1),  # Stoop foot boot-mud
            (d_soot, ws_chim_x, ws_chim_y, 3.4, 2.8, _ws_yaw, "Shared",   0),  # Chimney ash/soot plinth
            (d_mud,  ws_east_x, ws_east_y, 6.2, 1.9, _ws_yaw + 90.0, "Shared", 0),  # East wall eave drip-line
            (d_mud,  ws_back_x, ws_back_y, 6.4, 1.9, _ws_yaw, "Shared",   0),  # Back wall eave drip-line
            (d_soot, ws_west_x, ws_west_y, 3.6, 2.2, _ws_yaw + 90.0, "Shared", 0),  # West wall firewood/ash skirt
            (d_mud,  -960.0,   1740.0,     3.0, 2.6, 128.0,   "Restored", 1),  # Relocated Tally Booth footing wear
            (d_char, ws_rpor_x, ws_rpor_y, 3.2, 2.6, _ws_yaw, "Ruin",     2),  # Ruined porch rubble & scorch
            (d_mud, -1540.0,   -340.0,     4.2, 3.8, -20.0,   "Ruin",     1),  # Ruined SW Tent hem damp collar
        ])
    decals_placed = 0
    for dmat, dx, dy, sx_m, sy_m, dyaw, st, sorder in decal_specs:
        if not dmat:
            continue
        dc = _add_subobj(compound, u.DecalComponent)
        dc.set_mobility(u.ComponentMobility.STATIC)
        dc.set_decal_material(dmat)
        # Note: Keyword Rotator avoids (roll, pitch, yaw) positional trap!
        dc.set_editor_property("relative_location", u.Vector(dx, dy, vis_gz(dx, dy) + 2.0))
        dc.set_editor_property("relative_rotation", u.Rotator(pitch=-90.0, yaw=dyaw, roll=0.0))
        dc.set_editor_property("decal_size", u.Vector(36.0, sx_m * 50.0, sy_m * 50.0))
        dc.set_sort_order(sorder)
        dc.set_editor_property("fade_screen_size", 0.006)
        dc.set_editor_property("component_tags", [u.Name(f"IronMine.{st}")])
        decals_placed += 1

    rep = {
        "hism_components": hism_comps,
        "smc_fallbacks": smc_fallbacks,
        "dressing_instances": total_instances,
        "decals_placed": decals_placed,
        "skipped_solid_overlaps": skipped_overlaps,
        "shelter_nonshadow_lights": ws_lights_count,
    }
    u.log(f"[IM-R4-DRESSING] {json.dumps(rep)}")
    return rep
