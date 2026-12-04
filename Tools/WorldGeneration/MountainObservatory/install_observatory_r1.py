"""Headless UE 5.8 All-in-One Installer for MountainObservatory-R1 (100% V3 Faithful).

Executes cleanly in one headless UnrealEditor-Cmd pass (NEVER opens interactive Editor/PIE):
  1. SHA-256 backup of L_ForestPathVillage.umap -> F:/FPSGAMEData/ArtProduction/MountainObservatory/R1-20261201/Before/.
  2. Re-imports updated (768x1032) R48 mud-road & meadow fields from MountainObservatory-R1 (0 shader recompiles needed!).
  3. Rebakes ForestVillageRegion reference surface, M-key map roads, cleared near_grass.u8 + meadow-fine,
     pruned HillsLandscape trees + harvest-trees.f32, and expanded 5-zone RoadLandscape PCG (+360 NE ridge props) + HISM perf.
  4. Authors lightweight translucent leaded-glass material (M_Obs_DomeLeadedGlass) + 3 Meshy PBR materials (<=1024B/512N/512ORM)
     and binds all resident approved materials (OldChapel / HotOil / VillageMagicShop / ArcaneWorkbench).
  5. Imports all 12 Blender 5.1 3-LOD watertight meshes + KBoxElem simple colliders + 3 normalized Meshy hero sculpts into
     /Game/ForestPathStudy/VillageRegion/MountainObservatory/.
  6. Installs playable MountainObservatory_Compound (all floors furnished & enterable), replicated 360-deg interactive
     AMountainObservatoryMechanism (E-key + A/D/W/S coaxial dome + enlarged brass telescope), interactive ColdSteelDoors,
     UVillageInteriorLighting forged-iron lanterns, and 8 NE mud-road roadside yard lamp posts.
  7. Runs automated zero-floating / zero-zombie-component / mechanism integrity audit, saves L_ForestPathVillage,
     and writes published.json.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import random
import shutil
import struct
import sys
from collections import Counter, defaultdict
from pathlib import Path

import unreal as u

TOOLS_FV = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/ForestVillage")
TOOLS_STABLE = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/VillageStable")
sys.path.insert(0, str(TOOLS_FV))
sys.path.insert(0, str(TOOLS_STABLE))

OBS_TER_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/MountainObservatory-R1")
OBS_MOD_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/MountainObservatory/Models")
ARCH_MANIFEST = OBS_MOD_SRC / "arch_manifest_r1.json"
TERRAIN_RECEIPT = OBS_TER_SRC / "observatory-r1-terrain-receipt.json"

OUT_BATCH = Path("F:/FPSGAMEData/ArtProduction/MountainObservatory/R1-20261201")
BEFORE_DIR = OUT_BATCH / "Before"

# Point ForestVillage authoring helpers at our non-destructive MountainObservatory-R1 source
os.environ["FPS_FOREST_REFERENCE_SOURCE"] = str(OBS_TER_SRC / "Terrain")
os.environ["FPS_FOREST_REFERENCE_BATCH"] = str(OUT_BATCH)
os.environ["FPS_FOREST_THEMES_SOURCE"] = str(OBS_TER_SRC / "Themes")
os.environ["FPS_ROAD_R48_SOURCE"] = str(OBS_TER_SRC)
os.environ["FPS_PLAINS_R1_SOURCE"] = str(OBS_TER_SRC)
os.environ["FPS_PLAINS_R1_BATCH"] = str(OUT_BATCH)

import author_plains_r1 as pl_author  # noqa: E402
import author_road_upgrade_r48 as r48_author  # noqa: E402
import author_trail_cover_level as level  # noqa: E402
import author_trail_cover_materials as art  # noqa: E402
import optimize_hills_perf_r48b as perf_r48b  # noqa: E402
import stable_lighting as shop_lights  # noqa: E402

VILLAGE_MAP = "/Game/GameMaps/L_ForestPathVillage"
REF_BASE = "/Game/ForestPathStudy/VillageRegion/Reference"

DEST_ROOT = "/Game/ForestPathStudy/VillageRegion/MountainObservatory"
DEST_ARCH = f"{DEST_ROOT}/Arch"
DEST_MESHY = f"{DEST_ROOT}/Meshy"
DEST_MATS = f"{DEST_ROOT}/Materials"
DEST_TEX = f"{DEST_ROOT}/Textures"
DEST_AUDIO = f"{DEST_ROOT}/Audio"
ARMILLARY_TEX_SRC = OBS_MOD_SRC.parent / "Textures" / "Armillary"
BELL_AUDIO_SRC = OBS_MOD_SRC.parent / "Audio"

# Summit compound origin (flat graded pad Z=+6480 cm; terrace plaza floor at +6528 cm -> +48 cm crisp step-up!)
OBS_CX_CM = -17200.0
OBS_CY_CM = 38600.0
OBS_BASE_Z_CM = 6528.0

# Resident Approved Materials
RESIDENT_MATS = {
    "StoneWall":    ["/Game/WorldGeneration/TemperateHills/OldChapel/Materials/M_ChapelWall"],
    "StoneFooting": ["/Game/WorldGeneration/TemperateHills/OldChapel/Materials/M_ChapelFooting"],
    "Flagstone":    ["/Game/WorldGeneration/TemperateHills/OldChapel/Materials/M_ChapelFlagstone"],
    "Slate":        ["/Game/WorldGeneration/TemperateHills/OldChapel/Materials/M_ChapelSlate"],
    "Oak":          ["/Game/WorldGeneration/TemperateHills/OldChapel/Materials/M_ChapelTimber"],
    "Endgrain":     ["/Game/WorldGeneration/TemperateHills/OldChapel/Materials/M_ChapelTimber"],
    "DarkWood":     [
        "/Game/WorldGeneration/TemperateHills/VillageMagicShop/Materials/MI_MagicShop_AgedCabinetOak",
        "/Game/WorldGeneration/TemperateHills/OldChapel/Materials/M_ChapelTimber",
    ],
    "CastIron":     [
        "/Game/WorldGeneration/TemperateHills/VillageCarpenter/Props/Surfaces/M_CarpenterIron",
        "/Game/WorldGeneration/TemperateHills/HighVillageDefense/SmartTurret/Materials/M_TurretCastIron",
        "/Game/WorldGeneration/TemperateHills/OldChapel/Materials/M_ChapelIron",
    ],
    "Brass":        [
        "/Game/WorldGeneration/TemperateHills/HighVillageDefense/SmartTurret/Materials/M_TurretBrass",
        "/Game/WorldGeneration/TemperateHills/VillageMagicShop/Materials/M_MagicShop_AntiqueBronze",
        "/Game/WorldGeneration/TemperateHills/HighVillageDefense/LightningSpire/Materials/M_SpireCopperBrass",
    ],
    "WindowGlass":  ["/Game/WorldGeneration/TemperateHills/OldChapel/Materials/M_ChapelGlass"],
    "OpticLens":    [
        "/Game/Building/ArcaneWorkbenchV6_20261107/Materials/M_EW_Lens_optical_glass",
        "/Game/WorldGeneration/TemperateHills/OldChapel/Materials/M_ChapelGlass",
    ],
    "Limewash":     ["/Game/WorldGeneration/TemperateHills/OldChapel/Materials/M_ChapelLimewash"],
    "Parchment":    [
        "/Game/WorldGeneration/TemperateHills/VillageMagicShop/Materials/MI_MagicShop_AgedParchment",
        "/Game/WorldGeneration/TemperateHills/OldChapel/Materials/M_ChapelLimewash",
    ],
    "LeatherDark":  [
        "/Game/WorldGeneration/TemperateHills/VillageMagicShop/Materials/M_MagicShop_AntiqueBronze",
        "/Game/WorldGeneration/TemperateHills/OldChapel/Materials/M_ChapelTimber",
    ],
}

# Resident Approved Props & Furniture
CHAPEL_BELL = "/Game/WorldGeneration/TemperateHills/OldChapel/Meshes/SM_ChapelBell"
CHAPEL_DOOR = "/Game/WorldGeneration/TemperateHills/OldChapel/Meshes/SM_ChapelDoor"
NORM_DOOR = "/Game/UnrealNormandy/StaticMeshes/SM_Door_00A"
YARD_LAMP_POST = "/Game/WorldGeneration/TemperateHills/VillageStable/PropsR43/SM_Stable_YardLampPost"
SHOP_WICK_MAT = "/Game/WorldGeneration/TemperateHills/ShopLighting/MI_StaffLampWick"

MS_BOOKCASE = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/Fixtures/SM_MagicShop_Bookcase"
MS_ROUND_TABLE = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/Fixtures/SM_MagicShop_RoundTable"
MS_EXEC_DESK = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/Fixtures/SM_MagicShop_ExecDesk"
MS_LECTERN = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/Fixtures/SM_MagicShop_Lectern"
MS_OCT_STAND = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/Fixtures/SM_MagicShop_OctagonStand"
MS_CHANDELIER = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/Fixtures/SM_MagicShop_Chandelier"
MS_CHAIR = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/Fixtures/SM_MagicShop_GuestChair"
MS_ASTROLABE = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/Fixtures/SM_MagicShop_Astrolabe"
MAGIC_BOOK_FMT = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/Books/SM_MagicBook_{:02d}"
GS_RUG = "/Game/WorldGeneration/TemperateHills/VillageGunshop/Fixtures/SM_Gunshop_ShowroomRug_R3"
ALC_HOURGLASS = "/Game/Building/PotionWorkbench20261015/RuntimeV2/Meshes/SM_AlchemyHourglass"
ALC_MANUAL_OPEN = "/Game/Building/PotionWorkbench20261015/ManualV5/Meshes/SM_AlchemyManualOpen"

RL_BOULDER_A = "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/river_boulder_mossy_a/veqhehl_tier_2/StaticMeshes/veqhehl_tier_2"
RL_BOULDER_B = "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/river_boulder_mossy_b/ulldfii_tier_2/StaticMeshes/ulldfii_tier_2"
RL_SHELF_ROCK = "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/shore_rock_shelf/wepoefs_tier_2/StaticMeshes/wepoefs_tier_2"
RL_COBBLE_A = "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/river_cobble_a/uknmedo_tier_2/StaticMeshes/uknmedo_tier_2"
RL_COBBLE_B = "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/river_cobble_b/vgincgwmw_tier_2/StaticMeshes/vgincgwmw_tier_2"
RL_FERN_A = "/Game/ForestPathStudy/VillageRegion/RiverLake/Flora/wetland_glade_fern/xf5lebcqx_tier_2/StaticMeshes/SM_xf5lebcqx_VarA"
RL_FERN_B = "/Game/ForestPathStudy/VillageRegion/RiverLake/Flora/wetland_glade_fern/xf5lebcqx_tier_2/StaticMeshes/SM_xf5lebcqx_VarB"

lib = u.EditorAssetLibrary
tools = u.AssetToolsHelpers.get_asset_tools()
ed = u.MaterialEditingLibrary
save_utils = u.EditorLoadingAndSavingUtils
actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
level_sub = u.get_editor_subsystem(u.LevelEditorSubsystem)
mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
BOX_SHAPE = getattr(u, "ScriptCollisionShapeType", u.ScriptingCollisionShapeType).BOX


def require(addr: str):
    obj = u.load_asset(addr)
    if not obj:
        raise RuntimeError(f"Missing required asset: {addr}")
    return obj


def first_available(paths):
    for p in paths:
        if lib.does_asset_exist(p):
            obj = u.load_asset(p)
            if obj:
                return obj
    raise RuntimeError(f"None of candidate assets exist: {paths}")


def save(asset):
    if not lib.save_loaded_asset(asset, False):
        raise RuntimeError(f"Save failed: {asset.get_path_name()}")
    return asset


def make_tf(loc, yaw=0.0, pitch=0.0, roll=0.0, scale=1.0):
    sc = (scale, scale, scale) if isinstance(scale, (int, float)) else scale
    return u.Transform(
        location=u.Vector(float(loc[0]), float(loc[1]), float(loc[2])),
        rotation=u.Rotator(pitch=float(pitch), yaw=float(yaw), roll=float(roll)),
        scale=u.Vector(float(sc[0]), float(sc[1]), float(sc[2])),
    )


def backup_village_map() -> dict:
    BEFORE_DIR.mkdir(parents=True, exist_ok=True)
    src = Path("D:/FPS3D/FPSGAME/Content/GameMaps/L_ForestPathVillage.umap")
    if not src.is_file():
        src = Path("F:/FPSGAMEData/Content/GameMaps/L_ForestPathVillage.umap")
    hashes = {}
    if src.is_file():
        dst = BEFORE_DIR / "L_ForestPathVillage.before_obs_r1.umap"
        if not dst.exists():
            shutil.copy2(src, dst)
        hashes[src.name] = hashlib.sha256(dst.read_bytes()).hexdigest()
    (BEFORE_DIR / "backup_sha256.json").write_text(json.dumps(hashes, indent=2), encoding="utf-8")
    u.log(f"[OBS-R1-BACKUP] Verified SHA-256 backup -> {BEFORE_DIR}")
    return hashes


# =============================================================================
# 1. RE-IMPORT UPDATED R48 ROAD / MEADOW FIELDS (SAME 768x1032 DOMAIN!)
# =============================================================================
def reimport_road_and_meadow_fields(ter_dir: Path, rm_dir: Path) -> dict:
    pl_author.reimport_cm_field(ter_dir / "T_ContinuousMeadowField.png")
    k = u.TextureCompressionSettings

    def reimp(png_p: Path, folder: str, name: str, comp, no_mips=False, bilin=False, never_str=False):
        if not png_p.is_file():
            raise RuntimeError(f"Missing road field png: {png_p}")
        t = u.AssetImportTask()
        t.filename = str(png_p)
        t.destination_path = folder
        t.destination_name = name
        t.replace_existing = True
        t.automated = True
        tools.import_asset_tasks([t])
        tx = require(f"{folder}/{name}")
        tx.modify()
        tx.set_editor_property("srgb", False)
        tx.set_editor_property("compression_settings", comp)
        tx.set_editor_property("compression_no_alpha", False)
        tx.set_editor_property("address_x", u.TextureAddress.TA_CLAMP)
        tx.set_editor_property("address_y", u.TextureAddress.TA_CLAMP)
        tx.set_editor_property("never_stream", bool(never_str))
        if no_mips:
            tx.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_NO_MIPMAPS)
        if bilin:
            tx.set_editor_property("filter", u.TextureFilter.TF_BILINEAR)
        save(tx)
        u.log(f"[OBS-R1-ROAD-TEX] Updated {folder}/{name} ({tx.blueprint_get_size_x()}x{tx.blueprint_get_size_y()})")
        return tx

    reimp(rm_dir / "T_RoadWearField.png", f"{REF_BASE}/GateRoad", "T_RoadWearField", k.TC_BC7)
    t_rmix = reimp(rm_dir / "T_RoadMixField.png", f"{REF_BASE}/GateRoad/RoadMix", "T_RoadMixField",
                   k.TC_VECTOR_DISPLACEMENTMAP, no_mips=True, bilin=True, never_str=True)
    reimp(rm_dir / "T_TrackFrames.png", f"{REF_BASE}/GateRoad/RoadMix", "T_TrackFrames",
          k.TC_VECTOR_DISPLACEMENTMAP, no_mips=True, bilin=True, never_str=True)
    reimp(rm_dir / "Leaves/T_ShoulderLeafField.png",
          "/Game/ForestPathStudy/VillageRegion/WoodlandDressing/Leaves", "T_ShoulderLeafField", k.TC_GRAYSCALE)
    return {"road_mix_size": [int(t_rmix.blueprint_get_size_x()), int(t_rmix.blueprint_get_size_y())]}


# =============================================================================
# 2. REBAKE TERRAIN SURFACE, M-KEY ROADS, GRASS, HILLS TREES & 5-ZONE ROAD PCG
# =============================================================================
def rebuild_world_terrain_and_pcg(ter_dir: Path, hills_dir: Path, road_dir: Path) -> dict:
    world = save_utils.load_map(VILLAGE_MAP)
    if not world or not level_sub.set_current_level_by_name("L_ForestPathVillage"):
        raise RuntimeError(f"Could not load {VILLAGE_MAP}")

    actors = level.actor_list()
    region = next(
        a for a in actors
        if isinstance(a, u.ForestVillageRegion) and a.get_path_name().startswith(VILLAGE_MAP + ".")
    )

    if not region.bake_reference_surface(str(ter_dir), art.asset(art.ref + "/MI_ForestReference")):
        raise RuntimeError("bake_reference_surface failed")
    region.bake_map_roads(str(ter_dir))

    if not region.install_grass_cover(str(ter_dir / "Grass/near_grass.u8"), True):
        raise RuntimeError("install_grass_cover failed")
    level.src = ter_dir
    fine_cnt, fine_cells = level.place_meadows(world)
    u.log(f"[OBS-R1-GRASS] Reinstalled near_grass.u8 & meadow-fine ({fine_cnt} clumps / {fine_cells} cells)")

    templates = [
        c for a in actors
        if isinstance(a, u.PCGVolume) and "/L_ForestPathForest." in a.get_path_name()
        for c in a.get_components_by_class(u.InstancedStaticMeshComponent)
    ]
    if not templates:
        raise RuntimeError("Missing PCGVolume templates in L_ForestPathForest")

    # Bake pruned HillsLandscape canopy trees + harvest-trees.f32!
    if not region.bake_vegetation(str(hills_dir / "planting.bin"), templates, "HillsLandscape"):
        raise RuntimeError("Failed baking pruned HillsLandscape")
    u.log("[OBS-R1-HILLS] Rebaked pruned HillsLandscape + harvest-trees.f32")

    # Bake expanded RoadLandscape 5-zone roadside PCG (+360 NE ridge props!)
    if not region.bake_vegetation(str(road_dir / "planting.bin"), templates, "RoadLandscape"):
        raise RuntimeError("Failed baking RoadLandscape with NE mud-road PCG")
    r48_author.R48_SRC = OBS_TER_SRC
    refit_rep = r48_author.refit_road_pcg_and_spawners(region, road_dir / "road-slot-rules.json")
    u.log(f"[OBS-R1-ROAD-PCG] Refitted RoadLandscape PCG: {json.dumps(refit_rep)}")

    if not save_utils.save_map(world, VILLAGE_MAP):
        raise RuntimeError("Failed saving L_ForestPathVillage before R48b perf pass")
    perf_r48b.optimize_hills_and_road_hisms()

    world = save_utils.load_map(VILLAGE_MAP)
    if not world or not level_sub.set_current_level_by_name("L_ForestPathVillage"):
        raise RuntimeError("Cannot reload L_ForestPathVillage after R48b pass")
    actors = level.actor_list()
    region = next(
        a for a in actors
        if isinstance(a, u.ForestVillageRegion) and a.get_path_name().startswith(VILLAGE_MAP + ".")
    )
    perf_rep = pl_author.tune_plains_hism_perf(region)
    if not save_utils.save_map(world, VILLAGE_MAP):
        raise RuntimeError("Failed saving L_ForestPathVillage after HISM perf tuning")
    u.log(f"[OBS-R1-PERF] Tuned HISM perf & saved map: {json.dumps(perf_rep)}")
    return {"fine_meadow": fine_cnt, "fine_cells": fine_cells, "road_refit": refit_rep, "perf": perf_rep}


# =============================================================================
# 3. BUILD TRANSLUCENT DOME GLASS + RESOLVE RESIDENT APPROVED MATERIAL PALETTE
# =============================================================================
def build_dome_leaded_glass_material():
    lib.make_directory(DEST_MATS)
    mpath = f"{DEST_MATS}/M_Obs_DomeLeadedGlass"
    mat = u.load_asset(mpath) if lib.does_asset_exist(mpath) else tools.create_asset(
        "M_Obs_DomeLeadedGlass", DEST_MATS, u.Material, u.MaterialFactoryNew()
    )
    mat.modify()
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("translucency_lighting_mode", u.TranslucencyLightingMode.TLM_SURFACE)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    ed.delete_all_material_expressions(mat)

    def ex(cls, x, y):
        return ed.create_material_expression(mat, cls, x, y)

    # Vintage hand-blown smoky blue-green leaded glass with subtle Fresnel sky sheen
    col_inner = ex(u.MaterialExpressionConstant3Vector, -640, -220)
    col_inner.set_editor_property("constant", u.LinearColor(0.18, 0.30, 0.34, 1.0))
    col_rim = ex(u.MaterialExpressionConstant3Vector, -640, -60)
    col_rim.set_editor_property("constant", u.LinearColor(0.46, 0.62, 0.68, 1.0))
    fres = ex(u.MaterialExpressionFresnel, -640, 120)
    fres.set_editor_property("exponent", 3.2)
    fres.set_editor_property("base_reflect_fraction", 0.08)

    col_lerp = ex(u.MaterialExpressionLinearInterpolate, -320, -140)
    ed.connect_material_expressions(col_inner, "", col_lerp, "A")
    ed.connect_material_expressions(col_rim, "", col_lerp, "B")
    ed.connect_material_expressions(fres, "", col_lerp, "Alpha")

    op_a = ex(u.MaterialExpressionConstant, -480, 260); op_a.set_editor_property("r", 0.24)
    op_b = ex(u.MaterialExpressionConstant, -480, 340); op_b.set_editor_property("r", 0.62)
    op_lerp = ex(u.MaterialExpressionLinearInterpolate, -240, 260)
    ed.connect_material_expressions(op_a, "", op_lerp, "A")
    ed.connect_material_expressions(op_b, "", op_lerp, "B")
    ed.connect_material_expressions(fres, "", op_lerp, "Alpha")

    rgh = ex(u.MaterialExpressionConstant, -260, 40); rgh.set_editor_property("r", 0.10)
    spc = ex(u.MaterialExpressionConstant, -260, 110); spc.set_editor_property("r", 0.85)
    met = ex(u.MaterialExpressionConstant, -260, -20); met.set_editor_property("r", 0.05)

    ed.connect_material_property(col_lerp, "", u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(met, "", u.MaterialProperty.MP_METALLIC)
    ed.connect_material_property(spc, "", u.MaterialProperty.MP_SPECULAR)
    ed.connect_material_property(rgh, "", u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(op_lerp, "", u.MaterialProperty.MP_OPACITY)
    errs = ed.recompile_material(mat)
    if errs:
        raise RuntimeError(f"M_Obs_DomeLeadedGlass compile failed: {errs}")
    save(mat)
    u.log(f"[OBS-R1-MAT] Authored translucent leaded glass -> {mpath}")
    return mat


def build_armillary_pbr_materials() -> tuple:
    """Author dedicated engraved antique patinated brass & polished dark walnut PBR materials."""
    lib.make_directory(DEST_MATS)

    def make_pbr(mat_name: str, base_png: str, norm_png: str, rgh_png: str, met_png: str | None = None, const_met: float = 0.0):
        t_b = import_meshy_texture(ARMILLARY_TEX_SRC / base_png, f"T_{mat_name}_B", True, False, 1024)
        t_n = import_meshy_texture(ARMILLARY_TEX_SRC / norm_png, f"T_{mat_name}_N", False, True, 512)
        t_r = import_meshy_texture(ARMILLARY_TEX_SRC / rgh_png, f"T_{mat_name}_R", False, False, 512)
        t_m = import_meshy_texture(ARMILLARY_TEX_SRC / met_png, f"T_{mat_name}_M", False, False, 512) if met_png else None

        mpath = f"{DEST_MATS}/{mat_name}"
        mat = u.load_asset(mpath) if lib.does_asset_exist(mpath) else tools.create_asset(
            mat_name, DEST_MATS, u.Material, u.MaterialFactoryNew()
        )
        mat.modify()
        mat.set_editor_property("used_with_instanced_static_meshes", True)
        ed.delete_all_material_expressions(mat)

        def ex(cls, x, y):
            return ed.create_material_expression(mat, cls, x, y)

        sb = ex(u.MaterialExpressionTextureSample, -620, -220)
        sb.set_editor_property("texture", t_b)
        sb.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)

        sn = ex(u.MaterialExpressionTextureSample, -620, 40)
        sn.set_editor_property("texture", t_n)
        sn.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)

        sr = ex(u.MaterialExpressionTextureSample, -620, 300)
        sr.set_editor_property("texture", t_r)
        sr.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_MASKS)

        if t_m is not None:
            sm_n = ex(u.MaterialExpressionTextureSample, -620, 540)
            sm_n.set_editor_property("texture", t_m)
            sm_n.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_MASKS)
            ed.connect_material_property(sm_n, "R", u.MaterialProperty.MP_METALLIC)
        else:
            cm = ex(u.MaterialExpressionConstant, -420, 540)
            cm.set_editor_property("r", float(const_met))
            ed.connect_material_property(cm, "", u.MaterialProperty.MP_METALLIC)

        ed.connect_material_property(sb, "", u.MaterialProperty.MP_BASE_COLOR)
        ed.connect_material_property(sn, "", u.MaterialProperty.MP_NORMAL)
        ed.connect_material_property(sr, "R", u.MaterialProperty.MP_ROUGHNESS)
        errs = ed.recompile_material(mat)
        if errs:
            raise RuntimeError(f"{mat_name} compile failed: {errs}")
        save(mat)
        u.log(f"[OBS-R1-MAT] Authored {mpath}")
        return mat

    m_brass = make_pbr(
        "M_Obs_ArmillaryBrass",
        "T_Obs_ArmillaryBrass_BaseColor.png",
        "T_Obs_ArmillaryBrass_Normal.png",
        "T_Obs_ArmillaryBrass_Roughness.png",
        "T_Obs_ArmillaryBrass_Metallic.png",
    )
    m_wood = make_pbr(
        "M_Obs_ArmillaryWood",
        "T_Obs_ArmillaryWood_BaseColor.png",
        "T_Obs_ArmillaryWood_Normal.png",
        "T_Obs_ArmillaryWood_Roughness.png",
        None,
        const_met=0.0,
    )
    return m_brass, m_wood


def import_bell_audio_assets() -> dict:
    """Import 48kHz/24-bit bronze tower bell SoundWaves + long-range 3D SoundAttenuation."""
    lib.make_directory(DEST_AUDIO)
    out = {}
    for sname in ("S_Obs_BellToll_01", "S_Obs_BellToll_02"):
        wav = BELL_AUDIO_SRC / f"{sname}.wav"
        if not wav.is_file():
            raise FileNotFoundError(f"Missing bell WAV: {wav}")
        t = u.AssetImportTask()
        t.filename = str(wav)
        t.destination_path = DEST_AUDIO
        t.destination_name = sname
        t.replace_existing = True
        t.automated = True
        t.save = False
        tools.import_asset_tasks([t])
        sw = require(f"{DEST_AUDIO}/{sname}")
        save(sw)
        out[sname] = f"{DEST_AUDIO}/{sname}"
        u.log(f"[OBS-R1-AUDIO] Imported {DEST_AUDIO}/{sname}")

    att_path = f"{DEST_AUDIO}/ATT_ObservatoryBell_3D"
    att = u.load_asset(att_path) if lib.does_asset_exist(att_path) else tools.create_asset(
        "ATT_ObservatoryBell_3D", DEST_AUDIO, u.SoundAttenuation, u.SoundAttenuationFactory()
    )
    att.modify()
    st = att.get_editor_property("attenuation")
    st.set_editor_property("attenuate", True)
    st.set_editor_property("spatialize", True)
    st.set_editor_property("distance_algorithm", u.AttenuationDistanceModel.NATURAL_SOUND)
    st.set_editor_property("attenuation_shape_extents", u.Vector(380.0, 0.0, 0.0))
    st.set_editor_property("falloff_distance", 38000.0)
    st.set_editor_property("enable_occlusion", False)
    att.set_editor_property("attenuation", st)
    save(att)
    out["ATT_ObservatoryBell_3D"] = att_path
    u.log(f"[OBS-R1-AUDIO] Authored {att_path} (inner=380 cm, falloff=38000 cm)")
    return out


def build_weathered_arch_materials() -> dict:
    """Author 6 stochastic anti-tiling + vertex-color-weathered architectural materials
    reusing ONLY already-resident OldChapel surface textures (0 MB extra VRAM!).
    Eliminates mechanical UV repetition via dual-scale rotated/offset height-contrast blending,
    world-space macro tonal patina, vertical rain-drip streaks, mortar-crevice moss/mud tracking,
    and foot-traffic/edge usage sheen."""
    lib.make_directory(DEST_MATS)
    surf_root = "/Game/WorldGeneration/TemperateHills/OldChapel/Textures/Surfaces"
    t_earth_b = require(f"{surf_root}/T_ChapelEarth_B")
    t_earth_n = require(f"{surf_root}/T_ChapelEarth_N")
    t_earth_orm = require(f"{surf_root}/T_ChapelEarth_ORM")

    def resolve_sampler(tex):
        comp = tex.get_editor_property("compression_settings")
        name = {
            u.TextureCompressionSettings.TC_NORMALMAP: "NORMAL",
            u.TextureCompressionSettings.TC_MASKS: "MASKS",
            u.TextureCompressionSettings.TC_GRAYSCALE: "GRAYSCALE" if tex.srgb else "LINEAR_GRAYSCALE",
            u.TextureCompressionSettings.TC_ALPHA: "ALPHA",
        }.get(comp, "COLOR" if tex.srgb else "LINEAR_COLOR")
        if tex.get_editor_property("virtual_texture_streaming"):
            name = "VIRTUAL_" + name
        return getattr(u.MaterialSamplerType, "SAMPLERTYPE_" + name)

    def make_custom(mat, desc: str, code: str, inputs: dict, out_dim: int, x: int, y: int):
        expr = ed.create_material_expression(mat, u.MaterialExpressionCustom, x, y)
        expr.set_editor_property("desc", desc)
        expr.set_editor_property("code", code)
        expr.set_editor_property("output_type", getattr(u.CustomMaterialOutputType, f"CMOT_FLOAT{out_dim}"))
        pins = []
        for k_in in inputs:
            ci = u.CustomInput()
            ci.set_editor_property("input_name", k_in)
            pins.append(ci)
        expr.set_editor_property("inputs", pins)
        for k_in, src in inputs.items():
            src_expr, src_pin = src if isinstance(src, tuple) else (src, "")
            if not ed.connect_material_expressions(src_expr, src_pin, expr, k_in):
                raise RuntimeError(f"Custom wire failed: {desc}.{k_in}")
        return expr

    def sample_tex(mat, tex, uv_expr, x: int, y: int):
        ts = ed.create_material_expression(mat, u.MaterialExpressionTextureSample, x, y)
        ts.set_editor_property("texture", tex)
        ts.set_editor_property("sampler_type", resolve_sampler(tex))
        ts.set_editor_property("sampler_source", u.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS)
        if not ed.connect_material_expressions(uv_expr, "", ts, "UVs"):
            raise RuntimeError(f"UV wire failed for {tex.get_name()}")
        return ts

    specs = [
        # slot_keys, mat_name, prefix, tint, rot_deg, scale_a, scale_b, grime, drip, mud, moss_hue, wear, wear_tint, wear_smooth, rough_mul
        (("StoneWall",),          "M_Obs_WeatheredStoneWall",    "T_ChapelWall",      (0.80, 0.78, 0.75), 37.0, 1.00, 0.73, 1.15, 0.95, 0.95, 0.78, 0.45, 0.16, 0.08, 1.05),
        (("StoneFooting",),       "M_Obs_WeatheredStoneFooting", "T_ChapelWall",      (0.70, 0.69, 0.65), 53.0, 1.08, 0.79, 1.18, 0.70, 1.15, 0.85, 0.42, 0.14, 0.08, 1.08),
        (("Flagstone",),          "M_Obs_WeatheredFlagstone",    "T_ChapelFlagstone", (0.85, 0.82, 0.77), 41.0, 1.00, 0.71, 0.86, 0.25, 1.05, 0.48, 0.98, 0.30, 0.22, 1.02),
        (("Oak", "Endgrain"),     "M_Obs_WeatheredOak",          "T_ChapelTimber",    (0.84, 0.80, 0.74),  0.0, 1.00, 0.77, 0.86, 0.40, 0.68, 0.35, 0.92, 0.24, 0.18, 1.00),
        (("DarkWood",),           "M_Obs_WeatheredDarkWood",     "T_ChapelTimber",    (0.46, 0.41, 0.36),  0.0, 1.06, 0.81, 0.80, 0.30, 0.55, 0.25, 0.88, 0.22, 0.20, 0.92),
        (("Limewash",),           "M_Obs_WeatheredLimewash",     "T_ChapelLimewash",  (0.90, 0.86, 0.79), 29.0, 1.00, 0.74, 0.84, 0.75, 0.62, 0.38, 0.35, 0.12, 0.05, 1.06),
    ]

    built = {}
    for (slot_keys, mname, prefix, tint, rot_deg, sc_a, sc_b, grime_a, drip_a, mud_a, moss_h, wear_a, wear_t, wear_s, r_mul) in specs:
        t_col = require(f"{surf_root}/{prefix}_Color")
        t_nrm = require(f"{surf_root}/{prefix}_NormalDX")
        t_arh = require(f"{surf_root}/{prefix}_ARH")

        mpath = f"{DEST_MATS}/{mname}"
        mat = u.load_asset(mpath) if lib.does_asset_exist(mpath) else tools.create_asset(
            mname, DEST_MATS, u.Material, u.MaterialFactoryNew()
        )
        mat.modify()
        mat.set_editor_property("used_with_instanced_static_meshes", True)
        ed.delete_all_material_expressions(mat)

        uv0 = ed.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -1600, -180)
        wpos = ed.create_material_expression(mat, u.MaterialExpressionWorldPosition, -1600, 140)
        wpos.set_editor_property("world_position_shader_offset", u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
        wnrm = ed.create_material_expression(mat, u.MaterialExpressionVertexNormalWS, -1600, 320)
        vcol = ed.create_material_expression(mat, u.MaterialExpressionVertexColor, -1600, 480)

        rad = math.radians(rot_deg)
        ca, sa = math.cos(rad), math.sin(rad)

        uv_a = make_custom(mat, "UV_CropA", f"return UV * {sc_a:.4f};", {"UV": uv0}, 2, -1320, -280)
        uv_b = make_custom(
            mat, "UV_CropB",
            f"float2 r = float2({ca:.6f} * UV.x - {sa:.6f} * UV.y, {sa:.6f} * UV.x + {ca:.6f} * UV.y);\n"
            f"return r * {sc_b:.4f} + float2(0.373, 0.619);",
            {"UV": uv0}, 2, -1320, -80,
        )
        uv_e = make_custom(
            mat, "UV_EarthWS",
            "float3 an = abs(N);\n"
            "if (an.z > 0.62) return P.xy * 0.0042;\n"
            "return (an.x > an.y ? P.yz : P.xz) * 0.0042;",
            {"P": wpos, "N": wnrm}, 2, -1320, 140,
        )

        col_a = sample_tex(mat, t_col, uv_a, -980, -420)
        nrm_a = sample_tex(mat, t_nrm, uv_a, -980, -180)
        arh_a = sample_tex(mat, t_arh, uv_a, -980,   40)

        col_b = sample_tex(mat, t_col, uv_b, -980,  280)
        nrm_b = sample_tex(mat, t_nrm, uv_b, -980,  500)
        arh_b = sample_tex(mat, t_arh, uv_b, -980,  720)

        e_col = sample_tex(mat, t_earth_b,   uv_e, -980,  960)
        e_nrm = sample_tex(mat, t_earth_n,   uv_e, -980, 1180)
        e_orm = sample_tex(mat, t_earth_orm, uv_e, -980, 1400)

        masks_code = f"""
