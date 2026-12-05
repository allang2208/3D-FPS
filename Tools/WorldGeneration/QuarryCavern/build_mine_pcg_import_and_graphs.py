"""UE 5.8 Headless Importer & Native PCG Graph Author for Dedicated Mine Area PCG.

Creates under /Game/ForestPathStudy/VillageRegion/QuarryCavern/MinePCG/:
  Meshes/ (10 bespoke dark-cavern micro-detail meshes with buried grounding skirts):
    - SM_MPCG_RailBallastCluster_A
    - SM_MPCG_RailBallastCluster_B
    - SM_MPCG_IronSpikesAndFishplate
    - SM_MPCG_OreSpoilHeap_A           (solid complex-as-simple wall-foot talus mound)
    - SM_MPCG_OreSpoilHeap_B
    - SM_MPCG_AngularRubbleCluster
    - SM_MPCG_BrokenPlanksAndWedges
    - SM_MPCG_ShoringOffcutPile
    - SM_MPCG_CaveStalagmiteCluster
    - SM_MPCG_CoiledChainAndWedge

  Graphs/ (7 reusable native UE 5.8 UPCGGraph assets — ZERO hardcoded coordinates, 100% Actor-Tag driven!):
    - PCG_Mine_01_RailBallast          (Rail shoulder ballast berms + between-ties ballast + forged spikes/fishplates)
    - PCG_Mine_02_WallTalusSpoil       (Tiered wall-foot talus spoil heaps + dark quarry wall rubble skirts)
    - PCG_Mine_03_FloorMicroRubble     (Dense blue-noise angular cobbles, quarry chips & broken slate micro-rubble)
    - PCG_Mine_04_TimberCarpentry      (Broken oak lagging planks, wooden wedges & sawed shoring offcuts near timbers)
    - PCG_Mine_05_DampMossStalagmites  (Damp wall-corner karst dripstone stalagmites + low crevice moss cushions)
    - PCG_Mine_06_IndustrialClutter    (Curated sparse coiled iron chains, splitting wedges & loose tools near work zones)
    - PCG_MineCavernMaster             (Master graph orchestrating all 6 modular subgraphs — drop into ANY Mine APCGVolume!)

Tag Contract (for Mine Room 01 & all future Mine Room 02 / Deep Shaft rooms):
  - MinePCG.Floor         : StaticMesh terrain actor(s) (complex-traced straight through ceilings & decks!)
  - MinePCG.RailSpline    : Spline actor(s) along narrow-gauge rail tracks
  - MinePCG.WallSpline    : Spline actor(s) along cavern rock wall bases / excavation faces
  - MinePCG.WalkwaySpline : Spline actor(s) along protected FPS combat & ramp walkways
  - MinePCG.TimberZone    : Structural timber actors (mezzanine, shoring bents, portals, barricades)
  - MinePCG.WorkZone      : Marker actors at industrial storytelling hubs (chute, turntable, cart, tool nook)
  - MinePCG.Exclude       : All floor props, carts, turntable, crates, barrels, boulders & posts to keep clear
"""
from __future__ import annotations

import json
from pathlib import Path
import unreal as u

SRC_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/MinePCG")
MANIFEST_PATH = SRC_ROOT / "mine-pcg-kit-manifest.json"
PROD_DIR = Path("F:/FPSGAMEData/ArtProduction/QuarryCavern/MinePCG")
PROD_DIR.mkdir(parents=True, exist_ok=True)

PCG_ROOT = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/MinePCG"
PCG_MESH_DIR = f"{PCG_ROOT}/Meshes"
PCG_GRAPH_DIR = f"{PCG_ROOT}/Graphs"

lib = u.EditorAssetLibrary
tools = u.AssetToolsHelpers.get_asset_tools()
mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)

# Unified dark-subterranean Mine Room 01 materials (ZERO blue cast, ZERO lime-green blobs, ZERO orange timber clash!)
MAT_DARK_KARST   = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/MI_CAV_R10_MineWallRock"
MAT_QUARRY_STRAT = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/MI_CAV_R10_MineWallRock"
MAT_MOSSY_BOULD  = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/MI_CAV_R10_MineBoulderDark"
MAT_DARK_WOOD    = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/M_CAV_R10_MineWeatheredOak"
MAT_SCALE_IRON   = "/Game/Props/CastingStation20260926/RealismV5/MI_DarkForgedIron"
MAT_STEEL        = "/Game/Props/CastingStation20260926/RealismV5/MI_DarkForgedIron"

SLOT_MATS = {
    "DarkKarst":    MAT_DARK_KARST,
    "QuarryStrata": MAT_QUARRY_STRAT,
    "MossyBoulder": MAT_MOSSY_BOULD,
    "DarkWood":     MAT_DARK_WOOD,
    "ScaleIron":    MAT_SCALE_IRON,
    "Steel":        MAT_STEEL,
}

# Verified reusable quarry/village/Normandy scatter meshes (all harmonized to dark charcoal slate & damp mine oak!)
REUSED = {
    "chip01":       "/Game/WorldGeneration/TemperateHills/WhiteCliffs/Meshes/Fractures/SM_QuarryChip01",
    "chip02":       "/Game/WorldGeneration/TemperateHills/WhiteCliffs/Meshes/Fractures/SM_QuarryChip02",
    "chip03":       "/Game/WorldGeneration/TemperateHills/WhiteCliffs/Meshes/Fractures/SM_QuarryChip03",
    "chip04":       "/Game/WorldGeneration/TemperateHills/WhiteCliffs/Meshes/Fractures/SM_QuarryChip04",
    "chip05":       "/Game/WorldGeneration/TemperateHills/WhiteCliffs/Meshes/Fractures/SM_QuarryChip05",
    "chip06":       "/Game/WorldGeneration/TemperateHills/WhiteCliffs/Meshes/Fractures/SM_QuarryChip06",
    "chunk_a":      "/Game/WorldGeneration/TemperateHills/VillageMasonry/SM_StoneChunkA",
    "chunk_b":      "/Game/WorldGeneration/TemperateHills/VillageMasonry/SM_StoneChunkB",
    "rubble_a":     "/Game/WorldGeneration/TemperateHills/VillageMasonry/SM_VillageWallRubbleA",
    "rubble_b":     "/Game/WorldGeneration/TemperateHills/VillageMasonry/SM_VillageWallRubbleB",
    "field_a":      "/Game/WorldGeneration/TemperateHills/VillageWindmill/Yard/Meshes/SM_MillFieldstoneA",
    "field_b":      "/Game/WorldGeneration/TemperateHills/VillageWindmill/Yard/Meshes/SM_MillFieldstoneB",
    "shore_flat":   "/Game/WorldGeneration/TemperateHills/GroundPalette/SM_ShoreLimestoneFlat",
    "shore_long":   "/Game/WorldGeneration/TemperateHills/GroundPalette/SM_ShoreLimestoneLong",
    "aband_timb":   "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/Meshes/SM_VillageAbandonedTimber",
    "carp_tools":   "/Game/WorldGeneration/TemperateHills/VillageCarpenter/Props/SM_CarpenterTools",
    "carp_chips":   "/Game/WorldGeneration/TemperateHills/VillageCarpenter/YardDetail/SM_CarpenterHewingChips",
    "carp_slivers": "/Game/WorldGeneration/TemperateHills/VillageCarpenter/YardDetail/SM_CarpenterSawSlivers",
    "norm_rubble0": "/Game/UnrealNormandy/StaticMeshes/SM_H_RubblePile_00A",
    "norm_rubble1": "/Game/UnrealNormandy/StaticMeshes/SM_H_RubblePile_01A",
    "moss":         "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R3_SinkholeGrotto/Meshes/SM_CAV_R3_moss_icelandic_cluster",
}


