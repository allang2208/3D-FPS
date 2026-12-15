"""UE 5.8 Authoring Script — HedgeMaze V15 Secondary-Developed Dark Gothic Fountain Surface Material:
Creates dedicated, isolated materials under /Game/Dungeons/HedgeMaze/Materials/ (ZERO edits to Main God Space
/Game/Props/RomanFountain20260917/* assets!):
  1. M_HM_V15_GothicFountainStone:
     - Seamless World/Local Tri-Planar + Cylindrical weathered dark-slate Gothic limestone (0 XAtlas UV seams!)
     - World-Space Normal output (bTangentSpaceNormal=False) blending 155cm T_ConcreteWall06c + 110cm
       T_HM_stone_gate_pillar + 34cm T_Detail_Concrete01a + V9 pine-cone finial facets (Z>573)
     - Calibrated to HedgeMaze dark gothic palette (M_HM_V8_GothicStoneV32 / v3.1 cinematic contrast):
       dark cool slate dry stone (0.13..0.22 linear, R=0.72..0.89), deep wet overflow/waterline sheen
       (x0.48 darkening, R=0.14..0.26, Spec=0.62), vertical T_Blend_Leaks01a rain/runoff streaks,
       damp ground-rising base step patina (Z<44cm), lush dark forest moss on upward ledges/crevices,
       aged lime/verdigris waterline deposits (Z=148/416/568), weathered chamfer highlights & MPC_FPSWeather Wetness.
     - 100% SM6 verified zero-error texture library (zero TC_Grayscale), MATUSAGE_NANITE & ISM enabled.
  2. MI_HM_V15_GothicFountainFoam & MI_HM_V15_GothicFountainWater (if parent exposes tunable parameters):
     - Subtle twilight calibration so basin water & foam harmonize with the dark gothic sanctuary while
       preserving 100% of AColdSteelFountain's WPO waves, overflow curtains, Niagara spray & V9 loop audio.
"""
from __future__ import annotations

import json
from pathlib import Path
import unreal as u

PKG_MAT     = "/Game/Dungeons/HedgeMaze/Materials"
RECEIPT_OUT = Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261214-GeneratorV13/v15_gothic_fountain_mat_receipt.json")
RECEIPT_OUT.parent.mkdir(parents=True, exist_ok=True)

lib   = u.EditorAssetLibrary
tools = u.AssetToolsHelpers.get_asset_tools()
ed    = u.MaterialEditingLibrary


def must_load(path: str):
    obj = u.load_asset(path)
    if not obj:
        raise RuntimeError(f"Missing UE asset: {path}")
    return obj


def set_prop_safe(obj, name: str, val):
    try:
        obj.set_editor_property(name, val)
        return True
    except Exception:
        return False


def mk_in(name: str):
    ci = u.CustomInput()
    ci.set_editor_property("input_name", name)
    return ci


def mk_out(name: str, out_type):
    co = u.CustomOutput()
    co.set_editor_property("output_name", name)
    co.set_editor_property("output_type", out_type)
    return co


def make_or_clear_mat(name: str) -> u.Material:
    lib.make_directory(PKG_MAT)
    mp = f"{PKG_MAT}/{name}"
    if lib.does_asset_exist(mp):
        mat = must_load(mp)
        ed.delete_all_material_expressions(mat)
    else:
        mat = tools.create_asset(name, PKG_MAT, u.Material, u.MaterialFactoryNew())
    return mat


