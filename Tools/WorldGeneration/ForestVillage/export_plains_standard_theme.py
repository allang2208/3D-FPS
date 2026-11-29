"""Export and freeze the user-approved Plains/Grassland PCG (`PlainsLandscape` / 平原景观 / 草原景观)
as a complete, self-contained Standard Landscape Theme (`Plains-R6-Standard-v1.0`).

Writes synchronized metadata (`theme.json`, `grass-slots.json`, `theme-standard-recipe.json`) into:
  1. D:/FPS3D/FPSGAME/SourceAssets/HillsForestPathThemes/PlainsLandscape/
  2. F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/Plains-R1/Themes/PlainsLandscape/
  3. F:/FPSGAMEData/ArtProduction/HillsForestPath/StandardThemes/PlainsLandscape-v1.0/  (immutable frozen snapshot + SHA-256 manifest)
"""
import datetime
import hashlib
import json
import shutil
import sys
from pathlib import Path

PROJECT_ROOT = Path("D:/FPS3D/FPSGAME")
TOOLS_DIR = PROJECT_ROOT / "Tools/WorldGeneration/ForestVillage"
FORMAL_CONTENT = PROJECT_ROOT / "Content"
FORMAL_THEME_DIR = PROJECT_ROOT / "SourceAssets/HillsForestPathThemes/PlainsLandscape"

SRC_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/Plains-R1")
SRC_THEME_DIR = SRC_ROOT / "Themes/PlainsLandscape"
BATCH_DIR = Path("F:/FPSGAMEData/ArtProduction/HillsForestPath/Plains-R1")
SNAPSHOT_DIR = Path("F:/FPSGAMEData/ArtProduction/HillsForestPath/StandardThemes/PlainsLandscape-v1.0")