def must_load(path: str):
    a = u.load_asset(path.split(".")[0])
    if not a:
        raise RuntimeError(f"Missing required asset: {path}")
    return a


def save_asset(asset):
    if not lib.save_loaded_asset(asset, False):
        raise RuntimeError(f"Failed saving asset: {asset.get_path_name()}")


# -----------------------------------------------------------------------------
# 1) Import all 10 Bespoke Mine PCG Micro-Detail Meshes
# -----------------------------------------------------------------------------
def import_bespoke_kit() -> dict[str, str]:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    lib.make_directory(PCG_MESH_DIR)
    loaded_mats = {k: must_load(v) for k, v in SLOT_MATS.items()}
    imported = {}

    for key, meta in manifest["meshes"].items():
        name = meta["name"]
        fbx = meta["fbx"]
        solid = bool(meta.get("solid", False))

        task = u.AssetImportTask()
        task.filename = fbx
        task.destination_path = PCG_MESH_DIR
        task.destination_name = name
        task.replace_existing = True
        task.automated = True
        task.save = False

        opts = u.FbxImportUI()
        opts.import_mesh = True
        opts.import_materials = False
        opts.import_textures = False
        opts.import_animations = False
        opts.import_as_skeletal = False
        opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
        sm_data = opts.static_mesh_import_data
        sm_data.combine_meshes = True
        sm_data.auto_generate_collision = False
        sm_data.build_nanite = False
        sm_data.vertex_color_import_option = u.VertexColorImportOption.REPLACE
        sm_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
        task.options = opts

        tools.import_asset_tasks([task])
        sm = must_load(f"{PCG_MESH_DIR}/{name}")

        # Bind exact SM6 materials by slot name
        for idx in range(len(sm.static_materials)):
            sname = str(sm.static_materials[idx].material_slot_name)
            bound = loaded_mats.get(sname)
            if not bound:
                for mk, mv in loaded_mats.items():
                    if mk in sname:
                        bound = mv
                        break
            if not bound:
                raise RuntimeError(f"Unbound slot '{sname}' on {name}")
            sm.set_material(idx, bound)

        try:
            mesh_sub.remove_collisions(sm)
        except Exception:
            pass
        bs = sm.get_editor_property("body_setup")
        if bs:
            if solid:
                bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
            else:
                bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_DEFAULT)
            sm.set_editor_property("body_setup", bs)

        save_asset(sm)

        bb = sm.get_bounding_box()
        ue_min = [round(bb.min.x, 2), round(bb.min.y, 2), round(bb.min.z, 2)]
        ue_max = [round(bb.max.x, 2), round(bb.max.y, 2), round(bb.max.z, 2)]
        err = max(
            max(abs(ue_min[i] - meta["min_cm"][i]) for i in range(3)),
            max(abs(ue_max[i] - meta["max_cm"][i]) for i in range(3)),
        )
        print(f"[MPCG-IMP] {name} | UE={ue_min}..{ue_max} | delta={err:.2f}cm | solid={solid}")
        if err > 1.5:
            raise RuntimeError(f"Bounds mismatch on {name}: err={err:.2f}cm")
        imported[key] = sm.get_path_name().split(".")[0]

    return imported


# -----------------------------------------------------------------------------
# 2) Native UE 5.8 PCG Graph Authoring Helpers
# -----------------------------------------------------------------------------
def make_or_replace_graph(pkg_dir: str, name: str) -> u.PCGGraph:
    lib.make_directory(pkg_dir)
    full = f"{pkg_dir}/{name}"
    if lib.does_asset_exist(full):
        g = u.load_asset(full)
        if g and isinstance(g, u.PCGGraph):
            for nd in list(g.get_editor_property("nodes")):
                g.remove_node(nd)
            return g
        lib.delete_asset(full)
    g = tools.create_asset(name, pkg_dir, u.PCGGraph, u.PCGGraphFactory())
    if not g or not isinstance(g, u.PCGGraph):
        raise RuntimeError(f"Failed creating PCGGraph {full}")
    return g


def set_node_pos(node, x: int, y: int, title: str | None = None):
    try:
        node.set_node_position(int(x), int(y))
    except Exception:
        pass
    if title:
        try:
            node.set_editor_property("node_title", u.Name(title))
        except Exception:
            pass


def add_node(graph: u.PCGGraph, cls, x: int, y: int, title: str | None = None):
    nd, st = graph.add_node_of_type(cls)
    set_node_pos(nd, x, y, title)
    return nd, st


def wire(graph: u.PCGGraph, src_node, src_pin: str, dst_node, dst_pin: str):
    ok = graph.add_edge(src_node, u.Name(src_pin), dst_node, u.Name(dst_pin))
    if not ok:
        src_avail = [str(p.properties.label) for p in src_node.get_editor_property("output_pins")]
        dst_avail = [str(p.properties.label) for p in dst_node.get_editor_property("input_pins")]
        raise RuntimeError(
            f"PCG edge failed: {src_node.get_name()}.{src_pin} (avail={src_avail}) -> "
            f"{dst_node.get_name()}.{dst_pin} (avail={dst_avail})"
        )


def add_floor_ray_sampler(graph: u.PCGGraph, pts_per_m2: float, extents_cm: float, looseness: float, seed: int, x0: int, y0: int):
    """Creates a ceiling-piercing Floor WorldRayHit (filtered strictly to ActorTag='MinePCG.Floor',
    TraceComplex=True, IgnorePCGHits=True) feeding a SurfaceSampler."""
    nd_ray, st_ray = add_node(graph, u.PCGWorldRayHitSettings, x0, y0, "Floor_WorldRayHit")
    qp = st_ray.get_editor_property("query_params")
    qp.set_editor_property("actor_tag_filter", u.PCGWorldQueryFilter.INCLUDE)
    qp.set_editor_property("actor_tags_list", "MinePCG.Floor")
    qp.set_editor_property("trace_complex", True)
    qp.set_editor_property("ignore_pcg_hits", True)
    qp.set_editor_property("ignore_self_hits", True)
    qp.set_editor_property("select_landscape_hits", u.PCGWorldQuerySelectLandscapeHits.EXCLUDE)
    st_ray.set_editor_property("query_params", qp)

    nd_samp, st_samp = add_node(graph, u.PCGSurfaceSamplerSettings, x0 + 260, y0, "Floor_SurfaceSampler")
    st_samp.set_editor_property("points_per_squared_meter", float(pts_per_m2))
    st_samp.set_editor_property("point_extents", u.Vector(extents_cm, extents_cm, extents_cm))
    st_samp.set_editor_property("looseness", float(looseness))
    st_samp.set_editor_property("unbounded", False)
    st_samp.set_editor_property("seed", int(seed))
    wire(graph, nd_ray, "Out", nd_samp, "Surface")
    return nd_ray, nd_samp


