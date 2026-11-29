"""Headless UE 5.8 isolated Stage authoring & 6-gate hard audit for Plains-R1.

Runs strictly inside F:/FPSGAMEData/ArtProduction/HillsForestPath/Plains-R1/Stage/
(formal D:/FPS3D/FPSGAME/Content untouched until verified & published!).
"""
import json
import math
import os
import struct
import subprocess
import sys
from pathlib import Path

import unreal as u

TOOLS = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/ForestVillage")
sys.path.insert(0, str(TOOLS))

EB_SRC = Path(os.environ.get(
    "FPS_EAST_BRIDGE_R1_SOURCE",
    "F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/EastBridge-R1",
))
PL_SRC = Path(os.environ.get(
    "FPS_PLAINS_R1_SOURCE",
    "F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/Plains-R1",
))
PL_BATCH = Path(os.environ.get(
    "FPS_PLAINS_R1_BATCH",
    "F:/FPSGAMEData/ArtProduction/HillsForestPath/Plains-R1",
))

os.environ["FPS_FOREST_REFERENCE_SOURCE"] = str(PL_SRC / "Terrain")
os.environ["FPS_FOREST_REFERENCE_BATCH"] = str(PL_BATCH)
os.environ["FPS_FOREST_THEMES_SOURCE"] = str(PL_SRC / "Themes")
os.environ["FPS_ROAD_R48_SOURCE"] = str(PL_SRC)

import author_forest_road_mix as road_mix
import author_river_lake_r1 as rl_author
import author_road_upgrade_r48 as r48_author
import author_roadside_leaves as leaves_mod
import author_trail_cover_level as level
import author_trail_cover_materials as art
import import_plains_r1 as pl_import
import import_river_bridge_r1 as br_import
import optimize_hills_perf_r48b as perf_r48b
import optimize_hills_perf_r52 as perf_r52

PG_ORIGIN_X = -624
PG_ORIGIN_Y = 592
PG_TX = 64
PG_TY = 71

lib = u.EditorAssetLibrary
ed = u.MaterialEditingLibrary
save_utils = u.EditorLoadingAndSavingUtils
actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
level_sub = u.get_editor_subsystem(u.LevelEditorSubsystem)
asset_tools = u.AssetToolsHelpers.get_asset_tools()

VILLAGE_MAP = "/Game/GameMaps/L_ForestPathVillage"
REF_BASE = "/Game/ForestPathStudy/VillageRegion/Reference"
PL_BASE = "/Game/ForestPathStudy/VillageRegion/Plains"
RIVER_PACKED = "/Game/ForestPathStudy/VillageRegion/RiverLake/MI_ForestRiverTilePacked"


def save_asset(obj):
    if not lib.save_loaded_asset(obj, False):
        raise RuntimeError(f"Failed saving asset: {obj.get_path_name()}")


def reimport_cm_field(png_path: Path):
    dest = f"{REF_BASE}/ContinuousMeadow"
    task = u.AssetImportTask()
    task.filename = str(png_path)
    task.destination_path = dest
    task.destination_name = "T_ContinuousMeadowField"
    task.replace_existing = True
    task.automated = True
    asset_tools.import_asset_tasks([task])
    tex = u.load_asset(f"{dest}/T_ContinuousMeadowField")
    tex.modify()
    tex.set_editor_property("srgb", False)
    tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_BC7)
    tex.set_editor_property("compression_no_alpha", False)
    tex.set_editor_property("address_x", u.TextureAddress.TA_CLAMP)
    tex.set_editor_property("address_y", u.TextureAddress.TA_CLAMP)
    tex.set_editor_property("never_stream", False)
    save_asset(tex)
    u.log("[PL-TEX] Updated T_ContinuousMeadowField for seamless east-bank opening")


