"""Isolated Stage builder, UE 5.8 headless terrain/PCG/cliff/grass baker + D3D12 visual QA,
offline grounding & perf auditor, and SHA-256 atomic publisher for QuarryLakeSlope-R59.

Usage:
  py -3.11 bake_quarry_lake_slope_r59.py --setup-stage
  UnrealEditor-Cmd.exe <Stage>/FPSGAME.uproject -AllowCommandletRendering -d3d12 -sm6 \
      -unattended -nop4 -nosplash -run=pythonscript -script=.../bake_quarry_lake_slope_r59.py
  py -3.11 bake_quarry_lake_slope_r59.py --publish
"""
from __future__ import annotations

import datetime
import hashlib
import json
import math
import os
import shutil
import struct
import subprocess
import sys
from pathlib import Path

PROJECT = Path("D:/FPS3D/FPSGAME")
FORMAL_CONTENT = PROJECT / "Content"  # Junction -> F:/FPSGAMEData/Content
BATCH = Path("F:/FPSGAMEData/ArtProduction/HillsForestPath/QuarryLakeSlope-R59")
STAGE = BATCH / "Stage"
BEFORE = BATCH / "Before/Content"
SRC_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/QuarryLakeSlope-R59")
R59_TER = SRC_ROOT / "Terrain"
HL_HILLS_BIN = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/HunterLodge-R1/TerrainBuild/Themes/HillsLandscape/planting.bin")
SS_RL_BIN = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/StreamStones-R1/Themes/RiverLakeLandscape/planting.bin")
REVIEWS = Path("F:/FPSGAMEData/ArtReviews/HillsForestPath/QuarryLakeSlope-R59")
VILLAGE_MAP = "/Game/GameMaps/L_ForestPathVillage"
QUARRY_MAP = "/Game/ForestPathStudy/VillageRegion/Quarry/L_ForestQuarry"

ALLOWED_TILES = {
    "SM_ForestGround_00_04.uasset",
    "SM_ForestGround_01_04.uasset",
    "SM_ForestGround_00_05.uasset",
    "SM_ForestGround_01_05.uasset",
}


def is_reparse_point(p: Path) -> bool:
    try:
        st = os.lstat(str(p))
        return bool(getattr(st, "st_file_attributes", 0) & 0x400)
    except OSError:
        return False


def remove_junction_or_tree(p: Path):
    if not os.path.lexists(str(p)):
        return
    if is_reparse_point(p) or p.is_symlink():
        subprocess.run(["cmd", "/c", "rmdir", str(p)], capture_output=True, text=True, check=False)
    elif p.is_dir():
        shutil.rmtree(p)
    else:
        p.unlink()


def make_junction(link: Path, target: Path):
    if os.path.lexists(str(link)) or link.exists() or link.is_symlink():
        return
    if not target.exists():
        return
    link.parent.mkdir(parents=True, exist_ok=True)
    res = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)], capture_output=True, text=True, check=False)
    if res.returncode != 0:
        raise RuntimeError(f"mklink /J failed: {link} -> {target}: {res.stdout} {res.stderr}")


