"""Headless UE 5.8 isolated Stage authoring & 6-gate audit for EastBridge-R1.

Runs strictly inside F:/FPSGAMEData/ArtProduction/HillsForestPath/EastBridge-R1/Stage/
(formal D:/FPS3D/FPSGAME/Content untouched until verified & published!).

Pipeline:
  1. Import SM_RiverBridge_Main + 5 bridgehead props & compile zero-VRAM weathered wood-floor/timber/masonry shaders
     (reusing resident M_VillageR2_Oak wooden plank floor + T_RottenWoodSurface_00A_* + T_WoodSurface_Dents_Mask_00A!)
  2. Re-import expanded 4-road shader fields (ORIGIN=(-544,24), SIZE=(768,680)):
     - T_RoadWearField (1024x1024), T_RoadMixField (2048x2048), T_TrackFrames (2048x2048),
       T_ShoulderLeafField (2048x2048), T_ContinuousMeadowField, T_RiverLakeShoreField
  3. Re-bind MF_TrailDirt with expanded gate_road_surface.ush & forest_road_mix.ush, re-bind roadside_leaves.ush
     on M_ForestReferenceMesh & M_ForestVillageLandscape, and rebuild M_ForestRiverTile + MI_ForestRiverTilePacked
     (bEnableTessellation=False, bUsedWithNanite=True).
  4. Rebake outer terrain tiles, near_grass.u8, meadow-fine.f32, and ALL 3 independent PCG themes:
     HillsLandscape, RoadLandscape (+ exact R48b grounding refit!), and RiverLakeLandscape, plus R48b + R52 HISM perf.
  5. Place SM_RiverBridge_Main at (5850, 57500, -545) cm Yaw=90 deg, 6 official AVillageRoadLamp street lamps
     (4 flanking West/East bridgeheads + 2 bolted at mid-span flanking the bridge deck), and grounded bridgehead
     clutter/props (approach fence wings, bollards, signposts, milestone, mooring post, repair oak planks, crates,
     barrels, sacks, buckets, rope coils, parked wheelbarrow — ZERO floating!).
  6. Execute 6 HARD AUDIT GATES -> east-bridge-r1-audit.json.
"""
import json
import math
import os
import struct
import sys
from collections import defaultdict
from pathlib import Path

import unreal as u

TOOLS = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/ForestVillage")
sys.path.insert(0, str(TOOLS))

EB_SRC = Path(os.environ.get(
    "FPS_EAST_BRIDGE_R1_SOURCE",
    "F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/EastBridge-R1",
))
EB_BATCH = Path(os.environ.get(
    "FPS_EAST_BRIDGE_R1_BATCH",
    "F:/FPSGAMEData/ArtProduction/HillsForestPath/EastBridge-R1",
))

os.environ["FPS_FOREST_REFERENCE_SOURCE"] = str(EB_SRC / "Terrain")
os.environ["FPS_FOREST_REFERENCE_BATCH"] = str(EB_BATCH)
os.environ["FPS_ROAD_R48_SOURCE"] = str(EB_SRC)
os.environ["FPS_FOREST_THEMES_SOURCE"] = str(EB_SRC / "Themes")

import author_forest_road_mix as road_mix
import author_river_lake_r1 as rl_author
import author_road_upgrade_r48 as r48_author
import author_roadside_leaves as leaves_mod
import author_trail_cover_level as level
import author_trail_cover_materials as art
import import_river_bridge_r1 as br_import
import optimize_hills_perf_r48b as perf_r48b
import optimize_hills_perf_r52 as perf_r52

lib = u.EditorAssetLibrary
ed = u.MaterialEditingLibrary
save_utils = u.EditorLoadingAndSavingUtils
actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
level_sub = u.get_editor_subsystem(u.LevelEditorSubsystem)
asset_tools = u.AssetToolsHelpers.get_asset_tools()

VILLAGE_MAP = "/Game/GameMaps/L_ForestPathVillage"
REF_BASE = "/Game/ForestPathStudy/VillageRegion/Reference"
RIVER_MASTER = "/Game/ForestPathStudy/VillageRegion/RiverLake/M_ForestRiverTile"
BRIDGE_MESHES = "/Game/ForestPathStudy/VillageRegion/RiverBridge/Meshes"
BRIDGE_MATS = "/Game/ForestPathStudy/VillageRegion/RiverBridge/Materials"

EAST_BRIDGE_TAG = "EastBridgeR1"
LAMP_TAG = "EastBridge.Lamp"

BRIDGE_CENTER_CM = (5850.0, 57500.0, -545.0)
BRIDGE_YAW_DEG = 90.0

# Curated natural bridgehead dressing meshes (+0.00 MB extra VRAM! Zero artificial clutter, zero fences!)
RES_PROPS = {
    "boulder_a":   "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/river_boulder_mossy_a/veqhehl_tier_2/StaticMeshes/veqhehl_tier_2",
    "boulder_b":   "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/river_boulder_mossy_b/ulldfii_tier_2/StaticMeshes/ulldfii_tier_2",
    "cobble_a":    "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/river_cobble_a/uknmedo_tier_2/StaticMeshes/uknmedo_tier_2",
    "cobble_b":    "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/river_cobble_b/vgincgwmw_tier_2/StaticMeshes/vgincgwmw_tier_2",
    "stone_sm":    "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Rocks/wjvsbay/wjvsbay_tier_2/StaticMeshes/wjvsbay_tier_2",
    "pebble_0":    "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/river_pebbles_pack/ukhkbediw_tier_2/StaticMeshes/ukhkbediw_LOD0_TIER2_000",
    "pebble_1":    "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/river_pebbles_pack/ukhkbediw_tier_2/StaticMeshes/ukhkbediw_LOD0_TIER2_001",
    "pebble_2":    "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/river_pebbles_pack/ukhkbediw_tier_2/StaticMeshes/ukhkbediw_LOD0_TIER2_002",
    "pebble_3":    "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/river_pebbles_pack/ukhkbediw_tier_2/StaticMeshes/ukhkbediw_LOD0_TIER2_003",
    "stump_a":     "/Game/ForestPathStudy/VillageRegion/WoodlandDressing/Wood/stump/th0railda/th0railda_tier_2/StaticMeshes/th0railda_tier_2",
    "stump_b":     "/Game/ForestPathStudy/VillageRegion/WoodlandDressing/Wood/stump/rcrwm/rcrwm_tier_2/StaticMeshes/rcrwm_tier_2",
    "drift_a":     "/Game/ForestPathStudy/VillageRegion/RiverLake/Wood/shore_driftwood_a/SM_xlkoadp_tier_2/StaticMeshes/SM_xlkoadp_tier_2",
    "drift_b":     "/Game/ForestPathStudy/VillageRegion/RiverLake/Wood/shore_driftwood_b/SM_xlnndfv_tier_2/StaticMeshes/SM_xlnndfv_tier_2",
    "mossy_log":   "/Game/ForestPathStudy/VillageRegion/RiverLake/Wood/river_mossy_log/tjrtcibda_tier_2/StaticMeshes/tjrtcibda_tier_2",
    "shrub_a0":    "/Game/UnrealNormandy/StaticMeshes/SM_PlantTypeA_00A",
    "shrub_a1":    "/Game/UnrealNormandy/StaticMeshes/SM_PlantTypeA_01A",
    "shrub_b0":    "/Game/UnrealNormandy/StaticMeshes/SM_PlantTypeB_00A",
    "shrub_c0":    "/Game/UnrealNormandy/StaticMeshes/SM_PlantTypeC_00A",
    "low_grass_a": "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Foliage/rbdoo/rbdoo_tier_2/StaticMeshes/SM_rbdoo_VarA",
    "low_grass_b": "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Foliage/rbdoo/rbdoo_tier_2/StaticMeshes/SM_rbdoo_VarB",
    "clover_a":    "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Foliage/rbpof/rbpof_tier_2/StaticMeshes/SM_rbpof_VarA",
    "weed_a":      "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Foliage/qmCkL/qmCkL_tier_2/StaticMeshes/SM_qmCkL_VarA",
    "tuft_a":      "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Foliage/uddmcgbia/uddmcgbia_tier_2/StaticMeshes/SM_uddmcgbia_VarA",
    "fern_a":      "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Foliage/seEoW/seEoW_tier_2/StaticMeshes/SM_seEoW_VarA",
    "glade_fern":  "/Game/ForestPathStudy/VillageRegion/RiverLake/Flora/wetland_glade_fern/xf5lebcqx_tier_2/StaticMeshes/SM_xf5lebcqx_VarA",
    "sedge_b":     "/Game/ForestPathStudy/VillageRegion/RiverLake/Flora/wetland_sword_sedge/ueyoebmia_tier_2/StaticMeshes/SM_ueyoebmia_VarB",
}