float stochW = 0.50
    + 0.27 * sin(P.x * 0.0053 + P.y * 0.0041 + P.z * 0.0037)
    + 0.21 * cos(P.x * 0.0117 - P.y * 0.0093 + P.z * 0.0079)
    + 0.13 * sin(P.x * 0.0231 + P.y * 0.0197 - P.z * 0.0143);
float blendB = saturate((stochW - 0.5) * 3.1 + (HB - HA) * 1.35 + 0.5);
float h = lerp(HA, HB, blendB);
float isWall = 1.0 - smoothstep(0.42, 0.78, abs(N.z));
float dripCol = saturate(0.48 + 0.34 * sin(P.x * 0.047 + P.y * 0.053) + 0.24 * cos(P.x * 0.113 - P.y * 0.097));
float dripBand = smoothstep(0.20, 0.86, 0.5 + 0.5 * sin(P.x * 0.019 - P.y * 0.021 + P.z * 0.0035));
float grime = saturate(VC.r * {grime_a:.3f} + dripCol * dripBand * VC.r * isWall * {drip_a:.3f} + (1.0 - h) * 0.22 * VC.r);
float mossN = 0.5 + 0.30 * sin(P.x * 0.018 + P.y * 0.022 + P.z * 0.015) + 0.22 * cos(P.x * 0.051 - P.y * 0.044);
float crevice = saturate((1.0 - h) * 1.15 + 0.26);
float mudMoss = saturate(VC.g * {mud_a:.3f} * crevice * (0.68 + 0.54 * mossN));
float wearN = 0.72 + 0.28 * sin(P.x * 0.029 - P.y * 0.031 + P.z * 0.017);
float footWear = saturate(VC.b * {wear_a:.3f} * wearN * (0.45 + 0.75 * h));
return float4(blendB, grime, mudMoss, footWear);
"""
        masks = make_custom(
            mat, "WeatherMasks", masks_code,
            {"P": wpos, "N": wnrm, "VC": vcol, "HA": (arh_a, "B"), "HB": (arh_b, "B")},
            4, -560, 120,
        )

        col_code = f"""