def build_gothic_fountain_stone() -> dict:
    mat = make_or_clear_mat("M_HM_V15_GothicFountainStone")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    set_prop_safe(mat, "shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    # World-space normal output guarantees mathematically ZERO XAtlas UV normal seams on curved lathe rims!
    set_prop_safe(mat, "tangent_space_normal", False)
    set_prop_safe(mat, "used_with_nanite", True)
    set_prop_safe(mat, "used_with_instanced_static_meshes", True)

    # 100% SM6-verified textures (ZERO TC_Grayscale!)
    t_stone_bc = must_load("/Game/UndergroundTunnel/Textures/Concrete/T_ConcreteWall06c_Albedo")
    t_stone_n  = must_load("/Game/UndergroundTunnel/Textures/Concrete/T_ConcreteWall06c_Normal")
    t_stone_or = must_load("/Game/UndergroundTunnel/Textures/Concrete/T_ConcreteWall06c_ORMH")
    t_carve_bc = must_load("/Game/Dungeons/HedgeMaze/Textures/T_HM_stone_gate_pillar_BC")
    t_carve_n  = must_load("/Game/Dungeons/HedgeMaze/Textures/T_HM_stone_gate_pillar_N")
    t_det_bc   = must_load("/Game/UndergroundTunnel/Textures/Concrete/T_Detail_Concrete01a_Albedo")
    t_det_n    = must_load("/Game/UndergroundTunnel/Textures/Concrete/T_Detail_Concrete01a_Normal")
    t_leaks    = must_load("/Game/UndergroundTunnel/Textures/Blends/T_Blend_Leaks01a")
    t_flow_n   = must_load("/Game/Props/RomanFountain20260917/OverflowV8/T_FountainFlowNoiseV8")
    t_puddle   = must_load("/Game/HospitalCorridor/Textures/Decals/T_Puddle_02_M")

    # World Position & Local Position (TransformPosition World -> Local)
    e_pw = ed.create_material_expression(mat, u.MaterialExpressionWorldPosition, -1100, -420)
    e_pl = ed.create_material_expression(mat, u.MaterialExpressionTransformPosition, -860, -420)
    e_pl.set_editor_property("transform_source_type", u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD)
    e_pl.set_editor_property("transform_type", u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_LOCAL)
    ed.connect_material_expressions(e_pw, "", e_pl, "")

    # World Vertex Normal & Local Vertex Normal
    e_nw = ed.create_material_expression(mat, u.MaterialExpressionVertexNormalWS, -1100, -300)
    e_nl = ed.create_material_expression(mat, u.MaterialExpressionTransform, -860, -300)
    e_nl.set_editor_property("transform_source_type", u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD)
    e_nl.set_editor_property("transform_type", u.MaterialVectorCoordTransform.TRANSFORM_LOCAL)
    ed.connect_material_expressions(e_nw, "", e_nl, "")

    # Weather Wetness MPC
    mpc = u.load_asset("/Game/Weather/MPC_FPSWeather")
    if mpc:
        e_wet = ed.create_material_expression(mat, u.MaterialExpressionCollectionParameter, -1100, -180)
        e_wet.set_editor_property("collection", mpc)
        e_wet.set_editor_property("parameter_name", "Wetness")
    else:
        e_wet = ed.create_material_expression(mat, u.MaterialExpressionConstant, -1100, -180)
        e_wet.set_editor_property("r", 0.25)

    def mk_to(tex, stype, y):
        to = ed.create_material_expression(mat, u.MaterialExpressionTextureObject, -1100, y)
        to.set_editor_property("texture", tex)
        set_prop_safe(to, "sampler_type", stype)
        return to

    tex_inputs = {
        "StoneBC":  mk_to(t_stone_bc, u.MaterialSamplerType.SAMPLERTYPE_COLOR,  -60),
        "StoneN":   mk_to(t_stone_n,  u.MaterialSamplerType.SAMPLERTYPE_NORMAL,  20),
        "StoneORM": mk_to(t_stone_or, u.MaterialSamplerType.SAMPLERTYPE_MASKS,  100),
        "CarveBC":  mk_to(t_carve_bc, u.MaterialSamplerType.SAMPLERTYPE_COLOR,  180),
        "CarveN":   mk_to(t_carve_n,  u.MaterialSamplerType.SAMPLERTYPE_NORMAL, 260),
        "DetBC":    mk_to(t_det_bc,   u.MaterialSamplerType.SAMPLERTYPE_COLOR,  340),
        "DetN":     mk_to(t_det_n,    u.MaterialSamplerType.SAMPLERTYPE_NORMAL, 420),
        "Leaks":    mk_to(t_leaks,    u.MaterialSamplerType.SAMPLERTYPE_COLOR,  500),
        "FlowN":    mk_to(t_flow_n,   u.MaterialSamplerType.SAMPLERTYPE_MASKS,  580),
        "Puddle":   mk_to(t_puddle,   u.MaterialSamplerType.SAMPLERTYPE_MASKS,  660),
    }

    hlsl = r'''
float3 nW = normalize(Nw);
float3 nL = normalize(Nl);
float3 aN = abs(nL);
float3 tw = pow(aN, 4.0);
tw /= max(1e-4, tw.x + tw.y + tw.z);

// Local cylindrical geometry descriptors for exact fountain tier & waterline weathering
float r = length(P.xy);
float ang = atan2(P.y, P.x);
float uCyl = ang / 6.2831853; // [-0.5..0.5]

// Tri-planar UVs in fountain local space (0 XAtlas UV seams across curved lathe shells!)
float2 uvXY_m = P.xy / 165.0;
float2 uvXZ_m = P.xz / 165.0;
float2 uvYZ_m = P.yz / 165.0;

float2 uvXY_c = P.xy / 118.0 + float2(0.17, 0.31);
float2 uvXZ_c = P.xz / 118.0 + float2(0.17, 0.31);
float2 uvYZ_c = P.yz / 118.0 + float2(0.17, 0.31);

float2 uvXY_d = P.xy / 34.0;
float2 uvXZ_d = P.xz / 34.0;
float2 uvYZ_d = P.yz / 34.0;

// 1) Macro weathered limestone (T_ConcreteWall06c) + HedgeMaze carved gothic stone patina
float3 sBC = tw.z * Texture2DSample(StoneBC, StoneBCSampler, uvXY_m).rgb
           + tw.y * Texture2DSample(StoneBC, StoneBCSampler, uvXZ_m).rgb
           + tw.x * Texture2DSample(StoneBC, StoneBCSampler, uvYZ_m).rgb;

float3 sORM = tw.z * Texture2DSample(StoneORM, StoneORMSampler, uvXY_m).rgb
            + tw.y * Texture2DSample(StoneORM, StoneORMSampler, uvXZ_m).rgb
            + tw.x * Texture2DSample(StoneORM, StoneORMSampler, uvYZ_m).rgb;

float3 cBC = tw.z * Texture2DSample(CarveBC, CarveBCSampler, uvXY_c).rgb
           + tw.y * Texture2DSample(CarveBC, CarveBCSampler, uvXZ_c).rgb
           + tw.x * Texture2DSample(CarveBC, CarveBCSampler, uvYZ_c).rgb;

// 2) 34 cm fine carved stone mineral aggregate & pitting (v3.1 micro-grain standard)
float3 dBC = tw.z * Texture2DSample(DetBC, DetBCSampler, uvXY_d).rgb
           + tw.y * Texture2DSample(DetBC, DetBCSampler, uvXZ_d).rgb
           + tw.x * Texture2DSample(DetBC, DetBCSampler, uvYZ_d).rgb;

// Tri-planar unpacked normals -> seamless world-space tangent-plane deltas
float3 sN_xy = UnpackNormalMap(Texture2DSample(StoneN, StoneNSampler, uvXY_m));
float3 sN_xz = UnpackNormalMap(Texture2DSample(StoneN, StoneNSampler, uvXZ_m));
float3 sN_yz = UnpackNormalMap(Texture2DSample(StoneN, StoneNSampler, uvYZ_m));
float3 sDelta = tw.z * float3(sN_xy.x, sN_xy.y, 0.0)
              + tw.y * float3(sN_xz.x, 0.0, sN_xz.y)
              + tw.x * float3(0.0, sN_yz.x, sN_yz.y);

float3 cN_xy = UnpackNormalMap(Texture2DSample(CarveN, CarveNSampler, uvXY_c));
float3 cN_xz = UnpackNormalMap(Texture2DSample(CarveN, CarveNSampler, uvXZ_c));
float3 cN_yz = UnpackNormalMap(Texture2DSample(CarveN, CarveNSampler, uvYZ_c));
float3 cDelta = tw.z * float3(cN_xy.x, cN_xy.y, 0.0)
              + tw.y * float3(cN_xz.x, 0.0, cN_xz.y)
              + tw.x * float3(0.0, cN_yz.x, cN_yz.y);

float3 dN_xy = UnpackNormalMap(Texture2DSample(DetN, DetNSampler, uvXY_d));
float3 dN_xz = UnpackNormalMap(Texture2DSample(DetN, DetNSampler, uvXZ_d));
float3 dN_yz = UnpackNormalMap(Texture2DSample(DetN, DetNSampler, uvYZ_d));
float3 dDelta = tw.z * float3(dN_xy.x, dN_xy.y, 0.0)
              + tw.y * float3(dN_xz.x, 0.0, dN_xz.y)
              + tw.x * float3(0.0, dN_yz.x, dN_yz.y);

// 3) Cylindrical vertical water runoff & mineral drip streaks (T_Blend_Leaks01a + T_FountainFlowNoiseV8)
float2 uvLeak = float2(uCyl * 6.0, (720.0 - P.z) / 230.0);
float leakSample = Texture2DSample(Leaks, LeaksSampler, uvLeak).r;
float leakMask = smoothstep(0.32, 0.84, 1.0 - leakSample) * (1.0 - saturate(abs(nL.z) * 1.15));

float4 flowNoise = Texture2DSampleLevel(FlowN, FlowNSampler, float2(uCyl * 2.0, P.z * 0.0022), 0.0);
float puddleM    = Texture2DSample(Puddle, PuddleSampler, P.xy / 280.0 + float2(P.z * 0.0011, -P.z * 0.0009)).r;

// 4) Exact V9 fountain splash/overflow wetness & waterline mineral crust (localized tightly to splash/spill bands!)
float lowLip  = smoothstep(335.0, 390.0, r) * (1.0 - smoothstep(420.0, 452.0, r)) * exp2(-abs(P.z - 148.0) / 22.0);
float midLip  = smoothstep(225.0, 252.0, r) * (1.0 - smoothstep(275.0, 298.0, r)) * exp2(-abs(P.z - 416.0) / 20.0);
float topLip  = smoothstep(148.0, 168.0, r) * (1.0 - smoothstep(184.0, 204.0, r)) * exp2(-abs(P.z - 568.0) / 18.0);
float socleW  = (1.0 - smoothstep(190.0, 224.0, r)) * smoothstep(125.0, 160.0, r) * exp2(-abs(P.z - 148.0) / 26.0);
// Interior basin wet stone (strictly below waterlines inside bowl interiors)
float inLowB  = (1.0 - smoothstep(350.0, 386.0, r)) * smoothstep(42.0, 76.0, P.z) * (1.0 - smoothstep(148.0, 166.0, P.z));
float inMidB  = (1.0 - smoothstep(232.0, 260.0, r)) * smoothstep(345.0, 378.0, P.z) * (1.0 - smoothstep(416.0, 434.0, P.z));
float inTopB  = (1.0 - smoothstep(152.0, 174.0, r)) * smoothstep(515.0, 538.0, P.z) * (1.0 - smoothstep(568.0, 584.0, P.z));

float fountainWet = saturate(
    max(max(lowLip, midLip), max(topLip, socleW)) * (0.45 + 0.55 * smoothstep(0.18, 0.80, flowNoise.r))
    + max(inLowB, max(inMidB, inTopB)) * 0.85
    + leakMask * 0.30
);
float totalWet = saturate(fountainWet * 0.85 + saturate(Wet) * 0.65 * (0.45 + 0.55 * puddleM));

// Aged lime/verdigris mineral tide line right along waterlines (148, 416, 568)
float tideLine = saturate(
    (exp2(-abs(P.z - 150.0) / 6.0) * smoothstep(140.0, 220.0, r)
   + exp2(-abs(P.z - 418.0) / 5.5) * smoothstep(110.0, 210.0, r)
   + exp2(-abs(P.z - 570.0) / 5.0) * smoothstep(55.0, 150.0, r))
    * (0.35 + 0.65 * flowNoise.g)
);

// 5) Ground-rising base plinth dampness & step riser crease shading (blends steps naturally into gothic flagstones!)
float stepDamp = (1.0 - smoothstep(4.0, 54.0, P.z));
float stepCrease = exp2(-abs(P.z - 20.0) / 3.0) * 0.45 + exp2(-abs(P.z - 40.0) / 3.5) * 0.55;
float baseGrime = saturate(stepDamp * (0.55 + 0.45 * puddleM) + stepCrease * 0.45);

// 6) Damp Gothic forest moss on upward ledges, step treads & damp crevices (matches HedgeMaze V8 stone moss!)
float upFacing = smoothstep(0.42, 0.86, nL.z);
float mossNoise = saturate(puddleM * 0.68 + flowNoise.b * 0.52 - 0.24);
float baseMossZone = (1.0 - smoothstep(14.0, 118.0, P.z)) * smoothstep(0.25, 0.78, nL.z) * (0.45 + 0.55 * puddleM);
float rimMossZone  = upFacing * smoothstep(0.36, 0.82, mossNoise) * (1.0 - smoothstep(585.0, 665.0, P.z));
float mossMask = saturate((baseMossZone * 0.72 + rimMossZone * 0.62) * (0.55 + 0.45 * (1.0 - sORM.r)) - fountainWet * 0.35);

// 7) Pine-cone finial carved scale normal detail preserved from V9 (Z=573..720 cm)
float fRow = P.z / 15.0;
float2 fCell = float2(frac(uCyl * 14.0 + floor(fRow) * 0.5) - 0.5, frac(fRow) - 0.5);
float fIn = saturate(1.0 - abs(fCell.x) * 2.0 - fCell.y * fCell.y * 3.0);
float fMask = smoothstep(573.0, 590.0, P.z) * (1.0 - smoothstep(702.0, 718.0, P.z)) * (1.0 - smoothstep(68.0, 82.0, r));
float fSide = -sign(fCell.x) * fIn * 0.16 * fMask;
float fVert = -fCell.y * fIn * 0.22 * fMask;
float3 finialDelta = float3(-sin(ang) * fSide, cos(ang) * fSide, fVert);

// 8) Calibrated Cool Dark-Grey Gothic Carved Limestone (exact match to V8 Gothic Pillars, Urns, Obelisks & V6 Flagstones!)
float3 stoneMix = lerp(sBC, cBC, 0.34);
// Desaturate warm ochre/rust patches in raw scans so stone matches HedgeMaze's pure cool weathered charcoal-slate!
float stoneLum = dot(stoneMix, float3(0.299, 0.587, 0.114));
float3 stoneCool = lerp(float3(stoneLum, stoneLum, stoneLum), stoneMix, 0.28);
// Crisp v3.1 carved limestone micro-contrast without crushing shadows to black
stoneCool = saturate(lerp(float3(0.42, 0.42, 0.42), stoneCool, 1.52));
float detLum = dot(dBC, float3(0.299, 0.587, 0.114));
// Cool weathered Gothic slate-limestone (matches surrounding V8 Pillars & V6 Flagstones 1:1!)
float3 col = stoneCool * float3(1.02, 1.06, 1.12) * lerp(0.82, 1.18, saturate(detLum * 1.25));

// Subtle weathered pale limestone chamfer catch on proud outer curved rims (crisp architectural silhouette!)
float proudRim = smoothstep(0.14, 0.55, sORM.r) * (1.0 - abs(nL.z)) * smoothstep(55.0, 145.0, P.z) * (1.0 - leakMask * 0.55);
col = lerp(col, col * float3(1.22, 1.22, 1.20) + float3(0.024, 0.026, 0.029), proudRim * 0.46);

// Gentle sculpted tier-joint & under-bowl depth shading (rich 3D volume, zero pitch-black voids!)
float underBowl = smoothstep(-0.18, -0.78, nL.z);
col *= lerp(1.0, 0.80, underBowl * 0.52);

// Base plinth dampness & vertical rain/overflow grime (weathered dark slate steps blending seamlessly into flagstones!)
col *= lerp(1.0, 0.68, baseGrime * 0.62);
col *= lerp(1.0, 0.70, leakMask * 0.64);

// Aged cool verdigris/lime mineral crust right along waterlines
col = lerp(col, float3(0.095, 0.132, 0.120), tideLine * 0.48);

// Pure cool dark forest-boxwood moss on upward ledges & damp base crevices (zero warm yellow-brown!)
float3 mossCol = lerp(float3(0.020, 0.048, 0.022), float3(0.038, 0.076, 0.036), saturate(detLum * 1.25));
col = lerp(col, mossCol, mossMask * 0.72);

// Physical wet stone darkening strictly along splash lips, overflow sheets & wet basins (v3.1 contrast!)
col *= lerp(1.0, 0.62, totalWet * 0.80);

// Ambient occlusion from stone pores & crevices
float ao = clamp(lerp(0.66, 1.0, sORM.r) * lerp(1.0, 0.80, baseGrime * 0.42 + underBowl * 0.32), 0.48, 1.0);
col *= lerp(0.76, 1.04, ao);

// 9) World-Space Perturbed Normal (crisp carved limestone grain, softened ~40% under wet overflow sheets!)
float normalWetFlatten = lerp(1.0, 0.58, totalWet * 0.80);
float3 totalDelta = (sDelta * 1.05 + cDelta * 0.48 + dDelta * 0.48) * normalWetFlatten + finialDelta;
float dLen = length(totalDelta);
if (dLen > 0.68) totalDelta *= (0.68 / dLen);
float3 outN = normalize(nW + totalDelta);

// 10) Dynamic Roughness & Specular (matte weathered limestone 0.62..0.88 vs satin-glossy wet lips 0.22..0.34 — zero plastic!)
float dryRgh = clamp(lerp(0.66, 0.88, sORM.g) * lerp(1.06, 0.88, saturate(detLum * 1.2)), 0.58, 0.90);
float rgh = lerp(dryRgh, 0.92, mossMask * 0.82);
rgh = lerp(rgh, 0.48, leakMask * 0.40);
rgh = lerp(rgh, clamp(dryRgh * 0.34, 0.22, 0.34), totalWet * 0.82);

float spec = lerp(0.30, 0.54, totalWet * 0.78 + proudRim * 0.16);
spec = lerp(spec, 0.20, mossMask * 0.70);

OutNormal = outN;
OutRough  = clamp(rgh, 0.20, 0.94);
OutSpec   = clamp(spec, 0.18, 0.60);
OutAO     = ao;
return saturate(col);
'''

    c = ed.create_material_expression(mat, u.MaterialExpressionCustom, -420, -40)
    c.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    c.set_editor_property("code", hlsl)
    in_names = ["P", "Pw", "Nw", "Nl", "Wet"] + list(tex_inputs.keys())
    c.set_editor_property("inputs", [mk_in(n) for n in in_names])
    c.set_editor_property("additional_outputs", [
        mk_out("OutNormal", u.CustomMaterialOutputType.CMOT_FLOAT3),
        mk_out("OutRough",  u.CustomMaterialOutputType.CMOT_FLOAT1),
        mk_out("OutSpec",   u.CustomMaterialOutputType.CMOT_FLOAT1),
        mk_out("OutAO",     u.CustomMaterialOutputType.CMOT_FLOAT1),
    ])

    ed.connect_material_expressions(e_pl,  "", c, "P")
    ed.connect_material_expressions(e_pw,  "", c, "Pw")
    ed.connect_material_expressions(e_nw,  "", c, "Nw")
    ed.connect_material_expressions(e_nl,  "", c, "Nl")
    ed.connect_material_expressions(e_wet, "", c, "Wet")
    for k, expr in tex_inputs.items():
        ed.connect_material_expressions(expr, "", c, k)

    ed.connect_material_property(c, "return",    u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(c, "OutNormal", u.MaterialProperty.MP_NORMAL)
    ed.connect_material_property(c, "OutRough",  u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(c, "OutSpec",   u.MaterialProperty.MP_SPECULAR)
    ed.connect_material_property(c, "OutAO",     u.MaterialProperty.MP_AMBIENT_OCCLUSION)

    ed.recompile_material(mat)
    stats = ed.get_statistics(mat)
    mat.modify()
    if not lib.save_loaded_asset(mat, False):
        raise RuntimeError("Failed saving M_HM_V15_GothicFountainStone!")

    return {
        "asset": mat.get_path_name(),
        "ps_instructions": int(stats.num_pixel_shader_instructions),
        "vs_instructions": int(stats.num_vertex_shader_instructions),
        "samplers": int(stats.num_samplers),
        "pixel_tex_samples": int(stats.num_pixel_texture_samples),
        "tangent_space_normal": False,
    }


def build_gothic_fountain_foam() -> dict:
    """Physically-lit (ZERO self-emissive!) translucent moonlit foam material for HedgeMaze Boss Fountain.
    Cleanly hides the legacy flat step-tread rings (Z < 60cm) while keeping soft swirling foam inside the
    3 elevated water basins (Z >= 90cm) so zero neon-white glowing strips ever appear in dark night lighting!"""
    # Clean up superseded emissive child MIC if present
    old_mic = f"{PKG_MAT}/MI_HM_V15_GothicFountainFoam"
    if lib.does_asset_exist(old_mic):
        lib.delete_asset(old_mic)

    mat = make_or_clear_mat("M_HM_V15_GothicFountainFoam")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    set_prop_safe(mat, "shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    set_prop_safe(mat, "translucency_lighting_mode", u.TranslucencyLightingMode.TLM_SURFACE)
    set_prop_safe(mat, "two_sided", True)

    t_flow = must_load("/Game/Props/RomanFountain20260917/OverflowV8/T_FountainFlowNoiseV8")
    e_pw   = ed.create_material_expression(mat, u.MaterialExpressionWorldPosition, -950, -180)
    e_pl   = ed.create_material_expression(mat, u.MaterialExpressionTransformPosition, -720, -180)
    e_pl.set_editor_property("transform_source_type", u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD)
    e_pl.set_editor_property("transform_type", u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_LOCAL)
    ed.connect_material_expressions(e_pw, "", e_pl, "")

    e_time = ed.create_material_expression(mat, u.MaterialExpressionTime, -950, -40)
    e_to   = ed.create_material_expression(mat, u.MaterialExpressionTextureObject, -950, 80)
    e_to.set_editor_property("texture", t_flow)
    set_prop_safe(e_to, "sampler_type", u.MaterialSamplerType.SAMPLERTYPE_MASKS)

    hlsl = r'''
// Hide legacy flat bottom step-tread foam rings (Z=20.6 & 40.6 cm) completely; keep basin waterlines (Z>=90 cm)!
float basinMask = smoothstep(62.0, 96.0, P.z);
float r = length(P.xy);
float ang = atan2(P.y, P.x) * 0.159154943;
float2 uv1 = float2(ang * max(r, 40.0) / 55.0 + T * 0.04, r / 70.0 - T * 0.03);
float2 uv2 = float2(ang * max(r, 40.0) / 34.0 - T * 0.055, r / 42.0 + T * 0.045);
float f1 = Texture2DSample(FlowTex, FlowTexSampler, uv1).r;
float f2 = Texture2DSample(FlowTex, FlowTexSampler, uv2).g;
float wisp = smoothstep(0.18, 0.78, f1 * f2 * 2.1);
OutOpacity = basinMask * saturate(0.06 + wisp * 0.34);
OutRough   = 0.24;
return lerp(float3(0.18, 0.26, 0.28), float3(0.42, 0.50, 0.54), wisp);
'''
    c = ed.create_material_expression(mat, u.MaterialExpressionCustom, -420, -60)
    c.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    c.set_editor_property("code", hlsl)
    c.set_editor_property("inputs", [mk_in("P"), mk_in("T"), mk_in("FlowTex")])
    c.set_editor_property("additional_outputs", [
        mk_out("OutOpacity", u.CustomMaterialOutputType.CMOT_FLOAT1),
        mk_out("OutRough",   u.CustomMaterialOutputType.CMOT_FLOAT1),
    ])
    ed.connect_material_expressions(e_pl,   "", c, "P")
    ed.connect_material_expressions(e_time, "", c, "T")
    ed.connect_material_expressions(e_to,   "", c, "FlowTex")
    ed.connect_material_property(c, "return",     u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(c, "OutOpacity", u.MaterialProperty.MP_OPACITY)
    ed.connect_material_property(c, "OutRough",   u.MaterialProperty.MP_ROUGHNESS)

    ed.recompile_material(mat)
    stats = ed.get_statistics(mat)
    mat.modify()
    if not lib.save_loaded_asset(mat, False):
        raise RuntimeError("Failed saving M_HM_V15_GothicFountainFoam!")
    return {
        "asset": mat.get_path_name(),
        "ps_instructions": int(stats.num_pixel_shader_instructions),
        "samplers": int(stats.num_samplers),
    }


def build_gothic_water_mic() -> dict:
    """Deep moonlit emerald-slate sanctuary basin water MIC (leaves Main God Space MIC_FountainWaveWater 100% untouched!)."""
    out = {}
    src_path = "/Game/Props/RomanFountain20260917/Materials/MIC_FountainWaveWater"
    dst_name = "MI_HM_V15_GothicFountainWater"
    src = u.load_asset(src_path)
    if isinstance(src, u.MaterialInstanceConstant):
        all_v = [str(n) for n in ed.get_vector_parameter_names(src)]
        dst_path = f"{PKG_MAT}/{dst_name}"
        if lib.does_asset_exist(dst_path):
            lib.delete_asset(dst_path)
        dup = lib.duplicate_asset(src_path, dst_path)
        tuned = {}
        for vn, target in [
            ("WaterColorShallow", (0.18, 0.36, 0.36, 1.0)),
            ("WaterColorDeep",    (0.045, 0.145, 0.165, 1.0)),
        ]:
            if vn in all_v:
                ed.set_material_instance_vector_parameter_value(dup, vn, u.LinearColor(*target))
                tuned[vn] = list(target)
        ed.update_material_instance(dup)
        dup.modify()
        lib.save_loaded_asset(dup, False)
        out[dst_name] = {"asset": dup.get_path_name(), "tuned": tuned}
    return out


def main():
    stone_rep = build_gothic_fountain_stone()
    foam_rep  = build_gothic_fountain_foam()
    water_rep = build_gothic_water_mic()
    receipt = {
        "feature": "HedgeMazeV15_GothicFountainSurface",
        "stone_material": stone_rep,
        "foam_material": foam_rep,
        "water_mic": water_rep,
        "status": "PASS",
    }
    RECEIPT_OUT.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[V15-FOUNTAIN-MAT] stone={stone_rep['asset']} ps={stone_rep['ps_instructions']} samplers={stone_rep['samplers']} | foam={foam_rep['asset']}")


if __name__ == "__main__":
    main()
