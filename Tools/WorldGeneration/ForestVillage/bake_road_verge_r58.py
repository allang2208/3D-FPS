"""Isolated Stage builder, UE 5.8 headless Phase-2 (Plan A + Plan B + Hills Calibration + RoadLandscape PCG) baker,
offline auditor, and SHA-256 atomic publisher for RoadVerge-R58 (V5).

Usage:
  py -3.11 bake_road_verge_r58.py --setup-stage
  UnrealEditor-Cmd.exe <Stage>/FPSGAME.uproject -nullrhi -unattended -nop4 -nosplash ... \
      -run=pythonscript -script=.../import_road_verge_r58.py  (with FPS_VERGE_R58_MATS_ONLY=1)
  UnrealEditor-Cmd.exe <Stage>/FPSGAME.uproject -nullrhi -unattended -nop4 -nosplash ... \
      -run=pythonscript -script=.../bake_road_verge_r58.py
  py -3.11 bake_road_verge_r58.py --publish
"""
from __future__ import annotations

import datetime
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

PROJECT = Path("D:/FPS3D/FPSGAME")
FORMAL_CONTENT = PROJECT / "Content"  # Junction -> F:/FPSGAMEData/Content
BATCH = Path("F:/FPSGAMEData/ArtProduction/HillsForestPath/RoadVerge-R58")
STAGE = BATCH / "Stage"
BEFORE = BATCH / "Before"
BEFORE_P2 = BATCH / "Before_Phase2_AB"
SRC_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/RoadVerge-R58")
R58_TER_DIR = SRC_ROOT / "Terrain"
HL_TERRAIN_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/HunterLodge-R1/TerrainBuild")
D_ROAD_THEME = PROJECT / "SourceAssets/HillsForestPathThemes/RoadLandscape"
VILLAGE_MAP = "/Game/GameMaps/L_ForestPathVillage"
FOREST_MAP = "/Game/ForestPathStudy/VillageRegion/Reference/TrailLandscape/L_ForestPathForest"
VERGE_REL = "ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58"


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
        # Safe junction unlink without touching target!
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

    # VillageRegion: isolate ALL Phase-2 writable subtrees (Themes, RoadUpgrade/VergeR58, Reference, RiverLake, Plains)
    vr_s, vr_p = fps_s / "VillageRegion", fps_p / "VillageRegion"
    vr_s.mkdir(exist_ok=True)
    for entry in vr_p.iterdir():
        dst = vr_s / entry.name
        if entry.is_dir():
            if entry.name == "Themes":
                remove_junction_or_tree(dst)
                shutil.copytree(entry, dst)
            elif entry.name == "RoadUpgrade":
                if is_reparse_point(dst):
                    remove_junction_or_tree(dst)
                dst.mkdir(exist_ok=True)
                for sub in entry.iterdir():
                    sdst = dst / sub.name
                    if sub.name == "VergeR58":
                        remove_junction_or_tree(sdst)
                        shutil.copytree(sub, sdst)
                    elif sub.is_dir():
                        make_junction(sdst, sub)
                    elif not sdst.exists():
                        shutil.copy2(sub, sdst)
                (dst / "VergeR58").mkdir(exist_ok=True)
            elif entry.name == "Reference":
                # Writable copy for MF_TrailDirt, M_ForestReferenceMesh, TrailCover, TrailLandscape, Terrain; junction others
                if is_reparse_point(dst):
                    remove_junction_or_tree(dst)
                dst.mkdir(exist_ok=True)
                for sub in entry.iterdir():
                    sdst = dst / sub.name
                    if sub.is_dir():
                        if sub.name in ("TrailCover", "TrailLandscape", "Terrain"):
                            remove_junction_or_tree(sdst)
                            shutil.copytree(sub, sdst)
                        else:
                            make_junction(sdst, sub)
                    else:
                        shutil.copy2(sub, sdst)
            elif entry.name in ("RiverLake", "Plains"):
                # Writable copy for top-level master materials (M_ForestRiverTile, M_PlainsMeadowTile); junction subdirs
                if is_reparse_point(dst):
                    remove_junction_or_tree(dst)
                dst.mkdir(exist_ok=True)
                for sub in entry.iterdir():
                    sdst = dst / sub.name
                    if sub.is_dir():
                        make_junction(sdst, sub)
                    else:
                        shutil.copy2(sub, sdst)
            else:
                make_junction(dst, entry)
        elif not dst.exists():
            shutil.copy2(entry, dst)

    # Sanity-assert ZERO junctions on any Phase-2 write target!
    for must_real in (
        sc / "ForestPathStudy/VillageRegion/Reference",
        sc / "ForestPathStudy/VillageRegion/Reference/Terrain",
        sc / "ForestPathStudy/VillageRegion/Reference/TrailCover",
        sc / "ForestPathStudy/VillageRegion/Reference/TrailLandscape",
        sc / "ForestPathStudy/VillageRegion/RiverLake",
        sc / "ForestPathStudy/VillageRegion/Plains",
        sc / "ForestPathStudy/VillageRegion/Themes",
        sc / VERGE_REL,
    ):
        if is_reparse_point(must_real):
            raise RuntimeError(f"SAFETY ABORT: Stage write target is still a junction: {must_real}")

    print(f"ROAD_VERGE_R58_STAGE_PHASE2_READY: {STAGE}")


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
        raise RuntimeError(f"UnrealEditor is running (PID={res.stdout.strip()}); refusing to publish while editor holds package locks.")