def add_tagged_actor_points(graph: u.PCGGraph, tag: str, x: int, y: int, title: str, scale_bounds=None, set_bounds_half=None):
    """Fetches all world actors overlapping the PCGVolume with the given tag as SinglePoint bounds."""
    nd, st = add_node(graph, u.PCGDataFromActorSettings, x, y, title)
    asel = st.get_editor_property("actor_selector")
    asel.set_editor_property("actor_filter", u.PCGActorFilter.ALL_WORLD_ACTORS)
    asel.set_editor_property("actor_selection", u.PCGActorSelection.BY_TAG)
    asel.set_editor_property("actor_selection_tag", u.Name(tag))
    asel.set_editor_property("select_multiple", True)
    asel.set_editor_property("must_overlap_self", True)
    st.set_editor_property("actor_selector", asel)
    st.set_editor_property("mode", u.PCGGetDataFromActorMode.GET_SINGLE_POINT)
    st.set_editor_property("merge_single_point_data", True)
    st.set_editor_property("ignore_pcg_generated_components", True)
    out_nd = nd

    if scale_bounds is not None or set_bounds_half is not None:
        nd_b, st_b = add_node(graph, u.PCGBoundsModifierSettings, x + 240, y, f"{title}_Bounds")
        if set_bounds_half is not None:
            hx, hy, hz = set_bounds_half
            st_b.set_editor_property("mode", u.PCGBoundsModifierMode.SET)
            st_b.set_editor_property("bounds_min", u.Vector(-hx, -hy, -hz))
            st_b.set_editor_property("bounds_max", u.Vector(hx, hy, hz))
        else:
            sx, sy, sz = scale_bounds
            st_b.set_editor_property("mode", u.PCGBoundsModifierMode.SCALE)
            st_b.set_editor_property("bounds_min", u.Vector(sx, sy, sz))
            st_b.set_editor_property("bounds_max", u.Vector(sx, sy, sz))
        wire(graph, nd, "Out", nd_b, "In")
        out_nd = nd_b
    return out_nd


def add_tagged_spline_points(graph: u.PCGGraph, tag: str, step_cm: float, half_xy_cm: float, half_z_cm: float, x: int, y: int, title: str):
    """Fetches all Spline actors tagged `tag`, samples points every `step_cm`, and sets exact box bounds."""
    nd_sp, st_sp = add_node(graph, u.PCGGetSplineSettings, x, y, title)
    asel = st_sp.get_editor_property("actor_selector")
    asel.set_editor_property("actor_filter", u.PCGActorFilter.ALL_WORLD_ACTORS)
    asel.set_editor_property("actor_selection", u.PCGActorSelection.BY_TAG)
    asel.set_editor_property("actor_selection_tag", u.Name(tag))
    asel.set_editor_property("select_multiple", True)
    asel.set_editor_property("must_overlap_self", True)
    st_sp.set_editor_property("actor_selector", asel)

    nd_samp, st_samp = add_node(graph, u.PCGSplineSamplerSettings, x + 230, y, f"{title}_Sample")
    sp = st_samp.get_editor_property("sampler_params")
    sp.set_editor_property("dimension", u.PCGSplineSamplingDimension.ON_SPLINE)
    sp.set_editor_property("mode", u.PCGSplineSamplingMode.DISTANCE)
    sp.set_editor_property("distance_increment", float(step_cm))
    sp.set_editor_property("unbounded", False)
    st_samp.set_editor_property("sampler_params", sp)
    wire(graph, nd_sp, "Out", nd_samp, "Spline")

    nd_b, st_b = add_node(graph, u.PCGBoundsModifierSettings, x + 460, y, f"{title}_Bounds")
    st_b.set_editor_property("mode", u.PCGBoundsModifierMode.SET)
    st_b.set_editor_property("bounds_min", u.Vector(-half_xy_cm, -half_xy_cm, -half_z_cm))
    st_b.set_editor_property("bounds_max", u.Vector(half_xy_cm, half_xy_cm, half_z_cm))
    wire(graph, nd_samp, "Out", nd_b, "In")
    return nd_samp, nd_b


def add_intersection(graph: u.PCGGraph, src_a, src_b, x: int, y: int, title: str):
    """Outer Intersection: src_a -> Primary Source, src_b -> Source1 (implicitly unions multi-spline/multi-actor inputs!)."""
    nd, st = add_node(graph, u.PCGOuterIntersectionSettings, x, y, title)
    st.set_editor_property("density_function", u.PCGIntersectionDensityFunction.MINIMUM)
    st.set_editor_property("keep_zero_density_points", False)
    st.set_editor_property("ignore_pins_with_no_input", False)
    in_labels = [str(p.properties.label) for p in nd.get_editor_property("input_pins")]
    pri_pin = "Primary Source" if "Primary Source" in in_labels else in_labels[0]
    sec_pin = "Source1" if "Source1" in in_labels else (in_labels[1] if len(in_labels) > 1 else in_labels[0])
    wire(graph, src_a, "Out", nd, pri_pin)
    wire(graph, src_b, "Out", nd, sec_pin)
    return nd


def add_difference(graph: u.PCGGraph, src_nd, diff_nodes: list, x: int, y: int, title: str):
    nd, st = add_node(graph, u.PCGDifferenceSettings, x, y, title)
    st.set_editor_property("density_function", u.PCGDifferenceDensityFunction.BINARY)
    st.set_editor_property("keep_zero_density_points", False)
    wire(graph, src_nd, "Out", nd, "Source")
    for dn in diff_nodes:
        wire(graph, dn, "Out", nd, "Differences")
    return nd


def add_normal_filter(graph: u.PCGGraph, src_nd, min_nz: float, x: int, y: int, title: str):
    nd_n, st_n = add_node(graph, u.PCGNormalToDensitySettings, x, y, f"{title}_Norm")
    st_n.set_editor_property("normal", u.Vector(0.0, 0.0, 1.0))
    st_n.set_editor_property("offset", -float(min_nz))
    st_n.set_editor_property("strength", 6.0)
    st_n.set_editor_property("density_mode", u.PCGNormalToDensityMode.SET)
    wire(graph, src_nd, "Out", nd_n, "In")

    nd_f, st_f = add_node(graph, u.PCGDensityFilterSettings, x + 210, y, f"{title}_Filter")
    st_f.set_editor_property("lower_bound", 0.05)
    st_f.set_editor_property("upper_bound", 1.0)
    wire(graph, nd_n, "Out", nd_f, "In")
    return nd_f


