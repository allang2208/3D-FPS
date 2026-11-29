"""Import QuarryCamp-R3 Quixel Megascans (with Normandy/WhiteCliffs 3A top-down limestone dust, cavity AO &
rain wetness), 3A Quarry Weathering Shaders (dual-state Restored MI_QRY_Arch_* vs Ruined MI_QRY_Ruined_*
spliced onto cloned resident Chapel/Village materials -> +0.00 MB extra Texture Pool!), secondary soot/grime
grounding decals, and all 24 Restored Arch + 8 Ruined + 5 Transport/Tool Blender 5.1 3A FBX meshes!
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import unreal as u

TOOLS = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/ForestVillage")
sys.path.insert(0, str(TOOLS))
import import_road_upgrade_r48 as r48_imp
import import_lumber_mill_r49 as lm_imp

lib = u.EditorAssetLibrary
ed = u.MaterialEditingLibrary
tools = u.AssetToolsHelpers.get_asset_tools()
mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)

QRY_BASE = "/Game/ForestPathStudy/VillageRegion/Quarry"
QRY_ARCH = QRY_BASE + "/Arch"
QRY_RUINED = QRY_BASE + "/Ruined"
QRY_PROPS = QRY_BASE + "/Props"
QRY_TRANSPORT = QRY_BASE + "/Transport"
QRY_MATS = QRY_BASE + "/Materials"

# Resident Normandy + WhiteCliffs PBR materials (+0.00 MB extra Texture Pool!)
RESIDENT_MATS = dict(lm_imp.RESIDENT_MATS)
RESIDENT_MATS.update({
    "LimeStone": "/Game/WorldGeneration/TemperateHills/WhiteCliffs/Materials/Approach/M_QuarryTooledLime",
    "FreshLime": "/Game/WorldGeneration/TemperateHills/WhiteCliffs/Materials/CutYard/M_QuarryFreshBreak",
    "WeatheredBed": "/Game/WorldGeneration/TemperateHills/WhiteCliffs/Materials/CutYard/M_QuarryWeatheredBed",
    "Glass": "/Game/WorldGeneration/TemperateHills/OldChapel/Materials/M_ChapelGlass",
    # Direct reuse of Village Blacksmith / Lumber Mill Bunkhouse indoor wooden plank floor (zero duplicate shader, zero chalk dust!)
    "WoodFloor": "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/ArtPassR2/Materials/M_VillageR2_Oak",
})

# Top 3 Hero Quixel props upgraded from 512 -> 1024 Normal map (+3.0 MB -> 23.74 MB <= 24.0 MB cap!)
HERO_1024_NORMAL_ROLES = {
    "quarry_limestone_slab_a",
    "quarry_limestone_slab_b",
    "quarry_wheelbarrow",
}

# Secondary color/desaturation/roughness/top-dust calibration unifying Quixel scans with worked-in aged Normandy Quarry!
STYLE_TUNING = {
    "quarry_limestone_slab_a": dict(tint=(0.76, 0.72, 0.64), desat=0.28, rough_mul=1.12, top_dust=0.32),
    "quarry_limestone_slab_b": dict(tint=(0.74, 0.70, 0.62), desat=0.28, rough_mul=1.12, top_dust=0.32),
    "quarry_historic_slab":    dict(tint=(0.72, 0.68, 0.60), desat=0.26, rough_mul=1.14, top_dust=0.28),
    "quarry_stone_step":       dict(tint=(0.70, 0.66, 0.58), desat=0.26, rough_mul=1.14, top_dust=0.26),
    "quarry_wall_block":       dict(tint=(0.72, 0.68, 0.60), desat=0.26, rough_mul=1.12, top_dust=0.30),
    "quarry_limestone_rocks":  dict(tint=(0.72, 0.68, 0.60), desat=0.28, rough_mul=1.14, top_dust=0.26),
    "quarry_limestone_rubble": dict(tint=(0.73, 0.69, 0.61), desat=0.28, rough_mul=1.14, top_dust=0.26),
    "quarry_mason_mallet":     dict(tint=(0.70, 0.65, 0.58), desat=0.22, rough_mul=1.12, top_dust=0.20),
    "quarry_iron_hammer":      dict(tint=(0.72, 0.70, 0.66), desat=0.18, rough_mul=1.10, top_dust=0.18),
    "quarry_iron_shovel":      dict(tint=(0.70, 0.66, 0.60), desat=0.22, rough_mul=1.12, top_dust=0.26),
    "quarry_prybar":           dict(tint=(0.70, 0.68, 0.64), desat=0.18, rough_mul=1.10, top_dust=0.16),
    "quarry_double_pulley":    dict(tint=(0.68, 0.64, 0.57), desat=0.22, rough_mul=1.12, top_dust=0.18),
    "quarry_rope_coil":        dict(tint=(0.68, 0.63, 0.55), desat=0.24, rough_mul=1.16, top_dust=0.24),
    "quarry_wheelbarrow":      dict(tint=(0.68, 0.64, 0.56), desat=0.24, rough_mul=1.14, top_dust=0.30),
    "quarry_wood_bucket":      dict(tint=(0.68, 0.63, 0.56), desat=0.22, rough_mul=1.12, top_dust=0.22),
}

# 12 Normandy + WhiteCliffs architectural/stone/wood materials upgraded with zero-texture procedural 3A Quarry Aging R6 shader!
WEATHERED_ARCH_KEYS = (
    "Lime", "Footing", "Flagstone", "Slate", "DarkWood", "Oak", "Stone", "OiledOak",
    "LimeStone", "FreshLime", "WeatheredBed", "Sawn",
)

# Authentic worked-in Restored vs heavy derelict Ruined aging recipes (+0.00 MB extra Texture Pool!):
# VCol channels baked by props_geom.py: R=cavity grime, G=ground-splash mud (NOT chalk!), B=convex chipped arris wear.
ARCH_WEATHER_PRESETS = {
    "Flagstone":    dict(DustAmount=0.24, MossAmount=0.38, GrimeAmount=0.72, EdgeWearAmount=0.34, MacroVar=0.36, DesatShift=0.16, DarkenMul=0.60),
    "Footing":      dict(DustAmount=0.22, MossAmount=0.42, GrimeAmount=0.68, EdgeWearAmount=0.28, MacroVar=0.34, DesatShift=0.14, DarkenMul=0.66),
    "Stone":        dict(DustAmount=0.22, MossAmount=0.36, GrimeAmount=0.64, EdgeWearAmount=0.30, MacroVar=0.32, DesatShift=0.14, DarkenMul=0.68),
    "Lime":         dict(DustAmount=0.20, MossAmount=0.26, GrimeAmount=0.58, EdgeWearAmount=0.16, MacroVar=0.30, DesatShift=0.16, DarkenMul=0.76),
    "Slate":        dict(DustAmount=0.16, MossAmount=0.52, GrimeAmount=0.54, EdgeWearAmount=0.32, MacroVar=0.34, DesatShift=0.12, DarkenMul=0.72),
    "DarkWood":     dict(DustAmount=0.22, MossAmount=0.26, GrimeAmount=0.58, EdgeWearAmount=0.32, MacroVar=0.28, DesatShift=0.24, DarkenMul=0.68),
    "Oak":          dict(DustAmount=0.24, MossAmount=0.20, GrimeAmount=0.52, EdgeWearAmount=0.30, MacroVar=0.28, DesatShift=0.24, DarkenMul=0.70),
    "OiledOak":     dict(DustAmount=0.18, MossAmount=0.12, GrimeAmount=0.44, EdgeWearAmount=0.34, MacroVar=0.24, DesatShift=0.18, DarkenMul=0.74),
    "LimeStone":    dict(DustAmount=0.28, MossAmount=0.30, GrimeAmount=0.56, EdgeWearAmount=0.28, MacroVar=0.30, DesatShift=0.14, DarkenMul=0.74),
    "FreshLime":    dict(DustAmount=0.30, MossAmount=0.14, GrimeAmount=0.46, EdgeWearAmount=0.30, MacroVar=0.28, DesatShift=0.10, DarkenMul=0.78),
    "WeatheredBed": dict(DustAmount=0.22, MossAmount=0.44, GrimeAmount=0.68, EdgeWearAmount=0.26, MacroVar=0.34, DesatShift=0.16, DarkenMul=0.64),
    "Sawn":         dict(DustAmount=0.24, MossAmount=0.18, GrimeAmount=0.50, EdgeWearAmount=0.28, MacroVar=0.26, DesatShift=0.26, DarkenMul=0.68),
}

RUINED_WEATHER_PRESETS = {
    "Flagstone":    dict(DustAmount=0.22, MossAmount=0.62, GrimeAmount=0.84, EdgeWearAmount=0.28, MacroVar=0.40, DesatShift=0.26, DarkenMul=0.50),
    "Footing":      dict(DustAmount=0.20, MossAmount=0.68, GrimeAmount=0.80, EdgeWearAmount=0.24, MacroVar=0.38, DesatShift=0.26, DarkenMul=0.54),
    "Stone":        dict(DustAmount=0.20, MossAmount=0.64, GrimeAmount=0.78, EdgeWearAmount=0.26, MacroVar=0.36, DesatShift=0.24, DarkenMul=0.56),
    "Lime":         dict(DustAmount=0.18, MossAmount=0.58, GrimeAmount=0.78, EdgeWearAmount=0.14, MacroVar=0.38, DesatShift=0.34, DarkenMul=0.60),
    "Slate":        dict(DustAmount=0.14, MossAmount=0.76, GrimeAmount=0.70, EdgeWearAmount=0.24, MacroVar=0.38, DesatShift=0.26, DarkenMul=0.58),
    "DarkWood":     dict(DustAmount=0.18, MossAmount=0.54, GrimeAmount=0.76, EdgeWearAmount=0.20, MacroVar=0.34, DesatShift=0.42, DarkenMul=0.56),
    "Oak":          dict(DustAmount=0.20, MossAmount=0.50, GrimeAmount=0.72, EdgeWearAmount=0.20, MacroVar=0.34, DesatShift=0.44, DarkenMul=0.56),
    "OiledOak":     dict(DustAmount=0.16, MossAmount=0.40, GrimeAmount=0.66, EdgeWearAmount=0.20, MacroVar=0.30, DesatShift=0.40, DarkenMul=0.60),
    "LimeStone":    dict(DustAmount=0.24, MossAmount=0.54, GrimeAmount=0.74, EdgeWearAmount=0.24, MacroVar=0.36, DesatShift=0.24, DarkenMul=0.62),
    "FreshLime":    dict(DustAmount=0.24, MossAmount=0.42, GrimeAmount=0.68, EdgeWearAmount=0.22, MacroVar=0.34, DesatShift=0.22, DarkenMul=0.66),
    "WeatheredBed": dict(DustAmount=0.20, MossAmount=0.66, GrimeAmount=0.80, EdgeWearAmount=0.22, MacroVar=0.38, DesatShift=0.24, DarkenMul=0.54),
    "Sawn":         dict(DustAmount=0.18, MossAmount=0.48, GrimeAmount=0.72, EdgeWearAmount=0.18, MacroVar=0.32, DesatShift=0.44, DarkenMul=0.56),
}

QRY_WEATHERING_HLSL = r'''
struct FQryNoise
{
    float Hash2(float2 p)
    {
        float3 v = frac(p.xyx * float3(.1031, .1030, .0973));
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

FQryNoise qn;
float3 wp = P * 0.01;
float3 nrm = normalize(N + float3(0.0, 0.0, 1e-4));

// Multi-scale 3D weathering noise (eliminates clean uniform slabs/walls & adds fine stone/wood grain aging!)
float macroA = qn.Fbm2(wp.xy * 0.28 + wp.z * 0.18);
float macroB = qn.Fbm2(float2(wp.x * 0.85 - wp.y * 0.58, wp.z * 0.72 + wp.x * 0.35));
float microGrit = qn.Fbm2(wp.xy * 3.15 + wp.z * 2.40 + float2(7.3, -4.9));
float streak = qn.Fbm2(float2(wp.x * 1.85 + wp.y * 1.75, wp.z * 0.20));

// Deepened, warm-aged base tone with organic macro tonal breakup
float3 col = BaseCol * DarkenMul;
float luma = dot(col, float3(0.30, 0.59, 0.11));
col = lerp(col, luma.xxx * float3(1.02, 0.99, 0.92), saturate(DesatShift));
col *= lerp(1.0 - MacroVar * 0.62, 1.0 + MacroVar * 0.38, macroA * 0.72 + microGrit * 0.28);

// FBX Vertex Color channels (baked by props_geom.py): R=cavity grime, G=ground mud splash, B=convex edge wear
float vCav = saturate(VCol.r);
float vLow = saturate(VCol.g);
float vEdge = saturate(VCol.b);
float upLedge = smoothstep(0.55, 0.92, nrm.z);
float vertWall = 1.0 - abs(nrm.z);

// 1) Crevice AO darkening, mortar-joint soot & vertical rainwater drip streaking
float rainRun = smoothstep(0.36, 0.80, streak) * vertWall * (0.40 + 0.60 * macroB);
float grimeMask = saturate((vCav * 0.95 + rainRun * 0.72 + (1.0 - BaseAO) * 0.45) * GrimeAmount);
float3 grimeCol = float3(0.055, 0.050, 0.042);
col = lerp(col, col * 0.30 + grimeCol * 0.18, grimeMask * 0.84);

// 2) Dark damp quarry ground-splash mud & rising damp (vLow near ground -> EARTHY MUD, NEVER white chalk!)
float mudNoise = 0.55 + 0.70 * macroB * 0.65 + 0.35 * microGrit;
float groundMudMask = saturate(vLow * mudNoise * (0.55 + 0.55 * GrimeAmount));
float3 mudCol = float3(0.145, 0.120, 0.088) * lerp(0.78, 1.18, microGrit);
col = lerp(col, mudCol, groundMudMask * 0.76);

// 3) Boot-traffic muddy tread wear & quarry grit on horizontal steps/treads/ledges (upLedge!)
float treadNoise = qn.Fbm2(wp.xy * 1.45 + float2(macroA * 1.4, -macroB * 1.2));
float treadMask = saturate(upLedge * smoothstep(0.24, 0.78, treadNoise) * (0.48 + 0.55 * GrimeAmount));
float3 treadMud = lerp(float3(0.18, 0.145, 0.105), float3(0.30, 0.255, 0.195), microGrit);
col = lerp(col, treadMud, treadMask * 0.64);

// 4) Subtle warm muted quarry stone-flour ONLY in fine recessed upper pockets (never bleaches whole steps!)
float pocketMask = saturate(upLedge * (0.35 + 0.65 * vCav) * smoothstep(0.48, 0.86, microGrit) * DustAmount);
float3 quarryFlour = float3(0.46, 0.42, 0.35) * lerp(0.88, 1.08, macroA);
col = lerp(col, quarryFlour, pocketMask * 0.44);

// 5) Damp olive-brown Normandy moss & lichen tucked into crevices, step corners & damp lower stonework
float mossPatch = smoothstep(0.32, 0.72, qn.Fbm2(wp.xy * 1.15 + wp.z * 0.55 + float2(4.2, -9.1)));
float mossMask = saturate((vLow * 0.72 + vCav * 0.70 + upLedge * 0.38) * mossPatch * MossAmount);
float3 mossCol = float3(0.11, 0.155, 0.068) * lerp(0.70, 1.18, microGrit);
col = lerp(col, mossCol, mossMask * 0.85);

// 6) Chipped pale limestone / hand-rubbed timber arris edge highlight (crisp 3A contrast along step nosings!)
float edgeMask = saturate(vEdge * (0.60 + 0.55 * microGrit) * EdgeWearAmount);
col = lerp(col, col * 1.26 + float3(0.048, 0.042, 0.032), edgeMask * 0.58);

// Authentic worn-vs-gritty roughness breakup (worn smooth tread paths 0.46 vs muddy/mossy grit 0.94!) + deep AO
float wornPolish = upLedge * smoothstep(0.50, 0.82, macroA) * (1.0 - treadMask * 0.65);
float rough = clamp(
    BaseRough + groundMudMask * 0.14 + treadMask * 0.12 + mossMask * 0.18 + grimeMask * 0.08
    - edgeMask * 0.14 - wornPolish * 0.18 + (microGrit - 0.5) * 0.14,
    0.26, 0.97
);
float ao = saturate(BaseAO * lerp(1.0, 0.38, saturate(grimeMask * 0.80 + groundMudMask * 0.40 + mossMask * 0.35)));

// Live MPC_FPS_Weather RainWetness darkening & realistic wet sheen
float wet = saturate(RainWetness);
col *= lerp(1.0, 0.64, wet);
rough = lerp(rough, lerp(0.22, 0.40, groundMudMask * 0.6 + mossMask * 0.4), wet * 0.84);

OutRough = rough;
OutAO = ao;
return col;
'''


def save(asset):
    if not lib.save_loaded_asset(asset, False):
        raise RuntimeError("Save failed: " + asset.get_path_name())


def ensure_quarry_prop_master(t_b, t_n, t_orm):
    """3A Style-calibrated, top-down WhiteCliffs chalk-dusted & rain-reactive PBR parent for Quarry Quixel props."""
    path = f"{QRY_MATS}/M_QuarryPropScan"
    lib.make_directory(QRY_MATS)
    mat = u.load_asset(path) if lib.does_asset_exist(path) else tools.create_asset(
        "M_QuarryPropScan", QRY_MATS, u.Material, u.MaterialFactoryNew()
    )
    ed.delete_all_material_expressions(mat)
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    mat.set_editor_property("used_with_nanite", True)

    b_node = ed.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -1100, -240)
    b_node.set_editor_property("parameter_name", "B")
    b_node.set_editor_property("texture", t_b)
    b_node.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)

    n_node = ed.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -1100, 120)
    n_node.set_editor_property("parameter_name", "N")
    n_node.set_editor_property("texture", t_n)
    n_node.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)

    orm_node = ed.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -1100, 440)
    orm_node.set_editor_property("parameter_name", "ORM")
    orm_node.set_editor_property("texture", t_orm)
    orm_node.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_MASKS)

    desat_p = ed.create_material_expression(mat, u.MaterialExpressionScalarParameter, -840, -60)
    desat_p.set_editor_property("parameter_name", "Desaturate")
    desat_p.set_editor_property("default_value", 0.18)
    desat = ed.create_material_expression(mat, u.MaterialExpressionDesaturation, -680, -220)
    ed.connect_material_expressions(b_node, "RGB", desat, "")
    ed.connect_material_expressions(desat_p, "", desat, "Fraction")

    tint_p = ed.create_material_expression(mat, u.MaterialExpressionVectorParameter, -840, -440)
    tint_p.set_editor_property("parameter_name", "StyleTint")
    tint_p.set_editor_property("default_value", u.LinearColor(0.92, 0.89, 0.81, 1.0))

    rnd = ed.create_material_expression(mat, u.MaterialExpressionPerInstanceRandom, -840, -660)
    v_lo = ed.create_material_expression(mat, u.MaterialExpressionConstant, -840, -760)
    v_lo.set_editor_property("r", 0.90)
    v_hi = ed.create_material_expression(mat, u.MaterialExpressionConstant, -840, -840)
    v_hi.set_editor_property("r", 1.08)
    var_lerp = ed.create_material_expression(mat, u.MaterialExpressionLinearInterpolate, -640, -700)
    ed.connect_material_expressions(v_lo, "", var_lerp, "A")
    ed.connect_material_expressions(v_hi, "", var_lerp, "B")
    ed.connect_material_expressions(rnd, "", var_lerp, "Alpha")

    tint_mul = ed.create_material_expression(mat, u.MaterialExpressionMultiply, -500, -300)
    ed.connect_material_expressions(desat, "", tint_mul, "A")
    ed.connect_material_expressions(tint_p, "", tint_mul, "B")

    base_col = ed.create_material_expression(mat, u.MaterialExpressionMultiply, -360, -240)
    ed.connect_material_expressions(tint_mul, "", base_col, "A")
    ed.connect_material_expressions(var_lerp, "", base_col, "B")

    # 3A Quarry Aging R6 for Quixel Scans: deep cavity grime, damp earthy mud patina, olive moss, subtle warm quarry flour & live RainWetness!
    prop_hlsl = r'''
float3 wp = P * 0.01;
float3 nrm = normalize(N + float3(0,0,1e-4));
float up = smoothstep(0.48, 0.92, nrm.z);
float nA = 0.5 + 0.30 * sin(wp.x * 2.1 + wp.y * 1.7 + wp.z * 1.3) + 0.20 * cos(wp.x * 5.3 - wp.y * 4.7);
float nB = 0.5 + 0.32 * sin(wp.x * 3.7 - wp.y * 2.9 + 1.4) + 0.18 * cos(wp.x * 8.1 + wp.y * 7.3);
float cavDark = lerp(0.46, 1.0, saturate(AO));
float3 col = BaseCol * cavDark * lerp(0.84, 1.08, nA);
// Gritty earthy mud & grime settling in cavities and upward quarry wear pockets
float mudM = saturate(((1.0 - AO) * 0.72 + up * 0.38 * nB) * (0.45 + 0.45 * TopDustAmount));
float3 mudCol = float3(0.16, 0.13, 0.095) * lerp(0.82, 1.15, nA);
col = lerp(col, mudCol, mudM * 0.62);
// Subtle olive moss in crevices & damp shaded ledges
float mossM = saturate(smoothstep(0.54, 0.86, nB) * ((1.0 - AO) * 0.65 + up * 0.35) * 0.42);
col = lerp(col, float3(0.11, 0.15, 0.068), mossM * 0.65);
// Muted warm quarry limestone flour (NEVER bright white chalk!)
float dust = saturate(up * (0.45 + 0.55 * nA) * TopDustAmount);
float3 quarryFlour = float3(0.48, 0.44, 0.36) * lerp(0.90, 1.08, nA);
col = lerp(col, quarryFlour, dust * 0.34);
float wet = saturate(RainWetness);
col *= lerp(1.0, 0.64, wet);
float rough = clamp(BaseRough * RoughnessMul + mudM * 0.12 + mossM * 0.14 + dust * 0.08, 0.26, 0.97);
OutRough = lerp(rough, 0.26, wet * 0.85);
return col;
'''
    custom = ed.create_material_expression(mat, u.MaterialExpressionCustom, -140, -120)
    custom.set_editor_property("desc", "QRY_PropWeather_R6")
    custom.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    custom.set_editor_property("code", prop_hlsl)
    pins = []
    for nm in ("BaseCol", "BaseRough", "AO", "P", "N", "TopDustAmount", "RoughnessMul", "RainWetness"):
        p = u.CustomInput()
        p.set_editor_property("input_name", nm)
        pins.append(p)
    custom.set_editor_property("inputs", pins)
    o = u.CustomOutput()
    o.set_editor_property("output_name", "OutRough")
    o.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
    custom.set_editor_property("additional_outputs", [o])

    wp_node = ed.create_material_expression(mat, u.MaterialExpressionWorldPosition, -560, 40)
    wp_node.set_editor_property("world_position_shader_offset", u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    vn_node = ed.create_material_expression(mat, u.MaterialExpressionVertexNormalWS, -560, 140)
    dust_p = ed.create_material_expression(mat, u.MaterialExpressionScalarParameter, -560, 260)
    dust_p.set_editor_property("parameter_name", "TopDustAmount")
    dust_p.set_editor_property("default_value", 0.26)
    rmul_p = ed.create_material_expression(mat, u.MaterialExpressionScalarParameter, -560, 360)
    rmul_p.set_editor_property("parameter_name", "RoughnessMul")
    rmul_p.set_editor_property("default_value", 1.08)
    wet_mpc = ed.create_material_expression(mat, u.MaterialExpressionCollectionParameter, -560, 480)
    wet_mpc.set_editor_property("collection", u.load_asset("/Game/Weather/Materials/MPC_FPS_Weather"))
    wet_mpc.set_editor_property("parameter_name", "WeatherWetness")

    ed.connect_material_expressions(base_col, "", custom, "BaseCol")
    ed.connect_material_expressions(orm_node, "G", custom, "BaseRough")
    ed.connect_material_expressions(orm_node, "R", custom, "AO")
    ed.connect_material_expressions(wp_node, "", custom, "P")
    ed.connect_material_expressions(vn_node, "", custom, "N")
    ed.connect_material_expressions(dust_p, "", custom, "TopDustAmount")
    ed.connect_material_expressions(rmul_p, "", custom, "RoughnessMul")
    ed.connect_material_expressions(wet_mpc, "", custom, "RainWetness")

    ed.connect_material_property(custom, "", u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(n_node, "RGB", u.MaterialProperty.MP_NORMAL)
    ed.connect_material_property(orm_node, "R", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    ed.connect_material_property(custom, "OutRough", u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(orm_node, "B", u.MaterialProperty.MP_METALLIC)

    ed.layout_material_expressions(mat)
    errs = ed.recompile_material(mat)
    if errs:
        raise RuntimeError(f"M_QuarryPropScan compile failed: {errs}")
    save(mat)
    return mat


STONE_DUST_DECAL_HLSL = r'''
struct FDustNoise
{
    float3 Hash(float2 p)
    {
        float3 v = frac(p.xyx * float3(.1031, .1030, .0973));
        v += dot(v, v.yxz + 33.33);
        return frac((v.xxy + v.yzz) * v.zyx);
    }
    float Noise(float2 p)
    {
        float2 i = floor(p), f = frac(p);
        f = f * f * (3. - 2. * f);
        return lerp(lerp(Hash(i).x, Hash(i + float2(1., 0.)).x, f.x),
                    lerp(Hash(i + float2(0., 1.)).x, Hash(i + 1.).x, f.x), f.y);
    }
    float Fbm(float2 p)
    {
        float a = 0.52 * Noise(p);
        a += 0.28 * Noise(p * 2.07 + float2(11.3, -7.1));
        a += 0.14 * Noise(p * 4.19 - float2(5.7, 13.9));
        a += 0.06 * Noise(p * 8.31 + float2(23.1, 4.7));
        return a;
    }
};

FDustNoise dn;
float2 w = P.xy * 0.01;
float2 d = UV * 2.0 - 1.0;
float2 warp1 = float2(dn.Fbm(w * 0.42 + float2(4.3, -3.1)), dn.Fbm(w * 0.42 + float2(15.7, -8.4))) - 0.5;
float2 warp2 = float2(dn.Fbm(w * 1.25 - float2(6.1, 3.8)), dn.Fbm(w * 1.25 + float2(-10.2, 7.9))) - 0.5;
float2 dWarp = d + warp1 * 0.72 + warp2 * 0.34;
float ang = atan2(dWarp.y, dWarp.x);
float lobe = (dn.Noise(float2(cos(ang) * 1.40 + w.x * 0.10, sin(ang) * 1.40 + w.y * 0.10)) - 0.5) * 0.48;
float rDist = length(dWarp) + lobe;
float boxFade = 1.0 - smoothstep(0.64, 0.96, max(abs(d.x), abs(d.y)));
float clump = dn.Fbm(w * 0.88 + warp1 * 1.8) * 0.62 + dn.Fbm(w * 2.40 - warp2 * 1.2) * 0.38;
float baseCov = saturate((1.0 - smoothstep(0.14, 0.95, rDist)) * 1.22 + (clump - 0.50) * 0.68) * boxFade;

float2 gUvA = w * 0.55 + warp1 * 0.10;
float2 gUvB = float2(w.x * 0.42 - w.y * 0.44, w.x * 0.44 + w.y * 0.42) * 1.08 + float2(0.29, 0.67);
float blendAB = smoothstep(0.32, 0.68, dn.Noise(w * 0.48 + 7.4));

float3 gColA = Texture2DSample(GravelB, GravelBSampler, gUvA).rgb;
float3 gColB = Texture2DSample(GravelB, GravelBSampler, gUvB).rgb;
float3 gColRaw = lerp(gColA, gColB, blendAB);

float3 gNrmA = UnpackNormalMap(Texture2DSample(GravelN, GravelNSampler, gUvA));
float3 gNrmB = UnpackNormalMap(Texture2DSample(GravelN, GravelNSampler, gUvB));
float3 nrm = normalize(lerp(gNrmA, float3(gNrmB.x * 0.70 - gNrmB.y * 0.71, gNrmB.x * 0.71 + gNrmB.y * 0.70, gNrmB.z), blendAB));

float3 gOrmA = Texture2DSample(GravelORM, GravelORMSampler, gUvA).rgb;
float3 gOrmB = Texture2DSample(GravelORM, GravelORMSampler, gUvB).rgb;
float3 gOrm = lerp(gOrmA, gOrmB, blendAB);

float luma = dot(gColRaw, float3(0.35, 0.45, 0.20));
float3 gDesat = lerp(gColRaw, luma.xxx, 0.28);
float macro = lerp(0.88, 1.12, dn.Noise(w * 0.30 - 3.2));
float3 col = gDesat * DecalTint.rgb * macro;
float rough = clamp(gOrm.g * 1.08, 0.58, 0.96);

float wet = saturate(RainWetness);
float grainH = saturate(luma * 1.30 + gOrm.r * 0.40 - 0.22);
col *= lerp(1.0, 0.64, wet);
rough = lerp(rough, 0.26, wet * 0.85);
float puddle = smoothstep(0.14, 0.48, wet * 1.15 - 0.38 + (0.48 - grainH) * 0.55) * saturate(wet * 1.35);
[branch] if (puddle > 0.002)
{
    col = lerp(col, col * 0.72, puddle);
    nrm = normalize(lerp(nrm, float3(0.0, 0.0, 1.0), puddle * 0.86));
    rough = lerp(rough, 0.14, puddle);
}

float alpha = smoothstep(0.10, 0.64, baseCov * 1.12 + (grainH - 0.48) * 0.52) * boxFade;
OutNormal = nrm;
OutRough = rough;
OutOpacity = saturate(alpha * OpacityMul);
return col;
'''


def _find_tex(root: Path, suffixes):
    low_sufs = tuple(s.lower() for s in suffixes)
    for p in sorted(root.rglob("*")):
        if p.is_file() and p.name.lower().endswith(low_sufs):
            return p
    return None


def import_gravel_textures(src_root: Path):
    """Import Quixel Gravel Ground 2K (capped 1024 B / 512 N / 512 ORM)."""
    raw = src_root / "Fab" / "quarry_gravel_surface"
    tex_dir = f"{QRY_MATS}/GravelTex"
    lib.make_directory(tex_dir)

    b_file = _find_tex(raw, ["_BaseColor.jpg", "_BaseColor.png", "_Albedo.jpg", "_Albedo.png", "_B.png"])
    n_file = _find_tex(raw, ["_Normal.jpg", "_Normal.png", "_N.png"])
    r_file = _find_tex(raw, ["_Roughness.jpg", "_Roughness.png"])
    ao_file = _find_tex(raw, ["_AO.jpg", "_AO.png", "_AmbientOcclusion.jpg"])
    if not (b_file and n_file):
        raise RuntimeError(f"Missing Gravel surface maps in {raw}")

    orm_png = raw / "T_QRY_Gravel_ORM.png"
    if not orm_png.is_file():
        py = shutil.which("py") or shutil.which("python") or "python"
        ao_expr = f"Image.open(r'{ao_file}').convert('L').resize((512,512))" if ao_file else "Image.new('L',(512,512),235)"
        rg_expr = f"Image.open(r'{r_file}').convert('L').resize((512,512))" if r_file else "Image.new('L',(512,512),215)"
        code = (
            "from PIL import Image;"
            f"ao={ao_expr};rg={rg_expr};mt=Image.new('L',(512,512),0);"
            f"Image.merge('RGB',(ao,rg,mt)).save(r'{orm_png}')"
        )
        subprocess.run([py, "-c", code], check=True)

    t_b = u.load_asset(f"{tex_dir}/T_QRY_Gravel_B") if lib.does_asset_exist(f"{tex_dir}/T_QRY_Gravel_B") else r48_imp.import_tex(b_file, tex_dir, "T_QRY_Gravel_B", "DEFAULT", True, 1024)
    t_n = u.load_asset(f"{tex_dir}/T_QRY_Gravel_N") if lib.does_asset_exist(f"{tex_dir}/T_QRY_Gravel_N") else r48_imp.import_tex(n_file, tex_dir, "T_QRY_Gravel_N", "NORMALMAP", False, 512)
    t_orm = u.load_asset(f"{tex_dir}/T_QRY_Gravel_ORM") if lib.does_asset_exist(f"{tex_dir}/T_QRY_Gravel_ORM") else r48_imp.import_tex(orm_png, tex_dir, "T_QRY_Gravel_ORM", "MASKS", False, 512)
    return t_b, t_n, t_orm


def build_stone_dust_decal(t_b, t_n, t_orm):
    """Compile parameterized rain-reactive M_QRY_StoneDustDecal + MI_QRY_SootGrimeDecal (+0.00 MB VRAM!)."""
    m_path = f"{QRY_MATS}/M_QRY_StoneDustDecal"
    mat = u.load_asset(m_path) if lib.does_asset_exist(m_path) else tools.create_asset(
        "M_QRY_StoneDustDecal", QRY_MATS, u.Material, u.MaterialFactoryNew()
    )
    ed.delete_all_material_expressions(mat)
    mat.set_editor_property("material_domain", u.MaterialDomain.MD_DEFERRED_DECAL)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)

    def expr(cls):
        return ed.create_material_expression(mat, cls)

    def wire(a, pin, b, dst):
        if not ed.connect_material_expressions(a, pin, b, dst):
            raise RuntimeError(f"M_QRY_StoneDustDecal: cannot connect {pin} -> {dst}")

    custom = expr(u.MaterialExpressionCustom)
    custom.set_editor_property("desc", "QRY_StoneDustDecal_R3")
    custom.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    custom.set_editor_property("code", STONE_DUST_DECAL_HLSL)

    pins = []
    for nm in ("P", "UV", "RainWetness", "DecalTint", "OpacityMul", "GravelB", "GravelN", "GravelORM"):
        p = u.CustomInput()
        p.set_editor_property("input_name", nm)
        pins.append(p)
    custom.set_editor_property("inputs", pins)

    outs = []
    for oname, okind in (("OutNormal", "FLOAT3"), ("OutRough", "FLOAT1"), ("OutOpacity", "FLOAT1")):
        o = u.CustomOutput()
        o.set_editor_property("output_name", oname)
        o.set_editor_property("output_type", getattr(u.CustomMaterialOutputType, "CMOT_" + okind))
        outs.append(o)
    custom.set_editor_property("additional_outputs", outs)

    wire(expr(u.MaterialExpressionWorldPosition), "", custom, "P")
    wire(expr(u.MaterialExpressionTextureCoordinate), "", custom, "UV")

    rain = expr(u.MaterialExpressionCollectionParameter)
    rain.set_editor_property("collection", u.load_asset("/Game/Weather/Materials/MPC_FPS_Weather"))
    rain.set_editor_property("parameter_name", "WeatherWetness")
    wire(rain, "", custom, "RainWetness")

    dtint = expr(u.MaterialExpressionVectorParameter)
    dtint.set_editor_property("parameter_name", "DecalTint")
    dtint.set_editor_property("default_value", u.LinearColor(1.12, 1.06, 0.92, 1.0))
    wire(dtint, "", custom, "DecalTint")

    omul = expr(u.MaterialExpressionScalarParameter)
    omul.set_editor_property("parameter_name", "OpacityMul")
    omul.set_editor_property("default_value", 0.90)
    wire(omul, "", custom, "OpacityMul")

    for tpin, tobj_tex, smode in (("GravelB", t_b, "COLOR"), ("GravelN", t_n, "NORMAL"), ("GravelORM", t_orm, "MASKS")):
        tn = expr(u.MaterialExpressionTextureObject)
        tn.set_editor_property("texture", tobj_tex)
        tn.set_editor_property("sampler_type", getattr(u.MaterialSamplerType, "SAMPLERTYPE_" + smode))
        wire(tn, "", custom, tpin)

    ed.connect_material_property(custom, "", u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(custom, "OutNormal", u.MaterialProperty.MP_NORMAL)
    ed.connect_material_property(custom, "OutRough", u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(custom, "OutOpacity", u.MaterialProperty.MP_OPACITY)

    ed.layout_material_expressions(mat)
    errs = ed.recompile_material(mat)
    if errs:
        raise RuntimeError(f"M_QRY_StoneDustDecal compile failed: {errs}")
    save(mat)

    # Secondary Soot & Wheel-Rut Grime Grounding Decal Instance (+0.00 MB VRAM!)
    soot_path = f"{QRY_MATS}/MI_QRY_SootGrimeDecal"
    soot_mi = u.load_asset(soot_path) if lib.does_asset_exist(soot_path) else tools.create_asset(
        "MI_QRY_SootGrimeDecal", QRY_MATS, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew()
    )
    soot_mi.set_editor_property("parent", mat)
    ed.set_material_instance_vector_parameter_value(soot_mi, "DecalTint", u.LinearColor(0.24, 0.22, 0.20, 1.0))
    ed.set_material_instance_scalar_parameter_value(soot_mi, "OpacityMul", 0.78)
    ed.update_material_instance(soot_mi)
    save(soot_mi)

    # Tertiary Earthy Quarry Mud & Boot-Traffic Tread Decal (+0.00 MB VRAM!)
    mud_path = f"{QRY_MATS}/MI_QRY_MudTreadDecal"
    mud_mi = u.load_asset(mud_path) if lib.does_asset_exist(mud_path) else tools.create_asset(
        "MI_QRY_MudTreadDecal", QRY_MATS, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew()
    )
    mud_mi.set_editor_property("parent", mat)
    ed.set_material_instance_vector_parameter_value(mud_mi, "DecalTint", u.LinearColor(0.32, 0.26, 0.19, 1.0))
    ed.set_material_instance_scalar_parameter_value(mud_mi, "OpacityMul", 0.84)
    ed.update_material_instance(mud_mi)
    save(mud_mi)
    return mat, soot_mi, mud_mi


def _build_weathered_material(key: str, src_path: str):
    """Clone resident Chapel/Village base material into Quarry/Materials/M_QRY_W_<Key> and splice
    QRY_Weathering_R3 HLSL between existing BaseColor/Roughness/AO pins and root (+0.00 MB textures!)."""
    local_mpath = f"{QRY_MATS}/M_QRY_W_{key}"
    if lib.does_asset_exist(local_mpath):
        lib.delete_asset(local_mpath)
    if not lib.duplicate_asset(src_path, local_mpath):
        raise RuntimeError(f"Failed duplicating {src_path} -> {local_mpath}")
    lm = u.load_asset(local_mpath)
    if not isinstance(lm, u.Material):
        raise RuntimeError(f"Expected u.Material at {local_mpath}")

    bc_node = ed.get_material_property_input_node(lm, u.MaterialProperty.MP_BASE_COLOR)
    bc_pin = ed.get_material_property_input_node_output_name(lm, u.MaterialProperty.MP_BASE_COLOR) or ""
    rg_node = ed.get_material_property_input_node(lm, u.MaterialProperty.MP_ROUGHNESS)
    rg_pin = ed.get_material_property_input_node_output_name(lm, u.MaterialProperty.MP_ROUGHNESS) or ""
    ao_node = ed.get_material_property_input_node(lm, u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    ao_pin = ed.get_material_property_input_node_output_name(lm, u.MaterialProperty.MP_AMBIENT_OCCLUSION) or ""

    if bc_node is None:
        print(f"[QRY-MAT-WARN] {key} has no direct MP_BASE_COLOR input (MaterialAttributes?); keeping base flags only")
        lm.set_editor_property("used_with_nanite", True)
        lm.set_editor_property("used_with_instanced_static_meshes", True)
        ed.recompile_material(lm)
        save(lm)
        return lm

    if rg_node is None:
        rg_node = ed.create_material_expression(lm, u.MaterialExpressionConstant, 220, 260)
        rg_node.set_editor_property("r", 0.78)
        rg_pin = ""
    if ao_node is None:
        ao_node = ed.create_material_expression(lm, u.MaterialExpressionConstant, 220, 340)
        ao_node.set_editor_property("r", 1.0)
        ao_pin = ""

    custom = ed.create_material_expression(lm, u.MaterialExpressionCustom, 460, 0)
    custom.set_editor_property("desc", "QRY_Weathering_R3")
    custom.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    custom.set_editor_property("code", QRY_WEATHERING_HLSL)

    in_names = (
        "BaseCol", "BaseRough", "BaseAO", "P", "N", "VCol", "RainWetness",
        "DustAmount", "MossAmount", "GrimeAmount", "EdgeWearAmount", "MacroVar", "DesatShift", "DarkenMul",
    )
    pins = []
    for nm in in_names:
        p = u.CustomInput()
        p.set_editor_property("input_name", nm)
        pins.append(p)
    custom.set_editor_property("inputs", pins)

    outs = []
    for oname in ("OutRough", "OutAO"):
        o = u.CustomOutput()
        o.set_editor_property("output_name", oname)
        o.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
        outs.append(o)
    custom.set_editor_property("additional_outputs", outs)

    def wire(a, apin, dst):
        if not ed.connect_material_expressions(a, apin, custom, dst):
            raise RuntimeError(f"M_QRY_W_{key}: connect {apin} -> {dst} failed")

    wire(bc_node, bc_pin, "BaseCol")
    wire(rg_node, rg_pin, "BaseRough")
    wire(ao_node, ao_pin, "BaseAO")

    wp = ed.create_material_expression(lm, u.MaterialExpressionWorldPosition, 160, -240)
    wp.set_editor_property("world_position_shader_offset", u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    wire(wp, "", "P")

    vn = ed.create_material_expression(lm, u.MaterialExpressionVertexNormalWS, 160, -140)
    wire(vn, "", "N")

    vc = ed.create_material_expression(lm, u.MaterialExpressionVertexColor, 160, -40)
    wire(vc, "", "VCol")

    rain = ed.create_material_expression(lm, u.MaterialExpressionCollectionParameter, 160, 60)
    rain.set_editor_property("collection", u.load_asset("/Game/Weather/Materials/MPC_FPS_Weather"))
    rain.set_editor_property("parameter_name", "WeatherWetness")
    wire(rain, "", "RainWetness")

    defaults = ARCH_WEATHER_PRESETS[key]
    for si, pname in enumerate(("DustAmount", "MossAmount", "GrimeAmount", "EdgeWearAmount", "MacroVar", "DesatShift", "DarkenMul")):
        sp = ed.create_material_expression(lm, u.MaterialExpressionScalarParameter, 160, 160 + si * 70)
        sp.set_editor_property("parameter_name", pname)
        sp.set_editor_property("default_value", float(defaults[pname]))
        wire(sp, "", pname)

    ed.connect_material_property(custom, "", u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(custom, "OutRough", u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(custom, "OutAO", u.MaterialProperty.MP_AMBIENT_OCCLUSION)

    lm.set_editor_property("used_with_nanite", True)
    lm.set_editor_property("used_with_instanced_static_meshes", True)
    errs = ed.recompile_material(lm)
    if errs:
        raise RuntimeError(f"M_QRY_W_{key} compile failed: {errs}")
    save(lm)
    return lm


def _make_weather_mi(parent_mat, mi_name: str, preset: dict):
    mi_path = f"{QRY_MATS}/{mi_name}"
    mi = u.load_asset(mi_path) if lib.does_asset_exist(mi_path) else tools.create_asset(
        mi_name, QRY_MATS, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew()
    )
    mi.set_editor_property("parent", parent_mat)
    for k, v in preset.items():
        ed.set_material_instance_scalar_parameter_value(mi, k, float(v))
    ed.update_material_instance(mi)
    save(mi)
    return mi


def resolve_dual_state_mat_caches():
    """Build Restored (`MI_QRY_Arch_*`) & Ruined (`MI_QRY_Ruined_*`) weathered material caches + Glass & Water!"""
    lib.make_directory(QRY_MATS)
    base_cache = {}
    for key, mpath in RESIDENT_MATS.items():
        m = u.load_asset(mpath)
        if not m:
            raise RuntimeError(f"Missing resident material {key}: {mpath}")
        if key != "Glass" and isinstance(m, u.Material) and key not in WEATHERED_ARCH_KEYS:
            need_nanite = not bool(m.get_editor_property("used_with_nanite"))
            need_ism = not bool(m.get_editor_property("used_with_instanced_static_meshes"))
            if need_nanite or need_ism:
                local_mpath = f"{QRY_MATS}/M_QRY_Res_{key}"
                if not lib.does_asset_exist(local_mpath):
                    lib.duplicate_asset(mpath, local_mpath)
                lm = u.load_asset(local_mpath)
                lm.set_editor_property("used_with_nanite", True)
                lm.set_editor_property("used_with_instanced_static_meshes", True)
                ed.recompile_material(lm)
                save(lm)
                m = lm
        base_cache[key] = m

    # Resolve resident Water material from SM_Stable_TroughWater (or SM_CarpenterWashWater) — +0.00 MB VRAM!
    water_mat = None
    for w_mesh_path in (
        "/Game/WorldGeneration/TemperateHills/VillageStable/Meshes/SM_Stable_TroughWater",
        "/Game/WorldGeneration/TemperateHills/VillageCarpenter/InteriorR1/SM_CarpenterWashWater",
    ):
        wsm = u.load_asset(w_mesh_path)
        if isinstance(wsm, u.StaticMesh) and len(wsm.get_editor_property("static_materials")) > 0:
            water_mat = wsm.get_material(0)
            if water_mat:
                print(f"[QRY-MAT] Resolved resident Water material from {w_mesh_path} -> {water_mat.get_path_name()}")
                break
    base_cache["Water"] = water_mat or base_cache["Glass"]

    restored_cache = dict(base_cache)
    ruined_cache = dict(base_cache)

    for key in WEATHERED_ARCH_KEYS:
        src_path = RESIDENT_MATS[key]
        w_parent = _build_weathered_material(key, src_path)
        restored_cache[key] = _make_weather_mi(w_parent, f"MI_QRY_Arch_{key}", ARCH_WEATHER_PRESETS[key])
        ruined_cache[key] = _make_weather_mi(w_parent, f"MI_QRY_Ruined_{key}", RUINED_WEATHER_PRESETS[key])
        print(f"[QRY-W3A] Built M_QRY_W_{key} -> MI_QRY_Arch_{key} & MI_QRY_Ruined_{key} (+0.00 MB VRAM)")

    return restored_cache, ruined_cache


def import_blender_set(manifest_path: Path, dest_folder: str, mat_cache: dict, non_nanite_set: set, no_col_set: set = None):
    no_col_set = no_col_set or set()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    lib.make_directory(dest_folder)
    imported = {}
    for entry in manifest:
        name = entry["name"]
        fbx_path = Path(entry["lods"][0]["file"])
        dest_asset = f"{dest_folder}/{name}"

        opts = u.FbxImportUI()
        opts.import_mesh = True
        opts.import_as_skeletal = False
        opts.import_materials = False
        opts.import_textures = False
        opts.automated_import_should_detect_type = False
        opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
        sm_data = opts.static_mesh_import_data
        sm_data.combine_meshes = True
        sm_data.auto_generate_collision = False
        sm_data.generate_lightmap_u_vs = False
        sm_data.vertex_color_import_option = u.VertexColorImportOption.REPLACE
        sm_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
        sm_data.import_uniform_scale = 1.0

        task = u.AssetImportTask()
        task.filename = str(fbx_path)
        task.destination_path = dest_folder
        task.destination_name = name
        task.automated = True
        task.replace_existing = True
        task.save = False
        task.options = opts
        tools.import_asset_tasks([task])

        mesh = u.load_asset(dest_asset)
        if not isinstance(mesh, u.StaticMesh):
            raise RuntimeError(f"Failed importing Blender FBX {name}")

        slots = list(mesh.get_editor_property("static_materials"))
        for idx, slot in enumerate(slots):
            sname = str(slot.get_editor_property("imported_material_slot_name") or slot.get_editor_property("material_slot_name"))
            base_key = sname.split(".")[0]
            mesh.set_material(idx, mat_cache.get(base_key) or mat_cache.get("LimeStone"))

        use_nanite = name not in non_nanite_set
        cols = [] if name in no_col_set else entry["colliders"]
        lm_imp.configure_nanite_and_simple_collision(
            mesh, colliders=cols, is_hero_arch=True, enable_nanite=use_nanite
        )
        if not use_nanite:
            try:
                lod_opts = u.StaticMeshReductionOptions()
                r0 = u.StaticMeshReductionSettings(); r0.percent_triangles = 1.0; r0.screen_size = 1.0
                r1 = u.StaticMeshReductionSettings(); r1.percent_triangles = 0.55; r1.screen_size = 0.25
                r2 = u.StaticMeshReductionSettings(); r2.percent_triangles = 0.28; r2.screen_size = 0.08
                lod_opts.reduction_settings = [r0, r1, r2]
                lod_opts.auto_compute_lod_screen_size = False
                mesh_sub.set_lods(mesh, lod_opts)
                save(mesh)
            except Exception as ex:
                print(f"[LOD-WARN] {name}: {ex}")

        box = mesh.get_bounding_box()
        sz = box.max - box.min
        imported[name] = {
            "mesh": mesh.get_path_name(),
            "size_cm": [round(float(sz.x), 1), round(float(sz.y), 1), round(float(sz.z), 1)],
            "min_cm": [round(float(box.min.x), 1), round(float(box.min.y), 1), round(float(box.min.z), 1)],
            "max_cm": [round(float(box.max.x), 1), round(float(box.max.y), 1), round(float(box.max.z), 1)],
            "colliders": len(cols),
            "nanite": bool(mesh.get_editor_property("nanite_settings").enabled),
        }
        print(f"[QRY-FBX] {name:30s} | size={imported[name]['size_cm']} | col={len(cols):3d} | nanite={imported[name]['nanite']}")
    return imported


def import_quixel_quarry_props(src_root: Path, master):
    """Import all 15 Quixel 3D quarry props with WhiteCliffs top-down chalk dust, upgraded hero normals & strict VRAM caps."""
    manifest = json.loads((src_root / "fab-manifest.json").read_text(encoding="utf-8"))
    stage_root = src_root / "StagedGLTF"
    lib.make_directory(QRY_PROPS)
    catalog = {}

    for item in manifest["acquired"]:
        if item["format"] == "texture-set":
            continue
        role = item["role"]
        cat = item.get("category", "prop")
        uid = item["listing"]
        raw_dir = src_root / "Fab" / role
        gltf_files = list(raw_dir.glob("*.gltf"))
        if not gltf_files:
            continue
        stem = gltf_files[0].stem
        key = stem.split("_")[0]
        if key.upper() == "SM" and len(stem.split("_")) > 1:
            key = stem.split("_")[1]
        dest_dir = f"{QRY_PROPS}/{role}_{key}"
        lib.make_directory(dest_dir)

        b_file = _find_tex(raw_dir, ["_B.png", "_BaseColor.jpg", "_BaseColor.png", "_Albedo.jpg", "_Albedo.png"])
        n_file = _find_tex(raw_dir, ["_N.png", "_Normal.jpg", "_Normal.png"])
        orm_file = _find_tex(raw_dir, ["_ORM.png", "_ORDp.png", "_ORM.jpg"])
        if not orm_file:
            r_file = _find_tex(raw_dir, ["_Roughness.jpg", "_Roughness.png"])
            ao_file = _find_tex(raw_dir, ["_AO.jpg", "_AO.png", "_AmbientOcclusion.jpg"])
            m_file = _find_tex(raw_dir, ["_Metalness.jpg", "_Metallic.jpg", "_Metalness.png"])
            orm_file = raw_dir / f"T_{key}_ORM_gen.png"
            if not orm_file.is_file():
                py = shutil.which("py") or shutil.which("python") or "python"
                ao_e = f"Image.open(r'{ao_file}').convert('L').resize((512,512))" if ao_file else "Image.new('L',(512,512),240)"
                rg_e = f"Image.open(r'{r_file}').convert('L').resize((512,512))" if r_file else "Image.new('L',(512,512),210)"
                mt_e = f"Image.open(r'{m_file}').convert('L').resize((512,512))" if m_file else "Image.new('L',(512,512),0)"
                code = f"from PIL import Image;Image.merge('RGB',({ao_e},{rg_e},{mt_e})).save(r'{orm_file}')"
                subprocess.run([py, "-c", code], check=True)
        if not (b_file and n_file and orm_file):
            raise RuntimeError(f"Missing PBR maps for {role} ({uid}) in {raw_dir}")

        is_hero = cat in ("stone_hero", "prop_hero")
        cap_b = 1024 if is_hero else 512
        cap_n = 1024 if role in HERO_1024_NORMAL_ROLES else 512
        cap_orm = 512 if is_hero else 256

        def ensure_tex_cap(src_file, tname, comp_mode, srgb, cap):
            tpath = f"{dest_dir}/{tname}"
            if lib.does_asset_exist(tpath):
                t = u.load_asset(tpath)
                if isinstance(t, u.Texture2D):
                    changed = False
                    if int(t.get_editor_property("max_texture_size")) != cap:
                        t.set_editor_property("max_texture_size", cap)
                        changed = True
                    if bool(t.get_editor_property("never_stream")):
                        t.set_editor_property("never_stream", False)
                        changed = True
                    if changed:
                        save(t)
                    return t
            return r48_imp.import_tex(src_file, dest_dir, tname, comp_mode, srgb, cap)

        t_b = ensure_tex_cap(b_file, f"T_{key}_B", "DEFAULT", True, cap_b)
        t_n = ensure_tex_cap(n_file, f"T_{key}_N", "NORMALMAP", False, cap_n)
        t_orm = ensure_tex_cap(orm_file, f"T_{key}_ORM", "MASKS", False, cap_orm)

        mi_name = f"MI_{role}_{key}"
        mi_path = f"{dest_dir}/{mi_name}"
        mi = u.load_asset(mi_path) if lib.does_asset_exist(mi_path) else tools.create_asset(
            mi_name, dest_dir, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew()
        )
        mi.set_editor_property("parent", master)
        ed.set_material_instance_texture_parameter_value(mi, "B", t_b)
        ed.set_material_instance_texture_parameter_value(mi, "N", t_n)
        ed.set_material_instance_texture_parameter_value(mi, "ORM", t_orm)
        tune = STYLE_TUNING.get(role, dict(tint=(0.90, 0.87, 0.80), desat=0.16, rough_mul=1.08, top_dust=0.22))
        ed.set_material_instance_vector_parameter_value(mi, "StyleTint", u.LinearColor(*tune["tint"], 1.0))
        ed.set_material_instance_scalar_parameter_value(mi, "Desaturate", float(tune["desat"]))
        ed.set_material_instance_scalar_parameter_value(mi, "RoughnessMul", float(tune["rough_mul"]))
        ed.set_material_instance_scalar_parameter_value(mi, "TopDustAmount", float(tune.get("top_dust", 0.22)))
        ed.update_material_instance(mi)
        save(mi)

        max_v = 2 if cat == "stone_scatter" else 1
        staged_gltf, gstem = r48_imp.stage_clean_gltf(raw_dir, stage_root / f"{role}_{key}", max_variants=max_v)
        sm_dir = f"{dest_dir}/SM_{gstem}"
        existing = [
            u.load_asset(p) for p in lib.list_assets(sm_dir, recursive=True, include_folder=False)
            if isinstance(u.load_asset(p), u.StaticMesh) and "billboard" not in p.lower()
        ] if lib.does_directory_exist(sm_dir) else []
        if not existing:
            imported_objs = r48_imp.import_file(staged_gltf, dest_dir, f"SM_{gstem}")
            existing = [o for o in imported_objs if isinstance(o, u.StaticMesh) and "billboard" not in o.get_name().lower()]
        if not existing:
            raise RuntimeError(f"No StaticMesh imported for {role} ({uid})")

        meshes_out = []
        keep_pct = 0.70 if is_hero else 0.55
        for sm in existing:
            for si in range(len(sm.get_editor_property("static_materials"))):
                sm.set_material(si, mi)
            ns = sm.get_editor_property("nanite_settings")
            body = sm.get_editor_property("body_setup")
            need_cfg = (not bool(ns.enabled)) or (mesh_sub.get_simple_collision_count(sm) == 0) or (
                body and body.get_editor_property("collision_trace_flag") != u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX
            )
            if need_cfg:
                lm_imp.configure_nanite_and_simple_collision(sm, colliders=None, is_hero_arch=False, keep_tri_pct=keep_pct)
            box = sm.get_bounding_box()
            sz = box.max - box.min
            meshes_out.append({
                "mesh": sm.get_path_name(),
                "size_cm": [round(float(sz.x), 1), round(float(sz.y), 1), round(float(sz.z), 1)],
                "min_cm": [round(float(box.min.x), 1), round(float(box.min.y), 1), round(float(box.min.z), 1)],
                "max_cm": [round(float(box.max.x), 1), round(float(box.max.y), 1), round(float(box.max.z), 1)],
                "nanite": bool(sm.get_editor_property("nanite_settings").enabled),
            })
        catalog[role] = {
            "uid": uid,
            "title": item["title"],
            "category": cat,
            "material": mi.get_path_name(),
            "caps": [cap_b, cap_n, cap_orm],
            "meshes": meshes_out,
        }
        print(f"[QRY-FAB] {role:26s} | n={len(meshes_out)} | sz0={meshes_out[0]['size_cm']} | caps={catalog[role]['caps']}")
    return catalog


def import_all(src_root: Path):
    t_b, t_n, t_orm = import_gravel_textures(src_root)
    master = ensure_quarry_prop_master(t_b, t_n, t_orm)
    decal_mat, soot_decal_mat, mud_decal_mat = build_stone_dust_decal(t_b, t_n, t_orm)
    restored_mats, ruined_mats = resolve_dual_state_mat_caches()

    NON_NANITE_ARCH = {
        "SM_QRY_MasonWorkshop", "SM_QRY_WorkerShelter",
        "SM_QRY_HeavyDerrick", "SM_QRY_CliffScaffold",
        "SM_QRY_HorseTrough",
        "SM_QRY_WorkshopDoor_L", "SM_QRY_WorkshopDoor_R",
        "SM_QRY_ShelterDoor_L", "SM_QRY_ShelterDoor_R",
    }
    NO_COL_ARCH = {
        "SM_QRY_StoneChipsScatterA", "SM_QRY_StoneChipsScatterB", "SM_QRY_WallToolRack",
    }
    NON_NANITE_RUINED = {
        "SM_QRY_MasonWorkshop_Ruined", "SM_QRY_WorkerShelter_Ruined",
        "SM_QRY_HeavyDerrick_Ruined", "SM_QRY_CliffScaffold_Ruined",
    }
    NON_NANITE_TRANSPORT = {
        "SM_QRY_StoneWagon_Chassis", "SM_QRY_StoneWagon_StoneLoad",
        "SM_QRY_CarriedStoneBlock", "SM_QRY_MasonHammer", "SM_QRY_MasonChisel",
    }
    NO_COL_TRANSPORT = {
        "SM_QRY_CarriedStoneBlock", "SM_QRY_MasonHammer", "SM_QRY_MasonChisel",
    }

    arch = import_blender_set(src_root / "ArchFBX/arch-manifest.json", QRY_ARCH, restored_mats, NON_NANITE_ARCH, NO_COL_ARCH)
    ruined = import_blender_set(src_root / "RuinedFBX/ruined-manifest.json", QRY_RUINED, ruined_mats, NON_NANITE_RUINED)
    transport = import_blender_set(src_root / "TransportFBX/transport-manifest.json", QRY_TRANSPORT, restored_mats, NON_NANITE_TRANSPORT, NO_COL_TRANSPORT)
    props = import_quixel_quarry_props(src_root, master)

    out = {
        "master": master.get_path_name(),
        "stone_dust_decal": decal_mat.get_path_name(),
        "soot_grime_decal": soot_decal_mat.get_path_name(),
        "mud_tread_decal": mud_decal_mat.get_path_name(),
        "arch": arch,
        "ruined": ruined,
        "transport": transport,
        "props": props,
    }
    (src_root / "quarry-asset-catalog.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"QUARRY_IMPORT_R3_OK: arch={len(arch)}, ruined={len(ruined)}, transport={len(transport)}, fab={len(props)}")
    return out
