"""Headless UE 5.8 All-in-One Installer for Redridge Iron Mine R2 (Heightmap-First Open-Pit Overhaul).

Executes cleanly in one headless UnrealEditor-Cmd (-run=pythonscript) pass:
  1. Restores clean pre-IronMine L_ForestPathForest.before_ironmine_r1.umap so the R2 stepped-pit
     Landscape Edit Layer & study PCG pruning/re-seating apply cleanly ONCE with zero drift.
  2. Applies WriteIronMineLandscapeLayer (R2 stepped pits + guaranteed C_LayerInfo on 221 m road & yard!)
     and exports exact reference.f32.
  3. Re-imports updated T_ContinuousMeadowField, T_CliffField (pit cut-banks + North escarpment!),
     T_RoadWearField, T_RoadMixField (polka-dot-free gravel yard + crisp valley road),
     T_TrackFrames, and T_ShoulderLeafField.
  4. Imports 2K wrapped-gutter Quixel Ground Atlases (BC/DX-N/ARH with real *_Displacement!) +
     1024x1024 T_IM_GroundZoneMask, and authors SM6 non-VT M_IM_WorkGround_Displaced (6-step POM +
     4-layer height-contrast interlocking + wet sump puddles + MPC_FPS_Weather wetness).
  5. Imports SM_IM_WorkGround_Terrain (44.7k tris conformed + 3D heightmap-displaced mesh, NoCollision)
     and all 8 B5 Open-Cut Mining Pit Kits (shoring walls, ramp kerbs, pit stairs, bedrock ledges,
     conical ore/slag heaps, sump drain trough).
  6. Rebuilds dual-state L_ForestIronMine sublevel snapping all props to the R2 open-pit heightmap,
     with timber crib shoring, ramp kerbs, host-rock collars framing M01..M04 recessed pits, and
     relocated Ruined props clearing the central open-cut pit.
  7. Rebakes L_ForestPathVillage surface, M-key map roads, near_grass.u8, meadow-fine, HillsLandscape,
     RoadLandscape + R48b/Plains HISM perf pass, and writes published_iron_mine_r2.json.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import shutil
import struct
import sys
from pathlib import Path

import unreal as u

TOOLS_FV = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/ForestVillage")
TOOLS_STABLE = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/VillageStable")
sys.path.insert(0, str(TOOLS_FV))
sys.path.insert(0, str(TOOLS_STABLE))

IM_R1_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/IronMine-R1")
IM_R2_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/IronMine-R2")
TER_BUILD = IM_R2_SRC / "TerrainBuild"
TER_DIR = TER_BUILD / "Terrain"
RM_DIR = TER_BUILD / "RoadMix"
HILLS_DIR = TER_BUILD / "Themes/HillsLandscape"
ROAD_DIR = TER_BUILD / "Themes/RoadLandscape"
ATLAS_DIR = IM_R2_SRC / "GroundAtlas"
R2_KIT_MF = IM_R2_SRC / "BlenderFBX/pit_kits_r2_manifest.json"
TERRAIN_RECEIPT = TER_BUILD / "ironmine-r2-terrain-receipt.json"

R1_BEFORE_FOREST = Path("F:/FPSGAMEData/ArtProduction/IronMine/R1-20261205/Before/L_ForestPathForest.before_ironmine_r1.umap")
OUT_BATCH = Path("F:/FPSGAMEData/ArtProduction/IronMine/R2-20261205")
BEFORE_DIR = OUT_BATCH / "Before"

os.environ["FPS_FOREST_REFERENCE_SOURCE"] = str(TER_DIR)
os.environ["FPS_FOREST_REFERENCE_BATCH"] = str(OUT_BATCH)
os.environ["FPS_FOREST_THEMES_SOURCE"] = str(TER_BUILD / "Themes")
os.environ["FPS_ROAD_R48_SOURCE"] = str(TER_BUILD)
os.environ["FPS_PLAINS_R1_SOURCE"] = str(TER_BUILD)
os.environ["FPS_PLAINS_R1_BATCH"] = str(OUT_BATCH)

import author_plains_r1 as pl_author  # noqa: E402
import author_road_upgrade_r48 as r48_author  # noqa: E402
import author_trail_cover_level as level  # noqa: E402
import author_trail_cover_materials as art  # noqa: E402
import iron_mine_camp_dressing_r4 as r4_dress  # noqa: E402
import optimize_hills_perf_r48b as perf_r48b  # noqa: E402

VILLAGE_MAP = "/Game/GameMaps/L_ForestPathVillage"
IRON_MINE_MAP = "/Game/ForestPathStudy/VillageRegion/IronMine/L_ForestIronMine"
REF_BASE = "/Game/ForestPathStudy/VillageRegion/Reference"

DEST_ROOT = "/Game/ForestPathStudy/VillageRegion/IronMine"
DEST_MESHES = f"{DEST_ROOT}/Meshes"
DEST_MATS = f"{DEST_ROOT}/Materials"
DEST_TEX = f"{DEST_MATS}/Textures"

IM_ORIGIN_CM = (3800.0, -3900.0, -180.0)

# Reusable verified resident meshes & VFX
SM_BLAST_FURNACE = "/Game/Props/BlastFurnace20260923/SM_BlastFurnace"
SM_ORE_CART = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Meshes/SM_CAV_R10_MineOreCart"
SM_RAIL_TURNTABLE = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Meshes/SM_CAV_R10_RailTurntable"
SM_DOUBLE_WINCH = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R11_MineRoom02/Meshes/SM_CAV_R11_DoubleDrumWinch"
SM_ABANDONED_CART = "/Game/Dungeons/UniversalEvents/MineEvents/Meshes/SM_DungeonEvent_AbandonedOreCart"
SM_HORSE_TROUGH = "/Game/ForestPathStudy/VillageRegion/Quarry/Arch/SM_QRY_HorseTrough"
SM_YARD_LAMP = "/Game/WorldGeneration/TemperateHills/VillageStable/PropsR43/SM_Stable_YardLampPost"
SM_LANTERN = "/Game/UnrealNormandy/StaticMeshes/SM_Props_Lantern_02A"
SM_CHAIN_LINK = "/Game/UndergroundTunnel/Meshes/Props/SM_ChainLink01a"
MI_CARPENTER_IRON = "/Game/WorldGeneration/TemperateHills/VillageCarpenter/Props/Surfaces/M_CarpenterIron"
MI_STAFF_WICK = "/Game/WorldGeneration/TemperateHills/ShopLighting/MI_StaffLampWick"
IES_LANTERN_CAGE = "/Game/WorldGeneration/TemperateHills/ShopLighting/IES/IES_LanternCage"
SM_CRATE_A = "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/SM_xchoej3_tier_2/StaticMeshes/SM_WarehouseQuixel_CrateA"
SM_BARREL = "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/SM_tmgpcg2fa_tier_2/StaticMeshes/SM_WarehouseQuixel_Barrel"
SM_WHITE_CLIFF_A = "/Game/WorldGeneration/TemperateHills/WhiteCliffs/Meshes/SM_WhiteCliffA_SolidR9"
SM_WHITE_CLIFF_B = "/Game/WorldGeneration/TemperateHills/WhiteCliffs/Meshes/SM_WhiteCliffB_SolidR9"
VFX_CHIMNEY_SMOKE = "/Game/NiagaraExamples/FX_Smoke/NS_Chimney_Smoke"
VFX_HEARTH = "/Game/Building/Campfire20261013/TorchFire/NS_CampfireTorchFire"
WEATHER_MPC = "/Game/Weather/Materials/MPC_FPS_Weather"

lib = u.EditorAssetLibrary
tools = u.AssetToolsHelpers.get_asset_tools()
ed = u.MaterialEditingLibrary
save_utils = u.EditorLoadingAndSavingUtils
actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
level_sub = u.get_editor_subsystem(u.LevelEditorSubsystem)
mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
sub_sys = u.get_engine_subsystem(u.SubobjectDataSubsystem)
sub_fn = u.SubobjectDataBlueprintFunctionLibrary
BOX_SHAPE = getattr(u, "ScriptCollisionShapeType", u.ScriptingCollisionShapeType).BOX


def require(addr: str):
    obj = u.load_asset(addr)
    if not obj:
        raise RuntimeError(f"Missing required asset: {addr}")
    return obj


def opt_load(addr: str):
    return u.load_asset(addr) if lib.does_asset_exist(addr) else None


def save(asset):
    if not lib.save_loaded_asset(asset, False):
        raise RuntimeError(f"Save failed: {asset.get_path_name()}")
    return asset


def add_subobj(actor, cls):
    parent = sub_sys.k2_gather_subobject_data_for_instance(actor)[0]
    handle, reason = sub_sys.add_new_subobject(u.AddNewSubobjectParams(parent_handle=parent, new_class=cls))
    obj = sub_fn.get_associated_object(sub_fn.get_data(handle))
    if not obj:
        raise RuntimeError(f"add_new_subobject failed for {cls}: {reason}")
    return obj


def build_ground_sampler():
    heights = struct.unpack("<" + str(1025 * 1025) + "h", (TER_DIR / "region.i16").read_bytes())

    def gz_world(x_cm: float, y_cm: float) -> float:
        gx = max(0.0, min(1024.0, x_cm * 0.01 + 624.0))
        gy = max(0.0, min(1024.0, y_cm * 0.01 + 320.0))
        i0 = max(0, min(1023, int(math.floor(gx))))
        j0 = max(0, min(1023, int(math.floor(gy))))
        uf, vf = gx - i0, gy - j0
        a = heights[j0 * 1025 + i0]
        d = heights[(j0 + 1) * 1025 + (i0 + 1)]
        if uf >= vf:
            return float(a * (1.0 - uf) + heights[j0 * 1025 + (i0 + 1)] * (uf - vf) + d * vf)
        return float(a * (1.0 - vf) + heights[(j0 + 1) * 1025 + i0] * (vf - uf) + d * uf)

    def gz_local(lx_cm: float, ly_cm: float) -> float:
        return gz_world(IM_ORIGIN_CM[0] + lx_cm, IM_ORIGIN_CM[1] + ly_cm) - IM_ORIGIN_CM[2]

    return gz_world, gz_local


def yard_sdf_m(xm: float, ym: float) -> float:
    qx = abs(xm - 38.0) - (20.5 - 7.5)
    qy = abs(ym + 39.0) - (20.0 - 7.5)
    base = math.hypot(max(qx, 0.0), max(qy, 0.0)) + min(max(qx, qy), 0.0) - 7.5
    # R7 SE Worker Shelter barracks wing (matches prepare_iron_mine_terrain_r2.py im_yard_sdf 1:1!)
    lx = abs(xm - (38.0 - 17.6)) - (6.8 - 2.8)
    ly = abs(ym - (-39.0 + 12.4)) - (7.6 - 2.8)
    lobe = math.hypot(max(lx, 0.0), max(ly, 0.0)) + min(max(lx, ly), 0.0) - 2.8
    k = 2.0
    h = max(k - abs(base - lobe), 0.0) / k
    return min(base, lobe) - h * h * k * 0.25


def min_dist_to_polyline_m(xm: float, ym: float, pts_m) -> float:
    best = 1e18
    for (ax, ay), (bx, by) in zip(pts_m, pts_m[1:]):
        dx, dy = bx - ax, by - ay
        l2 = dx * dx + dy * dy
        if l2 < 1e-8:
            d2 = (xm - ax) ** 2 + (ym - ay) ** 2
        else:
            t = max(0.0, min(1.0, ((xm - ax) * dx + (ym - ay) * dy) / l2))
            qx, qy = ax + dx * t, ay + dy * t
            d2 = (xm - qx) ** 2 + (ym - qy) ** 2
        if d2 < best:
            best = d2
    return math.sqrt(best)


# =============================================================================
# 1. RESTORE CLEAN PRE-IRONMINE L_ForestPathForest & APPLY R2 STEPPED-PIT LAYER
# =============================================================================
def restore_and_update_landscape_and_study_pcg() -> dict:
    BEFORE_DIR.mkdir(parents=True, exist_ok=True)
    # Save R1 snapshots before R2 changes
    for p in (
        Path("D:/FPS3D/FPSGAME/Content/GameMaps/L_ForestPathVillage.umap"),
        Path("D:/FPS3D/FPSGAME/Content/ForestPathStudy/VillageRegion/Reference/TrailLandscape/L_ForestPathForest.umap"),
        Path("D:/FPS3D/FPSGAME/Content/ForestPathStudy/VillageRegion/IronMine/L_ForestIronMine.umap"),
    ):
        if p.is_file():
            dst = BEFORE_DIR / f"{p.stem}.before_ironmine_r2{p.suffix}"
            if not dst.exists():
                shutil.copy2(p, dst)

    # Restore clean pre-IronMine L_ForestPathForest baseline so bank trees are NEVER double-reseated!
    forest_live = Path("D:/FPS3D/FPSGAME/Content/ForestPathStudy/VillageRegion/Reference/TrailLandscape/L_ForestPathForest.umap")
    if not R1_BEFORE_FOREST.is_file():
        raise RuntimeError(f"Missing pre-IronMine backup: {R1_BEFORE_FOREST}")
    shutil.copy2(R1_BEFORE_FOREST, forest_live)
    u.log(f"[IM-R2-RESTORE] Restored clean baseline L_ForestPathForest (sha256={hashlib.sha256(forest_live.read_bytes()).hexdigest()[:12]})")

    copy_map = level.copy
    world = save_utils.load_map(copy_map)
    if not world:
        raise RuntimeError(f"Could not load {copy_map}")

    all_actors = level.actor_list()
    landscape = next(
        a for a in all_actors
        if isinstance(a, u.Landscape) and a.get_path_name().startswith(copy_map + ".")
    )
    delta_file = str(TER_DIR / "ironmine-landscape-delta.i16")
    paint_file = str(TER_DIR / "ironmine-landscape-paint.u8")
    if not u.ForestVillageRegion.write_iron_mine_landscape_layer(landscape, delta_file, paint_file):
        raise RuntimeError("WriteIronMineLandscapeLayer failed on L_ForestPathForest")

    if not u.ForestVillageRegion.export_forest_surface(landscape, str(TER_DIR / "reference.f32")):
        raise RuntimeError("ExportForestSurface failed after R2 Landscape edit")

    road_pts_m = []
    for ln in (TER_DIR / "ironmine-road.csv").read_text(encoding="utf-8").splitlines()[1:]:
        if ln.strip():
            parts = ln.split(",")
            road_pts_m.append((float(parts[0]), float(parts[1])))

    ls_delta = struct.unpack("<" + str(505 * 505) + "h", (TER_DIR / "ironmine-landscape-delta.i16").read_bytes())

    def delta_at_cm(x_cm: float, y_cm: float) -> float:
        fx = max(0.0, min(504.0, x_cm * 0.01 + 252.0))
        fy = max(0.0, min(504.0, y_cm * 0.01 + 252.0))
        i0, j0 = min(503, int(math.floor(fx))), min(503, int(math.floor(fy)))
        ux, uy = fx - i0, fy - j0
        d00 = ls_delta[j0 * 505 + i0]
        d10 = ls_delta[j0 * 505 + i0 + 1]
        d01 = ls_delta[(j0 + 1) * 505 + i0]
        d11 = ls_delta[(j0 + 1) * 505 + i0 + 1]
        return float((d00 * (1.0 - ux) + d10 * ux) * (1.0 - uy) + (d01 * (1.0 - ux) + d11 * ux) * uy)

    pruned_total, reseated_total = 0, 0
    for a in all_actors:
        if not isinstance(a, u.PCGVolume) or not a.get_path_name().startswith(copy_map + "."):
            continue
        lbl = a.get_actor_label()
        is_canopy = ("Canopy" in lbl or "Hazel" in lbl or "Tree" in lbl)
        road_clear = 4.2 if is_canopy else 3.0
        yard_clear = 4.4 if is_canopy else 2.5
        v_pruned, v_reseated = 0, 0
        for comp in a.get_components_by_class(u.InstancedStaticMeshComponent):
            n = comp.get_instance_count()
            if n == 0:
                continue
            kept = []
            changed = False
            for idx in range(n):
                tf = comp.get_instance_transform(idx, world_space=True)
                xm, ym = float(tf.translation.x) * 0.01, float(tf.translation.y) * 0.01
                if -86.0 <= xm <= 86.0 and -74.0 <= ym <= 186.0:
                    ysdf = yard_sdf_m(xm, ym)
                    rd = min_dist_to_polyline_m(xm, ym, road_pts_m)
                    if ysdf <= yard_clear or rd <= road_clear:
                        v_pruned += 1
                        changed = True
                        continue
                    dz = delta_at_cm(float(tf.translation.x), float(tf.translation.y))
                    if abs(dz) > 0.5:
                        loc = tf.translation
                        rot_r = tf.rotation.rotator() if isinstance(tf.rotation, u.Quat) else tf.rotation
                        tf = u.Transform(location=u.Vector(loc.x, loc.y, loc.z + dz), rotation=rot_r, scale=tf.scale3d)
                        v_reseated += 1
                        changed = True
                kept.append(tf)
            if changed:
                comp.modify()
                comp.clear_instances()
                if kept:
                    comp.add_instances(kept, False, True, False)
        pruned_total += v_pruned
        reseated_total += v_reseated
        u.log(f"[IM-R2-STUDY-PCG] {lbl:26s} | pruned={v_pruned:4d} | reseated={v_reseated:4d}")

    if not save_utils.save_map(world, copy_map):
        raise RuntimeError("Could not save updated L_ForestPathForest")
    return {"pruned_total": pruned_total, "reseated_total": reseated_total}


# =============================================================================
# 2. RE-IMPORT UPDATED CLIFF / MEADOW / ROAD FIELDS (ZERO MASTER SHADER RECOMPILE!)
# =============================================================================
def reimport_world_fields() -> dict:
    pl_author.reimport_cm_field(TER_DIR / "T_ContinuousMeadowField.png")
    k = u.TextureCompressionSettings

    def reimp(png_p: Path, folder: str, name: str, comp, no_mips=False, bilin=False, never_str=False):
        if not png_p.is_file():
            raise RuntimeError(f"Missing field png: {png_p}")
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
        u.log(f"[IM-R2-FIELD] Updated {folder}/{name} ({tx.blueprint_get_size_x()}x{tx.blueprint_get_size_y()})")
        return tx

    # Update T_CliffField so steep open-pit cut-banks & sculpted North Escarpment expose pixel-sharp rock!
    reimp(TER_DIR / "T_CliffField.png", "/Game/ForestPathStudy/VillageRegion/CliffExposure", "T_CliffField", k.TC_BC7)
    reimp(RM_DIR / "T_RoadWearField.png", f"{REF_BASE}/GateRoad", "T_RoadWearField", k.TC_BC7)
    t_rmix = reimp(RM_DIR / "T_RoadMixField.png", f"{REF_BASE}/GateRoad/RoadMix", "T_RoadMixField",
                   k.TC_VECTOR_DISPLACEMENTMAP, no_mips=True, bilin=True, never_str=True)
    reimp(RM_DIR / "T_TrackFrames.png", f"{REF_BASE}/GateRoad/RoadMix", "T_TrackFrames",
          k.TC_VECTOR_DISPLACEMENTMAP, no_mips=True, bilin=True, never_str=True)
    reimp(RM_DIR / "Leaves/T_ShoulderLeafField.png",
          "/Game/ForestPathStudy/VillageRegion/WoodlandDressing/Leaves", "T_ShoulderLeafField", k.TC_GRAYSCALE)
    return {"road_mix_size": [int(t_rmix.blueprint_get_size_x()), int(t_rmix.blueprint_get_size_y())]}


# =============================================================================
# 3. IMPORT 2K DISPLACEMENT ATLASES + AUTHOR M_IM_WorkGround_Displaced (6-STEP POM!)
# =============================================================================
def author_displaced_ground_material():
    lib.make_directory(DEST_TEX)
    k = u.TextureCompressionSettings

    def imp_ground_tex(png_p: Path, name: str, comp, srgb: bool, never_str: bool = False):
        t = u.AssetImportTask()
        t.filename = str(png_p)
        t.destination_path = DEST_TEX
        t.destination_name = name
        t.replace_existing = True
        t.automated = True
        tools.import_asset_tasks([t])
        tx = require(f"{DEST_TEX}/{name}")
        tx.modify()
        try:
            tx.set_editor_property("virtual_texture_streaming", False)
        except Exception:
            pass
        tx.set_editor_property("srgb", bool(srgb))
        tx.set_editor_property("compression_settings", comp)
        tx.set_editor_property("compression_no_alpha", False)
        tx.set_editor_property("address_x", u.TextureAddress.TA_CLAMP)
        tx.set_editor_property("address_y", u.TextureAddress.TA_CLAMP)
        tx.set_editor_property("never_stream", bool(never_str))
        if name.startswith("T_IM_GroundAtlas"):
            tx.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_SHARPEN4)
            tx.set_editor_property("filter", u.TextureFilter.TF_TRILINEAR)
        if comp == k.TC_NORMALMAP:
            # Already flipped OpenGL -> DirectX during pack_iron_mine_ground_atlas_r2.py!
            tx.set_editor_property("flip_green_channel", False)
        save(tx)
        u.log(f"[IM-R2-GTEX] Imported {name} ({tx.blueprint_get_size_x()}x{tx.blueprint_get_size_y()})")
        return tx

    # CRITICAL: Custom HLSL TextureObject samples have no automatic UE5 streaming UV-density registration!
    # Keep never_stream=True on local ground textures so MIP 0 stays 100% razor-sharp!
    tx_zone  = imp_ground_tex(TER_DIR / "T_IM_GroundZoneMask.png", "T_IM_GroundZoneMask", k.TC_BC7, False, never_str=True)
    tx_usage = imp_ground_tex(TER_DIR / "T_IM_UsageWearMap.png",   "T_IM_UsageWearMap",   k.TC_BC7, False, never_str=True)
    tx_flow  = imp_ground_tex(TER_DIR / "T_IM_TrackFlowMap.png",   "T_IM_TrackFlowMap",   k.TC_BC7, False, never_str=True)
    tx_bc    = imp_ground_tex(ATLAS_DIR / "T_IM_GroundAtlas_BC.png",  "T_IM_GroundAtlas_BC",  k.TC_DEFAULT,   True,  never_str=True)
    tx_n     = imp_ground_tex(ATLAS_DIR / "T_IM_GroundAtlas_N.png",   "T_IM_GroundAtlas_N",   k.TC_NORMALMAP, False, never_str=True)
    tx_arh   = imp_ground_tex(ATLAS_DIR / "T_IM_GroundAtlas_ARH.png", "T_IM_GroundAtlas_ARH", k.TC_MASKS,     False, never_str=True)

    # Reuse approved R48/LumberMill 4K Stony/Mud/Gravel/Roots & Tire-Rut Atlases (+0.00 MB extra VRAM!)
    rm_pkg = f"{REF_BASE}/GateRoad/RoadMix"
    tx_stony_c = require(f"{rm_pkg}/T_StonyColor")
    tx_stony_n = require(f"{rm_pkg}/T_StonyNormal")
    tx_stony_a = require(f"{rm_pkg}/T_StonyARH")
    tx_tire_c  = require(f"{rm_pkg}/T_TireColor")
    tx_tire_n  = require(f"{rm_pkg}/T_TireNormal")
    tx_tire_a  = require(f"{rm_pkg}/T_TireARH")

    def required_sampler_type(tx):
        comp = tx.get_editor_property("compression_settings")
        if comp == k.TC_NORMALMAP:
            return u.MaterialSamplerType.SAMPLERTYPE_NORMAL
        if comp == k.TC_MASKS:
            return u.MaterialSamplerType.SAMPLERTYPE_MASKS
        if comp == k.TC_GRAYSCALE:
            return u.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE
        return u.MaterialSamplerType.SAMPLERTYPE_COLOR if bool(tx.get_editor_property("srgb")) else u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR

    mat_path = f"{DEST_MATS}/M_IM_WorkGround_Displaced"
    if lib.does_asset_exist(mat_path):
        mat = require(mat_path)
    else:
        mat = tools.create_asset("M_IM_WorkGround_Displaced", DEST_MATS, u.Material, u.MaterialFactoryNew())

    mat.modify()
    ed.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("used_with_nanite", False)
    mat.set_editor_property("used_with_static_lighting", False)
    mat.set_editor_property("tangent_space_normal", True)

    hlsl = (TOOLS_FV / "iron_mine_ground_displaced.ush").read_text(encoding="utf-8-sig")
    custom = ed.create_material_expression(mat, u.MaterialExpressionCustom)
    custom.set_editor_property("desc", "IronMine R4 Secondary-Authored Camp Ground (R48 Stony/Tire + 6-Step POM)")
    custom.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)

    in_names = [
        "P", "Eye", "MaskUV", "Wet",
        "ZoneMask", "UsageMap", "TrackFlow",
        "AtlasBC", "AtlasN", "AtlasARH",
        "StonyColor", "StonyNormal", "StonyARH",
        "TireColor", "TireNormal", "TireARH",
    ]
    in_pins = []
    for nm in in_names:
        ci = u.CustomInput()
        ci.set_editor_property("input_name", nm)
        in_pins.append(ci)
    custom.set_editor_property("inputs", in_pins)

    out_defs = [
        ("OutNormal", u.CustomMaterialOutputType.CMOT_FLOAT3),
        ("OutRoughness", u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutAO", u.CustomMaterialOutputType.CMOT_FLOAT1),
    ]
    out_pins = []
    for nm, ot in out_defs:
        co = u.CustomOutput()
        co.set_editor_property("output_name", nm)
        co.set_editor_property("output_type", ot)
        out_pins.append(co)
    custom.set_editor_property("additional_outputs", out_pins)
    custom.set_editor_property("code", hlsl)

    n_pos = ed.create_material_expression(mat, u.MaterialExpressionWorldPosition)
    n_eye = ed.create_material_expression(mat, u.MaterialExpressionCameraPositionWS)
    n_uv = ed.create_material_expression(mat, u.MaterialExpressionTextureCoordinate)
    n_wet = ed.create_material_expression(mat, u.MaterialExpressionCollectionParameter)
    n_wet.set_editor_property("collection", require(WEATHER_MPC))
    n_wet.set_editor_property("parameter_name", "WeatherWetness")

    def tex_obj(tx):
        n = ed.create_material_expression(mat, u.MaterialExpressionTextureObject)
        n.set_editor_property("texture", tx)
        n.set_editor_property("sampler_type", required_sampler_type(tx))
        return n

    wires = [
        (n_pos, "", "P"),
        (n_eye, "", "Eye"),
        (n_uv, "", "MaskUV"),
        (n_wet, "", "Wet"),
        (tex_obj(tx_zone),    "", "ZoneMask"),
        (tex_obj(tx_usage),   "", "UsageMap"),
        (tex_obj(tx_flow),    "", "TrackFlow"),
        (tex_obj(tx_bc),      "", "AtlasBC"),
        (tex_obj(tx_n),       "", "AtlasN"),
        (tex_obj(tx_arh),     "", "AtlasARH"),
        (tex_obj(tx_stony_c), "", "StonyColor"),
        (tex_obj(tx_stony_n), "", "StonyNormal"),
        (tex_obj(tx_stony_a), "", "StonyARH"),
        (tex_obj(tx_tire_c),  "", "TireColor"),
        (tex_obj(tx_tire_n),  "", "TireNormal"),
        (tex_obj(tx_tire_a),  "", "TireARH"),
    ]
    for src_n, src_p, dst_p in wires:
        if not ed.connect_material_expressions(src_n, src_p, custom, dst_p):
            raise RuntimeError(f"Failed wiring {dst_p} on M_IM_WorkGround_Displaced")

    n_zero = ed.create_material_expression(mat, u.MaterialExpressionConstant)
    n_zero.set_editor_property("r", 0.0)
    n_spec = ed.create_material_expression(mat, u.MaterialExpressionConstant)
    n_spec.set_editor_property("r", 0.42)

    assert ed.connect_material_property(custom, "", u.MaterialProperty.MP_BASE_COLOR)
    assert ed.connect_material_property(custom, "OutNormal", u.MaterialProperty.MP_NORMAL)
    assert ed.connect_material_property(custom, "OutRoughness", u.MaterialProperty.MP_ROUGHNESS)
    assert ed.connect_material_property(custom, "OutAO", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    assert ed.connect_material_property(n_zero, "", u.MaterialProperty.MP_METALLIC)
    assert ed.connect_material_property(n_spec, "", u.MaterialProperty.MP_SPECULAR)

    ed.recompile_material(mat)
    if hasattr(u.ForestVillageRegion, "flush_all_shader_compilation"):
        u.ForestVillageRegion.flush_all_shader_compilation()
    stats = ed.get_statistics(mat)
    save(mat)
    u.log(f"[IM-R2-GMAT] Compiled & saved {mat_path} (PS_instr={stats.get_editor_property('num_pixel_shader_instructions')}, samplers={stats.get_editor_property('num_samplers')})")
    return mat


# =============================================================================
# 4. IMPORT R2 CONFORMED GROUND MESH + 8 B5 PIT KITS
# =============================================================================
def import_r2_meshes(mat_ground) -> dict:
    lib.make_directory(DEST_MESHES)
    kit_list = json.loads(R2_KIT_MF.read_text(encoding="utf-8"))
    imported = {}

    for entry in kit_list:
        name = entry["name"]
        fbx_p = Path(entry["fbx"])
        if not fbx_p.is_file():
            raise RuntimeError(f"Missing R2 FBX: {fbx_p}")
        opts = u.FbxImportUI()
        opts.import_mesh = True
        opts.import_materials = False
        opts.import_textures = False
        opts.import_as_skeletal = False
        opts.automated_import_should_detect_type = False
        opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
        sm_opts = opts.static_mesh_import_data
        sm_opts.combine_meshes = True
        sm_opts.auto_generate_collision = False
        sm_opts.generate_lightmap_u_vs = False
        sm_opts.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
        sm_opts.import_uniform_scale = 1.0

        t = u.AssetImportTask()
        t.filename = str(fbx_p)
        t.destination_path = DEST_MESHES
        t.destination_name = name
        t.replace_existing = True
        t.automated = True
        t.options = opts
        tools.import_asset_tasks([t])

        sm = require(f"{DEST_MESHES}/{name}")
        sm.modify()

        # Bind materials (resolve verified MI_IM_* asset names cleanly)
        mat_alias = {
            f"{DEST_MATS}/MI_IM_Wood_Restored": f"{DEST_MATS}/MI_IM_Timber_Tarred",
            f"{DEST_MATS}/MI_IM_Wood_Ruined": f"{DEST_MATS}/MI_IM_Timber_Charred",
            f"{DEST_MATS}/MI_IM_RustyIron": f"{DEST_MATS}/MI_IM_ForgedRustIron",
            f"{DEST_MATS}/MI_IM_Ground_RedGravel": f"{DEST_MATS}/MI_IM_WorkGround_Restored",
            f"{DEST_MATS}/MI_IM_Ground_CoalSlag": f"{DEST_MATS}/MI_IM_CoalSlag_Restored",
        }
        mat_paths = entry.get("materials", [])
        n_slots = len(sm.get_editor_property("static_materials"))
        for idx in range(max(1, n_slots)):
            mp = mat_paths[min(idx, len(mat_paths) - 1)]
            mp = mat_alias.get(mp, mp)
            m_obj = mat_ground if mp.endswith("M_IM_WorkGround_Displaced") else require(mp)
            sm.set_material(idx, m_obj)

        # Nanite setting
        ns = sm.get_editor_property("nanite_settings")
        ns.enabled = bool(entry.get("nanite", True))
        sm.set_editor_property("nanite_settings", ns)

        # Collision setup: static irregular/sloping R2 kits use Nanite-fallback complex collision
        # (eliminates Python KBoxElem copy-by-value full-AABB air-walls on conical heaps & bedrock ledges).
        mesh_sub.remove_collisions(sm)
        if not entry.get("no_collision", False) or name in ("SM_IM_BedrockSeam_LedgeA", "SM_IM_BedrockSeam_LedgeB", "SM_IM_PitRamp_Kerb_4m"):
            bs = sm.get_editor_property("body_setup")
            agg = bs.get_editor_property("agg_geom")
            agg.set_editor_property("box_elems", [])
            agg.set_editor_property("convex_elems", [])
            bs.set_editor_property("agg_geom", agg)
            bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
            sm.set_editor_property("body_setup", bs)

        save(sm)
        imported[name] = sm
        u.log(f"[IM-R2-MESH] Imported {name} (nanite={entry.get('nanite')}, cols={len(cols)})")

    # R8: Author pitch-black subterranean abyss light-blocker & dark tunnel rock materials (+0.00 MB VRAM!)
    abyss_path = f"{DEST_MATS}/M_IM_Adit_AbyssBlack"
    # R10: M_IM_Adit_AbyssBlack & M_IM_AditBlackMist are authored by fix_iron_mine_adit_mist_and_rock_r10.py
    # (Opaque matte-black bumpy PBR rock with Specular=0/Roughness=1/Nanite=True; never overwrite with old Unlit blue!)
    if not lib.does_asset_exist(abyss_path):
        import fix_iron_mine_adit_mist_and_rock_r10 as r10_adit
        r10_adit.build_matte_black_rock_abyss(
            require(f"{DEST_TEX}/T_IM_CoalDebris_N"),
            require(f"{DEST_TEX}/T_IM_CoalDebris_ORM"),
        )
    m_abyss = require(abyss_path)

    trock_path = f"{DEST_MATS}/MI_IM_Adit_TunnelRock"
    m_tri = require(f"{DEST_MATS}/M_IM_TriplanarRock")
    if lib.does_asset_exist(trock_path):
        mi_trock = u.load_asset(trock_path)
    else:
        mi_trock = tools.create_asset("MI_IM_Adit_TunnelRock", DEST_MATS, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    mi_trock.modify()
    ed.set_material_instance_parent(mi_trock, m_tri)
    ed.set_material_instance_vector_parameter_value(mi_trock, "RockTint", u.LinearColor(0.11, 0.10, 0.10, 1.0))
    ed.set_material_instance_vector_parameter_value(mi_trock, "OxideBandTint", u.LinearColor(0.32, 0.16, 0.10, 1.0))
    ed.set_material_instance_scalar_parameter_value(mi_trock, "WorldUVScale", 0.006)
    ed.set_material_instance_scalar_parameter_value(mi_trock, "OxideBandStrength", 0.22)
    ed.set_material_instance_scalar_parameter_value(mi_trock, "RoughnessBias", 0.06)
    ed.update_material_instance(mi_trock)
    save(mi_trock)

    # Import R8 Subterranean Adit Tunnel Recess (SM_IM_AditTunnelRecess.fbx -> watertight dark mine shaft!)
    recess_fbx = IM_R2_SRC / "Meshes/SM_IM_AditTunnelRecess.fbx"
    if recess_fbx.is_file():
        ropts = u.FbxImportUI()
        ropts.import_mesh = True
        ropts.import_materials = False
        ropts.import_textures = False
        ropts.import_as_skeletal = False
        ropts.automated_import_should_detect_type = False
        ropts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
        rsm_opts = ropts.static_mesh_import_data
        rsm_opts.combine_meshes = True
        rsm_opts.auto_generate_collision = False
        rsm_opts.generate_lightmap_u_vs = False
        rsm_opts.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
        rsm_opts.import_uniform_scale = 1.0

        rtask = u.AssetImportTask()
        rtask.filename = str(recess_fbx)
        rtask.destination_path = DEST_MESHES
        rtask.destination_name = "SM_IM_AditTunnelRecess"
        rtask.replace_existing = True
        rtask.automated = True
        rtask.options = ropts
        tools.import_asset_tasks([rtask])

        sm_rec = require(f"{DEST_MESHES}/SM_IM_AditTunnelRecess")
        sm_rec.modify()
        mi_tar = require(f"{DEST_MATS}/MI_IM_Timber_Tarred")
        for si, smat in enumerate(sm_rec.get_editor_property("static_materials")):
            sname = str(smat.material_slot_name).lower()
            if "abyss" in sname or si == 2:
                sm_rec.set_material(si, m_abyss)
            elif "timber" in sname or si == 1:
                sm_rec.set_material(si, mi_tar)
            else:
                sm_rec.set_material(si, mi_trock)
        ns = sm_rec.get_editor_property("nanite_settings")
        ns.enabled = True
        mesh_sub.set_nanite_settings(sm_rec, ns, True)
        mesh_sub.remove_collisions(sm_rec)
        # Complex-as-simple against the 2,997-tri Nanite fallback mesh: walkable portal mouth + watertight bumpy black rock back wall.
        bs = sm_rec.get_editor_property("body_setup")
        agg = bs.get_editor_property("agg_geom")
        agg.set_editor_property("box_elems", [])
        agg.set_editor_property("convex_elems", [])
        bs.set_editor_property("agg_geom", agg)
        bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        sm_rec.set_editor_property("body_setup", bs)
        save(sm_rec)
        imported["SM_IM_AditTunnelRecess"] = sm_rec
        u.log("[IM-R8-MESH] Imported SM_IM_AditTunnelRecess (3 slots + complex-as-simple watertight portal)")

    return imported


# =============================================================================
# 5. REBUILD DUAL-STATE L_ForestIronMine SUBLEVEL FOR R2 OPEN-CUT PIT LAYOUT!
# =============================================================================
def rebuild_iron_mine_sublevel(r2_meshes: dict) -> dict:
    _, gz_local = build_ground_sampler()

    def load_im(name: str):
        return r2_meshes[name] if name in r2_meshes else require(f"{DEST_MESHES}/{name}")

    world = save_utils.new_blank_map(False)
    if not world:
        raise RuntimeError("Could not create blank map for L_ForestIronMine")

    compound = actors_sub.spawn_actor_from_class(u.Actor, u.Vector(0.0, 0.0, 0.0))
    compound.set_actor_label("IronMine_Compound")
    compound.set_editor_property("tags", [u.Name("IronMine.R1"), u.Name("IronMine.R2")])
    if not compound.root_component:
        add_subobj(compound, u.SceneComponent)
    compound.root_component.set_mobility(u.ComponentMobility.STATIC)

    counts = {"shared": 0, "restored": 0, "ruin": 0, "lights": 0, "vfx": 0}

    def add_mesh(
        sm, loc, yaw=0.0, pitch=0.0, roll=0.0, scale=1.0,
        state="Shared", solid=True, snap_ground=False, snap_min_footprint=False, sink_cm=0.0,
        mat_override=None, cast_shadow=True, cull_cm=36000.0, receives_decals=False,
    ):
        if not sm:
            return None
        comp = add_subobj(compound, u.StaticMeshComponent)
        comp.set_mobility(u.ComponentMobility.STATIC)
        comp.set_static_mesh(sm)
        if mat_override:
            for si in range(max(1, len(sm.get_editor_property("static_materials")))):
                comp.set_material(si, mat_override)
        lx, ly, lz = float(loc[0]), float(loc[1]), float(loc[2])
        sc = scale if isinstance(scale, (tuple, list)) else (scale, scale, scale)
        rot_r = u.Rotator(pitch=float(pitch), yaw=float(yaw), roll=float(roll))
        sc_v = u.Vector(float(sc[0]), float(sc[1]), float(sc[2]))
        if snap_min_footprint:
            # Seat by the LOWEST ground elevation under all 4 transformed bottom bbox corners + bottom center
            # so steep slopes NEVER leave any downhill corner floating in midair!
            bb = sm.get_bounding_box()
            tf0 = u.Transform(location=u.Vector(lx, ly, 0.0), rotation=rot_r, scale=sc_v)
            xs = (float(bb.min.x), float(bb.max.x))
            ys = (float(bb.min.y), float(bb.max.y))
            z0 = float(bb.min.z)
            bot_local = [(x, y, z0) for x in xs for y in ys] + [(0.5 * (xs[0] + xs[1]), 0.5 * (ys[0] + ys[1]), z0)]
            req_z = []
            for bx, by, bz in bot_local:
                wp = tf0.transform_location(u.Vector(bx, by, bz))
                req_z.append(gz_local(float(wp.x), float(wp.y)) - float(wp.z))
            lz = min(req_z) - float(sink_cm)
        elif snap_ground:
            lz = gz_local(lx, ly) - float(sink_cm)
        comp.set_editor_property("relative_location", u.Vector(lx, ly, lz))
        comp.set_editor_property("relative_rotation", rot_r)
        comp.set_editor_property("relative_scale3d", sc_v)
        comp.set_collision_profile_name("BlockAll" if solid else "NoCollision")
        comp.set_cast_shadow(bool(cast_shadow))
        comp.set_editor_property("receives_decals", bool(receives_decals))
        comp.set_editor_property("ld_max_draw_distance", float(cull_cm))
        comp.set_editor_property("visible_in_ray_tracing", False)
        tags = [u.Name(f"IronMine.{state}")]
        if solid:
            tags.append(u.Name("IronMine.Solid"))
        comp.set_editor_property("component_tags", tags)
        counts[state.lower()] = counts.get(state.lower(), 0) + 1
        return comp

    def add_point_light(loc, intensity, color_rgb, radius, falloff_k=8.0, src_r=26.0, soft_r=48.0,
                        spec_scale=0.14, max_draw=7200.0, fade_range=1500.0, state="Restored"):
        lt = add_subobj(compound, u.PointLightComponent)
        lt.set_mobility(u.ComponentMobility.MOVABLE)
        lt.set_editor_property("relative_location", u.Vector(float(loc[0]), float(loc[1]), float(loc[2])))
        lt.set_editor_property("intensity_units", u.LightUnits.UNITLESS)
        lt.set_intensity(float(intensity))
        lt.set_light_color(u.LinearColor(float(color_rgb[0]), float(color_rgb[1]), float(color_rgb[2]), 1.0))
        lt.set_editor_property("attenuation_radius", float(radius))
        lt.set_editor_property("use_inverse_squared_falloff", False)
        lt.set_editor_property("light_falloff_exponent", float(falloff_k))
        lt.set_editor_property("source_radius", float(src_r))
        lt.set_editor_property("soft_source_radius", float(soft_r))
        lt.set_editor_property("inverse_exposure_blend", 0.76)
        lt.set_editor_property("specular_scale", float(spec_scale))
        lt.set_cast_shadows(False)
        lt.set_editor_property("cast_volumetric_shadow", False)
        lt.set_editor_property("volumetric_scattering_intensity", 0.0)
        lt.set_editor_property("max_draw_distance", float(max_draw))
        lt.set_editor_property("max_distance_fade_range", float(fade_range))
        lt.set_editor_property("component_tags", [u.Name(f"IronMine.{state}")])
        counts["lights"] += 1
        return lt

    def add_vfx(asset_path: str, loc, scale=1.0, state="Restored"):
        ns = opt_load(asset_path)
        if not ns:
            return None
        vc = add_subobj(compound, u.NiagaraComponent)
        vc.set_mobility(u.ComponentMobility.MOVABLE)
        vc.set_asset(ns)
        vc.set_editor_property("relative_location", u.Vector(float(loc[0]), float(loc[1]), float(loc[2])))
        vc.set_editor_property("relative_scale3d", u.Vector(float(scale), float(scale), float(scale)))
        vc.set_editor_property("auto_activate", True)
        vc.set_editor_property("component_tags", [u.Name(f"IronMine.{state}")])
        counts["vfx"] += 1
        return vc

    def fit_scale_to_height(sm, target_h_cm: float, fallback: float = 1.0) -> float:
        if not sm:
            return fallback
        h = max(1.0, float(sm.get_bounds().box_extent.z) * 2.0)
        return max(0.25, min(4.0, target_h_cm / h))

    # Load resident & R1/R2 assets (Blast Furnace & Hearth VFX removed in R8 per user direction)
    sm_cart = opt_load(SM_ORE_CART)
    sm_turntable = opt_load(SM_RAIL_TURNTABLE)
    sm_winch = opt_load(SM_DOUBLE_WINCH)
    sm_abandoned = opt_load(SM_ABANDONED_CART)
    sm_trough = opt_load(SM_HORSE_TROUGH)
    sm_lamp = opt_load(SM_YARD_LAMP)
    sm_crate = opt_load(SM_CRATE_A)
    sm_barrel = opt_load(SM_BARREL)
    sm_cliff_a = opt_load(SM_WHITE_CLIFF_A)
    sm_cliff_b = opt_load(SM_WHITE_CLIFF_B)
    mi_ironstone = require(f"{DEST_MATS}/MI_IM_Cliff_Ironstone")

    # =========================================================================
    # A. SHARED PERMANENT GROUND & OPEN-CUT MINING PIT GEOLOGY / ARCHITECTURE
    # =========================================================================
    # 1) High-Resolution Conformed + 3D Heightmap-Displaced Ground Surface (M_IM_WorkGround_Displaced!)
    #    NoCollision (physics = 100% authoritative Landscape), CastShadow=False, ReceivesDecals=True (ONLY ground receives wear decals!)
    add_mesh(
        load_im("SM_IM_WorkGround_Terrain"), (0, 0, 0),
        state="Shared", solid=False, cast_shadow=False, cull_cm=39000.0, receives_decals=True,
    )

    # 2) Continuous Sculpted North Ironstone Escarpment Buttresses (R8: zero-overlap mountain-portal embedding,
    #    clears Winch/Headframe/NW Fence/Rails by >= 25 cm while eliminating floating East cliff shelf via broad grounded CliffA!)
    ca_s = fit_scale_to_height(sm_cliff_a, 860.0, 0.78) if sm_cliff_a else 1.0
    cb_s = fit_scale_to_height(sm_cliff_b, 800.0, 0.72) if sm_cliff_b else 1.0
    if sm_cliff_a and sm_cliff_b:
        # Rear & crowning ironstone cliff mass directly behind SM_IM_MineAdit_* & swallowing SM_IM_AditTunnelRecess (clear of Winch & rails!)
        add_mesh(sm_cliff_a, (2380, -460, 0),  yaw=180.0, scale=(ca_s * 1.08, ca_s * 1.24, ca_s * 1.28), state="Shared", snap_min_footprint=True, sink_cm=65.0, mat_override=mi_ironstone)
        # Left cliff cheek flanking West stone wing of Mine Adit (clears NW Trench fence X=1480 & rails!)
        add_mesh(sm_cliff_b, (2400, -1260, 0), yaw=162.0, scale=(cb_s * 1.08, cb_s * 1.18, cb_s * 1.20), state="Shared", snap_min_footprint=True, sink_cm=55.0, mat_override=mi_ironstone)
        # Far-West escarpment buttress
        add_mesh(sm_cliff_a, (2240, -1920, 0), yaw=132.0, scale=(ca_s * 1.06, ca_s * 1.14, ca_s * 1.18), state="Shared", snap_min_footprint=True, sink_cm=45.0, mat_override=mi_ironstone)
        # East escarpment buttress (replaces floating SM_WhiteCliffB shelf @ (2740,520) with broad grounded SM_WhiteCliffA deeply buried!)
        add_mesh(sm_cliff_a, (2780,   640, 0), yaw=198.0, scale=(ca_s * 1.02, ca_s * 1.14, ca_s * 1.22), state="Shared", snap_min_footprint=True, sink_cm=110.0, mat_override=mi_ironstone)
        add_mesh(sm_cliff_a, (2540,  1480, 0), yaw=218.0, scale=(ca_s * 1.06, ca_s * 1.18, ca_s * 1.16), state="Shared", snap_min_footprint=True, sink_cm=60.0, mat_override=mi_ironstone)
        add_mesh(sm_cliff_b, (1560,  2280, 0), yaw=245.0, scale=(cb_s * 0.85, cb_s * 0.92, cb_s * 0.96), state="Shared", snap_min_footprint=True, sink_cm=40.0, mat_override=mi_ironstone)

    # 3) Real-World Open-Cut Pit Architecture: Ramp Kerbs, Pit Stairs, Drain Sump!
    #    (Pit-rim wooden fences now reuse approved LumberMill SM_LM_CampFencePanel* in iron_mine_camp_dressing_r4.py — zero custom duplicate fences!)
    sm_kerb = load_im("SM_IM_PitRamp_Kerb_4m")
    sm_stairs = load_im("SM_IM_PitBench_Stairs")
    sm_ledge_a = load_im("SM_IM_BedrockSeam_LedgeA")
    sm_ledge_b = load_im("SM_IM_BedrockSeam_LedgeB")
    sm_ore_heap = load_im("SM_IM_OreHeap_Conical")
    sm_slag_heap = load_im("SM_IM_SlagHeap_Conical")
    sm_drain = load_im("SM_IM_PitDrain_Trough")

    # Heavy timber haulage ramp guard-kerbs seated by lowest corner along BOTH sides of the wide East Pit Ramp (ZERO corner float!)
    add_mesh(sm_kerb, (-280, 1280, 0), yaw=98.0, pitch=-6.0, scale=(0.85, 1.0, 1.0), state="Shared", solid=False, snap_min_footprint=True, sink_cm=6.0)
    add_mesh(sm_kerb, (-350,  920, 0), yaw=98.0, pitch=-7.2, scale=(0.82, 1.0, 1.0), state="Shared", solid=False, snap_min_footprint=True, sink_cm=6.0)
    add_mesh(sm_kerb, (-790, 1220, 0), yaw=98.0, pitch=-6.0, scale=(0.85, 1.0, 1.0), state="Shared", solid=False, snap_min_footprint=True, sink_cm=6.0)
    add_mesh(sm_kerb, (-860,  860, 0), yaw=98.0, pitch=-7.0, scale=(0.82, 1.0, 1.0), state="Shared", solid=False, snap_min_footprint=True, sink_cm=8.0)

    # Low-profile slope-hugging timber sleeper pit stairs climbing UP the SW pit cut-bank (max_abs_err=4.0 cm across all 6 steps!)
    add_mesh(sm_stairs, (-1120, -80, 0), yaw=-85.0, state="Shared", solid=False, snap_ground=True, sink_cm=4.0)

    # Recessed pit drainage sump grate centered in the flat wet low sump hollow (verified >= 3.05 m clear of ALL 14 ore veins, kerbs & stairs!)
    add_mesh(sm_drain, (-760, -240, 0), yaw=18.0, scale=0.75, state="Shared", solid=False, snap_min_footprint=True, sink_cm=6.0)

    # 4) Half-Buried Stratified Ironstone Host-Rock Seam Ledges framing outer pit cut-banks (verified ZERO overlap w/ all 14 ore veins, furnace, heaps & trough!)
    ledge_specs = [
        # Main Open-Cut Pit outer cut-bank rims
        (sm_ledge_a, (-1480,  260, 0),  12.0, (0.95, 0.90, 0.82), 38.0),
        (sm_ledge_b, (  -40,  660, 0), 145.0, (0.85, 0.85, 0.72), 46.0),
        # NW Prospecting Trench outer rock outcrop (clear of M02 @ 980..-1380 & shoring @ 1460,-1420)
        (sm_ledge_b, (  680, -1960, 0), 108.0, (0.90, 0.85, 0.76), 46.0),
        # NE Cliff-Toe Ore Cut outer rock outcrop (clear of M04 @ 880,1320, HorseTrough @ 320,1520 & cliff walls)
        (sm_ledge_b, (  560,  2060, 0),  82.0, (0.88, 0.85, 0.74), 50.0),
    ]
    for sm_l, loc_l, yaw_l, sc_l, sk_l in ledge_specs:
        add_mesh(sm_l, loc_l, yaw=yaw_l, scale=sc_l, state="Shared", solid=True, snap_min_footprint=True, sink_cm=sk_l)

    # 5) Real 3D Conical Crushed-Ore Stockpile & Coal-Slag Tailings Mounds (Crushed dark ironstone rock material + ZERO clipping!)
    #    R8: Former Blast Furnace site (-1180, -980) replaced with twin non-overlapping crushed iron-ore & ironstone rubble stockpiles!
    mi_ore_heap = opt_load(f"{DEST_MATS}/MI_IM_OreHeap_CrushedIron")
    add_mesh(sm_ore_heap,  ( -480, -1620, 0), yaw=24.0,  scale=(1.05, 1.00, 0.98), state="Shared", solid=True, snap_ground=True, sink_cm=20.0, mat_override=mi_ore_heap)
    add_mesh(sm_slag_heap, (-1680, -1580, 0), yaw=-40.0, scale=(0.92, 0.90, 0.94), state="Shared", solid=True, snap_ground=True, sink_cm=22.0)
    add_mesh(sm_ore_heap,  (-1180,  -900, 0), yaw=38.0,  scale=(0.94, 0.90, 0.92), state="Shared", solid=True, snap_ground=True, sink_cm=22.0, mat_override=mi_ore_heap)
    add_mesh(sm_slag_heap, (-1660, -1070, 0), yaw=-62.0, scale=(0.62, 0.60, 0.60), state="Shared", solid=True, snap_ground=True, sink_cm=20.0, mat_override=mi_ore_heap)
    add_mesh(sm_ore_heap,  (-1580,  -420, 0), yaw=115.0, scale=(0.72, 0.70, 0.68), state="Restored", solid=True, snap_ground=True, sink_cm=16.0, mat_override=mi_ore_heap)

    # 6) R8 Watertight Subterranean Mine Adit Tunnel Recess (pitch-black abyss baffle ahead of mountain slope + 4 walkable threshold colliders!)
    adit_floor_z = gz_local(1450.0, -450.0)
    sm_adit_recess = opt_load(f"{DEST_MESHES}/SM_IM_AditTunnelRecess")
    if sm_adit_recess:
        add_mesh(sm_adit_recess, (1620, -450, adit_floor_z - 4.0), yaw=0.0, state="Shared", solid=True, cast_shadow=True, cull_cm=32000.0)

    # =========================================================================
    # B. RESTORED STATE HERO LANDMARKS & LIVE INDUSTRIAL PRODUCTION LOOP
    # =========================================================================
    add_mesh(load_im("SM_IM_Headframe_Restored"), (1060, 440, 0), yaw=-135.0, state="Restored", snap_ground=True, sink_cm=14.0)
    add_mesh(sm_winch, (1680, 520, 0), yaw=-125.0, scale=0.88, state="Restored", snap_ground=True, sink_cm=12.0)

    add_mesh(load_im("SM_IM_MineAdit_Restored"), (1620, -450, adit_floor_z - 10.0), yaw=180.0, state="Restored", solid=True)

    add_mesh(load_im("SM_IM_GateArch_Restored"), (-250, 1800, 0), yaw=123.4, state="Restored", snap_ground=True, sink_cm=10.0)
    add_mesh(load_im("SM_IM_MineSignpost"), (-740, 1820, 0), yaw=125.0, state="Restored", snap_ground=True, sink_cm=0.0)
    add_mesh(sm_trough, (320, 1520, 0), yaw=35.0, state="Restored", snap_ground=True, sink_cm=-5.5)

    add_mesh(load_im("SM_IM_OreCrusherShed_Restored"), (180, -1380, 0), yaw=90.0, state="Restored", snap_ground=True, sink_cm=10.0)

    # 2026-12-22: Role 1 Iron-Ore Dressing Bench (reuses calibrated SM_QRY_MasonBench with resident Iron Mine rock materials, +0 MB VRAM!)
    # Seated flush on visible SM_IM_WorkGround_Terrain (+7.5 cm), facing 164 deg WorkYaw (synced 1:1 with IronMineOperationsSubsystem.cpp).
    sm_mason_bench = opt_load("/Game/ForestPathStudy/VillageRegion/Quarry/WorkersR2/SM_QRY_MasonBench")
    if sm_mason_bench:
        c_bench = add_mesh(sm_mason_bench, (-850, -1210, 7.5), yaw=74.0, state="Restored", solid=True, cull_cm=15000.0)
        if c_bench:
            c_bench.set_editor_property("can_ever_affect_navigation", True)
            c_bench.set_editor_property("component_tags", [u.Name("IronMine.Restored"), u.Name("IronMine.Solid"), u.Name("IronMine.MasonBench")])
            mi_fresh = opt_load("/Game/WorldGeneration/TemperateHills/OreRocks/MI_OreMineral_Iron")
            mi_sawn = opt_load("/Game/WorldGeneration/TemperateHills/OreRocks/MI_OreHost_Iron")
            for si, smat in enumerate(sm_mason_bench.get_editor_property("static_materials")):
                sname = str(smat.material_slot_name)
                if sname == "FreshLime" and mi_fresh:
                    c_bench.set_material(si, mi_fresh)
                elif sname == "WeatheredBed" and mi_ore_heap:
                    c_bench.set_material(si, mi_ore_heap)
                elif sname == "Sawn" and mi_sawn:
                    c_bench.set_material(si, mi_sawn)

    # PigIron ingot stacks retained cleanly at Crusher/Stockpile sorting bay (Stack #1 seated south clear of Iron-Ore Dressing Bench!)
    add_mesh(load_im("SM_IM_PigIron_IngotStack"), (-860, -1460, 0), yaw=22.0, state="Restored", snap_ground=True, sink_cm=3.0)
    add_mesh(load_im("SM_IM_PigIron_IngotStack"), (-1060, -1340, 0), yaw=32.0, state="Restored", snap_ground=True, sink_cm=3.0)

    # Complete 96 cm Narrow-Gauge Rail Spine locked strictly on protected Z=0 rail corridor (+7.5 cm matching raised ground mesh!)
    # R8: Extends directly into the dark misty mountain-embedded Mine Adit portal!
    rail_z = 7.5
    add_mesh(sm_turntable, (180, -450, rail_z), yaw=0.0, state="Restored", solid=True)
    for rx in (345.0, 745.0, 1145.0):
        add_mesh(load_im("SM_IM_Rail_Straight_4m"), (rx, -450, rail_z), yaw=0.0, state="Restored", solid=True)
    add_mesh(load_im("SM_IM_Rail_Straight_4m"), (1545.0, -450, rail_z), yaw=0.0, scale=(0.56, 1.0, 1.0), state="Restored", solid=True)
    for ry in (-285.0, 115.0):
        add_mesh(load_im("SM_IM_Rail_Straight_4m"), (180, ry, rail_z), yaw=90.0, state="Restored", solid=True)
    add_mesh(load_im("SM_IM_Rail_BumperStop"), (180, 545, rail_z), yaw=90.0, state="Restored", solid=True)
    add_mesh(load_im("SM_IM_Rail_Straight_4m"), (180, -615, rail_z), yaw=-90.0, state="Restored", solid=True)
    add_mesh(load_im("SM_IM_Rail_BumperStop"), (180, -1045, rail_z), yaw=-90.0, state="Restored", solid=True)

    add_mesh(sm_cart, (920, -450, rail_z + 12.0), yaw=0.0, state="Restored", solid=True)
    add_mesh(load_im("SM_IM_MineCart_IronLoad"), (920, -450, rail_z + 70.0), yaw=0.0, state="Restored", solid=False, mat_override=mi_ironstone)
    add_mesh(sm_cart, (180, 220, rail_z + 12.0), yaw=90.0, state="Restored", solid=True)
    add_mesh(load_im("SM_IM_MineCart_IronLoad"), (180, 220, rail_z + 70.0), yaw=90.0, state="Restored", solid=False, mat_override=mi_ironstone)

    # Restored Yard Lamp Posts (ue5-lighting-workflow standard: SM_Props_Lantern_02A + forged SM_ChainLink01a bail ring
    # interlocked with SM_Stable_YardLampPost J-hook (37.13, 0.16, 230.52), Unitless k=8.0, R=1800, 3250K, IES_LanternCage!)
    sm_lantern = opt_load(SM_LANTERN)
    sm_chain = opt_load(SM_CHAIN_LINK)
    mi_iron = opt_load(MI_CARPENTER_IRON)
    mi_wick = opt_load(MI_STAFF_WICK)
    ies_lantern = opt_load(IES_LANTERN_CAGE)
    lamp_specs = [
        ((-420, 1320),  160.0),   # Gate Forecourt West Flank (clear of GateArch, Crates, Barrels & Ramp Kerb; avenue 100% open!)
        (( 420,  440),  -90.0),   # Headframe Yard (clear of Headframe & rails!)
        ((-140, -1020),  45.0),   # Crusher Apron
        ((-120, 1120),   90.0),   # Main Pit Haulage Ramp Head (clear of North ramp kerb!)
    ]
    yard_bail_tfs = []
    lan_bb = sm_lantern.get_bounding_box() if sm_lantern else None
    ch_bb = sm_chain.get_bounding_box() if sm_chain else None
    for (lx, ly), lyaw in lamp_specs:
        gz = gz_local(lx, ly)
        pz = gz - 6.0
        add_mesh(sm_lamp, (lx, ly, pz), yaw=lyaw, state="Restored", solid=True)
        rad = math.radians(lyaw)
        ca, sa = math.cos(rad), math.sin(rad)
        hx = lx + (37.129 * ca - 0.163 * sa)
        hy = ly + (37.129 * sa + 0.163 * ca)
        bot_z = pz + 191.374
        light_z = pz + 207.574
        if sm_lantern and lan_bb:
            lsc = 36.0 / max(1.0, float(lan_bb.max.z - lan_bb.min.z))
            lcx = 0.5 * (float(lan_bb.min.x) + float(lan_bb.max.x))
            lcy = 0.5 * (float(lan_bb.min.y) + float(lan_bb.max.y))
            lcomp = add_subobj(compound, u.StaticMeshComponent)
            lcomp.set_mobility(u.ComponentMobility.STATIC)
            lcomp.set_static_mesh(sm_lantern)
            if mi_wick:
                lcomp.set_material(0, mi_wick)
            ltf = u.MathLibrary.compose_transforms(
                u.Transform(location=u.Vector(-lcx, -lcy, -float(lan_bb.min.z))),
                u.Transform(location=u.Vector(hx, hy, bot_z), rotation=u.Rotator(yaw=lyaw + 90.0), scale=u.Vector(lsc, lsc, lsc)),
            )
            lcomp.set_relative_transform(ltf, False, True)
            lcomp.set_cast_shadow(False)
            lcomp.set_collision_profile_name("NoCollision")
            lcomp.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
            lcomp.set_editor_property("receives_decals", False)
            lcomp.set_editor_property("visible_in_ray_tracing", False)
            lcomp.set_editor_property("affect_distance_field_lighting", False)
            lcomp.set_editor_property("ld_max_draw_distance", 8500.0)
            lcomp.set_editor_property("component_tags", [u.Name("IronMine.Restored"), u.Name("IronMine.YardLampLantern")])
        if sm_chain and ch_bb:
            csc = 8.5 / max(1.0, float(ch_bb.max.x - ch_bb.min.x))
            cmid = u.Vector(
                0.5 * (float(ch_bb.min.x) + float(ch_bb.max.x)),
                0.5 * (float(ch_bb.min.y) + float(ch_bb.max.y)),
                0.5 * (float(ch_bb.min.z) + float(ch_bb.max.z)),
            )
            yard_bail_tfs.append(u.MathLibrary.compose_transforms(
                u.Transform(location=-cmid),
                u.Transform(location=u.Vector(hx, hy, pz + 228.124), rotation=u.Rotator(pitch=90.0, yaw=lyaw), scale=u.Vector(csc, csc, csc)),
            ))
        lt = add_point_light((hx, hy, light_z), 2.75, (1.0, 1.0, 1.0), radius=1800.0, falloff_k=8.0,
                             src_r=28.0, soft_r=50.0, spec_scale=0.12, max_draw=7200.0, fade_range=1500.0, state="Restored")
        lt.set_editor_property("relative_rotation", u.Rotator(pitch=-90.0, yaw=lyaw, roll=0.0))
        lt.set_editor_property("use_temperature", True)
        lt.set_editor_property("temperature", 3250.0)
        if ies_lantern:
            lt.set_ies_texture(ies_lantern)
            lt.set_editor_property("use_ies_brightness", False)
    if yard_bail_tfs and sm_chain:
        bism = add_subobj(compound, u.InstancedStaticMeshComponent)
        bism.set_mobility(u.ComponentMobility.STATIC)
        bism.set_static_mesh(sm_chain)
        if mi_iron:
            bism.set_material(0, mi_iron)
        bism.set_cast_shadow(False)
        bism.set_collision_profile_name("NoCollision")
        bism.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        bism.set_editor_property("receives_decals", False)
        bism.set_editor_property("visible_in_ray_tracing", False)
        bism.set_editor_property("affect_distance_field_lighting", False)
        bism.set_cull_distances(0, 8500)
        bism.set_editor_property("component_tags", [u.Name("IronMine.Restored"), u.Name("IronMine.YardLampLantern")])
        bism.add_instances(yard_bail_tfs, False, False, False)

    # R8: Blast Furnace hearth light, campfire flames & chimney smoke removed (replaced by crushed ore heaps & scree!)

    # Reusable verified resident meshes & VFX
    SM_WORKER_SHELTER = "/Game/ForestPathStudy/VillageRegion/Quarry/Arch/SM_QRY_WorkerShelter"
    SM_WORKER_SHELTER_RUINED = "/Game/ForestPathStudy/VillageRegion/Quarry/Ruined/SM_QRY_WorkerShelter_Ruined"
    sm_shelter_restored = require(SM_WORKER_SHELTER)
    sm_shelter_ruined = require(SM_WORKER_SHELTER_RUINED)

    # R7 2-Story Walkable Worker Shelter Barracks (reusing Quarry SM_QRY_WorkerShelter*, +0.00 MB VRAM!)
    # Seated at WS_XY=(-1700, 1240), WS_YAW=-68 deg, opening NNE onto Gate Forecourt & Pit Ramp!
    # DZ_BLDG = +29.5 cm above raw Landscape gz_local == exact +22.0 cm above SM_IM_WorkGround_Terrain (+7.5 cm):
    #   bottom stone stoop step top = +6.0 cm above visible ground, 1F floor = WS_Z + 16.0, foundation buried >110 cm!
    WS_XY = (-1700.0, 1240.0)
    WS_YAW = -68.0
    ws_rad = math.radians(WS_YAW)
    ws_ca, ws_sa = math.cos(ws_rad), math.sin(ws_rad)
    ws_corners = [
        (WS_XY[0] + bx * ws_ca - by * ws_sa, WS_XY[1] + bx * ws_sa + by * ws_ca)
        for bx, by in ((-350.0, -390.0), (350.0, -390.0), (350.0, 550.0), (-350.0, 550.0), (0.0, 0.0))
    ]
    WS_Z = max(gz_local(cx, cy) for cx, cy in ws_corners) + 29.5
    u.log(f"[IM-R7-SHELTER] Seating SM_QRY_WorkerShelter* @ ({WS_XY[0]:.1f}, {WS_XY[1]:.1f}, {WS_Z:.1f}), yaw={WS_YAW:.1f}")
    add_mesh(sm_shelter_restored, (WS_XY[0], WS_XY[1], WS_Z), yaw=WS_YAW, state="Restored", solid=True, cast_shadow=True, cull_cm=36000.0)
    add_mesh(sm_shelter_ruined,   (WS_XY[0], WS_XY[1], WS_Z), yaw=WS_YAW, state="Ruin",     solid=True, cast_shadow=True, cull_cm=36000.0)

    # Restored Supply Crates & Barrels near Gate Forecourt (cleared SE porch zone for Worker Shelter & walking corridor!)
    for sm_p, (px, py), pyaw in [
        (sm_crate,  ( -640, 1340),  32.0),
        (sm_barrel, ( -540, 1440),   0.0),
    ]:
        add_mesh(sm_p, (px, py, 0), yaw=pyaw, state="Restored", snap_ground=True, sink_cm=-5.0)

    # =========================================================================
    # C. RUINED / DAMAGED STATE HERO LANDMARKS (ZERO FLOATING, ZERO CLIPPING, 100% PIT ACCESSIBLE!)
    # =========================================================================
    add_mesh(load_im("SM_IM_Headframe_Ruined"), (1060, 440, 0), yaw=-135.0, state="Ruin", snap_ground=True, sink_cm=14.0)
    add_mesh(load_im("SM_IM_MineAdit_Ruined"), (1620, -450, adit_floor_z - 10.0), yaw=180.0, state="Ruin", solid=True)
    add_mesh(load_im("SM_IM_GateArch_Ruined"), (-250, 1800, 0), yaw=123.4, state="Ruin", snap_ground=True, sink_cm=10.0)
    add_mesh(load_im("SM_IM_OreCrusherShed_Ruined"), (180, -1380, 0), yaw=90.0, state="Ruin", snap_ground=True, sink_cm=10.0)
    # R8: SM_IM_BlastFurnace_Ruined removed (Shared twin crushed iron-ore & scree heaps occupy (-1220,-910) / (-1590,-1090)!)
    # Relocated on dead-flat R7 pads (WreckedOreWagon clear of GateArch & Shelter; CollapsedMinerTent preserved on SW Rim!)
    add_mesh(load_im("SM_IM_WreckedOreWagon_Ruined"), (-980, 1680, 0), yaw=28.0, state="Ruin", snap_ground=True, sink_cm=10.0)
    add_mesh(load_im("SM_IM_CollapsedMinerTent_Ruined"), (-1540, -340, 0), yaw=-20.0, state="Ruin", snap_ground=True, sink_cm=12.0)

    # Torn rails & derailed ore cart sitting flat on upper terrace beside broken rails (ZERO floating, ZERO rail/Headframe clipping!)
    add_mesh(load_im("SM_IM_Rail_Broken_Ruined"), (520, -450, rail_z), yaw=0.0, state="Ruin", solid=True)
    add_mesh(load_im("SM_IM_Rail_Broken_Ruined"), (180, -180, rail_z), yaw=90.0, state="Ruin", solid=True)
    add_mesh(load_im("SM_IM_Rail_Broken_Ruined"), (180, -620, rail_z), yaw=-90.0, state="Ruin", solid=True)
    add_mesh(sm_abandoned, (520, -680, gz_local(520, -680) + 6.0), yaw=32.0, pitch=0.0, roll=0.0, state="Ruin", solid=True)

    # =========================================================================
    # D. R4+R7 WILD-CAMP 3D SCREE/BALLAST, WEAR DECALS, EXPANDED FENCE, SHELTER INTERIOR & FERNS!
    # =========================================================================
    r4_rep = r4_dress.populate_iron_mine_camp_dressing(compound, gz_local, ws_pose=(WS_XY, WS_Z, WS_YAW))
    counts["r4_dressing"] = r4_rep

    lib.make_directory(DEST_ROOT)
    if not save_utils.save_map(world, IRON_MINE_MAP):
        raise RuntimeError(f"Failed saving {IRON_MINE_MAP}")
    u.log(f"[IM-R2-SUBLEVEL] Authored & saved {IRON_MINE_MAP}: {json.dumps(counts)}")
    return counts


# =============================================================================
# 6. REBAKE L_ForestPathVillage & BIND R2 SUBLEVEL
# =============================================================================
def rebuild_village_map_and_bind() -> dict:
    gz_world, _ = build_ground_sampler()
    receipt_ter = json.loads(TERRAIN_RECEIPT.read_text(encoding="utf-8"))

    world = save_utils.load_map(VILLAGE_MAP)
    if not world or not level_sub.set_current_level_by_name("L_ForestPathVillage"):
        raise RuntimeError(f"Could not load {VILLAGE_MAP}")

    actors = level.actor_list()
    region = next(
        a for a in actors
        if isinstance(a, u.ForestVillageRegion) and a.get_path_name().startswith(VILLAGE_MAP + ".")
    )

    if not region.bake_reference_surface(str(TER_DIR), art.asset(art.ref + "/MI_ForestReference")):
        raise RuntimeError("bake_reference_surface failed")
    region.bake_map_roads(str(TER_DIR))

    if not region.install_grass_cover(str(TER_DIR / "Grass/near_grass.u8"), True):
        raise RuntimeError("install_grass_cover failed")
    level.src = TER_DIR
    fine_cnt, fine_cells = level.place_meadows(world)
    u.log(f"[IM-R2-GRASS] Reinstalled near_grass.u8 & meadow-fine ({fine_cnt} clumps / {fine_cells} cells)")

    templates = [
        c for a in actors
        if isinstance(a, u.PCGVolume) and "/L_ForestPathForest." in a.get_path_name()
        for c in a.get_components_by_class(u.InstancedStaticMeshComponent)
    ]
    if not templates:
        raise RuntimeError("Missing PCGVolume templates in L_ForestPathForest")

    if not region.bake_vegetation(str(HILLS_DIR / "planting.bin"), templates, "HillsLandscape"):
        raise RuntimeError("Failed baking pruned HillsLandscape")
    if not region.bake_vegetation(str(ROAD_DIR / "planting.bin"), templates, "RoadLandscape"):
        raise RuntimeError("Failed baking expanded RoadLandscape")

    r48_author.R48_SRC = TER_BUILD
    refit_rep = r48_author.refit_road_pcg_and_spawners(region, ROAD_DIR / "road-slot-rules.json")
    u.log(f"[IM-R2-ROAD-PCG] Refitted RoadLandscape PCG: {json.dumps(refit_rep)}")

    # Ensure L_ForestIronMine streaming binding & origin are up to date
    im_world_obj = u.load_object(None, f"{IRON_MINE_MAP}.L_ForestIronMine")
    if not isinstance(im_world_obj, u.World):
        raise RuntimeError(f"Could not load saved Iron Mine world: {IRON_MINE_MAP}")
    region.modify()
    region.set_editor_property("iron_mine_level", im_world_obj)
    region.set_editor_property("iron_mine_origin", u.Vector(*IM_ORIGIN_CM))

    # Re-seat roadside fixtures cleanly to R2 heightmap
    for a in list(actors):
        if a.get_actor_label() == "IronMine_HaulRoadFixtures" or "IronMine.RoadFixtures" in map(str, a.tags):
            actors_sub.destroy_actor(a)

    fix_actor = actors_sub.spawn_actor_from_class(u.Actor, u.Vector(0.0, 0.0, 0.0))
    fix_actor.set_actor_label("IronMine_HaulRoadFixtures")
    fix_actor.set_editor_property("tags", [u.Name("IronMine.RoadFixtures")])
    if not fix_actor.root_component:
        add_subobj(fix_actor, u.SceneComponent)
    fix_actor.root_component.set_mobility(u.ComponentMobility.STATIC)

    sm_lamp = opt_load(SM_YARD_LAMP)
    sm_lantern = opt_load(SM_LANTERN)
    sm_chain = opt_load(SM_CHAIN_LINK)
    mi_iron = opt_load(MI_CARPENTER_IRON)
    mi_wick = opt_load(MI_STAFF_WICK)
    ies_lantern = opt_load(IES_LANTERN_CAGE)
    lan_bb = sm_lantern.get_bounding_box() if sm_lantern else None
    ch_bb = sm_chain.get_bounding_box() if sm_chain else None
    road_bail_tfs = []
    sm_sign = require(f"{DEST_MESHES}/SM_IM_MineSignpost")
    for ls in receipt_ter.get("lantern_sites", []):
        lx, ly = float(ls["x_cm"]), float(ls["y_cm"])
        lz = gz_world(lx, ly) - 8.0
        lyaw = float(ls["yaw_deg"])
        rad = math.radians(lyaw)
        ca, sa = math.cos(rad), math.sin(rad)
        hx = lx + (37.129 * ca - 0.163 * sa)
        hy = ly + (37.129 * sa + 0.163 * ca)
        bot_z = lz + 191.374
        light_z = lz + 207.574
        if sm_lamp:
            c = add_subobj(fix_actor, u.StaticMeshComponent)
            c.set_mobility(u.ComponentMobility.STATIC)
            c.set_static_mesh(sm_lamp)
            c.set_editor_property("relative_location", u.Vector(lx, ly, lz))
            c.set_editor_property("relative_rotation", u.Rotator(pitch=0.0, yaw=lyaw, roll=0.0))
            c.set_collision_profile_name("BlockAll")
            c.set_editor_property("receives_decals", False)
            c.set_editor_property("ld_max_draw_distance", 22000.0)
            c.set_editor_property("visible_in_ray_tracing", False)
        if sm_lantern and lan_bb:
            lsc = 36.0 / max(1.0, float(lan_bb.max.z - lan_bb.min.z))
            lcx = 0.5 * (float(lan_bb.min.x) + float(lan_bb.max.x))
            lcy = 0.5 * (float(lan_bb.min.y) + float(lan_bb.max.y))
            lcomp = add_subobj(fix_actor, u.StaticMeshComponent)
            lcomp.set_mobility(u.ComponentMobility.STATIC)
            lcomp.set_static_mesh(sm_lantern)
            if mi_wick:
                lcomp.set_material(0, mi_wick)
            ltf = u.MathLibrary.compose_transforms(
                u.Transform(location=u.Vector(-lcx, -lcy, -float(lan_bb.min.z))),
                u.Transform(location=u.Vector(hx, hy, bot_z), rotation=u.Rotator(yaw=lyaw + 90.0), scale=u.Vector(lsc, lsc, lsc)),
            )
            lcomp.set_relative_transform(ltf, False, True)
            lcomp.set_cast_shadow(False)
            lcomp.set_collision_profile_name("NoCollision")
            lcomp.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
            lcomp.set_editor_property("receives_decals", False)
            lcomp.set_editor_property("visible_in_ray_tracing", False)
            lcomp.set_editor_property("affect_distance_field_lighting", False)
            lcomp.set_editor_property("ld_max_draw_distance", 8500.0)
            lcomp.set_editor_property("component_tags", [u.Name("IronMine.RoadLampLantern")])
        if sm_chain and ch_bb:
            csc = 8.5 / max(1.0, float(ch_bb.max.x - ch_bb.min.x))
            cmid = u.Vector(
                0.5 * (float(ch_bb.min.x) + float(ch_bb.max.x)),
                0.5 * (float(ch_bb.min.y) + float(ch_bb.max.y)),
                0.5 * (float(ch_bb.min.z) + float(ch_bb.max.z)),
            )
            road_bail_tfs.append(u.MathLibrary.compose_transforms(
                u.Transform(location=-cmid),
                u.Transform(location=u.Vector(hx, hy, lz + 228.124), rotation=u.Rotator(pitch=90.0, yaw=lyaw), scale=u.Vector(csc, csc, csc)),
            ))
        lt = add_subobj(fix_actor, u.PointLightComponent)
        lt.set_mobility(u.ComponentMobility.MOVABLE)
        lt.set_editor_property("relative_location", u.Vector(hx, hy, light_z))
        lt.set_editor_property("relative_rotation", u.Rotator(pitch=-90.0, yaw=lyaw, roll=0.0))
        lt.set_editor_property("intensity_units", u.LightUnits.UNITLESS)
        lt.set_intensity(2.85)
        lt.set_light_color(u.LinearColor(1.0, 1.0, 1.0, 1.0))
        lt.set_editor_property("use_temperature", True)
        lt.set_editor_property("temperature", 3250.0)
        lt.set_editor_property("attenuation_radius", 1850.0)
        lt.set_editor_property("use_inverse_squared_falloff", False)
        lt.set_editor_property("light_falloff_exponent", 8.0)
        lt.set_editor_property("source_radius", 28.0)
        lt.set_editor_property("soft_source_radius", 50.0)
        lt.set_editor_property("inverse_exposure_blend", 0.76)
        lt.set_editor_property("specular_scale", 0.12)
        lt.set_cast_shadows(False)
        lt.set_editor_property("cast_volumetric_shadow", False)
        lt.set_editor_property("volumetric_scattering_intensity", 0.0)
        lt.set_editor_property("max_draw_distance", 7400.0)
        lt.set_editor_property("max_distance_fade_range", 1500.0)
        if ies_lantern:
            lt.set_ies_texture(ies_lantern)
            lt.set_editor_property("use_ies_brightness", False)
    if road_bail_tfs and sm_chain:
        bism = add_subobj(fix_actor, u.InstancedStaticMeshComponent)
        bism.set_mobility(u.ComponentMobility.STATIC)
        bism.set_static_mesh(sm_chain)
        if mi_iron:
            bism.set_material(0, mi_iron)
        bism.set_cast_shadow(False)
        bism.set_collision_profile_name("NoCollision")
        bism.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        bism.set_editor_property("receives_decals", False)
        bism.set_editor_property("visible_in_ray_tracing", False)
        bism.set_editor_property("affect_distance_field_lighting", False)
        bism.set_cull_distances(0, 8500)
        bism.set_editor_property("component_tags", [u.Name("IronMine.RoadLampLantern")])
        bism.add_instances(road_bail_tfs, False, False, False)

    for sx, sy, syaw in [(-10450.0, 25150.0, -145.0), (-6780.0, 17030.0, -108.0)]:
        sz = gz_world(sx, sy) - 6.0
        c = add_subobj(fix_actor, u.StaticMeshComponent)
        c.set_mobility(u.ComponentMobility.STATIC)
        c.set_static_mesh(sm_sign)
        c.set_editor_property("relative_location", u.Vector(sx, sy, sz))
        c.set_editor_property("relative_rotation", u.Rotator(pitch=0.0, yaw=syaw, roll=0.0))
        c.set_collision_profile_name("BlockAll")
        c.set_editor_property("receives_decals", False)
        c.set_editor_property("ld_max_draw_distance", 24000.0)
        c.set_editor_property("visible_in_ray_tracing", False)

    if not save_utils.save_map(world, VILLAGE_MAP):
        raise RuntimeError("Failed saving L_ForestPathVillage")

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
    u.log(f"[IM-R2-PERF] Tuned HISM perf & saved L_ForestPathVillage: {json.dumps(perf_rep)}")
    return {"fine_meadow": fine_cnt, "fine_cells": fine_cells, "road_refit": refit_rep, "perf": perf_rep}


def main():
    OUT_BATCH.mkdir(parents=True, exist_ok=True)
    if os.environ.get("FPS_IM_R2_ASSETS_ONLY") == "1":
        study_pcg = {"skipped": True}
        field_rep = {"skipped": True}
        r4_dress.upgrade_iron_mine_weathering_shaders()
        mat_ground = author_displaced_ground_material()
        r2_meshes = import_r2_meshes(mat_ground)
        sublevel_counts = rebuild_iron_mine_sublevel(r2_meshes)
        village_rep = {"skipped": True}
    else:
        if os.environ.get("FPS_IM_R2_ONLY_VILLAGE") == "1":
            study_pcg = {"skipped": True}
            field_rep = {"skipped": True}
            mat_ground = require(f"{DEST_MATS}/M_IM_WorkGround_Displaced")
            r2_meshes = {}
            sublevel_counts = {"skipped": True}
        else:
            study_pcg = restore_and_update_landscape_and_study_pcg()
            field_rep = reimport_world_fields()
            r4_dress.upgrade_iron_mine_weathering_shaders()
            mat_ground = author_displaced_ground_material()
            r2_meshes = import_r2_meshes(mat_ground)
            sublevel_counts = rebuild_iron_mine_sublevel(r2_meshes)
        village_rep = rebuild_village_map_and_bind()

    receipt = {
        "status": "OK",
        "version": "IronMine-R2",
        "iron_mine_map": IRON_MINE_MAP,
        "study_pcg": study_pcg,
        "world_fields": field_rep,
        "ground_material": mat_ground.get_path_name(),
        "r2_meshes": sorted(r2_meshes.keys()),
        "sublevel_counts": sublevel_counts,
        "village_rebuild": village_rep,
    }
    (OUT_BATCH / "published_iron_mine_r2.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    u.log(f"IRON_MINE_INSTALL_R2_OK -> {OUT_BATCH / 'published_iron_mine_r2.json'}")


if __name__ == "__main__":
    main()