def add_spatial_clump_filter(graph: u.PCGGraph, src_nd, freq_scale: float, lo: float, hi: float, seed: int, x: int, y: int, title: str):
    nd_sn, st_sn = add_node(graph, u.PCGSpatialNoiseSettings, x, y, f"{title}_Noise")
    st_sn.set_editor_property("mode", u.PCGSpatialNoiseMode.PERLIN2D)
    st_sn.set_editor_property("iterations", 3)
    st_sn.set_editor_property("contrast", 1.35)
    st_sn.set_editor_property("transform", u.Transform(u.Vector(0, 0, 0), u.Rotator(0, 0, 0), u.Vector(freq_scale, freq_scale, freq_scale)))
    st_sn.set_editor_property("seed", int(seed))
    wire(graph, src_nd, "Out", nd_sn, "In")

    nd_df, st_df = add_node(graph, u.PCGDensityFilterSettings, x + 220, y, f"{title}_Clip")
    st_df.set_editor_property("lower_bound", float(lo))
    st_df.set_editor_property("upper_bound", float(hi))
    wire(graph, nd_sn, "Out", nd_df, "In")
    return nd_df


def add_transform(graph: u.PCGGraph, src_nd, off_min, off_max, rot_min, rot_max, sc_min, sc_max, uniform: bool, seed: int, x: int, y: int, title: str, abs_rot: bool = True):
    """rot_min / rot_max are (pitch, yaw, roll) in degrees; explicitly mapped via UE Python keyword args."""
    nd, st = add_node(graph, u.PCGTransformPointsSettings, x, y, title)
    st.set_editor_property("offset_min", u.Vector(*off_min))
    st.set_editor_property("offset_max", u.Vector(*off_max))
    st.set_editor_property("absolute_offset", True)
    p0, y0, r0 = rot_min
    p1, y1, r1 = rot_max
    st.set_editor_property("rotation_min", u.Rotator(roll=float(r0), pitch=float(p0), yaw=float(y0)))
    st.set_editor_property("rotation_max", u.Rotator(roll=float(r1), pitch=float(p1), yaw=float(y1)))
    st.set_editor_property("absolute_rotation", bool(abs_rot))
    st.set_editor_property("scale_min", u.Vector(*sc_min))
    st.set_editor_property("scale_max", u.Vector(*sc_max))
    st.set_editor_property("uniform_scale", bool(uniform))
    st.set_editor_property("seed", int(seed))
    wire(graph, src_nd, "Out", nd, "In")
    return nd


def add_self_prune(graph: u.PCGGraph, src_nd, half_extent_cm: float, x: int, y: int, title: str):
    nd_b, st_b = add_node(graph, u.PCGBoundsModifierSettings, x, y, f"{title}_PruneBnd")
    st_b.set_editor_property("mode", u.PCGBoundsModifierMode.SET)
    st_b.set_editor_property("bounds_min", u.Vector(-half_extent_cm, -half_extent_cm, -35.0))
    st_b.set_editor_property("bounds_max", u.Vector(half_extent_cm, half_extent_cm, 35.0))
    wire(graph, src_nd, "Out", nd_b, "In")

    nd_p, st_p = add_node(graph, u.PCGSelfPruningSettings, x + 210, y, title)
    params = st_p.get_editor_property("parameters")
    params.set_editor_property("pruning_type", u.PCGSelfPruningType.LARGE_TO_SMALL)
    params.set_editor_property("randomized_pruning", True)
    st_p.set_editor_property("parameters", params)
    wire(graph, nd_b, "Out", nd_p, "In")
    return nd_p


def add_mesh_spawner(graph: u.PCGGraph, src_nd, specs: list[dict], seed: int, x: int, y: int, title: str):
    """Creates a PCGStaticMeshSpawner with HISM culling, explicit collision/nav rules & material overrides."""
    nd, st = add_node(graph, u.PCGStaticMeshSpawnerSettings, x, y, title)
    st.set_editor_property("seed", int(seed))
    st.set_editor_property("allow_merge_different_data_in_same_instanced_components", True)
    sel = st.get_editor_property("mesh_selector_parameters")
    entries = []
    for sp in specs:
        sm = must_load(sp["mesh"])
        entry = u.PCGMeshSelectorWeightedEntry()
        entry.set_editor_property("weight", int(sp.get("weight", 1)))
        desc = entry.get_editor_property("descriptor")
        desc.set_editor_property("static_mesh", sm)
        desc.set_editor_property("component_class", u.HierarchicalInstancedStaticMeshComponent)
        if sp.get("override_mats"):
            desc.set_editor_property("override_materials", [must_load(m) for m in sp["override_mats"]])
        solid = bool(sp.get("solid", False))
        cast_sh = bool(sp.get("cast_shadow", False))
        desc.set_editor_property("cast_shadow", cast_sh)
        desc.set_editor_property("cast_dynamic_shadow", cast_sh)
        desc.set_editor_property("cast_contact_shadow", True)
        desc.set_editor_property("affect_distance_field_lighting", solid)
        desc.set_editor_property("can_ever_affect_navigation", solid)
        desc.set_editor_property("instance_start_cull_distance", int(sp.get("cull_start", 3200)))
        desc.set_editor_property("instance_end_cull_distance", int(sp.get("cull_end", 4800)))
        bi = desc.get_editor_property("body_instance")
        if solid:
            bi.set_editor_property("collision_enabled", u.CollisionEnabled.QUERY_AND_PHYSICS)
            bi.set_editor_property("collision_profile_name", u.Name("BlockAll"))
        else:
            bi.set_editor_property("collision_enabled", u.CollisionEnabled.NO_COLLISION)
            bi.set_editor_property("collision_profile_name", u.Name("NoCollision"))
        desc.set_editor_property("body_instance", bi)
        entry.set_editor_property("descriptor", desc)
        entries.append(entry)
    sel.modify()
    sel.set_editor_property("mesh_entries", entries)
    wire(graph, src_nd, "Out", nd, "In")
    return nd