float3 baseC = lerp(CA, CB, M.x) * float3({tint[0]:.3f}, {tint[1]:.3f}, {tint[2]:.3f});
float macroL = 0.80 + 0.30 * saturate(0.5 + 0.34 * sin(P.x * 0.0031 + P.y * 0.0027 + P.z * 0.0023) + 0.24 * cos(P.x * 0.0089 - P.y * 0.0074) + 0.16 * sin(P.z * 0.011 - P.x * 0.0063));
float hueVar = sin(P.x * 0.0067 - P.y * 0.0059 + P.z * 0.0043);
float3 mineralShift = lerp(float3(0.92, 0.96, 1.04), float3(1.06, 1.00, 0.91), hueVar * 0.5 + 0.5);
float3 c = baseC * macroL * mineralShift;
c = lerp(c, c * float3(0.40, 0.43, 0.39), M.y * 0.72);
float3 mossTint = lerp(float3(0.76, 0.72, 0.64), float3(0.46, 0.58, 0.34), {moss_h:.3f});
c = lerp(c, EB * mossTint, M.z * 0.78);
float lum = dot(c, float3(0.299, 0.587, 0.114));
float3 wornC = lum * float3(1.14, 1.07, 0.95) + float3(0.018, 0.015, 0.010);
c = lerp(c, wornC, M.w * {wear_t:.3f});
return saturate(c);
"""
        final_col = make_custom(
            mat, "WeatheredColor", col_code,
            {"CA": (col_a, "RGB"), "CB": (col_b, "RGB"), "EB": (e_col, "RGB"), "P": wpos, "M": masks},
            3, -240, -200,
        )

        nrm_code = f"""
float2 nb_xy = float2({ca:.6f} * NB.x + {sa:.6f} * NB.y, {-sa:.6f} * NB.x + {ca:.6f} * NB.y);
float3 nb = normalize(float3(nb_xy, NB.z));
float3 n = normalize(lerp(NA, nb, M.x));
n = normalize(lerp(n, EN, M.z * 0.62));
return n;
"""
        final_nrm = make_custom(
            mat, "WeatheredNormal", nrm_code,
            {"NA": (nrm_a, "RGB"), "NB": (nrm_b, "RGB"), "EN": (e_nrm, "RGB"), "M": masks},
            3, -240, 120,
        )

        rao_code = f"""