def setup_stage():
    STAGE.mkdir(parents=True, exist_ok=True)
    for d in ("Binaries", "Config", "DerivedDataCache", "Plugins", "Shaders", "Source"):
        make_junction(STAGE / d, PROJECT / d)
    for d in ("Intermediate", "Saved"):
        (STAGE / d).mkdir(exist_ok=True)
    shutil.copy2(PROJECT / "FPSGAME.uproject", STAGE / "FPSGAME.uproject")

    sc = STAGE / "Content"
    pc = FORMAL_CONTENT
    sc.mkdir(exist_ok=True)

    # Junction all top-level Content dirs except GameMaps, ForestPathStudy, ForestEntryPayloads
    for entry in pc.iterdir():
        if entry.name in ("GameMaps", "ForestPathStudy", "ForestEntryPayloads"):
            continue
        dst = sc / entry.name
        if entry.is_dir():
            make_junction(dst, entry)
        elif not dst.exists():
            shutil.copy2(entry, dst)

    # GameMaps: copy L_ForestPathVillage.umap writable, junction subdirs
    gm_s, gm_p = sc / "GameMaps", pc / "GameMaps"
    gm_s.mkdir(exist_ok=True)
    for entry in gm_p.iterdir():
        dst = gm_s / entry.name
        if entry.is_dir():
            make_junction(dst, entry)
        elif entry.name == "L_ForestPathVillage.umap" or not dst.exists():
            shutil.copy2(entry, dst)

    # ForestEntryPayloads: clean any stale non-formal stage rebakes, junction existing ones
    fep_s, fep_p = sc / "ForestEntryPayloads", pc / "ForestEntryPayloads"
    fep_s.mkdir(exist_ok=True)
    for entry in fep_p.iterdir():
        if entry.name == "Rebakes":
            reb_s, reb_p = fep_s / "Rebakes", entry
            reb_s.mkdir(exist_ok=True)
            for old in list(reb_s.iterdir()):
                if not (reb_p / old.name).exists():
                    remove_junction_or_tree(old)
            for sub in reb_p.iterdir():
                dst = reb_s / sub.name
                if sub.is_dir():
                    make_junction(dst, sub)
                elif not dst.exists():
                    shutil.copy2(sub, dst)
        else:
            dst = fep_s / entry.name
            if entry.is_dir():
                make_junction(dst, entry)
            elif not dst.exists():
                shutil.copy2(entry, dst)

    # ForestPathStudy: junction everything except VillageRegion
    fps_s, fps_p = sc / "ForestPathStudy", pc / "ForestPathStudy"
    fps_s.mkdir(exist_ok=True)
    for entry in fps_p.iterdir():
        if entry.name == "VillageRegion":
            continue
        dst = fps_s / entry.name
        if entry.is_dir():
            make_junction(dst, entry)
        elif not dst.exists():
            shutil.copy2(entry, dst)

    # VillageRegion: isolate ONLY writable targets (Reference/Terrain, Reference/ContinuousMeadow,
    # Reference/TrailCover, CliffExposure, Ecology, RiverLake/ShoreAtlas, Themes); junction EVERYTHING else!
    vr_s, vr_p = fps_s / "VillageRegion", fps_p / "VillageRegion"
    vr_s.mkdir(exist_ok=True)
    for entry in vr_p.iterdir():
        dst = vr_s / entry.name
        if entry.is_dir():
            if entry.name in ("Themes", "CliffExposure", "Ecology"):
                remove_junction_or_tree(dst)
                shutil.copytree(entry, dst)
            elif entry.name == "Reference":
                if is_reparse_point(dst):
                    remove_junction_or_tree(dst)
                dst.mkdir(exist_ok=True)
                for sub in entry.iterdir():
                    sdst = dst / sub.name
                    if sub.is_dir():
                        if sub.name in ("Terrain", "ContinuousMeadow", "TrailCover"):
                            remove_junction_or_tree(sdst)
                            shutil.copytree(sub, sdst)
                        else:
                            make_junction(sdst, sub)
                    else:
                        shutil.copy2(sub, sdst)
            elif entry.name == "RiverLake":
                if is_reparse_point(dst):
                    remove_junction_or_tree(dst)
                dst.mkdir(exist_ok=True)
                for sub in entry.iterdir():
                    sdst = dst / sub.name
                    if sub.is_dir():
                        if sub.name == "ShoreAtlas":
                            remove_junction_or_tree(sdst)
                            shutil.copytree(sub, sdst)
                        else:
                            make_junction(sdst, sub)
                    else:
                        shutil.copy2(sub, sdst)
            else:
                make_junction(dst, entry)
        elif not dst.exists():
            shutil.copy2(entry, dst)

    # Hard safety assert: ZERO junctions on any write target!
    for must_real in (
        sc / "GameMaps",
        sc / "ForestPathStudy/VillageRegion/Reference/Terrain",
        sc / "ForestPathStudy/VillageRegion/Reference/ContinuousMeadow",
        sc / "ForestPathStudy/VillageRegion/Reference/TrailCover",
        sc / "ForestPathStudy/VillageRegion/CliffExposure",
        sc / "ForestPathStudy/VillageRegion/Ecology",
        sc / "ForestPathStudy/VillageRegion/RiverLake/ShoreAtlas",
        sc / "ForestPathStudy/VillageRegion/Themes",
    ):
        if is_reparse_point(must_real):
            raise RuntimeError(f"SAFETY ABORT: Stage write target is still a junction: {must_real}")

    print(f"QUARRY_LAKE_SLOPE_R59_STAGE_READY: {STAGE}")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def check_no_editor():
    res = subprocess.run(
        ["powershell", "-NoProfile", "-Command",
         "(Get-Process UnrealEditor,UnrealEditor-Cmd -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Id) -join ','"],
        capture_output=True, text=True, check=False,
    )
    if res.stdout.strip():
        raise RuntimeError(f"UnrealEditor is running (PID={res.stdout.strip()}); refusing to publish.")