sys.path.insert(0, str(TOOLS_DIR))
import landscape_themes as themes_mod


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def build_grass_slots_spec(catalog: list) -> dict:
    """Build exact 15-slot streaming tall-grass & anti-shimmer wildflower spec matching ForestVillagePlains.cpp."""
    def find_cat(role: str, substr: str = ""):
        for r in catalog:
            if r.get("role") == role and (not substr or substr.lower() in r.get("mesh", "").lower()):
                return r
        for r in catalog:
            if r.get("role") == role:
                return r
        raise RuntimeError(f"Missing catalog item for role={role}, substr={substr}")

    raw_slots = [
        ("TallMeadowA",    "grass",  "/Game/WorldGeneration/TemperateHills/WetForest/CarpetGrass/SM_RainforestGrassTall.SM_RainforestGrassTall",       "/Game/ForestPathStudy/VillageRegion/Plains/Grass/MI_PlainsForestGrassTall.MI_PlainsForestGrassTall",           128.0, 0.54, 5400, 7800, 3600),
        ("TallMeadowB",    "grass",  "/Game/WorldGeneration/TemperateHills/WetForest/CarpetGrass/SM_RainforestGrassSpreading.SM_RainforestGrassSpreading", "/Game/ForestPathStudy/VillageRegion/Plains/Grass/MI_PlainsForestGrassSpreading.MI_PlainsForestGrassSpreading", 114.0, 0.48, 5600, 8200, 3600),
        ("LushUnderstory", "grass",  "/Game/WorldGeneration/TemperateHills/WetForest/CarpetGrass/SM_RainforestGrassLow.SM_RainforestGrassLow",         "/Game/ForestPathStudy/VillageRegion/Plains/Grass/MI_PlainsForestGrassLow.MI_PlainsForestGrassLow",             74.0,  0.46, 4200, 6200, 3000),
        ("TallPrairieMid", "grass",  "/Game/WorldGeneration/TemperateHills/WetForest/CarpetGrass/SM_RainforestGrassTall.SM_RainforestGrassTall",       "/Game/ForestPathStudy/VillageRegion/Plains/Grass/MI_PlainsForestGrassTall.MI_PlainsForestGrassTall",           136.0, 0.66, 6400, 8800, 3600),
    ]
    flower_defs = [
        ("FlGoldenrod",    "plains_fl_goldenrods",    "VarA", 130.0, 0.84, 4400, 6600, 1400, 0.85),
        ("FlButtercup",    "plains_yellow_buttercup", "",     104.0, 0.52, 3400, 5200, 1400, 0.80),
        ("FlRushDaffodil", "plains_fl_rush_daffodil", "VarC", 108.0, 0.62, 3400, 5200, 1400, 0.80),
        ("FlChamomile",    "plains_white_chamomile",  "VarA", 114.0, 0.58, 3800, 5600, 1400, 0.90),
        ("FlSeaCampion",   "plains_fl_sea_campion",   "VarA",  96.0, 0.54, 3200, 5000, 1400, 0.80),
        ("FlWindflower",   "plains_white_windflower", "VarA", 122.0, 0.76, 4000, 5800, 1400, 0.90),
        ("FlBlueLupin",    "plains_fl_blue_lupin",    "VarA", 122.0, 0.74, 4400, 6600, 1400, 0.95),
        ("FlFieldPoppy",   "plains_fl_field_poppy",   "VarA", 106.0, 0.60, 4200, 6400, 1400, 0.90),
        ("FlHerbRobert",   "plains_fl_herb_robert",   "VarA",  98.0, 0.54, 3200, 5000, 1400, 0.80),
        ("FlNativeViolet", "plains_fl_native_violet", "VarB",  86.0, 0.50, 3000, 4800, 1400, 0.70),
        ("FlWallIris",     "plains_fl_wall_iris",     "VarC", 114.0, 0.58, 4200, 6200, 1400, 0.90),
    ]

    slots = []
    for idx, (pin, kind, mesh, mat, hz, wr, sc, ec, wcap) in enumerate(raw_slots):
        slots.append({
            "slot": idx, "pin": pin, "kind": kind,
            "mesh": mesh, "material": mat,
            "target_height_cm": hz, "width_ratio": wr,
            "start_cull_cm": sc, "end_cull_cm": ec, "wpo_disable_cm": wcap,
        })
    for off, (pin, role, sub, hz, wr, sc, ec, wcap, wamp) in enumerate(flower_defs, start=4):
        rec = find_cat(role, sub)
        slots.append({
            "slot": off, "pin": pin, "kind": "wildflower", "role": role,
            "mesh": rec["mesh"], "material": rec["material"],
            "target_height_cm": hz, "width_ratio": wr,
            "start_cull_cm": sc, "end_cull_cm": ec, "wpo_disable_cm": wcap,
            "wind_amp_cm": wamp, "wind_speed_rad_s": 0.52,
            "wpo_fade_start_cm": 550.0, "wpo_fade_span_cm": 650.0,
        })

    return {
        "schema": "fpsgame.plains.grass_slots.v1",
        "standard_version": "Plains-R6-Standard-v1.0",
        "graph": "/Game/ForestPathStudy/VillageRegion/Plains/PCG_PlainsGrassNear",
        "cell_size_cm": 1600.0,
        "lattice_cols_rows": [42, 46],
        "sites_per_cell": 1932,
        "stream_in_radius_cm": 8800.0,
        "stream_out_radius_cm": 10200.0,
        "height_mult_range": [0.80, 1.32],
        "anti_shimmer_contract": {
            "master_material": "/Game/ForestPathStudy/VillageRegion/Plains/M_PlainsTallGrass",
            "wpo_graph": "pure_standard_nodes_vertex_only_WPT_EXCLUDE_ALL_SHADER_OFFSETS",
            "tangent_space_normal": False,
            "world_normal": [0.0, 0.0, 1.0],
            "specular": 0.16,
            "roughness": 0.88,
            "opacity_mask_clip_value": 0.30,
            "max_wpo_displacement_cm": 14.0,
            "per_instance_fade_amount": True,
            "samplers": 2,
            "flower_texture_standard": {
                "max_texture_size": 1024,
                "compression_settings": "TC_BC7",
                "do_scale_mips_for_alpha_coverage": True,
                "alpha_coverage_threshold": 0.34,
                "mip_gen_settings": "TMGS_SIMPLE_AVERAGE",
                "never_stream": False,
                "dropped_unused_textures": "N and ORT unbound from M_PlainsTallGrass (46 orphan flower/grass/pond N/ORT textures removed, 179.02 MB disk freed)",
            },
            "flower_lod_standard": {
                "num_lods": 3,
                "screen_sizes": [1.0, 0.32, 0.13],
                "percent_triangles": ["1.0 (or 0.65 if >5500 tris)", 0.48, 0.20],
                "wpo_bounds_extension_cm": [12.0, 12.0, 8.0],
            },
            "tsr_cvars": {
                "r.TSR.ThinGeometryDetection": 1,
                "r.TSR.ShadingRejection.Flickering.Period": 2,
                "r.TSR.RejectionAntiAliasingQuality": 2,
            },
        },
        "slots": slots,
    }