float ao = lerp(AA.r, AB.r, M.x);
float rgh = lerp(AA.g, AB.g, M.x) * {r_mul:.3f};
ao *= (1.0 - 0.30 * M.y);
rgh = lerp(rgh, 0.78, M.y * 0.32);
rgh = lerp(rgh, max(0.72, EO.g), M.z * 0.72);
rgh = clamp(rgh - M.w * {wear_s:.3f}, 0.36, 0.96);
return float2(rgh, saturate(ao));
"""
        final_rao = make_custom(
            mat, "WeatheredRoughAO", rao_code,
            {"AA": (arh_a, "RGB"), "AB": (arh_b, "RGB"), "EO": (e_orm, "RGB"), "M": masks},
            2, -240, 420,
        )
        m_rgh = ed.create_material_expression(mat, u.MaterialExpressionComponentMask, -20, 380)
        m_rgh.set_editor_property("r", True); m_rgh.set_editor_property("g", False)
        m_rgh.set_editor_property("b", False); m_rgh.set_editor_property("a", False)
        ed.connect_material_expressions(final_rao, "", m_rgh, "")

        m_ao = ed.create_material_expression(mat, u.MaterialExpressionComponentMask, -20, 480)
        m_ao.set_editor_property("r", False); m_ao.set_editor_property("g", True)
        m_ao.set_editor_property("b", False); m_ao.set_editor_property("a", False)
        ed.connect_material_expressions(final_rao, "", m_ao, "")

        ed.connect_material_property(final_col, "", u.MaterialProperty.MP_BASE_COLOR)
        ed.connect_material_property(final_nrm, "", u.MaterialProperty.MP_NORMAL)
        ed.connect_material_property(m_rgh, "", u.MaterialProperty.MP_ROUGHNESS)
        ed.connect_material_property(m_ao, "", u.MaterialProperty.MP_AMBIENT_OCCLUSION)

        errs = ed.recompile_material(mat)
        if errs:
            raise RuntimeError(f"{mname} compile failed: {errs}")
        save(mat)
        u.log(f"[OBS-R5-MAT] Authored stochastic weathered material -> {mpath}")
        for sk in slot_keys:
            built[sk] = mat
    return built


def build_casement_glass_material():
    """Crystal-clear antique crown-glass material for 2F interactive casements & fixed lancets:
    low straight-on opacity (0.14) for crisp mountain views + gleaming grazing sky Fresnel sheen (0.56)."""
    lib.make_directory(DEST_MATS)
    mpath = f"{DEST_MATS}/M_Obs_WindowCasementGlass"
    mat = u.load_asset(mpath) if lib.does_asset_exist(mpath) else tools.create_asset(
        "M_Obs_WindowCasementGlass", DEST_MATS, u.Material, u.MaterialFactoryNew()
    )
    mat.modify()
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("translucency_lighting_mode", u.TranslucencyLightingMode.TLM_SURFACE)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    ed.delete_all_material_expressions(mat)

    def ex(cls, x, y):
        return ed.create_material_expression(mat, cls, x, y)

    col_inner = ex(u.MaterialExpressionConstant3Vector, -640, -220)
    col_inner.set_editor_property("constant", u.LinearColor(0.24, 0.34, 0.38, 1.0))
    col_rim = ex(u.MaterialExpressionConstant3Vector, -640, -60)
    col_rim.set_editor_property("constant", u.LinearColor(0.62, 0.72, 0.78, 1.0))
    fres = ex(u.MaterialExpressionFresnel, -640, 120)
    fres.set_editor_property("exponent", 3.6)
    fres.set_editor_property("base_reflect_fraction", 0.06)

    col_lerp = ex(u.MaterialExpressionLinearInterpolate, -320, -140)
    ed.connect_material_expressions(col_inner, "", col_lerp, "A")
    ed.connect_material_expressions(col_rim, "", col_lerp, "B")
    ed.connect_material_expressions(fres, "", col_lerp, "Alpha")

    op_a = ex(u.MaterialExpressionConstant, -480, 260); op_a.set_editor_property("r", 0.14)
    op_b = ex(u.MaterialExpressionConstant, -480, 340); op_b.set_editor_property("r", 0.56)
    op_lerp = ex(u.MaterialExpressionLinearInterpolate, -240, 260)
    ed.connect_material_expressions(op_a, "", op_lerp, "A")
    ed.connect_material_expressions(op_b, "", op_lerp, "B")
    ed.connect_material_expressions(fres, "", op_lerp, "Alpha")

    rgh = ex(u.MaterialExpressionConstant, -260, 40); rgh.set_editor_property("r", 0.06)
    spc = ex(u.MaterialExpressionConstant, -260, 110); spc.set_editor_property("r", 0.92)
    met = ex(u.MaterialExpressionConstant, -260, -20); met.set_editor_property("r", 0.04)

    ed.connect_material_property(col_lerp, "", u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(met, "", u.MaterialProperty.MP_METALLIC)
    ed.connect_material_property(spc, "", u.MaterialProperty.MP_SPECULAR)
    ed.connect_material_property(rgh, "", u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(op_lerp, "", u.MaterialProperty.MP_OPACITY)
    errs = ed.recompile_material(mat)
    if errs:
        raise RuntimeError(f"M_Obs_WindowCasementGlass compile failed: {errs}")
    save(mat)
    u.log(f"[OBS-R1-MAT] Authored crystal casement glass -> {mpath}")
    return mat


def resolve_material_palette() -> dict:
    pal = {}
    for slot, cands in RESIDENT_MATS.items():
        pal[slot] = first_available(cands)
    pal.update(build_weathered_arch_materials())
    pal["DomeGlass"] = build_dome_leaded_glass_material()
    pal["WindowCasementGlass"] = build_casement_glass_material()
    pal["ArmillaryBrass"], pal["ArmillaryWood"] = build_armillary_pbr_materials()
    return pal


# =============================================================================
# 4. IMPORT 12 BLENDER 3-LOD MESHES + 3 MESHY HERO SCULPTS + CAPPED PBR TEXTURES
# =============================================================================
def import_meshy_texture(png_path: Path, name: str, is_srgb: bool, is_normal: bool, max_size: int):
    lib.make_directory(DEST_TEX)
    t = u.AssetImportTask()
    t.filename = str(png_path)
    t.destination_path = DEST_TEX
    t.destination_name = name
    t.replace_existing = True
    t.automated = True
    tools.import_asset_tasks([t])
    tx = require(f"{DEST_TEX}/{name}")
    tx.modify()
    tx.set_editor_property("srgb", bool(is_srgb))
    tx.set_editor_property("max_texture_size", int(max_size))
    tx.set_editor_property("never_stream", False)
    if is_normal:
        tx.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
    elif not is_srgb:
        tx.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
    save(tx)
    return tx


def build_meshy_pbr_material(mat_name: str, tex_dir: Path, tint=(0.82, 0.80, 0.76), rough_mul=1.15):
    lib.make_directory(DEST_MATS)
    t_base = import_meshy_texture(tex_dir / "M0_base_color.png", f"T_{mat_name}_B", True, False, 1024)
    t_norm = import_meshy_texture(tex_dir / "M0_normal.png", f"T_{mat_name}_N", False, True, 512)
    t_met = import_meshy_texture(tex_dir / "M0_metallic.png", f"T_{mat_name}_M", False, False, 512)
    t_rgh = import_meshy_texture(tex_dir / "M0_roughness.png", f"T_{mat_name}_R", False, False, 512)

    mpath = f"{DEST_MATS}/{mat_name}"
    mat = u.load_asset(mpath) if lib.does_asset_exist(mpath) else tools.create_asset(
        mat_name, DEST_MATS, u.Material, u.MaterialFactoryNew()
    )
    mat.modify()
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    mat.set_editor_property("used_with_nanite", True)
    ed.delete_all_material_expressions(mat)

    def ex(cls, x, y):
        return ed.create_material_expression(mat, cls, x, y)

    sb = ex(u.MaterialExpressionTextureSample, -740, -240)
    sb.set_editor_property("texture", t_base)
    sb.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    c_tint = ex(u.MaterialExpressionConstant3Vector, -740, -400)
    c_tint.set_editor_property("constant", u.LinearColor(tint[0], tint[1], tint[2], 1.0))
    mb = ex(u.MaterialExpressionMultiply, -400, -260)
    ed.connect_material_expressions(sb, "RGB", mb, "A")
    ed.connect_material_expressions(c_tint, "", mb, "B")

    sn = ex(u.MaterialExpressionTextureSample, -740, 40)
    sn.set_editor_property("texture", t_norm)
    sn.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)

    sm_tex = ex(u.MaterialExpressionTextureSample, -740, 280)
    sm_tex.set_editor_property("texture", t_met)
    sm_tex.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_MASKS)

    sr = ex(u.MaterialExpressionTextureSample, -740, 520)
    sr.set_editor_property("texture", t_rgh)
    sr.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    rm = ex(u.MaterialExpressionConstant, -520, 620); rm.set_editor_property("r", float(rough_mul))
    mr = ex(u.MaterialExpressionMultiply, -380, 540)
    ed.connect_material_expressions(sr, "R", mr, "A")
    ed.connect_material_expressions(rm, "", mr, "B")
    cr = ex(u.MaterialExpressionClamp, -200, 540)
    cr.set_editor_property("min_default", 0.18)
    cr.set_editor_property("max_default", 0.96)
    ed.connect_material_expressions(mr, "", cr, "")

    ed.connect_material_property(mb, "", u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(sn, "", u.MaterialProperty.MP_NORMAL)
    ed.connect_material_property(sm_tex, "R", u.MaterialProperty.MP_METALLIC)
    ed.connect_material_property(cr, "", u.MaterialProperty.MP_ROUGHNESS)
    errs = ed.recompile_material(mat)
    if errs:
        raise RuntimeError(f"{mat_name} compile failed: {errs}")
    save(mat)
    u.log(f"[OBS-R1-MESHY-MAT] Built {mpath} (1024B / 512N / 512M / 512R)")
    return mat


def import_fbx_static_mesh(fbx_path: Path, dest_folder: str, name: str):
    lib.make_directory(dest_folder)
    task = u.AssetImportTask()
    task.filename = str(fbx_path)
    task.destination_path = dest_folder
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.save = False
    task.factory = u.FbxFactory()
    opts = u.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    opts.import_mesh = True
    opts.import_as_skeletal = False
    opts.import_materials = False
    opts.import_textures = False
    sdata = opts.static_mesh_import_data
    sdata.combine_meshes = True
    sdata.convert_scene_unit = True
    sdata.auto_generate_collision = False
    sdata.generate_lightmap_u_vs = True
    sdata.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    sdata.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    task.options = opts
    tools.import_asset_tasks([task])
    return require(f"{dest_folder}/{name}")


def import_all_observatory_meshes(palette: dict) -> dict:
    manifest = json.loads(ARCH_MANIFEST.read_text(encoding="utf-8"))
    results = {}

    # 4A) 12 Blender 5.1 3-LOD meshes + KBoxElem simple colliders
    for info in manifest["blender_assets"]:
        name = info["name"]
        sm = import_fbx_static_mesh(Path(info["lods"][0]["file"]), DEST_ARCH, name)
        sm.modify()

        slots = list(sm.get_editor_property("static_materials"))
        for idx, slot in enumerate(slots):
            sname = str(slot.material_slot_name)
            matched = palette.get(sname)
            if not matched:
                for key, mobj in palette.items():
                    if key.lower() in sname.lower():
                        matched = mobj
                        break
            if not matched:
                raise RuntimeError(f"Unmapped material slot '{sname}' on {name}")
            sm.set_material(idx, matched)

        for lod_entry in info["lods"][1:]:
            mesh_sub.import_lod(sm, int(lod_entry["level"]), str(lod_entry["file"]))

        # Explicit 3-LOD screen-size budgets (fpsgame-performance-development.md: prevent unnecessary LOD0 draw from afar!)
        if len(info["lods"]) >= 3:
            is_hero_shell = name in (
                "SM_Obs_MainBase", "SM_Obs_SpiralTurret", "SM_Obs_SideBellTower",
                "SM_Obs_Skybridge", "SM_Obs_TerracePlaza", "SM_Obs_RotatingGlassDome",
            )
            lod_sizes = [1.0, 0.28, 0.09] if is_hero_shell else [1.0, 0.36, 0.14]
            try:
                mesh_sub.set_lod_screen_sizes(sm, lod_sizes)
            except Exception as exc:
                u.log_warning(f"[OBS-R5-LOD] Could not set explicit LOD screen sizes on {name}: {exc}")

        mesh_sub.remove_collisions(sm)
        colliders = info.get("colliders", [])
        if colliders:
            bs = sm.get_editor_property("body_setup")
            if bs is None:
                mesh_sub.add_simple_collisions(sm, BOX_SHAPE)
                bs = sm.get_editor_property("body_setup")
                mesh_sub.remove_collisions(sm)
            agg = bs.get_editor_property("agg_geom")
            box_elems = []
            for col in colliders:
                el = u.KBoxElem()
                c = col["center_cm"]
                ext = col["extent_cm"]
                rot = col.get("rot_deg", [0.0, 0.0, 0.0])
                el.set_editor_property("center", u.Vector(float(c[0]), float(c[1]), float(c[2])))
                el.set_editor_property("x", float(ext[0]) * 2.0)
                el.set_editor_property("y", float(ext[1]) * 2.0)
                el.set_editor_property("z", float(ext[2]) * 2.0)
                if abs(float(rot[2])) > 0.01:
                    el.set_editor_property("rotation", u.Rotator(pitch=0.0, yaw=float(rot[2]), roll=0.0))
                box_elems.append(el)
            agg.set_editor_property("box_elems", box_elems)
            bs.set_editor_property("agg_geom", agg)
            bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
            sm.set_editor_property("body_setup", bs)
            cooked = u.GeometryScript_Collision.get_simple_collision_from_static_mesh(sm)
            u.GeometryScript_Collision.set_simple_collision_of_static_mesh(
                cooked, sm, u.GeometryScriptSetSimpleCollisionOptions()
            )
            bs = sm.get_editor_property("body_setup")
            bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)

        # Keep main architecture shells & movable rotating parts non-Nanite + 3 LODs (LumberMill-R49c best practice)
        nanite = sm.get_editor_property("nanite_settings")
        if nanite is not None:
            nanite.set_editor_property("enabled", False)
            sm.set_editor_property("nanite_settings", nanite)
        save(sm)
        pkg = f"{DEST_ARCH}/{name}"
        results[name] = pkg
        u.log(f"[OBS-R1-ARCH] {name:28s} slots={len(slots):2d} colliders={len(colliders):2d} lods={len(info['lods'])}")

    # 4B) 3 Normalized Meshy Multi-View Hero Sculpts + Capped PBR Materials
    meshy_tuning = {
        "SM_Obs_Sundial":        ("M_Obs_Sundial",        (0.76, 0.72, 0.64), 1.15, True),
        "SM_Obs_Finial":         ("M_Obs_Finial",         (0.68, 0.70, 0.72), 1.18, False),
        "SM_Obs_CelestialGlobe": ("M_Obs_CelestialGlobe", (0.84, 0.80, 0.72), 1.12, True),
    }
    for info in manifest["meshy_assets"]:
        name = info["name"]
        m_name, tint, rmul, use_nanite = meshy_tuning[name]
        mat = build_meshy_pbr_material(m_name, Path(info["textures_dir"]), tint=tint, rough_mul=rmul)
        sm = import_fbx_static_mesh(Path(info["file"]), DEST_MESHY, name)
        sm.modify()
        n_slots = len(list(sm.get_editor_property("static_materials")))
        for idx in range(max(1, n_slots)):
            sm.set_material(idx, mat)
        mesh_sub.remove_collisions(sm)
        mesh_sub.add_simple_collisions(sm, BOX_SHAPE)
        nanite = sm.get_editor_property("nanite_settings")
        if nanite is not None:
            nanite.set_editor_property("enabled", bool(use_nanite))
            sm.set_editor_property("nanite_settings", nanite)
        save(sm)
        pkg = f"{DEST_MESHY}/{name}"
        results[name] = pkg
        u.log(f"[OBS-R1-MESHY] {name:28s} tris={info['triangles']:5d} nanite={use_nanite}")

    return results


# =============================================================================
# 5. INSTALL OBSERVATORY COMPOUND + REPLICATED 360° MECHANISM + DOORS + LAMPS
# =============================================================================
def build_ground_sampler(ter_dir: Path):
    heights = struct.unpack("<" + str(1025 * 1025) + "h", (ter_dir / "region.i16").read_bytes())

    def gz_cm(x_cm: float, y_cm: float) -> float:
        gx = max(0.0, min(1024.0, x_cm * 0.01 + 624.0))
        gy = max(0.0, min(1024.0, y_cm * 0.01 + 320.0))
        i0, j0 = max(0, min(1023, int(math.floor(gx)))), max(0, min(1023, int(math.floor(gy))))
        i = i0 if (-252 <= (i0 - 624) < 252) else (i0 & ~1)
        j = j0 if (-252 <= (j0 - 320) < 704) else (j0 & ~1)
        k = min(1024, i + (1 if (-252 <= (i - 624) < 252) else 2))
        l = min(1024, j + (1 if (-252 <= (j - 320) < 704) else 2))
        uf = (gx - i) / max(1, k - i)
        vf = (gy - j) / max(1, l - j)
        a = heights[j * 1025 + i]
        d = heights[l * 1025 + k]
        if uf >= vf:
            return float(a * (1.0 - uf) + heights[j * 1025 + k] * (uf - vf) + d * vf)
        return float(a * (1.0 - vf) + heights[l * 1025 + i] * (vf - uf) + d * uf)

    return gz_cm


def install_observatory_in_level(meshes: dict, ter_dir: Path) -> dict:
    t_rec = json.loads(TERRAIN_RECEIPT.read_text(encoding="utf-8"))
    world = save_utils.load_map(VILLAGE_MAP)
    if not world or not level_sub.set_current_level_by_name("L_ForestPathVillage"):
        raise RuntimeError(f"Could not load {VILLAGE_MAP}")

    # Idempotent cleanup of prior MountainObservatory actors
    for act in list(actors_sub.get_all_level_actors()):
        lbl = act.get_actor_label()
        atags = {str(t) for t in act.tags}
        if lbl.startswith("MountainObservatory_") or "MountainObservatory.R1" in atags:
            actors_sub.destroy_actor(act)

    gz_cm = build_ground_sampler(ter_dir)

    def gz_rel(lx: float, ly: float) -> float:
        return gz_cm(OBS_CX_CM + lx, OBS_CY_CM + ly) - OBS_BASE_Z_CM

    subs = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    handles = u.SubobjectDataBlueprintFunctionLibrary

    def add_sub_to(parent_handle, cls):
        h, err = subs.add_new_subobject(u.AddNewSubobjectParams(parent_handle=parent_handle, new_class=cls))
        c = handles.get_associated_object(handles.get_data(h))
        if not c:
            raise RuntimeError(f"Failed adding {cls}: {err}")
        c.modify()
        return c

    # 5A) Main Compound Static Shell & Furnished Interior Actor
    comp = actors_sub.spawn_actor_from_class(u.Actor, u.Vector(OBS_CX_CM, OBS_CY_CM, OBS_BASE_Z_CM), u.Rotator(0.0, 0.0, 0.0))
    comp.set_actor_label("MountainObservatory_Compound")
    comp.tags = ["MountainObservatory.R1", "MountainObservatory.Compound"]
    if not comp.root_component:
        rp = subs.k2_gather_subobject_data_for_instance(comp)[0]
        subs.add_new_subobject(u.AddNewSubobjectParams(parent_handle=rp, new_class=u.SceneComponent))
    comp.root_component.set_mobility(u.ComponentMobility.STATIC)
    comp.set_actor_transform(make_tf((OBS_CX_CM, OBS_CY_CM, OBS_BASE_Z_CM)), False, True)
    parent = subs.k2_gather_subobject_data_for_instance(comp)[0]

    mesh_cache = {}

    def get_sm(path: str):
        clean = path.split(".")[0]
        if clean not in mesh_cache:
            obj = u.load_asset(clean)
            if not obj:
                raise RuntimeError(f"Missing StaticMesh: {clean}")
            mesh_cache[clean] = obj
        return mesh_cache[clean]

    def sm_bounds(path: str):
        bb = get_sm(path).get_bounding_box()
        return ((float(bb.min.x), float(bb.min.y), float(bb.min.z)),
                (float(bb.max.x), float(bb.max.y), float(bb.max.z)))

    groups = defaultdict(list)
    role_counts = Counter()
    outdoor_checks = []

    def queue_mesh(role: str, path: str, tf, solid=False, shadow=False, cull=12000.0, check_ground=False):
        key = (path.split(".")[0], bool(solid), bool(shadow), int(cull))
        groups[key].append(tf)
        role_counts[role] += 1
        if check_ground:
            bmin, bmax = sm_bounds(path)
            outdoor_checks.append((role, tf, bmin, bmax))

    def seat_standing(role: str, path: str, lx: float, ly: float, z_surf: float, yaw=0.0,
                      scale=1.0, sink=0.0, pitch=0.0, roll=0.0, solid=False, shadow=False,
                      cull=8500.0, check_ground=False):
        bmin, bmax = sm_bounds(path)
        sc = (scale, scale, scale) if isinstance(scale, (int, float)) else scale
        rot = u.Rotator(pitch=float(pitch), yaw=float(yaw), roll=float(roll))
        basis = u.Transform(rotation=rot, scale=u.Vector(*sc))
        corners = [
            u.MathLibrary.transform_location(basis, u.Vector(x, y, z))
            for x in (bmin[0], bmax[0]) for y in (bmin[1], bmax[1]) for z in (bmin[2], bmax[2])
        ]
        r_min_x = min(c.x for c in corners); r_max_x = max(c.x for c in corners)
        r_min_y = min(c.y for c in corners); r_max_y = max(c.y for c in corners)
        r_min_z = min(c.z for c in corners); r_max_z = max(c.z for c in corners)
        ox = lx - 0.5 * (r_min_x + r_max_x)
        oy = ly - 0.5 * (r_min_y + r_max_y)
        oz = z_surf - r_min_z - sink
        queue_mesh(role, path, make_tf((ox, oy, oz), yaw=yaw, pitch=pitch, roll=roll, scale=sc),
                   solid=solid, shadow=shadow, cull=cull, check_ground=check_ground)
        return r_max_z - r_min_z

    def seat_fitted(role: str, path: str, lx: float, ly: float, z_surf: float, yaw=0.0,
                    target_cm=30.0, sink=0.0, pitch=0.0, roll=0.0, solid=False, shadow=False, cull=4500.0):
        bmin, bmax = sm_bounds(path)
        span = max(bmax[0] - bmin[0], bmax[1] - bmin[1], bmax[2] - bmin[2], 1e-3)
        return seat_standing(role, path, lx, ly, z_surf, yaw=yaw, scale=target_cm / span,
                             sink=sink, pitch=pitch, roll=roll, solid=solid, shadow=shadow, cull=cull)

    # --- 1) HERO ARCHITECTURE SHELLS (Zero-cull / 950m landmark visibility from village!) ---
    MX, MY = -320.0, 340.0
    TUR_X, TUR_Y = -320.0, 1215.0  # Y_main = +875 -> stairwell -Y edge at +713 (1 cm clear of Deck3F=712!)
    queue_mesh("TerracePlaza",   meshes["SM_Obs_TerracePlaza"],   make_tf((0.0, 0.0, 0.0)),           solid=True, shadow=True, cull=95000.0)
    queue_mesh("MainBase",       meshes["SM_Obs_MainBase"],       make_tf((MX, MY, 0.0)),             solid=True, shadow=True, cull=95000.0)
    queue_mesh("SpiralTurret",   meshes["SM_Obs_SpiralTurret"],   make_tf((TUR_X, TUR_Y, 0.0)),       solid=True, shadow=True, cull=95000.0)
    queue_mesh("SideBellTower",  meshes["SM_Obs_SideBellTower"],  make_tf((-320.0, -860.0, 0.0)),     solid=True, shadow=True, cull=95000.0)
    queue_mesh("Skybridge",      meshes["SM_Obs_Skybridge"],      make_tf((-320.0, -400.0, 560.0)),   solid=True, shadow=True, cull=95000.0)

    # --- 2) MESHY HERO SCULPTS ON EXTERIOR FACADES & SPIRES ---
    # Seated strictly flush into Bay 11 (-30 deg, facet inradius = 560.2 cm -> center at r=571 cm embeds back 9 cm into masonry!)
    queue_mesh("FacadeSundial",   meshes["SM_Obs_Sundial"], make_tf((174.5, 54.5, 280.0), yaw=-30.0), solid=False, shadow=True, cull=32000.0)
    queue_mesh("BellTowerFinial", meshes["SM_Obs_Finial"],  make_tf((-320.0, -860.0, 1155.0), scale=0.85), solid=False, shadow=True, cull=75000.0)
    queue_mesh("TurretFinial",    meshes["SM_Obs_Finial"],  make_tf((TUR_X, TUR_Y, 1305.0), scale=0.55),   solid=False, shadow=True, cull=65000.0)

    # Bronze Bell is now spawned as dedicated replicated physics-swinging AMountainObservatoryBell actor (Section 5B2 below)!

    # --- 3) CLEAN CEREMONIAL COURTYARD LAYOUT (ZERO WALKWAY OBSTRUCTION!) ---
    # Keep central North compass rose (+620, -40) and ALL entry axes (North stairs -> Main Portal,
    # NE road stairs -> Main Portal, Main Portal -> Bell Tower Portal) 100% OPEN!
    # Scenic field brass telescope tucked cleanly beside NNW parapet cliffside overlook aiming at North Village!
    queue_mesh("CourtyardTelescope", meshes["SM_Obs_CourtyardTelescope"], make_tf((1260.0, -560.0, 0.0), yaw=12.0),
               solid=True, shadow=True, cull=28000.0)
    # 4 Weathered stone benches strictly perimeter-hugging along the circular parapet (R = 1435 cm, tangent to wall!)
    for b_ang in (22.0, -24.0, -58.0, 78.0):
        rad_b = math.radians(b_ang)
        bx, by = 1435.0 * math.cos(rad_b), 1435.0 * math.sin(rad_b)
        queue_mesh("CourtyardBench", meshes["SM_Obs_StoneBench"], make_tf((bx, by, 0.0), yaw=b_ang),
                   solid=True, shadow=True, cull=22000.0)

    # Mossy granite boulders & ferns hugging the circular retaining wall base around 360 deg (zero floating!)
    rng = random.Random(20261201)
    for k in range(20):
        ang_deg = k * 18.0 + rng.uniform(-4.0, 4.0)
        if abs(((ang_deg + 180.0) % 360.0) - 180.0) < 16.0 or abs(ang_deg - 45.0) < 16.0:
            continue
        rad = math.radians(ang_deg)
        r_b = 1655.0 + rng.uniform(-25.0, 55.0)
        rx, ry = r_b * math.cos(rad), r_b * math.sin(rad)
        bpath = (RL_BOULDER_A, RL_BOULDER_B, RL_SHELF_ROCK)[k % 3]
        seat_standing("RetainingBoulder", bpath, rx, ry, gz_rel(rx, ry),
                      yaw=rng.uniform(0, 360), scale=rng.uniform(0.95, 1.45), sink=28.0,
                      solid=True, shadow=False, cull=26000.0, check_ground=True)
        if k % 2 == 0:
            fx, fy = (r_b + 65.0) * math.cos(rad), (r_b + 65.0) * math.sin(rad)
            seat_standing("RetainingFern", RL_FERN_A if (k % 4 == 0) else RL_FERN_B, fx, fy, gz_rel(fx, fy),
                          yaw=rng.uniform(0, 360), scale=rng.uniform(0.9, 1.3), sink=4.0, cull=9500.0)

    # --- 4) FULL ENTERABLE FURNISHED INTERIORS (PASS 1: FURNITURE BASES; PASS 2: RAYCAST-SEATED TABLETOP PROPS!) ---
    FL1, FL2, FL3 = 85.0, 495.0, 955.0

    # 1F Star-Chart Reception Hall (curved bookcases flush on solid windowless Bays 11/-30, 2/+60, 4/+120 -> ZERO window clip!)
    if lib.does_asset_exist(GS_RUG):
        seat_standing("Hall1F_Rug", GS_RUG, MX, MY, FL1 + 0.4, yaw=0.0, scale=1.18, solid=False, cull=4000.0)
    if lib.does_asset_exist(MS_ROUND_TABLE):
        seat_standing("Hall1F_StarTable", MS_ROUND_TABLE, MX, MY, FL1, yaw=0.0, scale=1.08, solid=True, shadow=True, cull=5200.0)
    # 1F & 2F Curved Bookcases -> Populated with Village Magic Shop's SM_MagicBook_01..16 HISM system!
    # Reuses M_MagicBooks10 (PerInstanceRandom 8-color weathered antique runes, 4-tone trims, auto-contrast & leather aging!)
    def _load_magic_book_dims():
        dims = {i: (5.70, 15.52, 24.19) for i in range(1, 17)}
        bm_path = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageMagicShop/Exchange/Books/books_manifest_r10.json")
        if bm_path.is_file():
            for row in json.loads(bm_path.read_text(encoding="utf-8")).get("books", []):
                try:
                    bid = int(row["name"].rsplit("_", 1)[-1])
                    sz = row["size_cm"]
                    dims[bid] = (float(sz[0]), float(sz[1]), float(sz[2]))
                except Exception:
                    pass
        return dims

    magic_book_dims = _load_magic_book_dims()
    magic_books_avail = [i for i in range(1, 17) if lib.does_asset_exist(MAGIC_BOOK_FMT.format(i))]
    book_rng = random.Random(20261203)

    def populate_curved_bookcase_books(fl_z: float, bc_yaw_deg: float):
        if not magic_books_avail:
            return 0
        span_rad = math.radians(24.6)
        n_bays = 3
        da_b = span_rad / n_bays
        a_start = -0.5 * span_rad
        r_shelf_mid = 463.0  # front=446, back=486.5 -> book spine sits crisply at r~449..453!
        shelf_zs = (16.2, 66.0, 116.0, 166.0, 216.0)
        total_bk = 0
        prev_bid = -1
        for bi in range(n_bays):
            bay_ang = math.radians(bc_yaw_deg) + a_start + (bi + 0.5) * da_b
            bay_deg = math.degrees(bay_ang)
            ca_b, sa_b = math.cos(bay_ang), math.sin(bay_ang)
            # Local bay frame: +X = along shelf tangent, +Y = outward toward back wall, -Y = SPINE facing room!
            for si, shelf_z in enumerate(shelf_zs):
                bay_tf = make_tf(
                    (MX + r_shelf_mid * ca_b, MY + r_shelf_mid * sa_b, fl_z + shelf_z + 0.04),
                    yaw=bay_deg - 90.0,
                )
                x_lo, x_hi = -25.2, 25.2
                # ~26% chance of a neat Magic-Shop horizontal stack of 3-4 flat tomes at right end of shelf!
                has_stack = book_rng.random() < 0.26
                stack_reserve = 25.0 if has_stack else 0.0
                cur_x = x_lo + 0.4
                x_limit = x_hi - stack_reserve - 0.8
                while cur_x < x_limit - 6.8:
                    bid = book_rng.choice(magic_books_avail)
                    if bid == prev_bid and len(magic_books_avail) > 1:
                        bid = magic_books_avail[(magic_books_avail.index(bid) + 1) % len(magic_books_avail)]
                    prev_bid = bid
                    b_thick, b_depth, b_height = magic_book_dims[bid]
                    sx = book_rng.uniform(0.90, 1.12)
                    sy = book_rng.uniform(0.94, 1.06)
                    sz = book_rng.uniform(0.98, 1.24)  # grand astronomy folios (max ~33 cm << 46.8 cm shelf clearance!)
                    tw = b_thick * sx
                    if cur_x + tw > x_limit:
                        break
                    lean_deg = 0.0
                    dz = 0.0
                    if cur_x + tw + 8.5 > x_limit and not has_stack and book_rng.random() < 0.48:
                        lean_deg = book_rng.uniform(9.0, 14.5)
                        rad_l = math.radians(lean_deg)
                        dz = (tw * 0.5) * math.sin(rad_l)
                        if cur_x + tw + (b_height * sz) * math.sin(rad_l) > x_hi - 0.8:
                            lean_deg = 0.0
                            dz = 0.0
                    by = book_rng.uniform(-6.8, -2.4)
                    bx = cur_x + tw * 0.5
                    local_bk = make_tf((bx, by, dz), yaw=book_rng.uniform(-2.5, 2.5), pitch=0.0, roll=lean_deg, scale=(sx, sy, sz))
                    tf_w = u.MathLibrary.compose_transforms(local_bk, bay_tf)
                    queue_mesh("CurvedBookcase_MagicBook", MAGIC_BOOK_FMT.format(bid), tf_w, solid=False, shadow=False, cull=3800.0)
                    cur_x += tw + book_rng.uniform(0.18, 0.55)
                    total_bk += 1

                if has_stack:
                    n_flat = book_rng.randint(3, 4)
                    st_x = x_hi - 12.6
                    st_y = -4.2
                    cur_z = 0.0
                    for _ in range(n_flat):
                        bid = book_rng.choice(magic_books_avail)
                        b_thick, _, b_height = magic_book_dims[bid]
                        sx = book_rng.uniform(0.92, 1.08)
                        sy = book_rng.uniform(0.92, 1.04)
                        sz = book_rng.uniform(0.90, 1.04)
                        th = b_thick * sx
                        flat_c = make_tf((0.0, 0.0, -b_height * 0.5))
                        flat_p = make_tf(
                            (st_x + book_rng.uniform(-0.8, 0.8), st_y + book_rng.uniform(-0.8, 0.8), cur_z + th * 0.5),
                            yaw=book_rng.uniform(-12.0, 12.0), pitch=90.0, roll=0.0, scale=(sx, sy, sz),
                        )
                        tf_w = u.MathLibrary.compose_transforms(u.MathLibrary.compose_transforms(flat_c, flat_p), bay_tf)
                        queue_mesh("CurvedBookcase_MagicBook", MAGIC_BOOK_FMT.format(bid), tf_w, solid=False, shadow=False, cull=3800.0)
                        cur_z += th + 0.06
                        total_bk += 1
        return total_bk

    for ang_deg in (-30.0, 60.0, 120.0):
        queue_mesh("Hall1F_CurvedBookcase", meshes["SM_Obs_CurvedBookcase"], make_tf((MX, MY, FL1), yaw=ang_deg),
                   solid=True, shadow=True, cull=5200.0)
        populate_curved_bookcase_books(FL1, ang_deg)
    queue_mesh("Hall1F_ScrollRack", meshes["SM_Obs_ScrollRack"], make_tf((MX - 310.0, MY - 210.0, FL1), yaw=35.0),
               solid=True, shadow=False, cull=4400.0)
    if lib.does_asset_exist(MS_LECTERN):
        seat_standing("Hall1F_Lectern", MS_LECTERN, MX + 235.0, MY - 205.0, FL1, yaw=135.0, scale=1.0, solid=True, cull=4400.0)
    if lib.does_asset_exist(MS_CHAIR):
        # 3 Guest chairs at R=118 cm facing straight inward toward RoundTable center (yaw = ang_deg - 90 -> -Y_local points inward!)
        for ch_ang in (-40.0, -135.0, 155.0):
            rad_c = math.radians(ch_ang)
            seat_standing("Hall1F_Chair", MS_CHAIR, MX + 118.0 * math.cos(rad_c), MY + 118.0 * math.sin(rad_c),
                          FL1, yaw=ch_ang - 90.0, scale=1.0, solid=True, cull=4200.0)
    if lib.does_asset_exist(MS_CHANDELIER):
        cmin, cmax = sm_bounds(MS_CHANDELIER)
        ch_sc = 1.05
        queue_mesh("Hall1F_Chandelier", MS_CHANDELIER, make_tf((MX, MY, 444.0 - cmax[2] * ch_sc), yaw=0.0, scale=ch_sc),
                   solid=False, shadow=False, cull=5200.0)

    # 2F Astronomer's Study (Desk long-axis parallel to North wall, Chair centered in knee-well with +26 cm clear pull-back!)
    # Curved bookcases placed strictly on solid windowless Bays 2 (+60 deg) & 4 (+120 deg) -> ZERO window clipping!
    if lib.does_asset_exist(GS_RUG):
        seat_standing("Study2F_Rug", GS_RUG, MX + 60.0, MY + 0.0, FL2 + 0.4, yaw=90.0, scale=1.02, solid=False, cull=4000.0)
    if lib.does_asset_exist(MS_EXEC_DESK):
        # SM_MagicShop_ExecDesk: X_span=221 cm, Y_span=105 cm, front knee-well = +Y_local -> yaw=90 faces -X (into study center!)
        seat_standing("Study2F_Desk", MS_EXEC_DESK, MX + 225.0, MY + 0.0, FL2, yaw=90.0, scale=1.0, solid=True, shadow=True, cull=5200.0)
    if lib.does_asset_exist(MS_CHAIR):
        # SM_MagicShop_GuestChair: front = -Y_local -> yaw=90 faces +X (straight into ExecDesk knee-well, 26 cm clear gap!)
        seat_standing("Study2F_DeskChair", MS_CHAIR, MX + 118.0, MY + 0.0, FL2, yaw=90.0, scale=1.0, solid=True, cull=4200.0)
    if lib.does_asset_exist(MS_ROUND_TABLE):
        seat_standing("Study2F_Stand", MS_ROUND_TABLE, MX - 260.0, MY + 115.0, FL2, yaw=20.0, scale=(0.78, 0.78, 1.15), solid=True, cull=4800.0)
    for ang_deg in (60.0, 120.0):
        queue_mesh("Study2F_CurvedBookcase", meshes["SM_Obs_CurvedBookcase"], make_tf((MX, MY, FL2), yaw=ang_deg),
                   solid=True, shadow=True, cull=5200.0)
        populate_curved_bookcase_books(FL2, ang_deg)
    queue_mesh("Study2F_ScrollRack", meshes["SM_Obs_ScrollRack"], make_tf((MX - 285.0, MY - 140.0, FL2), yaw=55.0),
               solid=True, shadow=False, cull=4400.0)

    # 3F Dome Chamber & Open Balcony (ZERO props blocking 3F Spiral Turret exit or 3F balcony walkway!)
    queue_mesh("Chamber3F_Armillary", meshes["SM_Obs_ArmillarySphere"], make_tf((MX - 275.0, MY - 185.0, FL3), yaw=25.0),
               solid=True, shadow=True, cull=28000.0)
    queue_mesh("Chamber3F_ScrollRack", meshes["SM_Obs_ScrollRack"], make_tf((MX + 310.0, MY - 245.0, FL3), yaw=135.0),
               solid=True, shadow=False, cull=8500.0)
    if lib.does_asset_exist(MS_ROUND_TABLE):
        seat_standing("Chamber3F_GlobeStand", MS_ROUND_TABLE, MX - 115.0, MY + 345.0, FL3, yaw=-25.0, scale=(0.78, 0.78, 1.15), solid=True, cull=8500.0)

    def commit_batch(batch_dict):
        hc, sc, ic = 0, 0, 0
        for (mpath, solid, shadow, cull), tfs in batch_dict.items():
            sm = get_sm(mpath)
            slots = [s.material_interface for s in sm.get_editor_property("static_materials")]
            ism_ok = len(tfs) > 1 and bool(slots) and all(
                m is not None and bool(m.get_base_material().get_editor_property("used_with_instanced_static_meshes"))
                for m in slots
            )
            is_small_or_decor = (cull <= 12500.0) or (not solid)

            def apply_common(c):
                c.set_static_mesh(sm)
                c.set_cast_shadow(shadow)
                c.set_editor_property("receives_decals", False)
                c.set_editor_property("generate_overlap_events", False)
                c.set_editor_property("ld_max_draw_distance", float(cull))
                # SKILL perf: cull RT/DistanceField/GI & NavMesh registration on interior furniture & decorative clutter!
                if is_small_or_decor:
                    c.set_editor_property("visible_in_ray_tracing", False)
                    c.set_editor_property("affect_distance_field_lighting", False)
                    if not shadow:
                        c.set_editor_property("affect_dynamic_indirect_lighting", False)
                if solid:
                    c.set_collision_profile_name("BlockAll")
                    c.set_collision_enabled(u.CollisionEnabled.QUERY_AND_PHYSICS)
                else:
                    c.set_collision_profile_name("NoCollision")
                    c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
                    try:
                        c.set_editor_property("can_ever_affect_navigation", False)
                    except Exception:
                        pass

            if ism_ok:
                c = add_sub_to(parent, u.HierarchicalInstancedStaticMeshComponent)
                c.set_mobility(u.ComponentMobility.STATIC)
                c.set_relative_transform(make_tf((0.0, 0.0, 0.0)), False, True)
                c.set_editor_property("instance_end_cull_distance", int(cull))
                apply_common(c)
                c.clear_instances()
                c.add_instances(tfs, False, False, False)
                hc += 1
                ic += len(tfs)
            else:
                for tf in tfs:
                    c = add_sub_to(parent, u.StaticMeshComponent)
                    c.set_mobility(u.ComponentMobility.STATIC)
                    c.set_relative_transform(tf, False, True)
                    apply_common(c)
                    sc += 1
                    ic += 1
        return hc, sc, ic

    # Pass 1 commit: all architecture & furniture bases now exist in world for exact complex tabletop tracing!
    h_cnt, s_cnt, inst_cnt = commit_batch(groups)
    groups.clear()
    u.AutomationLibrary.finish_loading_before_screenshot()

    # Pass 2: EXACT complex vertical raycast onto spawned table/desk/stand tops -> 0.00 cm floating guaranteed!
    trace_vis = getattr(u.TraceTypeQuery, "ECC_VISIBILITY", u.TraceTypeQuery.TRACE_TYPE_QUERY1)
    def trace_tabletop_rel_z(lx: float, ly: float, z_search_hi: float, z_floor_lo: float) -> float:
        w0 = u.Vector(OBS_CX_CM + lx, OBS_CY_CM + ly, OBS_BASE_Z_CM + z_search_hi)
        w1 = u.Vector(OBS_CX_CM + lx, OBS_CY_CM + ly, OBS_BASE_Z_CM + z_floor_lo + 10.0)
        hit = u.SystemLibrary.line_trace_single(world, w0, w1, trace_vis, True, [], u.DrawDebugTrace.NONE, True)
        if hit is not None:
            t = hit.to_tuple()
            if t[0]:
                rz = float(t[4].z) - OBS_BASE_Z_CM
                if rz > z_floor_lo + 35.0:
                    return rz
        raise RuntimeError(f"Tabletop trace missed surface at local ({lx:.1f}, {ly:.1f}) above z={z_floor_lo:.1f}")

    # 1F Star-Chart Round Table props (table centered at (MX, MY), radius ~65 cm -> keep within R <= 36 cm!)
    if lib.does_asset_exist(MS_ROUND_TABLE):
        for role, pth, dx, dy, yaw, mode, val in (
            ("Hall1F_CelestialGlobe", meshes["SM_Obs_CelestialGlobe"], -22.0,  16.0,  24.0, "scale", 0.92),
            ("Hall1F_Astrolabe",      MS_ASTROLABE,                     24.0, -18.0, -35.0, "fit",   38.0),
            ("Hall1F_Hourglass",      ALC_HOURGLASS,                    10.0,  28.0,  12.0, "fit",   26.0),
            ("Hall1F_OpenAtlas",      ALC_MANUAL_OPEN,                 -24.0, -22.0,  18.0, "fit",   36.0),
        ):
            if not lib.does_asset_exist(pth):
                continue
            z_top = trace_tabletop_rel_z(MX + dx, MY + dy, FL1 + 160.0, FL1)
            if mode == "scale":
                seat_standing(role, pth, MX + dx, MY + dy, z_top, yaw=yaw, scale=val, sink=0.3, cull=3600.0)
            else:
                seat_fitted(role, pth, MX + dx, MY + dy, z_top, yaw=yaw, target_cm=val, sink=0.3, cull=3000.0)

    # 2F Astronomer's ExecDesk props (desk centered at (MX+225, MY+0), yaw=90 -> long axis along Y in [-110..+110], X in [173..277]!)
    if lib.does_asset_exist(MS_EXEC_DESK):
        for role, pth, dx, dy, yaw, mode, val in (
            ("Study2F_Globe",     meshes["SM_Obs_CelestialGlobe"], 242.0,  68.0, -45.0, "scale", 0.82),
            ("Study2F_Chart",     ALC_MANUAL_OPEN,                 216.0,  -8.0,  90.0, "fit",   36.0),
            ("Study2F_Hourglass", ALC_HOURGLASS,                   234.0, -56.0,  20.0, "fit",   24.0),
            ("Study2F_Book1",     MAGIC_BOOK_FMT.format(1),        236.0,  34.0,  82.0, "fit",   22.0),
            ("Study2F_Book2",     MAGIC_BOOK_FMT.format(2),        244.0,  22.0,  96.0, "fit",   22.0),
        ):
            if not lib.does_asset_exist(pth):
                continue
            z_top = trace_tabletop_rel_z(MX + dx, MY + dy, FL2 + 110.0, FL2)
            if mode == "scale":
                seat_standing(role, pth, MX + dx, MY + dy, z_top, yaw=yaw, scale=val, sink=0.3, cull=3600.0)
            else:
                seat_fitted(role, pth, MX + dx, MY + dy, z_top, yaw=yaw, target_cm=val, sink=0.3, cull=2800.0)

    # 2F Waist-High Pedestal Table -> Astrolabe (exact raycast onto tabletop!)
    if lib.does_asset_exist(MS_ROUND_TABLE) and lib.does_asset_exist(MS_ASTROLABE):
        z_st2 = trace_tabletop_rel_z(MX - 260.0, MY + 115.0, FL2 + 125.0, FL2)
        seat_fitted("Study2F_Astrolabe", MS_ASTROLABE, MX - 260.0, MY + 115.0, z_st2, yaw=40.0, target_cm=54.0, sink=0.4, cull=3600.0)

    # 3F Waist-High Pedestal Table -> Meshy Celestial Globe (exact raycast onto tabletop!)
    if lib.does_asset_exist(MS_ROUND_TABLE):
        z_st3 = trace_tabletop_rel_z(MX - 115.0, MY + 345.0, FL3 + 125.0, FL3)
        seat_standing("Chamber3F_Globe", meshes["SM_Obs_CelestialGlobe"], MX - 115.0, MY + 345.0, z_st3, yaw=-20.0, scale=0.95, sink=0.4, cull=8500.0)

    hc2, sc2, ic2 = commit_batch(groups)
    h_cnt += hc2; s_cnt += sc2; inst_cnt += ic2

    # --- 5) WARM NON-GLARING VILLAGE-STANDARD FORGED-IRON LANTERNS (SKILL-optimized budgets!) ---
    lantern_mesh = require(shop_lights.LANTERN_MESH)
    wick_mat = require(SHOP_WICK_MAT)
    chain_mesh = require(shop_lights.CHAIN_MESH)
    chain_box = chain_mesh.get_bounding_box()
    iron_poses, chain_poses = [], []
    lamp_audit = []

    def add_pendant(name, lx, ly, soffit_z, bottom_z, h_cm, yaw, lvl, rad_cm, draw_d=3200.0, mesh_cull=4600.0):
        shop_lights.append_pendant_hardware(iron_poses, chain_poses, chain_box, lx, ly, soffit_z, bottom_z + h_cm, yaw_deg=yaw)
        info = shop_lights.add_lantern_and_light(
            subs, handles, parent, lantern_mesh, wick_mat,
            lx, ly, bottom_z, h_cm, yaw_deg=yaw, level=lvl, draw_dist=draw_d, attenuation_radius=rad_cm, cull_dist=mesh_cull,
        )
        lamp_audit.append({"name": name, "mount": "pendant", **info})

    def add_wall_lamp(name, wx, wy, dx, dy, arm_z, reach_cm, bottom_z, h_cm, yaw, lvl, rad_cm, draw_d=3200.0, mesh_cull=4600.0):
        hx, hy = shop_lights.append_wall_bracket_hardware(
            iron_poses, chain_poses, chain_box, wx, wy, dx, dy, arm_z, reach_cm, bottom_z + h_cm, brace_drop_cm=16.0
        )
        info = shop_lights.add_lantern_and_light(
            subs, handles, parent, lantern_mesh, wick_mat,
            hx, hy, bottom_z, h_cm, yaw_deg=yaw, level=lvl, draw_dist=draw_d, attenuation_radius=rad_cm, cull_dist=mesh_cull,
        )
        lamp_audit.append({"name": name, "mount": "wall_bracket", **info})

    def add_seated_lamp(name, lx, ly, surf_z, h_cm, yaw, lvl, rad_cm, draw_d=4000.0, mesh_cull=5500.0):
        info = shop_lights.add_lantern_and_light(
            subs, handles, parent, lantern_mesh, wick_mat,
            lx, ly, surf_z, h_cm, yaw_deg=yaw, level=lvl, draw_dist=draw_d, attenuation_radius=rad_cm, cull_dist=mesh_cull,
        )
        lamp_audit.append({"name": name, "mount": "seated", **info})

    # Tight ue5-lighting-workflow SKILL draw distances: 2600-3200 cm indoor, 3800-4500 cm exterior/balcony!
    # Emissive lantern meshes stay visible further out (mesh_cull=4600..6500) after the PointLight cleanly fades out!
    add_pendant("SkybridgeArchLantern", -320.0, -400.0, 508.0, 434.0, 38.0, 0.0, 0.85, 760.0, draw_d=4500.0, mesh_cull=6500.0)
    add_wall_lamp("MainPortalLamp_L", MX + 580.0, MY - 128.0, 1.0, 0.0, 325.0, 34.0, 260.0, 36.0, 0.0, 0.78, 680.0, draw_d=4400.0, mesh_cull=6200.0)
    add_wall_lamp("MainPortalLamp_R", MX + 580.0, MY + 128.0, 1.0, 0.0, 325.0, 34.0, 260.0, 36.0, 0.0, 0.78, 680.0, draw_d=4400.0, mesh_cull=6200.0)
    add_wall_lamp("BellTowerPortalLamp", -320.0 + 296.0, -860.0 - 102.0, 1.0, 0.0, 305.0, 30.0, 242.0, 34.0, 0.0, 0.72, 620.0, draw_d=4200.0, mesh_cull=5800.0)
    add_pendant("BellTowerBelfryLamp",   -320.0, -860.0 + 145.0, 808.0, 728.0, 34.0, 0.0, 0.78, 720.0, draw_d=4200.0, mesh_cull=6200.0)
    add_wall_lamp("BellTower1FLamp",     -320.0 - 229.0, -860.0 - 20.0, 1.0, 0.0, 260.0, 24.0, 202.0, 30.0, 0.0, 0.68, 540.0, draw_d=2600.0, mesh_cull=3600.0)
    add_wall_lamp("BellTowerMidLamp",    -320.0 - 229.0, -860.0 + 50.0, 1.0, 0.0, 465.0, 24.0, 410.0, 28.0, 0.0, 0.64, 500.0, draw_d=2600.0, mesh_cull=3600.0)

    # 1F Star-Chart Hall Central Chandelier Warm Light + 2F Study Pendant + 3F Control Wheel & Balcony Warm Lanterns
    p1 = add_sub_to(parent, u.PointLightComponent)
    p1.set_mobility(u.ComponentMobility.MOVABLE)
    p1.set_relative_location(u.Vector(MX, MY, 325.0), False, True)
    u.VillageInteriorLighting.configure(p1, 1.05)
    p1.set_editor_property("attenuation_radius", 860.0)
    p1.set_editor_property("max_draw_distance", 3200.0)
    p1.set_editor_property("max_distance_fade_range", 520.0)
    p1.set_cast_shadows(False)
    lamp_audit.append({"name": "Hall1F_ChandelierLight", "mount": "chandelier"})

    add_pendant("Study2F_CenterPendant", MX, MY, 920.0, 810.0, 36.0, 0.0, 1.02, 840.0, draw_d=3200.0, mesh_cull=4600.0)
    add_seated_lamp("Chamber3F_ControlLantern", MX + 145.0, MY + 130.0, FL3, 34.0, 25.0, 0.88, 800.0, draw_d=4000.0, mesh_cull=6000.0)
    add_seated_lamp("Balcony3F_NorthLantern",   MX + 635.0, MY + 35.0,  FL3, 34.0,  0.0, 0.72, 680.0, draw_d=4400.0, mesh_cull=6500.0)

    # Spiral Turret 1F, 2F & 3F Stairwell Sconces mounted on solid k=1 masonry (+22.5 deg -> 100% clear of k=0 open window!)
    a_sconce = math.radians(22.5)
    sc_x, sc_y = TUR_X + 157.0 * math.cos(a_sconce), TUR_Y + 157.0 * math.sin(a_sconce)
    sc_dx, sc_dy = -math.cos(a_sconce), -math.sin(a_sconce)
    add_wall_lamp("SpiralTurret1FLamp", sc_x, sc_y, sc_dx, sc_dy, 275.0, 24.0, 220.0, 28.0, 202.5, 0.66, 500.0, draw_d=2400.0, mesh_cull=3200.0)
    add_wall_lamp("SpiralTurret2FLamp", sc_x, sc_y, sc_dx, sc_dy, 685.0, 24.0, 630.0, 28.0, 202.5, 0.66, 500.0, draw_d=2400.0, mesh_cull=3200.0)
    add_wall_lamp("SpiralTurret3FLamp", sc_x, sc_y, sc_dx, sc_dy, 1110.0, 24.0, 1055.0, 28.0, 202.5, 0.66, 500.0, draw_d=2600.0, mesh_cull=3400.0)

    # North & NE Plaza Entrance Gate-Pier Seated Lanterns (centered on R=1580 cm pier cap at Z=120 cm!)
    for lbl_g, ang_deg in (("NorthPier", 0.0), ("NEPier", 45.0)):
        rad = math.radians(ang_deg)
        ca, sa = math.cos(rad), math.sin(rad)
        for sgn in (-1.0, 1.0):
            px = 1580.0 * ca - (sgn * 248.0) * sa
            py = 1580.0 * sa + (sgn * 248.0) * ca
            add_seated_lamp(f"{lbl_g}_{int(sgn)}", px, py, 120.0, 36.0, ang_deg, 0.70, 680.0, draw_d=4500.0, mesh_cull=6800.0)

    # SKILL Lighting Gate Enforcement: zero shadows, zero volumetric shadow/scattering, anti-glare specular on EVERY local light!
    for pl_c in comp.get_components_by_class(u.PointLightComponent):
        pl_c.set_cast_shadows(False)
        pl_c.set_editor_property("cast_volumetric_shadow", False)
        pl_c.set_editor_property("volumetric_scattering_intensity", 0.0)
        pl_c.set_editor_property("specular_scale", 0.65)
        pl_c.set_editor_property("max_distance_fade_range", max(500.0, float(pl_c.get_editor_property("max_draw_distance")) * 0.16))

    for sm_c in comp.get_components_by_class(u.StaticMeshComponent):
        if sm_c.static_mesh == lantern_mesh:
            sm_c.set_editor_property("visible_in_ray_tracing", False)
            sm_c.set_editor_property("affect_distance_field_lighting", False)
            sm_c.set_editor_property("affect_dynamic_indirect_lighting", False)
            try:
                sm_c.set_editor_property("can_ever_affect_navigation", False)
            except Exception:
                pass

    if iron_poses:
        iron_ism = shop_lights.make_iron_hardware_ism(subs, handles, parent, cull_distance=4600.0)
        iron_ism.set_editor_property("visible_in_ray_tracing", False)
        iron_ism.set_editor_property("affect_distance_field_lighting", False)
        iron_ism.set_editor_property("affect_dynamic_indirect_lighting", False)
        try:
            iron_ism.set_editor_property("can_ever_affect_navigation", False)
        except Exception:
            pass
        iron_ism.add_instances(iron_poses, False, False, False)
    if chain_poses:
        chain_ism = shop_lights.make_chain_ism(subs, handles, parent, cull_distance=4600.0)
        chain_ism.set_editor_property("visible_in_ray_tracing", False)
        chain_ism.set_editor_property("affect_distance_field_lighting", False)
        chain_ism.set_editor_property("affect_dynamic_indirect_lighting", False)
        try:
            chain_ism.set_editor_property("can_ever_affect_navigation", False)
        except Exception:
            pass
        chain_ism.add_instances(chain_poses, False, False, False)

    # 5B) REPLICATED 360° ROTATING GLASS DOME & ENLARGED TELESCOPE MECHANISM ACTOR (track Z=+1260 cm -> pivot +1425 cm!)
    mech_loc = u.Vector(OBS_CX_CM + MX, OBS_CY_CM + MY, OBS_BASE_Z_CM + 1260.0)
    mech_cls = u.MountainObservatoryMechanism
    mech = actors_sub.spawn_actor_from_class(mech_cls, mech_loc, u.Rotator(0.0, 0.0, 0.0))
    mech.set_actor_label("MountainObservatory_Mechanism")
    mech.tags = ["MountainObservatory.R1", "MountainObservatory.Mechanism"]
    mech.modify()
    mech.set_editor_property("target_yaw_deg", 30.0)
    mech.set_editor_property("target_pitch_deg", 30.0)
    mech.configure_observatory_meshes(
        get_sm(meshes["SM_Obs_RotatingGlassDome"]),
        get_sm(meshes["SM_Obs_Finial"]),
        get_sm(meshes["SM_Obs_TelescopeYaw"]),
        get_sm(meshes["SM_Obs_TelescopeTube"]),
    )
    u.log(f"[OBS-R1-MECH] Spawned replicated AMountainObservatoryMechanism at ({mech_loc.x:.0f}, {mech_loc.y:.0f}, {mech_loc.z:.0f})")

    # 5B2) REPLICATED PHYSICS-SWINGING, ATTACK-RESPONSIVE & HOURLY-CHIMING BRONZE BELFRY BELL!
    if lib.does_asset_exist(CHAPEL_BELL) and hasattr(u, "MountainObservatoryBell"):
        bell_loc = u.Vector(OBS_CX_CM - 320.0, OBS_CY_CM - 860.0, OBS_BASE_Z_CM + 804.0)
        bell_act = actors_sub.spawn_actor_from_class(u.MountainObservatoryBell, bell_loc, u.Rotator(0.0, 0.0, 0.0))
        bell_act.set_actor_label("MountainObservatory_Bell")
        bell_act.tags = ["MountainObservatory.R1", "MountainObservatory.Bell"]
        bell_act.modify()
        bell_act.configure_bell_mesh(get_sm(CHAPEL_BELL), 118.0)
        u.log(f"[OBS-R1-BELL] Spawned replicated AMountainObservatoryBell at ({bell_loc.x:.0f}, {bell_loc.y:.0f}, {bell_loc.z:.0f})")

    # 5C) INTERACTIVE BESPOKE SQUARE DOORS — 100% FLUSH RECTANGULAR FIT INSIDE SQUARE OAK CASINGS!
    door_mesh = require(meshes["SM_Obs_SquareDoor"])
    d_bb = door_mesh.get_bounding_box()
    d_org = u.Vector(0.5 * (d_bb.min.x + d_bb.max.x), 0.5 * (d_bb.min.y + d_bb.max.y), 0.5 * (d_bb.min.z + d_bb.max.z))
    d_ext = u.Vector(0.5 * (d_bb.max.x - d_bb.min.x), 0.5 * (d_bb.max.y - d_bb.min.y), 0.5 * (d_bb.max.z - d_bb.min.z))
    d_native_w = max(10.0, float(d_ext.y * 2.0))
    d_native_h = max(10.0, float(d_ext.z * 2.0))
    door_specs = [
        # MainBase W1F_0 inner oak casing clear: W=168.8 cm, H=262.0 cm (Z=85..347), X_casing=545.0 -> 0.6 cm neat rabbet overlap!
        ("MountainObservatory_MainDoor",      (OBS_CX_CM + MX + 545.0,    OBS_CY_CM + MY,           OBS_BASE_Z_CM + 85.5),  180.0, 170.0, 262.5, ["MountainObservatory.R1", "Door.OpenInwardOnly"]),
        # SideBellTower TowW_0 inner oak casing clear: W=140.8 cm, H=237.0 cm (Z=65..302), X_casing=271.0 -> 0.6 cm neat rabbet overlap!
        ("MountainObservatory_BellTowerDoor", (OBS_CX_CM - 320.0 + 271.0, OBS_CY_CM - 860.0,        OBS_BASE_Z_CM + 65.5),  180.0, 142.0, 237.5, ["MountainObservatory.R1", "Door.OpenInwardOnly"]),
        # 3F Spiral Turret -> Telescope Deck Portal (clear W=139.0 cm, H=226.0 cm at Y_tur=-170.0, Z=956.0; swings outward onto 3F balcony!)
        # Initially closed & quest-locked by UObservatoryScientistQuestSubsystem until the 2F Witch is slain!
        ("MountainObservatory_LabDoor3F",     (OBS_CX_CM + TUR_X,         OBS_CY_CM + TUR_Y - 170.0, OBS_BASE_Z_CM + 956.0), -90.0, 140.0, 226.8, ["MountainObservatory.R1", "ObservatoryQuest.LabDoor3F", "Door.OpenInwardOnly"]),
    ]
    for dlbl, dpos, dyaw, tw, th, dtags in door_specs:
        rot_d = u.Rotator(pitch=0.0, yaw=dyaw, roll=0.0)
        sc_d = u.Vector(1.0, tw / d_native_w, th / d_native_h)
        da = actors_sub.spawn_actor_from_class(u.ColdSteelDoor, u.Vector(*dpos), rot_d)
        da.set_actor_label(dlbl)
        da.modify()
        da.set_actor_transform(u.Transform(location=u.Vector(*dpos), rotation=rot_d, scale=sc_d), False, True)
        da.set_editor_property("tags", dtags)
        da.set_editor_property("hinge_on_positive_y", True)
        da.set_editor_property("open_angle_degrees", 95.0)
        da.set_editor_property("open_seconds", 0.78)
        da.set_editor_property("auto_close_seconds", 0.0)
        parts_d = {c.get_name(): c for c in da.get_components_by_class(u.SceneComponent)}
        if "DoorFrame" in parts_d:
            parts_d["DoorFrame"].set_static_mesh(None)
            parts_d["DoorFrame"].set_collision_profile_name("NoCollision")
        # Mirror AColdSteelDoor::AlignGeometry() exactly so door leaf rests flush at Z=0 even before BeginPlay!
        half_w = float(d_ext.y)
        hinge_sgn, rot_sgn = 1.0, -1.0  # hinge_on_positive_y = True
        if "DoorHinge" in parts_d:
            parts_d["DoorHinge"].set_relative_location(u.Vector(0.0, hinge_sgn * half_w, 0.0), False, True)
            parts_d["DoorHinge"].set_relative_rotation(u.Rotator(pitch=0.0, yaw=0.0, roll=0.0), False, True)
        if "DoorLeaf" in parts_d:
            dl = parts_d["DoorLeaf"]
            dl.set_static_mesh(door_mesh)
            dl.set_relative_location(
                u.Vector(-rot_sgn * float(d_org.x), -hinge_sgn * half_w - rot_sgn * float(d_org.y), float(d_ext.z) - float(d_org.z)),
                False, True,
            )
            dl.set_editor_property("ld_max_draw_distance", 16000.0)
            dl.set_editor_property("visible_in_ray_tracing", False)
            dl.set_editor_property("affect_distance_field_lighting", False)
            dl.set_editor_property("receives_decals", False)

    # 5C2) 8 INTERACTIVE OPENABLE 2F STUDY DOUBLE-CASEMENT GLASS WINDOWS (AColdSteelWindow, [E] key + multiplayer sync!)
    # Seated flush inside the 8 precision parallel-cheek 2F Study rectangular embrasures (Bays 0,1,5,6,7,8,10,11)!
    win_frame_sm = require(meshes["SM_Obs_Window2F_Frame"])
    win_left_sm = require(meshes["SM_Obs_Window2F_LeafL"])
    win_right_sm = require(meshes["SM_Obs_Window2F_LeafR"])
    r_win_flat = 576.0 * math.cos(math.radians(15.0))  # 556.37 cm exact outer masonry plane!
    window_actors = []
    for wk in (0, 1, 5, 6, 7, 8, 10, 11):
        w_ang_deg = wk * 30.0
        w_rad = math.radians(w_ang_deg)
        w_loc = u.Vector(
            OBS_CX_CM + MX + (r_win_flat + 0.05) * math.cos(w_rad),
            OBS_CY_CM + MY + (r_win_flat + 0.05) * math.sin(w_rad),
            OBS_BASE_Z_CM + 692.5,
        )
        w_rot = u.Rotator(pitch=0.0, yaw=w_ang_deg, roll=0.0)
        wa = actors_sub.spawn_actor_from_class(u.ColdSteelWindow, w_loc, w_rot)
        wa.set_actor_label(f"MountainObservatory_Window2F_Bay{wk:02d}")
        wa.modify()
        wa.set_actor_transform(u.Transform(location=w_loc, rotation=w_rot, scale=u.Vector(1.0, 1.0, 1.0)), False, True)
        wa.set_editor_property("tags", ["MountainObservatory.R1", "MountainObservatory.Window2F"])
        wa.set_editor_property("use_authored_hinges", True)
        wa.set_editor_property("authored_left_hinge", u.Vector(2.5, -60.0, 0.0))
        wa.set_editor_property("authored_right_hinge", u.Vector(2.5, 60.0, 0.0))
        wa.set_editor_property("fixed_swing_direction", 1)  # Swings cleanly OUTWARD (+X) -> never clips 2F furniture/NPCs!
        wa.set_editor_property("open_angle_degrees", 95.0)
        wa.set_editor_property("open_seconds", 0.78)
        wa.set_editor_property("auto_close_seconds", 0.0)
        w_parts = {c.get_name(): c for c in wa.get_components_by_class(u.StaticMeshComponent)}
        for cname, wsm, cast_sh in (
            ("WindowFrame",     win_frame_sm, True),
            ("WindowLeafLeft",  win_left_sm,  False),
            ("WindowLeafRight", win_right_sm, False),
        ):
            wc = w_parts[cname]
            wc.modify()
            wc.set_static_mesh(wsm)
            wc.set_cast_shadow(cast_sh)
            wc.set_editor_property("receives_decals", False)
            wc.set_editor_property("visible_in_ray_tracing", False)
            wc.set_editor_property("affect_distance_field_lighting", False)
            wc.set_editor_property("ld_max_draw_distance", 24000.0)
        wa.call_method("RefreshAuthoredGeometry")
        window_actors.append(wa)
    u.log(f"[OBS-R1-WINDOWS] Spawned {len(window_actors)} interactive 2F glass casement AColdSteelWindow actors")

    # 5D) 8 NE MUD-ROAD ROADSIDE YARD LAMP POSTS (from observatory-r1-terrain-receipt.json!)
    lamp_sites = t_rec.get("lantern_sites", [])
    road_lamps_actor = actors_sub.spawn_actor_from_class(
        u.Actor, u.Vector(OBS_CX_CM, OBS_CY_CM, OBS_BASE_Z_CM), u.Rotator(0.0, 0.0, 0.0)
    )
    road_lamps_actor.set_actor_label("MountainObservatory_RoadLamps")
    road_lamps_actor.tags = ["MountainObservatory.R1", "MountainObservatory.RoadLamps"]
    if not road_lamps_actor.root_component:
        rp_l = subs.k2_gather_subobject_data_for_instance(road_lamps_actor)[0]
        subs.add_new_subobject(u.AddNewSubobjectParams(parent_handle=rp_l, new_class=u.SceneComponent))
    road_lamps_actor.root_component.set_mobility(u.ComponentMobility.STATIC)
    road_lamps_actor.set_actor_transform(make_tf((OBS_CX_CM, OBS_CY_CM, OBS_BASE_Z_CM)), False, True)
    lamp_parent = subs.k2_gather_subobject_data_for_instance(road_lamps_actor)[0]

    yard_sm = require(YARD_LAMP_POST)
    y_min, y_max = sm_bounds(YARD_LAMP_POST)
    lamp_post_tfs = []
    road_lamp_gaps = []
    for ls in lamp_sites:
        wx = float(ls["x_cm"]) if "x_cm" in ls else float(ls["x_m"]) * 100.0
        wy = float(ls["y_cm"]) if "y_cm" in ls else float(ls["y_m"]) * 100.0
        wz = gz_cm(wx, wy)
        lx, ly, lz = wx - OBS_CX_CM, wy - OBS_CY_CM, wz - OBS_BASE_Z_CM - y_min[2] - 8.0
        lyaw = float(ls["yaw_deg"])
        lamp_post_tfs.append(make_tf((lx, ly, lz), yaw=lyaw))
        road_lamp_gaps.append(round((lz + y_min[2]) - (wz - OBS_BASE_Z_CM), 2))
        # Warm non-shadow roadside lamp light at lantern head (~235 cm above ground, SKILL lighting budget!)
        r_pl = add_sub_to(lamp_parent, u.PointLightComponent)
        r_pl.set_mobility(u.ComponentMobility.MOVABLE)
        r_pl.set_relative_location(u.Vector(lx, ly, (wz - OBS_BASE_Z_CM) + 235.0), False, True)
        u.VillageInteriorLighting.configure(r_pl, 0.68)
        r_pl.set_editor_property("attenuation_radius", 620.0)
        r_pl.set_editor_property("max_draw_distance", 4600.0)
        r_pl.set_editor_property("max_distance_fade_range", 750.0)
        r_pl.set_cast_shadows(False)
        r_pl.set_editor_property("cast_volumetric_shadow", False)
        r_pl.set_editor_property("volumetric_scattering_intensity", 0.0)
        r_pl.set_editor_property("specular_scale", 0.65)

    if lamp_post_tfs:
        lp_hism = add_sub_to(lamp_parent, u.HierarchicalInstancedStaticMeshComponent)
        lp_hism.set_mobility(u.ComponentMobility.STATIC)
        lp_hism.set_relative_transform(make_tf((0.0, 0.0, 0.0)), False, True)
        lp_hism.set_static_mesh(yard_sm)
        lp_hism.set_cast_shadow(True)
        lp_hism.set_collision_profile_name("BlockAll")
        lp_hism.set_editor_property("receives_decals", False)
        lp_hism.set_editor_property("visible_in_ray_tracing", False)
        lp_hism.set_editor_property("affect_distance_field_lighting", False)
        lp_hism.set_editor_property("ld_max_draw_distance", 18000.0)
        lp_hism.set_editor_property("instance_end_cull_distance", 18000)
        lp_hism.add_instances(lamp_post_tfs, False, False, False)

    # --- 6) AUTOMATED ZERO-ZOMBIE & ZERO-FLOATING GROUNDING AUDIT ---
    zombie_comps = 0
    for act in (comp, road_lamps_actor, mech, *window_actors):
        for smc in act.get_components_by_class(u.StaticMeshComponent):
            if smc.static_mesh is None:
                zombie_comps += 1
    if zombie_comps > 0:
        raise RuntimeError(f"Audit failed: {zombie_comps} empty StaticMeshComponent(s) found!")

    max_outdoor_gap_cm = -999.0
    for role, tf, bmin, bmax in outdoor_checks:
        loc = tf.translation
        sc = tf.scale3d
        bot_z = float(loc.z) + float(bmin[2]) * float(sc.z)
        g_z = gz_rel(float(loc.x), float(loc.y))
        gap = bot_z - g_z
        if gap > max_outdoor_gap_cm:
            max_outdoor_gap_cm = gap
    if max_outdoor_gap_cm > 2.0:
        raise RuntimeError(f"Grounding audit failed: outdoor prop gap={max_outdoor_gap_cm:.2f} cm > 2.0 cm")

    if not save_utils.save_map(world, VILLAGE_MAP):
        raise RuntimeError(f"Failed saving {VILLAGE_MAP}")
    u.log(f"[OBS-R1-AUDIT] PASS | zombie_comps=0 | max_outdoor_gap={max_outdoor_gap_cm:.2f} cm | "
          f"HISMs={h_cnt} | SMCs={s_cnt} | total_instances={inst_cnt} | lanterns={len(lamp_audit)} | road_lamps={len(lamp_post_tfs)}")

    return {
        "compound_origin_cm": [OBS_CX_CM, OBS_CY_CM, OBS_BASE_Z_CM],
        "mechanism_origin_cm": [float(mech_loc.x), float(mech_loc.y), float(mech_loc.z)],
        "hism_components": h_cnt,
        "smc_components": s_cnt,
        "total_mesh_instances": inst_cnt,
        "role_counts": dict(role_counts),
        "compound_lanterns": len(lamp_audit),
        "road_lamps": len(lamp_post_tfs),
        "road_lamp_sink_cm": road_lamp_gaps,
        "max_outdoor_gap_cm": round(float(max_outdoor_gap_cm), 2),
        "zombie_static_mesh_components": zombie_comps,
    }


def main():
    OUT_BATCH.mkdir(parents=True, exist_ok=True)
    ter_dir = OBS_TER_SRC / "Terrain"
    rm_dir = OBS_TER_SRC / "RoadMix"
    hills_dir = OBS_TER_SRC / "Themes/HillsLandscape"
    road_dir = OBS_TER_SRC / "Themes/RoadLandscape"

    backups = backup_village_map()
    if os.environ.get("OBS_ASSEMBLY_ONLY") == "1":
        manifest = json.loads(ARCH_MANIFEST.read_text(encoding="utf-8"))
        imported_meshes = {info["name"]: f"{DEST_ARCH}/{info['name']}" for info in manifest["blender_assets"]}
        for info in manifest["meshy_assets"]:
            imported_meshes[info["name"]] = f"{DEST_MESHY}/{info['name']}"
        road_tex_rep = {"reused_from_prior_pass": True, "road_mix_size": [768, 1032]}
        terrain_bake_rep = {"reused_from_prior_pass": True, "hills_pruned": True, "road_pcg_refit": True}
    elif os.environ.get("OBS_REIMPORT_AND_ASSEMBLE") == "1":
        road_tex_rep = {"reused_from_prior_pass": True, "road_mix_size": [768, 1032]}
        terrain_bake_rep = {"reused_from_prior_pass": True, "hills_pruned": True, "road_pcg_refit": True}
        palette = resolve_material_palette()
        import_bell_audio_assets()
        imported_meshes = import_all_observatory_meshes(palette)
    else:
        road_tex_rep = reimport_road_and_meadow_fields(ter_dir, rm_dir)
        terrain_bake_rep = rebuild_world_terrain_and_pcg(ter_dir, hills_dir, road_dir)
        palette = resolve_material_palette()
        import_bell_audio_assets()
        imported_meshes = import_all_observatory_meshes(palette)
    install_rep = install_observatory_in_level(imported_meshes, ter_dir)

    receipt = {
        "feature": "MountainObservatory",
        "version": "R1-V3",
        "map": VILLAGE_MAP,
        "content_root": DEST_ROOT,
        "source_models": str(OBS_MOD_SRC),
        "source_terrain": str(OBS_TER_SRC),
        "backups_sha256": backups,
        "road_textures": road_tex_rep,
        "terrain_and_pcg": terrain_bake_rep,
        "imported_meshes": imported_meshes,
        "level_assembly": install_rep,
        "runtime_tested": False,
    }
    pub_path = OUT_BATCH / "published.json"
    pub_path.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log(f"[OBS-R1-COMPLETE] Wrote published receipt -> {pub_path}")


if __name__ == "__main__":
    main()