# -----------------------------------------------------------------------------
# 3) Build All 6 Modular Native Mine PCG Subgraphs + PCG_MineCavernMaster!
# -----------------------------------------------------------------------------
def build_layer_01_rail_ballast(kit: dict[str, str]) -> u.PCGGraph:
    g = make_or_replace_graph(PCG_GRAPH_DIR, "PCG_Mine_01_RailBallast")
    _, nd_floor = add_floor_ray_sampler(g, pts_per_m2=8.2, extents_cm=15.0, looseness=0.85, seed=1011, x0=-1200, y0=0)
    nd_excl = add_tagged_actor_points(g, "MinePCG.Exclude", -1200, 320, "Exclude_Props", scale_bounds=(1.08, 1.08, 2.0))

    # Rail outer shoulder band (48..128 cm from track centerline -> lush compacted ballast berms + oiled forged spikes!)
    _, nd_rail_outer = add_tagged_spline_points(g, "MinePCG.RailSpline", 28.0, 128.0, 220.0, -1200, -260, "Rail_OuterBand")
    _, nd_rail_inner = add_tagged_spline_points(g, "MinePCG.RailSpline", 28.0, 50.0, 220.0, -1200, -480, "Rail_InnerGauge")

    nd_band = add_intersection(g, nd_floor, nd_rail_outer, -580, -120, "Keep_RailShoulders")
    nd_clean = add_difference(g, nd_band, [nd_rail_inner, nd_excl], -340, -120, "Clear_GaugeAndProps")
    nd_norm = add_normal_filter(g, nd_clean, 0.84, -100, -120, "Shoulder_Slope")

    # Stream 1A: Broad low-profile crushed quarry ballast berms (ZERO vertical shark-fins!)
    nd_prune_a = add_self_prune(g, nd_norm, 15.0, 320, -220, "Prune_Ballast")
    nd_xf_a = add_transform(g, nd_prune_a, (0, 0, -3.2), (0, 0, -1.2), (-5, -180, -5), (5, 180, 5), (0.82, 0.82, 0.56), (1.28, 1.28, 0.84), False, 1012, 740, -220, "XF_Ballast")
    nd_sp_a = add_mesh_spawner(g, nd_xf_a, [
        {"mesh": kit["ballast_a"],     "weight": 7},
        {"mesh": kit["ballast_b"],     "weight": 8},
        {"mesh": kit["rubble"],        "weight": 4},
        {"mesh": kit["spoil_b"],       "weight": 2},
        {"mesh": REUSED["field_a"],    "weight": 3, "override_mats": [MAT_DARK_KARST]},
        {"mesh": REUSED["field_b"],    "weight": 3, "override_mats": [MAT_QUARRY_STRAT]},
        {"mesh": REUSED["shore_flat"], "weight": 3, "override_mats": [MAT_DARK_KARST]},
        {"mesh": REUSED["chip01"],     "weight": 3, "override_mats": [MAT_DARK_KARST]},
        {"mesh": REUSED["chip04"],     "weight": 3, "override_mats": [MAT_QUARRY_STRAT]},
    ], seed=1013, x=1000, y=-220, title="Spawn_RailBallast")

    # Stream 1B: Oiled dark-iron rail spikes & fishplate bars lying flat beside sleepers (override Steel -> MI_DarkForgedIron!)
    nd_sp_noise = add_spatial_clump_filter(g, nd_norm, 45.0, 0.44, 1.0, 1014, 320, 60, "Spikes_Select")
    nd_prune_b = add_self_prune(g, nd_sp_noise, 55.0, 740, 60, "Prune_Spikes")
    nd_xf_b = add_transform(g, nd_prune_b, (0, 0, -0.8), (0, 0, -0.1), (-2, -180, -2), (2, 180, 2), (0.95, 0.95, 0.95), (1.20, 1.20, 1.20), True, 1015, 1140, 60, "XF_Spikes")
    nd_sp_b = add_mesh_spawner(g, nd_xf_b, [
        {"mesh": kit["spikes"], "weight": 5, "cast_shadow": False, "cull_start": 2200, "cull_end": 3400, "override_mats": [MAT_SCALE_IRON, MAT_SCALE_IRON]},
    ], seed=1016, x=1380, y=60, title="Spawn_RailSpikes")

    # Stream 1C: Low-profile crushed ballast nested right BETWEEN sleepers inside the 96cm track gauge!
    _, nd_rail_mid = add_tagged_spline_points(g, "MinePCG.RailSpline", 32.0, 34.0, 220.0, -1200, 560, "Rail_BetweenTies")
    nd_mid_in = add_intersection(g, nd_floor, nd_rail_mid, -580, 560, "Keep_BetweenTies")
    nd_mid_cl = add_difference(g, nd_mid_in, [nd_excl], -340, 560, "Clear_MidProps")
    nd_mid_nm = add_normal_filter(g, nd_mid_cl, 0.86, -100, 560, "Mid_Slope")
    nd_mid_pr = add_self_prune(g, nd_mid_nm, 22.0, 320, 560, "Prune_MidBallast")
    nd_mid_xf = add_transform(g, nd_mid_pr, (0, 0, -3.4), (0, 0, -1.8), (-3, -180, -3), (3, 180, 3), (0.68, 0.68, 0.42), (0.96, 0.96, 0.64), False, 1017, 740, 560, "XF_MidBallast")
    nd_sp_c = add_mesh_spawner(g, nd_mid_xf, [
        {"mesh": kit["ballast_a"],     "weight": 6},
        {"mesh": kit["ballast_b"],     "weight": 4},
        {"mesh": REUSED["chip01"],     "weight": 3, "override_mats": [MAT_DARK_KARST]},
        {"mesh": REUSED["chip04"],     "weight": 3, "override_mats": [MAT_QUARRY_STRAT]},
        {"mesh": REUSED["shore_flat"], "weight": 2, "override_mats": [MAT_DARK_KARST]},
    ], seed=1018, x=1000, y=560, title="Spawn_MidTieBallast")

    wire(g, nd_sp_a, "Out", g.get_output_node(), "Out")
    wire(g, nd_sp_b, "Out", g.get_output_node(), "Out")
    wire(g, nd_sp_c, "Out", g.get_output_node(), "Out")
    save_asset(g)
    print(f"[MPCG-GRAPH] Built {g.get_path_name()}")
    return g