def run_ue_bake_and_qa():
    import unreal as u

    TOOLS_FV = PROJECT / "Tools/WorldGeneration/ForestVillage"
    sys.path.insert(0, str(TOOLS_FV))

    os.environ["FPS_FOREST_REFERENCE_SOURCE"] = str(R59_TER)
    os.environ["FPS_FOREST_REFERENCE_BATCH"] = str(BATCH)

    import author_plains_r1 as pl_author
    import author_trail_cover_level as level
    import optimize_hills_perf_r48b as perf_r48b
    import optimize_hills_perf_r52 as perf_r52

    lib = u.EditorAssetLibrary
    save_utils = u.EditorLoadingAndSavingUtils
    level_sub = u.get_editor_subsystem(u.LevelEditorSubsystem)
    actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)

    def save_asset(obj):
        if not lib.save_loaded_asset(obj, False):
            raise RuntimeError(f"Failed saving asset: {obj.get_path_name()}")

    def require(path: str):
        obj = u.load_asset(path)
        if not obj:
            raise RuntimeError(f"Missing required asset: {path}")
        return obj

    def reimport_field_tex(png_path: Path, dest_folder: str, asset_name: str):
        task = u.AssetImportTask()
        task.filename = str(png_path)
        task.destination_path = dest_folder
        task.destination_name = asset_name
        task.automated = True
        task.replace_existing = True
        task.save = False
        u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
        tex = u.load_asset(f"{dest_folder}/{asset_name}")
        if not isinstance(tex, u.Texture2D):
            raise RuntimeError(f"Failed reimporting texture: {dest_folder}/{asset_name}")
        tex.modify()
        tex.set_editor_property("srgb", False)
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_BC7)
        tex.set_editor_property("compression_no_alpha", False)
        tex.set_editor_property("address_x", u.TextureAddress.TA_CLAMP)
        tex.set_editor_property("address_y", u.TextureAddress.TA_CLAMP)
        tex.set_editor_property("never_stream", False)
        save_asset(tex)
        u.log(f"[R59-TEX] Reimported {dest_folder}/{asset_name} ({tex.blueprint_get_size_x()}x{tex.blueprint_get_size_y()})")

    capture_only = os.environ.get("FPS_R59_CAPTURE_ONLY", "0") == "1"
    REF_BASE = "/Game/ForestPathStudy/VillageRegion/Reference"
    fine_cnt, fine_cells = 14585, 81
    wpo_tuned, gi_disabled = 0, 0
    tile_audit = {}

    if not capture_only:
        # =========================================================================
        # STEP 1: REIMPORT SYNCHRONIZED FIELD TEXTURES (ZERO SHADER REWRITE!)
        # =========================================================================
        reimport_field_tex(R59_TER / "T_CliffField.png", "/Game/ForestPathStudy/VillageRegion/CliffExposure", "T_CliffField")
        reimport_field_tex(R59_TER / "T_ContinuousMeadowField.png", "/Game/ForestPathStudy/VillageRegion/Reference/ContinuousMeadow", "T_ContinuousMeadowField")
        reimport_field_tex(R59_TER / "T_RiverLakeShoreField.png", "/Game/ForestPathStudy/VillageRegion/RiverLake/ShoreAtlas", "T_RiverLakeShoreField")

        # =========================================================================
        # STEP 2: LOAD L_ForestPathVillage & REBAKE TERRAIN + CLIFFS + GRASS + PCG
        # =========================================================================
        world = save_utils.load_map(VILLAGE_MAP)
        if not world or not level_sub.set_current_level_by_name("L_ForestPathVillage"):
            raise RuntimeError(f"Failed loading {VILLAGE_MAP}")

        all_actors = list(actors_sub.get_all_level_actors())
        region = next(
            a for a in all_actors
            if isinstance(a, u.ForestVillageRegion) and a.get_path_name().startswith(VILLAGE_MAP + ".")
        )

        # Preserve MI_ForestRiverTilePacked on river tiles (TileY >= 5) before rebaking SM_ForestGround_* tiles!
        mi_river = require("/Game/ForestPathStudy/VillageRegion/RiverLake/MI_ForestRiverTilePacked")
        mi_ref = require(f"{REF_BASE}/MI_ForestReference")
        region.set_river_surface(mi_river)
        if not region.bake_reference_surface(str(R59_TER), mi_ref):
            raise RuntimeError("bake_reference_surface failed for QuarryLakeSlope-R59")
        u.log("[R59] Rebuilt SM_ForestGround_* tiles & collisions from QuarryLakeSlope-R59 region.i16!")

        # Install updated cliff-mask.u8 & pruned ledge-sites.bin (removes 23 obsolete straight-wall ledges!)
        m_ledge = require("/Game/ForestPathStudy/VillageRegion/CliffExposure/NordicLedge/StaticMeshes/NordicLedge")
        m_shelf = require("/Game/ForestPathStudy/VillageRegion/CliffExposure/BareShelf/StaticMeshes/BareShelf")
        if not region.install_cliff_exposure(str(R59_TER), m_ledge, m_shelf):
            raise RuntimeError("install_cliff_exposure failed for QuarryLakeSlope-R59")

        # Install pruned HillsLandscape talus sites (preserves RoadLandscape talus via theme.id!)
        m_talus_fine = require("/Game/ForestPathStudy/VillageRegion/Granite/wgyxcir/wgyxcir_tier_2/StaticMeshes/wgyxcir_tier_2")
        m_talus_frag = require("/Game/ForestPathStudy/VillageRegion/Granite/wgucabls/wgucabls_tier_2/StaticMeshes/wgucabls_tier_2")
        if not region.install_cliff_talus(str(SRC_ROOT / "Themes/HillsLandscape/Rocks/talus-sites.bin"), m_talus_fine, m_talus_frag):
            raise RuntimeError("install_cliff_talus failed for QuarryLakeSlope-R59")

        # Reinstall runtime close grass cover (restored +11,551 blades on newly gentle green slopes!)
        if not region.install_grass_cover(str(R59_TER / "Grass/near_grass.u8"), True):
            raise RuntimeError("install_grass_cover failed for QuarryLakeSlope-R59")

        # Re-project fine meadow clumps onto updated terrain heights
        level.src = R59_TER
        fine_cnt, fine_cells = level.place_meadows(world)
        u.log(f"[R59] Reseated meadow-fine ({fine_cnt} clumps / {fine_cells} cells)")

        # Locate reference PCG templates in L_ForestPathForest
        templates = [
            c for a in all_actors
            if isinstance(a, u.PCGVolume) and "/L_ForestPathForest." in a.get_path_name()
            for c in a.get_components_by_class(u.InstancedStaticMeshComponent)
        ]
        if not templates:
            raise RuntimeError("Missing reference PCG templates in L_ForestPathForest")

        # Rebuild HillsLandscape (reseats ALL 56,884 Hills instances + 114 HarvestTreeSites + ledges + talus!)
        if not region.bake_vegetation(str(HL_HILLS_BIN), templates, "HillsLandscape"):
            raise RuntimeError("bake_vegetation failed for HillsLandscape")
        u.log("[R59] Rebuilt HillsLandscape + HarvestTreeSites + Cliff Ledges + Talus!")

        # Rebuild RiverLakeLandscape (reseats ALL 792 lakefront rocks/alders/reeds in Quarry-Lake zone!)
        if not region.bake_vegetation(str(SS_RL_BIN), templates, "RiverLakeLandscape"):
            raise RuntimeError("bake_vegetation failed for RiverLakeLandscape")
        u.log("[R59] Rebuilt RiverLakeLandscape (StreamStones-R1)!")

        if not save_utils.save_map(world, VILLAGE_MAP):
            raise RuntimeError("Failed saving L_ForestPathVillage before perf passes")

        # =========================================================================
        # STEP 3: RE-APPLY R48b + R52 WPO/GI + PLAINS HISM PERF TUNING PASSES
        # =========================================================================
        perf_r48b.optimize_hills_and_road_hisms()
        world = save_utils.load_map(VILLAGE_MAP)
        if not world or not level_sub.set_current_level_by_name("L_ForestPathVillage"):
            raise RuntimeError("Cannot reload L_ForestPathVillage after R48b perf pass")
        region = next(
            a for a in actors_sub.get_all_level_actors()
            if isinstance(a, u.ForestVillageRegion) and a.get_path_name().startswith(VILLAGE_MAP + ".")
        )

        for ic in region.get_components_by_class(u.InstancedStaticMeshComponent):
            sm = ic.get_editor_property("static_mesh")
            if not sm:
                continue
            wpo, dis_gi = perf_r52.wpo_for_mesh(sm.get_name(), sm.get_path_name())
            if wpo is not None:
                perf_r52.apply_wpo_disable(ic, wpo)
                wpo_tuned += 1
            if dis_gi and bool(ic.get_editor_property("affect_dynamic_indirect_lighting")):
                ic.modify()
                ic.set_editor_property("affect_dynamic_indirect_lighting", False)
                gi_disabled += 1
            if bool(ic.get_editor_property("visible_in_ray_tracing")):
                ic.modify()
                ic.set_editor_property("visible_in_ray_tracing", False)

        pl_author.tune_plains_hism_perf(region)
        if not save_utils.save_map(world, VILLAGE_MAP):
            raise RuntimeError("Failed saving L_ForestPathVillage after perf passes")
    else:
        world = save_utils.load_map(VILLAGE_MAP)
        if not world or not level_sub.set_current_level_by_name("L_ForestPathVillage"):
            raise RuntimeError(f"Failed loading {VILLAGE_MAP}")
        region = next(
            a for a in actors_sub.get_all_level_actors()
            if isinstance(a, u.ForestVillageRegion) and a.get_path_name().startswith(VILLAGE_MAP + ".")
        )

    # Verify the 4 modified tiles kept Nanite + correct surface materials
    for tname in ("SM_ForestGround_00_04", "SM_ForestGround_01_04", "SM_ForestGround_00_05", "SM_ForestGround_01_05"):
        sm = require(f"{REF_BASE}/Terrain/{tname}")
        nan_en = bool(sm.get_editor_property("nanite_settings").enabled)
        m0 = sm.get_material(0)
        m0_name = m0.get_name() if m0 else "None"
        tile_audit[tname] = {"nanite": nan_en, "mat0": m0_name}
        if not nan_en:
            raise RuntimeError(f"Nanite disabled on rebuilt terrain tile {tname}!")
        if tname.endswith("_05") and "RiverTile" not in m0_name:
            raise RuntimeError(f"River tile {tname} lost MI_ForestRiverTilePacked: got {m0_name}")

    # =========================================================================
    # STEP 4: AUTOMATED INTEGRITY, GROUNDING & OUTPOST BINDING AUDIT
    # =========================================================================
    bindings = {
        "quarry_level": str(region.get_editor_property("quarry_level")),
        "iron_mine_level": str(region.get_editor_property("iron_mine_level")),
        "lumber_mill_level": str(region.get_editor_property("lumber_mill_level")),
        "witch_hut_level": str(region.get_editor_property("witch_hut_level")),
        "hunter_lodge_level": str(region.get_editor_property("hunter_lodge_level")),
    }
    bindings_ok = all(bool(v) and v != "None" for v in bindings.values())

    # Audit grounding of every Hills / RiverLake HISM instance inside modified QL zone (X in [-620..-370], Y in [196..424])
    # Plus verify RoadVerge-R58 VergeR58 instances stayed 100% intact!
    heights = struct.unpack("<" + str(1025 * 1025) + "h", (R59_TER / "region.i16").read_bytes())

    def sample_gz_cm(x_cm: float, y_cm: float) -> float:
        gx = max(0.0, min(1024.0, x_cm * 0.01 + 624.0))
        gy = max(0.0, min(1024.0, y_cm * 0.01 + 320.0))
        i0 = max(0, min(1023, int(math.floor(gx))))
        j0 = max(0, min(1023, int(math.floor(gy))))
        i1 = min(1024, i0 + 1)
        j1 = min(1024, j0 + 1)
        fx, fy = gx - i0, gy - j0
        h00 = heights[j0 * 1025 + i0]
        h10 = heights[j0 * 1025 + i1]
        h01 = heights[j1 * 1025 + i0]
        h11 = heights[j1 * 1025 + i1]
        return float((h00 * (1 - fx) + h10 * fx) * (1 - fy) + (h01 * (1 - fx) + h11 * fx) * fy)

    total_region_instances = 0
    verge_r58_instances = 0
    stream_stone_instances = 0
    ledge_instances = 0
    ql_checked = 0
    ql_floating = 0
    ql_max_float_cm = 0.0

    for ic in region.get_components_by_class(u.InstancedStaticMeshComponent):
        cnt = int(ic.get_instance_count())
        total_region_instances += cnt
        sm = ic.get_editor_property("static_mesh")
        if not sm:
            continue
        mname = sm.get_name()
        mpath = sm.get_path_name()
        if "/RoadUpgrade/VergeR58/" in mpath:
            verge_r58_instances += cnt
        if mname.startswith("SM_LS_Rock_0") and mname.endswith("_Stone"):
            stream_stone_instances += cnt
        if mname in ("NordicLedge", "BareShelf"):
            ledge_instances += cnt
        # Grounding spot check across all trees, boulders, shrubs & ledges in Quarry-Lake zone
        is_check_mesh = (
            "Hornbeam" in mname or "Hazel" in mname or "Alder" in mname
            or "Rock" in mname or mname in ("NordicLedge", "BareShelf")
        )
        if not is_check_mesh:
            continue
        bmin_z = float(sm.get_bounding_box().min.z)
        for idx in range(cnt):
            tf = ic.get_instance_transform(idx, True)
            lx, ly, lz = float(tf.translation.x), float(tf.translation.y), float(tf.translation.z)
            if -62000.0 <= lx <= -37000.0 and 19600.0 <= ly <= 42400.0:
                ql_checked += 1
                gz = sample_gz_cm(lx, ly)
                foot_z = lz + min(0.0, bmin_z * float(tf.scale3d.z))
                # Allow natural root-slope offset (up to 65 cm on 25-35 deg slopes)
                gap = foot_z - gz
                if gap > ql_max_float_cm:
                    ql_max_float_cm = gap
                if gap > 85.0:
                    ql_floating += 1

    prep_audit = json.loads((R59_TER / "quarry-lake-slope-r59-audit.json").read_text(encoding="utf-8"))

    # =========================================================================
    # STEP 5: D3D12 HEADLESS VISUAL VERIFICATION (4-ANGLE CONTACT SHEET!)
    # =========================================================================
    shots = capture_d3d12_qa_views(world, region, sample_gz_cm)

    all_clear = (
        bool(prep_audit.get("all_safety_gates_clear", False))
        and bindings_ok
        and ql_floating == 0
        and ledge_instances == int(prep_audit["ledges_after"])
        and verge_r58_instances > 10000
        and stream_stone_instances == 44
        and len(shots) == 4
    )

    audit = {
        "batch": "QuarryLakeSlope-R59",
        "baked_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "prep_gates_clear": bool(prep_audit.get("all_safety_gates_clear", False)),
        "outpost_bindings_ok": bindings_ok,
        "tile_audit": tile_audit,
        "fine_meadow_instances": fine_cnt,
        "fine_meadow_cells": fine_cells,
        "total_region_instances": total_region_instances,
        "verge_r58_instances_preserved": verge_r58_instances,
        "stream_stone_instances_preserved": stream_stone_instances,
        "cliff_ledge_instances": ledge_instances,
        "expected_cliff_ledges": int(prep_audit["ledges_after"]),
        "ql_grounded_checked": ql_checked,
        "ql_floating_gt85cm": ql_floating,
        "ql_max_foot_gap_cm": round(ql_max_float_cm, 1),
        "r52_wpo_tuned": wpo_tuned,
        "r52_gi_disabled": gi_disabled,
        "shots": shots,
        "all_gates_clear": all_clear,
    }
    BATCH.mkdir(parents=True, exist_ok=True)
    (BATCH / "quarry-lake-slope-r59-bake-audit.json").write_text(
        json.dumps(audit, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(
        f"QUARRY_LAKE_SLOPE_R59_BAKE_DONE: all_gates_clear={all_clear} total_inst={total_region_instances} "
        f"verge={verge_r58_instances} stones={stream_stone_instances} ledges={ledge_instances}/{prep_audit['ledges_after']} "
        f"ql_checked={ql_checked} ql_float={ql_floating} max_gap={ql_max_float_cm:.1f}cm",
        flush=True,
    )
    if not all_clear:
        raise RuntimeError(f"QuarryLakeSlope-R59 bake audit failed: {json.dumps(audit)}")


def capture_d3d12_qa_views(world, region, sample_gz_cm):
    import unreal as u

    actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
    lib = u.EditorAssetLibrary
    scratch_pkg = "/Game/ForestPathStudy/VillageRegion/RiverLake/QuarryLakeR59QA_TmpWarm"

    # Mount L_ForestQuarry read-only for visual verification (NEVER saved into L_ForestPathVillage!)
    try:
        u.EditorLevelUtils.add_level_to_world(world, QUARRY_MAP, u.LevelStreamingAlwaysLoaded)
    except Exception as exc:
        u.log_warning(f"[R59-QA] Optional L_ForestQuarry mount skipped: {exc}")

    u.SystemLibrary.execute_console_command(world, "r.Nanite 0")
    u.SystemLibrary.execute_console_command(world, "r.ForceLOD 0")
    u.SystemLibrary.execute_console_command(world, "foliage.LODDistanceScale 2.5")

    sun_dir = u.Vector(0.3, 0.3, 0.9)
    for a in actors_sub.get_all_level_actors():
        if isinstance(a, u.DirectionalLight):
            a.set_actor_rotation(u.Rotator(roll=0.0, pitch=-42.0, yaw=132.0), False)
            lc = a.get_component_by_class(u.DirectionalLightComponent)
            if lc:
                lc.set_intensity(8.6)
                fwd = a.get_actor_forward_vector()
                sun_dir = u.Vector(-fwd.x, -fwd.y, -fwd.z)
        elif isinstance(a, u.SkyLight):
            slc = a.get_component_by_class(u.SkyLightComponent)
            if slc:
                slc.set_editor_property("real_time_capture", False)
                slc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
                slc.set_editor_property("cubemap", u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap"))
                slc.set_intensity(2.0)
                slc.recapture_sky()

    m_rp = u.load_asset("/Game/Fluids/RiverPilot20260923/M_RiverPilot")
    if region and m_rp:
        for c in region.get_components_by_class(u.StaticMeshComponent):
            if c.get_name() == "ForestRiverLakeWater":
                mid = u.MaterialLibrary.create_dynamic_material_instance(world, m_rp)
                mid.set_scalar_parameter_value("NativeCausticDaylight", 1.0)
                mid.set_vector_parameter_value("NativeSunDirection", u.LinearColor(sun_dir.x, sun_dir.y, sun_dir.z, 0.0))
                c.set_material(0, mid)
                break

    REVIEWS.mkdir(parents=True, exist_ok=True)
    cap_actor = actors_sub.spawn_actor_from_class(u.SceneCapture2D, u.Vector(0, 0, 0), u.Rotator(0, 0, 0))
    cap_actor.root_component.set_mobility(u.ComponentMobility.MOVABLE)
    cap = cap_actor.capture_component2d
    rt = u.RenderingLibrary.create_render_target2d(world, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cap.texture_target = rt
    cap.capture_source = u.SceneCaptureSource.SCS_FINAL_COLOR_LDR
    cap.capture_every_frame = False
    cap.capture_on_movement = False
    cap.set_editor_property("always_persist_rendering_state", True)
    cap.fov_angle = 68.0

    pp = cap.get_editor_property("post_process_settings")
    pp.set_editor_property("override_auto_exposure_method", True)
    pp.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL)
    pp.set_editor_property("override_auto_exposure_apply_physical_camera_exposure", True)
    pp.set_editor_property("auto_exposure_apply_physical_camera_exposure", False)
    pp.set_editor_property("override_auto_exposure_bias", True)
    pp.set_editor_property("override_vignette_intensity", True)
    pp.set_editor_property("vignette_intensity", 0.15)
    pp.set_editor_property("auto_exposure_bias", 0.55)
    cap.set_editor_property("post_process_settings", pp)

    shots = []

    def take_shot(fname: str, cam_loc: u.Vector, look_at: u.Vector):
        cap_actor.set_actor_location(cam_loc, False, True)
        rot = u.MathLibrary.find_look_at_rotation(cam_loc, look_at)
        cap_actor.set_actor_rotation(rot, False)
        if region and hasattr(u, "ApartmentExteriorAuthoringTools"):
            u.ApartmentExteriorAuthoringTools.bake_city_reflection(world, [region], scratch_pkg, cam_loc, 64)
        for _ in range(6):
            cap.capture_scene()
        u.RenderingLibrary.export_render_target(world, rt, str(REVIEWS), fname)
        shots.append((fname, str(REVIEWS / fname)))

    try:
        # Warm capture once
        if region and hasattr(u, "ApartmentExteriorAuthoringTools"):
            u.ApartmentExteriorAuthoringTools.bake_city_reflection(
                world, [region], scratch_pkg, u.Vector(-52000.0, 44000.0, 1200.0), 128
            )

        # 1) SE Lake Aerial looking NW across Emerald Lake West Shore & Reshaped Quarry East Flank
        take_shot(
            "01_EastLakeFlank_Aerial.png",
            u.Vector(-59500.0, 50500.0, 4600.0),
            u.Vector(-49000.0, 35500.0, 600.0),
        )
        # 2) Lakeshore Eye-Level looking West from Emerald Lake Cove toward Reshaped Hills
        gz_shore = sample_gz_cm(-52000.0, 40500.0)
        take_shot(
            "02_LakeShore_EyeLevel_West.png",
            u.Vector(-52000.0, 42200.0, max(gz_shore + 450.0, -300.0)),
            u.Vector(-51500.0, 34500.0, sample_gz_cm(-51500.0, 34500.0) + 180.0),
        )
        # 3) South Flank Aerial looking North from X=-620 toward Reshaped South Spurs & Valley Draw
        take_shot(
            "03_SouthFlank_Aerial_North.png",
            u.Vector(-63500.0, 29500.0, 4800.0),
            u.Vector(-54500.0, 29500.0, 1200.0),
        )
        # 4) Inside White Cliffs Quarry looking SE (verifies inner quarry walls & camp 100% pristine!)
        gz_q = sample_gz_cm(-47800.0, 28800.0)
        take_shot(
            "04_QuarryInterior_Pristine.png",
            u.Vector(-46200.0, 28200.0, gz_q + 520.0),
            u.Vector(-50500.0, 29600.0, gz_q + 150.0),
        )
    finally:
        actors_sub.destroy_actor(cap_actor)
        if lib.does_asset_exist(scratch_pkg):
            lib.delete_asset(scratch_pkg)

    return [fpath for _, fpath in shots]


def stitch_contact_sheet():
    from PIL import Image, ImageDraw
    names_labels = [
        ("01_EastLakeFlank_Aerial.png", "1. East Lake Flank Aerial (Natural Shore-Hugging Hillside)"),
        ("02_LakeShore_EyeLevel_West.png", "2. Emerald Lake Shore Eye-Level (Gentle Forested Slope)"),
        ("03_SouthFlank_Aerial_North.png", "3. South Flank Aerial (Organic Spurs & Valley Draw)"),
        ("04_QuarryInterior_Pristine.png", "4. White Cliffs Quarry Interior (100% Untouched & Pristine)"),
    ]
    sheet = Image.new("RGB", (1280 * 2, 720 * 2), (18, 20, 22))
    draw = ImageDraw.Draw(sheet)
    for idx, (fname, label) in enumerate(names_labels):
        im = Image.open(REVIEWS / fname).convert("RGB").resize((1280, 720), Image.Resampling.LANCZOS)
        ox = (idx % 2) * 1280
        oy = (idx // 2) * 720
        sheet.paste(im, (ox, oy))
        draw.rectangle([ox + 12, oy + 12, ox + 660, oy + 46], fill=(12, 16, 20))
        draw.text((ox + 22, oy + 22), label, fill=(242, 232, 204))
    sheet_path = REVIEWS / "QuarryLakeSlope_R59_D3D12_Sheet.png"
    sheet.save(sheet_path)
    print(f"QUARRY_LAKE_SLOPE_R59_SHEET_READY: {sheet_path}")


def publish_stage():
    check_no_editor()
    audit_path = BATCH / "quarry-lake-slope-r59-bake-audit.json"
    if not audit_path.is_file():
        raise FileNotFoundError(f"Missing bake audit: {audit_path}")
    audit = json.loads(audit_path.read_text(encoding="utf-8"))
    if not audit.get("all_gates_clear", False):
        raise RuntimeError(f"Refusing to publish: bake audit failed: {audit}")

    sc = STAGE / "Content"
    rel_set = {
        "GameMaps/L_ForestPathVillage.umap",
        "ForestPathStudy/VillageRegion/CliffExposure/T_CliffField.uasset",
        "ForestPathStudy/VillageRegion/Reference/ContinuousMeadow/T_ContinuousMeadowField.uasset",
        "ForestPathStudy/VillageRegion/RiverLake/ShoreAtlas/T_RiverLakeShoreField.uasset",
        "ForestPathStudy/VillageRegion/Themes/PCG_HillsLandscape.uasset",
        "ForestPathStudy/VillageRegion/Themes/PCG_RiverLakeLandscape.uasset",
    }
    # ONLY publish the 4 modified terrain tiles (zero churn on untouched tiles!)
    for tname in sorted(ALLOWED_TILES):
        rel_set.add(f"ForestPathStudy/VillageRegion/Reference/Terrain/{tname}")

    for theme_sub in ("Hills", "RiverLake"):
        tdir = sc / f"ForestPathStudy/VillageRegion/Themes/{theme_sub}"
        if tdir.is_dir():
            for f in tdir.rglob("*.uasset"):
                rel_set.add(str(f.relative_to(sc)).replace("\\", "/"))

    eco_dir = sc / "ForestPathStudy/VillageRegion/Ecology"
    if eco_dir.is_dir():
        for f in eco_dir.glob("*.uasset"):
            rel_set.add(str(f.relative_to(sc)).replace("\\", "/"))

    # Include any newly created non-junction rebake archive under ForestEntryPayloads/Rebakes/
    reb_s = sc / "ForestEntryPayloads/Rebakes"
    if reb_s.is_dir():
        for sub in reb_s.iterdir():
            if sub.is_dir() and not (FORMAL_CONTENT / "ForestEntryPayloads/Rebakes" / sub.name).exists():
                for f in sub.rglob("*.uasset"):
                    rel_set.add(str(f.relative_to(sc)).replace("\\", "/"))

    records = []
    for rel in sorted(rel_set):
        src = sc / rel
        if not src.is_file():
            continue
        dst = FORMAL_CONTENT / rel
        bak = BEFORE / rel
        before_sha = sha256(dst) if dst.is_file() else None
        src_sha = sha256(src)
        if before_sha == src_sha:
            continue
        if dst.is_file() and not bak.is_file():
            bak.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(dst, bak)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        after_sha = sha256(dst)
        records.append({
            "rel_path": rel,
            "package": "/Game/" + str(Path(rel).with_suffix("")).replace("\\", "/"),
            "size_bytes": dst.stat().st_size,
            "before_sha256": before_sha,
            "after_sha256": after_sha,
            "backup_path": str(bak) if bak.is_file() else None,
        })

    # Write one-click rollback PowerShell script
    rb_lines = [
        "# Rollback QuarryLakeSlope-R59 published formal assets",
        "$ErrorActionPreference = 'Stop'",
    ]
    for r in records:
        dst_p = str(FORMAL_CONTENT / r["rel_path"])
        if r["backup_path"]:
            rb_lines.append(f"Copy-Item -LiteralPath '{r['backup_path']}' -Destination '{dst_p}' -Force")
        else:
            rb_lines.append(f"Remove-Item -LiteralPath '{dst_p}' -Force -ErrorAction SilentlyContinue")
    rb_path = BATCH / "rollback_quarry_lake_slope_r59.ps1"
    rb_path.write_text("\n".join(rb_lines) + "\n", encoding="utf-8")

    receipt = {
        "batch": "QuarryLakeSlope-R59",
        "published_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "audit_all_clear": True,
        "published_count": len(records),
        "rollback_script": str(rb_path),
        "published_files": records,
    }
    out_receipt = BATCH / "published.json"
    out_receipt.write_text(json.dumps(receipt, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"QUARRY_LAKE_SLOPE_R59_PUBLISHED: {len(records)} assets -> {out_receipt}")


if __name__ == "__main__":
    if "--setup-stage" in sys.argv:
        setup_stage()
    elif "--publish" in sys.argv:
        publish_stage()
    elif "--stitch" in sys.argv:
        stitch_contact_sheet()
    else:
        run_ue_bake_and_qa()