def ensure_plains_forest_grass_materials():
    """Create sunlit open-meadow child Material Instances inheriting directly from resident forest grass
    (SM_RainforestGrass{Low,Spreading,Tall} -> +0.00 MB extra texture VRAM!), lifted gently for sunlit
    open plains so elongated forest grass blends seamlessly with M_PlainsMeadowTile & forest transition!
    """
    folder = f"{PL_BASE}/Grass"
    lib.make_directory(folder)
    out = {}
    for role, bright_mul, sss_mul in (("Low", 0.90, 0.96), ("Spreading", 0.96, 1.04), ("Tall", 1.00, 1.10)):
        sm_path = f"/Game/WorldGeneration/TemperateHills/WetForest/CarpetGrass/SM_RainforestGrass{role}"
        sm = u.load_asset(sm_path)
        if not isinstance(sm, u.StaticMesh):
            raise RuntimeError(f"Missing resident forest grass mesh: {sm_path}")
        parent = sm.get_material(0)
        mi_name = f"MI_PlainsForestGrass{role}"
        mi_path = f"{folder}/{mi_name}"
        mi = (
            u.load_asset(mi_path)
            if lib.does_asset_exist(mi_path)
            else asset_tools.create_asset(mi_name, folder, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
        )
        mi.modify()
        ed.set_material_instance_parent(mi, parent)
        params = {str(p).lower(): p for p in ed.get_scalar_parameter_names(parent)}
        for key, mult in (("Brightness", bright_mul), ("Subsurface Strengh", sss_mul)):
            if key.lower() in params:
                pname = params[key.lower()]
                base_val = ed.get_material_instance_scalar_parameter_value(parent, pname)
                ed.set_material_instance_scalar_parameter_value(mi, pname, float(base_val * mult))
        ed.update_material_instance(mi)
        save_asset(mi)
        out[role] = (sm, mi)
        u.log(f"[PL-FOREST-GRASS] Ready {mi_path} -> {sm_path} (bright={bright_mul}, sss={sss_mul})")
    return out


def pick_streaming_grass_slots(catalog):
    """Select the exact 15 high-density elevated forest grass + 11 botanical wildflower slots for PCG_PlainsGrassNear:
      0..3 : Resident 4-LOD Forest Carpet Grass (Tall, Spreading, Low, Mid -> +0 MB VRAM, 102..180cm!)
      4..14: 11 Diverse Quixel Wildflowers (Goldenrods, Buttercup, Rush Daffodil, Chamomile VarA, Sea Campion,
             White Windflower, Blue Lupin, Field Poppy, Herb Robert, Native Violet, Wall Iris)!
    """
    fg = ensure_plains_forest_grass_materials()

    def find_one(role, substr=""):
        for r in catalog:
            if r["role"] == role and (not substr or substr.lower() in r["mesh"].lower()):
                return r
        for r in catalog:
            if r["role"] == role:
                return r
        raise RuntimeError(f"Missing catalog entry for role={role}, substr={substr}")

    flower_specs = [
        ("plains_fl_goldenrods",    "VarA"),
        ("plains_yellow_buttercup", ""),
        ("plains_fl_rush_daffodil", "VarC"),
        ("plains_white_chamomile",  "VarA"),
        ("plains_fl_sea_campion",   "VarA"),
        ("plains_white_windflower", "VarA"),
        ("plains_fl_blue_lupin",    "VarA"),
        ("plains_fl_field_poppy",   "VarA"),
        ("plains_fl_herb_robert",   "VarA"),
        ("plains_fl_native_violet", "VarB"),
        ("plains_fl_wall_iris",     "VarC"),
    ]

    meshes = [fg["Tall"][0], fg["Spreading"][0], fg["Low"][0], fg["Tall"][0]]
    mats   = [fg["Tall"][1], fg["Spreading"][1], fg["Low"][1], fg["Tall"][1]]
    picks  = [
        {"role": "forest_grass_tall",      "mesh": fg["Tall"][0].get_path_name(),      "material": fg["Tall"][1].get_path_name()},
        {"role": "forest_grass_spreading", "mesh": fg["Spreading"][0].get_path_name(), "material": fg["Spreading"][1].get_path_name()},
        {"role": "forest_grass_low",       "mesh": fg["Low"][0].get_path_name(),       "material": fg["Low"][1].get_path_name()},
        {"role": "forest_grass_mid",       "mesh": fg["Tall"][0].get_path_name(),      "material": fg["Tall"][1].get_path_name()},
    ]

    for role, sub in flower_specs:
        rec = find_one(role, sub)
        sm, mi = u.load_asset(rec["mesh"]), u.load_asset(rec["material"])
        if not isinstance(sm, u.StaticMesh):
            raise RuntimeError(f"Failed loading wildflower mesh {rec['mesh']}")
        # Harmonize green stems with sunlit MI_PlainsForestGrass while preserving vivid petal hues!
        if isinstance(mi, u.MaterialInstanceConstant):
            mi.modify()
            ed.set_material_instance_vector_parameter_value(mi, "TintBase", u.LinearColor(0.84, 1.08, 0.54, 1.0))
            ed.set_material_instance_vector_parameter_value(mi, "TintTip", u.LinearColor(1.18, 1.36, 0.72, 1.0))
            ed.set_material_instance_scalar_parameter_value(mi, "SSSGain", 0.64)
            ed.set_material_instance_scalar_parameter_value(mi, "PreserveBlossomColor", 1.0)
            ed.update_material_instance(mi)
            save_asset(mi)
        meshes.append(sm)
        mats.append(mi)
        picks.append(rec)

    return meshes, mats, picks


def tune_plains_hism_perf(region):
    """Apply strict RIGID VSM, VisibleInRayTracing=False & WPO caps while preserving 740m Plains horizon cull!"""
    tuned = {"wpo": 0, "rt_off": 0, "rigid": 0, "plains_canopy_cull": 0}
    for ic in region.get_components_by_class(u.InstancedStaticMeshComponent):
        sm = ic.static_mesh
        if not sm:
            continue
        mname = sm.get_name()
        mpath = sm.get_path_name()
        is_plains_area = False
        if ic.get_instance_count() > 0:
            t0 = ic.get_instance_transform(0, True)
            is_plains_area = float(t0.translation.y) > 68000.0
        ic.modify()
        if bool(ic.get_editor_property("visible_in_ray_tracing")):
            ic.set_editor_property("visible_in_ray_tracing", False)
            tuned["rt_off"] += 1
        if ic.get_editor_property("shadow_cache_invalidation_behavior") != u.ShadowCacheInvalidationBehavior.RIGID:
            ic.set_editor_property("shadow_cache_invalidation_behavior", u.ShadowCacheInvalidationBehavior.RIGID)
            tuned["rigid"] += 1

        # WPO caps
        wpo, dis_gi = perf_r52.wpo_for_mesh(mname, mpath)
        if wpo is not None:
            perf_r52.apply_wpo_disable(ic, wpo)
            tuned["wpo"] += 1
        elif "/Plains/Trees/" in mpath:
            perf_r52.apply_wpo_disable(ic, 3500)
            tuned["wpo"] += 1
        elif "/Plains/Shrubs/" in mpath or "/Plains/Grass/" in mpath or "ShoreAlder" in mname or "PlantType" in mname:
            perf_r52.apply_wpo_disable(ic, 2200)
            tuned["wpo"] += 1
        elif "/RiverLake/Flora/" in mpath:
            perf_r52.apply_wpo_disable(ic, 2200)
            tuned["wpo"] += 1

        if dis_gi and bool(ic.get_editor_property("affect_dynamic_indirect_lighting")):
            ic.set_editor_property("affect_dynamic_indirect_lighting", False)

        # Preserve full-valley horizon visibility for Plains clustered broadleaf groves (octahedral impostors / Nanite voxelized foliage beyond 120m!)
        if is_plains_area and any(k in mname for k in ("Hornbeam", "PlainsFieldAlder", "PlainsEnglishOak", "PlainsSilverBirch", "PlainsGoatWillow", "PlainsPondWillow")):
            ic.set_cull_distances(96000, 120000)
            tuned["plains_canopy_cull"] += 1
        elif is_plains_area and any(k in mname for k in ("CommonHazel", "PlainsBeachRose", "PlainsElderBloom", "vk3leazja")):
            ic.set_cull_distances(26000, 38000)
            tuned["plains_canopy_cull"] += 1
        elif "PlainsFarGrassPatch" in mname:
            ic.set_cull_distances(88000, 108000)
            perf_r52.apply_wpo_disable(ic, 1)
            ic.set_cast_shadow(False)
            ic.set_editor_property("affect_distance_field_lighting", False)
            ic.set_editor_property("affect_dynamic_indirect_lighting", False)
            ic.set_editor_property("receives_decals", False)
            tuned["wpo"] += 1
    return tuned


def run_six_gate_audit(terrain_mat_rep, catalog):
    ter_dir = PL_SRC / "Terrain"
    prep_meta = json.loads((PL_SRC / "plains-prep.json").read_text(encoding="utf-8"))

    # GATE 1: Material & VRAM Integrity
    g1_issues = []
    for mp in (f"{PL_BASE}/M_PlainsMeadowTile", f"{PL_BASE}/M_PlainsTallGrass", f"{PL_BASE}/M_PlainsRockOutcrop", f"{PL_BASE}/M_PlainsFarGrassCard"):
        m = u.load_asset(mp)
        if not isinstance(m, u.Material):
            g1_issues.append(f"MISSING_MAT:{mp}")
            continue
        if bool(m.get_editor_property("enable_tessellation")):
            g1_issues.append(f"TESS_ON:{mp}")
    tex_over = []
    scan_roots = [
        PL_BASE,
        "/Game/Megaplant_Library/Tree_English_Oak/Textures",
        "/Game/Megaplant_Library/Tree_Silver_Birch/Textures",
        "/Game/Megaplant_Library/Tree_Goat_Willow/Textures",
        "/Game/Megaplant_Library/Shrub_Beach_Rose/Textures",
    ]
    for sroot in scan_roots:
        if not lib.does_directory_exist(sroot):
            continue
        for ap in lib.list_assets(sroot, recursive=True, include_folder=False):
            obj = u.load_asset(ap)
            if isinstance(obj, u.Texture2D):
                ms = int(obj.get_editor_property("max_texture_size"))
                ns = bool(obj.get_editor_property("never_stream"))
                cap = 2048 if "/MeadowAtlas/" in ap else 1024
                if ns or ms <= 0 or ms > cap:
                    tex_over.append({"asset": ap, "max_size": ms, "never_stream": ns, "cap": cap})
    if tex_over:
        g1_issues.append({"TEX_CAP_VIOLATIONS": tex_over})

    # Load map for Gates 2..6
    save_utils.load_map(VILLAGE_MAP)
    all_actors = [a for a in actors_sub.get_all_level_actors() if a.get_path_name().startswith(VILLAGE_MAP + ".")]
    region = next(a for a in all_actors if isinstance(a, u.ForestVillageRegion))

    # GATE 2: Terrain Expansion, Collision & Seamless Y=704m Stitch
    g2_issues = []
    pl_comps = [c for c in region.get_components_by_class(u.StaticMeshComponent) if "SM_PlainsGround_" in c.get_name()]
    if len(pl_comps) != 64:
        g2_issues.append(f"WRONG_PLAINS_TILE_COUNT:{len(pl_comps)}")
    else:
        bad_col = 0
        for c in pl_comps:
            sm = c.static_mesh
            if not sm or sm.get_editor_property("body_setup").get_editor_property("collision_trace_flag") != u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE:
                bad_col += 1
        if bad_col:
            g2_issues.append(f"BAD_PLAINS_COLLISION:{bad_col}")

    # Verify exact 0.00 cm seam along Y=704m between region.i16 and plains.bin!
    z_main = struct.unpack("<" + str(1025 * 1025) + "h", (ter_dir / "region.i16").read_bytes())
    pb = (ter_dir / "plains.bin").read_bytes()
    z_pl = struct.unpack("<" + str(513 * 513) + "h", pb[44:44 + 513 * 513 * 2])
    max_seam_err_cm = max(abs(z_main[1024 * 1025 + 2 * i] - z_pl[i]) for i in range(513))
    if max_seam_err_cm > 0:
        g2_issues.append(f"SEAM_GAP_CM:{max_seam_err_cm}")
    if prep_meta["seam_west_702_max_delta_cm"] > 0:
        g2_issues.append(f"WEST_REGRESSION_CM:{prep_meta['seam_west_702_max_delta_cm']}")

    # GATE 3: 4 Standalone PCG Themes Integrity
    g3_issues = []
    pcg_comps = {c.get_name(): c for c in region.get_components_by_class(u.PCGComponent)}
    for req_pcg in ("SurroundingForestPCG", "RoadLandscapePCG", "RiverLakeLandscapePCG", "PlainsLandscapePCG"):
        if req_pcg not in pcg_comps:
            g3_issues.append(f"MISSING_PCG_COMP:{req_pcg}")
    for req_g in ("PCG_HillsLandscape", "PCG_RoadLandscape", "PCG_RiverLakeLandscape", "PCG_PlainsLandscape", "Plains/PCG_Wetland"):
        if not lib.does_asset_exist(f"/Game/ForestPathStudy/VillageRegion/Themes/{req_g}"):
            g3_issues.append(f"MISSING_PCG_GRAPH:{req_g}")
    has_ponds_water = any(
        c.get_name() == "PlainsPondsWater" and c.static_mesh is not None
        for c in region.get_components_by_class(u.StaticMeshComponent)
    )
    if not has_ponds_water or not lib.does_asset_exist(f"{PL_BASE}/SM_PlainsPondsWater"):
        g3_issues.append("MISSING_PLAINS_PONDS_WATER")

    hism_total = 0
    sedge_found = 0
    for ic in region.get_components_by_class(u.InstancedStaticMeshComponent):
        hism_total += ic.get_instance_count()
        if ic.static_mesh and "SM_BankSedge" in ic.static_mesh.get_name():
            sedge_found += ic.get_instance_count()
    if sedge_found > 0:
        g3_issues.append(f"RETIRED_BANK_SEDGE:{sedge_found}")

    # GATE 4: Streaming High-Grassland PCG Verification (live WarmPlainsGrassAt probe!)
    g4_issues = []
    if not lib.does_asset_exist(f"{PL_BASE}/PCG_PlainsGrassNear"):
        g4_issues.append("MISSING_PCG_PLAINS_GRASS_NEAR")
    warm_cells = int(region.warm_plains_grass_at(u.Vector(3000.0, 88000.0, 1200.0), 6400.0))
    if warm_cells < 12:
        g4_issues.append(f"TOO_FEW_WARMED_GRASS_CELLS:{warm_cells}")

    # GATE 5: Zero Regression on EastBridge & RiverLake Actors + Smooth Gap-Free Bridge Horse-Path Trace Audit!
    g5_issues = []
    br_actor = next((a for a in all_actors if a.get_actor_label() == "EastBridge_Main"), None)
    has_bridge = br_actor is not None
    lamp_cnt = sum(1 for a in all_actors if isinstance(a, u.VillageRoadLamp) and "EastBridge.Lamp" in [str(t) for t in a.tags])
    nat_cnt = sum(1 for a in all_actors if "EastBridge.Natural" in [str(t) for t in a.tags])
    bridge_trace_rep = {}
    if not has_bridge:
        g5_issues.append("MISSING_EAST_BRIDGE")
    else:
        sm_br = br_actor.static_mesh_component.static_mesh
        col_mesh = sm_br.get_editor_property("complex_collision_mesh") if sm_br else None
        if not col_mesh or "SM_RiverBridge_Collision" not in col_mesh.get_name():
            g5_issues.append(f"BRIDGE_MISSING_SMOOTH_COLLISION:{col_mesh}")
        # Live vertical LineTrace sweep along 3 longitudinal horse-hoof tracks (center + twin wheel-runners X=5762,5850,5938)
        # across 60 steps Y in [56600..58400] cm to prove ZERO plank-gap drops & ZERO 45-deg bevel spikes!
        br_world = br_actor.get_world()
        miss_cnt, bevel_cnt, max_dz_cm, min_nz = 0, 0, 0.0, 1.0
        for x_cm in (5762.0, 5850.0, 5938.0):
            prev_z = None
            for k_i in range(61):
                y_cm = 56600.0 + k_i * 30.0  # hits plank gaps & joints every 28.18cm!
                hit = u.SystemLibrary.line_trace_single(
                    br_world,
                    u.Vector(x_cm, y_cm, -300.0),
                    u.Vector(x_cm, y_cm, -750.0),
                    u.TraceTypeQuery.TRACE_TYPE_QUERY1,
                    True, [], u.DrawDebugTrace.NONE, True,
                )
                if not hit:
                    miss_cnt += 1
                    continue
                hz = float(hit.to_tuple()[4].z)   # impact_point.z
                hnz = float(hit.to_tuple()[6].z)  # impact_normal.z
                if hnz < min_nz:
                    min_nz = hnz
                if hnz < 0.985:
                    bevel_cnt += 1
                if prev_z is not None:
                    dz = abs(hz - prev_z)
                    if dz > max_dz_cm:
                        max_dz_cm = dz
                prev_z = hz
        bridge_trace_rep = {
            "samples": 183, "misses": miss_cnt, "bevel_spikes": bevel_cnt,
            "max_step_dz_cm": round(max_dz_cm, 2), "min_normal_z": round(min_nz, 4),
        }
        if miss_cnt > 0 or bevel_cnt > 0 or max_dz_cm > 3.5 or min_nz < 0.985:
            g5_issues.append(f"BRIDGE_TRACE_ROUGH:{json.dumps(bridge_trace_rep)}")
    if lamp_cnt != 6:
        g5_issues.append(f"WRONG_LAMP_COUNT:{lamp_cnt}")
    if nat_cnt < 80:
        g5_issues.append(f"LOW_NATURAL_DRESSING:{nat_cnt}")

    # Verify RoadLandscape PCG genuinely extends into the Plains (Y > 704 m)!
    road_plains_pts = 0
    for ic in region.get_components_by_class(u.InstancedStaticMeshComponent):
        if "RoadLandscape" not in ic.get_name() and "Road" not in (ic.static_mesh.get_path_name() if ic.static_mesh else ""):
            continue
        for idx in range(ic.get_instance_count()):
            if float(ic.get_instance_transform(idx, True).translation.y) > 70400.0:
                road_plains_pts += 1
    if road_plains_pts < 60:
        g3_issues.append(f"ROAD_PCG_NOT_EXTENDED_INTO_PLAINS:{road_plains_pts}")

    # GATE 6: HISM Perf, FarGrass GPU Flags, VSM & Full-Map NavMesh Bounds Gate
    g6_issues = []
    bad_rt, bad_rigid, bad_far_grass = 0, 0, 0
    for ic in region.get_components_by_class(u.InstancedStaticMeshComponent):
        if not ic.static_mesh or ic.get_instance_count() == 0:
            continue
        if bool(ic.get_editor_property("visible_in_ray_tracing")):
            bad_rt += 1
        if ic.get_editor_property("shadow_cache_invalidation_behavior") != u.ShadowCacheInvalidationBehavior.RIGID:
            bad_rigid += 1
        if "PlainsFarGrassPatch" in ic.static_mesh.get_name():
            if (bool(ic.cast_shadow)
                or bool(ic.get_editor_property("affect_distance_field_lighting"))
                or bool(ic.get_editor_property("affect_dynamic_indirect_lighting"))
                or bool(ic.get_editor_property("receives_decals"))):
                bad_far_grass += 1
    if bad_rt > 0:
        g6_issues.append(f"HISM_RT_ENABLED:{bad_rt}")
    if bad_rigid > 0:
        g6_issues.append(f"HISM_NON_RIGID_VSM:{bad_rigid}")
    if bad_far_grass > 0:
        g6_issues.append(f"FAR_GRASS_EXPENSIVE_FLAGS:{bad_far_grass}")

    nav_max_y_cm = 0.0
    for a in all_actors:
        if isinstance(a, u.NavMeshBoundsVolume) and "HillsNightRaidNavigation" in [str(t) for t in a.tags]:
            orig, ext = a.get_actor_bounds(False)
            nav_max_y_cm = max(nav_max_y_cm, float(orig.y + ext.y))
    if nav_max_y_cm < 170000.0:
        g6_issues.append(f"NAVMESH_BOUNDS_SHORT_Y:{nav_max_y_cm:.0f}")

    # Record exact runtime Megaplant_Library dependency closure for lean formal publishing (zero unused SK_* bloat!)
    ar = u.AssetRegistryHelpers.get_asset_registry()
    r6_roots = [
        f"{PL_BASE}/Trees/SM_PlainsEnglishOak_A", f"{PL_BASE}/Trees/SM_PlainsEnglishOak_B",
        f"{PL_BASE}/Trees/SM_PlainsSilverBirch_A", f"{PL_BASE}/Trees/SM_PlainsSilverBirch_B",
        f"{PL_BASE}/Trees/SM_PlainsGoatWillow_A", f"{PL_BASE}/Trees/SM_PlainsPondWillow_B",
        f"{PL_BASE}/Shrubs/SM_PlainsBeachRose_A", f"{PL_BASE}/Shrubs/SM_PlainsBeachRose_B",
    ]
    seen_pkgs = set()
    queue = [p for p in r6_roots if lib.does_asset_exist(p)]
    mp_deps = set()
    dep_opts = u.AssetRegistryDependencyOptions(
        include_soft_package_references=True,
        include_hard_package_references=True,
        include_searchable_names=False,
        include_soft_management_references=False,
        include_hard_management_references=False,
    )
    while queue:
        pkg = queue.pop()
        if pkg in seen_pkgs:
            continue
        seen_pkgs.add(pkg)
        if pkg.startswith("/Game/Megaplant_Library/"):
            mp_deps.add(pkg[len("/Game/"):] + ".uasset")
        for dep in (ar.get_dependencies(pkg, dep_opts) or []):
            ds = str(dep)
            if ds.startswith("/Game/Megaplant_Library/") and ds not in seen_pkgs:
                queue.append(ds)
    (PL_BATCH / "r6-megaplant-deps.json").write_text(json.dumps(sorted(mp_deps), indent=2), encoding="utf-8")
    u.log(f"[PL-DEPS] Recorded {len(mp_deps)} runtime Megaplant_Library dependencies -> r6-megaplant-deps.json")

    audit = {
        "all_passed": all(len(x) == 0 for x in (g1_issues, g2_issues, g3_issues, g4_issues, g5_issues, g6_issues)),
        "gate1_materials_vram": {"pass": len(g1_issues) == 0, "issues": g1_issues, "terrain_mat": terrain_mat_rep},
        "gate2_terrain_seam": {"pass": len(g2_issues) == 0, "issues": g2_issues, "plains_tiles": len(pl_comps), "max_seam_err_cm": max_seam_err_cm},
        "gate3_four_pcg_themes": {"pass": len(g3_issues) == 0, "issues": g3_issues, "pcg_components": sorted(pcg_comps.keys()), "total_hism_instances": hism_total, "plains_pcg_instances": prep_meta["plains_pcg_total"]},
        "gate4_streaming_tall_grass": {"pass": len(g4_issues) == 0, "issues": g4_issues, "warm_test_cells": warm_cells, "active_tiles": prep_meta["plains_grass_active_tiles"], "total_sites": prep_meta["plains_grass_total_sites"]},
        "gate5_eastbridge_riverlake_intact": {"pass": len(g5_issues) == 0, "issues": g5_issues, "bridge": has_bridge, "lamps": lamp_cnt, "natural_props": nat_cnt, "bridge_horse_trace": bridge_trace_rep, "road_pcg_plains_pts": road_plains_pts},
        "gate6_hism_perf_vsm": {"pass": len(g6_issues) == 0, "issues": g6_issues, "bad_rt": bad_rt, "bad_rigid": bad_rigid, "bad_far_grass": bad_far_grass, "nav_max_y_cm": round(nav_max_y_cm, 1)},
    }
    PL_BATCH.mkdir(parents=True, exist_ok=True)
    out_p = PL_BATCH / "plains-r1-audit.json"
    out_p.write_text(json.dumps(audit, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log(f"[PLAINS-AUDIT] all_passed={audit['all_passed']} -> {out_p}")
    if not audit["all_passed"]:
        raise RuntimeError(f"Plains-R1 audit FAILED: {json.dumps(audit, indent=2)}")
    return audit


def main():
    audit_only = (os.environ.get("FPS_PLAINS_AUDIT_ONLY") == "1")
    grass_only = (os.environ.get("FPS_PLAINS_GRASS_ONLY") == "1")
    cat_path = PL_SRC / "plains-asset-catalog.json"
    if (audit_only or grass_only) and cat_path.is_file():
        catalog = json.loads(cat_path.read_text(encoding="utf-8"))
        m_ter = u.load_asset(f"{PL_BASE}/M_PlainsMeadowTile")
        terrain_mat_rep = {
            "material": f"{PL_BASE}/M_PlainsMeadowTile",
            "enable_tessellation": bool(m_ter.get_editor_property("enable_tessellation")),
            "used_with_nanite": bool(m_ter.get_editor_property("used_with_nanite")),
            "ps_instructions": 0,
            "samplers": 0,
        }
        if audit_only:
            audit = run_six_gate_audit(terrain_mat_rep, catalog)
            u.log(f"AUTHOR_PLAINS_R1_AUDIT_ONLY_COMPLETE: {json.dumps(audit)}")
            return
        if os.environ.get("FPS_PLAINS_SKIP_PREP") != "1":
            subprocess.run(["python", str(TOOLS / "prepare_plains_r1.py")], check=True)
        world = save_utils.load_map(VILLAGE_MAP)
        if not world:
            raise RuntimeError(f"Cannot load {VILLAGE_MAP}")
        if not level_sub.set_current_level_by_name("L_ForestPathVillage"):
            raise RuntimeError("Cannot select L_ForestPathVillage")
        actors = level.actor_list()
        region = next(
            a for a in actors
            if isinstance(a, u.ForestVillageRegion) and a.get_path_name().startswith(VILLAGE_MAP + ".")
        )
        ter_dir = PL_SRC / "Terrain"
        if os.environ.get("FPS_PLAINS_REBAKE_TERRAIN") == "1":
            mi_river = u.load_asset("/Game/ForestPathStudy/VillageRegion/RiverLake/MI_ForestRiverTilePacked")
            if mi_river:
                region.set_river_surface(mi_river)
            if not region.bake_reference_surface(str(ter_dir), art.asset(art.ref + "/MI_ForestReference")):
                raise RuntimeError("bake_reference_surface failed")
            mi_ter = u.load_asset(f"{PL_BASE}/MI_PlainsMeadowTilePacked")
            if not region.install_plains_terrain(str(ter_dir), mi_ter):
                raise RuntimeError("install_plains_terrain failed")
        g_meshes, g_mats, g_picks = pick_streaming_grass_slots(catalog)
        if not region.install_plains_grass_cover(
            str(ter_dir / "plains_grass.u8"),
            g_meshes, g_mats,
            PG_ORIGIN_X, PG_ORIGIN_Y, PG_TX, PG_TY,
        ):
            raise RuntimeError("install_plains_grass_cover failed")
        perf_rep = tune_plains_hism_perf(region)
        u.log(f"[PL-PERF] Tuned HISM perf (grass-only): {json.dumps(perf_rep)}")
        if not u.HillsNavigationSystem.install_on_map(world):
            raise RuntimeError("HillsNavigationSystem.install_on_map failed")
        if not save_utils.save_map(world, VILLAGE_MAP):
            raise RuntimeError("Failed saving L_ForestPathVillage after Plains grass-only upgrade")
        audit = run_six_gate_audit(terrain_mat_rep, catalog)
        u.log(f"AUTHOR_PLAINS_R1_GRASS_ONLY_COMPLETE: {json.dumps(audit)}")
        return

    # 1) Refresh PlainsLandscape, extended Forest RoadLandscape PCG (Y=685..916m), expanded (768x936) R48 RoadMix fields,
    #    unified 15-slot plains_grass.u8, cleared near_grass.u8 & meadow-fine.f32!
    if os.environ.get("FPS_PLAINS_SKIP_PREP") != "1":
        subprocess.run(["python", str(TOOLS / "prepare_plains_r1.py")], check=True)

    # 1B) Import smooth gap-free SM_RiverBridge_Collision & bind SM_RiverBridge_Main.complex_collision_mesh!
    br_import.import_bridge_collision_and_bind(EB_SRC)

    ter_dir = PL_SRC / "Terrain"
    hills_dir = PL_SRC / "Themes/HillsLandscape"
    road_dir = PL_SRC / "Themes/RoadLandscape"
    pl_dir = PL_SRC / "Themes/PlainsLandscape"

    if os.environ.get("FPS_PLAINS_FAST_FLOWERS") == "1" and cat_path.is_file():
        # Fast targeted anti-shimmer / anti-blur upgrade for M_PlainsTallGrass + all wildflower BC7 alpha-cov textures + 3-LOD meshes + PCG_PlainsGrassNear!
        catalog = json.loads(cat_path.read_text(encoding="utf-8"))
        pl_import.upgrade_flowers_anti_shimmer(PL_SRC)
        m_pl = u.load_asset(f"{PL_BASE}/M_PlainsMeadowTile")
        terrain_mat_rep = {
            "material": f"{PL_BASE}/M_PlainsMeadowTile",
            "enable_tessellation": bool(m_pl.get_editor_property("enable_tessellation")) if m_pl else False,
            "used_with_nanite": bool(m_pl.get_editor_property("used_with_nanite")) if m_pl else True,
        }
        world = save_utils.load_map(VILLAGE_MAP)
        if not world or not level_sub.set_current_level_by_name("L_ForestPathVillage"):
            raise RuntimeError("Cannot load L_ForestPathVillage in fast flowers mode")
        actors = level.actor_list()
        region = next(a for a in actors if isinstance(a, u.ForestVillageRegion) and a.get_path_name().startswith(VILLAGE_MAP + "."))
        g_meshes, g_mats, _ = pick_streaming_grass_slots(catalog)
        if not region.install_plains_grass_cover(
            str(ter_dir / "plains_grass.u8"), g_meshes, g_mats, PG_ORIGIN_X, PG_ORIGIN_Y, PG_TX, PG_TY
        ):
            raise RuntimeError("install_plains_grass_cover failed in fast flowers mode")
        if not save_utils.save_map(world, VILLAGE_MAP):
            raise RuntimeError("Failed saving L_ForestPathVillage after fast flowers upgrade")
        audit = run_six_gate_audit(terrain_mat_rep, catalog)
        u.log(f"AUTHOR_PLAINS_R1_FAST_FLOWERS_COMPLETE: {json.dumps(audit)}")
        return

    if os.environ.get("FPS_PLAINS_FAST_MEADOW_SEAM") == "1" and cat_path.is_file():
        # Rapid bridge-exit meadow & far-grass update: refreshes T_ContinuousMeadowField, T_PlainsField,
        # M_PlainsMeadowTile, M_ForestRiverTile, M_PlainsFarGrassCard, plains_grass.u8 & PlainsLandscape + 6-gate audit!
        catalog = json.loads(cat_path.read_text(encoding="utf-8"))
        reimport_cm_field(ter_dir / "T_ContinuousMeadowField.png")
        atlas_folder = f"{PL_BASE}/MeadowAtlas"
        field_tex = pl_import.import_tex(ter_dir / "T_PlainsField.png", atlas_folder, "T_PlainsField", "BC7", False, 1024, clamp=True)
        pond_field_tex = u.load_asset(f"{atlas_folder}/T_PlainsPondField")
        atlas_col = u.load_asset(f"{atlas_folder}/T_PlainsAtlas_Color")
        atlas_nrm = u.load_asset(f"{atlas_folder}/T_PlainsAtlas_Normal")
        atlas_arh = u.load_asset(f"{atlas_folder}/T_PlainsAtlas_ARH")
        mi_terrain, terrain_mat_rep = pl_import.build_plains_meadow_terrain_material(atlas_col, atlas_nrm, atlas_arh, field_tex, pond_field_tex)
        # Recompile M_PlainsFarGrassCard cleanly with updated bridge-funnel UV, root AO & wet darkening!
        t_fg = u.load_asset(f"{PL_BASE}/FarGrass/T_PlainsFarGrassStrip_BO")
        pl_import.build_far_grass_card_material(t_fg, field_tex, pond_field_tex)
        world = save_utils.load_map(VILLAGE_MAP)
        if not world or not level_sub.set_current_level_by_name("L_ForestPathVillage"):
            raise RuntimeError("Cannot load L_ForestPathVillage in fast meadow-seam mode")
        actors = level.actor_list()
        region = next(a for a in actors if isinstance(a, u.ForestVillageRegion) and a.get_path_name().startswith(VILLAGE_MAP + "."))
        mi_river, _ = rl_author.build_river_tile_material()
        if mi_river:
            region.set_river_surface(mi_river)
        g_meshes, g_mats, _ = pick_streaming_grass_slots(catalog)
        if not region.install_plains_grass_cover(
            str(ter_dir / "plains_grass.u8"), g_meshes, g_mats, PG_ORIGIN_X, PG_ORIGIN_Y, PG_TX, PG_TY
        ):
            raise RuntimeError("install_plains_grass_cover failed")
        templates = [
            c for a in actors
            if isinstance(a, u.PCGVolume) and "/L_ForestPathForest." in a.get_path_name()
            for c in a.get_components_by_class(u.InstancedStaticMeshComponent)
        ]
        if not region.bake_vegetation(str(pl_dir / "planting.bin"), templates, "PlainsLandscape"):
            raise RuntimeError("Failed baking updated PlainsLandscape")
        if not save_utils.save_map(world, VILLAGE_MAP):
            raise RuntimeError("Failed saving L_ForestPathVillage before HISM perf pass")
        perf_r48b.optimize_hills_and_road_hisms()
        world = save_utils.load_map(VILLAGE_MAP)
        if not level_sub.set_current_level_by_name("L_ForestPathVillage"):
            raise RuntimeError("Cannot select L_ForestPathVillage after R48b pass")
        actors = level.actor_list()
        region = next(a for a in actors if isinstance(a, u.ForestVillageRegion) and a.get_path_name().startswith(VILLAGE_MAP + "."))
        perf_rep = tune_plains_hism_perf(region)
        u.log(f"[PL-PERF] Tuned HISM perf (fast meadow seam): {json.dumps(perf_rep)}")
        if not save_utils.save_map(world, VILLAGE_MAP):
            raise RuntimeError("Failed saving L_ForestPathVillage after fast meadow seam update")
        audit = run_six_gate_audit(terrain_mat_rep, catalog)
        u.log(f"AUTHOR_PLAINS_R1_COMPLETE: {json.dumps(audit)}")
        return

    if os.environ.get("FPS_PLAINS_FAST_PCG_ONLY") == "1" and cat_path.is_file():
        catalog = json.loads(cat_path.read_text(encoding="utf-8"))
        m_pl = u.load_asset(f"{PL_BASE}/M_PlainsMeadowTile")
        terrain_mat_rep = {
            "material": f"{PL_BASE}/M_PlainsMeadowTile",
            "enable_tessellation": bool(m_pl.get_editor_property("enable_tessellation")) if m_pl else False,
            "used_with_nanite": bool(m_pl.get_editor_property("used_with_nanite")) if m_pl else True,
        }
        world = save_utils.load_map(VILLAGE_MAP)
        if not world or not level_sub.set_current_level_by_name("L_ForestPathVillage"):
            raise RuntimeError("Cannot load L_ForestPathVillage in fast PCG mode")
        actors = level.actor_list()
        region = next(a for a in actors if isinstance(a, u.ForestVillageRegion) and a.get_path_name().startswith(VILLAGE_MAP + "."))
        templates = [
            c for a in actors
            if isinstance(a, u.PCGVolume) and "/L_ForestPathForest." in a.get_path_name()
            for c in a.get_components_by_class(u.InstancedStaticMeshComponent)
        ]
        if not region.bake_vegetation(str(pl_dir / "planting.bin"), templates, "PlainsLandscape"):
            raise RuntimeError("Failed baking updated PlainsLandscape")
        if not save_utils.save_map(world, VILLAGE_MAP):
            raise RuntimeError("Failed saving L_ForestPathVillage before HISM perf pass")
        perf_r48b.optimize_hills_and_road_hisms()
        world = save_utils.load_map(VILLAGE_MAP)
        if not level_sub.set_current_level_by_name("L_ForestPathVillage"):
            raise RuntimeError("Cannot select L_ForestPathVillage after R48b pass")
        actors = level.actor_list()
        region = next(a for a in actors if isinstance(a, u.ForestVillageRegion) and a.get_path_name().startswith(VILLAGE_MAP + "."))
        perf_rep = tune_plains_hism_perf(region)
        u.log(f"[PL-PERF] Tuned HISM perf (fast PCG): {json.dumps(perf_rep)}")
        if not u.HillsNavigationSystem.install_on_map(world):
            raise RuntimeError("HillsNavigationSystem.install_on_map failed")
        if not save_utils.save_map(world, VILLAGE_MAP):
            raise RuntimeError("Failed saving L_ForestPathVillage after fast PCG update")
        audit = run_six_gate_audit(terrain_mat_rep, catalog)
        u.log(f"AUTHOR_PLAINS_R1_COMPLETE: {json.dumps(audit)}")
        return

    # 2) Re-import T_ContinuousMeadowField, ALL 4 expanded (768x936) R48 Forest Road fields,
    #    and recompile MF_TrailDirt + M_ForestReferenceMesh + M_ForestVillageLandscape BEFORE cloning M_ForestRiverTile & M_PlainsMeadowTile!
    reimport_cm_field(ter_dir / "T_ContinuousMeadowField.png")
    rm_dir = PL_SRC / "RoadMix"
    if (rm_dir / "T_RoadWearField.png").is_file():
        k = u.TextureCompressionSettings
        def reimp_road_field(png_p, folder, name, comp, no_mips=False, bilin=False, never_str=False):
            if not png_p.is_file():
                return
            t = u.AssetImportTask()
            t.filename = str(png_p)
            t.destination_path = folder
            t.destination_name = name
            t.replace_existing = True
            t.automated = True
            asset_tools.import_asset_tasks([t])
            tx = u.load_asset(f"{folder}/{name}")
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
            save_asset(tx)
            u.log(f"[PL-ROAD-TEX] Updated {folder}/{name} (768x936 unified Forest->Plains road)")
        reimp_road_field(rm_dir / "T_RoadWearField.png", f"{REF_BASE}/GateRoad", "T_RoadWearField", k.TC_BC7)
        reimp_road_field(rm_dir / "T_RoadMixField.png", f"{REF_BASE}/GateRoad/RoadMix", "T_RoadMixField",
                         k.TC_VECTOR_DISPLACEMENTMAP, no_mips=True, bilin=True, never_str=True)
        reimp_road_field(rm_dir / "T_TrackFrames.png", f"{REF_BASE}/GateRoad/RoadMix", "T_TrackFrames",
                         k.TC_VECTOR_DISPLACEMENTMAP, no_mips=True, bilin=True, never_str=True)
        reimp_road_field(rm_dir / "Leaves/T_ShoulderLeafField.png",
                         "/Game/ForestPathStudy/VillageRegion/WoodlandDressing/Leaves", "T_ShoulderLeafField", k.TC_GRAYSCALE)

    # Re-bind MF_TrailDirt with expanded (768x936) gate_road_surface.ush & forest_road_mix.ush!
    fn_road = u.load_asset(f"{REF_BASE}/MF_TrailDirt")
    if not isinstance(fn_road, u.MaterialFunction):
        raise RuntimeError("Missing MF_TrailDirt")
    custom_road = next(n for n in ed.get_material_function_expressions(fn_road)
                       if str(n.get_editor_property("desc")) == "R21 independent soil and moss")
    orig_soil = (TOOLS / "trail_soil.ush").read_text(encoding="utf-8-sig")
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
    road_code = road_guard + (TOOLS / "gate_road_surface.ush").read_text(encoding="utf-8-sig") + "\n" + orig_soil.replace("return color;", blend_soil)
    road_code = road_mix.bind(fn_road, custom_road, road_code)
    custom_road.modify()
    custom_road.set_editor_property("code", road_code)
    ed.update_material_function(fn_road)
    save_asset(fn_road)
    u.log("[PL-SHADER] Rebound MF_TrailDirt with expanded (768x936) Forest->Plains road domain!")

    # Re-bind roadside_leaves.ush (768x936) + cliff_exposure on M_ForestReferenceMesh & M_ForestVillageLandscape!
    for mpath in (f"{REF_BASE}/M_ForestReferenceMesh", f"{REF_BASE}/TrailCover/M_ForestVillageLandscape"):
        m_ref = u.load_asset(mpath)
        if not isinstance(m_ref, u.Material):
            raise RuntimeError(f"Missing terrain master: {mpath}")
        nodes_r = ed.get_material_expressions(m_ref)
        shade_r = next(n for n in nodes_r if str(n.get_editor_property("desc")) == "R26 continuous ground cover")
        root_r = next(n for n in nodes_r if isinstance(n, u.MaterialExpressionMakeMaterialAttributes) and art.inputs(m_ref, n).get("BaseColor") == shade_r)
        leaves_mod.configure(m_ref, shade_r, root_r)
        m_ref.set_editor_property("enable_tessellation", False)
        m_ref.set_editor_property("used_with_nanite", True)
        errs_r = ed.recompile_material(m_ref)
        if errs_r:
            raise RuntimeError(f"{mpath} compile failed: {errs_r}")
        save_asset(m_ref)
        u.log(f"[PL-SHADER] Recompiled {mpath} (768x936 roadside leaves + unified MF_TrailDirt)")

    # 3) Refresh T_PlainsField (now covering Y in [592..1728]m!) & T_PlainsPondField, then build unified
    #    M_PlainsMeadowTile & M_ForestRiverTile (BOTH cloned from freshly updated M_ForestReferenceMesh + identical plains_meadow_blend.ush!)
    atlas_folder = f"{PL_BASE}/MeadowAtlas"
    if os.environ.get("FPS_PLAINS_FAST_UNIFY") == "1" and cat_path.is_file():
        catalog = json.loads(cat_path.read_text(encoding="utf-8"))
        field_tex = pl_import.import_tex(ter_dir / "T_PlainsField.png", atlas_folder, "T_PlainsField", "BC7", False, 1024, clamp=True)
        pond_field_tex = pl_import.import_tex(ter_dir / "T_PlainsPondField.png", atlas_folder, "T_PlainsPondField", "BC7", False, 512, clamp=True)
        atlas_col = u.load_asset(f"{atlas_folder}/T_PlainsAtlas_Color")
        atlas_nrm = u.load_asset(f"{atlas_folder}/T_PlainsAtlas_Normal")
        atlas_arh = u.load_asset(f"{atlas_folder}/T_PlainsAtlas_ARH")
        mi_terrain, terrain_mat_rep = pl_import.build_plains_meadow_terrain_material(atlas_col, atlas_nrm, atlas_arh, field_tex, pond_field_tex)
    else:
        mi_terrain, terrain_mat_rep, catalog = pl_import.import_all(PL_SRC)

    # 4) Load map & install unified Forest+Plains terrain, cleared near_grass & meadow-fine, streaming grass, and ALL PCG themes!
    world = save_utils.load_map(VILLAGE_MAP)
    if not world:
        raise RuntimeError(f"Cannot load {VILLAGE_MAP}")
    if not level_sub.set_current_level_by_name("L_ForestPathVillage"):
        raise RuntimeError("Cannot select L_ForestPathVillage")

    actors = level.actor_list()
    region = next(
        a for a in actors
        if isinstance(a, u.ForestVillageRegion) and a.get_path_name().startswith(VILLAGE_MAP + ".")
    )

    # 4A) Rebuild M_ForestRiverTile (cloning updated M_ForestReferenceMesh + IDENTICAL plains_meadow_blend.ush!) & rebake outer surface!
    mi_river, _ = rl_author.build_river_tile_material()
    if mi_river:
        region.set_river_surface(mi_river)
    if not region.bake_reference_surface(str(ter_dir), art.asset(art.ref + "/MI_ForestReference")):
        raise RuntimeError("bake_reference_surface failed")
    region.bake_map_roads(str(ter_dir))

    # 4A2) Reinstall Forest near_grass.u8 & fine continuous meadow so ALL grass growing inside Y=674..704m roadbed is cleared!
    if not region.install_grass_cover(str(ter_dir / "Grass/near_grass.u8"), True):
        raise RuntimeError("install_grass_cover failed")
    level.src = ter_dir
    fine_cnt, fine_cells = level.place_meadows(world)
    u.log(f"[PL-NEAR-GRASS] Reinstalled near_grass.u8 & meadow-fine ({fine_cnt} clumps in {fine_cells} cells) — roadbed Y=674..704m 100% cleared!")

    # 4B) Install +1024m Eastern Plains terrain expansion (64 watertight 5-UV tiles SM_PlainsGround_00_00..07_07!)
    if not region.install_plains_terrain(str(ter_dir), mi_terrain):
        raise RuntimeError("install_plains_terrain failed")

    # 4B2) Install 3 Sunlit Swale Meadow Ponds (SM_PlainsPondsWater + M_RiverPilot + runtime hydrology!)
    m_water = u.load_asset("/Game/Fluids/RiverPilot20260923/M_RiverPilot")
    if not region.install_plains_ponds(str(ter_dir), m_water):
        raise RuntimeError("install_plains_ponds failed")

    # 4C) Install streaming 15-slot high-grass & 11-species wildflower PCG (PCG_PlainsGrassNear)!
    g_meshes, g_mats, g_picks = pick_streaming_grass_slots(catalog)
    if not region.install_plains_grass_cover(
        str(ter_dir / "plains_grass.u8"),
        g_meshes, g_mats,
        PG_ORIGIN_X, PG_ORIGIN_Y, PG_TX, PG_TY,
    ):
        raise RuntimeError("install_plains_grass_cover failed")

    # 4D) Rebuild HillsLandscape, extended Forest RoadLandscape (+ R48 grounding refit across Y=704..922m!), & PlainsLandscape!
    templates = [
        c for a in actors
        if isinstance(a, u.PCGVolume) and "/L_ForestPathForest." in a.get_path_name()
        for c in a.get_components_by_class(u.InstancedStaticMeshComponent)
    ]
    if not templates:
        raise RuntimeError("Missing reference PCG templates in L_ForestPathForest")

    if not region.bake_vegetation(str(hills_dir / "planting.bin"), templates, "HillsLandscape"):
        raise RuntimeError("Failed baking updated HillsLandscape")
    if not region.bake_vegetation(str(road_dir / "planting.bin"), templates, "RoadLandscape"):
        raise RuntimeError("Failed baking extended Forest RoadLandscape")
    r48_author.R48_SRC = PL_SRC
    refit_rep = r48_author.refit_road_pcg_and_spawners(region, road_dir / "road-slot-rules.json")
    u.log(f"[PL-ROAD-PCG] Refitted extended Forest RoadLandscape PCG into Plains: {json.dumps(refit_rep)}")
    if not region.bake_vegetation(str(pl_dir / "planting.bin"), templates, "PlainsLandscape"):
        raise RuntimeError("Failed baking 4th standalone theme PlainsLandscape")

    # 4E) Enforce RIGID VSM, RT=False & WPO disable caps across ALL 4 themes + expand NavMesh bounds to full 1024x2048m!
    if not save_utils.save_map(world, VILLAGE_MAP):
        raise RuntimeError("Failed saving L_ForestPathVillage before HISM perf pass")
    perf_r48b.optimize_hills_and_road_hisms()
    world = save_utils.load_map(VILLAGE_MAP)
    if not level_sub.set_current_level_by_name("L_ForestPathVillage"):
        raise RuntimeError("Cannot select L_ForestPathVillage after R48b pass")
    actors = level.actor_list()
    region = next(a for a in actors if isinstance(a, u.ForestVillageRegion) and a.get_path_name().startswith(VILLAGE_MAP + "."))
    perf_rep = tune_plains_hism_perf(region)
    u.log(f"[PL-PERF] Tuned HISM perf: {json.dumps(perf_rep)}")
    if not u.HillsNavigationSystem.install_on_map(world):
        raise RuntimeError("HillsNavigationSystem.install_on_map failed")

    if not save_utils.save_map(world, VILLAGE_MAP):
        raise RuntimeError("Failed saving L_ForestPathVillage after Plains-R1 authoring")

    # 5) Run 6 HARD AUDIT GATES!
    audit = run_six_gate_audit(terrain_mat_rep, catalog)
    u.log(f"AUTHOR_PLAINS_R1_COMPLETE: {json.dumps(audit)}")


if __name__ == "__main__":
    main()