def build_layer_02_wall_talus(kit: dict[str, str]) -> u.PCGGraph:
    g = make_or_replace_graph(PCG_GRAPH_DIR, "PCG_Mine_02_WallTalusSpoil")
    _, nd_floor = add_floor_ray_sampler(g, pts_per_m2=5.6, extents_cm=18.0, looseness=0.92, seed=2021, x0=-1200, y0=0)
    _, nd_wall_in = add_tagged_spline_points(g, "MinePCG.WallSpline", 44.0, 138.0, 260.0, -1200, -280, "Wall_InnerBand")
    _, nd_wall_out = add_tagged_spline_points(g, "MinePCG.WallSpline", 44.0, 265.0, 260.0, -1200, -520, "Wall_OuterSkirt")
    _, nd_walk = add_tagged_spline_points(g, "MinePCG.WalkwaySpline", 50.0, 145.0, 260.0, -1200, 260, "Keepout_Walkway")
    _, nd_rail = add_tagged_spline_points(g, "MinePCG.RailSpline", 45.0, 130.0, 260.0, -1200, 480, "Keepout_Rail")
    nd_excl = add_tagged_actor_points(g, "MinePCG.Exclude", -1200, 700, "Exclude_Props", scale_bounds=(1.12, 1.12, 2.0))

    # Stream 2A: Inner heavy blasted-rock & ore spoil talus heaps directly hugging cavern rock walls
    nd_in = add_intersection(g, nd_floor, nd_wall_in, -560, -220, "Keep_InnerTalus")
    nd_in_cl = add_difference(g, nd_in, [nd_walk, nd_rail, nd_excl], -320, -220, "Clear_InnerTalus")
    nd_in_nm = add_normal_filter(g, nd_in_cl, 0.89, -80, -220, "Inner_Slope")
    nd_in_pr = add_self_prune(g, nd_in_nm, 38.0, 340, -220, "Prune_HeavyTalus")
    nd_in_xf = add_transform(g, nd_in_pr, (0, 0, -7.5), (0, 0, -4.0), (-5, -180, -5), (5, 180, 5), (0.60, 0.60, 0.56), (0.94, 0.94, 0.92), False, 2022, 760, -220, "XF_HeavyTalus")
    nd_sp_a = add_mesh_spawner(g, nd_in_xf, [
        {"mesh": kit["spoil_a"],    "weight": 6, "solid": True,  "cast_shadow": True, "cull_start": 4200, "cull_end": 6200},
        {"mesh": REUSED["rubble_a"],"weight": 3, "solid": False, "cast_shadow": True, "override_mats": [MAT_QUARRY_STRAT, MAT_DARK_KARST]},
        {"mesh": REUSED["rubble_b"],"weight": 3, "solid": False, "cast_shadow": True, "override_mats": [MAT_DARK_KARST, MAT_QUARRY_STRAT]},
        {"mesh": REUSED["chunk_a"], "weight": 3, "solid": False, "cast_shadow": True, "override_mats": [MAT_DARK_KARST, MAT_QUARRY_STRAT, MAT_DARK_KARST]},
        {"mesh": REUSED["chunk_b"], "weight": 3, "solid": False, "cast_shadow": True, "override_mats": [MAT_QUARRY_STRAT, MAT_DARK_KARST, MAT_QUARRY_STRAT]},
    ], seed=2023, x=1040, y=-220, title="Spawn_HeavyWallTalus")

    # Stream 2B: Outer spilled ore & angular rubble skirt tapering naturally into mine floor (includes scanned Normandy rubble!)
    nd_out = add_intersection(g, nd_floor, nd_wall_out, -560, 140, "Keep_OuterTalus")
    nd_out_cl = add_difference(g, nd_out, [nd_walk, nd_rail, nd_excl], -320, 140, "Clear_OuterTalus")
    nd_out_nm = add_normal_filter(g, nd_out_cl, 0.85, -80, 140, "Outer_Slope")
    nd_out_pr = add_self_prune(g, nd_out_nm, 28.0, 340, 140, "Prune_OuterSkirt")
    nd_out_xf = add_transform(g, nd_out_pr, (0, 0, -4.5), (0, 0, -1.8), (-5, -180, -5), (5, 180, 5), (0.64, 0.64, 0.52), (1.06, 1.06, 0.88), False, 2024, 760, 140, "XF_OuterSkirt")
    nd_sp_b = add_mesh_spawner(g, nd_out_xf, [
        {"mesh": kit["spoil_b"],         "weight": 5, "cast_shadow": True},
        {"mesh": kit["rubble"],          "weight": 5, "cast_shadow": False},
        {"mesh": REUSED["norm_rubble0"], "weight": 3, "cast_shadow": False, "override_mats": [MAT_DARK_KARST, MAT_DARK_KARST]},
        {"mesh": REUSED["norm_rubble1"], "weight": 3, "cast_shadow": False, "override_mats": [MAT_DARK_KARST, MAT_DARK_KARST]},
        {"mesh": REUSED["field_a"],      "weight": 3, "override_mats": [MAT_DARK_KARST]},
        {"mesh": REUSED["shore_flat"],   "weight": 3, "override_mats": [MAT_QUARRY_STRAT]},
    ], seed=2025, x=1040, y=140, title="Spawn_OuterTalusSkirt")

    wire(g, nd_sp_a, "Out", g.get_output_node(), "Out")
    wire(g, nd_sp_b, "Out", g.get_output_node(), "Out")
    save_asset(g)
    print(f"[MPCG-GRAPH] Built {g.get_path_name()}")
    return g


def build_layer_03_floor_micro_rubble(kit: dict[str, str]) -> u.PCGGraph:
    g = make_or_replace_graph(PCG_GRAPH_DIR, "PCG_Mine_03_FloorMicroRubble")
    _, nd_floor = add_floor_ray_sampler(g, pts_per_m2=6.2, extents_cm=16.0, looseness=0.92, seed=3031, x0=-1200, y0=0)
    nd_excl = add_tagged_actor_points(g, "MinePCG.Exclude", -1200, 280, "Exclude_Props", scale_bounds=(1.08, 1.08, 2.0))
    _, nd_rail = add_tagged_spline_points(g, "MinePCG.RailSpline", 36.0, 56.0, 220.0, -1200, 520, "Keepout_RailTrack")

    nd_cl = add_difference(g, nd_floor, [nd_excl, nd_rail], -660, 0, "Clear_PropsAndRails")
    nd_nm = add_normal_filter(g, nd_cl, 0.86, -420, 0, "Floor_Slope")

    # Stream 3A: Organic clumped medium angular rock/slate clusters across open mine hall (crisp spacing, keeps functional floor readable!)
    nd_sn_a = add_spatial_clump_filter(g, nd_nm, 22.0, 0.44, 1.0, 3032, -20, -180, "RubbleClumps")
    nd_pr_a = add_self_prune(g, nd_sn_a, 34.0, 400, -180, "Prune_RubbleClusters")
    nd_xf_a = add_transform(g, nd_pr_a, (0, 0, -3.2), (0, 0, -1.2), (-5, -180, -5), (5, 180, 5), (0.62, 0.62, 0.45), (1.06, 1.06, 0.76), False, 3033, 820, -180, "XF_RubbleClusters")
    nd_sp_a = add_mesh_spawner(g, nd_xf_a, [
        {"mesh": kit["rubble"],        "weight": 7},
        {"mesh": kit["ballast_a"],     "weight": 5},
        {"mesh": kit["spoil_b"],       "weight": 3},
        {"mesh": REUSED["shore_flat"], "weight": 3, "override_mats": [MAT_DARK_KARST]},
        {"mesh": REUSED["field_b"],    "weight": 3, "override_mats": [MAT_QUARRY_STRAT]},
    ], seed=3034, x=1100, y=-180, title="Spawn_FloorRubbleClusters")

    # Stream 3B: High-frequency fine angular slate chips & cobbles filling micro-relief pockets (flat Z 0.48..0.82!)
    nd_sn_b = add_spatial_clump_filter(g, nd_nm, 36.0, 0.38, 1.0, 3035, -20, 180, "FineChips")
    nd_pr_b = add_self_prune(g, nd_sn_b, 20.0, 400, 180, "Prune_FineChips")
    nd_xf_b = add_transform(g, nd_pr_b, (0, 0, -2.4), (0, 0, -0.6), (-7, -180, -7), (7, 180, 7), (0.85, 0.85, 0.48), (1.52, 1.52, 0.80), False, 3036, 820, 180, "XF_FineChips")
    nd_sp_b = add_mesh_spawner(g, nd_xf_b, [
        {"mesh": REUSED["chip01"],     "weight": 4, "override_mats": [MAT_DARK_KARST],   "cull_start": 2400, "cull_end": 3800},
        {"mesh": REUSED["chip02"],     "weight": 3, "override_mats": [MAT_QUARRY_STRAT], "cull_start": 2400, "cull_end": 3800},
        {"mesh": REUSED["chip03"],     "weight": 3, "override_mats": [MAT_DARK_KARST],   "cull_start": 2200, "cull_end": 3400},
        {"mesh": REUSED["chip04"],     "weight": 4, "override_mats": [MAT_QUARRY_STRAT], "cull_start": 2400, "cull_end": 3800},
        {"mesh": REUSED["chip06"],     "weight": 3, "override_mats": [MAT_DARK_KARST],   "cull_start": 2200, "cull_end": 3400},
        {"mesh": REUSED["field_a"],    "weight": 5, "override_mats": [MAT_DARK_KARST],   "cull_start": 2600, "cull_end": 4000},
        {"mesh": REUSED["field_b"],    "weight": 5, "override_mats": [MAT_QUARRY_STRAT], "cull_start": 2600, "cull_end": 4000},
        {"mesh": REUSED["shore_flat"], "weight": 4, "override_mats": [MAT_DARK_KARST],   "cull_start": 2400, "cull_end": 3600},
    ], seed=3037, x=1100, y=180, title="Spawn_FineQuarryChips")

    wire(g, nd_sp_a, "Out", g.get_output_node(), "Out")
    wire(g, nd_sp_b, "Out", g.get_output_node(), "Out")
    save_asset(g)
    print(f"[MPCG-GRAPH] Built {g.get_path_name()}")
    return g


