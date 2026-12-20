"""Master UE 5.8 headless authoring script for QuarryCamp-R3 (Full 3A Upgrade — isolated Stage host).

End-to-end execution (zero touch to L_ForestPathVillage.umap or QuarryPerimeter-R3!):
  1. Import all 24 Restored Arch + 8 Ruined + 5 Transport/Tool Blender 5.1 3A FBXs (with dual-state
     QRY_Weathering_R3 Restored MI_QRY_Arch_* vs Ruined MI_QRY_Ruined_* materials, M_ChapelGlass leaded
     windows, trough water, interactive door leaves & 3D stone chips) + 15 WhiteCliffs top-dusted Quixel
     3D quarry scans + rain-reactive M_QRY_StoneDustDecal & MI_QRY_SootGrimeDecal.
  2. Bake all 3 ergonomic 3P quarry worker animations on SK_Smith_Body + export exact tool grip constants.
  3. Load /Game/ForestPathStudy/VillageRegion/Quarry/L_ForestQuarry:
       - Preserve all White Cliffs rock faces, rockfalls, benches, road verge & MI_ForestQuarryWorkGround.
       - Strip obsolete placeholders + grass/chip instances inside building & dock pads.
       - Assemble ONE clean dual-state static actor `QuarryCamp_Compound` (`Tags=["QuarryCamp.R1"]`):
         * 4-Zone 3A production narrative: Western Pit (TimberSkidway + GravelScreen), Workshop Canopy &
           Rich Blacksmith Forge Interior (Bellows/CoalBunker/TongStand/IronStock/WallToolRack/Ledger/
           Glowing Forge Ember + PointLight), 2-Story Lived-In Barracks (Pitchers/Tankards/Dishes/Bread/
           DryingRack/TapCask/Firewood/2F Ledger & Bedside Lantern), Gate (HorseTrough + TallyBooth),
           3D StoneChipsScatterA/B, base-softening ferns/grass, Ruined raid storytelling props,
           Chimney Smoke + Quarry Dust UNiagaraComponents, and secondary Soot/Grime decals!
  4. Enforce 5 hard automated gates before saving L_ForestQuarry:
       - ZERO-FLOATING GROUND AUDIT (all HISM props + all 4 corners of every hero building vs runtime region.i16)
       - FULL 7-MONSTER SPAWN CLEARANCE AUDIT (hero KBoxElem + camp HISMs + White Cliffs rockfalls + cliffs + slope)
       - DUAL-STATE DOORWAY & 2F STAIRCASE WALKABILITY AUDIT (Workshop door, Shelter door & 16-step stairs!)
       - MATERIAL USAGE AUDIT (UsedWithISM, UsedWithNanite, 0 null/WorldGrid materials)
       - VRAM & TEXTURE CAP AUDIT (uncapped == 0, nanite_fail == 0, est_vram_mb <= 24.0)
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
sys.path.insert(0, str(TOOLS.parent / "VillageStable"))
sys.path.insert(0, str(TOOLS.parent / "AbandonedVillage"))

import import_quarry_camp_r1 as q_imp
import author_quarry_ops_r1 as q_ops
import stable_lighting as shop_lights
from shop_staff_light import WICK as SHOP_WICK_MAT

QRY_SRC = Path(os.environ.get("FPS_QUARRY_R1_SOURCE", "F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/QuarryCamp-R1"))
QRY_BATCH = Path(os.environ.get("FPS_QUARRY_BATCH", "F:/FPSGAMEData/ArtProduction/HillsForestPath/QuarryCamp-R1"))
PERIM_TERRAIN = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/QuarryPerimeter-R3/Terrain/region.i16")
R49_TERRAIN = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/LumberMill-R49/Terrain/region.i16")
R16_TERRAIN = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/HillsQuarryRoad-R16/region.i16")
QUARRY_MAP = "/Game/ForestPathStudy/VillageRegion/Quarry/L_ForestQuarry"

lib = u.EditorAssetLibrary
save_utils = u.EditorLoadingAndSavingUtils
actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)

QUARRY_CX_CM = -48400.0
QUARRY_CY_CM = 29000.0
QUARRY_CZ_CM = 1358.3344383239746

QUARRY_BANK_STATIONS = [
    (-6500.0, -5750.0, 5200.0),
    (-4050.0, -3450.0, 3000.0),
    (-2900.0, -2610.0, 2140.0),
    (-1950.0, -2080.0, 1780.0),
    (-1350.0, -2010.0, 1760.0),
    ( -600.0, -1940.0, 1540.0),
    (  180.0, -1830.0, 1460.0),
    (  950.0, -1570.0, 1800.0),
    ( 1640.0, -1170.0, 2100.0),
]


def cliff_toes_at_y(ly_cm: float):
    if ly_cm <= QUARRY_BANK_STATIONS[0][0]:
        return QUARRY_BANK_STATIONS[0][1], QUARRY_BANK_STATIONS[0][2]
    for i in range(1, len(QUARRY_BANK_STATIONS)):
        y0, w0, e0 = QUARRY_BANK_STATIONS[i - 1]
        y1, w1, e1 = QUARRY_BANK_STATIONS[i]
        if ly_cm <= y1:
            t = max(0.0, min(1.0, (ly_cm - y0) / max(1.0, y1 - y0)))
            s = t * t * (3.0 - 2.0 * t)
            return w0 + (w1 - w0) * s, e0 + (e1 - e0) * s
    return QUARRY_BANK_STATIONS[-1][1], QUARRY_BANK_STATIONS[-1][2]


def build_quarry_ground_sampler():
    """Exact 1:1 mirror of AForestVillageRegion::GroundHeight(X, Y) in quarry-local cm (2m outer knots!)."""
    hf_path = PERIM_TERRAIN if PERIM_TERRAIN.is_file() else (R49_TERRAIN if R49_TERRAIN.is_file() else R16_TERRAIN)
    heights = struct.unpack("<" + str(1025 * 1025) + "h", hf_path.read_bytes())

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

    def slope_deg_local(lx_cm: float, ly_cm: float) -> float:
        dx = (gz_local(lx_cm + 100.0, ly_cm) - gz_local(lx_cm - 100.0, ly_cm)) / 200.0
        dy = (gz_local(lx_cm, ly_cm + 100.0) - gz_local(lx_cm, ly_cm - 100.0)) / 200.0
        return math.degrees(math.atan(math.hypot(dx, dy)))

    return gz_local, slope_deg_local


def add_subobject(actor, cls):
    sub = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    bf = u.SubobjectDataBlueprintFunctionLibrary
    parent = sub.k2_gather_subobject_data_for_instance(actor)[0]
    handle, err = sub.add_new_subobject(u.AddNewSubobjectParams(parent_handle=parent, new_class=cls))
    obj = bf.get_associated_object(bf.get_data(handle))
    if not obj:
        raise RuntimeError(f"add_subobject({cls}) failed: {err}")
    return obj


def _in_obb(px, py, cx, cy, yaw_deg, hx, hy):
    dx, dy = px - cx, py - cy
    rad = math.radians(-yaw_deg)
    ca, sa = math.cos(rad), math.sin(rad)
    lx = dx * ca - dy * sa
    ly = dx * sa + dy * ca
    return abs(lx) <= hx and abs(ly) <= hy


def _bldg_corners_xy(origin_xy, yaw_deg, hx, hy, extra_pos_y=0.0):
    r = math.radians(yaw_deg)
    ca, sa = math.cos(r), math.sin(r)
    pts = [(origin_xy[0], origin_xy[1])]
    for bx in (-hx, hx):
        for by in (-hy, hy + extra_pos_y):
            pts.append((origin_xy[0] + bx * ca - by * sa, origin_xy[1] + bx * sa + by * ca))
    return pts


def _aabb_overlap(a0, a1, b0, b1):
    return (a0[0] < b1[0] and a1[0] > b0[0] and
            a0[1] < b1[1] and a1[1] > b0[1] and
            a0[2] < b1[2] and a1[2] > b0[2])


def _kbox_world_aabb(bx_elem, comp_tf: u.Transform):
    c = bx_elem.get_editor_property("center")
    hx = float(bx_elem.get_editor_property("x")) * 0.5
    hy = float(bx_elem.get_editor_property("y")) * 0.5
    hz = float(bx_elem.get_editor_property("z")) * 0.5
    rot = bx_elem.get_editor_property("rotation")
    q = u.Rotator(roll=float(rot.roll), pitch=float(rot.pitch), yaw=float(rot.yaw)).quaternion()
    xs, ys, zs = [], [], []
    for sx in (-hx, hx):
        for sy in (-hy, hy):
            for sz in (-hz, hz):
                local_pt = q.rotate_vector(u.Vector(sx, sy, sz)) + u.Vector(float(c.x), float(c.y), float(c.z))
                wp = comp_tf.transform_location(local_pt)
                xs.append(float(wp.x))
                ys.append(float(wp.y))
                zs.append(float(wp.z))
    return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))


# Canonical Camp Layout Coordinates (100% synced with QuarryQuestSubsystem.cpp & QuarryOperationsSubsystem.cpp!)
MW_XY = (-1240.0, -1440.0)
MW_YAW = -102.0
WS_XY = (860.0, -1220.0)
WS_YAW = 96.0
DK_XY = (920.0, -1960.0)
DK_YAW = -22.0
CS_XY = (-1420.0, 260.0)
CS_YAW = -82.0
SEAM_XY = (-1260.0, -280.0)
SEAM_YAW = -12.0
# Relocated cleanly 5.35 m clear of MasonWorkshop front doorway & 2.40 m clear of north canopy post!
CHISEL_XY = (-420.0, -1080.0)
CHISEL_YAW = 78.0
# Relocated south to (425, -2115) w/ 180 cm ramp -> 94+ cm clear of WorkerShelter SW corner & 315 cm clear of porch!
DOCK_XY = (425.0, -2115.0)
DOCK_YAW = -90.0
GATE_XY = (0.0, -2580.0)


def prune_obsolete_quarry_placeholders(world):
    obsolete_meshes = {
        "SM_QuarryRuinedShed",
        "SM_QuarryYardDerrick",
        "SM_QuarryDressingBench",
        "SM_QuarrySplitBlank",
        "SM_VillageAbandonedTimber",
    }
    clear_pads = [
        (MW_XY[0], MW_XY[1], MW_YAW, 590.0, 680.0),
        (WS_XY[0], WS_XY[1], WS_YAW, 470.0, 600.0),
        (DK_XY[0], DK_XY[1], DK_YAW, 300.0, 260.0),
        (DOCK_XY[0], DOCK_XY[1], DOCK_YAW, 500.0, 190.0),
        (CHISEL_XY[0], CHISEL_XY[1], CHISEL_YAW, 160.0, 140.0),
    ]
    removed_comps = []
    pruned_detail = 0
    for actor in actors_sub.get_all_level_actors():
        if actor.get_actor_label() != "White Cliffs working quarry":
            continue
        for hc in list(actor.get_components_by_class(u.HierarchicalInstancedStaticMeshComponent)):
            sm = hc.static_mesh
            if not sm:
                continue
            mname = sm.get_name()
            if mname in obsolete_meshes:
                hc.modify()
                hc.clear_instances()
                hc.set_visibility(False)
                hc.set_hidden_in_game(True)
                hc.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
                removed_comps.append(mname)
                continue
            if any(k in mname for k in ("Grass", "Chip", "Twig", "Hazel")):
                n = hc.get_instance_count()
                kept = []
                changed = False
                for idx in range(n):
                    tf = hc.get_instance_transform(idx, world_space=True)
                    px, py = float(tf.translation.x), float(tf.translation.y)
                    if any(_in_obb(px, py, cx, cy, yw, hx, hy) for (cx, cy, yw, hx, hy) in clear_pads):
                        pruned_detail += 1
                        changed = True
                        continue
                    kept.append(tf)
                if changed:
                    hc.modify()
                    hc.clear_instances()
                    if kept:
                        hc.add_instances(kept, False, True, False)
    print(f"[QRY-CLEAN] Cleared old placeholders={removed_comps}, pruned_pad_detail={pruned_detail}")
    return {"cleared_placeholders": removed_comps, "pruned_pad_detail": pruned_detail}


def assemble_quarry_camp_compound(world, catalog: dict):
    """Spawn ONE clean dual-state 3A static actor `QuarryCamp_Compound` inside L_ForestQuarry."""
    gz_local, slope_deg_local = build_quarry_ground_sampler()

    for a in list(actors_sub.get_all_level_actors()):
        if a.get_actor_label() == "QuarryCamp_Compound" or "QuarryCamp.R1" in map(str, a.tags):
            actors_sub.destroy_actor(a)

    comp_actor = actors_sub.spawn_actor_from_class(u.Actor, u.Vector(0.0, 0.0, 0.0))
    comp_actor.set_actor_label("QuarryCamp_Compound")
    comp_actor.set_editor_property("tags", ["QuarryCamp.R1"])
    if not comp_actor.root_component:
        add_subobject(comp_actor, u.SceneComponent)
    comp_actor.root_component.set_mobility(u.ComponentMobility.STATIC)
    comp_actor.set_actor_location(u.Vector(0.0, 0.0, 0.0), False, True)

    arch = catalog["arch"]
    ruined = catalog["ruined"]
    props = catalog["props"]

    TAG_RUIN = "QuarryCamp.Ruin"
    TAG_RESTORED = "QuarryCamp.Restored"
    TAG_SHARED = "QuarryCamp.Shared"
    TAG_SOLID = "QuarryCamp.Solid"

    def tag_component(comp, state_tag: str, solid: bool = False):
        tags = [state_tag]
        if solid:
            tags.append(TAG_SOLID)
        comp.set_editor_property("component_tags", tags)
        show_default = (state_tag != TAG_RESTORED)
        comp.set_visibility(show_default)
        comp.set_hidden_in_game(not show_default)
        if isinstance(comp, u.PrimitiveComponent):
            if show_default and solid:
                comp.set_collision_profile_name("BlockAll")
                comp.set_collision_enabled(u.CollisionEnabled.QUERY_AND_PHYSICS)
            else:
                comp.set_collision_profile_name("BlockAll" if solid else "NoCollision")
                comp.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)

    def qmesh(role, idx=0):
        ms = props[role]["meshes"]
        return ms[min(idx, len(ms) - 1)]["mesh"]

    def qscale_for_target_cm(role, target_max_dim_cm: float, idx=0) -> float:
        sz = props[role]["meshes"][min(idx, len(props[role]["meshes"]) - 1)]["size_cm"]
        m = max(1.0, max(sz))
        return max(0.01, min(6.0, target_max_dim_cm / m))

    P = {
        # Quarry R3 Blender 3A Architecture & Props
        "loading_platform": arch["SM_QRY_LoadingPlatform"]["mesh"],
        "camp_gate_arch": arch["SM_QRY_CampGateArch"]["mesh"],
        "camp_fence_panel": arch["SM_QRY_CampFencePanel"]["mesh"],
        "camp_fence_post": arch["SM_QRY_CampFencePost"]["mesh"],
        "chisel_station": "/Game/ForestPathStudy/VillageRegion/Quarry/WorkersR2/SM_QRY_MasonBench.SM_QRY_MasonBench",
        "mining_seam": arch["SM_QRY_MiningRockSeam"]["mesh"],
        "ashlar_a": arch["SM_QRY_AshlarStackA"]["mesh"],
        "ashlar_b": arch["SM_QRY_AshlarStackB"]["mesh"],
        "stone_chips_a": arch["SM_QRY_StoneChipsScatterA"]["mesh"],
        "stone_chips_b": arch["SM_QRY_StoneChipsScatterB"]["mesh"],
        "timber_skidway": arch["SM_QRY_TimberSkidway"]["mesh"],
        "gravel_screen": arch["SM_QRY_GravelScreen"]["mesh"],
        "horse_trough": arch["SM_QRY_HorseTrough"]["mesh"],
        "tally_booth": arch["SM_QRY_TallyBooth"]["mesh"],
        "carved_workpieces": arch["SM_QRY_CarvedWorkpieces"]["mesh"],
        "wall_tool_rack": arch["SM_QRY_WallToolRack"]["mesh"],
        # Ruined Blender 3A
        "ruin_gate_arch": ruined["SM_QRY_CampGateArch_Ruined"]["mesh"],
        "ruin_fence_panel": ruined["SM_QRY_CampFencePanel_Ruined"]["mesh"],
        "rubble_a": ruined["SM_QRY_StoneRubblePileA"]["mesh"],
        "rubble_b": ruined["SM_QRY_StoneRubblePileB"]["mesh"],
        # Quixel 3D Scans
        "q_slab_a": qmesh("quarry_limestone_slab_a"),
        "q_slab_b": qmesh("quarry_limestone_slab_b"),
        "q_hist_slab": qmesh("quarry_historic_slab"),
        "q_step": qmesh("quarry_stone_step"),
        "q_wall_blk": qmesh("quarry_wall_block"),
        "q_rocks0": qmesh("quarry_limestone_rocks", 0),
        "q_rocks1": qmesh("quarry_limestone_rocks", 1),
        "q_rubble0": qmesh("quarry_limestone_rubble", 0),
        "q_rubble1": qmesh("quarry_limestone_rubble", 1),
        "q_mallet": qmesh("quarry_mason_mallet"),
        "q_hammer": qmesh("quarry_iron_hammer"),
        "q_shovel": qmesh("quarry_iron_shovel"),
        "q_prybar": qmesh("quarry_prybar"),
        "q_pulley": qmesh("quarry_double_pulley"),
        "q_rope": qmesh("quarry_rope_coil"),
        "q_barrow": qmesh("quarry_wheelbarrow"),
        "q_bucket": qmesh("quarry_wood_bucket"),
        # Resident Lumber Mill Quixel 3A Scans & Village Props (+0.00 MB extra Quarry VRAM, 100% ISM+Nanite verified!)
        "lm_firewood0": "/Game/ForestPathStudy/VillageRegion/LumberMill/Props/lumber_firewood_pack_vbwhfi1iw/vbwhfi1iw_tier_2/StaticMeshes/vbwhfi1iw_LOD0_TIER2_000.vbwhfi1iw_LOD0_TIER2_000",
        "lm_firewood1": "/Game/ForestPathStudy/VillageRegion/LumberMill/Props/lumber_firewood_pack_vbwhfi1iw/vbwhfi1iw_tier_2/StaticMeshes/vbwhfi1iw_LOD0_TIER2_001.vbwhfi1iw_LOD0_TIER2_001",
        "lm_logpile1": "/Game/ForestPathStudy/VillageRegion/LumberMill/Props/lumber_logpile_s1_SM/SM_xg4lbews_tier_2/StaticMeshes/SM_SM_xg4lbews_tier_2.SM_SM_xg4lbews_tier_2",
        "lm_logpile2": "/Game/ForestPathStudy/VillageRegion/LumberMill/Props/lumber_logpile_s2_SM/SM_xg4kedss_tier_2/StaticMeshes/SM_SM_xg4kedss_tier_2.SM_SM_xg4kedss_tier_2",
        "lm_bench": "/Game/ForestPathStudy/VillageRegion/LumberMill/Props/prop_bench_wjfjahl/wjfjahl_tier_2/StaticMeshes/SM_wjfjahl_tier_2.SM_wjfjahl_tier_2",
        "lm_chair": "/Game/ForestPathStudy/VillageRegion/LumberMill/Props/prop_chair_ukipagtbw/ukipagtbw_tier_2/StaticMeshes/SM_ukipagtbw_tier_2.SM_ukipagtbw_tier_2",
        "lm_shelf": "/Game/ForestPathStudy/VillageRegion/LumberMill/Props/prop_shelf_vlwmahl/vlwmahl_tier_2/StaticMeshes/SM_vlwmahl_tier_2.SM_vlwmahl_tier_2",
        "lm_ladder": "/Game/ForestPathStudy/VillageRegion/LumberMill/Props/prop_ladder_ukimedmaw/ukimedmaw_tier_2/StaticMeshes/SM_ukimedmaw_tier_2.SM_ukimedmaw_tier_2",
        "lm_sack": "/Game/ForestPathStudy/VillageRegion/LumberMill/Props/prop_sack_SM/SM_xiwoaii_tier_2/StaticMeshes/SM_SM_xiwoaii_tier_2.SM_SM_xiwoaii_tier_2",
        "lm_wedge": "/Game/ForestPathStudy/VillageRegion/LumberMill/Props/tool_wedge_SM/SM_tkqmdaniw_tier_2/StaticMeshes/SM_SM_tkqmdaniw_tier_2.SM_SM_tkqmdaniw_tier_2",
        "carp_tools": "/Game/WorldGeneration/TemperateHills/VillageCarpenter/Props/SM_CarpenterTools.SM_CarpenterTools",
        "hinge_tray": "/Game/WorldGeneration/TemperateHills/VillageCarpenter/InteriorR1/SM_CarpenterHingeTray.SM_CarpenterHingeTray",
        "peg_bin": "/Game/WorldGeneration/TemperateHills/VillageCarpenter/InteriorR1/SM_CarpenterPegBin.SM_CarpenterPegBin",
        "offcut_crib": "/Game/WorldGeneration/TemperateHills/VillageCarpenter/YardDetail/SM_CarpenterOffcutCrib.SM_CarpenterOffcutCrib",
        "bunk_bed": "/Game/ForestPathStudy/VillageRegion/LumberMill/Arch/SM_LM_BunkBed.SM_LM_BunkBed",
        "timber_bed": "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/ArtPassR2/Meshes/SM_VillageTimberBed.SM_VillageTimberBed",
        "oak_table": "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/ArtPassR2/Meshes/SM_VillageOakTable.SM_VillageOakTable",
        "oak_shelf": "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/ArtPassR2/Meshes/SM_VillageOakShelf.SM_VillageOakShelf",
        "tavern_table": "/Game/WorldGeneration/VillageTavern/Furniture/SM_TavernTable.SM_TavernTable",
        "tavern_stool": "/Game/WorldGeneration/VillageTavern/Furniture/SM_TavernStool.SM_TavernStool",
        "cupboard": "/Game/WorldGeneration/VillageTavern/Inn/SM_InnCupboard_JoineryR4.SM_InnCupboard_JoineryR4",
        "bowl": "/Game/WorldGeneration/VillageTavern/DiningBowls/SM_TavernEatingBowl.SM_TavernEatingBowl",
        "stew_bowl": "/Game/WorldGeneration/VillageTavern/DiningBowls/SM_TavernStewBowl.SM_TavernStewBowl",
        "chest": "/Game/WorldGeneration/TemperateHills/VillageCarpenter/InteriorR1/SM_CarpenterJoinersChest.SM_CarpenterJoinersChest",
        "stacked_cases": "/Game/WorldGeneration/TemperateHills/VillageCarpenter/InteriorR1/SM_CarpenterStackedCases.SM_CarpenterStackedCases",
        "wash_barrel": "/Game/WorldGeneration/TemperateHills/VillageCarpenter/InteriorR1/SM_CarpenterWashBarrel.SM_CarpenterWashBarrel",
        "grain_sack": "/Game/WorldGeneration/TemperateHills/VillageBakery/Grain/SM_BakeryGrainSack.SM_BakeryGrainSack",
        "lamp_post": "/Game/WorldGeneration/TemperateHills/VillageStable/PropsR43/SM_Stable_YardLampPost.SM_Stable_YardLampPost",
        "mill_barrow": "/Game/WorldGeneration/TemperateHills/VillageWindmill/Yard/Meshes/SM_MillBarrow.SM_MillBarrow",
        # R3 Rich Forge, Living Barracks & Raid Ruin Resident Props (+0.00 MB VRAM, 100% path-verified!)
        "smith_bellows": "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/Workfloor/SM_SmithBellows.SM_SmithBellows",
        "smith_coal_bunker": "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/Workfloor/SM_SmithCoalBunker.SM_SmithCoalBunker",
        "smith_tong_stand": "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/TradeSign/SM_SmithTongStand.SM_SmithTongStand",
        "iron_stock": "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/ArtPassR2/Meshes/SM_VillageIronStock.SM_VillageIronStock",
        "log_stack": "/Game/WorldGeneration/TemperateHills/VillageCarpenter/Props/SM_CarpenterLogStack.SM_CarpenterLogStack",
        "seasoning_boards": "/Game/WorldGeneration/TemperateHills/VillageCarpenter/YardDetail/SM_CarpenterSeasoningBoards.SM_CarpenterSeasoningBoards",
        "ledger_desk": "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Meshes/SM_Warehouse_LedgerDeskSet.SM_Warehouse_LedgerDeskSet",
        "sack_bale": "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Meshes/SM_Warehouse_SackBaleStack.SM_Warehouse_SackBaleStack",
        "bread_loaf": "/Game/WorldGeneration/TemperateHills/VillageBakery/Furnishings/SM_BakeryCounterBread.SM_BakeryCounterBread",
        "pitcher": "/Game/WorldGeneration/VillageTavern/StonewareDetail/SM_TavernPitcher.SM_TavernPitcher",
        "tankard": "/Game/WorldGeneration/VillageTavern/StonewareDetail/SM_TavernTankard.SM_TavernTankard",
        "dish": "/Game/WorldGeneration/VillageTavern/StonewareDetail/SM_TavernDish.SM_TavernDish",
        "spoon": "/Game/WorldGeneration/VillageTavern/EatingUtensils/SM_TavernWoodSpoon.SM_TavernWoodSpoon",
        "tables_board": "/Game/WorldGeneration/VillageTavern/TableGame/SM_TavernTablesBoard.SM_TavernTablesBoard",
        "tables_board_ruin": "/Game/WorldGeneration/VillageTavern/TableGame/SM_TavernTablesBoardRuined.SM_TavernTablesBoardRuined",
        "drying_rack": "/Game/WorldGeneration/VillageTavern/DryingRack/SM_TavernDryingRack.SM_TavernDryingRack",
        "drying_rack_ruin": "/Game/WorldGeneration/VillageTavern/DryingRack/SM_TavernDryingRackRuined.SM_TavernDryingRackRuined",
        "tap_cask": "/Game/WorldGeneration/VillageTavern/Service/SM_TavernTapCask.SM_TavernTapCask",
        "broken_bowl": "/Game/WorldGeneration/VillageTavern/DiningBowls/SM_TavernBrokenBowl.SM_TavernBrokenBowl",
        "broken_stool": "/Game/WorldGeneration/VillageTavern/Furniture/SM_TavernBrokenStool.SM_TavernBrokenStool",
        "broken_table": "/Game/WorldGeneration/VillageTavern/Furniture/SM_TavernBrokenTable.SM_TavernBrokenTable",
        "sherd": "/Game/WorldGeneration/VillageTavern/StonewareDetail/SM_TavernSherd.SM_TavernSherd",
        # Base-softening woodland grass tufts (matched 1:1 with HillsLandscape GrassCover materials, +0.00 MB VRAM!)
        "fern_a": "/Game/WorldGeneration/TemperateHills/WetForest/CarpetGrass/SM_RainforestGrassSpreading.SM_RainforestGrassSpreading",
        "fern_b": "/Game/WorldGeneration/TemperateHills/WetForest/CarpetGrass/SM_RainforestGrassTall.SM_RainforestGrassTall",
        "grass_tuft": "/Game/WorldGeneration/TemperateHills/WetForest/CarpetGrass/SM_RainforestGrassLow.SM_RainforestGrassLow",
    }

    sm_cache, box_cache = {}, {}
    for k, mpath in P.items():
        sm = u.load_asset(mpath)
        if isinstance(sm, u.StaticMesh):
            sm_cache[k] = sm
            bb = sm.get_bounding_box()
            box_cache[k] = (float(bb.min.x), float(bb.min.y), float(bb.min.z), float(bb.max.x), float(bb.max.y), float(bb.max.z))
        else:
            print(f"[QRY-WARN] Optional mesh missing ({k}): {mpath}")

    # =========================================================================
    # 1) HERO DUAL-STATE STRUCTURES (Exact Corner-Checked Ground Seating + KEYWORD Rotators!)
    # =========================================================================
    DZ_BLDG = 22.0
    mw_corners = _bldg_corners_xy(MW_XY, MW_YAW, 480.0, 330.0, extra_pos_y=300.0)
    MW_Z = max(gz_local(x, y) for x, y in mw_corners) + DZ_BLDG

    ws_corners = _bldg_corners_xy(WS_XY, WS_YAW, 350.0, 390.0, extra_pos_y=160.0)
    WS_Z = max(gz_local(x, y) for x, y in ws_corners) + DZ_BLDG

    dk_corners = _bldg_corners_xy(DK_XY, DK_YAW, 220.0, 180.0)
    DK_Z = min(gz_local(x, y) for x, y in dk_corners)

    cs_corners = _bldg_corners_xy(CS_XY, CS_YAW, 225.0, 80.0)
    CS_Z = min(gz_local(x, y) for x, y in cs_corners)

    restored_heroes = [
        ("SM_QRY_MasonWorkshop", (MW_XY[0], MW_XY[1], MW_Z), MW_YAW, mw_corners, -140.0),
        ("SM_QRY_WorkerShelter", (WS_XY[0], WS_XY[1], WS_Z), WS_YAW, ws_corners, -140.0),
        ("SM_QRY_HeavyDerrick",  (DK_XY[0], DK_XY[1], DK_Z), DK_YAW, dk_corners, -100.0),
        ("SM_QRY_CliffScaffold", (CS_XY[0], CS_XY[1], CS_Z), CS_YAW, cs_corners, -110.0),
    ]
    ruined_heroes = [
        ("SM_QRY_MasonWorkshop_Ruined", (MW_XY[0], MW_XY[1], MW_Z), MW_YAW, mw_corners, -140.0),
        ("SM_QRY_WorkerShelter_Ruined", (WS_XY[0], WS_XY[1], WS_Z), WS_YAW, ws_corners, -140.0),
        ("SM_QRY_HeavyDerrick_Ruined",  (DK_XY[0], DK_XY[1], DK_Z), DK_YAW, dk_corners, -100.0),
        ("SM_QRY_CliffScaffold_Ruined", (CS_XY[0], CS_XY[1], CS_Z), CS_YAW, cs_corners, -110.0),
    ]

    bldg_ground_audit = []
    for is_ruin, hlist in ((False, restored_heroes), (True, ruined_heroes)):
        src_dict = ruined if is_ruin else arch
        st_tag = TAG_RUIN if is_ruin else TAG_RESTORED
        for bname, (lx, ly, lz), yaw, corners_xy, skirt_z in hlist:
            sm = u.load_asset(src_dict[bname]["mesh"])
            smc = add_subobject(comp_actor, u.StaticMeshComponent)
            smc.set_mobility(u.ComponentMobility.STATIC)
            smc.set_static_mesh(sm)
            smc.set_relative_location_and_rotation(
                u.Vector(lx, ly, lz), u.Rotator(roll=0.0, pitch=0.0, yaw=yaw), False, True
            )
            smc.set_cast_shadow(True)
            smc.set_editor_property("can_ever_affect_navigation", True)
            smc.set_editor_property("ld_max_draw_distance", 28000.0)
            smc.set_editor_property("visible_in_ray_tracing", False)
            smc.set_editor_property("receives_decals", False)
            tag_component(smc, st_tag, solid=True)
            corner_zs = [gz_local(cx, cy) for cx, cy in corners_xy]
            min_gz, max_gz = min(corner_zs), max(corner_zs)
            found_bot_z = lz + skirt_z
            gap_worst = found_bot_z - min_gz
            bldg_ground_audit.append({
                "mesh": bname, "xy": [round(lx, 1), round(ly, 1)], "yaw": yaw,
                "z_origin": round(lz, 1), "ground_range": [round(min_gz, 1), round(max_gz, 1)],
                "skirt_burial_cm": round(-gap_worst, 1),
            })

    def bldg_to_quarry(origin_xy, origin_z, yaw_deg, bx, by, bz):
        r = math.radians(yaw_deg)
        ca, sa = math.cos(r), math.sin(r)
        return (origin_xy[0] + bx * ca - by * sa, origin_xy[1] + bx * sa + by * ca, origin_z + bz)

    # =========================================================================
    # 2) HISM PROP ACCUMULATOR & ZERO-FLOATING GROUNDING HELPER
    # =========================================================================
    TIER_CFG = {
        "hero":    dict(cull_start=11000, cull_end=15000, shadow=True,  col="BlockAll",    nav=True,  df=False),
        "medium":  dict(cull_start=6000,  cull_end=8200,  shadow=True,  col="BlockAll",    nav=False, df=False),
        "clutter": dict(cull_start=3400,  cull_end=4800,  shadow=False, col="NoCollision", nav=False, df=False),
    }
    hism_buckets = defaultdict(list)
    grounding_audit = []
    exterior_props_audit = []

    def _rot_aabb(bx0, by0, bz0, bx1, by1, bz1, sx, sy, sz, pitch, yaw, roll):
        q = u.Rotator(roll=roll, pitch=pitch, yaw=yaw).quaternion()
        mnx = mny = mnz = 1e9
        mxx = mxy = mxz = -1e9
        for px in (bx0 * sx, bx1 * sx):
            for py in (by0 * sy, by1 * sy):
                for pz in (bz0 * sz, bz1 * sz):
                    v = q.rotate_vector(u.Vector(px, py, pz))
                    mnx = min(mnx, v.x); mny = min(mny, v.y); mnz = min(mnz, v.z)
                    mxx = max(mxx, v.x); mxy = max(mxy, v.y); mxz = max(mxz, v.z)
        return mnx, mny, mnz, mxx, mxy, mxz

    def place(key: str, tier: str, lx: float, ly: float, surf_z: float,
              yaw: float = 0.0, scale: float = 1.0, pitch: float = 0.0, roll: float = 0.0,
              embed: float = 0.5, use_terrain: bool = False, pivot_z_at_ground: bool = False,
              scale_xyz=None, state_tag: str = TAG_RESTORED, mounted: bool = False):
        if key not in sm_cache:
            return
        bx0, by0, bz0, bx1, by1, bz1 = box_cache[key]
        sx, sy, sz = scale_xyz if scale_xyz is not None else (scale, scale, scale)
        mnx, mny, mnz, mxx, mxy, mxz = _rot_aabb(bx0, by0, bz0, bx1, by1, bz1, sx, sy, sz, pitch, yaw, roll)
        if use_terrain:
            hx = max(12.0, min(140.0, 0.45 * (mxx - mnx)))
            hy = max(12.0, min(140.0, 0.45 * (mxy - mny)))
            z_base = min(
                gz_local(lx, ly),
                gz_local(lx - hx, ly - hy), gz_local(lx + hx, ly - hy),
                gz_local(lx - hx, ly + hy), gz_local(lx + hx, ly + hy),
            )
        else:
            z_base = surf_z
        z_pos = (z_base - embed) if pivot_z_at_ground else (z_base - mnz - embed)
        loc = u.Vector(lx, ly, z_pos) if pivot_z_at_ground else u.Vector(lx - 0.5 * (mnx + mxx), ly - 0.5 * (mny + mxy), z_pos)
        rot_kw = u.Rotator(roll=roll, pitch=pitch, yaw=yaw)
        tf_inst = u.Transform(location=loc, rotation=rot_kw, scale=u.Vector(sx, sy, sz))
        hism_buckets[(state_tag, key, tier)].append(tf_inst)
        actual_bot = z_pos + mnz
        grounding_audit.append({
            "state": state_tag, "key": key, "tier": tier,
            "xy": [round(lx, 1), round(ly, 1)], "z_surf": round(z_base, 1),
            "bot_z": round(actual_bot, 1), "gap_cm": round(actual_bot - z_base, 2),
            "mounted": mounted,
        })
        if use_terrain and state_tag == TAG_RESTORED and tier in ("hero", "medium"):
            a0 = (float(loc.x) + mnx, float(loc.y) + mny, float(loc.z) + mnz)
            a1 = (float(loc.x) + mxx, float(loc.y) + mxy, float(loc.z) + mxz)
            exterior_props_audit.append((key, tf_inst, (bx0, by0, bz0, bx1, by1, bz1), a0, a1))

    S = {
        "q_slab_a": qscale_for_target_cm("quarry_limestone_slab_a", 165.0),
        "q_slab_b": qscale_for_target_cm("quarry_limestone_slab_b", 155.0),
        "q_hist_slab": qscale_for_target_cm("quarry_historic_slab", 145.0),
        "q_step": qscale_for_target_cm("quarry_stone_step", 135.0),
        "q_wall_blk": qscale_for_target_cm("quarry_wall_block", 125.0),
        "q_rocks0": qscale_for_target_cm("quarry_limestone_rocks", 115.0, 0),
        "q_rocks1": qscale_for_target_cm("quarry_limestone_rocks", 95.0, 1),
        "q_rubble0": qscale_for_target_cm("quarry_limestone_rubble", 120.0, 0),
        "q_rubble1": qscale_for_target_cm("quarry_limestone_rubble", 105.0, 1),
        "q_mallet": qscale_for_target_cm("quarry_mason_mallet", 38.0),
        "q_hammer": qscale_for_target_cm("quarry_iron_hammer", 36.0),
        "q_shovel": qscale_for_target_cm("quarry_iron_shovel", 112.0),
        "q_prybar": qscale_for_target_cm("quarry_prybar", 92.0),
        "q_pulley": qscale_for_target_cm("quarry_double_pulley", 42.0),
        "q_rope": qscale_for_target_cm("quarry_rope_coil", 58.0),
        "q_barrow": qscale_for_target_cm("quarry_wheelbarrow", 148.0),
        "q_bucket": qscale_for_target_cm("quarry_wood_bucket", 38.0),
    }

    # =========================================================================
    # 3) RESTORED CAMP LAYOUT (QuarryCamp.Restored — 4-Zone 3A Production Narrative!)
    # =========================================================================
    # Zone 4: Camp Gate, Horse Watering Trough & Hitching Rail, Tally Booth & Perimeter Fence
    GATE_X, GATE_Y = GATE_XY
    GATE_Z = min(gz_local(GATE_X - 294.0, GATE_Y), gz_local(GATE_X, GATE_Y), gz_local(GATE_X + 294.0, GATE_Y))
    place("camp_gate_arch", "hero", GATE_X, GATE_Y, GATE_Z, yaw=0.0, embed=0.0, pivot_z_at_ground=True)
    place("horse_trough", "hero", -520.0, -2310.0, 0.0, yaw=22.0, embed=3.0, use_terrain=True)
    place("tally_booth", "hero", 715.0, -2365.0, 0.0, yaw=-24.0, embed=4.0, use_terrain=True)
    place("seasoning_boards", "medium", -1340.0, -2260.0, 0.0, yaw=16.0, scale=0.88, embed=2.5, use_terrain=True)

    PANEL_BAY = 240.0
    def add_fence_run(p0, p1, ruined_mode=False, breach_idxs=(), broken_idxs=(), close_post=True):
        x0, y0 = p0; x1, y1 = p1
        dx, dy = x1 - x0, y1 - y0
        dist = math.hypot(dx, dy)
        n_seg = max(1, int(round(dist / PANEL_BAY)))
        ux, uy = dx / dist, dy / dist
        seg_d = dist / n_seg
        sx_bay = seg_d / PANEL_BAY
        yaw_f = math.degrees(math.atan2(uy, ux))
        st = TAG_RUIN if ruined_mode else TAG_RESTORED
        for k in range(n_seg):
            if ruined_mode and k in breach_idxs:
                continue
            px0, py0 = x0 + ux * (k * seg_d), y0 + uy * (k * seg_d)
            px1, py1 = x0 + ux * ((k + 1) * seg_d), y0 + uy * ((k + 1) * seg_d)
            z0, z1 = gz_local(px0, py0), gz_local(px1, py1)
            pitch_f = max(-14.0, min(14.0, math.degrees(math.atan2(z1 - z0, seg_d))))
            if ruined_mode and (k in broken_idxs or (k + 1) in breach_idxs):
                place("ruin_fence_panel", "hero", px0, py0, z0, yaw=yaw_f, pitch=pitch_f, embed=2.0,
                      pivot_z_at_ground=True, scale_xyz=(sx_bay, 1.0, 1.0), state_tag=st)
            else:
                roll_f = (4.5 if k % 2 == 0 else -4.0) if ruined_mode else 0.0
                place("camp_fence_panel", "hero", px0, py0, z0, yaw=yaw_f, pitch=pitch_f, roll=roll_f, embed=1.0,
                      pivot_z_at_ground=True, scale_xyz=(sx_bay, 1.0, 1.0), state_tag=st)
        if close_post:
            place("camp_fence_post", "hero", x1, y1, gz_local(x1, y1), yaw=yaw_f, roll=(4.0 if ruined_mode else 0.0),
                  embed=1.0, pivot_z_at_ground=True, state_tag=st)

    add_fence_run((-1740.0, -2420.0), (-318.0, -2580.0), ruined_mode=False, close_post=False)
    add_fence_run((318.0, -2580.0), (1500.0, -2420.0), ruined_mode=False, close_post=True)

    # Zone 1: Western Extraction Pit (Mining Seam, Timber Skidway, Gravel Screen, Raw Quarried Slabs & Shoring Timber!)
    place("mining_seam", "hero", SEAM_XY[0], SEAM_XY[1], gz_local(*SEAM_XY), yaw=SEAM_YAW, embed=0.0, pivot_z_at_ground=True, state_tag=TAG_SHARED)
    place("timber_skidway", "hero", -880.0, -160.0, 0.0, yaw=-64.0, embed=3.0, use_terrain=True)
    place("gravel_screen", "hero", -975.0, 145.0, 0.0, yaw=32.0, embed=4.0, use_terrain=True)
    place("lm_logpile1", "medium", -1340.0, -640.0, 0.0, yaw=-82.0, scale=1.35, embed=2.5, use_terrain=True)
    place("lm_logpile2", "medium", -1290.0, -560.0, 0.0, yaw=-76.0, scale=1.28, embed=2.5, use_terrain=True)
    place("q_slab_a", "hero", -1110.0, 395.0, 0.0, yaw=18.0, scale=S["q_slab_a"], embed=4.5, use_terrain=True)
    place("q_slab_b", "hero", -860.0, 360.0, 0.0, yaw=-26.0, scale=S["q_slab_b"], embed=4.5, use_terrain=True)

    # Active Work Stations (1:1 synced with QuarryOperationsSubsystem.cpp!)
    place("chisel_station", "hero", -424.890738, -1078.960442, gz_local(*CHISEL_XY), yaw=CHISEL_YAW, embed=0.0, pivot_z_at_ground=True)
    dock_z = min(gz_local(DOCK_XY[0], DOCK_XY[1] - 200.0), gz_local(*DOCK_XY), gz_local(DOCK_XY[0], DOCK_XY[1] + 200.0))
    place("loading_platform", "hero", DOCK_XY[0], DOCK_XY[1], dock_z, yaw=DOCK_YAW, embed=0.0, pivot_z_at_ground=True)

    # Zone 2: Mason Workshop Canopy (outside over terrain!) + Rich 3A Blacksmith/Mason Interior (clear of 240 cm door & steps!)
    cwx, cwy, _ = bldg_to_quarry(MW_XY, MW_Z, MW_YAW, -295.0, 468.0, 0.0)
    place("carved_workpieces", "medium", cwx, cwy, 0.0, yaw=MW_YAW + 4.0, embed=3.0, use_terrain=True)
    cbx, cby, _ = bldg_to_quarry(MW_XY, MW_Z, MW_YAW, 275.0, 478.0, 0.0)
    place("q_hist_slab", "medium", cbx, cby, 0.0, yaw=MW_YAW - 12.0, scale=S["q_hist_slab"] * 0.85, embed=3.5, use_terrain=True)

    for key, tier, bx, by, bz, lyaw, sc, mnt in [
        # West Forge bay (-X: bellows aimed into forge side, coal bunker, tong stand, bar iron stock, firewood!)
        ("smith_bellows",     "medium", -358.0, -148.0, 16.0, 112.0, 0.90, False),
        ("smith_coal_bunker", "medium", -255.0, -222.0, 16.0,   4.0, 0.92, False),
        ("smith_tong_stand",  "medium", -302.0,  132.0, 16.0, -18.0, 0.94, False),
        ("iron_stock",        "clutter", -240.0, -135.0, 16.0, 14.0, 0.96, False),
        ("lm_logpile1",       "medium", -312.0,  228.0, 16.0,   6.0, 0.92, False),
        # East Storage bay (+X: aged weathered sacks, joiner's chest, barrels & ladder — zero bright new orange crates!)
        ("sack_bale",         "medium",  350.0,  185.0, 16.0,  12.0, 0.92, False),
        ("chest",             "medium",  260.0,  218.0, 16.0, -14.0, 0.92, False),
        ("wash_barrel",       "medium",  370.0,  -95.0, 16.0,  25.0, 0.92, False),
        ("offcut_crib",       "medium",  272.0,  -55.0, 16.0, -90.0, 0.86, False),
        ("sack_bale",         "medium",  352.0, -196.0, 16.0, -18.0, 0.92, False),
        ("lm_sack",           "medium",  264.0, -218.0, 16.0,  36.0, 1.00, False),
        ("lm_sack",           "medium",  304.0, -242.0, 16.0, -22.0, 0.94, False),
        ("peg_bin",           "clutter", -176.0, -238.0, 16.0,  18.0, 0.94, False),
        # Tools & ropes
        ("q_rope",            "clutter", -225.0, 205.0, 16.0,  22.0, S["q_rope"], False),
        ("q_bucket",          "clutter", -285.0, 205.0, 16.0, -18.0, S["q_bucket"], False),
        ("q_shovel",          "clutter",  380.0,  45.0, 16.0, -70.0, S["q_shovel"], False),
        ("q_prybar",          "clutter",  310.0, -245.0, 16.0, 18.0, S["q_prybar"], False),
        # Richly Dressed 410 cm Interior Workbench Top (Z = 94 cm) + Shelves & Mounted Wall Tool Rack!
        ("carp_tools",        "clutter",  -15.0, -238.0, 94.0,  12.0, 0.92, True),
        ("hinge_tray",        "clutter",   82.0, -252.0, 94.0,  -8.0, 0.92, True),
        ("lm_wedge",          "clutter", -136.0, -236.0, 94.0,  24.0, 1.15, True),
        ("lm_wedge",          "clutter", -152.0, -250.0, 94.0, -16.0, 1.10, True),
        ("q_mallet",          "clutter",  135.0, -244.0, 94.0,  28.0, S["q_mallet"], True),
        ("q_hammer",          "clutter",   35.0, -236.0, 94.0, -35.0, S["q_hammer"], True),
        ("ledger_desk",       "clutter",  175.0, -248.0, 94.0,  -8.0, 0.86, True),
        ("lm_shelf",          "clutter",  -92.0, -300.0, 232.0,   0.0, 1.05, True),
        ("lm_shelf",          "clutter",   58.0, -300.0, 232.0,   0.0, 1.05, True),
        # Solid East interior wall south of East window ([-75..+75]); +Y tools face -X into workshop interior (yaw=+90)!
        ("wall_tool_rack",    "clutter",  451.0, -192.0, 166.0,  90.0, 1.00, True),
        # East Gable Exterior Hoist Pulley inside MW_HoistEye
        ("q_pulley",          "clutter",  580.0,   0.0, 282.0,  90.0, S["q_pulley"], True),
    ]:
        qx, qy, qz = bldg_to_quarry(MW_XY, MW_Z, MW_YAW, bx, by, bz)
        place(key, tier, qx, qy, qz, yaw=MW_YAW + lyaw, scale=sc, embed=0.2, mounted=mnt)

    # Lean Lumber Mill Quixel Wooden Ladder neatly against Workshop interior East wall (clear of window & door!)
    lx_m, ly_m, lz_m = bldg_to_quarry(MW_XY, MW_Z, MW_YAW, 434.0, 118.0, 16.0)
    place("lm_ladder", "medium", lx_m, ly_m, lz_m, yaw=MW_YAW + 90.0, pitch=-12.0, scale=1.42, embed=0.8)

    # Zone 3: Worker Shelter 2-Story Lived-In Barracks (1F Mess Hall Z=16 + 2F Dormitory Z=312!)
    for key, tier, bx, by, bz, lyaw, sc, mnt in [
        # 1F Mess Hall Table & 4 Stools at EXACT Tavern 1.00 scale & 82.0 cm center-to-center distance (1:1 match to A_LJ_SitTavern_Relaxed!)
        ("tavern_table", "medium",    88.0,   52.0,  16.0,   0.0, 1.00, False),
        ("tavern_stool", "medium",    88.0,  -30.0,  16.0,  10.0, 1.00, False),
        ("tavern_stool", "medium",    88.0,  134.0,  16.0, -15.0, 1.00, False),
        ("tavern_stool", "medium",     6.0,   52.0,  16.0,  85.0, 1.00, False),
        ("tavern_stool", "medium",   170.0,   52.0,  16.0, -85.0, 1.00, False),
        ("bowl",         "clutter",   64.0,   38.0,  92.5,  18.0, 1.00, True),
        ("stew_bowl",    "clutter",  112.0,   60.0,  92.5, -24.0, 1.00, True),
        ("pitcher",      "clutter",  106.0,   26.0,  92.5,  32.0, 0.95, True),
        ("tankard",      "clutter",   64.0,   72.0,  92.5, -18.0, 1.00, True),
        ("tankard",      "clutter",  118.0,   42.0,  92.5,  44.0, 1.00, True),
        ("dish",         "clutter",   84.0,   62.0,  92.5,  12.0, 0.95, True),
        ("bread_loaf",   "clutter",   84.0,   62.0,  96.0,  24.0, 1.15, True),
        ("spoon",        "clutter",   76.0,   38.0,  92.5,  64.0, 1.00, True),
        # 1F Perimeter Furnishings — wide 120 cm walkway behind East stool (lm_bench tucked south at -36 cm!)
        ("cupboard",     "medium",   232.0,  315.0,  16.0, 180.0, 0.90, False),
        ("chest",        "medium",  -196.0,  308.0,  16.0, 180.0, 0.90, False),
        ("lm_bench",     "medium",   292.0,  -36.0,  16.0, -90.0, 0.90, False),
        ("tap_cask",     "medium",   252.0, -148.0,  16.0, -108.0, 0.84, False),
        # Real Quixel scanned split firewood pile beside hearth (replaces smooth yellow-ended Carpenter cylinders!)
        ("lm_logpile2",  "medium",  -274.0, -128.0,  16.0,  86.0, 0.94, False),
        ("lm_firewood0", "clutter", -262.0,  -78.0,  16.0,  18.0, 2.05, False),
        ("lm_firewood1", "clutter", -250.0,  -88.0,  16.0,  72.0, 1.95, False),
        ("lm_firewood0", "clutter", -272.0,  -84.0,  16.0, -34.0, 1.90, False),
        ("lm_shelf",     "clutter",  320.0,   60.0, 156.0, -90.0, 1.02, True),
        ("drying_rack",  "clutter", -298.0,  218.0, 165.0,   0.0, 0.92, True),
        ("q_bucket",     "clutter", -212.0,  182.0,  16.0,  32.0, S["q_bucket"], False),
        # 2F Walkable Dormitory (Z = 312.0 cm! Clear of stairwell Y in [-362..-232] & East landing!)
        ("bunk_bed",     "hero",    -246.0,  -40.0, 312.0,  90.0, 0.96, True),
        ("bunk_bed",     "hero",    -246.0,  208.0, 312.0,  90.0, 0.96, True),
        ("timber_bed",   "hero",     236.0,  208.0, 312.0, -90.0, 0.96, True),
        ("chest",        "medium",  -136.0,  -40.0, 312.0,  90.0, 0.88, True),
        ("chest",        "medium",  -136.0,  208.0, 312.0,  90.0, 0.88, True),
        ("oak_table",    "medium",    18.0,  322.0, 312.0,   0.0, 0.92, True),
        ("lm_chair",     "medium",    18.0,  244.0, 312.0,   0.0, 0.96, True),
        ("oak_shelf",    "medium",   294.0,  -30.0, 312.0, -90.0, 0.90, True),
        ("lm_shelf",     "clutter",  320.0,   82.0, 448.0, -90.0, 0.98, True),
        ("ledger_desk",  "clutter",   42.0,  324.0, 390.0,  -6.0, 0.78, True),
        ("tables_board", "clutter",  -22.0,  320.0, 390.0,   8.0, 0.80, True),
        ("tankard",      "clutter",   12.0,  304.0, 390.0,  20.0, 1.00, True),
        ("dish",         "clutter",  294.0,  -10.0, 412.0,  15.0, 0.90, True),
        ("pitcher",      "clutter",  294.0,  -48.0, 412.0, -30.0, 0.90, True),
    ]:
        qx, qy, qz = bldg_to_quarry(WS_XY, WS_Z, WS_YAW, bx, by, bz)
        place(key, tier, qx, qy, qz, yaw=WS_YAW + lyaw, scale=sc, embed=0.2, mounted=mnt)

    # 3A Stacked Quixel Split Firewood Logs Burning Boldly Atop Shelter Hearth Andirons (Z = 31..40 cm, under Cauldron Z=50!)
    # Exact Lumber Mill Bunkhouse hearth recipe — ZERO bare naked glowing pancake!
    for fk, h_dx, h_dy, h_dz, h_yaw, h_pitch, h_sc in (
        ("lm_firewood0",  -4.0, -16.0,  0.0,  84.0,   0.0, 2.35),
        ("lm_firewood1",   0.0,  16.0,  0.0,  96.0,   0.0, 2.25),
        ("lm_firewood0",   6.0,  -4.0,  1.2,  78.0,   3.0, 2.30),
        ("lm_firewood1",   4.0,  10.0,  2.8, 104.0,  -4.0, 2.20),
        ("lm_firewood0",   2.0,  -2.0,  6.2,  72.0,   7.0, 2.40),
        ("lm_firewood1",  -4.0,   4.0,  9.5, 110.0,  -9.0, 2.15),
        ("lm_firewood0",  -1.0, -12.0,  8.0,  62.0,  -6.0, 2.05),
    ):
        fx_l, fy_l, fz_l = bldg_to_quarry(WS_XY, WS_Z, WS_YAW, -286.0 + h_dx, 42.0 + h_dy, 31.0 + h_dz)
        place(fk, "clutter", fx_l, fy_l, fz_l, yaw=WS_YAW + h_yaw, pitch=h_pitch, scale=h_sc, embed=0.2, mounted=True)

    # Recessed Glowing Ember Hearts Nestled INSIDE the 3D Ash/Coal Beds & UNDER the Stacked Burning Logs!
    ember_mat = u.load_asset("/Game/WorldGeneration/TemperateHills/ShopLighting/M_StaffHearthEmber")
    if ember_mat:
        for origin_xy, origin_z, oyaw, bx, by, bz, sc_v in (
            (WS_XY, WS_Z, WS_YAW, -292.0, 42.0, 25.5, (0.18, 0.42, 0.07)),
            (MW_XY, MW_Z, MW_YAW, -412.0,  0.0, 96.2, (0.26, 0.58, 0.12)),
        ):
            ex, ey, ez = bldg_to_quarry(origin_xy, origin_z, oyaw, bx, by, bz)
            esmc = add_subobject(comp_actor, u.StaticMeshComponent)
            esmc.set_mobility(u.ComponentMobility.STATIC)
            esmc.set_static_mesh(u.load_asset("/Engine/BasicShapes/Sphere"))
            esmc.set_material(0, ember_mat)
            esmc.set_relative_location_and_rotation(u.Vector(ex, ey, ez), u.Rotator(roll=0.0, pitch=0.0, yaw=oyaw), False, True)
            esmc.set_relative_scale3d(u.Vector(*sc_v))
            esmc.set_cast_shadow(False)
            esmc.set_editor_property("ld_max_draw_distance", 2200.0)
            tag_component(esmc, TAG_RESTORED, solid=False)

    # Restored Quarry Yard Props (ZERO broken wheel-less q_barrow; 100% clear of Workshop, Shelter, Derrick & LoadingPlatform!)
    yard_restored = [
        ("ashlar_a",      "hero",    480.0,  -560.0,   6.0, 1.00, 1.0),
        ("ashlar_b",      "hero",    210.0,  -520.0, -72.0, 1.00, 1.0),
        ("ashlar_a",      "hero",   -840.0,  -890.0,  18.0, 0.96, 1.0),
        ("ashlar_b",      "hero",  -1160.0,  -720.0,  76.0, 0.96, 1.0),
        ("ashlar_a",      "hero",    220.0,  -780.0, -12.0, 0.92, 1.0),
        ("q_slab_a",      "hero",   -960.0, -2140.0,  22.0, S["q_slab_a"], 4.0),
        ("q_slab_b",      "hero",   -760.0, -2240.0, -18.0, S["q_slab_b"], 4.0),
        ("q_hist_slab",   "hero",   1040.0, -2340.0,  42.0, S["q_hist_slab"], 3.5),
        ("q_step",        "medium", -540.0, -2000.0,  14.0, S["q_step"], 3.0),
        ("q_wall_blk",    "medium",  760.0,  -660.0, -34.0, S["q_wall_blk"], 3.5),
        ("q_wall_blk",    "medium", -1020.0, -560.0,  58.0, S["q_wall_blk"], 3.5),
        # Complete spoked-wheel SM_MillBarrow (parked cleanly away from doorway, Shelter, Derrick & LoadingPlatform ramp!)
        ("mill_barrow",   "medium", -590.0,  -950.0,  42.0, 1.00, 1.2),
        ("mill_barrow",   "medium",  140.0, -1520.0, -42.0, 1.00, 1.2),
        ("q_rope",        "clutter", 780.0, -1860.0,  18.0, S["q_rope"], 0.8),
        ("q_rope",        "clutter", 620.0, -1840.0, -55.0, S["q_rope"], 0.8),
        ("q_bucket",      "clutter", -495.0,  -985.0,  12.0, S["q_bucket"], 0.8),
        ("q_bucket",      "clutter", -1060.0, -240.0,  40.0, S["q_bucket"], 0.8),
        ("q_shovel",      "clutter", -1090.0, -400.0,  26.0, S["q_shovel"], 1.0),
        ("q_shovel",      "clutter",  -910.0,  195.0, -44.0, S["q_shovel"], 1.0),
        ("q_prybar",      "clutter", -1140.0, -140.0, -18.0, S["q_prybar"], 1.0),
        ("q_mallet",      "clutter",  595.0, -1800.0,  72.0, S["q_mallet"], 0.6),
        ("q_hammer",      "clutter", -485.0, -1045.0, -25.0, S["q_hammer"], 0.6),
        ("wash_barrel",   "medium",  -920.0, -1880.0,  42.0, 0.96, 1.0),
    ]
    for key, tier, lx, ly, yaw, sc, emb in yard_restored:
        place(key, tier, lx, ly, 0.0, yaw=yaw, scale=sc, embed=emb, use_terrain=True)

    # Shelter Front Apron Props — positioned strictly in building-local coords with >= 35 cm clearance from porch posts,
    # walls & relocated LoadingPlatform ramp (ZERO barrel-in-post or crate-in-ramp clipping; ZERO bright orange crates!)
    for key, tier, bx, by, lyaw, sc, emb in [
        ("lm_bench",    "medium",  238.0, 446.0,   0.0, 0.92, 1.0),
        ("wash_barrel", "medium", -218.0, 458.0,  24.0, 0.94, 1.0),
        ("lm_sack",     "medium", -288.0, 444.0, -32.0, 0.98, 1.0),
        ("q_bucket",    "clutter", -188.0, 514.0,  18.0, S["q_bucket"], 0.8),
    ]:
        qx, qy, _ = bldg_to_quarry(WS_XY, WS_Z, WS_YAW, bx, by, 0.0)
        place(key, tier, qx, qy, 0.0, yaw=WS_YAW + lyaw, scale=sc, embed=emb, use_terrain=True)

    # 3D Crushed Limestone Chips & Spall Scatters (Zero Collision, Zero Shadow -> breaks flat ground/wall seams!)
    for key, lx, ly, yaw, sc, st in [
        ("stone_chips_a", CHISEL_XY[0], CHISEL_XY[1],   12.0, 1.05, TAG_SHARED),
        ("stone_chips_b", SEAM_XY[0] + 120.0, SEAM_XY[1] + 40.0, -34.0, 1.10, TAG_SHARED),
        ("stone_chips_a", -950.0, -140.0,   48.0, 1.00, TAG_RESTORED),
        ("stone_chips_b", -975.0,  145.0,  -22.0, 0.96, TAG_RESTORED),
        ("stone_chips_a", -720.0, -1420.0,  66.0, 1.00, TAG_RESTORED),
        ("stone_chips_b",  740.0, -1960.0, -52.0, 1.08, TAG_SHARED),
        ("stone_chips_a",  460.0, -2060.0,  28.0, 0.95, TAG_RESTORED),
        ("stone_chips_b", -880.0, -2140.0,  84.0, 1.00, TAG_SHARED),
        ("stone_chips_a",  640.0, -2020.0, -16.0, 1.15, TAG_RUIN),
        ("stone_chips_b", -780.0, -1760.0,  36.0, 1.10, TAG_RUIN),
    ]:
        place(key, "clutter", lx, ly, 0.0, yaw=yaw, scale=sc, embed=1.0, use_terrain=True, pivot_z_at_ground=True, state_tag=st)

    # Shared natural WhiteCliffs Quixel limestone rocks & rubble drifts along cliff margins
    for key, lx, ly, yaw, sc in [
        ("q_rocks0",  -1520.0, -2180.0,  24.0, S["q_rocks0"]),
        ("q_rocks1",   1380.0, -2220.0, -48.0, S["q_rocks1"]),
        ("q_rubble0", -1480.0,  -840.0,  62.0, S["q_rubble0"]),
        ("q_rubble1", -1360.0,   120.0, -34.0, S["q_rubble1"]),
        ("q_rocks0",   1120.0,  -400.0, 112.0, S["q_rocks0"]),
        ("q_rubble0", -1180.0,   520.0,  18.0, S["q_rubble0"]),
        ("q_rubble1",   980.0, -2360.0, -76.0, S["q_rubble1"]),
    ]:
        place(key, "clutter", lx, ly, 0.0, yaw=yaw, scale=sc, embed=6.0, use_terrain=True, state_tag=TAG_SHARED)

    # Base-Softening Woodland Ferns & Grass Clumps tucked against footings, gate piers & fence dwarf-walls!
    for key, lx, ly, yaw, sc, st in [
        ("fern_a",     -1540.0, -1960.0,  22.0, 0.92, TAG_SHARED),
        ("fern_b",     -1620.0, -1340.0, -44.0, 0.88, TAG_SHARED),
        ("fern_a",      1220.0, -1580.0,  76.0, 0.90, TAG_SHARED),
        ("fern_b",      1210.0,  -860.0, -18.0, 0.86, TAG_SHARED),
        ("fern_a",      -360.0, -2620.0,  34.0, 0.82, TAG_SHARED),
        ("fern_b",       365.0, -2620.0, -58.0, 0.84, TAG_SHARED),
        ("fern_a",     -1020.0, -2520.0,  18.0, 0.88, TAG_SHARED),
        ("fern_b",       980.0, -2500.0, -72.0, 0.90, TAG_SHARED),
        ("grass_tuft", -1480.0, -1720.0,  42.0, 0.85, TAG_SHARED),
        ("grass_tuft",  1180.0, -1180.0, -30.0, 0.85, TAG_SHARED),
        ("grass_tuft",  -680.0, -2550.0,  64.0, 0.82, TAG_SHARED),
        ("grass_tuft",   720.0, -2530.0, -24.0, 0.82, TAG_SHARED),
        # Extra lush overgrowth bursting from Ruined state rubble & cracked door stoops!
        ("fern_a",      -810.0, -1790.0,  52.0, 0.96, TAG_RUIN),
        ("fern_b",       670.0, -2000.0, -36.0, 0.94, TAG_RUIN),
        ("fern_a",       490.0, -1450.0,  84.0, 0.92, TAG_RUIN),
        ("fern_b",      -990.0, -1080.0, -64.0, 0.94, TAG_RUIN),
        ("grass_tuft",  -860.0, -2460.0,  16.0, 0.95, TAG_RUIN),
        ("grass_tuft",   660.0, -2460.0, -48.0, 0.95, TAG_RUIN),
    ]:
        place(key, "clutter", lx, ly, 0.0, yaw=yaw, scale=sc, embed=2.5, use_terrain=True, state_tag=st)

    yard_lamp_posts = [
        ("QryLampPost_W", -480.0, -1840.0, -24.0),
        ("QryLampPost_E",  320.0, -1580.0, 152.0),
        ("QryLampPost_N", -580.0,  -540.0, -70.0),
    ]
    for _nm, lpx, lpy, lpyaw in yard_lamp_posts:
        place("lamp_post", "hero", lpx, lpy, 0.0, yaw=lpyaw, scale=1.00, embed=2.0, use_terrain=True)

    # =========================================================================
    # 4) RUINED CAMP LAYOUT (QuarryCamp.Ruin — Active Before Quest Completion!)
    #    Keep ALL 7 Monster Spawns 100% clear (verified by full collider audit below!)
    # =========================================================================
    place("ruin_gate_arch", "hero", GATE_X, GATE_Y, GATE_Z, yaw=0.0, embed=0.0, pivot_z_at_ground=True, state_tag=TAG_RUIN)
    add_fence_run((-1740.0, -2420.0), (-318.0, -2580.0), ruined_mode=True, breach_idxs=(2,), broken_idxs=(1, 3, 4), close_post=False)
    add_fence_run((318.0, -2580.0), (1500.0, -2420.0), ruined_mode=True, breach_idxs=(1,), broken_idxs=(0, 2, 4), close_post=True)

    # Ruined MasonWorkshop interior toppled props, scattered pottery sherds & rubble
    for key, tier, bx, by, bz, lyaw, pitch, roll, sc in [
        ("wash_barrel",  "medium",   350.0,  -85.0, 16.0,  38.0, 84.0,  0.0, 0.92),
        ("chest",        "medium",   255.0,  205.0, 16.0, -32.0,  0.0, 18.0, 0.92),
        ("broken_stool", "clutter", -220.0, -140.0, 16.0,  46.0,  0.0,  0.0, 0.96),
        ("broken_bowl",  "clutter",  180.0, -110.0, 16.0, -28.0,  0.0,  0.0, 1.00),
        ("sherd",        "clutter",  140.0,  -85.0, 16.0,  64.0,  0.0,  0.0, 1.00),
        ("rubble_b",     "clutter", -200.0,   95.0, 16.0,  22.0,  0.0,  0.0, 0.80),
    ]:
        qx, qy, qz = bldg_to_quarry(MW_XY, MW_Z, MW_YAW, bx, by, bz)
        place(key, tier, qx, qy, qz, yaw=MW_YAW + lyaw, pitch=pitch, roll=roll, scale=sc, embed=1.0,
              pivot_z_at_ground=(key == "rubble_b"), state_tag=TAG_RUIN)

    # Ruined WorkerShelter 1F & 2F raid-wrecked furnishings & rubble (doorway & 16-step stairs 100% clear!)
    for key, tier, bx, by, bz, lyaw, pitch, roll, sc, mnt in [
        ("broken_table",      "medium",    86.0,   52.0,  16.0,  24.0,  0.0,  0.0, 0.96, False),
        ("broken_stool",      "clutter",  -18.0,   14.0,  16.0, 114.0,  0.0,  0.0, 0.96, False),
        ("broken_stool",      "clutter",  172.0,   88.0,  16.0, -42.0,  0.0,  0.0, 0.94, False),
        ("broken_bowl",       "clutter",   42.0,  112.0,  16.0,  34.0,  0.0,  0.0, 1.00, False),
        ("sherd",             "clutter",   76.0,  136.0,  16.0, -68.0,  0.0,  0.0, 1.00, False),
        ("tables_board_ruin", "clutter",  112.0,  -32.0,  16.0,  52.0,  0.0,  0.0, 0.96, False),
        ("drying_rack_ruin",  "clutter", -296.0,  218.0, 152.0,   0.0,  0.0,  0.0, 0.92, True),
        ("cupboard",          "medium",   232.0,  310.0,  16.0, 166.0,  0.0,  0.0, 0.90, False),
        ("rubble_b",          "clutter",  155.0,  140.0,  16.0, -40.0,  0.0,  0.0, 0.72, False),
        ("bunk_bed",          "hero",    -242.0,  -36.0, 312.0,  96.0,  0.0,  0.0, 0.96, True),
        ("timber_bed",        "hero",     232.0,  208.0, 312.0, -78.0,  0.0,  0.0, 0.96, True),
        ("oak_table",         "medium",    24.0,  318.0, 312.0,  22.0,  0.0, -14.0, 0.92, True),
        ("broken_bowl",       "clutter",  -16.0,  260.0, 312.0,  18.0,  0.0,  0.0, 1.00, True),
        ("rubble_b",          "clutter",  -40.0,   80.0, 312.0, -35.0,  0.0,  0.0, 0.72, True),
    ]:
        qx, qy, qz = bldg_to_quarry(WS_XY, WS_Z, WS_YAW, bx, by, bz)
        place(key, tier, qx, qy, qz, yaw=WS_YAW + lyaw, pitch=pitch, roll=roll, scale=sc, embed=1.0,
              pivot_z_at_ground=(key == "rubble_b"), state_tag=TAG_RUIN, mounted=mnt)

    # Ruined yard wrecks, overturned spoked barrows, spilled limestone slabs & collapse rubble (100% clear of 7 spawns!)
    for key, tier, lx, ly, yaw, pitch, roll, sc, pzg in [
        ("mill_barrow",  "medium",  -860.0, -1980.0,  64.0,  6.0, 114.0, 1.00, False),
        ("mill_barrow",  "medium",   620.0, -2140.0, -48.0,  0.0, 108.0, 1.00, False),
        ("wash_barrel",  "medium",   560.0, -1720.0,  22.0, 84.0,   0.0, 0.96, False),
        ("broken_stool", "clutter", -740.0, -1920.0,  28.0,  0.0,   0.0, 0.96, False),
        ("sherd",        "clutter", -710.0, -1890.0, -44.0,  0.0,   0.0, 1.05, False),
        ("q_slab_a",     "hero",    -960.0, -2140.0,  28.0,  5.0,  -6.0, S["q_slab_a"], False),
        ("q_slab_b",     "hero",     740.0, -2280.0, -32.0, -4.0,   7.0, S["q_slab_b"], False),
        ("q_hist_slab",  "hero",     780.0, -1660.0,  54.0,  6.0,   4.0, S["q_hist_slab"], False),
        ("rubble_a",     "clutter", -780.0, -1760.0,  18.0,  0.0,   0.0, 1.04, True),
        ("rubble_b",     "clutter", -1020.0, -1040.0, -28.0, 0.0,   0.0, 0.96, True),
        ("rubble_a",     "clutter",  680.0, -1960.0,  42.0,  0.0,   0.0, 1.05, True),
        ("rubble_b",     "clutter",  340.0, -1520.0, -16.0,  0.0,   0.0, 0.94, True),
        ("rubble_b",     "clutter", -880.0, -2480.0,  64.0,  0.0,   0.0, 0.96, True),
        ("rubble_a",     "clutter",  680.0, -2480.0, -48.0,  0.0,   0.0, 0.96, True),
        ("rubble_b",     "clutter", -1240.0,  260.0,  82.0,  0.0,   0.0, 0.94, True),
    ]:
        place(key, tier, lx, ly, 0.0, yaw=yaw, pitch=pitch, roll=roll, scale=sc, embed=4.5,
              use_terrain=True, pivot_z_at_ground=pzg, state_tag=TAG_RUIN)

    GRASS_MAT_OVERRIDES = {
        "fern_a": "/Game/ForestPathStudy/VillageRegion/GrassCover/MI_HillsGrassSpreading.MI_HillsGrassSpreading",
        "fern_b": "/Game/ForestPathStudy/VillageRegion/GrassCover/MI_HillsGrassTall.MI_HillsGrassTall",
        "grass_tuft": "/Game/ForestPathStudy/VillageRegion/GrassCover/MI_HillsGrassLow.MI_HillsGrassLow",
    }

    # Create HISM Components grouped by (state_tag, mesh_key, tier)
    hism_count, inst_total = 0, 0
    for (state_tag, key, tier), tfs in sorted(hism_buckets.items()):
        sm = sm_cache[key]
        cfg = TIER_CFG[tier]
        hc = add_subobject(comp_actor, u.HierarchicalInstancedStaticMeshComponent)
        hc.set_mobility(u.ComponentMobility.STATIC)
        hc.set_static_mesh(sm)
        if key in GRASS_MAT_OVERRIDES:
            gmat = u.load_asset(GRASS_MAT_OVERRIDES[key])
            if gmat:
                hc.set_material(0, gmat)
            hc.set_editor_property("world_position_offset_disable_distance", 2600)
        hc.set_cull_distances(cfg["cull_start"], cfg["cull_end"])
        hc.set_cast_shadow(cfg["shadow"])
        hc.set_editor_property("can_ever_affect_navigation", cfg["nav"])
        hc.set_editor_property("affect_distance_field_lighting", cfg["df"])
        hc.set_editor_property("affect_dynamic_indirect_lighting", False)
        hc.set_editor_property("visible_in_ray_tracing", False)
        hc.set_editor_property("receives_decals", False)
        hc.set_editor_property("generate_overlap_events", False)
        hc.add_instances(tfs, False, False, False)
        tag_component(hc, state_tag, solid=(cfg["col"] == "BlockAll"))
        hism_count += 1
        inst_total += len(tfs)

    # =========================================================================
    # 5) RAIN-REACTIVE STONE DUST, SOOT/GRIME & MUDDY BOOT-TREAD DEFERRED DECALS (12 cm projection!)
    # =========================================================================
    dust_decal_mat = u.load_asset(catalog["stone_dust_decal"])
    soot_decal_mat = u.load_asset(catalog["soot_grime_decal"])
    mud_decal_mat = u.load_asset(catalog["mud_tread_decal"])
    mwc_x, mwc_y, _ = bldg_to_quarry(MW_XY, MW_Z, MW_YAW, -525.0, 0.0, 0.0)
    wsc_x, wsc_y, _ = bldg_to_quarry(WS_XY, WS_Z, WS_YAW, -395.0, 42.0, 0.0)
    ws_mud_x, ws_mud_y, _ = bldg_to_quarry(WS_XY, WS_Z, WS_YAW, 0.0, 595.0, 0.0)
    mw_mud_x, mw_mud_y, _ = bldg_to_quarry(MW_XY, MW_Z, MW_YAW, 0.0, 470.0, 0.0)

    decal_specs = [
        (dust_decal_mat, CHISEL_XY[0], CHISEL_XY[1], 4.6, 4.0,  18.0, TAG_SHARED, -1),
        (dust_decal_mat, -1160.0, -280.0,            5.2, 4.4, -22.0, TAG_SHARED, -1),
        (dust_decal_mat, -950.0,   -40.0,            5.4, 4.2, -55.0, TAG_RESTORED, -1),
        (dust_decal_mat,  740.0, -1920.0,            5.4, 4.6,  34.0, TAG_SHARED, -1),
        (dust_decal_mat,  340.0, -1960.0,            4.8, 3.8, -12.0, TAG_RESTORED, -1),
        (dust_decal_mat,    0.0, -2480.0,            5.0, 4.0,   6.0, TAG_SHARED, -1),
        # Secondary Soot & Wheel-Rut Grime Grounding Decals!
        (soot_decal_mat, mwc_x, mwc_y,               3.2, 2.8,  MW_YAW, TAG_SHARED, 0),
        (soot_decal_mat, wsc_x, wsc_y,               3.0, 2.6,  WS_YAW, TAG_SHARED, 0),
        (soot_decal_mat,  180.0, -2060.0,            4.4, 2.4,  -8.0,   TAG_RESTORED, 0),
        (soot_decal_mat,    0.0, -2600.0,            4.6, 2.6,   0.0,   TAG_SHARED, 0),
        (soot_decal_mat,  610.0, -2030.0,            3.8, 3.4,  28.0,   TAG_RUIN, 0),
        # R6 Earthy Boot-Traffic Mud & Ramp Foot Grounding Decals (+0.00 MB VRAM!)
        (mud_decal_mat, ws_mud_x, ws_mud_y,          3.2, 2.4,  WS_YAW, TAG_SHARED, 1),
        (mud_decal_mat, mw_mud_x, mw_mud_y,          3.4, 2.4,  MW_YAW, TAG_SHARED, 1),
        (mud_decal_mat,  425.0, -1690.0,             3.0, 2.6,  DOCK_YAW, TAG_RESTORED, 1),
        (mud_decal_mat, -350.0, -1095.0,             2.8, 2.4,  CHISEL_YAW, TAG_RESTORED, 1),
    ]
    decal_count = 0
    for dmat, dx, dy, sx_m, sy_m, dyaw, st, sorder in decal_specs:
        dc = add_subobject(comp_actor, u.DecalComponent)
        dc.set_mobility(u.ComponentMobility.STATIC)
        dc.set_decal_material(dmat)
        dc.set_relative_location_and_rotation(
            u.Vector(dx, dy, gz_local(dx, dy) + 1.0),
            u.Rotator(roll=0.0, pitch=-90.0, yaw=dyaw), False, True,
        )
        dc.set_editor_property("decal_size", u.Vector(12.0, sx_m * 50.0, sy_m * 50.0))
        dc.set_sort_order(sorder)
        dc.set_editor_property("fade_screen_size", 0.008)
        tag_component(dc, st, solid=False)
        decal_count += 1

    # =========================================================================
    # 6) PRACTICAL WARM LANTERNS, FORGE & HEARTH FIRELIGHT (Restored Only!)
    # =========================================================================
    subs = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    sdata = u.SubobjectDataBlueprintFunctionLibrary
    parent_h = subs.k2_gather_subobject_data_for_instance(comp_actor)[0]
    lantern_mesh = u.load_asset(shop_lights.LANTERN_MESH)
    wick_mat = u.load_asset(SHOP_WICK_MAT)
    chain_mesh = u.load_asset(shop_lights.CHAIN_MESH)
    chain_box = chain_mesh.get_bounding_box()
    iron_poses, chain_poses, lamp_audit = [], [], []

    def add_beam_pendant(name, x, y, soffit_z, bot_z, h_cm, yaw_deg, lvl, rad_cm):
        shop_lights.append_pendant_hardware(iron_poses, chain_poses, chain_box, x, y, soffit_z, bot_z + h_cm, yaw_deg=yaw_deg)
        info = shop_lights.add_lantern_and_light(
            subs, sdata, parent_h, lantern_mesh, wick_mat, x, y, bot_z, h_cm,
            yaw_deg=yaw_deg, level=lvl, draw_dist=2600.0, attenuation_radius=rad_cm, cull_dist=2800.0,
        )
        lamp_audit.append({"name": name, **info})

    # 6a) Mason Workshop Twin Tie-Beam Pendants + Canopy Pendant + Warm Forge Firelight!
    for pname, bx, by, soff_b, drop_b, h_cm, lvl, rad in [
        ("MW_Pendant_W", -137.3,   0.0, 335.0, 74.0, 34.0, 0.72, 740.0),
        ("MW_Pendant_E",  137.3,   0.0, 335.0, 74.0, 34.0, 0.72, 740.0),
        ("MW_Canopy",       0.0, 480.0, 261.0, 56.0, 32.0, 0.68, 680.0),
    ]:
        qx, qy, qz = bldg_to_quarry(MW_XY, MW_Z, MW_YAW, bx, by, soff_b)
        add_beam_pendant(pname, qx, qy, qz, qz - drop_b, h_cm, MW_YAW, lvl, rad)

    fx_m, fy_m, fz_m = bldg_to_quarry(MW_XY, MW_Z, MW_YAW, -384.0, 0.0, 126.0)
    forge_pl = add_subobject(comp_actor, u.PointLightComponent)
    forge_pl.set_mobility(u.ComponentMobility.MOVABLE)
    forge_pl.set_relative_location(u.Vector(fx_m, fy_m, fz_m), False, True)
    u.VillageInteriorLighting.configure(forge_pl, 0.62)
    forge_pl.set_light_color(u.LinearColor(1.0, 0.48, 0.18, 1.0))
    forge_pl.set_editor_property("attenuation_radius", 520.0)
    forge_pl.set_editor_property("max_draw_distance", 2400.0)
    forge_pl.set_editor_property("max_distance_fade_range", 450.0)
    forge_pl.set_cast_shadows(False)
    lamp_audit.append({"name": "MW_ForgeGlow", "light_z": round(fz_m, 1)})

    # 6b) Worker Shelter 1F Joist Pendant + Mess Table Lantern + Hearth Firelight + 2F Pendant & Desk Lantern!
    qx1, qy1, qz1 = bldg_to_quarry(WS_XY, WS_Z, WS_YAW, 0.0, 80.0, 280.5)
    add_beam_pendant("WS1F_Pendant", qx1, qy1, qz1, qz1 - 62.0, 32.0, WS_YAW, 0.72, 700.0)

    qx2, qy2, qz2 = bldg_to_quarry(WS_XY, WS_Z, WS_YAW, 0.0, 125.0, 578.5)
    add_beam_pendant("WS2F_DormPendant", qx2, qy2, qz2, qz2 - 74.0, 34.0, WS_YAW, 0.74, 740.0)

    tx, ty, tz = bldg_to_quarry(WS_XY, WS_Z, WS_YAW, 92.0, 52.0, 94.0)
    info_t = shop_lights.add_lantern_and_light(
        subs, sdata, parent_h, lantern_mesh, wick_mat, tx, ty, tz, 28.0,
        yaw_deg=WS_YAW + 12.0, level=0.46, draw_dist=2200.0, attenuation_radius=500.0, cull_dist=2400.0,
    )
    lamp_audit.append({"name": "WS1F_TableLantern", **info_t})

    t2x, t2y, t2z = bldg_to_quarry(WS_XY, WS_Z, WS_YAW, -4.0, 324.0, 390.0)
    info_t2 = shop_lights.add_lantern_and_light(
        subs, sdata, parent_h, lantern_mesh, wick_mat, t2x, t2y, t2z, 26.0,
        yaw_deg=WS_YAW - 18.0, level=0.38, draw_dist=2000.0, attenuation_radius=420.0, cull_dist=2200.0,
    )
    lamp_audit.append({"name": "WS2F_DeskLantern", **info_t2})

    hx_f, hy_f, hz_f = bldg_to_quarry(WS_XY, WS_Z, WS_YAW, -280.0, 42.0, 52.0)
    hearth_pl = add_subobject(comp_actor, u.PointLightComponent)
    hearth_pl.set_mobility(u.ComponentMobility.MOVABLE)
    hearth_pl.set_relative_location(u.Vector(hx_f, hy_f, hz_f), False, True)
    u.VillageInteriorLighting.configure(hearth_pl, 0.52)
    hearth_pl.set_light_color(u.LinearColor(1.0, 0.54, 0.22, 1.0))
    hearth_pl.set_editor_property("attenuation_radius", 440.0)
    hearth_pl.set_editor_property("max_draw_distance", 2200.0)
    hearth_pl.set_editor_property("max_distance_fade_range", 450.0)
    hearth_pl.set_cast_shadows(False)
    lamp_audit.append({"name": "WS1F_HearthEmber", "light_z": round(hz_f, 1)})

    # 6c) Camp Gate Arch Twin Forged-Chain Lanterns
    c_len = max(1.0, float(chain_box.max.x - chain_box.min.x))
    c_mid = u.Vector(
        0.5 * (float(chain_box.min.x) + float(chain_box.max.x)),
        0.5 * (float(chain_box.min.y) + float(chain_box.max.y)),
        0.5 * (float(chain_box.min.z) + float(chain_box.max.z)),
    )
    c_pivot = u.Transform(location=-c_mid)
    for gside, gx_l in (("W", -294.0), ("E", 294.0)):
        eye_z = GATE_Z + 333.0
        crown_z = GATE_Z + 320.0
        bot_z = crown_z - 36.0
        sc_ch = 15.0 / c_len
        chain_poses.append(u.MathLibrary.compose_transforms(
            c_pivot,
            u.Transform(location=u.Vector(gx_l, GATE_Y - 46.0, 0.5 * (eye_z + crown_z)),
                        rotation=u.Rotator(roll=0.0, pitch=90.0, yaw=0.0), scale=u.Vector(sc_ch, sc_ch, sc_ch)),
        ))
        info = shop_lights.add_lantern_and_light(
            subs, sdata, parent_h, lantern_mesh, wick_mat, gx_l, GATE_Y - 46.0, bot_z, 36.0,
            yaw_deg=0.0, level=0.76, draw_dist=2800.0, attenuation_radius=740.0, cull_dist=3200.0,
        )
        lamp_audit.append({"name": f"QryGate_Lantern_{gside}", **info})

    # 6d) Courtyard Lamp Post Hook Lanterns (3x)
    for lp_nm, lpx, lpy, lpyaw in yard_lamp_posts:
        rad = math.radians(lpyaw)
        lhx = lpx + 36.0 * math.cos(rad)
        lhy = lpy + 36.0 * math.sin(rad)
        hook_z = gz_local(lpx, lpy) - 2.0 + 232.0
        info = shop_lights.add_lantern_and_light(
            subs, sdata, parent_h, lantern_mesh, wick_mat, lhx, lhy, hook_z - 32.0, 32.0,
            yaw_deg=lpyaw, level=0.68, draw_dist=2600.0, attenuation_radius=660.0, cull_dist=3000.0,
        )
        lamp_audit.append({"name": lp_nm + "_Lantern", **info})

    iron_ism = shop_lights.make_iron_hardware_ism(subs, sdata, parent_h, cull_distance=2600.0)
    iron_ism.add_instances(iron_poses, False, False, False)
    chain_ism = shop_lights.make_chain_ism(subs, sdata, parent_h, cull_distance=2600.0)
    chain_ism.add_instances(chain_poses, False, False, False)

    # =========================================================================
    # 6e) P2 AMBIENT NIAGARA VFX (Chimney Smoke + Quarry Stone Dust — Restored Only, auto_activate=False!)
    # =========================================================================
    vfx_count = 0
    smoke_sys = u.load_asset("/Game/NiagaraExamples/FX_Smoke/NS_Chimney_Smoke.NS_Chimney_Smoke")
    dust_sys = u.load_asset("/Game/Dungeons/FacilityAtmosphere20261107/FX/NS_SuspendedDust.NS_SuspendedDust")
    vfx_specs = []
    if smoke_sys:
        mw_sx, mw_sy, mw_sz = bldg_to_quarry(MW_XY, MW_Z, MW_YAW, -510.0, 0.0, 628.0)
        ws_sx, ws_sy, ws_sz = bldg_to_quarry(WS_XY, WS_Z, WS_YAW, -380.0, 42.0, 774.0)
        vfx_specs.append(("VFX_MW_ChimneySmoke", smoke_sys, (mw_sx, mw_sy, mw_sz), (0.55, 0.55, 0.65)))
        vfx_specs.append(("VFX_WS_ChimneySmoke", smoke_sys, (ws_sx, ws_sy, ws_sz), (0.50, 0.50, 0.60)))
    if dust_sys:
        vfx_specs.append(("VFX_QuarryYardDust", dust_sys, (-920.0, -960.0, gz_local(-920.0, -960.0) + 140.0), (1.35, 1.35, 1.00)))
    for _vnm, vsys, vloc, vsc in vfx_specs:
        nc = add_subobject(comp_actor, u.NiagaraComponent)
        nc.set_mobility(u.ComponentMobility.STATIC)
        nc.set_asset(vsys)
        nc.set_editor_property("auto_activate", False)
        nc.set_relative_location(u.Vector(*vloc), False, True)
        nc.set_relative_scale3d(u.Vector(*vsc))
        tag_component(nc, TAG_RESTORED, solid=False)
        vfx_count += 1

    for sc in comp_actor.get_components_by_class(u.SceneComponent):
        if sc == comp_actor.root_component:
            continue
        ctags = set(map(str, sc.get_editor_property("component_tags")))
        if not (ctags & {TAG_RUIN, TAG_RESTORED, TAG_SHARED}):
            tag_component(sc, TAG_RESTORED, solid=False)

    # =========================================================================
    # 7) HARD AUTOMATED AUDITS (5 GATES!)
    # =========================================================================
    floating = [r for r in grounding_audit if (not r["mounted"]) and r["gap_cm"] > 1.5]
    unburied_bldgs = [b for b in bldg_ground_audit if b["skirt_burial_cm"] < 20.0]
    ground_rep = {
        "props_checked": len(grounding_audit),
        "floating_props": len(floating),
        "max_prop_gap_cm": max((r["gap_cm"] for r in grounding_audit if not r["mounted"]), default=0.0),
        "buildings_checked": bldg_ground_audit,
        "unburied_buildings": len(unburied_bldgs),
        "examples": floating[:10],
    }

    mat_issues = []
    checked_comps, checked_slots = 0, 0
    for smc in comp_actor.get_components_by_class(u.StaticMeshComponent):
        sm = smc.static_mesh
        if not sm:
            continue
        checked_comps += 1
        is_hism = isinstance(smc, u.InstancedStaticMeshComponent)
        nanite_on = bool(sm.get_editor_property("nanite_settings").enabled)
        n_mats = max(smc.get_num_materials(), len(sm.get_editor_property("static_materials")))
        for idx in range(n_mats):
            checked_slots += 1
            mi = smc.get_material(idx)
            if not mi:
                mat_issues.append({"comp": smc.get_name(), "mesh": sm.get_name(), "slot": idx, "err": "NULL_MAT"})
                continue
            mp = mi.get_path_name()
            if "WorldGridMaterial" in mp or "DefaultMaterial" in mp:
                mat_issues.append({"comp": smc.get_name(), "mesh": sm.get_name(), "slot": idx, "err": "DEFAULT_GRID", "mat": mp})
                continue
            base = mi.get_base_material() if isinstance(mi, u.MaterialInstance) else mi
            if isinstance(base, u.Material):
                if is_hism and not bool(base.get_editor_property("used_with_instanced_static_meshes")):
                    mat_issues.append({"comp": smc.get_name(), "mesh": sm.get_name(), "slot": idx, "err": "NO_ISM", "base": base.get_path_name()})
                if nanite_on and not bool(base.get_editor_property("used_with_nanite")):
                    mat_issues.append({"comp": smc.get_name(), "mesh": sm.get_name(), "slot": idx, "err": "NO_NANITE", "base": base.get_path_name()})
    mat_rep = {"all_clear": len(mat_issues) == 0, "comps": checked_comps, "slots": checked_slots, "issues": mat_issues}

    def collect_all_solid_boxes(state_tag: str, include_quarry_rocks: bool = True):
        boxes = []
        for smc in comp_actor.get_components_by_class(u.StaticMeshComponent):
            if isinstance(smc, u.InstancedStaticMeshComponent):
                continue
            ctags = set(map(str, smc.get_editor_property("component_tags")))
            if TAG_SOLID not in ctags or not (ctags & {state_tag, TAG_SHARED}):
                continue
            sm = smc.static_mesh
            if not sm:
                continue
            rel_loc = smc.get_editor_property("relative_location")
            rel_rot = smc.get_editor_property("relative_rotation")
            comp_tf = u.Transform(location=rel_loc, rotation=rel_rot, scale=smc.get_editor_property("relative_scale3d"))
            body = sm.get_editor_property("body_setup")
            elems = list(body.get_editor_property("agg_geom").get_editor_property("box_elems")) if body else []
            for ei, be in enumerate(elems):
                a0, a1 = _kbox_world_aabb(be, comp_tf)
                boxes.append((f"{sm.get_name()}[{ei}]", a0, a1))

        for hc in comp_actor.get_components_by_class(u.HierarchicalInstancedStaticMeshComponent):
            ctags = set(map(str, hc.get_editor_property("component_tags")))
            if TAG_SOLID not in ctags or not (ctags & {state_tag, TAG_SHARED}):
                continue
            sm = hc.static_mesh
            if not sm:
                continue
            bb = sm.get_bounding_box()
            corners = [u.Vector(x, y, z) for x in (bb.min.x, bb.max.x) for y in (bb.min.y, bb.max.y) for z in (bb.min.z, bb.max.z)]
            for idx in range(hc.get_instance_count()):
                tf = hc.get_instance_transform(idx, world_space=False)
                pts = [tf.transform_location(p) for p in corners]
                boxes.append((f"{sm.get_name()}#{idx}",
                              (min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)),
                              (max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts))))

        if include_quarry_rocks:
            skip_names = {"SM_QuarryWestWorkingFace", "SM_QuarryEastLifts"}
            for actor in actors_sub.get_all_level_actors():
                if actor.get_actor_label() != "White Cliffs working quarry":
                    continue
                for hc in actor.get_components_by_class(u.HierarchicalInstancedStaticMeshComponent):
                    sm = hc.static_mesh
                    if not sm or hc.get_instance_count() == 0:
                        continue
                    mname = sm.get_name()
                    if mname in skip_names or any(k in mname for k in ("Grass", "Chip", "Twig", "Hazel")):
                        continue
                    bb = sm.get_bounding_box()
                    corners = [u.Vector(x, y, z) for x in (bb.min.x, bb.max.x) for y in (bb.min.y, bb.max.y) for z in (bb.min.z, bb.max.z)]
                    for idx in range(hc.get_instance_count()):
                        tf = hc.get_instance_transform(idx, world_space=True)
                        pts = [tf.transform_location(p) for p in corners]
                        boxes.append((f"WhiteCliffs:{mname}#{idx}",
                                      (min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)),
                                      (max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts))))
        return boxes

    monster_spawns = [
        ("Spawn_Witch_0",     (-320.0, -1580.0), 110.0, 210.0),
        ("Spawn_Witch_1",     ( 180.0, -1080.0), 110.0, 210.0),
        ("Spawn_Dog_0",       (-280.0, -2220.0), 115.0, 160.0),
        ("Spawn_Dog_1",       ( 260.0, -2220.0), 115.0, 160.0),
        ("Spawn_Dog_2",       (-560.0,  -820.0), 115.0, 160.0),
        ("Spawn_Dog_3",       ( 140.0,  -560.0), 115.0, 160.0),
        ("Spawn_HandBrain_0", (-140.0, -1220.0), 155.0, 230.0),
    ]
    ruin_solid_boxes = collect_all_solid_boxes(TAG_RUIN, include_quarry_rocks=True)
    spawn_blockers = []
    for mname, (mx, my), mr, mh in monster_spawns:
        z0 = gz_local(mx, my) + 14.0
        slp = slope_deg_local(mx, my)
        if slp > 12.0:
            spawn_blockers.append({"spawn": mname, "blocker": f"STEEP_SLOPE_{slp:.1f}deg"})
        wt, et = cliff_toes_at_y(my)
        if mx - mr < wt + 220.0 or mx + mr > et - 220.0:
            spawn_blockers.append({"spawn": mname, "blocker": f"NEAR_CLIFF_TOE({wt:.0f}..{et:.0f})"})
        c0, c1 = (mx - mr, my - mr, z0), (mx + mr, my + mr, z0 + mh)
        for bname, b0, b1 in ruin_solid_boxes:
            if _aabb_overlap(c0, c1, b0, b1):
                spawn_blockers.append({"spawn": mname, "blocker": bname, "box_z": [round(b0[2], 1), round(b1[2], 1)]})
    spawn_rep = {
        "all_clear": len(spawn_blockers) == 0,
        "tested": len(monster_spawns),
        "solid_boxes_checked": len(ruin_solid_boxes),
        "blockers": spawn_blockers,
    }

    walk_blockers = []
    for st_label, st_tag in (("Restored", TAG_RESTORED), ("Ruined", TAG_RUIN)):
        st_boxes = collect_all_solid_boxes(st_tag, include_quarry_rocks=False)
        mw_apron_xy = bldg_to_quarry(MW_XY, MW_Z, MW_YAW, 0.0, 560.0, 0.0)
        mw_exit_xy  = bldg_to_quarry(MW_XY, MW_Z, MW_YAW, 0.0, 700.0, 0.0)
        ws_exit_xy  = bldg_to_quarry(WS_XY, WS_Z, WS_YAW, 0.0, 620.0, 0.0)
        test_pts = [
            ("MW_FrontDoor",   bldg_to_quarry(MW_XY, MW_Z, MW_YAW, 0.0, 330.0, 24.0), 34.0, 180.0),
            ("MW_DoorInside",  bldg_to_quarry(MW_XY, MW_Z, MW_YAW, 0.0, 210.0, 24.0), 34.0, 180.0),
            ("MW_CanopyLane",  (mw_apron_xy[0], mw_apron_xy[1], gz_local(mw_apron_xy[0], mw_apron_xy[1]) + 18.0), 68.0, 185.0),
            ("MW_YardApproach",(mw_exit_xy[0],  mw_exit_xy[1],  gz_local(mw_exit_xy[0],  mw_exit_xy[1])  + 18.0), 75.0, 185.0),
            ("WS_FrontDoor",   bldg_to_quarry(WS_XY, WS_Z, WS_YAW, 0.0, 390.0, 24.0), 34.0, 180.0),
            ("WS_DoorInside",  bldg_to_quarry(WS_XY, WS_Z, WS_YAW, 0.0, 260.0, 24.0), 34.0, 180.0),
            ("WS_YardApproach",(ws_exit_xy[0],  ws_exit_xy[1],  gz_local(ws_exit_xy[0],  ws_exit_xy[1])  + 18.0), 65.0, 185.0),
            ("WS_StairFoot",   bldg_to_quarry(WS_XY, WS_Z, WS_YAW, -255.0, -302.0, 24.0), 30.0, 175.0),
            ("WS_StairTop2F",  bldg_to_quarry(WS_XY, WS_Z, WS_YAW,  270.0, -302.0, 320.0), 30.0, 175.0),
        ]
        for cname, (cx, cy, cz), cr, ch in test_pts:
            p0, p1 = (cx - cr, cy - cr, cz), (cx + cr, cy + cr, cz + ch)
            for bname, b0, b1 in st_boxes:
                if _aabb_overlap(p0, p1, b0, b1):
                    walk_blockers.append({"state": st_label, "corridor": cname, "blocker": bname})
    walk_rep = {"all_clear": len(walk_blockers) == 0, "blockers": walk_blockers}

    # 7e) WORKER WALKING ROUTE OBSTACLE CLEARANCE GATE (All 3 Roles Yard + Shelter Interior vs real UE solid boxes!)
    rest_solid = collect_all_solid_boxes(TAG_RESTORED, include_quarry_rocks=False)
    # Add parked Stone Wagon bounding box at local (140, -1960) so Role 2 routes never clip wagon or draft horse!
    wz_vag = gz_local(140.0, -1960.0)
    rest_solid.append(("StoneWagon_Parked", (0.0, -2250.0, wz_vag), (280.0, -1670.0, wz_vag + 220.0)))
    ws_door_out = bldg_to_quarry(WS_XY, WS_Z, WS_YAW, 0.0, 620.0, 0.0)
    worker_yard_routes = {
        "R0_Start":        [(220, -1340), (-120, -1260), (-220, -740), (-380, -680), (-740, -600), (-1080, -490), (-1116.2, -310.6)],
        "R0_LoopOut":      [(-1116.2, -310.6), (-1080, -490), (-700, -420), (-640, -40), (-640, 160)],
        "R0_ToShelter":    [(-1116.2, -310.6), (-1080, -490), (-740, -600), (-380, -680), (-120, -1260), (ws_door_out[0], ws_door_out[1])],
        "R1_Start":        [(220, -1260), (-120, -1260), (-260, -1115), (-343.7, -1096.2)],
        "R1_LoopOut":      [(-343.7, -1096.2), (-260, -1115), (-240, -960), (-360, -740), (-680, -720)],
        "R1_ToShelter":    [(-680, -720), (-360, -740), (-120, -1260), (ws_door_out[0], ws_door_out[1])],
        "R2_Start":        [(220, -1180), (-120, -1260), (-320, -1360)],
        "R2_CarryOut":     [(-320, -1360), (-180, -1680), (-80, -1920)],
        "R2_ToShelter":    [(-80, -1920), (-180, -1680), (-120, -1260), (ws_door_out[0], ws_door_out[1])],
    }
    route_blockers = []
    for rname, pts in worker_yard_routes.items():
        for si in range(len(pts) - 1):
            p0, p1 = pts[si], pts[si + 1]
            steps = max(4, int(math.hypot(p1[0] - p0[0], p1[1] - p0[1]) / 35.0))
            for k in range(steps + 1):
                t = k / float(steps)
                px = p0[0] + (p1[0] - p0[0]) * t
                py = p0[1] + (p1[1] - p0[1]) * t
                pz = gz_local(px, py) + 22.0
                c0, c1 = (px - 28.0, py - 28.0, pz), (px + 28.0, py + 28.0, pz + 165.0)
                for bname, b0, b1 in rest_solid:
                    if ("ChiselStation" in bname or "MasonBench" in bname) and rname.startswith("R1_") and (
                        (si == 0 and k <= 2) or (si == len(pts) - 2 and k >= steps - 2)
                    ):
                        continue
                    if _aabb_overlap(c0, c1, b0, b1):
                        route_blockers.append({"route": rname, "seg": si, "xy": [round(px, 1), round(py, 1)], "blocker": bname})
                        break
    route_rep = {"all_clear": len(route_blockers) == 0, "routes_checked": len(worker_yard_routes), "blockers": route_blockers[:12]}

    # 7f) EXACT OBB EXTERIOR PROP / RAMP / BUILDING CLIPPING GATE (Zero barrel-in-post, crate-in-ramp, or ramp-in-wall!)
    def _kbox_obb_data(be, comp_tf: u.Transform):
        c = be.get_editor_property("center")
        hx = float(be.get_editor_property("x")) * 0.5
        hy = float(be.get_editor_property("y")) * 0.5
        hz = float(be.get_editor_property("z")) * 0.5
        rot = be.get_editor_property("rotation")
        q = u.Rotator(roll=float(rot.roll), pitch=float(rot.pitch), yaw=float(rot.yaw)).quaternion()
        a0, a1 = _kbox_world_aabb(be, comp_tf)
        return (u.Vector(float(c.x), float(c.y), float(c.z)), hx, hy, hz, comp_tf, q, a0, a1)

    def _pts_overlap_kbox(world_pts, kdata, skin_cm: float = 2.0):
        c, hx, hy, hz, comp_tf, q, _a0, _a1 = kdata
        lxs, lys, lzs = [], [], []
        for wp in world_pts:
            loc_comp = u.MathLibrary.inverse_transform_location(comp_tf, wp)
            lp = q.unrotate_vector(loc_comp - c)
            lxs.append(float(lp.x)); lys.append(float(lp.y)); lzs.append(float(lp.z))
        return (min(lxs) < (hx - skin_cm) and max(lxs) > (-hx + skin_cm) and
                min(lys) < (hy - skin_cm) and max(lys) > (-hy + skin_cm) and
                min(lzs) < (hz - skin_cm) and max(lzs) > (-hz + skin_cm))

    def _inst_world_corners(tf: u.Transform, bbox6):
        bx0, by0, bz0, bx1, by1, bz1 = bbox6
        return [tf.transform_location(u.Vector(x, y, z))
                for x in (bx0, bx1) for y in (by0, by1) for z in (bz0, bz1)]

    hero_kboxes = []
    for smc in comp_actor.get_components_by_class(u.StaticMeshComponent):
        if isinstance(smc, u.InstancedStaticMeshComponent):
            continue
        ctags = set(map(str, smc.get_editor_property("component_tags")))
        if TAG_SOLID not in ctags or not (ctags & {TAG_RESTORED, TAG_SHARED}):
            continue
        sm = smc.static_mesh
        if not sm:
            continue
        comp_tf = u.Transform(
            location=smc.get_editor_property("relative_location"),
            rotation=smc.get_editor_property("relative_rotation"),
            scale=smc.get_editor_property("relative_scale3d"),
        )
        body = sm.get_editor_property("body_setup")
        elems = list(body.get_editor_property("agg_geom").get_editor_property("box_elems")) if body else []
        for ei, be in enumerate(elems):
            hero_kboxes.append((f"{sm.get_name()}[{ei}]", _kbox_obb_data(be, comp_tf)))

    dock_kboxes = []
    for key_h, tf_h in (("loading_platform", hism_buckets.get((TAG_RESTORED, "loading_platform", "hero"), [])),
                        ("chisel_station", hism_buckets.get((TAG_RESTORED, "chisel_station", "hero"), [])),
                        ("mining_seam", hism_buckets.get((TAG_SHARED, "mining_seam", "hero"), []))):
        sm_h = sm_cache.get(key_h)
        if not sm_h:
            continue
        body_h = sm_h.get_editor_property("body_setup")
        elems_h = list(body_h.get_editor_property("agg_geom").get_editor_property("box_elems")) if body_h else []
        for inst_tf in tf_h:
            for ei, be in enumerate(elems_h):
                dock_kboxes.append((key_h, f"{sm_h.get_name()}[{ei}]", _kbox_obb_data(be, inst_tf)))

    prop_clips = []
    # Check LoadingPlatform KBoxElems vs ALL 4 Restored Hero Buildings (ZERO ramp-in-wall!)
    for key_h, dname, dk in dock_kboxes:
        if key_h != "loading_platform":
            continue
        c, hx, hy, hz, fwd_tf, fwd_q, da0, da1 = dk
        dpts = [fwd_tf.transform_location(fwd_q.rotate_vector(u.Vector(sx, sy, sz)) + c)
                for sx in (-hx, hx) for sy in (-hy, hy) for sz in (-hz, hz)]
        for hname, hk in hero_kboxes:
            if _aabb_overlap(da0, da1, hk[6], hk[7]) and _pts_overlap_kbox(dpts, hk, skin_cm=1.0):
                prop_clips.append({"prop": dname, "vs": hname})

    # Check EVERY exterior Restored solid prop vs Hero Buildings, LoadingPlatform & pairwise!
    skip_clip_keys = {"camp_fence_panel", "camp_fence_post", "camp_gate_arch", "mining_seam", "loading_platform", "chisel_station"}
    checked_ext = [item for item in exterior_props_audit if item[0] not in skip_clip_keys]
    for idx_p, (pkey, ptf, pbb, pa0, pa1) in enumerate(checked_ext):
        ppts = _inst_world_corners(ptf, pbb)
        for hname, hk in hero_kboxes:
            if _aabb_overlap(pa0, pa1, hk[6], hk[7]) and _pts_overlap_kbox(ppts, hk, skin_cm=2.5):
                prop_clips.append({"prop": f"{pkey}@{round(float(ptf.translation.x),0):.0f},{round(float(ptf.translation.y),0):.0f}", "vs": hname})
        for key_h, dname, dk in dock_kboxes:
            if _aabb_overlap(pa0, pa1, dk[6], dk[7]) and _pts_overlap_kbox(ppts, dk, skin_cm=2.5):
                prop_clips.append({"prop": f"{pkey}@{round(float(ptf.translation.x),0):.0f},{round(float(ptf.translation.y),0):.0f}", "vs": dname})
        for jdx_p in range(idx_p + 1, len(checked_ext)):
            qkey, qtf, qbb, qa0, qa1 = checked_ext[jdx_p]
            if {pkey, qkey} == {"lm_logpile1", "lm_logpile2"}:
                continue
            s_a0 = (pa0[0] + 3.0, pa0[1] + 3.0, pa0[2] + 3.0)
            s_a1 = (pa1[0] - 3.0, pa1[1] - 3.0, pa1[2] - 3.0)
            if _aabb_overlap(s_a0, s_a1, qa0, qa1):
                qpts = _inst_world_corners(qtf, qbb)
                p_in = [u.MathLibrary.inverse_transform_location(ptf, v) for v in qpts]
                bx0, by0, bz0, bx1, by1, bz1 = pbb
                if (min(v.x for v in p_in) < bx1 - 3.0 and max(v.x for v in p_in) > bx0 + 3.0 and
                    min(v.y for v in p_in) < by1 - 3.0 and max(v.y for v in p_in) > by0 + 3.0 and
                    min(v.z for v in p_in) < bz1 - 3.0 and max(v.z for v in p_in) > bz0 + 3.0):
                    prop_clips.append({
                        "prop": f"{pkey}@{round(float(ptf.translation.x),0):.0f},{round(float(ptf.translation.y),0):.0f}",
                        "vs": f"{qkey}@{round(float(qtf.translation.x),0):.0f},{round(float(qtf.translation.y),0):.0f}",
                    })
    prop_clip_rep = {"all_clear": len(prop_clips) == 0, "exterior_props_checked": len(checked_ext), "clips": prop_clips[:12]}

    # 7g) WORKSTATION WORKER BODY CLEARANCE GATE (Exact OBB check for Role 0 & Role 1 20 cm body/apron box -> ZERO bench/rock clip!)
    workstation_checks = [
        ("Role0_Pickaxe", (-1116.2, -310.6), 20.0),
        ("Role1_Chisel",  ( -343.7, -1096.2), 20.0),
    ]
    ws_clips = []
    ws_clearances = {}
    for wlabel, (wx, wy), wrad in workstation_checks:
        wz = gz_local(wx, wy)
        wpts = [u.Vector(wx + dx, wy + dy, wz + dz)
                for dx in (-wrad, wrad) for dy in (-wrad, wrad) for dz in (12.0, 165.0)]
        wa0, wa1 = (wx - wrad, wy - wrad, wz + 12.0), (wx + wrad, wy + wrad, wz + 165.0)
        min_edge_cm = 999.0
        for _kh, dname, dk in dock_kboxes:
            c, hx, hy, hz, comp_tf, q, da0, da1 = dk
            lp_ctr = q.unrotate_vector(u.MathLibrary.inverse_transform_location(comp_tf, u.Vector(wx, wy, wz + 85.0)) - c)
            dx_e = abs(float(lp_ctr.x)) - hx
            dy_e = abs(float(lp_ctr.y)) - hy
            edge_dist = max(dx_e, dy_e)
            if edge_dist < min_edge_cm:
                min_edge_cm = edge_dist
            if _aabb_overlap(wa0, wa1, da0, da1) and _pts_overlap_kbox(wpts, dk, skin_cm=0.0):
                ws_clips.append({"worker": wlabel, "vs": dname, "center_edge_cm": round(edge_dist, 1)})
        for hname, hk in hero_kboxes:
            if _aabb_overlap(wa0, wa1, hk[6], hk[7]) and _pts_overlap_kbox(wpts, hk, skin_cm=0.0):
                ws_clips.append({"worker": wlabel, "vs": hname})
        ws_clearances[wlabel] = round(min_edge_cm, 1)
    ws_clear_rep = {"all_clear": len(ws_clips) == 0, "center_to_station_edge_cm": ws_clearances, "clips": ws_clips}

    print("[QRY-GROUND]", json.dumps(ground_rep))
    print("[QRY-MATS]", json.dumps(mat_rep))
    print("[QRY-SPAWNS]", json.dumps(spawn_rep))
    print("[QRY-WALK]", json.dumps(walk_rep))
    print("[QRY-ROUTES]", json.dumps(route_rep))
    print("[QRY-PROP-CLIP]", json.dumps(prop_clip_rep))
    print("[QRY-WORKSTATION-CLEAR]", json.dumps(ws_clear_rep))
    if floating or unburied_bldgs:
        raise RuntimeError("ZERO-FLOATING AUDIT FAILED: " + json.dumps(ground_rep))
    if not mat_rep["all_clear"]:
        raise RuntimeError("MATERIAL USAGE AUDIT FAILED: " + json.dumps(mat_issues[:8]))
    if not spawn_rep["all_clear"]:
        raise RuntimeError("MONSTER SPAWN CLEARANCE AUDIT FAILED: " + json.dumps(spawn_blockers[:12]))
    if not walk_rep["all_clear"]:
        raise RuntimeError("DOORWAY/STAIR WALKABILITY AUDIT FAILED: " + json.dumps(walk_blockers[:12]))
    if not route_rep["all_clear"]:
        raise RuntimeError("WORKER ROUTE OBSTACLE AUDIT FAILED: " + json.dumps(route_blockers[:12]))
    if not prop_clip_rep["all_clear"]:
        raise RuntimeError("PROP CLIPPING AUDIT FAILED: " + json.dumps(prop_clips[:12]))
    if not ws_clear_rep["all_clear"]:
        raise RuntimeError("WORKSTATION CLEARANCE AUDIT FAILED: " + json.dumps(ws_clips[:12]))

    return {
        "buildings_restored": len(restored_heroes),
        "buildings_ruined": len(ruined_heroes),
        "hism_components": hism_count,
        "prop_instances": inst_total,
        "decals_total": decal_count,
        "practical_lights": len(lamp_audit),
        "ambient_vfx": vfx_count,
        "grounding_audit": ground_rep,
        "material_usage_audit": mat_rep,
        "spawn_clearance_audit": spawn_rep,
        "walkability_audit": walk_rep,
        "prop_clip_audit": prop_clip_rep,
        "workstation_clear_audit": ws_clear_rep,
    }


def audit_quarry_vram():
    """Verify Nanite coverage, <=1024/512/256 texture caps, zero NeverStream, and estimated Quarry VRAM MB <= 24.0."""
    qry_dir = "/Game/ForestPathStudy/VillageRegion/Quarry"
    exempt_non_nanite = {
        "SM_QRY_MasonWorkshop", "SM_QRY_WorkerShelter", "SM_QRY_HeavyDerrick", "SM_QRY_CliffScaffold",
        "SM_QRY_HorseTrough",
        "SM_QRY_WorkshopDoor_L", "SM_QRY_WorkshopDoor_R", "SM_QRY_ShelterDoor_L", "SM_QRY_ShelterDoor_R",
        "SM_QRY_MasonWorkshop_Ruined", "SM_QRY_WorkerShelter_Ruined", "SM_QRY_HeavyDerrick_Ruined", "SM_QRY_CliffScaffold_Ruined",
        "SM_QRY_StoneWagon_Chassis", "SM_QRY_StoneWagon_StoneLoad",
        "SM_QRY_CarriedStoneBlock", "SM_QRY_MasonHammer", "SM_QRY_MasonChisel",
    }
    nanite_ok = nanite_fail = tex_total = tex_uncapped = vram_bytes = 0
    for apath in sorted(lib.list_assets(qry_dir, recursive=True, include_folder=False)):
        obj = u.load_asset(apath)
        if isinstance(obj, u.StaticMesh):
            if obj.get_name() in exempt_non_nanite:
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
    print("[QRY-VRAM]", json.dumps(rep))
    if nanite_fail > 0 or tex_uncapped > 0 or rep["est_vram_mb"] > 24.0:
        raise RuntimeError("VRAM/NANITE AUDIT FAILED: " + json.dumps(rep))
    return rep


def main():
    QRY_BATCH.mkdir(parents=True, exist_ok=True)
    cat_file = QRY_SRC / "quarry-asset-catalog.json"
    if os.environ.get("FPS_QUARRY_SKIP_IMPORT") == "1" and cat_file.is_file():
        catalog = json.loads(cat_file.read_text(encoding="utf-8"))
        print(f"[QRY-SKIP-IMP] Reusing existing Stage catalog from {cat_file}")
    else:
        catalog = q_imp.import_all(QRY_SRC)
    ops_receipt = q_ops.main()

    world = save_utils.load_map(QUARRY_MAP)
    if not world:
        raise RuntimeError("Could not load L_ForestQuarry: " + QUARRY_MAP)

    clean_rep = prune_obsolete_quarry_placeholders(world)
    comp_rep = assemble_quarry_camp_compound(world, catalog)
    vram_rep = audit_quarry_vram()

    if not save_utils.save_map(world, QUARRY_MAP):
        raise RuntimeError("Failed saving upgraded L_ForestQuarry!")

    summary = {
        "batch": "QuarryCamp-R3",
        "map": QUARRY_MAP,
        "clean": clean_rep,
        "compound": comp_rep,
        "vram": vram_rep,
        "animations": ops_receipt["animations"],
        "pickaxe_in_hand_r": ops_receipt["pickaxe_in_hand_r"],
        "hammer_in_hand_r": ops_receipt["hammer_in_hand_r"],
        "chisel_in_hand_l": ops_receipt["chisel_in_hand_l"],
    }
    (QRY_BATCH / "quarry-bake-r1.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print("QUARRY_CAMP_R3_AUTHOR_OK", flush=True)


if __name__ == "__main__":
    main()
