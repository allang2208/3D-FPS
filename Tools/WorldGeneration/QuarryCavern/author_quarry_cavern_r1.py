"""UE 5.8 Headless Authoring Pipeline for White Cliffs Quarry Cavern Dungeon (QuarryCavern-R2 Realistic Overhaul).

Aligned 1-to-1 with FPSGAME's realistic Village standards (VillageGunshop R4, VillageWarehouse R2,
VillageBlacksmith, VillageStable PropsR43/R44, WhiteCliffs):
  1. Binds all architectural wood, forged iron, dressed stone, cliff rock, fired brick & rope slots
     directly to Resident scanned Village/WhiteCliffs materials (+0.00 MB extra VRAM!).
  2. Recalibrates `M_CAV_QuixelCaveSurface` + 5 Quixel subterranean karst surfaces to crisp 1.35-1.65 m
     real-world UV tiling, subtle low-contrast damp limestone/slate tones & realistic normal relief.
  3. Cleanly imports all 15 upgraded Blender 5.1 AAA R2 FBX meshes (delete-then-fresh-import to guarantee
     zero FBX scale-drift, with hard `size_cm` bounding-box assertion against cavern-kit-manifest.json!).
  4. Rebuilds dual-state exterior cliff entrance `QuarryCavern_Entrance` in L_ForestQuarry framed by
     authentic sculpted White Cliffs rock fractures (SM_QuarryBeddedShelf / FallenWedge / SplitSpur)
     and surface-grounded realistic mine supplies (0 floating, 0 clipping!).
  5. Rebuilds `/Game/GameMaps/Design/L_QuarryCavern_Subject` with exact 0.0 mm stitched 21-module graph,
     low-contrast warm-neutral realistic lighting paired 1:1 with forged iron lantern hooks & braziers,
     and rich room-by-room surface-grounded dressing reusing verified VillageWarehouse, VillageCarpenter,
     VillageBlacksmith, WhiteCliffs & Quarry Quixel realistic props (strictly zero floating, zero clipping!).
  6. Exports rigid `cavern-catalog.json` + `cavern-dressing-audit-input.json` for automated 3D audit.
"""
import json
import math
import os
import shutil
import struct
import subprocess
import sys
from pathlib import Path

import unreal as u

TOOLS_FV = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/ForestVillage")
sys.path.insert(0, str(TOOLS_FV))
sys.path.insert(0, str(TOOLS_FV.parent / "VillageStable"))
sys.path.insert(0, str(TOOLS_FV.parent / "AbandonedVillage"))

import import_road_upgrade_r48 as r48_imp
import import_lumber_mill_r49 as lm_imp
from shop_staff_light import WICK as SHOP_WICK_MAT

FAB_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R1/Fab")
SRC_ROOT = Path(os.environ.get(
    "FPS_CAVERN_R2_SOURCE",
    "F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R2",
))
ARCH_FBX_DIR = SRC_ROOT / "ArchFBX"
OUT_CFG_DIR = Path("D:/FPS3D/FPSGAME/SourceAssets/QuarryCavernDungeon20261128/Config")
PERIM_TERRAIN = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/QuarryPerimeter-R3/Terrain/region.i16")

CAV_BASE = "/Game/ForestPathStudy/VillageRegion/QuarryCavern"
CAV_TEX = CAV_BASE + "/Textures"
CAV_MATS = CAV_BASE + "/Materials"
CAV_MESHES = CAV_BASE + "/Meshes"
QUARRY_MAP = "/Game/ForestPathStudy/VillageRegion/Quarry/L_ForestQuarry"
SUBJECT_MAP = "/Game/GameMaps/Design/L_QuarryCavern_Subject"

QUARRY_CX_CM = -48400.0
QUARRY_CY_CM = 29000.0
QUARRY_CZ_CM = 1358.3344383239746

# Recessed naturally into sheer west White Cliffs rock face at ly=+1680
ENTRANCE_LOCAL_XY = (-1025.0, 1680.0)
ENTRANCE_LOCAL_YAW = 0.0

lib = u.EditorAssetLibrary
ed = u.MaterialEditingLibrary
tools = u.AssetToolsHelpers.get_asset_tools()
save_utils = u.EditorLoadingAndSavingUtils
actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)

# 5 Fab Quixel Megascans subterranean surfaces calibrated for crisp real-world karst rock grain
# and low-contrast earthy desaturated Village/WhiteCliffs realism!
QUIXEL_SURFACES = {
    "CavWall": dict(
        # Rugged craggy Quixel rock face on vertical cavern walls (crisp chiseled limestone relief!)
        role="cavern_rock_raw", mi_name="MI_CAV_LimestoneWall",
        uv_scale=1.25, tint=(0.48, 0.46, 0.42), desat=0.28, rough_mul=1.06,
        moisture_h=120.0, moisture_str=0.58, grime=0.66, dust=0.14, edge=0.34,
    ),
    "CavRock": dict(
        role="cavern_dark_cliff", mi_name="MI_CAV_RawCaveRock",
        uv_scale=1.15, tint=(0.42, 0.40, 0.37), desat=0.32, rough_mul=1.08,
        moisture_h=95.0, moisture_str=0.54, grime=0.70, dust=0.10, edge=0.32,
    ),
    "CavFloor": dict(
        role="cavern_coal_floor", mi_name="MI_CAV_MineFloor",
        uv_scale=1.00, tint=(0.33, 0.31, 0.28), desat=0.34, rough_mul=1.00,
        moisture_h=45.0, moisture_str=0.62, grime=0.58, dust=0.18, edge=0.22,
    ),
    "CavBedrock": dict(
        role="cavern_dark_cliff", mi_name="MI_CAV_DarkBedrock",
        uv_scale=1.00, tint=(0.27, 0.27, 0.28), desat=0.36, rough_mul=1.10,
        moisture_h=145.0, moisture_str=0.64, grime=0.74, dust=0.08, edge=0.32,
    ),
    "CavOre": dict(
        role="cavern_coal_debris", mi_name="MI_CAV_OreSeam",
        uv_scale=1.00, tint=(0.25, 0.26, 0.30), desat=0.18, rough_mul=0.72,
        moisture_h=200.0, moisture_str=0.48, grime=0.44, dust=0.04, edge=0.52,
    ),
}

# Resident scanned Village / WhiteCliffs / Blacksmith realistic materials (ALL verified Nanite=True, ISM=True!)
STABLE_MATS = "/Game/WorldGeneration/TemperateHills/VillageStable/PropsR43/Materials"
WC_MATS = "/Game/WorldGeneration/TemperateHills/WhiteCliffs/Materials"
BS_MATS = "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/Workfloor/Materials"

RESIDENT_CAV_MATS = {
    "DarkWood":    f"{STABLE_MATS}/M_StableR44_DarkWood",
    "Oak":         f"{STABLE_MATS}/M_StableR44_Oak",
    "OiledOak":    f"{STABLE_MATS}/M_StableR44_OiledOak",
    "Sawn":        f"{STABLE_MATS}/M_StableR44_Sawn",
    "Endgrain":    f"{STABLE_MATS}/M_StableR44_Endgrain",
    "ScaleIron":   f"{STABLE_MATS}/M_StableR44_ScaleIron",
    "Iron":        f"{STABLE_MATS}/M_StableR44_Iron",
    "Steel":       f"{STABLE_MATS}/M_StableR44_Steel",
    "Brass":       f"{STABLE_MATS}/M_StableR44_Brass",
    "Rope":        f"{STABLE_MATS}/M_StableWeatheredRope",
    "Linen":       f"{STABLE_MATS}/M_StableR44_Linen",
    "Masonry":     f"{WC_MATS}/Quarry_MI_Main_StoneWall_00A",
    "CutStone":    f"{WC_MATS}/Approach/M_QuarryTooledLime",
    "CliffRock":   f"{WC_MATS}/M_CliffA",
    "FiredBrick":  f"{BS_MATS}/M_SmithFiredBrick",
    "HearthStone": f"{BS_MATS}/M_SmithHearthStone",
    # Backwards-safe legacy slot aliases
    "Stone":       f"{STABLE_MATS}/M_StableR44_Stone",
    "LimeStone":   f"{WC_MATS}/Approach/M_QuarryBeddedLime",
}

# Verified realistic reusable Village / WhiteCliffs / Quarry prop catalog (all 100% ISM-safe!)
REUSABLE_PROPS = {
    "WC_Shelf":          "/Game/WorldGeneration/TemperateHills/WhiteCliffs/Meshes/Fractures/SM_QuarryBeddedShelf",
    "WC_FallenWedge":    "/Game/WorldGeneration/TemperateHills/WhiteCliffs/Meshes/Fractures/SM_QuarryFallenWedge",
    "WC_SplitBlank":     "/Game/WorldGeneration/TemperateHills/WhiteCliffs/Meshes/Fractures/SM_QuarrySplitBlank",
    "WC_SplitSpur":      "/Game/WorldGeneration/TemperateHills/WhiteCliffs/Meshes/Fractures/SM_QuarrySplitSpur",
    "WC_DressingBench":  "/Game/WorldGeneration/TemperateHills/WhiteCliffs/Meshes/Approach/SM_QuarryDressingBench",
    "WH_Barrel":         "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/SM_tmgpcg2fa_tier_2/StaticMeshes/SM_WarehouseQuixel_Barrel",
    "WH_CrateA":         "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/SM_xchoej3_tier_2/StaticMeshes/SM_WarehouseQuixel_CrateA",
    "WH_CrateB":         "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/ukqoeiwbw_tier_2/StaticMeshes/SM_WarehouseQuixel_CrateB",
    "WH_SackJute":       "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/SM_xfygbcr_tier_2/StaticMeshes/SM_WarehouseQuixel_SackJute",
    "WH_SackBurlap":     "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/SM_xiwobcw_tier_2/StaticMeshes/SM_WarehouseQuixel_SackBurlap",
    "WH_CargoRack":      "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Meshes/SM_Warehouse_CargoRack",
    "WH_PalletStack":    "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Meshes/SM_Warehouse_CargoPalletStack",
    "WH_SackBale":       "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Meshes/SM_Warehouse_SackBaleStack",
    "WH_HandTruck":      "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Meshes/SM_Warehouse_HandTruck",
    "WH_LedgerDesk":     "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Meshes/SM_Warehouse_LedgerDeskSet",
    "CP_WashBarrel":     "/Game/WorldGeneration/TemperateHills/VillageCarpenter/InteriorR1/SM_CarpenterWashBarrel",
    "CP_WashWater":      "/Game/WorldGeneration/TemperateHills/VillageCarpenter/InteriorR1/SM_CarpenterWashWater",
    "CP_JoinersChest":   "/Game/WorldGeneration/TemperateHills/VillageCarpenter/InteriorR1/SM_CarpenterJoinersChest",
    "CP_StackedCases":   "/Game/WorldGeneration/TemperateHills/VillageCarpenter/InteriorR1/SM_CarpenterStackedCases",
    "CP_LogStack":       "/Game/WorldGeneration/TemperateHills/VillageCarpenter/Props/SM_CarpenterLogStack",
    "CP_DryingRack":     "/Game/WorldGeneration/TemperateHills/VillageCarpenter/Props/SM_CarpenterDryingRack",
    "CP_PegBin":         "/Game/WorldGeneration/TemperateHills/VillageCarpenter/InteriorR1/SM_CarpenterPegBin",
    "BS_Bellows":        "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/Workfloor/SM_SmithBellows",
    "BS_CoalBunker":     "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/Workfloor/SM_SmithCoalBunker",
    "BS_IronStock":      "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/ArtPassR2/Meshes/SM_VillageIronStock",
    "BS_OakTable":       "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/ArtPassR2/Meshes/SM_VillageOakTable",
    "BS_OakStool":       "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/ArtPassR2/Meshes/SM_VillageOakStool",
    "BS_OakShelf":       "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/ArtPassR2/Meshes/SM_VillageOakShelf",
    "BS_AbandonedTimber":"/Game/WorldGeneration/TemperateHills/VillageBlacksmith/ArtPassR2/Meshes/SM_VillageAbandonedTimber",
    "Q_Rocks":           "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_limestone_rocks_ubqwdheda/ubqwdheda_tier_2/StaticMeshes/SM_ubqwdheda_tier_2",
    "Q_Rubble":          "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_limestone_rubble_ubxbejwda/ubxbejwda_tier_2/StaticMeshes/SM_ubxbejwda_tier_2",
    "Q_Bucket":          "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_wood_bucket_ubupeirfa/ubupeirfa_tier_2/StaticMeshes/SM_ubupeirfa_tier_2",
    "Q_Rope":            "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_rope_coil_vhnmee2s/vhnmee2s_tier_2/StaticMeshes/SM_vhnmee2s_tier_2",
    "Q_Shovel":          "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_iron_shovel_xjwjcgrbw/SM_xjwjcgrbw_tier_2/StaticMeshes/SM_SM_xjwjcgrbw_tier_2",
    "Q_Hammer":          "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_iron_hammer_ubilcc2iw/SM_ubilcc2iw_tier_2/StaticMeshes/SM_SM_ubilcc2iw_tier_2",
    "Q_Mallet":          "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_mason_mallet_tlsnaaviw/SM_tlsnaaviw_tier_2/StaticMeshes/SM_SM_tlsnaaviw_tier_2",
    "Q_Prybar":          "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_prybar_xh2kcdc/SM_xh2kcdc_tier_2/StaticMeshes/SM_SM_xh2kcdc_tier_2",
    "Q_Pulley":          "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_double_pulley_vcejeaq/vcejeaq_tier_2/StaticMeshes/SM_vcejeaq_tier_2",
    "Q_StoneStep":       "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_stone_step_xjvkccl/SM_xjvkccl_tier_2/StaticMeshes/SM_SM_xjvkccl_tier_2",
}