def main():
    registry_entry = themes_mod.preset("PlainsLandscape")
    prep = json.loads((SRC_ROOT / "plains-prep.json").read_text(encoding="utf-8"))
    catalog = json.loads((SRC_ROOT / "plains-asset-catalog.json").read_text(encoding="utf-8"))
    mp_deps = json.loads((BATCH_DIR / "r6-megaplant-deps.json").read_text(encoding="utf-8"))
    audit = json.loads((BATCH_DIR / "plains-r1-audit.json").read_text(encoding="utf-8"))
    if not audit.get("all_passed", False):
        raise RuntimeError("Cannot freeze standard theme: plains-r1-audit.json is not all_passed!")

    planting_bin = FORMAL_THEME_DIR / "planting.bin"
    ref_txt = FORMAL_THEME_DIR / "reference-meshes.txt"
    ref_meshes = [l.strip() for l in ref_txt.read_text(encoding="utf-8").splitlines() if l.strip()]
    n_points = planting_bin.stat().st_size // 20
    planting_sha256 = sha256_file(planting_bin)
    bk = prep["plains_pcg_breakdown"]

    oak_n = bk.get("EnglishOakCanopy", 0) + bk.get("SpecimenEnglishOak", 0)
    birch_n = bk.get("SilverBirchCanopy", 0) + bk.get("SpecimenSilverBirch", 0)
    alder_n = bk.get("FieldAlderCanopy", 0) + bk.get("SpecimenFieldAlder", 0)
    horn_n = bk.get("HornbeamAccent", 0)
    willow_n = bk.get("SwaleGoatWillow", 0) + bk.get("PondsideWillow", 0)
    trees_total = oak_n + birch_n + alder_n + horn_n + willow_n

    elder_n = bk.get("ElderBloomShrub", 0) + bk.get("SwaleElderBloom", 0) + bk.get("PondsideElderBloom", 0)
    rose_n = bk.get("BeachRoseShrub", 0) + bk.get("RoseHipShrub", 0) + bk.get("SwaleWildRose", 0) + bk.get("PondsideWildRose", 0)

    # 1) Build standard theme.json (superset of HillsLandscape & RiverLakeLandscape schemas!)
    theme_json = {
        **registry_entry,
        "theme": "PlainsLandscape",
        "points": n_points,
        "total_instances": n_points,
        "planting_sha256": planting_sha256,
        "mesh_palette_count": len(ref_meshes),
        "streaming_grass_active_tiles": int(prep["plains_grass_active_tiles"]),
        "streaming_grass_total_sites": int(prep["plains_grass_total_sites"]),
        "streaming_flower_sites": int(prep["plains_grass_flower_sites"]),
        "far_grass_patch_count": int(bk.get("FarGrassPatch", 0)),
        "tree_species_counts": {
            "EnglishOak": oak_n,
            "SilverBirch": birch_n,
            "FieldAlder": alder_n,
            "Hornbeam": horn_n,
            "Willow": willow_n,
            "total": trees_total,
        },
        "flowering_shrub_counts": {
            "ElderBloom": elder_n,
            "WildRoseAndBeachRose": rose_n,
            "total": elder_n + rose_n,
        },
        "meadow_ponds": prep["meadow_ponds"],
        "counts_by_group": bk,
        "reference_meshes": ref_meshes,
        "frozen_at": datetime.datetime.now().isoformat(timespec="seconds"),
    }

    # 2) Build grass-slots.json
    grass_slots = build_grass_slots_spec(catalog)

    # 3) Build portable cross-map theme-standard-recipe.json
    recipe = {
        "schema": "fpsgame.landscape_theme.standard_recipe.v1",
        "id": "PlainsLandscape",
        "name": "平原景观",
        "aliases": registry_entry["aliases"],
        "standard_version": "Plains-R6-Standard-v1.0",
        "approved_at": "2026-11-29",
        "pie_verified": True,
        "visual_style": "Chlorophyll Engine high-meadow rolling plains: 0-1,080 m continuous grass sea, 11 anti-shimmer wildflower species, broad-crown oak/birch/alder/willow copses, white elderberry & pink rose woodland skirts, and 3 wadeable mirror meadow ponds.",
        "required_ue_roots": [
            "/Game/ForestPathStudy/VillageRegion/Themes/PCG_PlainsLandscape",
            "/Game/ForestPathStudy/VillageRegion/Themes/Plains",
            "/Game/ForestPathStudy/VillageRegion/Plains",
            "/Game/Megaplant_Library (93-asset dependency closure listed in r6-megaplant-deps.json)",
            "/Game/WorldGeneration/TemperateHills/WetForest/CarpetGrass (resident 4-LOD SM_RainforestGrass{Low,Spreading,Tall})",
            "/Game/Fluids/RiverPilot20260923/M_RiverPilot (pond water optics)",
        ],
        "composition_layers": {
            "1_terrain_and_ecotone": {
                "material": "/Game/ForestPathStudy/VillageRegion/Plains/M_PlainsMeadowTile",
                "shared_hlsl": "Tools/WorldGeneration/ForestVillage/plains_meadow_blend.ush",
                "bridge_gateway_funnel": "bridgePull = -112 * exp(-((x - 52) / 175)^2), eastRamp = smoothstep(594, 622, y)",
                "enable_tessellation": False,
                "tile_seam_apron": "tangent-plane outward overlap (-3.5 cm) -> 0 cm gap, 0 Nanite edge crease",
            },
            "2_near_mid_streaming_grass_and_flowers": {
                "graph": "/Game/ForestPathStudy/VillageRegion/Plains/PCG_PlainsGrassNear",
                "slots_spec": "grass-slots.json",
                "range_m": [0, 88],
                "grass_slots": "0..3 (SM_RainforestGrass elevated 74-180 cm, +0 MB extra VRAM)",
                "flower_slots": "4..14 (11 Quixel wildflowers, 1024 px BC7 alpha-cov mips, 3 LODs, pure-node calm WPO <=0.95 cm, WpoCap=14 m)",
            },
            "3_far_horizon_grass_domes": {
                "mesh": "/Game/ForestPathStudy/VillageRegion/Plains/FarGrass/SM_PlainsFarGrassPatch",
                "material": "/Game/ForestPathStudy/VillageRegion/Plains/M_PlainsFarGrassCard",
                "range_m": [48, 1080],
                "count": int(bk.get("FarGrassPatch", 0)),
                "gpu_flags": "CastShadow=False, WPO=0, VisibleInRayTracing=False, AffectDistanceField=False, AffectDynamicIndirect=False, ReceivesDecals=False",
            },
            "4_clustered_broadleaf_groves_and_flowering_skirts": {
                "trees_graph": "/Game/ForestPathStudy/VillageRegion/Themes/Plains/PCG_Trees",
                "shrubs_graph": "/Game/ForestPathStudy/VillageRegion/Themes/Plains/PCG_Shrubs",
                "tree_ratios_pct": {
                    "EnglishOak": round(oak_n * 100.0 / max(1, trees_total), 1),
                    "SilverBirch": round(birch_n * 100.0 / max(1, trees_total), 1),
                    "FieldAlder": round(alder_n * 100.0 / max(1, trees_total), 1),
                    "Hornbeam": round(horn_n * 100.0 / max(1, trees_total), 1),
                    "Willow": round(willow_n * 100.0 / max(1, trees_total), 1),
                },
                "flowering_shrub_count": elder_n + rose_n,
                "tree_cull_m": [960, 1200],
                "shrub_cull_m": [260, 380],
                "vsm_rule": "ShadowCacheInvalidationBehavior=RIGID, VisibleInRayTracing=False, WpoCap=35m(trees)/22m(shrubs)",
            },
            "5_meadow_ponds_and_wetland": {
                "wetland_graph": "/Game/ForestPathStudy/VillageRegion/Themes/Plains/PCG_Wetland",
                "water_mesh": "/Game/ForestPathStudy/VillageRegion/Plains/SM_PlainsPondsWater",
                "depth_range_m": [0.60, 1.27],
                "open_wading_shore_pct": 60,
                "plants": ["WaterLily Carolana/Rembrandt", "Arrowhead", "Marshcress", "GiantReed", "ReedGrass", "SwampGrass", "SwordSedge", "PondsideWillow"],
            },
            "6_outcrop_rocks": {
                "rocks_graph": "/Game/ForestPathStudy/VillageRegion/Themes/Plains/PCG_Rocks",
                "count": int(bk.get("SlopeOutcropRock", 0)),
                "members": ["Granite Rock (Nanite)", "Lichen Rock (Nanite)"],
            },
        },
        "rebuild_and_reuse_commands": {
            "verify_theme_cli": "python -c \"import sys; sys.path.insert(0, 'D:/FPS3D/FPSGAME/Tools/WorldGeneration/ForestVillage'); import landscape_themes as t; print(t.verify('平原景观'))\"",
            "rebuild_pcg_only_in_ue": "import landscape_themes as themes; themes.build('平原景观')",
            "fast_flowers_refresh": "FPS_PLAINS_FAST_FLOWERS=1 FPS_PLAINS_SKIP_PREP=1 author_plains_r1.py",
            "fast_meadow_seam_refresh": "FPS_PLAINS_FAST_MEADOW_SEAM=1 author_plains_r1.py",
            "full_pipeline_rebuild": "prepare_plains_r1.py -> author_plains_r1.py -> capture_plains_r1.py -> publish_plains_r1.py -> export_plains_standard_theme.py",
        },
        "multiplayer_and_cook_contract": {
            "build_cs_hashed_dirs": [
                "Content/ForestPathStudy/VillageRegion/Plains",
                "Content/ForestPathStudy/VillageRegion/Themes/Plains",
                "Content/Megaplant_Library/Tree_English_Oak",
                "Content/Megaplant_Library/Tree_Silver_Birch",
                "Content/Megaplant_Library/Tree_Goat_Willow",
                "Content/Megaplant_Library/Shrub_Beach_Rose",
            ],
            "megaplant_closure_count": len(mp_deps),
            "navmesh_bounds_max_y_cm": 172800.0,
        },
    }

    # Write into both formal & production source theme directories
    for target_dir in (FORMAL_THEME_DIR, SRC_THEME_DIR):
        target_dir.mkdir(parents=True, exist_ok=True)
        (target_dir / "theme.id").write_text("PlainsLandscape\n", encoding="ascii")
        (target_dir / "theme.json").write_text(json.dumps(theme_json, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        (target_dir / "grass-slots.json").write_text(json.dumps(grass_slots, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        (target_dir / "theme-standard-recipe.json").write_text(json.dumps(recipe, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # 4) Freeze immutable Standard Theme Snapshot + full live Content SHA-256 manifest
    snap_theme = SNAPSHOT_DIR / "PlainsLandscape"
    snap_theme.mkdir(parents=True, exist_ok=True)
    for fname in ("theme.id", "theme.json", "grass-slots.json", "theme-standard-recipe.json", "planting.bin", "reference-meshes.txt"):
        shutil.copy2(FORMAL_THEME_DIR / fname, snap_theme / fname)
    for extra in (
        SRC_ROOT / "plains-asset-catalog.json",
        SRC_ROOT / "plains-prep.json",
        BATCH_DIR / "r6-megaplant-deps.json",
        BATCH_DIR / "plains-r1-audit.json",
        BATCH_DIR / "published.json",
    ):
        if extra.is_file():
            shutil.copy2(extra, SNAPSHOT_DIR / extra.name)

    # Compute exact SHA-256 manifest across all formal Content assets owned by PlainsLandscape
    tracked_rel = set()
    tracked_rel.add("ForestPathStudy/VillageRegion/Themes/PCG_PlainsLandscape.uasset")
    for sub in ("ForestPathStudy/VillageRegion/Themes/Plains", "ForestPathStudy/VillageRegion/Plains"):
        root_d = FORMAL_CONTENT / sub
        for f in root_d.rglob("*.uasset"):
            if "reviewscratch" in f.name.lower():
                continue
            tracked_rel.add(str(f.relative_to(FORMAL_CONTENT)).replace("\\", "/"))
    for rel in mp_deps:
        if (FORMAL_CONTENT / rel).is_file():
            tracked_rel.add(rel)

    manifest_files = []
    total_bytes = 0
    for rel in sorted(tracked_rel):
        fp = FORMAL_CONTENT / rel
        if not fp.is_file():
            raise FileNotFoundError(f"Missing formal asset for standard theme manifest: {fp}")
        sz = fp.stat().st_size
        total_bytes += sz
        manifest_files.append({
            "rel_path": rel,
            "package": "/Game/" + str(Path(rel).with_suffix("")).replace("\\", "/"),
            "size_bytes": sz,
            "sha256": sha256_file(fp),
        })

    content_manifest = {
        "standard_version": "Plains-R6-Standard-v1.0",
        "theme_id": "PlainsLandscape",
        "frozen_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "pie_verified": True,
        "asset_count": len(manifest_files),
        "total_bytes": total_bytes,
        "megaplant_closure_count": len(mp_deps),
        "files": manifest_files,
    }
    (SNAPSHOT_DIR / "content-sha256-manifest.json").write_text(
        json.dumps(content_manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    print(
        f"PLAINS_STANDARD_THEME_EXPORTED: version=Plains-R6-Standard-v1.0 "
        f"points={n_points} ref_meshes={len(ref_meshes)} "
        f"grass_sites={prep['plains_grass_total_sites']} tracked_uassets={len(manifest_files)} "
        f"total_mb={total_bytes / (1024 * 1024):.2f} -> {SNAPSHOT_DIR}"
    )


if __name__ == "__main__":
    main()