def run_ue_bake():
    import unreal as u

    TOOLS_FV = PROJECT / "Tools/WorldGeneration/ForestVillage"
    sys.path.insert(0, str(TOOLS_FV))

    os.environ["FPS_FOREST_REFERENCE_SOURCE"] = str(R58_TER_DIR)
    os.environ["FPS_FOREST_THEMES_SOURCE"] = str(SRC_ROOT / "Themes")
    os.environ["FPS_ROAD_R48_SOURCE"] = str(SRC_ROOT)
    os.environ["FPS_FOREST_REFERENCE_BATCH"] = str(BATCH)

    import author_forest_road_mix as road_mix
    import author_plains_r1 as pl_author
    import author_road_upgrade_r48 as r48_author
    import author_roadside_leaves as leaves_mod
    import author_trail_cover_level as level
    import author_trail_cover_materials as art
    import optimize_hills_perf_r48b as perf_r48b

    lib = u.EditorAssetLibrary
    ed = u.MaterialEditingLibrary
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

    # =========================================================================
    # STEP 1 (PLAN B): APPLY ADDITIVE ROADBED RELIEF TO L_ForestPathForest LANDSCAPE
    # =========================================================================
    u.log("[R58-P2] Step 1: Updating L_ForestPathForest native Landscape edit layer (Plan B road relief)...")
    f_world = save_utils.load_map(FOREST_MAP)
    if not f_world:
        raise RuntimeError(f"Could not load {FOREST_MAP}")
    landscape = next(
        a for a in actors_sub.get_all_level_actors()
        if isinstance(a, u.Landscape) and a.get_path_name().startswith(FOREST_MAP + ".")
    )
    delta_file = str(R58_TER_DIR / "cliff-plus-road-r58-delta.i16")
    if not u.ForestVillageRegion.write_cliff_landscape_layer(landscape, delta_file):
        raise RuntimeError("WriteCliffLandscapeLayer failed on L_ForestPathForest")
    if not u.ForestVillageRegion.export_forest_surface(landscape, str(R58_TER_DIR / "reference.f32")):
        raise RuntimeError("ExportForestSurface failed after Plan B Landscape relief")
    # Verify real GPU Landscape merge applied our Plan B roadbed delta inside [-252..+252] m!
    import struct
    z_reg = struct.unpack("<" + str(1025 * 1025) + "h", (R58_TER_DIR / "region.i16").read_bytes())
    ref_z = struct.unpack("<" + str(505 * 505) + "f", (R58_TER_DIR / "reference.f32").read_bytes()[:505 * 505 * 4])
    rd_ls = struct.unpack("<" + str(505 * 505) + "h", (R58_TER_DIR / "road-relief-r58-landscape-delta.i16").read_bytes())
    max_sync_err = 0.0
    max_border_err = 0.0
    ix0_ls, iy0_ls = -252 - (-624), -252 - (-320)
    for j in range(505):
        row_r = (iy0_ls + j) * 1025 + ix0_ls
        row_l = j * 505
        for i in range(505):
            e = abs(float(z_reg[row_r + i]) - float(ref_z[row_l + i]))
            if e > max_sync_err:
                max_sync_err = e
            if i == 0 or i == 504 or j == 0 or j == 504:
                if e > max_border_err:
                    max_border_err = e
    u.log(f"[R58-P2-LS-SYNC] region.i16 vs merged Landscape reference.f32: max_err={max_sync_err:.2f}cm border_max={max_border_err:.2f}cm")
    if max_sync_err > 2.0 or max_border_err > 1.0:
        raise RuntimeError(
            f"Landscape edit layer merge mismatch! max_sync_err={max_sync_err:.2f}cm border_max={max_border_err:.2f}cm "
            "(Make sure UnrealEditor-Cmd runs with -AllowCommandletRendering -d3d12 -sm6 so GPU merges edit layers!)"
        )
    if not save_utils.save_map(f_world, FOREST_MAP):
        raise RuntimeError(f"Failed saving {FOREST_MAP}")
    u.log("[R58-P2] Saved L_ForestPathForest & verified GPU-merged reference.f32!")

    # =========================================================================
    # STEP 2 (PLAN A): INSTALL 4-STEP POM ROAD SHADER & RECOMPILE ALL 4 TERRAIN MASTERS
    # =========================================================================
    u.log("[R58-P2] Step 2: Updating MF_TrailDirt (Plan A 4-step POM) & recompiling 4 terrain masters...")
    REF_BASE = "/Game/ForestPathStudy/VillageRegion/Reference"
    fn_road = require(f"{REF_BASE}/MF_TrailDirt")
    custom_road = next(
        n for n in ed.get_material_function_expressions(fn_road)
        if str(n.get_editor_property("desc")) == "R21 independent soil and moss"
    )
    orig_soil = (TOOLS_FV / "trail_soil.ush").read_text(encoding="utf-8-sig")
    blend_soil = """RoadNormal=normalize(lerp(RoadNormal,compactNormal,roadMix));
RoadRoughness=lerp(RoadRoughness,compactData.g,roadMix);
RoadAO=lerp(RoadAO,compactData.r,roadMix);
RoadHeight=lerp(RoadHeight,compactData.b,roadMix);
return lerp(color,compactColor,roadMix);"""
    road_guard = """[branch] if(RoadWeight<=0.0005)
{
    RoadNormal=float3(0.,0.,1.);RoadRoughness=.85;RoadAO=1.;RoadHeight=.5;
    return float3(0.,0.,0.);
}
"""
    road_code = (
        road_guard
        + (TOOLS_FV / "gate_road_surface.ush").read_text(encoding="utf-8-sig")
        + "\n"
        + orig_soil.replace("return color;", blend_soil)
    )
    road_code = road_mix.bind(fn_road, custom_road, road_code)
    custom_road.modify()
    custom_road.set_editor_property("code", road_code)
    ed.update_material_function(fn_road)
    save_asset(fn_road)

    sm6_compile_fails = 0
    compiled_terrain = {}
    # Reconfigure leaves + recompile M_ForestReferenceMesh & M_ForestVillageLandscape
    for mpath in (f"{REF_BASE}/M_ForestReferenceMesh", f"{REF_BASE}/TrailCover/M_ForestVillageLandscape"):
        m_ref = require(mpath)
        nodes_r = ed.get_material_expressions(m_ref)
        shade_r = next(n for n in nodes_r if str(n.get_editor_property("desc")) == "R26 continuous ground cover")
        root_r = next(
            n for n in nodes_r
            if isinstance(n, u.MaterialExpressionMakeMaterialAttributes) and art.inputs(m_ref, n).get("BaseColor") == shade_r
        )
        leaves_mod.configure(m_ref, shade_r, root_r)
        m_ref.set_editor_property("enable_tessellation", False)
        m_ref.set_editor_property("used_with_nanite", True)
        errs_r = ed.recompile_material(m_ref)
        if errs_r:
            sm6_compile_fails += 1
            raise RuntimeError(f"{mpath} SM6 compile failed: {errs_r}")
        save_asset(m_ref)
        st = ed.get_statistics(m_ref)
        compiled_terrain[mpath] = {
            "ps_instructions": int(st.get_editor_property("num_pixel_shader_instructions")),
            "samplers": int(st.get_editor_property("num_samplers")),
        }

    # Recompile downstream consumers M_ForestRiverTile & M_PlainsMeadowTile so they pick up updated MF_TrailDirt!
    for mpath in (
        "/Game/ForestPathStudy/VillageRegion/RiverLake/M_ForestRiverTile",
        "/Game/ForestPathStudy/VillageRegion/Plains/M_PlainsMeadowTile",
    ):
        m_ext = require(mpath)
        m_ext.set_editor_property("enable_tessellation", False)
        m_ext.set_editor_property("used_with_nanite", True)
        errs_e = ed.recompile_material(m_ext)
        if errs_e:
            sm6_compile_fails += 1
            raise RuntimeError(f"{mpath} SM6 compile failed: {errs_e}")
        save_asset(m_ext)
        st = ed.get_statistics(m_ext)
        compiled_terrain[mpath] = {
            "ps_instructions": int(st.get_editor_property("num_pixel_shader_instructions")),
            "samplers": int(st.get_editor_property("num_samplers")),
        }
    u.log(f"[R58-P2] Recompiled all 4 terrain masters cleanly: {json.dumps(compiled_terrain)}")

    # =========================================================================
    # STEP 3 (PLAN B + PCG): REBAKE SM_ForestGround_* TILES, FINE GRASS & ROADLANDSCAPE PCG
    # =========================================================================
    r48_author.R48_SRC = SRC_ROOT  # Points refit_road_pcg_and_spawners -> RoadVerge-R58/Terrain/region.i16!
    road_theme_dir = SRC_ROOT / "Themes/RoadLandscape"
    road_bin = road_theme_dir / "planting.bin"
    rules_path = road_theme_dir / "road-slot-rules.json"
    if not road_bin.is_file() or not rules_path.is_file():
        raise FileNotFoundError(f"Missing prepared RoadLandscape files in {road_theme_dir}")

    world = save_utils.load_map(VILLAGE_MAP)
    if not world or not level_sub.set_current_level_by_name("L_ForestPathVillage"):
        raise RuntimeError(f"Failed loading {VILLAGE_MAP}")

    all_actors = list(actors_sub.get_all_level_actors())
    region = next(
        a for a in all_actors
        if isinstance(a, u.ForestVillageRegion) and a.get_path_name().startswith(VILLAGE_MAP + ".")
    )

    # Preserve MI_ForestRiverTilePacked on river tiles (TileY >= 5) before rebuilding SM_ForestGround_* tiles!
    mi_river = require("/Game/ForestPathStudy/VillageRegion/RiverLake/MI_ForestRiverTilePacked")
    region.set_river_surface(mi_river)
    if not region.bake_reference_surface(str(R58_TER_DIR), require(f"{REF_BASE}/MI_ForestReference")):
        raise RuntimeError("bake_reference_surface failed for RoadVerge-R58 Plan B")
    u.log("[R58-P2] Rebuilt SM_ForestGround_* tiles & collisions from Plan B region.i16 + synced reference.f32!")

    # Re-project fine meadow clumps onto updated roadbed heights
    level.src = R58_TER_DIR
    fine_cnt, fine_cells = level.place_meadows(world)
    u.log(f"[R58-P2] Reseated meadow-fine ({fine_cnt} clumps / {fine_cells} cells)")

    templates = [
        c for a in all_actors
        if isinstance(a, u.PCGVolume) and "/L_ForestPathForest." in a.get_path_name()
        for c in a.get_components_by_class(u.InstancedStaticMeshComponent)
    ]
    if not templates:
        raise RuntimeError("Missing reference PCG templates in L_ForestPathForest")

    # Bake ONLY RoadLandscape theme (preserves HillsLandscape, RiverLakeLandscape, PlainsLandscape 100%!)
    if not region.bake_vegetation(str(road_bin), templates, "RoadLandscape"):
        raise RuntimeError("bake_vegetation failed for RoadLandscape")

    # Refit RoadLandscape spawners & live HISMs against NEW Plan B region.i16!
    refit_rep = r48_author.refit_road_pcg_and_spawners(region, rules_path)
    u.log(f"[R58-REFIT] {json.dumps(refit_rep)}")

    # Enforce strict R58 performance & WPO caps on VergeR58 spawners & live HISMs
    road_dir = "/Game/ForestPathStudy/VillageRegion/Themes/Road"
    verge_spawners_tuned = 0
    for gpath in sorted(lib.list_assets(road_dir, recursive=False, include_folder=False)):
        if not gpath.split("/")[-1].startswith("PCG_"):
            continue
        graph = u.load_asset(gpath)
        if not isinstance(graph, u.PCGGraph):
            continue
        dirty = False
        for node in graph.get_editor_property("nodes"):
            settings = node.get_settings()
            if not isinstance(settings, u.PCGStaticMeshSpawnerSettings):
                continue
            sel = settings.get_editor_property("mesh_selector_parameters")
            if not isinstance(sel, u.PCGMeshSelectorWeighted):
                continue
            entries = list(sel.get_editor_property("mesh_entries"))
            if not entries:
                continue
            desc = entries[0].get_editor_property("descriptor")
            sm = desc.get_editor_property("static_mesh")
            if not sm or "/RoadUpgrade/VergeR58/" not in sm.get_path_name():
                continue
            is_weed = "/VergeR58/Weeds/" in sm.get_path_name()
            desc.set_editor_property("cast_shadow", False)
            desc.set_editor_property("visible_in_ray_tracing", False)
            desc.set_editor_property("affect_distance_field_lighting", False)
            desc.set_editor_property("affect_dynamic_indirect_lighting", False)
            desc.set_editor_property("receives_decals", False)
            desc.set_editor_property("enable_density_scaling", True)
            desc.set_editor_property("can_ever_affect_navigation", False)
            if is_weed:
                desc.set_editor_property("world_position_offset_disable_distance", 1400)
            try:
                desc.set_editor_property("shadow_cache_invalidation_behavior", u.ShadowCacheInvalidationBehavior.RIGID)
            except Exception:
                pass
            entries[0].set_editor_property("descriptor", desc)
            sel.set_editor_property("mesh_entries", entries)
            dirty = True
            verge_spawners_tuned += 1
        if dirty:
            save_asset(graph)

    verge_hism_stats = []
    perf_violations = 0
    total_verge_instances = 0
    total_road_region_instances = 0
    for hc in region.get_components_by_class(u.InstancedStaticMeshComponent):
        cnt = int(hc.get_instance_count())
        total_road_region_instances += cnt
        sm = hc.get_editor_property("static_mesh")
        if not sm or "/RoadUpgrade/VergeR58/" not in sm.get_path_name():
            continue
        is_weed = "/VergeR58/Weeds/" in sm.get_path_name()
        hc.set_cast_shadow(False)
        for p_false in (
            "cast_static_shadow", "cast_dynamic_shadow", "cast_contact_shadow", "cast_far_shadow",
            "visible_in_ray_tracing", "affect_distance_field_lighting",
            "affect_dynamic_indirect_lighting", "receives_decals", "can_ever_affect_navigation",
            "generate_overlap_events", "evaluate_world_position_offset_in_ray_tracing",
        ):
            try:
                hc.set_editor_property(p_false, False)
            except Exception:
                pass
        if is_weed:
            hc.set_editor_property("world_position_offset_disable_distance", 1400)
            try:
                hc.set_bounds_scale(2.2)
            except Exception:
                pass
        try:
            hc.set_editor_property("shadow_cache_invalidation_behavior", u.ShadowCacheInvalidationBehavior.RIGID)
        except Exception:
            pass
        if (bool(hc.get_editor_property("cast_shadow"))
                or bool(hc.get_editor_property("visible_in_ray_tracing"))
                or bool(hc.get_editor_property("affect_distance_field_lighting"))
                or bool(hc.get_editor_property("can_ever_affect_navigation"))):
            perf_violations += 1
        total_verge_instances += cnt
        verge_hism_stats.append({
            "mesh": sm.get_name(),
            "kind": "weed" if is_weed else "gravel",
            "instances": cnt,
            "cull_start": int(hc.get_editor_property("instance_start_cull_distance")),
            "cull_end": int(hc.get_editor_property("instance_end_cull_distance")),
        })

    if not save_utils.save_map(world, VILLAGE_MAP):
        raise RuntimeError("Failed saving L_ForestPathVillage before R48b perf pass")

    # Run R48b & Plains HISM perf tuning passes
    perf_r48b.optimize_hills_and_road_hisms()
    world = save_utils.load_map(VILLAGE_MAP)
    if not world or not level_sub.set_current_level_by_name("L_ForestPathVillage"):
        raise RuntimeError("Cannot reload L_ForestPathVillage after R48b perf pass")
    region = next(
        a for a in actors_sub.get_all_level_actors()
        if isinstance(a, u.ForestVillageRegion) and a.get_path_name().startswith(VILLAGE_MAP + ".")
    )
    pl_author.tune_plains_hism_perf(region)
    if not save_utils.save_map(world, VILLAGE_MAP):
        raise RuntimeError("Failed saving L_ForestPathVillage after Plains HISM perf pass")

    # Verify all 5 outpost sublevel bindings remain intact!
    bindings = {
        "quarry_level": str(region.get_editor_property("quarry_level")),
        "iron_mine_level": str(region.get_editor_property("iron_mine_level")),
        "lumber_mill_level": str(region.get_editor_property("lumber_mill_level")),
        "witch_hut_level": str(region.get_editor_property("witch_hut_level")),
        "hunter_lodge_level": str(region.get_editor_property("hunter_lodge_level")),
    }
    if any(not v or v == "None" for v in bindings.values()):
        raise RuntimeError(f"Outpost binding regression detected: {bindings}")

    # Audit VergeR58 textures, LODs, Non-Nanite compliance & exact counts
    tex_violations = 0
    mesh_lod_violations = 0
    tex_count = 0
    mesh_count = 0
    for apath in sorted(lib.list_assets("/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58", recursive=True, include_folder=False)):
        obj = u.load_asset(apath)
        if isinstance(obj, u.Texture2D):
            tex_count += 1
            mx = int(obj.get_editor_property("max_texture_size"))
            ns = bool(obj.get_editor_property("never_stream"))
            if mx == 0 or mx > 1024 or ns:
                tex_violations += 1
        elif isinstance(obj, u.StaticMesh):
            mesh_count += 1
            nl = int(obj.get_num_lods())
            nan_en = bool(obj.get_editor_property("nanite_settings").enabled)
            if nl < 3 or nan_en:
                mesh_lod_violations += 1

    prep_receipt = json.loads((road_theme_dir / "dressing-r58.json").read_text(encoding="utf-8"))
    bands = prep_receipt["bands"]
    reused_band5 = int(bands.get("B5_VergeFallenTwig", 0)) + int(bands.get("B5_VergeLowFern", 0))
    expected_verge_only = int(prep_receipt["added_r58_points"]) - reused_band5
    relief_audit = json.loads((R58_TER_DIR / "road-relief-r58-audit.json").read_text(encoding="utf-8"))

    all_clear = (
        (total_verge_instances == expected_verge_only)
        and (perf_violations == 0)
        and (tex_violations == 0)
        and (mesh_lod_violations == 0)
        and (sm6_compile_fails == 0)
        and (verge_spawners_tuned >= 20)
        and bool(relief_audit.get("all_safety_gates_clear", False))
    )
    audit = {
        "batch": "RoadVerge-R58-Phase2",
        "baked_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "expected_verge_r58_instances": expected_verge_only,
        "baked_verge_r58_instances": total_verge_instances,
        "added_band5_reused_instances": reused_band5,
        "total_region_instances": total_road_region_instances,
        "fine_meadow_instances": fine_cnt,
        "verge_spawners_tuned": verge_spawners_tuned,
        "verge_hism_components": len(verge_hism_stats),
        "verge_textures_audited": tex_count,
        "verge_meshes_audited": mesh_count,
        "sm6_compile_fails": sm6_compile_fails,
        "compiled_terrain_materials": compiled_terrain,
        "perf_violations": perf_violations,
        "tex_violations": tex_violations,
        "mesh_lod_violations": mesh_lod_violations,
        "plan_b_relief_gates_clear": bool(relief_audit.get("all_safety_gates_clear", False)),
        "outpost_bindings_ok": True,
        "refit_report": refit_rep,
        "all_gates_clear": all_clear,
        "by_mesh": verge_hism_stats,
    }
    BATCH.mkdir(parents=True, exist_ok=True)
    (BATCH / "road-verge-r58-audit.json").write_text(json.dumps(audit, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(
        f"ROAD_VERGE_R58_PHASE2_BAKE_DONE: all_gates_clear={all_clear} baked_verge={total_verge_instances}/{expected_verge_only} "
        f"band5={reused_band5} sm6_fails={sm6_compile_fails} perf_v={perf_violations} total_region={total_road_region_instances}",
        flush=True,
    )
    if not all_clear:
        raise RuntimeError(f"RoadVerge-R58 Phase-2 audit gate failed: {audit}")


def publish_stage():
    check_no_editor()
    audit_path = BATCH / "road-verge-r58-audit.json"
    if not audit_path.is_file():
        raise FileNotFoundError(f"Missing audit report: {audit_path}")
    audit = json.loads(audit_path.read_text(encoding="utf-8"))
    if not audit.get("all_gates_clear", False):
        raise RuntimeError(f"Refusing to publish: audit failed: {audit}")

    # Verify BOTH pre-R58 and Phase-2 backups exist before touching Formal Content!
    for mf in (BEFORE / "backup_manifest.json", BEFORE_P2 / "backup_manifest.json"):
        if not mf.is_file():
            raise RuntimeError(f"Refusing to publish without verified backup manifest: {mf}")

    sc = STAGE / "Content"
    rel_set = {
        "GameMaps/L_ForestPathVillage.umap",
        "ForestPathStudy/VillageRegion/Reference/TrailLandscape/L_ForestPathForest.umap",
        "ForestPathStudy/VillageRegion/Reference/MF_TrailDirt.uasset",
        "ForestPathStudy/VillageRegion/Reference/M_ForestReferenceMesh.uasset",
        "ForestPathStudy/VillageRegion/Reference/TrailCover/M_ForestVillageLandscape.uasset",
        "ForestPathStudy/VillageRegion/RiverLake/M_ForestRiverTile.uasset",
        "ForestPathStudy/VillageRegion/Plains/M_PlainsMeadowTile.uasset",
        "ForestPathStudy/VillageRegion/Themes/PCG_RoadLandscape.uasset",
    }
    for sub in (
        "ForestPathStudy/VillageRegion/Reference/Terrain",
        "ForestPathStudy/VillageRegion/Themes/Road",
        VERGE_REL,
    ):
        for f in (sc / sub).rglob("*.uasset"):
            rel_set.add(str(f.relative_to(sc)).replace("\\", "/"))

    # Collect newly created Stage rebake archive & retire superseded V4 rebake folder cleanly
    reb_s = sc / "ForestEntryPayloads/Rebakes"
    reb_f = FORMAL_CONTENT / "ForestEntryPayloads/Rebakes"
    new_rebakes = []
    if reb_s.is_dir():
        for sub in reb_s.iterdir():
            if sub.is_dir() and not is_reparse_point(sub) and not (reb_f / sub.name).exists():
                new_rebakes.append(sub.name)
                for f in sub.rglob("*.uasset"):
                    rel_set.add(str(f.relative_to(sc)).replace("\\", "/"))

    records = []
    for rel in sorted(rel_set):
        src = sc / rel
        if not src.is_file():
            continue
        dst = FORMAL_CONTENT / rel
        before_sha = sha256(dst) if dst.is_file() else None
        src_sha = sha256(src)
        if before_sha == src_sha:
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        after_sha = sha256(dst)
        if after_sha != src_sha:
            raise RuntimeError(f"Publish SHA mismatch on {dst}")
        records.append({
            "rel_path": rel,
            "package": "/Game/" + str(Path(rel).with_suffix("")).replace("\\", "/"),
            "size_bytes": dst.stat().st_size,
            "before_sha256": before_sha,
            "after_sha256": after_sha,
        })

    # Clean up superseded old R58 V4 rebake folder if a new rebake replaced it
    if new_rebakes and reb_f.is_dir():
        old_v4_rebake = "R8B1EA95E41FFEA4C49D9D2A730D1A2D4"
        if old_v4_rebake not in new_rebakes and (reb_f / old_v4_rebake).is_dir():
            shutil.rmtree(reb_f / old_v4_rebake)
            print(f"[PUBLISH] Cleaned superseded V4 rebake dir: {old_v4_rebake}")

    # Sync D-drive logical RoadLandscape theme source
    src_theme = SRC_ROOT / "Themes/RoadLandscape"
    D_ROAD_THEME.mkdir(parents=True, exist_ok=True)
    synced_theme = []
    for fn in ("planting.bin", "reference-meshes.txt", "road-slot-rules.json", "fence-spans.json", "theme.id", "theme.json", "dressing-r58.json"):
        sf = src_theme / fn
        if sf.is_file():
            df = D_ROAD_THEME / fn
            shutil.copy2(sf, df)
            synced_theme.append({"file": fn, "size_bytes": df.stat().st_size, "sha256": sha256(df)})

    receipt = {
        "batch": "RoadVerge-R58-Phase2",
        "published_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "backup_manifest_pre_r58": str(BEFORE / "backup_manifest.json"),
        "backup_manifest_phase2": str(BEFORE_P2 / "backup_manifest.json"),
        "rollback_script_pre_r58": str(BATCH / "rollback_road_verge_r58.py"),
        "rollback_script_phase2": str(BATCH / "rollback_road_verge_r58_phase2.py"),
        "audit_all_clear": True,
        "new_rebakes": new_rebakes,
        "published_count": len(records),
        "published_files": records,
        "synced_d_theme_source": str(D_ROAD_THEME),
        "synced_theme_files": synced_theme,
    }
    out_receipt = BATCH / "published.json"
    out_receipt.write_text(json.dumps(receipt, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"ROAD_VERGE_R58_PHASE2_PUBLISHED: {len(records)} UE assets + {len(synced_theme)} theme files -> {out_receipt}")


if __name__ == "__main__":
    if "--setup-stage" in sys.argv:
        setup_stage()
    elif "--publish" in sys.argv:
        publish_stage()
    else:
        run_ue_bake()