def build_layer_04_timber_carpentry(kit: dict[str, str]) -> u.PCGGraph:
    g = make_or_replace_graph(PCG_GRAPH_DIR, "PCG_Mine_04_TimberCarpentry")
    _, nd_floor = add_floor_ray_sampler(g, pts_per_m2=7.2, extents_cm=18.0, looseness=0.90, seed=4041, x0=-1200, y0=0)
    nd_timb = add_tagged_actor_points(g, "MinePCG.TimberZone", -1200, -280, "TimberZones", scale_bounds=(2.10, 2.10, 2.2))
    _, nd_walk = add_tagged_spline_points(g, "MinePCG.WalkwaySpline", 50.0, 120.0, 240.0, -1200, 260, "Keepout_Walkway")
    _, nd_rail = add_tagged_spline_points(g, "MinePCG.RailSpline", 45.0, 95.0, 240.0, -1200, 480, "Keepout_Rail")
    nd_excl = add_tagged_actor_points(g, "MinePCG.Exclude", -1200, 700, "Exclude_Props", scale_bounds=(1.08, 1.08, 2.0))

    nd_in = add_intersection(g, nd_floor, nd_timb, -560, 0, "Keep_NearTimbers")
    nd_cl = add_difference(g, nd_in, [nd_walk, nd_rail, nd_excl], -320, 0, "Clear_RoutesAndProps")
    nd_nm = add_normal_filter(g, nd_cl, 0.92, -80, 0, "Timber_FlatFloor")
    nd_sn = add_spatial_clump_filter(g, nd_nm, 26.0, 0.14, 1.0, 4042, 340, 0, "Timber_Clump")
    nd_pr = add_self_prune(g, nd_sn, 36.0, 760, 0, "Prune_TimberDebris")
    nd_xf = add_transform(g, nd_pr, (0, 0, -2.4), (0, 0, -0.8), (-2, -180, -2), (2, 180, 2), (0.76, 0.76, 0.76), (1.12, 1.12, 1.08), True, 4043, 1160, 0, "XF_TimberDebris")
    nd_sp = add_mesh_spawner(g, nd_xf, [
        {"mesh": kit["planks"],          "weight": 5, "cast_shadow": True},
        {"mesh": kit["offcuts"],         "weight": 4, "cast_shadow": True},
        {"mesh": REUSED["aband_timb"],   "weight": 3, "cast_shadow": True,  "override_mats": [MAT_DARK_WOOD]},
        {"mesh": REUSED["carp_chips"],   "weight": 4, "cast_shadow": False, "override_mats": [MAT_DARK_WOOD, MAT_DARK_WOOD]},
        {"mesh": REUSED["carp_slivers"], "weight": 4, "cast_shadow": False, "override_mats": [MAT_DARK_WOOD]},
    ], seed=4044, x=1420, y=0, title="Spawn_TimberCarpentry")

    wire(g, nd_sp, "Out", g.get_output_node(), "Out")
    save_asset(g)
    print(f"[MPCG-GRAPH] Built {g.get_path_name()}")
    return g


def build_layer_05_damp_moss_stalagmites(kit: dict[str, str]) -> u.PCGGraph:
    g = make_or_replace_graph(PCG_GRAPH_DIR, "PCG_Mine_05_DampMossStalagmites")
    _, nd_floor = add_floor_ray_sampler(g, pts_per_m2=4.0, extents_cm=20.0, looseness=0.90, seed=5051, x0=-1200, y0=0)
    _, nd_wall_in = add_tagged_spline_points(g, "MinePCG.WallSpline", 44.0, 125.0, 260.0, -1200, -260, "Wall_StalagmiteZone")
    _, nd_wall_ms = add_tagged_spline_points(g, "MinePCG.WallSpline", 44.0, 250.0, 260.0, -1200, -480, "Wall_MossZone")
    _, nd_walk = add_tagged_spline_points(g, "MinePCG.WalkwaySpline", 50.0, 145.0, 260.0, -1200, 260, "Keepout_Walkway")
    _, nd_rail = add_tagged_spline_points(g, "MinePCG.RailSpline", 45.0, 135.0, 260.0, -1200, 480, "Keepout_Rail")
    nd_excl = add_tagged_actor_points(g, "MinePCG.Exclude", -1200, 700, "Exclude_Props", scale_bounds=(1.12, 1.12, 2.0))

    # Stream 5A: Upright karst dripstone mini-stalagmites nestled strictly along damp wall bases (absolute_rotation -> upright!)
    nd_st_in = add_intersection(g, nd_floor, nd_wall_in, -560, -180, "Keep_Stalagmites")
    nd_st_cl = add_difference(g, nd_st_in, [nd_walk, nd_rail, nd_excl], -320, -180, "Clear_Stalagmites")
    nd_st_nm = add_normal_filter(g, nd_st_cl, 0.90, -80, -180, "Stalag_Slope")
    nd_st_sn = add_spatial_clump_filter(g, nd_st_nm, 28.0, 0.36, 1.0, 5052, 340, -180, "Stalag_Pockets")
    nd_st_pr = add_self_prune(g, nd_st_sn, 58.0, 760, -180, "Prune_Stalagmites")
    nd_st_xf = add_transform(g, nd_st_pr, (0, 0, -5.8), (0, 0, -3.2), (-4, -180, -4), (4, 180, 4), (0.68, 0.68, 0.62), (1.16, 1.16, 1.22), False, 5053, 1160, -180, "XF_Stalagmites")
    nd_sp_a = add_mesh_spawner(g, nd_st_xf, [
        {"mesh": kit["stalagmite"], "weight": 5, "cast_shadow": True},
    ], seed=5054, x=1420, y=-180, title="Spawn_CaveStalagmites")

    # Stream 5B: Strictly horizontal low-profile damp cavern moss cushions (absolute_rotation -> NEVER tilted vertically!)
    nd_ms_in = add_intersection(g, nd_floor, nd_wall_ms, -560, 200, "Keep_MossZone")
    nd_ms_cl = add_difference(g, nd_ms_in, [nd_walk, nd_rail, nd_excl], -320, 200, "Clear_MossZone")
    nd_ms_nm = add_normal_filter(g, nd_ms_cl, 0.90, -80, 200, "Moss_FlatOnly")
    nd_ms_sn = add_spatial_clump_filter(g, nd_ms_nm, 34.0, 0.30, 1.0, 5055, 340, 200, "Moss_Pockets")
    nd_ms_pr = add_self_prune(g, nd_ms_sn, 44.0, 760, 200, "Prune_Moss")
    nd_ms_xf = add_transform(g, nd_ms_pr, (0, 0, -5.4), (0, 0, -3.8), (-2, -180, -2), (2, 180, 2), (0.16, 0.16, 0.10), (0.28, 0.28, 0.15), False, 5056, 1160, 200, "XF_Moss")
    nd_sp_b = add_mesh_spawner(g, nd_ms_xf, [
        {"mesh": REUSED["moss"], "weight": 5, "cast_shadow": False, "cull_start": 2800, "cull_end": 4400},
    ], seed=5057, x=1420, y=200, title="Spawn_DampCreviceMoss")

    wire(g, nd_sp_a, "Out", g.get_output_node(), "Out")
    wire(g, nd_sp_b, "Out", g.get_output_node(), "Out")
    save_asset(g)
    print(f"[MPCG-GRAPH] Built {g.get_path_name()}")
    return g