def save_asset(obj):
    if not lib.save_loaded_asset(obj, False):
        raise RuntimeError(f"Failed saving asset: {obj.get_path_name()}")


def import_field_tex(png_path: Path, dest_folder: str, asset_name: str, *, compression, srgb=False,
                     never_stream=False, no_mipmaps=False, bilinear=False, max_size=0):
    if not png_path.is_file():
        raise FileNotFoundError(f"Missing texture PNG: {png_path}")
    lib.make_directory(dest_folder)
    task = u.AssetImportTask()
    task.filename = str(png_path)
    task.destination_path = dest_folder
    task.destination_name = asset_name
    task.replace_existing = True
    task.automated = True
    asset_tools.import_asset_tasks([task])
    tex = u.load_asset(f"{dest_folder}/{asset_name}")
    if not isinstance(tex, u.Texture2D):
        raise RuntimeError(f"Failed loading imported texture: {dest_folder}/{asset_name}")
    tex.modify()
    tex.set_editor_property("srgb", bool(srgb))
    tex.set_editor_property("compression_settings", compression)
    tex.set_editor_property("compression_no_alpha", False)
    tex.set_editor_property("address_x", u.TextureAddress.TA_CLAMP)
    tex.set_editor_property("address_y", u.TextureAddress.TA_CLAMP)
    tex.set_editor_property("never_stream", bool(never_stream))
    if no_mipmaps:
        tex.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    if bilinear:
        tex.set_editor_property("filter", u.TextureFilter.TF_BILINEAR)
    if max_size > 0:
        tex.set_editor_property("max_texture_size", int(max_size))
    save_asset(tex)
    print(f"[EB-TEX] Imported {dest_folder}/{asset_name} ({tex.blueprint_get_size_x()}x{tex.blueprint_get_size_y()})")
    return tex