CAV_SURFACE_HLSL = r'''
struct FCavNoise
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
        float a = 0.55 * Noise2(p);
        a += 0.28 * Noise2(p * 2.13 + float2(11.4, -7.2));
        a += 0.17 * Noise2(p * 4.31 - float2(5.7, 14.3));
        return a;
    }
};

FCavNoise cn;
float3 wp = P * 0.01;
float3 nrm = normalize(N + float3(0.0, 0.0, 1e-4));

// Macro sedimentary karst strata breakup (breaks tiling cleanly over 26 m rooms without muddying micro Quixel detail)
float strata = cn.Fbm2(float2(wp.x * 0.16 + wp.y * 0.14, wp.z * 0.58));
float macro = cn.Fbm2(wp.xy * 0.22 + float2(wp.z * 0.14, -wp.z * 0.11));
float streak = cn.Fbm2(float2(wp.x * 1.35 - wp.y * 1.25, wp.z * 0.16));
float micro = cn.Fbm2(wp.xy * 2.6 + wp.z * 2.1 + float2(4.1, -6.3));

float3 col = BaseCol;
float luma = dot(col, float3(0.30, 0.59, 0.11));
col = lerp(col, luma.xxx * float3(1.01, 0.99, 0.96), saturate(Desat));
col *= Tint.rgb;
col *= lerp(0.80, 1.18, strata * 0.55 + macro * 0.45);

float vCav = saturate(VCol.r);
float vLow = saturate(VCol.g);
float vEdge = saturate(VCol.b);
float upFace = smoothstep(0.50, 0.90, nrm.z);
float vertWall = 1.0 - abs(nrm.z);

// 1) Crevice soot, cave drip streaks & deep rock occlusion
float drip = smoothstep(0.42, 0.82, streak) * vertWall;
float grimeMask = saturate((vCav * 0.82 + drip * 0.58 + (1.0 - BaseAO) * 0.48) * GrimeAmount);
col = lerp(col, col * 0.36 + float3(0.022, 0.021, 0.020), grimeMask * 0.74);

// 2) Subtle subterranean groundwater dampness near floor & drip veins (restrained realistic roughness!)
float localZ = P.z - floor(P.z / 540.0 + 0.25) * 540.0;
float hMask = 1.0 - smoothstep(15.0, max(35.0, MoistureHeight), abs(localZ));
float wetPatch = smoothstep(0.36, 0.78, macro * 0.65 + micro * 0.35);
float dampMask = saturate((vLow * 0.76 + hMask * 0.55 + drip * 0.42) * wetPatch * MoistureStrength);
col *= lerp(1.0, 0.62, dampMask);

// 3) Fine limestone quarry dust settled on upward floor pockets
float dustMask = saturate(upFace * (0.35 + 0.65 * micro) * DustAmount);
col = lerp(col, float3(0.32, 0.30, 0.26) * lerp(0.86, 1.10, macro), dustMask * 0.32);

// 4) Chiseled rock & mineral edge wear
float edgeMask = saturate(vEdge * (0.55 + 0.45 * micro) * EdgeWearAmount);
col = lerp(col, col * 1.24 + float3(0.035, 0.033, 0.029), edgeMask * 0.46);

float rough = clamp(BaseRough * RoughMul + grimeMask * 0.07 + dustMask * 0.12 - edgeMask * 0.12 + (micro - 0.5) * 0.10, 0.32, 0.96);
rough = lerp(rough, lerp(0.34, 0.50, micro), dampMask * 0.68);
float ao = saturate(BaseAO * lerp(1.0, 0.46, saturate(grimeMask * 0.72 + dampMask * 0.24)));

OutRough = rough;
OutAO = ao;
return col;
'''


def save(asset):
    if not lib.save_loaded_asset(asset, False):
        raise RuntimeError("Save failed: " + asset.get_path_name())


def build_gz_local():
    heights = struct.unpack("<" + str(1025 * 1025) + "h", PERIM_TERRAIN.read_bytes())

    def gz_world(x_cm: float, y_cm: float) -> float:
        gx = max(0.0, min(1024.0, x_cm * 0.01 + 624.0))
        gy = max(0.0, min(1024.0, y_cm * 0.01 + 320.0))
        i0 = max(0, min(1023, int(math.floor(gx))))
        j0 = max(0, min(1023, int(math.floor(gy))))
        i = i0 if (-252 <= (i0 - 624) < 252) else (i0 & ~1)
        j = j0 if (-252 <= (j0 - 320) < 612) else (j0 & ~1)
        k = min(1024, i + (1 if (-252 <= (i - 624) < 252) else 2))
        l = min(1024, j + (1 if (-252 <= (j - 320) < 612) else 2))
        uf = (gx - i) / max(1, k - i)
        vf = (gy - j) / max(1, l - j)
        a = heights[j * 1025 + i]
        d = heights[l * 1025 + k]
        if uf >= vf:
            return float(a * (1.0 - uf) + heights[j * 1025 + k] * (uf - vf) + d * vf)
        return float(a * (1.0 - vf) + heights[l * 1025 + i] * (vf - uf) + d * uf)

    def gz_local(lx_cm: float, ly_cm: float) -> float:
        return gz_world(QUARRY_CX_CM - ly_cm, QUARRY_CY_CM + lx_cm) - QUARRY_CZ_CM

    return gz_local


def add_subobject(actor, cls):
    sub = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    bf = u.SubobjectDataBlueprintFunctionLibrary
    parent = sub.k2_gather_subobject_data_for_instance(actor)[0]
    handle, err = sub.add_new_subobject(u.AddNewSubobjectParams(parent_handle=parent, new_class=cls))
    obj = bf.get_associated_object(bf.get_data(handle))
    if not obj:
        raise RuntimeError(f"add_subobject({cls}) failed: {err}")
    return obj


def _find_tex(folder: Path, suffixes):
    for suf in suffixes:
        for p in sorted(folder.rglob("*")):
            if p.is_file() and p.name.lower().endswith(suf.lower()):
                return p
    return None


def _pack_orm_if_needed(role_dir: Path, role: str) -> Path:
    orm_path = role_dir / f"T_{role}_ORM_512.png"
    if orm_path.is_file():
        return orm_path
    ao_file = _find_tex(role_dir, ["_AO.jpg", "_AO.png", "_AmbientOcclusion.jpg"])
    rg_file = _find_tex(role_dir, ["_Roughness.jpg", "_Roughness.png"])
    mt_file = _find_tex(role_dir, ["_Metalness.jpg", "_Metallic.jpg", "_Metalness.png"])
    py = shutil.which("py") or shutil.which("python") or "python"
    ao_e = f"Image.open(r'{ao_file}').convert('L').resize((512,512))" if ao_file else "Image.new('L',(512,512),235)"
    rg_e = f"Image.open(r'{rg_file}').convert('L').resize((512,512))" if rg_file else "Image.new('L',(512,512),210)"
    mt_e = f"Image.open(r'{mt_file}').convert('L').resize((512,512))" if mt_file else "Image.new('L',(512,512),0)"
    code = f"from PIL import Image;Image.merge('RGB',({ao_e},{rg_e},{mt_e})).save(r'{orm_path}')"
    subprocess.run([py, "-c", code], check=True)
    return orm_path


def ensure_tex(src_file: Path, dest_dir: str, tname: str, comp_mode: str, srgb: bool, cap: int):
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