def build_layer_06_industrial_clutter(kit: dict[str, str]) -> u.PCGGraph:
    g = make_or_replace_graph(PCG_GRAPH_DIR, "PCG_Mine_06_IndustrialClutter")
    _, nd_floor = add_floor_ray_sampler(g, pts_per_m2=4.5, extents_cm=20.0, looseness=0.88, seed=6061, x0=-1200, y0=0)
    nd_work = add_tagged_actor_points(g, "MinePCG.WorkZone", -1200, -260, "WorkZone_Anchors", set_bounds_half=(330.0, 330.0, 220.0))
    _, nd_walk = add_tagged_spline_points(g, "MinePCG.WalkwaySpline", 50.0, 125.0, 240.0, -1200, 260, "Keepout_Walkway")
    _, nd_rail = add_tagged_spline_points(g, "MinePCG.RailSpline", 45.0, 92.0, 240.0, -1200, 480, "Keepout_Rail")
    nd_excl = add_tagged_actor_points(g, "MinePCG.Exclude", -1200, 700, "Exclude_Props", scale_bounds=(1.12, 1.12, 2.0))

    nd_in = add_intersection(g, nd_floor, nd_work, -560, 0, "Keep_WorkZones")
    nd_cl = add_difference(g, nd_in, [nd_walk, nd_rail, nd_excl], -320, 0, "Clear_WorkZones")
    nd_nm = add_normal_filter(g, nd_cl, 0.89, -80, 0, "Work_FlatFloor")
    nd_pr = add_self_prune(g, nd_nm, 78.0, 340, 0, "Prune_CuratedClutter")
    nd_xf = add_transform(g, nd_pr, (0, 0, -1.6), (0, 0, -0.4), (-2, -180, -2), (2, 180, 2), (0.90, 0.90, 0.90), (1.14, 1.14, 1.14), True, 6062, 760, 0, "XF_IndustrialClutter")
    nd_sp = add_mesh_spawner(g, nd_xf, [
        {"mesh": kit["chain_wedge"],   "weight": 6, "cast_shadow": True,  "cull_start": 2600, "cull_end": 4200, "override_mats": [MAT_SCALE_IRON, MAT_SCALE_IRON]},
        {"mesh": kit["spikes"],        "weight": 3, "cast_shadow": False, "cull_start": 2200, "cull_end": 3400, "override_mats": [MAT_SCALE_IRON, MAT_SCALE_IRON]},
        {"mesh": REUSED["carp_tools"], "weight": 2, "cast_shadow": False, "cull_start": 2200, "cull_end": 3400, "override_mats": [MAT_DARK_WOOD, MAT_DARK_WOOD, MAT_SCALE_IRON, MAT_DARK_WOOD, MAT_SCALE_IRON, MAT_SCALE_IRON]},
    ], seed=6063, x=1040, y=0, title="Spawn_IndustrialClutter")

    wire(g, nd_sp, "Out", g.get_output_node(), "Out")
    save_asset(g)
    print(f"[MPCG-GRAPH] Built {g.get_path_name()}")
    return g


def build_master_graph(subgraphs: list[tuple[str, u.PCGGraph]]) -> u.PCGGraph:
    g = make_or_replace_graph(PCG_ROOT, "PCG_MineCavernMaster")
    in_nd = g.get_input_node()
    out_nd = g.get_output_node()
    set_node_pos(in_nd, -400, 0)
    set_node_pos(out_nd, 500, 0)

    for idx, (label, child) in enumerate(subgraphs):
        y = -500 + idx * 200
        nd_sub, st_sub = add_node(g, u.PCGSubgraphSettings, 40, y, label)
        inst = st_sub.get_editor_property("subgraph_instance")
        inst.modify()
        inst.set_editor_property("graph", child)
        wire(g, nd_sub, "Out", out_nd, "Out")

    save_asset(g)
    print(f"[MPCG-MASTER] Built {g.get_path_name()} with {len(subgraphs)} modular subgraphs!")
    return g


def main():
    import os
    if os.environ.get("MINE_PCG_SKIP_MESH_IMPORT", "0") == "1":
        manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        loaded_mats = {k: must_load(v) for k, v in SLOT_MATS.items()}
        kit = {}
        for key, meta in manifest["meshes"].items():
            sm = must_load(f"{PCG_MESH_DIR}/{meta['name']}")
            # Re-bind all 10 bespoke PCG meshes to the unified Mine Room 01 palette!
            for idx in range(len(sm.static_materials)):
                sname = str(sm.static_materials[idx].material_slot_name)
                bound = loaded_mats.get(sname)
                if not bound:
                    for mk, mv in loaded_mats.items():
                        if mk in sname:
                            bound = mv
                            break
                if bound:
                    sm.set_material(idx, bound)
            save_asset(sm)
            kit[key] = sm.get_path_name().split(".")[0]
        print(f"[MPCG-IMP] Rebound & reused {len(kit)} bespoke PCG meshes with unified R10 Mine palette")
    else:
        kit = import_bespoke_kit()
    subs = [
        ("01_RailBallast",         build_layer_01_rail_ballast(kit)),
        ("02_WallTalusSpoil",      build_layer_02_wall_talus(kit)),
        ("03_FloorMicroRubble",    build_layer_03_floor_micro_rubble(kit)),
        ("04_TimberCarpentry",     build_layer_04_timber_carpentry(kit)),
        ("05_DampMossStalagmites", build_layer_05_damp_moss_stalagmites(kit)),
        ("06_IndustrialClutter",   build_layer_06_industrial_clutter(kit)),
    ]
    master = build_master_graph(subs)

    receipt = {
        "master_graph": master.get_path_name().split(".")[0],
        "subgraphs": {k: v.get_path_name().split(".")[0] for k, v in subs},
        "bespoke_meshes": kit,
        "reused_meshes": REUSED,
    }
    out_json = PROD_DIR / "mine-pcg-graphs-receipt.json"
    out_json.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"MINE_PCG_IMPORT_AND_GRAPHS_OK -> {out_json}")


if __name__ == "__main__":
    main()