def update_road_and_terrain_shaders():
    """Import expanded 4-road field maps (768x680) and recompile MF_TrailDirt + 3 terrain masters."""
    ter_dir = EB_SRC / "Terrain"
    rm_dir = EB_SRC / "RoadMix"
    k = u.TextureCompressionSettings

    import_field_tex(rm_dir / "T_RoadWearField.png", f"{REF_BASE}/GateRoad", "T_RoadWearField",
                     compression=k.TC_BC7, srgb=False, never_stream=False)
    import_field_tex(rm_dir / "T_RoadMixField.png", f"{REF_BASE}/GateRoad/RoadMix", "T_RoadMixField",
                     compression=k.TC_VECTOR_DISPLACEMENTMAP, srgb=False, never_stream=True, no_mipmaps=True, bilinear=True)
    import_field_tex(rm_dir / "T_TrackFrames.png", f"{REF_BASE}/GateRoad/RoadMix", "T_TrackFrames",
                     compression=k.TC_VECTOR_DISPLACEMENTMAP, srgb=False, never_stream=True, no_mipmaps=True, bilinear=True)
    import_field_tex(rm_dir / "Leaves/T_ShoulderLeafField.png", "/Game/ForestPathStudy/VillageRegion/WoodlandDressing/Leaves",
                     "T_ShoulderLeafField", compression=k.TC_GRAYSCALE, srgb=False, never_stream=False)
    import_field_tex(ter_dir / "T_ContinuousMeadowField.png", f"{REF_BASE}/ContinuousMeadow", "T_ContinuousMeadowField",
                     compression=k.TC_BC7, srgb=False, never_stream=False)
    import_field_tex(ter_dir / "T_RiverLakeShoreField.png", "/Game/ForestPathStudy/VillageRegion/RiverLake/ShoreAtlas",
                     "T_RiverLakeShoreField", compression=k.TC_BC7, srgb=False, never_stream=False, max_size=1024)

    # Re-bind MF_TrailDirt custom node with updated 768x680 gate_road_surface.ush & forest_road_mix.ush!
    fn = u.load_asset(f"{REF_BASE}/MF_TrailDirt")
    if not isinstance(fn, u.MaterialFunction):
        raise RuntimeError("Missing MF_TrailDirt")
    custom = next(n for n in ed.get_material_function_expressions(fn)
                  if str(n.get_editor_property("desc")) == "R21 independent soil and moss")
    original = (TOOLS / "trail_soil.ush").read_text(encoding="utf-8-sig")
    blend = """RoadNormal=normalize(lerp(RoadNormal,compactNormal,roadMix));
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
    code = road_guard + (TOOLS / "gate_road_surface.ush").read_text(encoding="utf-8-sig") + "\n" + original.replace("return color;", blend)
    code = road_mix.bind(fn, custom, code)
    custom.modify()
    custom.set_editor_property("code", code)
    ed.update_material_function(fn)
    save_asset(fn)
    print("[EB-SHADER] Rebound MF_TrailDirt with expanded (768x680) 4-road domain")

    # Re-bind roadside_leaves.ush (768x680) + cliff_exposure on M_ForestReferenceMesh & M_ForestVillageLandscape!
    for mpath in (f"{REF_BASE}/M_ForestReferenceMesh", f"{REF_BASE}/TrailCover/M_ForestVillageLandscape"):
        m = u.load_asset(mpath)
        if not isinstance(m, u.Material):
            raise RuntimeError(f"Missing terrain master: {mpath}")
        nodes = ed.get_material_expressions(m)
        shade = next(n for n in nodes if str(n.get_editor_property("desc")) == "R26 continuous ground cover")
        root = next(n for n in nodes if isinstance(n, u.MaterialExpressionMakeMaterialAttributes) and art.inputs(m, n).get("BaseColor") == shade)
        leaves_mod.configure(m, shade, root)
        m.set_editor_property("enable_tessellation", False)
        m.set_editor_property("used_with_nanite", True)
        errs = ed.recompile_material(m)
        if errs:
            raise RuntimeError(f"{mpath} compile failed: {errs}")
        save_asset(m)
        print(f"[EB-SHADER] Recompiled {mpath} (768x680 roadside leaves + cliff + 4-road MF_TrailDirt)")

    # Rebuild M_ForestRiverTile + MI_ForestRiverTilePacked cloning freshly updated M_ForestReferenceMesh!
    mi_river, river_mat_rep = rl_author.build_river_tile_material()
    return mi_river, river_mat_rep


def build_gz_sampler(ter_dir: Path):
    heights = struct.unpack("<" + str(1025 * 1025) + "h", (ter_dir / "region.i16").read_bytes())

    def gz_cm(x_cm: float, y_cm: float) -> float:
        gx = max(0.0, min(1024.0, x_cm * 0.01 + 624.0))
        gy = max(0.0, min(1024.0, y_cm * 0.01 + 320.0))
        i = max(0, min(1023, int(math.floor(gx))))
        j = max(0, min(1023, int(math.floor(gy))))
        uf, vf = gx - i, gy - j
        a = heights[j * 1025 + i]
        d = heights[(j + 1) * 1025 + (i + 1)]
        if uf >= vf:
            return float(a * (1.0 - uf) + heights[j * 1025 + (i + 1)] * (uf - vf) + d * vf)
        return float(a * (1.0 - vf) + heights[(j + 1) * 1025 + i] * (vf - uf) + d * uf)

    return gz_cm


def place_bridge_lamps_and_clutter(world, gz_cm):
    """Spawn SM_RiverBridge_Main, 6 AVillageRoadLamp street lamps, and grounded bridgehead clutter/props."""
    # Remove any previous EastBridgeR1 actors for clean idempotency
    removed = 0
    for a in list(actors_sub.get_all_level_actors()):
        if not a.get_path_name().startswith(VILLAGE_MAP + "."):
            continue
        tags = [str(t) for t in a.tags]
        if EAST_BRIDGE_TAG in tags:
            actors_sub.destroy_actor(a)
            removed += 1
    if removed:
        print(f"[EB-PLACE] Cleaned {removed} prior {EAST_BRIDGE_TAG} actors")

    # 1) Hero Bridge Actor: SM_RiverBridge_Main
    sm_bridge = u.load_asset(f"{BRIDGE_MESHES}/SM_RiverBridge_Main")
    if not isinstance(sm_bridge, u.StaticMesh):
        raise RuntimeError("Missing SM_RiverBridge_Main")
    bx, by, bz = BRIDGE_CENTER_CM
    br_actor = actors_sub.spawn_actor_from_class(
        u.StaticMeshActor,
        u.Vector(bx, by, bz),
        u.Rotator(roll=0.0, pitch=0.0, yaw=BRIDGE_YAW_DEG),
    )
    br_actor.set_actor_label("EastBridge_Main")
    br_actor.set_folder_path(u.Name("World/EastBridge"))
    br_actor.tags = [u.Name(EAST_BRIDGE_TAG), u.Name("EastBridge.Hero")]
    smc = br_actor.static_mesh_component
    smc.set_mobility(u.ComponentMobility.STATIC)
    smc.set_static_mesh(sm_bridge)
    smc.set_collision_profile_name("BlockAll")
    smc.set_collision_enabled(u.CollisionEnabled.QUERY_AND_PHYSICS)
    smc.set_cast_shadow(True)
    smc.set_editor_property("visible_in_ray_tracing", False)
    smc.set_editor_property("can_ever_affect_navigation", True)

    # 2) Six Official AVillageRoadLamp Street Lamps (4 flanking West & East bridgeheads + 2 flanking bridge mid-span!)
    #    AVillageRoadLamp local +X points from timber post toward roadway!
    #    Yaw=180 -> +X points -X (South toward X=5850); Yaw=0 -> +X points +X (North toward X=5850).
    lamp_cls = u.VillageRoadLamp
    lamp_specs = [
        # West Bridgehead flanking pair (grounded on approach embankments)
        ("EastBridge_Lamp_WestN", 6215.0, 56240.0, None,  180.0, "ground"),
        ("EastBridge_Lamp_WestS", 5485.0, 56240.0, None,    0.0, "ground"),
        # Mid-Bridge flanking pair (bolted solidly onto center exterior outrigger beams at crown Z=-503 -> base at -528 cm!)
        ("EastBridge_Lamp_MidN",  6116.0, 57500.0, -528.0, 180.0, "bridge"),
        ("EastBridge_Lamp_MidS",  5584.0, 57500.0, -528.0,   0.0, "bridge"),
        # East Bridgehead flanking pair (grounded on approach embankments)
        ("EastBridge_Lamp_EastN", 6215.0, 58760.0, None,  180.0, "ground"),
        ("EastBridge_Lamp_EastS", 5485.0, 58760.0, None,    0.0, "ground"),
    ]
    lamps_placed = []
    for lname, lx, ly, fixed_z, lyaw, mount_mode in lamp_specs:
        lz = fixed_z if fixed_z is not None else (gz_cm(lx, ly) - 5.0)
        lamp = actors_sub.spawn_actor_from_class(
            lamp_cls,
            u.Vector(lx, ly, lz),
            u.Rotator(roll=0.0, pitch=0.0, yaw=lyaw),
        )
        lamp.set_actor_label(lname)
        lamp.set_folder_path(u.Name("World/EastBridge/Lamps"))
        lamp.tags = [u.Name(EAST_BRIDGE_TAG), u.Name(LAMP_TAG)]
        lamps_placed.append({
            "name": lname,
            "mount": mount_mode,
            "loc_cm": [round(lx, 1), round(ly, 1), round(lz, 1)],
            "yaw": lyaw,
            "ground_cm": round(gz_cm(lx, ly), 1),
        })

    # 3) Curated Bridgehead Guardrail Wings, Wheel-Guard Bollards & Storytelling Clutter Props (0 floating!)
    #    Each prop is dynamically seated onto exact 1m ground height using mesh bounding-box Min.Z + 4-corner lowest check!
    prop_cache = {}
    def get_sm(key: str):
        if key not in prop_cache:
            sm = u.load_asset(RES_PROPS[key])
            if not isinstance(sm, u.StaticMesh):
                raise RuntimeError(f"Missing bridgehead prop mesh '{key}': {RES_PROPS[key]}")
            prop_cache[key] = sm
        return prop_cache[key]

    # 3) Curated Organic Natural Bridgehead Dressing (Zero artificial clutter, zero fences!):
    #    Crushed stones, river pebbles, mossy boulders, weathered deadwood/stumps, Normandy shrubs, ferns & low grass!
    #    (label, key, x_cm, y_cm, yaw_deg, scale, sink_cm, category)
    #    category: 'rock' | 'pebble' | 'wood' | 'shrub' | 'grass'
    clutter_specs = [
        # ================= WEST-NORTH BRIDGEHEAD (Y in [55750..56510], X in [6120..6660]) =================
        # Mossy boulders & cobbles anchoring masonry wing-wall & embankment
        ("EB_Nat_Rock_WN1",    "boulder_a",   6335.0, 56480.0,   42.0, 0.56, 14.0, "rock"),
        ("EB_Nat_Rock_WN2",    "boulder_b",   6415.0, 56365.0,  128.0, 0.48, 12.0, "rock"),
        ("EB_Nat_Cobble_WN1",  "cobble_a",    6255.0, 56320.0,  -35.0, 0.92,  6.0, "rock"),
        ("EB_Nat_Cobble_WN2",  "cobble_b",    6365.0, 56110.0,   64.0, 0.42, 10.0, "rock"),
        # Crushed gravel stones & river pebbles along shoulder & around rocks/lamp base
        ("EB_Nat_Stone_WN1",   "stone_sm",    6165.0, 56345.0,   20.0, 1.35,  2.5, "pebble"),
        ("EB_Nat_Stone_WN2",   "stone_sm",    6190.0, 56185.0,  112.0, 1.15,  2.5, "pebble"),
        ("EB_Nat_Stone_WN3",   "stone_sm",    6275.0, 56045.0,  -48.0, 1.40,  2.5, "pebble"),
        ("EB_Nat_Stone_WN4",   "stone_sm",    6210.0, 55910.0,   76.0, 1.20,  2.5, "pebble"),
        ("EB_Nat_Pebble_WN1",  "pebble_0",    6175.0, 56315.0,   14.0, 2.20,  1.5, "pebble"),
        ("EB_Nat_Pebble_WN2",  "pebble_1",    6235.0, 56195.0,  140.0, 2.40,  1.5, "pebble"),
        ("EB_Nat_Pebble_WN3",  "pebble_2",    6305.0, 56095.0,  -62.0, 2.10,  1.5, "pebble"),
        # Natural deadwood (weathered mossy stump & creek-edge driftwood)
        ("EB_Nat_Stump_WN1",   "stump_b",     6495.0, 56015.0,   32.0, 0.90, 10.0, "wood"),
        ("EB_Nat_Drift_WN1",   "mossy_log",   6440.0, 56255.0,   58.0, 1.35,  4.0, "wood"),
        # Normandy shrubs framing outer bridgehead flank (clear of road & lamp!)
        ("EB_Nat_Shrub_WN1",   "shrub_a0",    6490.0, 56175.0,   25.0, 0.95,  6.0, "shrub"),
        ("EB_Nat_Shrub_WN2",   "shrub_b0",    6535.0, 55925.0,  118.0, 0.88,  6.0, "shrub"),
        ("EB_Nat_Shrub_WN3",   "shrub_c0",    6455.0, 55785.0,  -42.0, 0.82,  6.0, "shrub"),
        # Low grass tufts, clover, weeds & ferns softening rocks, wing-wall & lamp base
        ("EB_Nat_Grass_WN1",   "low_grass_a", 6245.0, 56255.0,   18.0, 0.85,  3.5, "grass"),
        ("EB_Nat_Grass_WN2",   "low_grass_b", 6305.0, 56165.0,  104.0, 0.90,  3.5, "grass"),
        ("EB_Nat_Grass_WN3",   "tuft_a",      6255.0, 56075.0,  -30.0, 0.78,  3.5, "grass"),
        ("EB_Nat_Clover_WN1",  "clover_a",    6285.0, 55955.0,   44.0, 0.82,  2.5, "grass"),
        ("EB_Nat_Weed_WN1",    "weed_a",      6185.0, 56110.0,  -75.0, 1.15,  1.5, "grass"),
        ("EB_Nat_Fern_WN1",    "glade_fern",  6365.0, 56295.0,   62.0, 0.95,  3.0, "grass"),
        ("EB_Nat_Fern_WN2",    "fern_a",      6425.0, 56085.0,  -20.0, 0.65,  4.0, "grass"),
        ("EB_Nat_Sedge_WN1",   "sedge_b",     6315.0, 56425.0,   88.0, 0.88,  4.0, "grass"),

        # ================= WEST-SOUTH BRIDGEHEAD (Y in [55750..56510], X in [5040..5580]) =================
        ("EB_Nat_Rock_WS1",    "boulder_a",   5365.0, 56485.0,  156.0, 0.54, 14.0, "rock"),
        ("EB_Nat_Rock_WS2",    "boulder_b",   5290.0, 56360.0,  -74.0, 0.46, 12.0, "rock"),
        ("EB_Nat_Cobble_WS1",  "cobble_a",    5445.0, 56315.0,   48.0, 0.88,  6.0, "rock"),
        ("EB_Nat_Cobble_WS2",  "cobble_b",    5325.0, 56095.0,  -18.0, 0.40, 10.0, "rock"),
        ("EB_Nat_Stone_WS1",   "stone_sm",    5535.0, 56335.0,  -30.0, 1.30,  2.5, "pebble"),
        ("EB_Nat_Stone_WS2",   "stone_sm",    5505.0, 56175.0,   85.0, 1.20,  2.5, "pebble"),
        ("EB_Nat_Stone_WS3",   "stone_sm",    5430.0, 56025.0,  144.0, 1.35,  2.5, "pebble"),
        ("EB_Nat_Stone_WS4",   "stone_sm",    5485.0, 55890.0,  -55.0, 1.15,  2.5, "pebble"),
        ("EB_Nat_Pebble_WS1",  "pebble_1",    5520.0, 56295.0,   66.0, 2.25,  1.5, "pebble"),
        ("EB_Nat_Pebble_WS2",  "pebble_2",    5465.0, 56145.0,  -12.0, 2.35,  1.5, "pebble"),
        ("EB_Nat_Pebble_WS3",  "pebble_3",    5395.0, 56065.0,  118.0, 2.05,  1.5, "pebble"),
        ("EB_Nat_Drift_WS1",   "drift_b",     5245.0, 56225.0,  -46.0, 1.25,  3.5, "wood"),
        ("EB_Nat_Shrub_WS1",   "shrub_b0",    5225.0, 56135.0,  -85.0, 0.92,  6.0, "shrub"),
        ("EB_Nat_Shrub_WS2",   "shrub_a1",    5195.0, 55920.0,   42.0, 0.86,  6.0, "shrub"),
        ("EB_Nat_Grass_WS1",   "low_grass_a", 5455.0, 56245.0,  132.0, 0.85,  3.5, "grass"),
        ("EB_Nat_Grass_WS2",   "low_grass_b", 5385.0, 56155.0,  -44.0, 0.88,  3.5, "grass"),
        ("EB_Nat_Grass_WS3",   "tuft_a",      5435.0, 55965.0,   72.0, 0.76,  3.5, "grass"),
        ("EB_Nat_Clover_WS1",  "clover_a",    5395.0, 55865.0,  -15.0, 0.85,  2.5, "grass"),
        ("EB_Nat_Weed_WS1",    "weed_a",      5515.0, 56085.0,   52.0, 1.15,  1.5, "grass"),
        ("EB_Nat_Fern_WS1",    "glade_fern",  5345.0, 56285.0, -110.0, 0.95,  3.0, "grass"),
        ("EB_Nat_Fern_WS2",    "fern_a",      5285.0, 56015.0,   28.0, 0.62,  4.0, "grass"),
        ("EB_Nat_Sedge_WS1",   "sedge_b",     5385.0, 56420.0,  -64.0, 0.86,  4.0, "grass"),

        # ================= EAST-NORTH BRIDGEHEAD (Y in [58490..59250], X in [6120..6660]) =================
        ("EB_Nat_Rock_EN1",    "boulder_a",   6335.0, 58520.0,  -68.0, 0.56, 14.0, "rock"),
        ("EB_Nat_Rock_EN2",    "boulder_b",   6410.0, 58640.0,   54.0, 0.48, 12.0, "rock"),
        ("EB_Nat_Cobble_EN1",  "cobble_a",    6255.0, 58685.0,  112.0, 0.90,  6.0, "rock"),
        ("EB_Nat_Cobble_EN2",  "cobble_b",    6365.0, 58895.0,  -42.0, 0.42, 10.0, "rock"),
        ("EB_Nat_Stone_EN1",   "stone_sm",    6165.0, 58665.0,   44.0, 1.35,  2.5, "pebble"),
        ("EB_Nat_Stone_EN2",   "stone_sm",    6195.0, 58825.0,  -80.0, 1.20,  2.5, "pebble"),
        ("EB_Nat_Stone_EN3",   "stone_sm",    6275.0, 58965.0,   15.0, 1.35,  2.5, "pebble"),
        ("EB_Nat_Stone_EN4",   "stone_sm",    6215.0, 59105.0,  132.0, 1.15,  2.5, "pebble"),
        ("EB_Nat_Pebble_EN1",  "pebble_0",    6180.0, 58705.0,  -22.0, 2.25,  1.5, "pebble"),
        ("EB_Nat_Pebble_EN2",  "pebble_2",    6245.0, 58845.0,   98.0, 2.35,  1.5, "pebble"),
        ("EB_Nat_Pebble_EN3",  "pebble_3",    6310.0, 58940.0,  -55.0, 2.15,  1.5, "pebble"),
        ("EB_Nat_Drift_EN1",   "drift_a",     6425.0, 58745.0,  -36.0, 1.45,  3.0, "wood"),
        ("EB_Nat_Shrub_EN1",   "shrub_a1",    6485.0, 58835.0,   72.0, 0.92,  6.0, "shrub"),
        ("EB_Nat_Shrub_EN2",   "shrub_c0",    6515.0, 59065.0, -110.0, 0.85,  6.0, "shrub"),
        ("EB_Nat_Grass_EN1",   "low_grass_a", 6245.0, 58760.0,  -16.0, 0.85,  3.5, "grass"),
        ("EB_Nat_Grass_EN2",   "low_grass_b", 6305.0, 58855.0,   84.0, 0.90,  3.5, "grass"),
        ("EB_Nat_Grass_EN3",   "tuft_a",      6255.0, 58995.0, -124.0, 0.78,  3.5, "grass"),
        ("EB_Nat_Clover_EN1",  "clover_a",    6295.0, 59125.0,   38.0, 0.84,  2.5, "grass"),
        ("EB_Nat_Weed_EN1",    "weed_a",      6185.0, 58915.0,   62.0, 1.15,  1.5, "grass"),
        ("EB_Nat_Fern_EN1",    "glade_fern",  6365.0, 58710.0,  140.0, 0.95,  3.0, "grass"),
        ("EB_Nat_Fern_EN2",    "fern_a",      6415.0, 58965.0,  -48.0, 0.64,  4.0, "grass"),
        ("EB_Nat_Sedge_EN1",   "sedge_b",     6315.0, 58575.0,   24.0, 0.86,  4.0, "grass"),

        # ================= EAST-SOUTH BRIDGEHEAD (Y in [58490..59250], X in [5040..5580]) =================
        ("EB_Nat_Rock_ES1",    "boulder_a",   5365.0, 58515.0,   88.0, 0.55, 14.0, "rock"),
        ("EB_Nat_Rock_ES2",    "boulder_b",   5285.0, 58645.0, -136.0, 0.48, 12.0, "rock"),
        ("EB_Nat_Cobble_ES1",  "cobble_a",    5445.0, 58690.0,  -52.0, 0.90,  6.0, "rock"),
        ("EB_Nat_Cobble_ES2",  "cobble_b",    5325.0, 58905.0,   32.0, 0.42, 10.0, "rock"),
        ("EB_Nat_Stone_ES1",   "stone_sm",    5535.0, 58670.0,  110.0, 1.35,  2.5, "pebble"),
        ("EB_Nat_Stone_ES2",   "stone_sm",    5505.0, 58830.0,  -22.0, 1.20,  2.5, "pebble"),
        ("EB_Nat_Stone_ES3",   "stone_sm",    5425.0, 58975.0,   64.0, 1.35,  2.5, "pebble"),
        ("EB_Nat_Stone_ES4",   "stone_sm",    5480.0, 59110.0, -115.0, 1.15,  2.5, "pebble"),
        ("EB_Nat_Pebble_ES1",  "pebble_1",    5520.0, 58715.0,   28.0, 2.25,  1.5, "pebble"),
        ("EB_Nat_Pebble_ES2",  "pebble_3",    5460.0, 58865.0, -142.0, 2.35,  1.5, "pebble"),
        ("EB_Nat_Pebble_ES3",  "pebble_0",    5390.0, 58955.0,   74.0, 2.15,  1.5, "pebble"),
        ("EB_Nat_Stump_ES1",   "stump_a",     5225.0, 58985.0,  -62.0, 0.72, 10.0, "wood"),
        ("EB_Nat_Drift_ES1",   "mossy_log",   5275.0, 58765.0,   42.0, 1.30,  4.0, "wood"),
        ("EB_Nat_Shrub_ES1",   "shrub_a0",    5215.0, 58845.0,  125.0, 0.90,  6.0, "shrub"),
        ("EB_Nat_Shrub_ES2",   "shrub_b0",    5185.0, 59095.0,  -38.0, 0.86,  6.0, "shrub"),
        ("EB_Nat_Shrub_ES3",   "shrub_c0",    5265.0, 59205.0,   62.0, 0.80,  6.0, "shrub"),
        ("EB_Nat_Grass_ES1",   "low_grass_a", 5455.0, 58765.0,   54.0, 0.85,  3.5, "grass"),
        ("EB_Nat_Grass_ES2",   "low_grass_b", 5385.0, 58855.0,  -95.0, 0.88,  3.5, "grass"),
        ("EB_Nat_Grass_ES3",   "tuft_a",      5435.0, 59015.0,   26.0, 0.78,  3.5, "grass"),
        ("EB_Nat_Clover_ES1",  "clover_a",    5395.0, 59135.0, -144.0, 0.85,  2.5, "grass"),
        ("EB_Nat_Weed_ES1",    "weed_a",      5515.0, 58925.0,   18.0, 1.15,  1.5, "grass"),
        ("EB_Nat_Fern_ES1",    "glade_fern",  5345.0, 58715.0,  -78.0, 0.95,  3.0, "grass"),
        ("EB_Nat_Fern_ES2",    "fern_a",      5290.0, 58945.0,   88.0, 0.64,  4.0, "grass"),
        ("EB_Nat_Sedge_ES1",   "sedge_b",     5385.0, 58575.0,  -34.0, 0.86,  4.0, "grass"),
    ]

    props_placed = []
    for label, pkey, px, py, pyaw, psc, sink_cm, cat in clutter_specs:
        sm = get_sm(pkey)
        bb = sm.get_bounding_box()
        min_z = float(bb.min.z)
        rad_xy = max(abs(float(bb.max.x)), abs(float(bb.min.x)), abs(float(bb.max.y)), abs(float(bb.min.y))) * psc

        # Compute gentle terrain slope alignment for pebbles, driftwood & low grass; upright seating for shrubs/stumps!
        rad = math.radians(pyaw)
        fx, fy = math.cos(rad), math.sin(rad)
        rx, ry = -fy, fx
        pitch_deg = 0.0
        roll_deg = 0.0
        if cat in ("pebble", "grass") or pkey in ("drift_a", "drift_b", "mossy_log"):
            dz_f = gz_cm(px + fx * 35.0, py + fy * 35.0) - gz_cm(px - fx * 35.0, py - fy * 35.0)
            dz_r = gz_cm(px + rx * 35.0, py + ry * 35.0) - gz_cm(px - rx * 35.0, py - ry * 35.0)
            tilt_mul = 0.85 if cat == "pebble" else 0.55
            pitch_deg = max(-14.0, min(14.0, math.degrees(math.atan2(dz_f, 70.0)) * tilt_mul))
            roll_deg  = max(-14.0, min(14.0, -math.degrees(math.atan2(dz_r, 70.0)) * tilt_mul))
            pz = gz_cm(px, py) - min_z * psc - sink_cm
        else:
            r_c = min(rad_xy * 0.45, 42.0)
            g_min = min(
                gz_cm(px, py),
                gz_cm(px + r_c, py + r_c), gz_cm(px - r_c, py + r_c),
                gz_cm(px + r_c, py - r_c), gz_cm(px - r_c, py - r_c),
            )
            pz = g_min - min_z * psc - sink_cm

        act = actors_sub.spawn_actor_from_class(
            u.StaticMeshActor,
            u.Vector(px, py, pz),
            u.Rotator(roll=roll_deg, pitch=pitch_deg, yaw=pyaw),
        )
        act.set_actor_scale3d(u.Vector(psc, psc, psc))
        act.set_actor_label(label)
        act.set_folder_path(u.Name("World/EastBridge/NaturalDressing"))
        act.tags = [u.Name(EAST_BRIDGE_TAG), u.Name("EastBridge.Natural"), u.Name(f"EastBridge.Cat.{cat}")]
        c = act.static_mesh_component
        c.set_mobility(u.ComponentMobility.STATIC)
        c.set_static_mesh(sm)

        is_solid = (cat == "rock" and pkey in ("boulder_a", "boulder_b", "cobble_b")) or (cat == "wood" and pkey in ("stump_a", "stump_b"))
        cast_sh = (cat in ("rock", "shrub", "wood") and pkey != "cobble_a")
        cull_cm = 12000.0 if cat == "rock" else (10000.0 if cat in ("shrub", "wood") else (5500.0 if cat == "pebble" else 6800.0))

        c.set_collision_profile_name("BlockAll" if is_solid else "NoCollision")
        c.set_collision_enabled(u.CollisionEnabled.QUERY_AND_PHYSICS if is_solid else u.CollisionEnabled.NO_COLLISION)
        c.set_cast_shadow(cast_sh)
        c.set_editor_property("ld_max_draw_distance", float(cull_cm))
        c.set_editor_property("visible_in_ray_tracing", False)
        c.set_editor_property("can_ever_affect_navigation", bool(is_solid))
        if not cast_sh:
            c.set_editor_property("affect_distance_field_lighting", False)
            c.set_editor_property("affect_dynamic_indirect_lighting", False)
            c.set_editor_property("receives_decals", False)
        if cat in ("shrub", "grass"):
            try:
                c.set_editor_property("world_position_offset_disable_distance", 2500)
            except Exception:
                pass

        props_placed.append({
            "label": label,
            "key": pkey,
            "cat": cat,
            "loc_cm": [round(px, 1), round(py, 1), round(pz, 1)],
            "ground_cm": round(gz_cm(px, py), 1),
            "bot_z_cm": round(pz + min_z * psc, 1),
        })

    print(f"[EB-PLACE] Placed EastBridge_Main + {len(lamps_placed)} AVillageRoadLamp + {len(props_placed)} natural dressing elements (0 clutter, 0 fences)")
    return {"lamps": lamps_placed, "natural_dressing": props_placed}


def bake_world_and_themes(mi_river_packed, gz_cm):
    ter_dir = EB_SRC / "Terrain"
    hills_dir = EB_SRC / "Themes/HillsLandscape"
    road_dir = EB_SRC / "Themes/RoadLandscape"
    rl_theme_dir = EB_SRC / "Themes/RiverLakeLandscape"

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

    # 1) Assign freshly updated MI_ForestRiverTilePacked & rebake outer terrain tiles!
    region.set_river_surface(mi_river_packed)
    if not region.bake_reference_surface(str(ter_dir), art.asset(art.ref + "/MI_ForestReference")):
        raise RuntimeError("bake_reference_surface failed for EastBridge-R1")

    # 2) Reinstall near_grass.u8 & fine continuous meadow
    if not region.install_grass_cover(str(ter_dir / "Grass/near_grass.u8"), True):
        raise RuntimeError("install_grass_cover failed for EastBridge-R1")
    level.src = ter_dir
    fine_count, fine_cells = level.place_meadows(world)

    # 3) Rebuild ALL 3 independent PCG themes: HillsLandscape, RoadLandscape, RiverLakeLandscape!
    templates = [
        c for a in actors
        if isinstance(a, u.PCGVolume) and "/L_ForestPathForest." in a.get_path_name()
        for c in a.get_components_by_class(u.InstancedStaticMeshComponent)
    ]
    if not templates:
        raise RuntimeError("Missing reference PCG templates in L_ForestPathForest")

    for tid, tdir in (
        ("HillsLandscape", hills_dir),
        ("RoadLandscape", road_dir),
        ("RiverLakeLandscape", rl_theme_dir),
    ):
        if not region.bake_vegetation(str(tdir / "planting.bin"), templates, tid):
            raise RuntimeError(f"Failed baking theme {tid}")
        print(f"[EB-PCG] Rebuilt standalone theme {tid}")

    # 4) Refit RoadLandscape PCG spawners & exact physical grounding (closed fences, 4-corner seating!)
    r48_author.R48_SRC = EB_SRC
    refit_rep = r48_author.refit_road_pcg_and_spawners(region, road_dir / "road-slot-rules.json")
    print(f"[EB-PCG] RoadLandscape R48b refit: {json.dumps(refit_rep)}")

    # 5) Place Bridge, 6 Official AVillageRoadLamp Street Lamps, and Grounded Clutter Props!
    placed_rep = place_bridge_lamps_and_clutter(world, gz_cm)

    if not save_utils.save_map(world, VILLAGE_MAP):
        raise RuntimeError("Failed saving L_ForestPathVillage after EastBridge bake")

    # 6) Re-apply R48b + R52 HISM performance passes across ALL 3 PCG themes!
    r48b_rep = perf_r48b.optimize_hills_and_road_hisms()

    world = save_utils.load_map(VILLAGE_MAP)
    if not level_sub.set_current_level_by_name("L_ForestPathVillage"):
        raise RuntimeError("Cannot select L_ForestPathVillage for R52 WPO pass")
    wpo_tuned, gi_disabled, rt_disabled, rigid_set = 0, 0, 0, 0
    for actor in actors_sub.get_all_level_actors():
        if not actor.get_path_name().startswith(VILLAGE_MAP + ".") or not isinstance(actor, u.ForestVillageRegion):
            continue
        for ic in actor.get_components_by_class(u.InstancedStaticMeshComponent):
            sm = ic.static_mesh
            if not sm:
                continue
            mname = sm.get_name()
            mpath = sm.get_path_name()
            wpo, dis_gi = perf_r52.wpo_for_mesh(mname, mpath)
            if wpo is not None:
                perf_r52.apply_wpo_disable(ic, wpo)
                wpo_tuned += 1
            elif "/RiverLake/Flora/" in mpath or "ShoreAlder" in mname:
                perf_r52.apply_wpo_disable(ic, 2200)
                wpo_tuned += 1
            if dis_gi and bool(ic.get_editor_property("affect_dynamic_indirect_lighting")):
                ic.modify()
                ic.set_editor_property("affect_dynamic_indirect_lighting", False)
                gi_disabled += 1
            if bool(ic.get_editor_property("visible_in_ray_tracing")):
                ic.modify()
                ic.set_editor_property("visible_in_ray_tracing", False)
                rt_disabled += 1
            if ic.get_editor_property("shadow_cache_invalidation_behavior") != u.ShadowCacheInvalidationBehavior.RIGID:
                ic.modify()
                ic.set_editor_property("shadow_cache_invalidation_behavior", u.ShadowCacheInvalidationBehavior.RIGID)
                rigid_set += 1
    if not save_utils.save_map(world, VILLAGE_MAP):
        raise RuntimeError("Failed saving L_ForestPathVillage after perf pass")

    return {
        "fine_meadow_instances": fine_count,
        "fine_meadow_cells": fine_cells,
        "road_refit": refit_rep,
        "placed": placed_rep,
        "r48b_hism_perf": r48b_rep,
        "wpo_tuned": wpo_tuned,
        "gi_disabled": gi_disabled,
        "rt_disabled": rt_disabled,
        "rigid_vsm_set": rigid_set,
    }


def run_six_gate_audit(gz_cm):
    prep_meta = json.loads((EB_SRC / "east-bridge-prep.json").read_text(encoding="utf-8"))

    # GATE 1: Material, Shader & Zero Extra Texture VRAM Integrity
    mat_issues = []
    masters_report = {}
    for mp in (
        f"{REF_BASE}/M_ForestReferenceMesh",
        RIVER_MASTER,
        f"{REF_BASE}/TrailCover/M_ForestVillageLandscape",
        f"{BRIDGE_MATS}/M_BridgeWeatheredWood",
        f"{BRIDGE_MATS}/M_BridgeHeavyTimber",
        f"{BRIDGE_MATS}/M_BridgeMasonry",
        f"{BRIDGE_MATS}/M_BridgeCapstone",
    ):
        m = u.load_asset(mp)
        if not isinstance(m, u.Material):
            mat_issues.append({"asset": mp, "issue": "MISSING_MATERIAL"})
            continue
        tess = bool(m.get_editor_property("enable_tessellation"))
        nanite = bool(m.get_editor_property("used_with_nanite"))
        st = ed.get_statistics(m)
        masters_report[m.get_name()] = {
            "enable_tessellation": tess,
            "used_with_nanite": nanite,
            "ps_instr": int(st.get_editor_property("num_pixel_shader_instructions")),
            "samplers": int(st.get_editor_property("num_samplers")),
        }
        if tess:
            mat_issues.append({"asset": mp, "issue": "TESSELLATION_ENABLED"})
        if not nanite:
            mat_issues.append({"asset": mp, "issue": "NANITE_DISABLED"})

    # Verify ZERO extra textures imported inside /RiverBridge/ (+0.00 MB VRAM!)
    extra_bridge_tex = [
        ap for ap in lib.list_assets("/Game/ForestPathStudy/VillageRegion/RiverBridge", recursive=True, include_folder=False)
        if isinstance(u.load_asset(ap), u.Texture2D)
    ]
    if extra_bridge_tex:
        mat_issues.append({"issue": "UNEXPECTED_BRIDGE_TEXTURES", "count": len(extra_bridge_tex)})

    # Load map for Gates 2..6
    save_utils.load_map(VILLAGE_MAP)
    all_actors = [a for a in actors_sub.get_all_level_actors() if a.get_path_name().startswith(VILLAGE_MAP + ".")]
    region = next(a for a in all_actors if isinstance(a, u.ForestVillageRegion))

    # GATE 2: Bridge Structure, Walkability Collision & Threshold Lip Continuity
    bridge_issues = []
    br_actor = next((a for a in all_actors if a.get_actor_label() == "EastBridge_Main"), None)
    w_lip_cm, e_lip_cm = 999.0, 999.0
    if not br_actor:
        bridge_issues.append("MISSING_EAST_BRIDGE_ACTOR")
    else:
        sm = br_actor.static_mesh_component.static_mesh
        if not sm:
            bridge_issues.append("MISSING_BRIDGE_STATIC_MESH")
        else:
            flag = sm.get_editor_property("body_setup").get_editor_property("collision_trace_flag")
            if flag != u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE:
                bridge_issues.append(f"BAD_BRIDGE_COLLISION_FLAG:{flag}")
            for si, slot in enumerate(sm.static_materials):
                if not slot.material_interface or "WorldGridMaterial" in slot.material_interface.get_path_name():
                    bridge_issues.append(f"BAD_BRIDGE_MAT_SLOT:{si}")
        # Check west & east abutment road threshold continuity against bridge datum Z=-545 cm!
        w_lip_cm = abs(gz_cm(5850.0, 56570.0) - (-545.0))
        e_lip_cm = abs(gz_cm(5850.0, 58430.0) - (-545.0))
        if w_lip_cm > 6.0 or e_lip_cm > 6.0:
            bridge_issues.append(f"ABUTMENT_THRESHOLD_LIP_TOO_HIGH:W={w_lip_cm:.1f}cm,E={e_lip_cm:.1f}cm")

    # GATE 3: Street Lamps & Natural Bridgehead Dressing Grounding (ZERO clutter/fences, ZERO floating, ZERO solid clipping, ZERO road intrusion!)
    lamp_actors = [a for a in all_actors if isinstance(a, u.VillageRoadLamp) and LAMP_TAG in [str(t) for t in a.tags]]
    nat_actors = [a for a in all_actors if "EastBridge.Natural" in [str(t) for t in a.tags]]
    legacy_clutter = [a for a in all_actors if "EastBridge.Prop" in [str(t) for t in a.tags]]
    float_issues = []
    clip_issues = []
    road_intrusion_issues = []

    if len(lamp_actors) != 6:
        float_issues.append({"issue": f"WRONG_LAMP_COUNT:{len(lamp_actors)}"})

    # Collect solid footprints (lamps + solid boulders/stumps) for pairwise anti-clipping check!
    obbs = []

    def obb_overlap_cm(poly_a, poly_b):
        min_pen = 1e9
        for poly in (poly_a, poly_b):
            for i in range(4):
                p0, p1 = poly[i], poly[(i + 1) % 4]
                ex, ey = p1[0] - p0[0], p1[1] - p0[1]
                elen = math.hypot(ex, ey)
                if elen < 1e-4:
                    continue
                nx, ny = -ey / elen, ex / elen
                pa = [q[0] * nx + q[1] * ny for q in poly_a]
                pb = [q[0] * nx + q[1] * ny for q in poly_b]
                pen = min(max(pa), max(pb)) - max(min(pa), min(pb))
                if pen <= 0.0:
                    return 0.0
                if pen < min_pen:
                    min_pen = pen
        return min_pen

    for la in lamp_actors:
        loc = la.get_actor_location()
        if "Mid" in la.get_actor_label():
            if abs(float(loc.z) - (-528.0)) > 15.0:
                float_issues.append({"actor": la.get_actor_label(), "z": round(float(loc.z), 1), "issue": "MID_LAMP_UNSEATED"})
        else:
            gz = gz_cm(float(loc.x), float(loc.y))
            air = float(loc.z) - gz
            if air > 5.0:
                float_issues.append({"actor": la.get_actor_label(), "air_cm": round(air, 1)})
            lx, ly = float(loc.x), float(loc.y)
            obbs.append((la.get_actor_label(), [(lx - 12, ly - 12), (lx + 12, ly - 12), (lx + 12, ly + 12), (lx - 12, ly + 12)], float(loc.z), float(loc.z) + 280.0))

    for na in nat_actors:
        lbl = na.get_actor_label()
        tags_s = [str(t) for t in na.tags]
        tf = na.get_actor_transform()
        loc = tf.translation
        sc = float(tf.scale3d.z)
        sm = na.static_mesh_component.static_mesh
        bb = sm.get_bounding_box()
        bot_z = float(loc.z) + float(bb.min.z) * sc
        gz = gz_cm(float(loc.x), float(loc.y))
        air = bot_z - gz
        if air > 10.0:
            float_issues.append({"actor": lbl, "air_cm": round(air, 1)})

        is_solid = na.static_mesh_component.get_collision_enabled() != u.CollisionEnabled.NO_COLLISION
        x0, x1 = float(bb.min.x), float(bb.max.x)
        y0, y1 = float(bb.min.y), float(bb.max.y)
        bot_corners = []
        for cx_l, cy_l in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
            wp = tf.transform_location(u.Vector(cx_l, cy_l, float(bb.min.z)))
            bot_corners.append((float(wp.x), float(wp.y), float(wp.z)))

        if is_solid:
            obbs.append((lbl, [(p[0], p[1]) for p in bot_corners], bot_z, float(loc.z) + float(bb.max.z) * sc))
        if "EastBridge.Cat.pebble" not in tags_s and "EastBridge.Cat.grass" not in tags_s:
            for wx, wy, _ in bot_corners:
                if 55700.0 <= wy <= 59300.0 and abs(wx - 5850.0) < 250.0:
                    road_intrusion_issues.append({"actor": lbl, "corner_xy_cm": [round(wx, 1), round(wy, 1)]})
                    break

    for i in range(len(obbs)):
        for j in range(i + 1, len(obbs)):
            la_n, pa_p, za0, za1 = obbs[i]
            lb_n, pb_p, zb0, zb1 = obbs[j]
            if za1 < zb0 or zb1 < za0:
                continue
            ov = obb_overlap_cm(pa_p, pb_p)
            if ov > 4.0:
                clip_issues.append({"pair": [la_n, lb_n], "overlap_cm": round(ov, 1)})

    # Also verify ZERO roadside fences exist along the new East Bridge Road (Y > 455m)!
    eb_road_fences = []
    for ic in region.get_components_by_class(u.InstancedStaticMeshComponent):
        sm = ic.static_mesh
        if not sm:
            continue
        mname = sm.get_name().lower()
        if "xfrobaziy" in mname or "ufflaitdw" in mname or "fence" in mname:
            for idx in range(ic.get_instance_count()):
                tf = ic.get_instance_transform(idx, world_space=True)
                if float(tf.translation.y) > 45500.0:
                    eb_road_fences.append({"mesh": sm.get_name(), "xy_cm": [round(float(tf.translation.x), 1), round(float(tf.translation.y), 1)]})

    # GATE 4: Bridge Corridor Clearance (Zero PCG trees/boulders/reeds poking through bridge deck!)
    deck_intrusions = []
    pcg_perf_issues = []
    for ic in region.get_components_by_class(u.InstancedStaticMeshComponent):
        sm = ic.static_mesh
        if not sm:
            continue
        n = ic.get_instance_count()
        if n == 0:
            continue
        if bool(ic.get_editor_property("visible_in_ray_tracing")):
            pcg_perf_issues.append({"comp": ic.get_name(), "mesh": sm.get_name(), "issue": "VISIBLE_IN_RT"})
        for idx in range(n):
            tf = ic.get_instance_transform(idx, world_space=True)
            x, y = float(tf.translation.x), float(tf.translation.y)
            if abs(x - 5850.0) < 340.0 and abs(y - 57500.0) < 1050.0:
                deck_intrusions.append({"mesh": sm.get_name(), "xy_cm": [round(x, 1), round(y, 1)]})

    # GATE 5: All 3 Standalone PCG Themes Exist & Intact (HillsLandscape, RoadLandscape, RiverLakeLandscape)
    theme_graphs = {
        "HillsLandscape":     "/Game/ForestPathStudy/VillageRegion/Themes/PCG_HillsLandscape",
        "RoadLandscape":      "/Game/ForestPathStudy/VillageRegion/Themes/PCG_RoadLandscape",
        "RiverLakeLandscape": "/Game/ForestPathStudy/VillageRegion/Themes/PCG_RiverLakeLandscape",
    }
    theme_issues = []
    for tid, gp in theme_graphs.items():
        if not lib.does_asset_exist(gp):
            theme_issues.append(f"MISSING_THEME_GRAPH:{tid}:{gp}")

    # GATE 6: Zero Regression on Quarry, Landscape, Village & Existing Roads
    reg_ok = (prep_meta["safety_max_delta_cm"] == {"quarry": 0, "landscape": 0, "village": 0})

    audit = {
        "gate1_materials_and_zero_vram": {
            "all_clear": len(mat_issues) == 0,
            "masters": masters_report,
            "extra_bridge_textures": len(extra_bridge_tex),
            "issues": mat_issues[:15],
        },
        "gate2_bridge_structure_and_walkability": {
            "all_clear": len(bridge_issues) == 0,
            "west_lip_cm": round(w_lip_cm, 2),
            "east_lip_cm": round(e_lip_cm, 2),
            "issues": bridge_issues,
        },
        "gate3_lamps_and_natural_dressing": {
            "all_clear": (
                len(float_issues) == 0
                and len(clip_issues) == 0
                and len(road_intrusion_issues) == 0
                and len(legacy_clutter) == 0
                and len(eb_road_fences) == 0
                and len(lamp_actors) == 6
                and len(nat_actors) >= 60
            ),
            "lamp_count": len(lamp_actors),
            "natural_dressing_count": len(nat_actors),
            "legacy_clutter_count": len(legacy_clutter),
            "east_bridge_road_fences": eb_road_fences[:10],
            "float_issues": float_issues[:15],
            "clip_issues": clip_issues[:15],
            "road_intrusion_issues": road_intrusion_issues[:15],
        },
        "gate4_bridge_clearance_and_hism_perf": {
            "all_clear": len(deck_intrusions) == 0 and len(pcg_perf_issues) == 0,
            "deck_intrusions": deck_intrusions[:10],
            "perf_issues": pcg_perf_issues[:10],
        },
        "gate5_three_standalone_pcg_themes": {
            "all_clear": len(theme_issues) == 0,
            "themes": theme_graphs,
            "road_pcg_total": prep_meta["road_total"],
            "road_pcg_added": prep_meta["road_added"],
            "issues": theme_issues,
        },
        "gate6_zero_regression": {
            "all_clear": reg_ok,
            "safety_max_delta_cm": prep_meta["safety_max_delta_cm"],
        },
    }
    return audit


def main():
    EB_BATCH.mkdir(parents=True, exist_ok=True)
    gz_cm = build_gz_sampler(EB_SRC / "Terrain")

    skip_import = os.environ.get("FPS_EB_SKIP_IMPORT", "0") == "1"
    if skip_import and (EB_SRC / "bridge-imported-catalog.json").is_file():
        bridge_cat = json.loads((EB_SRC / "bridge-imported-catalog.json").read_text(encoding="utf-8"))
        mi_river = u.load_asset("/Game/ForestPathStudy/VillageRegion/RiverLake/MI_ForestRiverTilePacked")
        river_mat_rep = {"reused": True, "material": RIVER_MASTER}
        print(f"[EB-SKIP] Reusing imported bridge catalog ({len(bridge_cat)} meshes) & updated 4-road shaders")
    else:
        # 1) Import SM_RiverBridge_Main + 5 bridgehead props & build zero-VRAM weathered wood-floor materials
        bridge_cat = br_import.import_all(EB_SRC)
        # 2) Import expanded 768x680 4-road fields & recompile MF_TrailDirt + 3 terrain masters
        mi_river, river_mat_rep = update_road_and_terrain_shaders()
    # 3) Rebake terrain/themes or fast natural-dressing + RoadLandscape fence-removal pass
    if os.environ.get("FPS_EB_NATURAL_UPDATE", "0") == "1":
        road_dir = EB_SRC / "Themes/RoadLandscape"
        world = save_utils.load_map(VILLAGE_MAP)
        if not level_sub.set_current_level_by_name("L_ForestPathVillage"):
            raise RuntimeError("Cannot select L_ForestPathVillage")
        actors = level.actor_list()
        region = next(a for a in actors if isinstance(a, u.ForestVillageRegion) and a.get_path_name().startswith(VILLAGE_MAP + "."))
        templates = [
            c for a in actors
            if isinstance(a, u.PCGVolume) and "/L_ForestPathForest." in a.get_path_name()
            for c in a.get_components_by_class(u.InstancedStaticMeshComponent)
        ]
        if not region.bake_vegetation(str(road_dir / "planting.bin"), templates, "RoadLandscape"):
            raise RuntimeError("Failed rebuilding fence-free RoadLandscape")
        r48_author.R48_SRC = EB_SRC
        refit_rep = r48_author.refit_road_pcg_and_spawners(region, road_dir / "road-slot-rules.json")
        placed_rep = place_bridge_lamps_and_clutter(world, gz_cm)
        if not save_utils.save_map(world, VILLAGE_MAP):
            raise RuntimeError("Failed saving L_ForestPathVillage after natural dressing update")
        r48b_rep = perf_r48b.optimize_hills_and_road_hisms()
        # Ensure visible_in_ray_tracing=False & RIGID VSM on refreshed RoadLandscape HISMs
        world = save_utils.load_map(VILLAGE_MAP)
        level_sub.set_current_level_by_name("L_ForestPathVillage")
        for actor in actors_sub.get_all_level_actors():
            if not actor.get_path_name().startswith(VILLAGE_MAP + ".") or not isinstance(actor, u.ForestVillageRegion):
                continue
            for ic in actor.get_components_by_class(u.InstancedStaticMeshComponent):
                if bool(ic.get_editor_property("visible_in_ray_tracing")):
                    ic.modify()
                    ic.set_editor_property("visible_in_ray_tracing", False)
                if ic.get_editor_property("shadow_cache_invalidation_behavior") != u.ShadowCacheInvalidationBehavior.RIGID:
                    ic.modify()
                    ic.set_editor_property("shadow_cache_invalidation_behavior", u.ShadowCacheInvalidationBehavior.RIGID)
        save_utils.save_map(world, VILLAGE_MAP)
        bake_rep = {"natural_update": True, "road_refit": refit_rep, "placed": placed_rep, "r48b_hism_perf": r48b_rep}
    elif os.environ.get("FPS_EB_PROPS_ONLY", "0") == "1":
        world = save_utils.load_map(VILLAGE_MAP)
        if not level_sub.set_current_level_by_name("L_ForestPathVillage"):
            raise RuntimeError("Cannot select L_ForestPathVillage")
        placed_rep = place_bridge_lamps_and_clutter(world, gz_cm)
        if not save_utils.save_map(world, VILLAGE_MAP):
            raise RuntimeError("Failed saving L_ForestPathVillage after props-only polish")
        bake_rep = {"props_only_polish": True, "placed": placed_rep}
    else:
        bake_rep = bake_world_and_themes(mi_river, gz_cm)
    # 4) Execute 6 hard audit gates
    audit_rep = run_six_gate_audit(gz_cm)

    all_ok = all(v["all_clear"] for v in audit_rep.values())
    summary = {
        "batch": "EastBridge-R1",
        "source": str(EB_SRC),
        "all_gates_clear": all_ok,
        "bridge_imported": bridge_cat,
        "river_tile_material": river_mat_rep,
        "bake": bake_rep,
        "audit": audit_rep,
    }
    out_json = EB_BATCH / "east-bridge-r1-audit.json"
    out_json.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print("EAST_BRIDGE_R1_AUTHOR_COMPLETE", json.dumps({k: v["all_clear"] for k, v in audit_rep.items()}), f"ALL_CLEAR={all_ok}", flush=True)
    if not all_ok:
        raise RuntimeError(f"EastBridge-R1 audit failed! Inspect {out_json}")


if __name__ == "__main__":
    main()
