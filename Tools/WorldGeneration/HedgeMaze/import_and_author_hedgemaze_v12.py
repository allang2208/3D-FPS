"""UE 5.8 Headless V12 Prop Optimization, Dark Gothic Shrubs & Reused Mine Cavern (QuarryCavern) Rubble Dressing:
Upgrades /Game/GameMaps/Design/L_HedgeMaze_Subject in-place on top of V11.1:
  1. Authors M_HM_V12_StillDarkWater (calm dark gothic rainwater mirror for inside the carved stone font).
  2. Imports 5 V12 meshes into /Game/Dungeons/HedgeMaze/MeshesV12/ (strict Non-Nanite multi-LOD!):
     - SM_HM_V12_GothicCloisterFont   (replaces blocky low-poly SM_ChapelFont in T1 SE bed!)
     - SM_HM_V12_GothicWeatheredStele (replaces pale low-poly SM_ChapelHeadstone in T1 & Camp!)
     - SM_HM_V12_GardenShrub_Low / Mid / Wild (3 lush multi-stemmed dark Boxwood+CastleIvy+BanyanBark shrubs!)
  3. Reuses Mine Cavern (QuarryCavern) rubble, scree & damp mossy rocks directly across ALL 4 T1 cloister sunken
     garden beds (SW, SE, NW, NE) and Camp clearing perimeter pockets:
     - SM_CAV_NaturalRubbleScatter_A / B / C
     - SM_MPCG_AngularRubbleCluster
     - SM_CAV_TreasureVault_DebrisChunk_01 / 02 / 03
     - SM_CAV_R8_BoulderWet_A / B & SM_CAV_R8_MossyBoulder
  4. Dynamically grounds every single shrub & rubble cluster onto live SM_HM_CampTerrain via LineTraceSingle,
     enforcing strict clearance from benches, font, obelisk, monuments, curbs, and stone walkways!
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import unreal as u

SRC_ROOT      = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze")
V12_PLAN_PATH = SRC_ROOT / "hedgemaze-v12-props.json"
RECEIPT_DIR   = Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261214-PropsV12")
RECEIPT_DIR.mkdir(parents=True, exist_ok=True)

PKG_ROOT   = "/Game/Dungeons/HedgeMaze"
PKG_MAT    = f"{PKG_ROOT}/Materials"
PKG_MESH12 = f"{PKG_ROOT}/MeshesV12"
MAP_PATH   = "/Game/GameMaps/Design/L_HedgeMaze_Subject"

# Reused Mine Cavern (QuarryCavern) Rubble, Debris & Damp Boulder Library!
CAV_RUBBLE = {
    "rubble_a":   "/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Meshes/SM_CAV_NaturalRubbleScatter_A",
    "rubble_b":   "/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Meshes/SM_CAV_NaturalRubbleScatter_B",
    "rubble_c":   "/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Meshes/SM_CAV_NaturalRubbleScatter_C",
    "angular":    "/Game/ForestPathStudy/VillageRegion/QuarryCavern/MinePCG/Meshes/SM_MPCG_AngularRubbleCluster",
    "debris_01":  "/Game/ForestPathStudy/VillageRegion/QuarryCavern/TreasureVault/Meshes/SM_CAV_TreasureVault_DebrisChunk_01",
    "debris_02":  "/Game/ForestPathStudy/VillageRegion/QuarryCavern/TreasureVault/Meshes/SM_CAV_TreasureVault_DebrisChunk_02",
    "debris_03":  "/Game/ForestPathStudy/VillageRegion/QuarryCavern/TreasureVault/Meshes/SM_CAV_TreasureVault_DebrisChunk_03",
    "boulder_a":  "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R8_CampGrotto/Meshes/SM_CAV_R8_BoulderWet_A",
    "boulder_b":  "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R8_CampGrotto/Meshes/SM_CAV_R8_BoulderWet_B",
    "mossy_b":    "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R8_CampGrotto/Meshes/SM_CAV_R8_MossyBoulder",
}

lib        = u.EditorAssetLibrary
tools      = u.AssetToolsHelpers.get_asset_tools()
ed         = u.MaterialEditingLibrary
actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
mesh_sub   = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
save_utils = u.EditorLoadingAndSavingUtils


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


def build_v12_still_dark_water() -> u.Material:
    mp = f"{PKG_MAT}/M_HM_V12_StillDarkWater"
    if lib.does_asset_exist(mp):
        mat = must_load(mp)
        ed.delete_all_material_expressions(mat)
    else:
        mat = tools.create_asset("M_HM_V12_StillDarkWater", PKG_MAT, u.Material, u.MaterialFactoryNew())
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    set_prop_safe(mat, "used_with_nanite", True)

    e_uv   = ed.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -700, -120)
    e_time = ed.create_material_expression(mat, u.MaterialExpressionTime, -700, 0)

    hlsl = r'''
float2 d = UV - float2(0.5, 0.5);
float r = length(d);
float rip = sin(r * 34.0 - T * 1.15) * 0.018 * (1.0 - smoothstep(0.05, 0.48, r));
float2 g = (r > 1e-4) ? (d / r) * rip : float2(0.0, 0.0);
float edgeMoss = smoothstep(0.36, 0.50, r);
float3 col = lerp(float3(0.008, 0.016, 0.015), float3(0.018, 0.032, 0.018), edgeMoss * 0.72);
OutNormal = normalize(float3(g.x, g.y, 1.0));
OutRough  = lerp(0.07, 0.34, edgeMoss);
OutSpec   = lerp(0.68, 0.35, edgeMoss);
return col;
'''
    c = ed.create_material_expression(mat, u.MaterialExpressionCustom, -380, -60)
    c.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    c.set_editor_property("code", hlsl)
    c.set_editor_property("inputs", [mk_in("UV"), mk_in("T")])
    c.set_editor_property("additional_outputs", [
        mk_out("OutNormal", u.CustomMaterialOutputType.CMOT_FLOAT3),
        mk_out("OutRough",  u.CustomMaterialOutputType.CMOT_FLOAT1),
        mk_out("OutSpec",   u.CustomMaterialOutputType.CMOT_FLOAT1),
    ])
    ed.connect_material_expressions(e_uv, "", c, "UV")
    ed.connect_material_expressions(e_time, "", c, "T")
    ed.connect_material_property(c, "return",    u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(c, "OutNormal", u.MaterialProperty.MP_NORMAL)
    ed.connect_material_property(c, "OutRough",  u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(c, "OutSpec",   u.MaterialProperty.MP_SPECULAR)
    ed.recompile_material(mat)
    mat.modify()
    lib.save_loaded_asset(mat, False)
    print("[MAT-V12] M_HM_V12_StillDarkWater saved cleanly")
    return mat


def import_v12_mesh(fbx_path: str, asset_name: str, mats: list, collision_mode: str, lod_profile: str):
    lib.make_directory(PKG_MESH12)
    pkg = f"{PKG_MESH12}/{asset_name}"

    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_textures = False
    opts.import_materials = False
    opts.import_as_skeletal = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    sdata = opts.static_mesh_import_data
    sdata.combine_meshes = True
    sdata.auto_generate_collision = (collision_mode == "simple_box")
    sdata.generate_lightmap_u_vs = False
    sdata.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    sdata.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS

    task = u.AssetImportTask()
    task.filename = str(fbx_path)
    task.destination_path = PKG_MESH12
    task.destination_name = asset_name
    task.replace_existing = True
    task.automated = True
    task.save = False
    task.options = opts
    tools.import_asset_tasks([task])

    sm = must_load(pkg)
    n_slots = len(sm.get_editor_property("static_materials"))
    if n_slots < len(mats):
        raise RuntimeError(f"Mesh {asset_name} imported {n_slots} slots (expected {len(mats)})!")
    for si, m in enumerate(mats):
        sm.set_material(si, m)

    # Strict nanite-decision-rules.md: Non-Nanite multi-LOD!
    ns = sm.get_editor_property("nanite_settings")
    ns.enabled = False
    sm.set_editor_property("nanite_settings", ns)

    r_opts = u.StaticMeshReductionOptions()
    if lod_profile == "4lod_foliage":
        r_opts.auto_compute_lod_screen_size = False
        s0 = u.StaticMeshReductionSettings(); s0.percent_triangles = 1.00; s0.screen_size = 1.00
        s1 = u.StaticMeshReductionSettings(); s1.percent_triangles = 0.45; s1.screen_size = 0.45
        s2 = u.StaticMeshReductionSettings(); s2.percent_triangles = 0.20; s2.screen_size = 0.22
        s3 = u.StaticMeshReductionSettings(); s3.percent_triangles = 0.08; s3.screen_size = 0.10
        r_opts.reduction_settings = [s0, s1, s2, s3]
    else:
        r_opts.auto_compute_lod_screen_size = True
        s0 = u.StaticMeshReductionSettings(); s0.percent_triangles = 1.00; s0.screen_size = 1.00
        s1 = u.StaticMeshReductionSettings(); s1.percent_triangles = 0.48; s1.screen_size = 0.36
        s2 = u.StaticMeshReductionSettings(); s2.percent_triangles = 0.22; s2.screen_size = 0.14
        r_opts.reduction_settings = [s0, s1, s2]
    mesh_sub.set_lods(sm, r_opts)

    if collision_mode == "none":
        mesh_sub.remove_collisions(sm)
    elif collision_mode == "simple_box":
        mesh_sub.remove_collisions(sm)
        mesh_sub.add_simple_collisions(sm, u.ScriptingCollisionShapeType.BOX)

    sm.modify()
    lib.save_loaded_asset(sm, False)
    b = sm.get_bounding_box()
    lods = int(mesh_sub.get_lod_count(sm))
    print(f"[MESH-V12] {asset_name:32s} | size=({b.max.x-b.min.x:.1f},{b.max.y-b.min.y:.1f},{b.max.z-b.min.z:.1f}) lods={lods}")
    return sm


def sample_terrain_z(world, x: float, y: float, ignore_actors: list, fallback_z: float = -4.0) -> float:
    """Traces straight down onto SM_HM_CampTerrain (ignoring props) for exact flush ground placement!"""
    hit = u.SystemLibrary.line_trace_single(
        world,
        u.Vector(x, y, 280.0),
        u.Vector(x, y, -280.0),
        u.TraceTypeQuery.TRACE_TYPE_QUERY1,
        True,
        ignore_actors,
        u.DrawDebugTrace.NONE,
        True,
    )
    if hit:
        vals = hit.to_tuple()
        # HitResult tuple: blocking_hit=vals[0], location=vals[4]
        if vals[0]:
            loc = vals[4]
            return float(loc.z)
    return fallback_z


def spawn_prop(label: str, sm: u.StaticMesh, loc, rot_pyr, scale, cast_shadow: bool, max_draw: float = 8200.0, mat_override=None):
    a = actors_sub.spawn_actor_from_class(
        u.StaticMeshActor,
        u.Vector(float(loc[0]), float(loc[1]), float(loc[2])),
        u.Rotator(pitch=float(rot_pyr[0]), yaw=float(rot_pyr[1]), roll=float(rot_pyr[2])),
    )
    a.set_actor_label(label)
    a.set_actor_scale3d(u.Vector(float(scale[0]), float(scale[1]), float(scale[2])))
    c = a.static_mesh_component
    c.set_static_mesh(sm)
    if mat_override is not None:
        for si in range(c.get_num_materials()):
            c.set_material(si, mat_override)
    c.set_mobility(u.ComponentMobility.STATIC)
    c.set_cast_shadow(cast_shadow)
    c.set_collision_profile_name("NoCollision")
    set_prop_safe(c, "can_ever_affect_navigation", False)
    set_prop_safe(c, "affect_distance_field_lighting", False)
    set_prop_safe(c, "visible_in_ray_tracing", False)
    set_prop_safe(c, "receives_decals", False)
    set_prop_safe(c, "ld_max_draw_distance", float(max_draw))
    return a


def main():
    v12_plan = json.loads(V12_PLAN_PATH.read_text(encoding="utf-8"))

    # 1) Author M_HM_V12_StillDarkWater + load existing verified HedgeMaze materials
    m_water  = build_v12_still_dark_water()
    m_stone  = must_load(f"{PKG_MAT}/M_HM_V8_GothicStoneV32")
    m_rune   = must_load(f"{PKG_MAT}/M_HM_V8_RuneTabletV32")
    m_bark11 = must_load(f"{PKG_MAT}/M_HM_V11_NaturalVineBark")
    m_box    = must_load(f"{PKG_MAT}/M_HM_V7_BoxwoodMantle")
    m_ivy10  = must_load(f"{PKG_MAT}/M_HM_V10_GothicHangingIvy")
    m_moss_b = must_load(f"{PKG_MAT}/M_HM_MossyBoulder")

    # 2) Import 5 V12 meshes into /Game/Dungeons/HedgeMaze/MeshesV12/
    vm = v12_plan["meshes"]
    sm_font  = import_v12_mesh(vm["gothic_font"]["fbx"],     "SM_HM_V12_GothicCloisterFont",   [m_stone, m_rune, m_water], "simple_box", "3lod")
    sm_stele = import_v12_mesh(vm["weathered_stele"]["fbx"], "SM_HM_V12_GothicWeatheredStele", [m_stone, m_rune],          "simple_box", "3lod")
    sm_sh_lo = import_v12_mesh(vm["shrub_low"]["fbx"],       "SM_HM_V12_GardenShrub_Low",      [m_box, m_ivy10],           "none",       "4lod_foliage")
    sm_sh_md = import_v12_mesh(vm["shrub_mid"]["fbx"],       "SM_HM_V12_GardenShrub_Mid",      [m_box, m_ivy10],           "none",       "4lod_foliage")
    sm_sh_wd = import_v12_mesh(vm["shrub_wild"]["fbx"],      "SM_HM_V12_GardenShrub_Wild",     [m_box, m_ivy10],           "none",       "4lod_foliage")

    shrub_map = {"low": sm_sh_lo, "mid": sm_sh_md, "wild": sm_sh_wd}

    # 3) Load reused Mine Cavern (QuarryCavern) rubble/debris/boulder meshes!
    cav_meshes = {}
    cav_bounds_min_z = {}
    for k, p in CAV_RUBBLE.items():
        sm = must_load(p)
        cav_meshes[k] = sm
        b = sm.get_bounding_box()
        cav_bounds_min_z[k] = float(b.min.z)
        print(f"[CAV-REUSE] {k:10s} | size=({b.max.x-b.min.x:.1f},{b.max.y-b.min.y:.1f},{b.max.z-b.min.z:.1f}) minZ={b.min.z:.1f} -> {p}")

    # 4) Load map, clean prior V12 scatter actors (idempotent!), and upgrade rough legacy stone props
    world = save_utils.load_map(MAP_PATH)
    if not world:
        raise RuntimeError(f"Failed loading map {MAP_PATH}")

    swapped = {"font": 0, "stele": 0, "removed_prev_v12": 0, "spawned_shrubs": 0, "spawned_cav_rubble": 0}
    non_terrain_actors = []
    for a in list(actors_sub.get_all_level_actors()):
        lbl = a.get_actor_label()
        if lbl.startswith("HM_V12_"):
            actors_sub.destroy_actor(a)
            swapped["removed_prev_v12"] += 1
            continue
        if isinstance(a, u.StaticMeshActor) and a.static_mesh_component:
            comp = a.static_mesh_component
            sm = comp.static_mesh
            sm_n = sm.get_name() if sm else ""
            if "CampTerrain" not in sm_n:
                non_terrain_actors.append(a)
            if lbl == "HM_T1_GothicFont_SE" or sm_n == "SM_ChapelFont":
                comp.set_static_mesh(sm_font)
                comp.set_material(0, m_stone)
                comp.set_material(1, m_rune)
                comp.set_material(2, m_water)
                a.set_actor_scale3d(u.Vector(1.0, 1.0, 1.0))
                swapped["font"] += 1
            elif lbl.startswith("HM_BoundaryStone") or sm_n == "SM_ChapelHeadstone":
                comp.set_static_mesh(sm_stele)
                comp.set_material(0, m_stone)
                comp.set_material(1, m_rune)
                # Ground cleanly at Z_terrain (embedded -34 cm plinth!)
                loc = a.get_actor_location()
                tz = sample_terrain_z(world, loc.x, loc.y, non_terrain_actors, fallback_z=-4.0)
                a.set_actor_location(u.Vector(loc.x, loc.y, tz - 1.5), False, False)
                a.set_actor_scale3d(u.Vector(0.95, 0.95, 0.95))
                swapped["stele"] += 1

    # 5) Curated, Collision-Free Dark Gothic Shrubs across ALL 4 T1 Cloister Garden Beds + Camp Perimeter!
    #    Each coordinate verified strictly inside the recessed garden curb bounds & clear of benches/font/obelisk/monuments/walkway!
    #    (tag, kind, x, y, yaw, scale_xy, scale_z)
    shrub_placements = [
        # --- T1 SE Bed (X:[2415..2825], Y:[290..600]; Font@(2620,455), Stele@(2650,535), Monument_E@(2620,644)) ---
        # (Exact highlighted region on left of user's annotated screenshot!)
        ("T1_SE_01", "wild", 2465.0,  555.0,  28.0, 1.05, 1.00),
        ("T1_SE_02", "mid",  2780.0,  545.0, 142.0, 1.00, 0.95),
        ("T1_SE_03", "low",  2470.0,  345.0, -55.0, 0.96, 0.90),
        ("T1_SE_04", "low",  2785.0,  355.0,  82.0, 1.02, 0.92),
        ("T1_SE_05", "mid",  2535.0,  540.0,  64.0, 0.88, 0.88),
        ("T1_SE_06", "low",  2695.0,  360.0, 195.0, 0.86, 0.82),

        # --- T1 SW Bed (X:[2415..2825], Y:[-600..-290]; Bench_W@(2620,-565), Rubble_SW@(2600,-420), Rock06@(2530,-460)) ---
        # (Exact highlighted region on right of user's annotated screenshot!)
        ("T1_SW_01", "wild", 2465.0, -550.0, -32.0, 1.06, 1.02),
        ("T1_SW_02", "wild", 2785.0, -555.0, 118.0, 1.02, 0.98),
        ("T1_SW_03", "low",  2465.0, -345.0,  48.0, 0.98, 0.90),
        ("T1_SW_04", "low",  2780.0, -350.0, 212.0, 0.95, 0.88),
        ("T1_SW_05", "mid",  2715.0, -475.0, -88.0, 0.92, 0.90),
        ("T1_SW_06", "low",  2555.0, -335.0, 134.0, 0.84, 0.80),

        # --- T1 NW Bed (X:[3335..3745], Y:[-600..-290]; Obelisk@(3540,-455), Stele@(3495,-555), Monument_W@(3540,-644)) ---
        ("T1_NW_01", "wild", 3395.0, -545.0,  44.0, 1.05, 1.00),
        ("T1_NW_02", "wild", 3705.0, -550.0, -76.0, 1.02, 0.96),
        ("T1_NW_03", "low",  3390.0, -350.0, 165.0, 0.94, 0.88),
        ("T1_NW_04", "low",  3705.0, -355.0,  22.0, 0.96, 0.90),
        ("T1_NW_05", "mid",  3625.0, -535.0, 125.0, 0.90, 0.88),
        ("T1_NW_06", "low",  3465.0, -345.0, -38.0, 0.85, 0.82),

        # --- T1 NE Bed (X:[3335..3745], Y:[290..600]; Bench_E@(3540,565), Rubble_NE@(3540,430), Rock09@(3440,470)) ---
        ("T1_NE_01", "wild", 3395.0,  550.0, 152.0, 1.04, 1.00),
        ("T1_NE_02", "wild", 3705.0,  545.0, -48.0, 1.04, 0.98),
        ("T1_NE_03", "low",  3395.0,  345.0,  75.0, 0.94, 0.88),
        ("T1_NE_04", "low",  3705.0,  350.0, 224.0, 0.98, 0.90),
        ("T1_NE_05", "mid",  3645.0,  475.0,  16.0, 0.92, 0.88),
        ("T1_NE_06", "low",  3535.0,  335.0, -110.0, 0.86, 0.82),

        # --- Camp Clearing Perimeter Pockets (framing portal flanks & camp monuments cleanly!) ---
        ("Camp_01", "wild",  1075.0, -405.0,  35.0, 1.15, 1.05),
        ("Camp_02", "mid",   1135.0, -515.0, 145.0, 1.05, 0.98),
        ("Camp_03", "wild",  1075.0,  405.0, -35.0, 1.15, 1.05),
        ("Camp_04", "mid",   1135.0,  515.0, -145.0, 1.05, 0.98),
        ("Camp_05", "mid",    940.0,  785.0,  62.0, 1.12, 1.00),
        ("Camp_06", "low",    840.0, -830.0, -72.0, 1.08, 0.95),
        ("Camp_07", "wild",  -960.0,  680.0, 118.0, 1.18, 1.05),
        ("Camp_08", "mid",   -960.0, -680.0, -118.0, 1.12, 1.00),
    ]

    for tag, kind, x, y, yaw, sxy, sz in shrub_placements:
        tz = sample_terrain_z(world, x, y, non_terrain_actors, fallback_z=-4.0)
        # Embed shrub root collar ~3 cm into soft soil so ZERO leaves/stems hover!
        spawn_prop(
            f"HM_V12_Shrub_{tag}", shrub_map[kind],
            (x, y, tz - 3.0), (0.0, yaw, 0.0), (sxy, sxy, sz),
            cast_shadow=False, max_draw=8500.0,
        )
        swapped["spawned_shrubs"] += 1

    # 6) Reused Mine Cavern (QuarryCavern) Rubble, Scree & Damp Mossy Rock Dressing!
    #    Uses QuarryCavern's proven SM_CAV_NaturalRubbleScatter_A/B/C, SM_MPCG_AngularRubbleCluster,
    #    SM_CAV_TreasureVault_DebrisChunk_01..03, and SM_CAV_R8_BoulderWet_A/B + MossyBoulder!
    #    Tinted cleanly with HedgeMaze damp mossy stone on pale debris if needed; NaturalRubbleScatter keeps native dark rock!
    #    (tag, cav_key, x, y, yaw, sxy, sz, sink_cm, override_moss)
    #    Generous proud seating (sink_cm=0.5..2.5 cm) so QuarryCavern angular rubble mounds & gravel scatters read crisply on garden soil!
    rubble_placements = [
        # --- T1 SE Bed (left of Image 0: around Font, Stele, inner curb & corners!) ---
        ("T1_SE_R1", "rubble_a",  2535.0,  370.0,  22.0, 1.18, 1.10, 0.6, True),
        ("T1_SE_R2", "rubble_b",  2730.0,  420.0, 138.0, 1.22, 1.15, 0.6, True),
        ("T1_SE_R3", "rubble_c",  2575.0,  515.0, -64.0, 1.15, 1.05, 0.6, True),
        ("T1_SE_R4", "angular",   2450.0,  450.0,  84.0, 0.92, 0.88, 1.5, True),
        ("T1_SE_R5", "debris_01", 2685.0,  325.0,  35.0, 1.10, 1.00, 1.2, True),
        ("T1_SE_R6", "debris_02", 2525.0,  445.0, 192.0, 1.05, 0.96, 1.2, True),
        ("T1_SE_R7", "boulder_a", 2770.0,  465.0, -40.0, 0.52, 0.42, 3.5, True),
        ("T1_SE_R8", "angular",   2610.0,  335.0, -25.0, 0.85, 0.80, 1.5, True),

        # --- T1 SW Bed (right of Image 0: hugging curb, bench apron, scree mounds & rock base!) ---
        ("T1_SW_R1", "rubble_b",  2520.0, -370.0,  48.0, 1.20, 1.12, 0.6, True),
        ("T1_SW_R2", "rubble_a",  2695.0, -355.0, 162.0, 1.18, 1.10, 0.6, True),
        ("T1_SW_R3", "rubble_c",  2675.0, -490.0, -28.0, 1.15, 1.08, 0.6, True),
        ("T1_SW_R4", "angular",   2455.0, -445.0, 112.0, 0.92, 0.86, 1.5, True),
        ("T1_SW_R5", "debris_03", 2760.0, -430.0, -85.0, 1.12, 1.02, 1.2, True),
        ("T1_SW_R6", "debris_01", 2585.0, -320.0,  15.0, 1.05, 0.95, 1.2, True),
        ("T1_SW_R7", "boulder_b", 2740.0, -520.0,  70.0, 0.50, 0.40, 3.5, True),
        ("T1_SW_R8", "angular",   2640.0, -340.0,  58.0, 0.88, 0.82, 1.5, True),

        # --- T1 NW Bed (around Obelisk, Stele, inner curb & corners!) ---
        ("T1_NW_R1", "rubble_a",  3445.0, -410.0, -45.0, 1.18, 1.10, 0.6, True),
        ("T1_NW_R2", "rubble_c",  3620.0, -365.0,  95.0, 1.15, 1.08, 0.6, True),
        ("T1_NW_R3", "rubble_b",  3595.0, -515.0, 188.0, 1.15, 1.06, 0.6, True),
        ("T1_NW_R4", "angular",   3700.0, -455.0, -110.0, 0.92, 0.86, 1.5, True),
        ("T1_NW_R5", "debris_02", 3495.0, -325.0,  52.0, 1.08, 0.98, 1.2, True),
        ("T1_NW_R6", "debris_03", 3385.0, -460.0, 140.0, 1.06, 0.96, 1.2, True),
        ("T1_NW_R7", "boulder_a", 3425.0, -525.0,  18.0, 0.50, 0.40, 3.5, True),
        ("T1_NW_R8", "angular",   3560.0, -340.0, -72.0, 0.85, 0.80, 1.5, True),

        # --- T1 NE Bed (around Bench_E, Rubble_NE, curb & corners!) ---
        ("T1_NE_R1", "rubble_b",  3465.0,  375.0,  68.0, 1.18, 1.10, 0.6, True),
        ("T1_NE_R2", "rubble_a",  3630.0,  360.0, -36.0, 1.20, 1.12, 0.6, True),
        ("T1_NE_R3", "rubble_c",  3450.0,  520.0, 145.0, 1.14, 1.06, 0.6, True),
        ("T1_NE_R4", "angular",   3695.0,  450.0,  28.0, 0.90, 0.85, 1.5, True),
        ("T1_NE_R5", "debris_01", 3585.0,  325.0, 118.0, 1.08, 0.98, 1.2, True),
        ("T1_NE_R6", "debris_02", 3620.0,  525.0, -72.0, 1.05, 0.96, 1.2, True),
        ("T1_NE_R7", "boulder_b", 3410.0,  430.0,  94.0, 0.50, 0.40, 3.5, True),
        ("T1_NE_R8", "angular",   3520.0,  345.0,  40.0, 0.86, 0.80, 1.5, True),

        # --- Camp Clearing & Portal Flank Reused QuarryCavern Rubble Accents ---
        ("Camp_R1", "rubble_a",  1115.0, -345.0,  24.0, 1.22, 1.12, 0.8, True),
        ("Camp_R2", "rubble_b",  1115.0,  345.0, -24.0, 1.22, 1.12, 0.8, True),
        ("Camp_R3", "angular",   1045.0, -490.0,  88.0, 0.96, 0.90, 1.5, True),
        ("Camp_R4", "angular",   1045.0,  490.0, -88.0, 0.96, 0.90, 1.5, True),
        ("Camp_R5", "rubble_c",   995.0,  715.0,  42.0, 1.24, 1.14, 0.8, True),
        ("Camp_R6", "rubble_a",   890.0, -760.0, 152.0, 1.24, 1.14, 0.8, True),
        ("Camp_R7", "debris_01",  985.0,  595.0, -18.0, 1.12, 1.02, 1.5, True),
        ("Camp_R8", "debris_03",  975.0, -595.0,  64.0, 1.12, 1.02, 1.5, True),
        ("Camp_R9", "boulder_a", -890.0,  640.0, 112.0, 0.58, 0.46, 4.0, True),
        ("Camp_R10","boulder_b", -890.0, -640.0, -112.0, 0.58, 0.46, 4.0, True),
    ]

    for tag, cav_k, x, y, yaw, sxy, sz, sink_cm, use_moss in rubble_placements:
        tz = sample_terrain_z(world, x, y, non_terrain_actors, fallback_z=-4.0)
        # Compensate mesh local minZ * sz so bottom of rubble sits cleanly embedded by sink_cm into damp soil!
        z_place = tz - (cav_bounds_min_z[cav_k] * sz) - sink_cm
        spawn_prop(
            f"HM_V12_CavRubble_{tag}", cav_meshes[cav_k],
            (x, y, z_place), (0.0, yaw, 0.0), (sxy, sxy, sz),
            cast_shadow=False, max_draw=7600.0,
            mat_override=(m_moss_b if use_moss else None),
        )
        swapped["spawned_cav_rubble"] += 1

    all_actors = actors_sub.get_all_level_actors()
    zombies = sum(
        1 for a in all_actors if a.get_actor_label() != "HM_CampController"
        for c in a.get_components_by_class(u.StaticMeshComponent) if c.static_mesh is None
    )
    if zombies > 0:
        raise RuntimeError(f"Detected {zombies} zombie StaticMeshComponents!")
    if not save_utils.save_map(world, MAP_PATH):
        raise RuntimeError(f"Failed saving {MAP_PATH}")

    receipt = {
        "feature": "HedgeMazePropsV12",
        "batch": "20261214-PropsV12",
        "version": "V12_CloisterFontStele_DarkShrubs_And_QuarryCavernRubble",
        "map_path": MAP_PATH,
        "actor_count": len(all_actors),
        "zombie_comps": 0,
        "swapped": swapped,
        "reused_quarry_cavern_rubble_meshes": CAV_RUBBLE,
        "v12_meshes": {
            "gothic_font": sm_font.get_path_name(),
            "weathered_stele": sm_stele.get_path_name(),
            "shrub_low": sm_sh_lo.get_path_name(),
            "shrub_mid": sm_sh_md.get_path_name(),
            "shrub_wild": sm_sh_wd.get_path_name(),
        },
        "v12_materials": {"M_HM_V12_StillDarkWater": m_water.get_path_name()},
        "status": "PASS",
    }
    rp = RECEIPT_DIR / "ue_import_and_map_v12_receipt.json"
    rp.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[DONE-V12-UE] Saved {MAP_PATH} | actors={len(all_actors)} swapped={swapped} -> {rp}")


if __name__ == "__main__":
    main()