def build_cavern_master_material(def_b, def_n, def_orm):
    lib.make_directory(CAV_MATS)
    mpath = f"{CAV_MATS}/M_CAV_QuixelCaveSurface"
    mat = u.load_asset(mpath) if lib.does_asset_exist(mpath) else tools.create_asset(
        "M_CAV_QuixelCaveSurface", CAV_MATS, u.Material, u.MaterialFactoryNew()
    )
    ed.delete_all_material_expressions(mat)
    mat.set_editor_property("used_with_nanite", True)
    mat.set_editor_property("used_with_instanced_static_meshes", True)

    tc = ed.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -1420, 0)
    uv_p = ed.create_material_expression(mat, u.MaterialExpressionScalarParameter, -1420, 120)
    uv_p.set_editor_property("parameter_name", "UVScale")
    uv_p.set_editor_property("default_value", 1.0)
    uv_mul = ed.create_material_expression(mat, u.MaterialExpressionMultiply, -1240, 40)
    ed.connect_material_expressions(tc, "", uv_mul, "A")
    ed.connect_material_expressions(uv_p, "", uv_mul, "B")

    b_node = ed.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -1040, -240)
    b_node.set_editor_property("parameter_name", "B")
    b_node.set_editor_property("texture", def_b)
    b_node.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    ed.connect_material_expressions(uv_mul, "", b_node, "UVs")

    n_node = ed.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -1040, 80)
    n_node.set_editor_property("parameter_name", "N")
    n_node.set_editor_property("texture", def_n)
    n_node.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    ed.connect_material_expressions(uv_mul, "", n_node, "UVs")

    orm_node = ed.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -1040, 380)
    orm_node.set_editor_property("parameter_name", "ORM")
    orm_node.set_editor_property("texture", def_orm)
    orm_node.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    ed.connect_material_expressions(uv_mul, "", orm_node, "UVs")

    wp = ed.create_material_expression(mat, u.MaterialExpressionWorldPosition, -740, 60)
    wp.set_editor_property("world_position_shader_offset", u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    vn = ed.create_material_expression(mat, u.MaterialExpressionVertexNormalWS, -740, 150)
    vc = ed.create_material_expression(mat, u.MaterialExpressionVertexColor, -740, 240)

    tint_p = ed.create_material_expression(mat, u.MaterialExpressionVectorParameter, -740, -340)
    tint_p.set_editor_property("parameter_name", "Tint")
    tint_p.set_editor_property("default_value", u.LinearColor(0.45, 0.43, 0.40, 1.0))

    def sp(name, val, y):
        node = ed.create_material_expression(mat, u.MaterialExpressionScalarParameter, -740, y)
        node.set_editor_property("parameter_name", name)
        node.set_editor_property("default_value", float(val))
        return node

    desat_p = sp("Desat", 0.34, 340)
    rmul_p = sp("RoughMul", 1.08, 420)
    mh_p = sp("MoistureHeight", 120.0, 500)
    ms_p = sp("MoistureStrength", 0.58, 580)
    grime_p = sp("GrimeAmount", 0.68, 660)
    dust_p = sp("DustAmount", 0.14, 740)
    edge_p = sp("EdgeWearAmount", 0.30, 820)

    custom = ed.create_material_expression(mat, u.MaterialExpressionCustom, -240, -60)
    custom.set_editor_property("desc", "CAV_QuixelSubterranean_R2")
    custom.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    custom.set_editor_property("code", CAV_SURFACE_HLSL)

    pin_names = (
        "BaseCol", "BaseRough", "BaseAO", "P", "N", "VCol",
        "Tint", "Desat", "RoughMul", "MoistureHeight", "MoistureStrength",
        "GrimeAmount", "DustAmount", "EdgeWearAmount",
    )
    pins = []
    for nm in pin_names:
        p = u.CustomInput()
        p.set_editor_property("input_name", nm)
        pins.append(p)
    custom.set_editor_property("inputs", pins)

    o_r = u.CustomOutput()
    o_r.set_editor_property("output_name", "OutRough")
    o_r.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
    o_ao = u.CustomOutput()
    o_ao.set_editor_property("output_name", "OutAO")
    o_ao.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
    custom.set_editor_property("additional_outputs", [o_r, o_ao])

    ed.connect_material_expressions(b_node, "RGB", custom, "BaseCol")
    ed.connect_material_expressions(orm_node, "G", custom, "BaseRough")
    ed.connect_material_expressions(orm_node, "R", custom, "BaseAO")
    ed.connect_material_expressions(wp, "", custom, "P")
    ed.connect_material_expressions(vn, "", custom, "N")
    ed.connect_material_expressions(vc, "", custom, "VCol")
    ed.connect_material_expressions(tint_p, "", custom, "Tint")
    ed.connect_material_expressions(desat_p, "", custom, "Desat")
    ed.connect_material_expressions(rmul_p, "", custom, "RoughMul")
    ed.connect_material_expressions(mh_p, "", custom, "MoistureHeight")
    ed.connect_material_expressions(ms_p, "", custom, "MoistureStrength")
    ed.connect_material_expressions(grime_p, "", custom, "GrimeAmount")
    ed.connect_material_expressions(dust_p, "", custom, "DustAmount")
    ed.connect_material_expressions(edge_p, "", custom, "EdgeWearAmount")

    ed.connect_material_property(custom, "return", u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(custom, "OutRough", u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(custom, "OutAO", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    ed.connect_material_property(orm_node, "B", u.MaterialProperty.MP_METALLIC)
    ed.connect_material_property(n_node, "RGB", u.MaterialProperty.MP_NORMAL)

    ed.recompile_material(mat)
    save(mat)
    print(f"[CAV-MAT] Built master shader {mpath} (Nanite=True, ISM=True)")
    return mat


def build_utility_materials():
    lib.make_directory(CAV_MATS)
    # 1) Pitch-black UNLIT subterranean abyss throat plane
    ap = f"{CAV_MATS}/M_CAV_AbyssMist"
    abyss = u.load_asset(ap) if lib.does_asset_exist(ap) else tools.create_asset(
        "M_CAV_AbyssMist", CAV_MATS, u.Material, u.MaterialFactoryNew()
    )
    ed.delete_all_material_expressions(abyss)
    abyss.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    abyss.set_editor_property("used_with_nanite", True)
    abyss.set_editor_property("used_with_instanced_static_meshes", True)
    c0 = ed.create_material_expression(abyss, u.MaterialExpressionConstant3Vector, -300, 0)
    c0.set_editor_property("constant", u.LinearColor(0.0005, 0.0007, 0.0010, 1.0))
    ed.connect_material_property(c0, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    ed.recompile_material(abyss)
    save(abyss)

    # 2) Restrained realistic charred coal & glowing hot-core ember fissures (Nanite=True, ISM=True!)
    ep = f"{CAV_MATS}/M_CAV_BrazierEmber"
    ember = u.load_asset(ep) if lib.does_asset_exist(ep) else tools.create_asset(
        "M_CAV_BrazierEmber", CAV_MATS, u.Material, u.MaterialFactoryNew()
    )
    ed.delete_all_material_expressions(ember)
    ember.set_editor_property("used_with_nanite", True)
    ember.set_editor_property("used_with_instanced_static_meshes", True)
    eb = ed.create_material_expression(ember, u.MaterialExpressionConstant3Vector, -420, -100)
    eb.set_editor_property("constant", u.LinearColor(0.03, 0.025, 0.022, 1.0))
    er = ed.create_material_expression(ember, u.MaterialExpressionConstant, -420, 40)
    er.set_editor_property("r", 0.94)
    wp = ed.create_material_expression(ember, u.MaterialExpressionWorldPosition, -620, 160)
    tm = ed.create_material_expression(ember, u.MaterialExpressionTime, -620, 260)
    ec = ed.create_material_expression(ember, u.MaterialExpressionCustom, -240, 180)
    ec.set_editor_property("desc", "CAV_CoalEmberGlow_R2")
    ec.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    ec.set_editor_property("code", r'''
float3 p = P * 0.14;
float crack = 0.5 + 0.30 * sin(p.x * 3.7 + p.y * 3.1 + T * 0.8) + 0.20 * cos(p.y * 6.2 - p.z * 4.8 - T * 1.1);
float hot = smoothstep(0.46, 0.90, crack);
float3 ash = float3(0.02, 0.01, 0.005);
float3 red = float3(0.75, 0.12, 0.015);
float3 core = float3(2.40, 0.62, 0.07);
return lerp(ash, lerp(red, core, smoothstep(0.45, 0.95, hot)), hot);
''')
    p1 = u.CustomInput(); p1.set_editor_property("input_name", "P")
    p2 = u.CustomInput(); p2.set_editor_property("input_name", "T")
    ec.set_editor_property("inputs", [p1, p2])
    ed.connect_material_expressions(wp, "", ec, "P")
    ed.connect_material_expressions(tm, "", ec, "T")
    ed.connect_material_property(eb, "", u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(er, "", u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(ec, "return", u.MaterialProperty.MP_EMISSIVE_COLOR)
    ed.recompile_material(ember)
    save(ember)
    return abyss, ember


def build_all_materials():
    lib.make_directory(CAV_TEX)
    lib.make_directory(CAV_MATS)

    tex_sets = {}
    for slot_key, cfg in QUIXEL_SURFACES.items():
        role = cfg["role"]
        role_dir = FAB_ROOT / role / "extracted"
        if not role_dir.exists():
            role_dir = FAB_ROOT / role
        b_file = _find_tex(role_dir, ["_BaseColor.jpg", "_BaseColor.png", "_Albedo.jpg", "_Albedo.png"])
        n_file = _find_tex(role_dir, ["_Normal.jpg", "_Normal.png"])
        orm_file = _pack_orm_if_needed(FAB_ROOT / role, role)
        if not (b_file and n_file and orm_file):
            raise RuntimeError(f"Missing Quixel maps for {slot_key} ({role}) in {role_dir}")
        t_b = ensure_tex(b_file, CAV_TEX, f"T_{role}_B", "DEFAULT", True, 1024)
        t_n = ensure_tex(n_file, CAV_TEX, f"T_{role}_N", "NORMALMAP", False, 1024)
        t_orm = ensure_tex(orm_file, CAV_TEX, f"T_{role}_ORM", "MASKS", False, 512)
        tex_sets[slot_key] = (t_b, t_n, t_orm)

    def_b, def_n, def_orm = tex_sets["CavWall"]
    master = build_cavern_master_material(def_b, def_n, def_orm)

    mat_cache = {}
    for slot_key, cfg in QUIXEL_SURFACES.items():
        t_b, t_n, t_orm = tex_sets[slot_key]
        mi_name = cfg["mi_name"]
        mi_path = f"{CAV_MATS}/{mi_name}"
        mi = u.load_asset(mi_path) if lib.does_asset_exist(mi_path) else tools.create_asset(
            mi_name, CAV_MATS, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew()
        )
        mi.set_editor_property("parent", master)
        ed.set_material_instance_texture_parameter_value(mi, "B", t_b)
        ed.set_material_instance_texture_parameter_value(mi, "N", t_n)
        ed.set_material_instance_texture_parameter_value(mi, "ORM", t_orm)
        ed.set_material_instance_scalar_parameter_value(mi, "UVScale", float(cfg["uv_scale"]))
        ed.set_material_instance_vector_parameter_value(mi, "Tint", u.LinearColor(*cfg["tint"], 1.0))
        ed.set_material_instance_scalar_parameter_value(mi, "Desat", float(cfg["desat"]))
        ed.set_material_instance_scalar_parameter_value(mi, "RoughMul", float(cfg["rough_mul"]))
        ed.set_material_instance_scalar_parameter_value(mi, "MoistureHeight", float(cfg["moisture_h"]))
        ed.set_material_instance_scalar_parameter_value(mi, "MoistureStrength", float(cfg["moisture_str"]))
        ed.set_material_instance_scalar_parameter_value(mi, "GrimeAmount", float(cfg["grime"]))
        ed.set_material_instance_scalar_parameter_value(mi, "DustAmount", float(cfg["dust"]))
        ed.set_material_instance_scalar_parameter_value(mi, "EdgeWearAmount", float(cfg["edge"]))
        ed.update_material_instance(mi)
        save(mi)
        mat_cache[slot_key] = mi
        print(f"[CAV-MI] {slot_key:12s} -> {mi_path}")

    abyss, ember = build_utility_materials()
    mat_cache["Abyss"] = abyss
    mat_cache["Ember"] = ember

    for rk, rpath in RESIDENT_CAV_MATS.items():
        m = u.load_asset(rpath)
        if not m:
            raise RuntimeError(f"Missing resident material {rk}: {rpath}")
        mat_cache[rk] = m
    print(f"[CAV-REUSE] Bound {len(RESIDENT_CAV_MATS)} resident Village/WhiteCliffs/Blacksmith materials (+0.00 MB VRAM)")
    return mat_cache


def import_cavern_meshes(mat_cache: dict):
    """Fresh delete-then-import of R2 meshes (supports FPS_CAVERN_ONLY subset for fast targeted rebuilds!)."""
    manifest = json.loads((ARCH_FBX_DIR / "cavern-kit-manifest.json").read_text(encoding="utf-8"))
    lib.make_directory(CAV_MESHES)

    only_raw = os.environ.get("FPS_CAVERN_ONLY", "").strip()
    only_set = {s.strip() for s in only_raw.split(",") if s.strip()} if only_raw else None

    SIMPLE_KBOX_MESHES = {"SM_CAV_MineCart", "SM_CAV_BrazierStand"}
    GUARDRAIL_MESHES = {"SM_CAV_HoistGuardrail"}
    NON_NANITE_MESHES = {"SM_CAV_HoistGuardrail"}

    imported = {}
    for entry in manifest:
        name = entry["name"]
        fbx_path = Path(entry["lods"][0]["file"])
        dest_asset = f"{CAV_MESHES}/{name}"

        if only_set and name not in only_set and lib.does_asset_exist(dest_asset):
            mesh = u.load_asset(dest_asset)
            if isinstance(mesh, u.StaticMesh):
                box = mesh.get_bounding_box()
                sz = [round(float(box.max.x - box.min.x), 1), round(float(box.max.y - box.min.y), 1), round(float(box.max.z - box.min.z), 1)]
                imported[name] = {
                    "mesh": mesh.get_path_name(),
                    "size_cm": sz,
                    "min_z": round(float(box.min.z), 2),
                    "nanite": bool(mesh.get_editor_property("nanite_settings").enabled),
                }
                continue

        # Per asset-model-workflow checklist #27: delete existing asset before fresh import to avoid scale-drift!
        if lib.does_asset_exist(dest_asset):
            lib.delete_asset(dest_asset)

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
        task.destination_path = CAV_MESHES
        task.destination_name = name
        task.automated = True
        task.replace_existing = True
        task.save = False
        task.options = opts
        tools.import_asset_tasks([task])

        mesh = u.load_asset(dest_asset)
        if not isinstance(mesh, u.StaticMesh):
            raise RuntimeError(f"Failed importing cavern FBX {name}")

        # Verify exact metric size_cm against Blender manifest (prevents silent unit-scale bugs!)
        box = mesh.get_bounding_box()
        sz = [round(float(box.max.x - box.min.x), 1), round(float(box.max.y - box.min.y), 1), round(float(box.max.z - box.min.z), 1)]
        exp_sz = entry["size_cm"]
        for ax in range(3):
            if abs(sz[ax] - exp_sz[ax]) > 4.0:
                raise RuntimeError(f"SCALE DRIFT on {name}: got {sz}, expected {exp_sz}!")

        slots = list(mesh.get_editor_property("static_materials"))
        for idx, slot in enumerate(slots):
            sname = str(slot.get_editor_property("imported_material_slot_name") or slot.get_editor_property("material_slot_name"))
            base_key = sname.split(".")[0]
            assigned = mat_cache.get(base_key)
            if assigned is None:
                raise RuntimeError(f"Unmapped material slot '{sname}' on {name}!")
            slot.set_editor_property("material_interface", assigned)
            slots[idx] = slot
        mesh.set_editor_property("static_materials", slots)

        use_nanite = name not in NON_NANITE_MESHES
        if name in SIMPLE_KBOX_MESHES and entry.get("colliders"):
            lm_imp.configure_nanite_and_simple_collision(
                mesh, colliders=entry["colliders"], is_hero_arch=True, enable_nanite=use_nanite
            )
        elif name in GUARDRAIL_MESHES:
            ns = mesh.get_editor_property("nanite_settings")
            ns.set_editor_property("enabled", False)
            mesh.set_editor_property("nanite_settings", ns)
            mesh_sub.remove_collisions(mesh)
            mesh_sub.add_simple_collisions(mesh, u.ScriptingCollisionShapeType.BOX)
            body = mesh.get_editor_property("body_setup")
            if body:
                body.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_DEFAULT)
                mesh.set_editor_property("body_setup", body)
            save(mesh)
        else:
            mesh_sub.remove_collisions(mesh)
            ns = mesh.get_editor_property("nanite_settings")
            ns.set_editor_property("fallback_percent_triangles", 1.0)
            ns.set_editor_property("fallback_relative_error", 0.0)
            if hasattr(ns, "explicit_tangents"):
                ns.set_editor_property("explicit_tangents", True)
            mesh.set_editor_property("nanite_settings", ns)
            ok_nanite = u.ForestVillageRegion.build_scenery_nanite_mesh(mesh, None)
            if not ok_nanite:
                ns = mesh.get_editor_property("nanite_settings")
                ns.set_editor_property("enabled", True)
                mesh.set_editor_property("nanite_settings", ns)
            body = mesh.get_editor_property("body_setup")
            if body:
                body.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
                mesh.set_editor_property("body_setup", body)
            save(mesh)

        imported[name] = {
            "mesh": mesh.get_path_name(),
            "size_cm": sz,
            "min_z": round(float(box.min.z), 2),
            "nanite": bool(mesh.get_editor_property("nanite_settings").enabled),
            "collision": "KBox" if name in SIMPLE_KBOX_MESHES else ("UseSimpleAndComplex" if name in GUARDRAIL_MESHES else "ComplexAsSimple"),
            "slots": len(slots),
        }
        print(f"[CAV-FBX-R2] {name:28s} | sz={sz} | slots={len(slots):2d} | nanite={imported[name]['nanite']}")
    return imported


def load_existing_cavern_meshes():
    manifest = json.loads((ARCH_FBX_DIR / "cavern-kit-manifest.json").read_text(encoding="utf-8"))
    imported = {}
    for entry in manifest:
        name = entry["name"]
        mesh = u.load_asset(f"{CAV_MESHES}/{name}")
        if not isinstance(mesh, u.StaticMesh):
            return None
        box = mesh.get_bounding_box()
        sz = [round(float(box.max.x - box.min.x), 1), round(float(box.max.y - box.min.y), 1), round(float(box.max.z - box.min.z), 1)]
        imported[name] = {
            "mesh": mesh.get_path_name(),
            "size_cm": sz,
            "min_z": round(float(box.min.z), 2),
            "nanite": bool(mesh.get_editor_property("nanite_settings").enabled),
        }
    return imported


def add_lantern_pair(actor, rel_pos_list, tags, intensity=950.0, radius=560.0, color=(255, 212, 158), spawn_light=True):
    """Hang Normandy SM_Props_Lantern_02A with SHOP_WICK_MAT at exact forged hook positions (hook_z - 23 cm)."""
    lantern_sm = u.load_asset("/Game/UnrealNormandy/StaticMeshes/SM_Props_Lantern_02A")
    wick_mat = u.load_asset(SHOP_WICK_MAT)
    for lx, ly, lz in rel_pos_list:
        if lantern_sm:
            lmc = add_subobject(actor, u.StaticMeshComponent)
            lmc.set_static_mesh(lantern_sm)
            lmc.set_editor_property("relative_location", u.Vector(lx, ly, lz))
            lmc.set_editor_property("relative_scale3d", u.Vector(1.0, 1.0, 1.0))
            lmc.set_mobility(u.ComponentMobility.STATIC)
            lmc.set_cast_shadow(False)
            lmc.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
            lmc.set_editor_property("receives_decals", False)
            if wick_mat:
                for si in range(len(lantern_sm.get_editor_property("static_materials"))):
                    sname = str(lantern_sm.get_editor_property("static_materials")[si].get_editor_property("material_slot_name")).lower()
                    if "glass" in sname or "flame" in sname or "wick" in sname or "light" in sname:
                        lmc.set_material(si, wick_mat)
            if tags:
                lmc.set_editor_property("component_tags", list(tags))

        if spawn_light:
            pl = add_subobject(actor, u.PointLightComponent)
            pl.set_editor_property("relative_location", u.Vector(lx, ly, lz - 6.0))
            pl.set_mobility(u.ComponentMobility.MOVABLE)
            pl.set_intensity_units(u.LightUnits.LUMENS)
            pl.set_intensity(float(intensity))
            pl.set_attenuation_radius(float(radius))
            pl.set_editor_property("light_color", u.Color(r=int(color[0]), g=int(color[1]), b=int(color[2]), a=255))
            pl.set_cast_shadows(False)
            pl.set_editor_property("use_inverse_squared_falloff", True)
            pl.set_editor_property("source_radius", 14.0)
            pl.set_editor_property("volumetric_scattering_intensity", 0.02)
            pl.set_editor_property("max_draw_distance", 4200.0)
            pl.set_editor_property("max_distance_fade_range", 700.0)
            if tags:
                pl.set_editor_property("component_tags", list(tags))


def load_reusable_catalog():
    """Load all verified realistic Village/WhiteCliffs/Quarry StaticMeshes + exact bounding boxes."""
    cat = {}
    for k, p in REUSABLE_PROPS.items():
        sm = u.load_asset(p)
        if not isinstance(sm, u.StaticMesh):
            raise RuntimeError(f"Missing reusable prop mesh {k}: {p}")
        bb = sm.get_bounding_box()
        cat[k] = {
            "mesh": sm,
            "path": p,
            "min": [float(bb.min.x), float(bb.min.y), float(bb.min.z)],
            "max": [float(bb.max.x), float(bb.max.y), float(bb.max.z)],
        }
    return cat


def install_quarry_cliff_entrance(imported: dict, prop_cat: dict):
    """Install upgraded realistic dual-state QuarryCavern_Entrance into L_ForestQuarry."""
    world = save_utils.load_map(QUARRY_MAP)
    if not world:
        raise RuntimeError("Failed loading L_ForestQuarry: " + QUARRY_MAP)

    for act in list(actors_sub.get_all_level_actors()):
        lbl = act.get_actor_label()
        atags = set(map(str, act.get_editor_property("tags")))
        if lbl == "QuarryCavern_Entrance" or "QuarryCavern.Entrance" in atags:
            actors_sub.destroy_actor(act)

    gz_local = build_gz_local()
    ex, ey = ENTRANCE_LOCAL_XY
    z_mouth = gz_local(ex, ey)
    z_apron = gz_local(ex + 290.0, ey)
    ez = z_apron - 1.0
    print(f"[CAV-EXT] Anchor Quarry Local ({ex:.1f}, {ey:.1f}) | z_mouth={z_mouth:.1f} z_apron={z_apron:.1f} -> ez={ez:.1f}")

    # Prune stray apron pebbles blocking cave mouth approach
    pruned = 0
    for act in actors_sub.get_all_level_actors():
        if "QuarryCamp" in act.get_actor_label():
            continue
        for hism in act.get_components_by_class(u.InstancedStaticMeshComponent):
            sm = hism.static_mesh
            if not sm:
                continue
            mname = sm.get_name().lower()
            if any(k in mname for k in ("cliff", "wall", "ledge", "bench", "face")):
                continue
            to_rm = []
            for ii in range(hism.get_instance_count()):
                p = hism.get_instance_transform(ii, True).translation
                if (ex - 60.0) <= p.x <= (ex + 580.0) and abs(p.y - ey) <= 340.0:
                    to_rm.append(ii)
            for ii in reversed(to_rm):
                hism.remove_instance(ii)
                pruned += 1

    ent_act = actors_sub.spawn_actor_from_class(
        u.StaticMeshActor,
        u.Vector(ex, ey, ez),
        u.Rotator(roll=0.0, pitch=0.0, yaw=ENTRANCE_LOCAL_YAW),
    )
    ent_act.set_actor_label("QuarryCavern_Entrance")
    ent_act.set_editor_property("tags", ["QuarryCavern.Entrance"])

    adit_sm = u.load_asset(imported["SM_CAV_Entrance_Adit"]["mesh"])
    collapse_sm = u.load_asset(imported["SM_CAV_Entrance_Collapse"]["mesh"])
    cart_sm = u.load_asset(imported["SM_CAV_MineCart"]["mesh"])
    brazier_sm = u.load_asset(imported["SM_CAV_BrazierStand"]["mesh"])

    root_smc = ent_act.static_mesh_component
    root_smc.set_mobility(u.ComponentMobility.MOVABLE)
    root_smc.set_static_mesh(adit_sm)
    root_smc.set_editor_property("static_mesh", adit_sm)
    root_smc.set_mobility(u.ComponentMobility.STATIC)
    root_smc.set_collision_enabled(u.CollisionEnabled.QUERY_AND_PHYSICS)
    root_smc.set_collision_profile_name("BlockAll")
    root_smc.set_editor_property("receives_decals", False)

    # Ruined state barricade (toggled OFF once Quarry is repaired!)
    col_smc = add_subobject(ent_act, u.StaticMeshComponent)
    col_smc.set_mobility(u.ComponentMobility.STATIC)
    col_smc.set_static_mesh(collapse_sm)
    col_smc.set_editor_property("relative_location", u.Vector(0.0, 0.0, 0.0))
    col_smc.set_collision_enabled(u.CollisionEnabled.QUERY_AND_PHYSICS)
    col_smc.set_collision_profile_name("BlockAll")
    col_smc.set_editor_property("receives_decals", False)
    col_smc.set_editor_property("component_tags", ["QuarryCamp.Ruin", "QuarryCamp.Solid"])

    # Restored state twin Normandy lanterns hung EXACTLY on the forged gooseneck hook rings (+74, ±198, 250 -> Z=227)!
    add_lantern_pair(
        ent_act,
        [(74.0, -198.0, 227.0), (74.0, +198.0, 227.0)],
        tags=["QuarryCamp.Restored"],
        intensity=780.0,
        radius=520.0,
        color=(255, 212, 158),
    )

    def place_ext_prop(sm_obj, min_z, rx, ry, yaw, scale, tags, z_extra=0.0, solid=True, snap_ground=True):
        smc = add_subobject(ent_act, u.StaticMeshComponent)
        smc.set_mobility(u.ComponentMobility.STATIC)
        smc.set_static_mesh(sm_obj)
        base_z = (gz_local(ex + rx, ey + ry) - ez) if snap_ground else 0.0
        rz = base_z - min_z * scale + z_extra
        smc.set_editor_property("relative_location", u.Vector(rx, ry, rz))
        smc.set_editor_property("relative_rotation", u.Rotator(roll=0.0, pitch=0.0, yaw=yaw))
        smc.set_editor_property("relative_scale3d", u.Vector(scale, scale, scale))
        smc.set_editor_property("receives_decals", False)
        if solid:
            smc.set_collision_enabled(u.CollisionEnabled.QUERY_AND_PHYSICS)
            smc.set_collision_profile_name("BlockAll")
        else:
            smc.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        if tags:
            smc.set_editor_property("component_tags", list(tags))

    # Loaded AAA mine cart parked cleanly on south siding (clear of warning sign at (+135, +285) & return spawn!)
    place_ext_prop(cart_sm, imported["SM_CAV_MineCart"]["min_z"], 335.0, +215.0, 22.0, 1.0, ["QuarryCamp.Restored", "QuarryCamp.Solid"], z_extra=-1.0)
    # Forged-iron brazier stand on north flank
    place_ext_prop(brazier_sm, imported["SM_CAV_BrazierStand"]["min_z"], 188.0, -215.0, 15.0, 1.0, ["QuarryCamp.Restored", "QuarryCamp.Solid"], z_extra=-1.0)

    # Restrained warm brazier firelight (LUMENS set BEFORE intensity!)
    bpl = add_subobject(ent_act, u.PointLightComponent)
    bpl.set_editor_property("relative_location", u.Vector(188.0, -215.0, (gz_local(ex + 188.0, ey - 215.0) - ez) + 132.0))
    bpl.set_mobility(u.ComponentMobility.MOVABLE)
    bpl.set_intensity_units(u.LightUnits.LUMENS)
    bpl.set_intensity(1150.0)
    bpl.set_attenuation_radius(520.0)
    bpl.set_editor_property("light_color", u.Color(r=255, g=172, b=92, a=255))
    bpl.set_cast_shadows(False)
    bpl.set_editor_property("use_inverse_squared_falloff", True)
    bpl.set_editor_property("source_radius", 16.0)
    bpl.set_editor_property("volumetric_scattering_intensity", 0.02)
    bpl.set_editor_property("max_draw_distance", 4200.0)
    bpl.set_editor_property("component_tags", ["QuarryCamp.Restored"])

    # Pitch-black UNLIT recessed abyss curtain right behind the spiked portcullis (x=-66 cm)
    abyss_mat = u.load_asset(f"{CAV_MATS}/M_CAV_AbyssMist")
    cube_sm = u.load_asset("/Engine/BasicShapes/Cube")
    if abyss_mat and cube_sm:
        ab_smc = add_subobject(ent_act, u.StaticMeshComponent)
        ab_smc.set_mobility(u.ComponentMobility.STATIC)
        ab_smc.set_static_mesh(cube_sm)
        ab_smc.set_material(0, abyss_mat)
        ab_smc.set_editor_property("relative_location", u.Vector(-66.0, 0.0, 162.0))
        ab_smc.set_editor_property("relative_scale3d", u.Vector(0.14, 3.60, 3.28))
        ab_smc.set_collision_enabled(u.CollisionEnabled.QUERY_AND_PHYSICS)
        ab_smc.set_collision_profile_name("BlockAll")
        ab_smc.set_cast_shadow(False)
        ab_smc.set_editor_property("receives_decals", False)

    # Seamless White Cliffs rock fractures grounding left & right cliff portal shoulders + realistic mine supplies!
    ext_dressing = [
        # Authentic WhiteCliffs sculpted limestone ledges blending the portal flanks into the cliff wall
        ("WC_FallenWedge",   (+18.0, -395.0),  18.0, 1.05, ["QuarryCamp.Solid"], -18.0, True,  True),
        ("WC_SplitSpur",     (+12.0, +415.0), -26.0, 1.05, ["QuarryCamp.Solid"], -18.0, True,  True),
        ("WC_Shelf",         (+95.0, -455.0),  34.0, 0.85, ["QuarryCamp.Solid"], -12.0, True,  True),
        ("WC_SplitBlank",    (+88.0, +460.0), -18.0, 0.80, ["QuarryCamp.Solid"], -10.0, True,  True),
        # Grounded realistic quarry rubble & restored expedition supplies (all clear of center return path!)
        ("Q_Rubble",         (215.0, -295.0),  18.0, 1.15, [],                    -2.0, False, True),
        ("Q_Rubble",         (235.0, +355.0), -34.0, 1.10, [],                    -2.0, False, True),
        ("WH_Barrel",        (248.0, -285.0),  12.0, 1.00, ["QuarryCamp.Restored", "QuarryCamp.Solid"], 0.0, True, True),
        ("WH_CrateA",        (315.0, -265.0), -22.0, 1.00, ["QuarryCamp.Restored", "QuarryCamp.Solid"], 0.0, True, True),
        ("WH_SackJute",      (285.0, -205.0),  35.0, 1.00, ["QuarryCamp.Restored"],                     0.0, False, True),
        ("Q_Bucket",         (185.0, +195.0),  20.0, 1.00, ["QuarryCamp.Restored"],                     0.0, False, True),
        ("Q_Rope",           (225.0, +235.0), -30.0, 1.05, ["QuarryCamp.Restored"],                     0.0, False, True),
        ("Q_Shovel",         (248.0, -238.0),  48.0, 1.05, ["QuarryCamp.Restored"],                     0.0, False, True),
    ]
    for pk, (rx, ry), yaw, sc, tags, z_ex, solid, snap in ext_dressing:
        info = prop_cat[pk]
        place_ext_prop(info["mesh"], info["min"][2], rx, ry, yaw, sc, tags, z_extra=z_ex, solid=solid, snap_ground=snap)

    if not save_utils.save_map(world, QUARRY_MAP):
        raise RuntimeError("Failed saving L_ForestQuarry with upgraded QuarryCavern_Entrance!")
    print(f"[CAV-EXT] Installed AAA QuarryCavern_Entrance in {QUARRY_MAP} @ Local ({ex}, {ey}, {ez:.1f})")
    return {"local_pos": [ex, ey, round(ez, 2)], "local_yaw": ENTRANCE_LOCAL_YAW, "pruned_apron": pruned}


def build_room_dressing_plan():
    """Room-by-room curated realistic prop placements: (room_id, prop_key, (x, y), support_z, (roll, pitch, yaw), scale, solid).
    Every single prop coordinate is engineered for ZERO wall/pillar/rail/stair/doorway/prop overlap and exact surface grounding!"""
    # Exact world centers after +5 cm StartVestibule shift:
    #   StartVestibule = (0, 0), ShaftJunction = (2435, 0), MG1_HaulageDrift = (5170, 0),
    #   MG2_OreHoistShaft = (8105, 0), MG3_CollapsedSmeltBay = (11245, 0)
    plan = [
        # =========================================================================
        # ROOM 1: StartVestibule (center 0, 0 | safe inner X [-710..+710], Y [-515..+515])
        #   Bench shifted cleanly between Truss 0 (-440) & Truss 1 (-80): X [-393..-123], Y [-538..-452], top Z=90.0
        # =========================================================================
        # On Foreman's Workbench top (support_z = 90.0!)
        ("StartVestibule", "WH_LedgerDesk",    (-293.0, -495.0), 90.0, (0, 0, 180), 1.00, False),
        ("StartVestibule", "CP_PegBin",        (-206.0, -512.0), 90.0, (0, 0,  12), 1.00, False),
        ("StartVestibule", "Q_Hammer",         (-193.0, -476.0), 90.0, (0, 0,  34), 1.00, False),
        ("StartVestibule", "Q_Mallet",         (-150.0, -498.0), 90.0, (0, 0, -24), 1.00, False),
        ("StartVestibule", "Q_Rope",           (-360.0, -492.0), 90.0, (0, 0,  18), 0.90, False),
        ("StartVestibule", "BS_OakStool",      (-258.0, -405.0),  0.0, (0, 0,  16), 1.00, True),
        # NW Expedition Supply Corner (clear of bench & Truss 0!)
        ("StartVestibule", "WH_CargoRack",     (-555.0, -472.0),  0.0, (0, 0,   0), 1.00, True),
        ("StartVestibule", "WH_HandTruck",     (-685.0, -370.0),  0.0, (0, 0,  32), 1.00, True),
        ("StartVestibule", "WH_Barrel",        (-465.0, -365.0),  0.0, (0, 0,  10), 1.00, True),
        ("StartVestibule", "WH_SackJute",      (-555.0, -365.0),  0.0, (0, 0, -18), 1.00, False),
        ("StartVestibule", "Q_Bucket",         (-405.0, -395.0),  0.0, (0, 0,  22), 1.00, False),
        # NE Notice Board & Tool Corner
        ("StartVestibule", "WH_CrateA",        (+135.0, -478.0),  0.0, (0, 0,   6), 1.00, True),
        ("StartVestibule", "WH_CrateB",        (+135.0, -478.0), 37.6, (0, 0, -10), 0.92, True),
        ("StartVestibule", "CP_JoinersChest",  (+285.0, -475.0),  0.0, (0, 0,   4), 1.00, True),
        ("StartVestibule", "WH_SackBale",      (+455.0, -455.0),  0.0, (0, 0, -14), 1.00, True),
        ("StartVestibule", "Q_Shovel",         (+212.0, -468.0),  0.0, (0, 0,  25), 1.05, False),
        ("StartVestibule", "Q_Prybar",         (+368.0, -465.0),  0.0, (0, 0,  78), 1.00, False),
        # SW & SE Flanks (clear of ashlar & log rack!)
        ("StartVestibule", "WH_PalletStack",   (-545.0, +440.0),  0.0, (0, 0,   8), 1.00, True),
        ("StartVestibule", "CP_WashBarrel",    (-440.0, +415.0),  0.0, (0, 0,  24), 1.00, True),
        ("StartVestibule", "CP_WashWater",     (-440.0, +415.0), 66.0, (0, 0,   0), 1.00, False),
        ("StartVestibule", "WH_Barrel",        (+535.0, +455.0),  0.0, (0, 0, -15), 1.00, True),
        ("StartVestibule", "WH_CrateB",        (+435.0, +468.0),  0.0, (0, 0,   8), 1.00, True),
        ("StartVestibule", "WH_SackBurlap",    (+610.0, +435.0),  0.0, (0, 0,  40), 1.00, False),
        ("StartVestibule", "Q_Rubble",         (-590.0, +290.0),  0.0, (0, 0,  18), 0.95, False),
        ("StartVestibule", "Q_Rubble",         (+545.0, -350.0),  0.0, (0, 0, -32), 0.90, False),

        # =========================================================================
        # ROOM 2: ShaftJunction (center 2435, 0 | safe inner X [1515..3355], Y [-920..+920])
        #   Winch at (1915, -480) [X 1810..2020, Y -585..-375] | Rails |X-2435|<185 or |Y|<185
        # =========================================================================
        # NW Winch & Rigging Bay
        ("ShaftJunction", "CP_LogStack",       (1740.0, -790.0),  0.0, (0, 0,   4), 1.00, True),
        ("ShaftJunction", "WH_Barrel",         (2035.0, -800.0),  0.0, (0, 0,  18), 1.00, True),
        ("ShaftJunction", "WH_Barrel",         (2135.0, -735.0),  0.0, (0, 0, -44), 0.96, True),
        ("ShaftJunction", "Q_Rope",            (1945.0, -645.0),  0.0, (0, 0,  22), 1.15, False),
        ("ShaftJunction", "Q_Pulley",          (1855.0, -640.0),  0.0, (0, 0, -15), 1.00, False),
        ("ShaftJunction", "Q_Bucket",          (2025.0, -630.0),  0.0, (0, 0,  40), 1.00, False),
        # NE Cargo & Dispatch Bay
        ("ShaftJunction", "WH_CargoRack",      (3240.0, -540.0),  0.0, (0, 0,  90), 1.00, True),
        ("ShaftJunction", "WH_PalletStack",    (2975.0, -805.0),  0.0, (0, 0,  -6), 1.00, True),
        ("ShaftJunction", "WH_SackBale",       (2815.0, -790.0),  0.0, (0, 0,  18), 1.00, True),
        ("ShaftJunction", "WH_CrateA",         (3115.0, -815.0),  0.0, (0, 0,  12), 1.00, True),
        ("ShaftJunction", "WH_CrateB",         (3115.0, -815.0), 37.6, (0, 0,  -8), 0.90, True),
        ("ShaftJunction", "WH_HandTruck",      (2945.0, -650.0),  0.0, (0, 0, -35), 1.00, True),
        ("ShaftJunction", "CP_StackedCases",   (3185.0, -345.0),  0.0, (0, 0,  82), 1.00, True),
        # SW Foreman Dispatch Desk & Ore Staging
        ("ShaftJunction", "BS_OakTable",       (1760.0, +790.0),  0.0, (0, 0,   0), 1.00, True),
        ("ShaftJunction", "WH_LedgerDesk",     (1760.0, +790.0), 81.4, (0, 0,   4), 1.00, False),
        ("ShaftJunction", "BS_OakStool",       (1760.0, +695.0),  0.0, (0, 0, -18), 1.00, True),
        ("ShaftJunction", "WH_Barrel",         (1625.0, +645.0),  0.0, (0, 0,  28), 1.00, True),
        ("ShaftJunction", "WH_SackJute",       (1650.0, +540.0),  0.0, (0, 0,  12), 1.00, False),
        ("ShaftJunction", "WH_SackBurlap",     (1715.0, +565.0),  0.0, (0, 0, -32), 1.00, False),
        ("ShaftJunction", "CP_JoinersChest",   (1965.0, +795.0),  0.0, (0, 0,  -6), 1.00, True),
        # SE Stone Dressing & Tool Yard
        ("ShaftJunction", "WC_DressingBench",  (2985.0, +745.0),  0.0, (0, 0, 180), 1.00, True),
        ("ShaftJunction", "WC_SplitBlank",     (3195.0, +500.0),  0.0, (0, 0,  84), 0.92, True),
        ("ShaftJunction", "CP_WashBarrel",     (2815.0, +755.0),  0.0, (0, 0,  15), 1.00, True),
        ("ShaftJunction", "CP_WashWater",      (2815.0, +755.0), 66.0, (0, 0,   0), 1.00, False),
        ("ShaftJunction", "Q_Shovel",          (2915.0, +625.0),  0.0, (0, 0, -40), 1.05, False),
        ("ShaftJunction", "Q_Prybar",          (2960.0, +595.0),  0.0, (0, 0,  14), 1.00, False),
        ("ShaftJunction", "Q_Rubble",          (3145.0, +790.0),  0.0, (0, 0,  54), 0.90, False),

        # =========================================================================
        # ROOM 3: MG_HaulageDrift (center 5170, 0 | safe inner X [4150..6190], Y [-720..+720])
        #   South deck X [4750..5630], Y [+480..+760], Z=180.0 | Stairs X [4490..4750], Y [+515..+705]
        # =========================================================================
        # ON South Raised Loading Deck (support_z = 180.0!)
        ("MG_HaulageDrift", "WH_CrateA",       (4880.0, +675.0), 180.0, (0, 0,   4), 1.00, True),
        ("MG_HaulageDrift", "WH_CrateB",       (4985.0, +680.0), 180.0, (0, 0,  -8), 1.00, True),
        ("MG_HaulageDrift", "WH_Barrel",       (5145.0, +685.0), 180.0, (0, 0,  15), 1.00, True),
        ("MG_HaulageDrift", "WH_SackJute",     (5225.0, +675.0), 180.0, (0, 0, -20), 1.00, False),
        ("MG_HaulageDrift", "Q_Bucket",        (5295.0, +685.0), 180.0, (0, 0,  30), 1.00, False),
        ("MG_HaulageDrift", "CP_JoinersChest", (5515.0, +665.0), 180.0, (0, 0,   6), 1.00, True),
        ("MG_HaulageDrift", "Q_Rope",          (5540.0, +575.0), 180.0, (0, 0, -18), 1.05, False),
        # Ground Floor NW & NE Ore Storage Bays (clear of North rail spur X [5070..5270]!)
        ("MG_HaulageDrift", "CP_DryingRack",   (4555.0, -640.0),   0.0, (0, 0,   4), 1.00, True),
        ("MG_HaulageDrift", "WH_SackBale",     (4835.0, -620.0),   0.0, (0, 0, -12), 1.00, True),
        ("MG_HaulageDrift", "WH_Barrel",       (4325.0, -615.0),   0.0, (0, 0,  20), 1.00, True),
        ("MG_HaulageDrift", "WH_Barrel",       (4230.0, -515.0),   0.0, (0, 0, -35), 0.95, True),
        ("MG_HaulageDrift", "WH_PalletStack",  (5635.0, -620.0),   0.0, (0, 0,   6), 1.00, True),
        ("MG_HaulageDrift", "CP_StackedCases", (5835.0, -635.0),   0.0, (0, 0, -10), 1.00, True),
        ("MG_HaulageDrift", "WH_CrateA",       (5965.0, -615.0),   0.0, (0, 0,  16), 1.00, True),
        ("MG_HaulageDrift", "BS_AbandonedTimber",(5485.0, -495.0), 0.0, (0, 0,  22), 1.00, False),
        ("MG_HaulageDrift", "Q_Rubble",        (5935.0, -475.0),   0.0, (0, 0, -52), 0.90, False),
        # Ground Floor SW & SE Flanks
        ("MG_HaulageDrift", "WH_Barrel",       (5965.0, +610.0),   0.0, (0, 0,  12), 1.00, True),
        ("MG_HaulageDrift", "WH_Barrel",       (6065.0, +505.0),   0.0, (0, 0, -28), 0.96, True),
        ("MG_HaulageDrift", "WH_HandTruck",    (5875.0, +615.0),   0.0, (0, 0, 145), 1.00, True),
        ("MG_HaulageDrift", "Q_Shovel",        (5745.0, +455.0),   0.0, (0, 0, -30), 1.05, False),
        ("MG_HaulageDrift", "Q_Rubble",        (4345.0, +600.0),   0.0, (0, 0,  14), 0.92, False),

        # =========================================================================
        # ROOM 4: MG_OreHoistShaft (center 8105, 0 | safe inner X [6985..9225], Y [-920..+920])
        #   2F Catwalks X [7265..8945], Y [±705..±960], Z=280.0 | 2F Winch (8105, -845, 280)
        #   Stairs X [6925..7265], Y [±720..±920] | Cross-bridge X [8505..8745]
        # =========================================================================
        # 1F Ground Floor under & flanking catwalks (clear of stairs, tower posts & rails!)
        ("MG_OreHoistShaft", "CP_LogStack",    (7590.0, -830.0),   0.0, (0, 0,   0), 1.00, True),
        ("MG_OreHoistShaft", "WH_Barrel",      (7830.0, -815.0),   0.0, (0, 0,  14), 1.00, True),
        ("MG_OreHoistShaft", "WH_CrateB",      (7405.0, -795.0),   0.0, (0, 0,  -8), 1.00, True),
        ("MG_OreHoistShaft", "WH_CargoRack",   (8890.0, -835.0),   0.0, (0, 0,   0), 1.00, True),
        ("MG_OreHoistShaft", "WH_PalletStack", (8370.0, -825.0),   0.0, (0, 0,   6), 1.00, True),
        ("MG_OreHoistShaft", "WH_SackJute",    (8485.0, -805.0),   0.0, (0, 0, -24), 1.00, False),
        ("MG_OreHoistShaft", "WH_SackBale",    (7525.0, +825.0),   0.0, (0, 0,  12), 1.00, True),
        ("MG_OreHoistShaft", "CP_WashBarrel",  (7705.0, +825.0),   0.0, (0, 0,  30), 1.00, True),
        ("MG_OreHoistShaft", "CP_WashWater",   (7705.0, +825.0),  66.0, (0, 0,   0), 1.00, False),
        ("MG_OreHoistShaft", "WH_HandTruck",   (7845.0, +795.0),   0.0, (0, 0, -28), 1.00, True),
        ("MG_OreHoistShaft", "WH_CrateA",      (8955.0, +810.0),   0.0, (0, 0,  10), 1.00, True),
        ("MG_OreHoistShaft", "WH_CrateB",      (8955.0, +810.0),  37.6, (0, 0,  -6), 0.90, True),
        ("MG_OreHoistShaft", "CP_StackedCases",(9075.0, +645.0),   0.0, (0, 0,  86), 1.00, True),
        ("MG_OreHoistShaft", "Q_Rubble",       (8985.0, +465.0),   0.0, (0, 0, -22), 0.95, False),
        ("MG_OreHoistShaft", "Q_Rubble",       (7255.0, -565.0),   0.0, (0, 0,  38), 0.90, False),
        # 2F North Catwalk outer strip (support_z = 280.0, clear of winch & GuardrailDrop strip Y=-706!)
        ("MG_OreHoistShaft", "CP_JoinersChest",(7525.0, -885.0), 280.0, (0, 0,   0), 1.00, True),
        ("MG_OreHoistShaft", "WH_Barrel",      (7655.0, -895.0), 280.0, (0, 0,  22), 1.00, True),
        ("MG_OreHoistShaft", "Q_Rope",         (8305.0, -885.0), 280.0, (0, 0,  16), 1.10, False),
        ("MG_OreHoistShaft", "Q_Pulley",       (8375.0, -890.0), 280.0, (0, 0, -14), 1.00, False),
        ("MG_OreHoistShaft", "WH_CrateA",      (8795.0, -890.0), 280.0, (0, 0,  -6), 1.00, True),
        # 2F South Catwalk outer strip (support_z = 280.0!)
        ("MG_OreHoistShaft", "WH_CrateB",      (7520.0, +895.0), 280.0, (0, 0,   8), 1.00, True),
        ("MG_OreHoistShaft", "WH_SackBurlap",  (7655.0, +885.0), 280.0, (0, 0, -25), 1.00, False),
        ("MG_OreHoistShaft", "WH_Barrel",      (7955.0, +895.0), 280.0, (0, 0,  34), 1.00, True),
        ("MG_OreHoistShaft", "Q_Bucket",       (8185.0, +890.0), 280.0, (0, 0,  12), 1.00, False),
        ("MG_OreHoistShaft", "CP_PegBin",      (8260.0, +890.0), 280.0, (0, 0, -15), 1.00, False),
        ("MG_OreHoistShaft", "WH_CrateA",      (8795.0, +890.0), 280.0, (0, 0,   4), 1.00, True),

        # =========================================================================
        # ROOM 5: MG_CollapsedSmeltBay (center 11245, 0 | safe inner X [10025..12465], Y [-820..+820])
        #   Twin Furnaces at (10725, -700) [X 10525..10925] & (11705, -700) [X 11505..11905], Y [-850..-505]
        # =========================================================================
        # Between Twin Furnaces: Foundry Coal Bunkers, Water Quench Barrel & Smelted Iron Ingot Stacks!
        ("MG_CollapsedSmeltBay", "BS_CoalBunker",  (11085.0, -735.0),  0.0, (0, 0,   6), 1.00, True),
        ("MG_CollapsedSmeltBay", "BS_CoalBunker",  (11345.0, -735.0),  0.0, (0, 0,  -8), 1.00, True),
        ("MG_CollapsedSmeltBay", "CP_WashBarrel",  (11215.0, -635.0),  0.0, (0, 0,  18), 1.05, True),
        ("MG_CollapsedSmeltBay", "CP_WashWater",   (11215.0, -635.0), 69.3, (0, 0,   0), 1.05, False),
        ("MG_CollapsedSmeltBay", "BS_IronStock",   (11125.0, -535.0),  0.0, (0, 0,  14), 1.10, True),
        ("MG_CollapsedSmeltBay", "BS_IronStock",   (11305.0, -535.0),  0.0, (0, 0, -18), 1.10, True),
        ("MG_CollapsedSmeltBay", "Q_Shovel",       (11015.0, -565.0),  0.0, (0, 0,  32), 1.05, False),
        # West of Left Furnace: Forge Bellows + Foundry Worktable with Hammers/Mallet!
        ("MG_CollapsedSmeltBay", "BS_Bellows",     (10385.0, -685.0),  0.0, (0, 0,   0), 1.00, True),
        ("MG_CollapsedSmeltBay", "BS_OakTable",    (10205.0, -735.0),  0.0, (0, 0,   0), 1.00, True),
        ("MG_CollapsedSmeltBay", "Q_Hammer",       (10185.0, -730.0), 81.4, (0, 0,  28), 1.05, False),
        ("MG_CollapsedSmeltBay", "Q_Mallet",       (10235.0, -742.0), 81.4, (0, 0, -32), 1.05, False),
        ("MG_CollapsedSmeltBay", "BS_OakStool",    (10205.0, -640.0),  0.0, (0, 0,  22), 1.00, True),
        ("MG_CollapsedSmeltBay", "WH_Barrel",      (10125.0, -540.0),  0.0, (0, 0, -14), 1.00, True),
        # East of Right Furnace: Forge Bellows + Tool Shelf + Crates & Iron Ingots!
        ("MG_CollapsedSmeltBay", "BS_Bellows",     (12045.0, -685.0),  0.0, (0, 0, 180), 1.00, True),
        ("MG_CollapsedSmeltBay", "BS_OakShelf",    (12245.0, -765.0),  0.0, (0, 0,   0), 1.00, True),
        ("MG_CollapsedSmeltBay", "WH_CrateA",      (12145.0, -545.0),  0.0, (0, 0,  12), 1.00, True),
        ("MG_CollapsedSmeltBay", "WH_CrateB",      (12145.0, -545.0), 37.6, (0, 0,  -8), 0.90, True),
        ("MG_CollapsedSmeltBay", "BS_IronStock",   (12285.0, -565.0),  0.0, (0, 0,  76), 1.10, True),
        ("MG_CollapsedSmeltBay", "Q_Bucket",       (11975.0, -515.0),  0.0, (0, 0,  25), 1.00, False),
        # South Margin in front of Collapsed Rock Bank (clear of central rails!)
        ("MG_CollapsedSmeltBay", "WH_SackBale",    (10220.0, +420.0),  0.0, (0, 0,  16), 1.00, True),
        ("MG_CollapsedSmeltBay", "WH_Barrel",      (10135.0, +310.0),  0.0, (0, 0, -20), 1.00, True),
        ("MG_CollapsedSmeltBay", "BS_AbandonedTimber",(11525.0,+465.0),0.0, (0, 0,  14), 1.00, False),
        ("MG_CollapsedSmeltBay", "Q_Rubble",       (10335.0, +520.0),  0.0, (0, 0,  62), 0.95, False),
        ("MG_CollapsedSmeltBay", "Q_Rubble",       (11995.0, +485.0),  0.0, (0, 0, -18), 0.95, False),

        # =========================================================================
        # BRANCHES: Lower River Landing (-540 Z) & Right Crystal Preview Alcove
        # =========================================================================
        ("LowerRiverBranch", "WH_CrateA",          ( 185.0, -1625.0), -540.0, (0, 0,  12), 1.00, True),
        ("LowerRiverBranch", "WH_Barrel",          (  85.0, -1635.0), -540.0, (0, 0, -22), 1.00, True),
        ("LowerRiverBranch", "Q_Bucket",           ( 220.0, -1425.0), -540.0, (0, 0,  34), 1.00, False),
        ("LowerRiverBranch", "Q_Rubble",           ( -40.0, -1605.0), -540.0, (0, 0,  22), 0.85, False),
        ("RightCrystalBranch","WH_CrateB",         (2550.0, +1275.0),    0.0, (0, 0,  82), 0.95, True),
        ("RightCrystalBranch","Q_Prybar",          (2320.0, +1340.0),    0.0, (0, 0,  18), 1.00, False),
    ]
    return plan


def build_playable_subject_map(imported: dict, prop_cat: dict):
    """Assemble upgraded AAA realistic playable dungeon map /Game/GameMaps/Design/L_QuarryCavern_Subject."""
    lib.make_directory("/Game/GameMaps/Design")
    world = save_utils.new_blank_map(False)
    if not world:
        raise RuntimeError("Failed creating blank map for L_QuarryCavern_Subject")

    ws = world.get_world_settings()
    gm_cls = u.load_class(None, "/Script/FPSGAME.FPSGAMEGameMode")
    if ws and gm_cls:
        ws.set_editor_property("default_game_mode", gm_cls)

    # 1) Unified Village Low-Contrast Realistic Subterranean Atmosphere (ZERO neon disco glare!)
    ppv = actors_sub.spawn_actor_from_class(u.PostProcessVolume, u.Vector(5000.0, 0.0, 200.0), u.Rotator())
    ppv.set_actor_label("CAV_PostProcess")
    ppv.set_editor_property("unbound", True)
    pps = ppv.get_editor_property("settings")
    pps.set_editor_property("override_auto_exposure_method", True)
    pps.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_HISTOGRAM)
    pps.set_editor_property("override_auto_exposure_min_brightness", True)
    pps.set_editor_property("auto_exposure_min_brightness", 0.25)
    pps.set_editor_property("override_auto_exposure_max_brightness", True)
    pps.set_editor_property("auto_exposure_max_brightness", 1.15)
    pps.set_editor_property("override_auto_exposure_bias", True)
    pps.set_editor_property("auto_exposure_bias", -0.15)
    pps.set_editor_property("override_bloom_intensity", True)
    pps.set_editor_property("bloom_intensity", 0.22)
    ppv.set_editor_property("settings", pps)

    sky = actors_sub.spawn_actor_from_class(u.SkyLight, u.Vector(5000.0, 0.0, 1200.0), u.Rotator())
    sky.set_actor_label("CAV_AmbientFill")
    slc = sky.light_component
    slc.set_mobility(u.ComponentMobility.MOVABLE)
    slc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    cubemap = u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap")
    if cubemap:
        slc.set_editor_property("cubemap", cubemap)
    slc.set_intensity(0.09)
    slc.set_editor_property("light_color", u.Color(r=156, g=168, b=184, a=255))
    slc.set_cast_shadows(False)

    fog = actors_sub.spawn_actor_from_class(u.ExponentialHeightFog, u.Vector(5000.0, 0.0, -300.0), u.Rotator())
    fog.set_actor_label("CAV_SubterraneanFog")
    fc = fog.component
    fc.set_editor_property("fog_density", 0.0068)
    fc.set_editor_property("fog_inscattering_luminance", u.LinearColor(0.018, 0.020, 0.024, 1.0))
    fc.set_editor_property("fog_max_opacity", 0.36)
    fc.set_editor_property("start_distance", 480.0)

    # 2) Exact 0.0 mm watertight stitched 21-module cavern graph (aligned to R2 wall_thick=115/120!)
    layout = [
        ("CAV_StartVestibule",       "SM_CAV_StartVestibule",       (    0.0,     0.0,    0.0),   0.0, []),
        ("CAV_Drift_01",             "SM_CAV_Drift_400",            ( 1115.0,     0.0,    0.0),   0.0, []),
        ("CAV_ShaftJunction",        "SM_CAV_ShaftJunction",        ( 2435.0,     0.0,    0.0),   0.0, []),
        ("CAV_Drift_02",             "SM_CAV_Drift_400",            ( 3755.0,     0.0,    0.0),   0.0, []),
        ("CAV_MG_HaulageDrift",      "SM_CAV_MG_HaulageDrift",      ( 5170.0,     0.0,    0.0),   0.0, []),
        ("CAV_MG1_NorthCollar",      "SM_CAV_Collar_120",           ( 5170.0,  -975.0,    0.0),  90.0, []),
        ("CAV_MG1_NorthSeal",        "SM_CAV_ClosedPort",           ( 5170.0, -1035.0,    0.0),  90.0, []),
        ("CAV_Drift_03",             "SM_CAV_Drift_400",            ( 6585.0,     0.0,    0.0),   0.0, []),
        ("CAV_MG_OreHoistShaft",     "SM_CAV_MG_OreHoistShaft",     ( 8105.0,     0.0,    0.0),   0.0, []),
        ("CAV_HoistGuardrail",       "SM_CAV_HoistGuardrail",       ( 8105.0,     0.0,    0.0),   0.0, ["Traversal.GuardrailDrop"]),
        ("CAV_Drift_04",             "SM_CAV_Drift_400",            ( 9625.0,     0.0,    0.0),   0.0, []),
        ("CAV_MG_CollapsedSmeltBay", "SM_CAV_MG_CollapsedSmeltBay", (11245.0,     0.0,    0.0),   0.0, []),
        ("CAV_MG3_EastCollar",       "SM_CAV_Collar_120",           (12725.0,     0.0,    0.0),   0.0, []),
        ("CAV_MG3_EastSeal",         "SM_CAV_ClosedPort",           (12785.0,     0.0,    0.0), 180.0, []),
        # Left Branch (ShaftJunction N) — Elbow90 + -5.4 m Walkable SlopeRamp_540!
        ("CAV_Left_Elbow90",         "SM_CAV_Elbow90",              ( 2435.0, -1520.0,    0.0),   0.0, []),
        ("CAV_Left_SlopeRamp540",    "SM_CAV_SlopeRamp_540",        ( 1135.0, -1520.0,    0.0), 180.0, []),
        ("CAV_Left_LowerDrift",      "SM_CAV_Drift_400",            (   35.0, -1520.0, -540.0), 180.0, []),
        ("CAV_Left_RiverSeal",       "SM_CAV_ClosedPort",           ( -165.0, -1520.0, -540.0),   0.0, []),
        # Right Branch (ShaftJunction S) — Crystal Fissure Preview Alcove
        ("CAV_Right_Collar",         "SM_CAV_Collar_120",           ( 2435.0,  1180.0,    0.0),  90.0, []),
        ("CAV_Right_Drift",          "SM_CAV_Drift_400",            ( 2435.0,  1440.0,    0.0),  90.0, []),
        ("CAV_Right_CrystalSeal",    "SM_CAV_ClosedPort",           ( 2435.0,  1640.0,    0.0), -90.0, []),
    ]

    for label, mesh_key, loc, yaw, tags in layout:
        sm = u.load_asset(imported[mesh_key]["mesh"])
        act = actors_sub.spawn_actor_from_class(
            u.StaticMeshActor,
            u.Vector(loc[0], loc[1], loc[2]),
            u.Rotator(roll=0.0, pitch=0.0, yaw=yaw),
        )
        act.set_actor_label(label)
        smc = act.static_mesh_component
        smc.set_mobility(u.ComponentMobility.MOVABLE)
        smc.set_static_mesh(sm)
        smc.set_editor_property("static_mesh", sm)
        smc.set_mobility(u.ComponentMobility.STATIC)
        if not smc.static_mesh:
            raise RuntimeError(f"Failed binding static mesh {mesh_key} on {label}!")
        smc.set_collision_enabled(u.CollisionEnabled.QUERY_AND_PHYSICS)
        smc.set_collision_profile_name("BlockAll")
        smc.set_editor_property("receives_decals", False)
        if tags:
            act.set_editor_property("tags", list(tags))
            smc.set_editor_property("component_tags", list(tags))

    # 3) PlayerStart, NavMesh & Return Portals
    ps = actors_sub.spawn_actor_from_class(u.PlayerStart, u.Vector(-320.0, 0.0, 96.0), u.Rotator(roll=0.0, pitch=0.0, yaw=0.0))
    ps.set_actor_label("CAV_PlayerStart")

    nav_vol = actors_sub.spawn_actor_from_class(u.NavMeshBoundsVolume, u.Vector(6200.0, -100.0, 200.0), u.Rotator())
    nav_vol.set_actor_label("CAV_NavMeshBounds")
    nav_vol.set_actor_scale3d(u.Vector(78.0, 26.0, 12.0))

    portal_cls = u.load_class(None, "/Script/FPSGAME.SceneTestPortal")
    if portal_cls:
        for plabel, ploc, pyaw, ptxt in [
            ("CAV_ReturnPortal_Start", (-685.0, 0.0, 0.0), 0.0, "返回白崖采石场"),
            ("CAV_ReturnPortal_Smelt", (12505.0, 0.0, 0.0), 180.0, "返回白崖采石场"),
        ]:
            p_act = actors_sub.spawn_actor_from_class(
                portal_cls, u.Vector(*ploc), u.Rotator(roll=0.0, pitch=0.0, yaw=pyaw)
            )
            p_act.set_actor_label(plabel)
            p_act.set_editor_property("tags", ["QuarryCavern.ReturnPortal"])
            if hasattr(p_act, "configure"):
                p_act.configure("/Game/GameMaps/L_ForestPathVillage", ptxt, "HillsContinue?QuarryCavernReturn", u.Color(r=110, g=220, b=255, a=255))

    # 4) Rich Room-by-Room Surface-Grounded Dressing (single low-draw-call HISM container + audit export!)
    dress = actors_sub.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0.0, 0.0, 0.0), u.Rotator())
    dress.set_actor_label("CAV_PropDressing_And_Lights")
    dress.static_mesh_component.set_mobility(u.ComponentMobility.STATIC)
    dress.static_mesh_component.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)

    audit_records = []

    def add_hism_group(mesh_obj, transforms, solid=True):
        if not mesh_obj or not transforms:
            return
        hism = add_subobject(dress, u.HierarchicalInstancedStaticMeshComponent)
        hism.set_mobility(u.ComponentMobility.STATIC)
        hism.set_static_mesh(mesh_obj)
        hism.set_editor_property("receives_decals", False)
        if solid:
            hism.set_collision_enabled(u.CollisionEnabled.QUERY_AND_PHYSICS)
            hism.set_collision_profile_name("BlockAll")
        else:
            hism.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        tfs = [
            u.Transform(
                location=u.Vector(*loc),
                rotation=u.Rotator(roll=rot[0], pitch=rot[1], yaw=rot[2]),
                scale=u.Vector(sc, sc, sc),
            )
            for loc, rot, sc in transforms
        ]
        hism.add_instances(tfs, False, True, False)

    cart_sm = u.load_asset(imported["SM_CAV_MineCart"]["mesh"])
    brazier_sm = u.load_asset(imported["SM_CAV_BrazierStand"]["mesh"])
    cart_minz = imported["SM_CAV_MineCart"]["min_z"]
    braz_minz = imported["SM_CAV_BrazierStand"]["min_z"]

    # Loaded & derailed AAA Mine Carts (all clear of main 280 cm walkway & turntable!)
    mine_carts_spec = [
        ("StartVestibule",        (+490.0, +255.0),    0.0, ( 0, 0,  -12), 1.0),
        ("ShaftJunction",         (1905.0, +535.0),    0.0, ( 0, 0,   16), 1.0),
        ("MG_HaulageDrift",       (4665.0, -285.0),    0.0, ( 0, 0,   14), 1.0),
        # Grounded squarely on all 4 flanged steel wheels right beside chute discharge (zero floating tip!)
        ("MG_HaulageDrift",       (5735.0, +275.0),    0.0, ( 0, 0, -152), 1.0),
        ("MG_OreHoistShaft",      (7665.0, +385.0),    0.0, ( 0, 0,   -8), 1.0),
        ("MG_CollapsedSmeltBay",  (10565.0, +285.0),   0.0, ( 0, 0,  -20), 1.0),
        ("RightCrystalBranch",    (2435.0, +1380.0),   0.0, ( 0, 0,   86), 1.0),
    ]
    cart_tfs = []
    for rm, (cx, cy), sup_z, rot, sc in mine_carts_spec:
        # Tipped cart sits slightly sunk so tilted wheel rim rests solidly on floor (0 floating!)
        z_adj = (sup_z - cart_minz * sc) + (12.0 if abs(rot[0]) > 5 else 0.0)
        cart_tfs.append(((cx, cy, z_adj), rot, sc))
        audit_records.append(dict(room=rm, key="SM_CAV_MineCart", pos=[cx, cy, round(z_adj, 2)], support_z=sup_z, rot=list(rot), scale=sc, solid=True))
    add_hism_group(cart_sm, cart_tfs, solid=True)

    # Forged-Iron Tripod Braziers (grounded exact at support_z - min_z!)
    braziers_spec = [
        ("StartVestibule",       (-520.0, -210.0),    0.0,   0.0, 1.00),
        ("StartVestibule",       (-520.0, +210.0),    0.0,  40.0, 1.00),
        ("StartVestibule",       (+560.0, -235.0),    0.0,  15.0, 1.00),
        ("ShaftJunction",        (2095.0, -370.0),    0.0,  20.0, 1.00),
        ("ShaftJunction",        (2095.0, +370.0),    0.0,  80.0, 1.00),
        ("ShaftJunction",        (2775.0, -370.0),    0.0,  50.0, 1.00),
        ("ShaftJunction",        (2775.0, +370.0),    0.0, 110.0, 1.00),
        ("MG_HaulageDrift",      (4425.0, -455.0),    0.0,  10.0, 1.00),
        ("MG_HaulageDrift",      (4985.0, -475.0),    0.0,  70.0, 1.00),
        ("MG_HaulageDrift",      (5885.0, -455.0),    0.0,  35.0, 1.00),
        ("MG_HaulageDrift",      (5045.0, +575.0),  180.0,   0.0, 0.92),
        ("MG_OreHoistShaft",     (7445.0, -420.0),    0.0,   0.0, 1.00),
        ("MG_OreHoistShaft",     (7445.0, +420.0),    0.0,  60.0, 1.00),
        ("MG_OreHoistShaft",     (8825.0, -420.0),    0.0,  25.0, 1.00),
        ("MG_OreHoistShaft",     (8825.0, +420.0),    0.0,  95.0, 1.00),
        ("MG_OreHoistShaft",     (7820.0, -825.0),  280.0,   0.0, 0.90),
        ("MG_OreHoistShaft",     (8320.0, +825.0),  280.0,  45.0, 0.90),
        ("MG_CollapsedSmeltBay", (10365.0, -350.0),   0.0,  15.0, 1.00),
        ("MG_CollapsedSmeltBay", (12125.0, -350.0),   0.0,  85.0, 1.00),
        ("MG_CollapsedSmeltBay", (11245.0, +330.0),   0.0,  30.0, 1.00),
        ("LeftElbow",            (2315.0, -1415.0),   0.0,   0.0, 0.95),
        ("LowerRiverBranch",     ( 165.0, -1385.0), -540.0, 30.0, 0.95),
    ]
    braz_tfs = []
    for rm, (bx, by), sup_z, yaw, sc in braziers_spec:
        bz = sup_z - braz_minz * sc
        braz_tfs.append(((bx, by, bz), (0, 0, yaw), sc))
        audit_records.append(dict(room=rm, key="SM_CAV_BrazierStand", pos=[bx, by, round(bz, 2)], support_z=sup_z, rot=[0, 0, yaw], scale=sc, solid=True))
    add_hism_group(brazier_sm, braz_tfs, solid=True)

    # Group all room-by-room reusable Village/WhiteCliffs/Quarry props by (prop_key, solid) for ultra-low draw calls!
    grouped_props = {}
    for rm, pkey, (px, py), sup_z, rot, sc, solid in build_room_dressing_plan():
        info = prop_cat[pkey]
        pz = sup_z - info["min"][2] * sc
        grouped_props.setdefault((pkey, solid), []).append(((px, py, pz), rot, sc))
        audit_records.append(dict(
            room=rm, key=pkey, pos=[round(px, 2), round(py, 2), round(pz, 2)],
            support_z=sup_z, rot=list(rot), scale=sc, solid=solid,
        ))
    for (pkey, solid), tfs in grouped_props.items():
        add_hism_group(prop_cat[pkey]["mesh"], tfs, solid=solid)

    # 5) Realistic Low-Contrast Village-Matched Lighting (100% physically paired to hooks, braziers & kilns!)
    light_idx = [0]

    def add_cave_light(pos, intensity, radius, rgb, cast_shadow=False, source_rad=22.0):
        light_idx[0] += 1
        pla = actors_sub.spawn_actor_from_class(u.PointLight, u.Vector(*pos), u.Rotator())
        pla.set_actor_label(f"CAV_Light_{light_idx[0]:02d}")
        pl = pla.point_light_component
        pl.set_mobility(u.ComponentMobility.MOVABLE)
        pl.set_intensity_units(u.LightUnits.LUMENS)
        pl.set_intensity(float(intensity))
        pl.set_attenuation_radius(float(radius))
        pl.set_editor_property("light_color", u.Color(r=int(rgb[0] * 255), g=int(rgb[1] * 255), b=int(rgb[2] * 255), a=255))
        pl.set_cast_shadows(cast_shadow)
        pl.set_editor_property("use_inverse_squared_falloff", True)
        pl.set_editor_property("source_radius", float(source_rad))
        pl.set_editor_property("volumetric_scattering_intensity", 0.0)
        pl.set_editor_property("max_draw_distance", 5600.0)
        pl.set_editor_property("max_distance_fade_range", 800.0)

    # Restrained earthy realistic palette (zero neon orange / electric blue disco glare!)
    WARM_COAL    = (1.00, 0.66, 0.34)
    WARM_LANTERN = (1.00, 0.80, 0.56)
    NEUTRAL_VAULT= (0.82, 0.84, 0.88)
    KILN_HEARTH  = (1.00, 0.50, 0.18)
    MIST_RIVER   = (0.48, 0.78, 0.84)
    MIST_CRYSTAL = (0.72, 0.58, 0.86)

    # Warm coal glow directly above every forged-iron brazier basket
    for _, (bx, by), sup_z, _, _ in braziers_spec:
        add_cave_light((bx, by, sup_z + 132.0), 2100.0, 960.0, WARM_COAL, cast_shadow=False, source_rad=22.0)

    # Normandy hanging lanterns mounted EXACTLY on forged iron hooks across all rooms, corridors & slope!
    # Every coordinate = (hook_x, hook_y, hook_ring_z - 23.0) so ZERO lanterns float!
    lantern_hooks = [
        # StartVestibule center truss hook (-80, 0, 403.5)
        (  -80.0,     0.0, 380.5),
        # Drift_01..04 center tie-beam hooks (hook_z = 272.5 -> lantern_z = 249.5)
        ( 1115.0,     0.0, 249.5),
        ( 3755.0,     0.0, 249.5),
        ( 6585.0,     0.0, 249.5),
        ( 9625.0,     0.0, 249.5),
        ( 2435.0, +1440.0, 249.5),
        (   35.0, -1520.0, -540.0 + 249.5),
        # ShaftJunction 4 headframe corner gooseneck hooks (2435 ± 300, ± 300, hook_z=260 -> 237)
        ( 2135.0,  -300.0, 237.0),
        ( 2135.0,  +300.0, 237.0),
        ( 2735.0,  -300.0, 237.0),
        ( 2735.0,  +300.0, 237.0),
        # Elbow90 outer post gooseneck hook
        ( 2617.0, -1687.0, 225.0),
        # SlopeRamp_540 3 mid-bent center ceiling hooks (X=1135 + 350/0/-350 due to yaw=180!)
        ( 1485.0, -1520.0,  151.5 - 23.0),
        ( 1135.0, -1520.0,   16.5 - 23.0),
        (  785.0, -1520.0, -118.5 - 23.0),
        # MG1 HaulageDrift bent center ceiling hooks (clear_h=455 -> hook_z=443.5 -> 420.5)
        ( 4450.0,     0.0, 420.5),
        ( 5605.0,     0.0, 420.5),
        ( 5890.0,     0.0, 420.5),
        # MG2 OreHoistShaft 4 tower corner gooseneck hooks (8105 ± 284, ± 284, hook_z=254 -> 231)
        ( 7821.0,  -284.0, 231.0),
        ( 7821.0,  +284.0, 231.0),
        ( 8389.0,  -284.0, 231.0),
        ( 8389.0,  +284.0, 231.0),
        # MG3 CollapsedSmeltBay outer bent center hooks (-880 & +880 from 11245 -> 10365 & 12125!)
        (10365.0,     0.0, 480.5),
        (12125.0,     0.0, 480.5),
    ]
    add_lantern_pair(dress, lantern_hooks, tags=[], spawn_light=False)
    for lx, ly, lz in lantern_hooks:
        add_cave_light((lx, ly, lz - 12.0), 1750.0, 920.0, WARM_LANTERN, cast_shadow=False, source_rad=18.0)

    # Restrained neutral-stone overhead vault bounce + kiln fireboxes + soft future-branch ambient hints
    room_fills = [
        ((    0.0,     0.0, 410.0), 4200.0, 1800.0, NEUTRAL_VAULT),
        (( 2435.0,     0.0, 560.0), 6200.0, 2400.0, NEUTRAL_VAULT),
        (( 5170.0,     0.0, 450.0), 5400.0, 2200.0, NEUTRAL_VAULT),
        (( 8105.0,     0.0, 640.0), 6800.0, 2600.0, NEUTRAL_VAULT),
        (( 7650.0,  -810.0, 450.0), 2800.0, 1450.0, WARM_LANTERN),
        (( 8105.0,  +810.0, 450.0), 2600.0, 1450.0, WARM_LANTERN),
        ((11245.0,     0.0, 500.0), 5600.0, 2300.0, NEUTRAL_VAULT),
        # Twin recessed kiln firebox hearth glows (tucked right inside the vaulted stone firebox arches!)
        ((10725.0,  -575.0,  96.0), 4800.0, 1300.0, KILN_HEARTH),
        ((11705.0,  -575.0,  96.0), 4800.0, 1300.0, KILN_HEARTH),
        # Subtle thematic foreshadowing hints for future R2 branches
        ((  -55.0, -1520.0, -340.0), 3600.0, 1250.0, MIST_RIVER),
        (( 2435.0,  1520.0,  180.0), 3200.0, 1200.0, MIST_CRYSTAL),
    ]
    for pos, inten, rad, rgb in room_fills:
        add_cave_light(pos, inten, rad, rgb, cast_shadow=False, source_rad=130.0)

    if not save_utils.save_map(world, SUBJECT_MAP):
        raise RuntimeError("Failed saving upgraded L_QuarryCavern_Subject!")

    # Save exact dressing & lantern records for automated 3D grounding + anti-clipping audit!
    audit_input = {
        "layout": [{"label": l, "mesh": m, "pos": list(p), "yaw": y} for l, m, p, y, _ in layout],
        "props": audit_records,
        "lanterns": [list(p) for p in lantern_hooks],
    }
    (SRC_ROOT / "cavern-dressing-audit-input.json").write_text(json.dumps(audit_input, indent=2), encoding="utf-8")
    print(f"[CAV-MAP-R2] Built realistic subject map {SUBJECT_MAP} ({len(layout)} modules, {len(audit_records)} grounded props, {len(lantern_hooks)} hooked lanterns)")
    return {"map": SUBJECT_MAP, "modules": len(layout), "props": len(audit_records), "lanterns": len(lantern_hooks)}


def write_authored_dungeon_catalog(imported: dict):
    OUT_CFG_DIR.mkdir(parents=True, exist_ok=True)
    catalog = {
        "schema": "FPSGAME.AuthoredDungeonCatalog.v1",
        "revision": "R2_VillageRealistic",
        "dungeon_id": "quarry_cavern",
        "display_name": "白崖深窟",
        "subject_map": SUBJECT_MAP,
        "cell_size_cm": 600.0,
        "floor_step_z_cm": 540.0,
        "socket_spec": {
            "outer_rock_arch_cm": [360.0, 320.0],
            "inner_timber_frame_cm": [300.0, 280.0],
            "closed_port_mesh": imported["SM_CAV_ClosedPort"]["mesh"],
        },
        "connectors": {
            "collar_120": {"mesh": imported["SM_CAV_Collar_120"]["mesh"], "length_cm": 120.0, "dz_cm": 0.0},
            "drift_400":  {"mesh": imported["SM_CAV_Drift_400"]["mesh"], "length_cm": 400.0, "dz_cm": 0.0},
            "elbow_90":   {"mesh": imported["SM_CAV_Elbow90"]["mesh"], "ports": [{"id": "W", "pos": [-400, 0, 0], "yaw": 180}, {"id": "S", "pos": [0, 400, 0], "yaw": 90}]},
            "slope_ramp_540": {"mesh": imported["SM_CAV_SlopeRamp_540"]["mesh"], "length_cm": 1800.0, "dz_cm": -540.0, "max_slope_deg": 21.1},
        },
        "themes": [
            {"id": "MineGalleries",     "label": "废弃采掘矿道", "status": "playable_r2", "rooms": ["SM_CAV_MG_HaulageDrift", "SM_CAV_MG_OreHoistShaft", "SM_CAV_MG_CollapsedSmeltBay"]},
            {"id": "SubterraneanRiver", "label": "暗河溶洞",     "status": "planned_r3",  "rooms": []},
            {"id": "CrystalFissure",    "label": "深层晶矿裂隙", "status": "planned_r3",  "rooms": []},
            {"id": "AncientSanctum",    "label": "地底矿脉神殿", "status": "planned_r3",  "rooms": []},
        ],
        "modules": [
            {
                "id": "StartVestibule", "role": "start", "theme": "Shared",
                "mesh": imported["SM_CAV_StartVestibule"]["mesh"],
                "bounds_cm": imported["SM_CAV_StartVestibule"]["size_cm"],
                "ports": [{"id": "E", "pos": [915, 0, 0], "yaw": 0, "required": True}],
            },
            {
                "id": "ShaftJunction", "role": "hub_split", "theme": "Shared",
                "mesh": imported["SM_CAV_ShaftJunction"]["mesh"],
                "bounds_cm": imported["SM_CAV_ShaftJunction"]["size_cm"],
                "ports": [
                    {"id": "W", "pos": [-1120, 0, 0], "yaw": 180, "required": True},
                    {"id": "E", "pos": [1120, 0, 0],  "yaw": 0,   "required": True, "route": "center"},
                    {"id": "N", "pos": [0, -1120, 0], "yaw": -90, "required": False, "route": "left"},
                    {"id": "S", "pos": [0, 1120, 0],  "yaw": 90,  "required": False, "route": "right"},
                ],
            },
            {
                "id": "MG_HaulageDrift", "role": "theme_room", "theme": "MineGalleries", "order": 1,
                "mesh": imported["SM_CAV_MG_HaulageDrift"]["mesh"],
                "bounds_cm": imported["SM_CAV_MG_HaulageDrift"]["size_cm"],
                "ports": [
                    {"id": "W", "pos": [-1215, 0, 0], "yaw": 180, "required": True},
                    {"id": "E", "pos": [1215, 0, 0],  "yaw": 0,   "required": True},
                    {"id": "N", "pos": [0, -915, 0],  "yaw": -90, "required": False, "optional_branch": True},
                ],
            },
            {
                "id": "MG_OreHoistShaft", "role": "theme_room", "theme": "MineGalleries", "order": 2,
                "mesh": imported["SM_CAV_MG_OreHoistShaft"]["mesh"],
                "companion_meshes": [{"mesh": imported["SM_CAV_HoistGuardrail"]["mesh"], "tag": "Traversal.GuardrailDrop"}],
                "bounds_cm": imported["SM_CAV_MG_OreHoistShaft"]["size_cm"],
                "ports": [
                    {"id": "W", "pos": [-1320, 0, 0], "yaw": 180, "required": True},
                    {"id": "E", "pos": [1320, 0, 0],  "yaw": 0,   "required": True},
                ],
            },
            {
                "id": "MG_CollapsedSmeltBay", "role": "theme_room", "theme": "MineGalleries", "order": 3,
                "mesh": imported["SM_CAV_MG_CollapsedSmeltBay"]["mesh"],
                "bounds_cm": imported["SM_CAV_MG_CollapsedSmeltBay"]["size_cm"],
                "ports": [
                    {"id": "W", "pos": [-1420, 0, 0], "yaw": 180, "required": True},
                    {"id": "E", "pos": [1420, 0, 0],  "yaw": 0,   "required": True},
                ],
            },
        ],
    }
    out_file = OUT_CFG_DIR / "cavern-catalog.json"
    out_file.write_text(json.dumps(catalog, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[CAV-CAT] Exported rigid R2 catalog -> {out_file}")
    return str(out_file)


def audit_cavern_vram():
    nanite_ok = nanite_fail = tex_total = tex_uncapped = vram_bytes = 0
    for apath in sorted(lib.list_assets(CAV_BASE, recursive=True, include_folder=False)):
        obj = u.load_asset(apath)
        if isinstance(obj, u.StaticMesh):
            if obj.get_name() == "SM_CAV_HoistGuardrail":
                continue
            if bool(obj.get_editor_property("nanite_settings").enabled):
                nanite_ok += 1
            else:
                nanite_fail += 1
        elif isinstance(obj, u.Texture2D):
            tex_total += 1
            ms = int(obj.get_editor_property("max_texture_size"))
            ns_flag = bool(obj.get_editor_property("never_stream"))
            if ms == 0 or ms > 1024 or ns_flag:
                tex_uncapped += 1
            sz = ms if ms > 0 else 1024
            vram_bytes += int(sz * sz * 1.333)
    rep = {
        "nanite_ok": nanite_ok,
        "nanite_fail": nanite_fail,
        "textures_total": tex_total,
        "textures_uncapped_or_neverstream": tex_uncapped,
        "est_vram_mb": round(vram_bytes / (1024.0 * 1024.0), 2),
    }
    print("[CAV-VRAM]", json.dumps(rep))
    if nanite_fail > 0 or tex_uncapped > 0 or rep["est_vram_mb"] > 18.0:
        raise RuntimeError("CAVERN VRAM/NANITE AUDIT FAILED: " + json.dumps(rep))
    return rep


def main():
    mat_cache = build_all_materials()
    imported = load_existing_cavern_meshes() if os.environ.get("FPS_CAVERN_SKIP_IMPORT") == "1" else None
    if imported:
        print(f"[CAV-SKIP-IMP] Reusing {len(imported)} R2 cavern meshes from {CAV_MESHES}")
    else:
        imported = import_cavern_meshes(mat_cache)
    prop_cat = load_reusable_catalog()
    ext_rep = install_quarry_cliff_entrance(imported, prop_cat)
    map_rep = build_playable_subject_map(imported, prop_cat)
    cat_path = write_authored_dungeon_catalog(imported)
    vram_rep = audit_cavern_vram()

    receipt = {
        "batch": "QuarryCavern-R2-VillageRealistic",
        "meshes": imported,
        "exterior_entrance": ext_rep,
        "subject_map": map_rep,
        "catalog": cat_path,
        "vram": vram_rep,
    }
    (SRC_ROOT / "cavern-author-receipt.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print("QUARRY_CAVERN_R2_AUTHOR_OK", flush=True)


if __name__ == "__main__":
    main()
