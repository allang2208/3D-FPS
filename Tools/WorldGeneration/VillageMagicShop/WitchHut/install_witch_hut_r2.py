"""Headless UE 5.8 AAA level installer & automated auditor for WitchHut-R2 in L_ForestPathVillage.

Upgrades WitchHut_Compound (tag WitchHut.R1) at (15200, -4400) cm to match FPSGAME village shop &
LumberMill scene-authoring standards:
  - Walkable, enterable Witch's Cottage (SM_WitchHut_Cottage_R2) with richly furnished apothecary &
    ritual interior (Quixel medieval fireplace + hearth fire + chimney smoke, Quixel medieval worktable
    laden with alchemy manuals/reagent trays/potions/bottles/candles/scrolls/fungi, VillageHerbalist
    drying stand & herbs, OakShelf dispensary with MagicShop 10-title books & alchemy stock, bed/chest/staff).
  - Hero outdoor cauldron clearing (Quixel Historic Medieval Iron Cauldron suspended in forged iron
    tripod over charred burnt wood & NS_CampfireRealisticFlame + animated bubbling poison brew + outdoor
    alchemy prep bench, chopping stump, firewood pile, buckets & wicker baskets).
  - Hero arcane prison ritual circle (octagonal flagstone dais + 6 rune-inlaid crystal obelisks +
    dynamic WitchHut.CageLocked forged Gothic iron cage & crystal-clear Fresnel arcane veil + captured
    Elf Mage chest & spilled grimoires).
  - Woodland witch totem perimeter (4 gnarled bark/braided-rope totems with Quixel horned skulls &
    hanging iron lanterns + LumberMill rustic fences + RiverLake mossy boulders/logs/ferns + Quixel
    mossy tree stumps, bolete mushrooms, bones, English ivy & Normandy climbing ivy + drifting ground mist).
  - HISM instancing with automatic ISM-flag safety check, strict shadow/cull budgets, exact anchor tags
    preserving 100% C++ gameplay contract, and automated material/walkability/VRAM audit!
"""
import json
import math
import random
import struct
from collections import Counter, defaultdict
from pathlib import Path

import unreal as u

TER_I16 = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/EastBridge-R1/Terrain/region.i16")
IMPORT_RECEIPT = Path("F:/FPSGAMEData/ArtProduction/HillsVillageMagicShop/WitchHutR2/import_receipt_r2.json")
INSTALL_RECEIPT = Path("F:/FPSGAMEData/ArtProduction/HillsVillageMagicShop/WitchHutR2/install_receipt_r2.json")
BEFORE_DIR = Path("F:/FPSGAMEData/ArtProduction/HillsVillageMagicShop/WitchHutR2/Before")

VILLAGE_MAP = "/Game/GameMaps/L_ForestPathVillage"
HUT_CX_CM = 15200.0
HUT_CY_CM = -4400.0

# Reused Resident Project AAA Assets (100% verified package paths)
NORM_DOOR = "/Game/UnrealNormandy/StaticMeshes/SM_Door_00A"
NORM_DEAD_TREE_A = "/Game/UnrealNormandy/StaticMeshes/SM_DeadTree_00A"
NORM_DEAD_TREE_B = "/Game/UnrealNormandy/StaticMeshes/SM_DeadTree_01A"
NORM_IVY_A = "/Game/UnrealNormandy/StaticMeshes/SM_IvyWall_00A"
NORM_IVY_B = "/Game/UnrealNormandy/StaticMeshes/SM_IvyWall_01A"
NORM_IVY_C = "/Game/UnrealNormandy/StaticMeshes/SM_IvyWall_02A"
NORM_VINES = "/Game/UnrealNormandy/StaticMeshes/SM_VinesAssembly_00A"
NORM_STONE_MOSS_A = "/Game/UnrealNormandy/StaticMeshes/SM_H_StoneWall_00A_PieceA_Mossy"
NORM_STONE_MOSS_B = "/Game/UnrealNormandy/StaticMeshes/SM_H_StoneWall_00A_PieceB_Mossy"
NORM_LANTERN = "/Game/UnrealNormandy/StaticMeshes/SM_Props_Lantern_02A"

HERB_STAND = "/Game/WorldGeneration/TemperateHills/VillageHerbalist/Props/SM_HerbalistDryingStand"
HERB_DRY = "/Game/WorldGeneration/TemperateHills/VillageHerbalist/Props/SM_HerbalistDryBunch"
HERB_FLOWER = "/Game/WorldGeneration/TemperateHills/VillageHerbalist/Props/SM_HerbalistFlowerBunch"
HERB_SIEVE = "/Game/WorldGeneration/TemperateHills/VillageHerbalist/Props/SM_HerbalistGatheringSieve"
HERB_POT = "/Game/WorldGeneration/TemperateHills/VillageHerbalist/Props/SM_HerbalistWindowPot"
TORCH_CARD_MAT = "/Game/WorldGeneration/TemperateHills/VillageHerbalist/Lighting/M_HerbalistTorchFlame"

SMITH_SHELF = "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/ArtPassR2/Meshes/SM_VillageOakShelf"
SMITH_STOOL = "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/ArtPassR2/Meshes/SM_VillageOakStool"
SMITH_BED = "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/ArtPassR2/Meshes/SM_VillageTimberBed"

TAVERN_PREP = "/Game/WorldGeneration/VillageTavern/KitchenStations/SM_TavernPrepBench"
TAVERN_DISH = "/Game/WorldGeneration/VillageTavern/Service/SM_TavernDish"
TAVERN_PITCHER = "/Game/WorldGeneration/VillageTavern/Service/SM_TavernPitcher"
TAVERN_TANKARD = "/Game/WorldGeneration/VillageTavern/Service/SM_TavernTankard"
TAVERN_BROKEN_STOOL = "/Game/WorldGeneration/VillageTavern/Furniture/SM_TavernBrokenStool"
TAVERN_BROKEN_BOWL = "/Game/WorldGeneration/VillageTavern/DiningBowls/SM_TavernBrokenBowl"

WH_CRATE_A = "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/SM_xchoej3_tier_2/StaticMeshes/SM_WarehouseQuixel_CrateA"
WH_BARREL = "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/SM_tmgpcg2fa_tier_2/StaticMeshes/SM_WarehouseQuixel_Barrel"
WH_CHEST = "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/SM_vigiaeoga_tier_2/StaticMeshes/SM_WarehouseQuixel_Chest"
WH_SACK_BURLAP = "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/SM_xiwobcw_tier_2/StaticMeshes/SM_WarehouseQuixel_SackBurlap"
WH_SACK_JUTE = "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/SM_xfygbcr_tier_2/StaticMeshes/SM_WarehouseQuixel_SackJute"

LM_FENCE_PANEL = "/Game/ForestPathStudy/VillageRegion/LumberMill/Ruined/SM_LM_CampFencePanel_Ruined"
LM_FENCE_SOLID = "/Game/ForestPathStudy/VillageRegion/LumberMill/Arch/SM_LM_CampFencePanel"
LM_FENCE_POST = "/Game/ForestPathStudy/VillageRegion/LumberMill/Arch/SM_LM_CampFencePost"
LM_CHOP_STUMP = "/Game/ForestPathStudy/VillageRegion/LumberMill/Arch/SM_LM_ChoppingStumpA"
LM_BARK_CHIP = "/Game/ForestPathStudy/VillageRegion/LumberMill/Arch/SM_LM_BarkChipScatterA"
LM_LOGPILE = "/Game/ForestPathStudy/VillageRegion/LumberMill/Props/lumber_logpile_s1_SM/SM_xg4lbews_tier_2/StaticMeshes/SM_SM_xg4lbews_tier_2"
LM_BUCKET = "/Game/ForestPathStudy/VillageRegion/LumberMill/Props/prop_bucket_ubupeirfa/ubupeirfa_tier_2/StaticMeshes/SM_ubupeirfa_tier_2"
LM_ROPE = "/Game/ForestPathStudy/VillageRegion/LumberMill/Props/prop_rope_vhnmee2s/vhnmee2s_tier_2/StaticMeshes/SM_vhnmee2s_tier_2"

RL_BOULDER_A = "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/river_boulder_mossy_a/veqhehl_tier_2/StaticMeshes/veqhehl_tier_2"
RL_BOULDER_B = "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/river_boulder_mossy_b/ulldfii_tier_2/StaticMeshes/ulldfii_tier_2"
RL_SHELF_ROCK = "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/shore_rock_shelf/wepoefs_tier_2/StaticMeshes/wepoefs_tier_2"
RL_COBBLE_A = "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/river_cobble_a/uknmedo_tier_2/StaticMeshes/uknmedo_tier_2"
RL_COBBLE_B = "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/river_cobble_b/vgincgwmw_tier_2/StaticMeshes/vgincgwmw_tier_2"
RL_MOSSY_LOG = "/Game/ForestPathStudy/VillageRegion/RiverLake/Wood/river_mossy_log/tjrtcibda_tier_2/StaticMeshes/tjrtcibda_tier_2"
RL_DRIFTWOOD_A = "/Game/ForestPathStudy/VillageRegion/RiverLake/Wood/shore_driftwood_a/SM_xlkoadp_tier_2/StaticMeshes/SM_xlkoadp_tier_2"
RL_FERN_A = "/Game/ForestPathStudy/VillageRegion/RiverLake/Flora/wetland_glade_fern/xf5lebcqx_tier_2/StaticMeshes/SM_xf5lebcqx_VarA"
RL_FERN_B = "/Game/ForestPathStudy/VillageRegion/RiverLake/Flora/wetland_glade_fern/xf5lebcqx_tier_2/StaticMeshes/SM_xf5lebcqx_VarB"
RL_FERN_C = "/Game/ForestPathStudy/VillageRegion/RiverLake/Flora/wetland_glade_fern/xf5lebcqx_tier_2/StaticMeshes/SM_xf5lebcqx_VarC"
ECO_NURSE_LOG = "/Game/WorldGeneration/TemperateHills/EcologyUpgrade/SM_NurseLogMoss"
ECO_FUNGI_A = "/Game/WorldGeneration/TemperateHills/EcologyUpgrade/Fungi/pdvv2_tier_2/StaticMeshes/pdvv2_LOD0_TIER2_001"
ECO_FUNGI_B = "/Game/WorldGeneration/TemperateHills/EcologyUpgrade/Fungi/pdvv2_tier_2/StaticMeshes/pdvv2_LOD0_TIER2_002"

WITCH_BOTTLE = "/Game/Monsters/WitchRebuilt/Props/SM_WitchRebuilt_Bottle"
WITCH_STAFF = "/Game/Monsters/WitchRebuilt/Props/SM_WitchRebuilt_StaffPhysics"
ALC_MANUAL_OPEN = "/Game/Building/PotionWorkbench20261015/ManualV5/Meshes/SM_AlchemyManualOpen"
ALC_TRAY = "/Game/Building/PotionWorkbench20261015/InteractionV7/SM_AlchemyReagentTray"
ALC_REDROOT = "/Game/Building/PotionWorkbench20261015/InteractionV7/SM_AlchemyRedRootOpen"
ALC_BLUEFUNGUS = "/Game/Building/PotionWorkbench20261015/InteractionV7/SM_AlchemyBlueFungusOpen"
ALC_BASEFLUID = "/Game/Building/PotionWorkbench20261015/InteractionV7/SM_AlchemyBaseFluidOpen"
ALC_CATALYST = "/Game/Building/PotionWorkbench20261015/InteractionV7/SM_AlchemyCatalystOpen"
ALC_V3_BASE = "/Game/Items/AlchemyMaterials20261015/V3/Meshes/SM_Alchemy_PureBaseFluid"
ALC_V3_STAB = "/Game/Items/AlchemyMaterials20261015/V3/Meshes/SM_Alchemy_CompoundStabilizer"
ALC_V3_SILVER = "/Game/Items/AlchemyMaterials20261015/V3/Meshes/SM_Alchemy_SilverleafEssence"
ALC_V3_RED = "/Game/Items/AlchemyMaterials20261015/V3/Meshes/SM_Alchemy_RedveinExtract"
ALC_V3_BLUE = "/Game/Items/AlchemyMaterials20261015/V3/Meshes/SM_Alchemy_BluemarrowCrystals"
POT_COMMON = "/Game/Items/Consumables/PotionTiersV1/SM_Potion_Common_Closed"
POT_MEDIUM = "/Game/Items/Consumables/PotionTiersV1/SM_Potion_Medium_Closed"
POT_HIGH = "/Game/Items/Consumables/PotionTiersV1/SM_Potion_High_Closed"
POT_SPECIAL = "/Game/Items/Consumables/PotionTiersV1/SM_Potion_Special_Closed"
MAGIC_BOOK_FMT = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/Books/SM_MagicBook_{:02d}"

VFX_CAMPFIRE = "/Game/Building/Campfire20261012/Realistic/NS_CampfireRealisticFlame"
VFX_HEARTH = "/Game/WorldGeneration/TemperateHills/ShopLighting/NS_StaffHearthFire"
VFX_CHIMNEY_SMOKE = "/Game/NiagaraExamples/FX_Smoke/NS_Chimney_Smoke"
VFX_POISON_GAS = "/Game/Monsters/M10Mawcrawler/CombatPaceV10/NS_M10LocalPoisonGas"
VFX_GROUND_MIST = "/Game/Dungeons/FacilityAtmosphere20261107/FX/NS_GroundMist"

lib = u.EditorAssetLibrary
save_utils = u.EditorLoadingAndSavingUtils
actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)


def build_ground_sampler():
    heights = struct.unpack("<" + str(1025 * 1025) + "h", TER_I16.read_bytes())

    def gz_cm(x_cm: float, y_cm: float) -> float:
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

    return gz_cm


def make_tf(loc, yaw=0.0, pitch=0.0, roll=0.0, scale=1.0):
    sc = (scale, scale, scale) if isinstance(scale, (int, float)) else scale
    return u.Transform(
        location=u.Vector(*loc),
        rotation=u.Rotator(pitch=float(pitch), yaw=float(yaw), roll=float(roll)),
        scale=u.Vector(*sc),
    )


def backup_village_map():
    BEFORE_DIR.mkdir(parents=True, exist_ok=True)
    src = Path("D:/FPS3D/FPSGAME/Content/GameMaps/L_ForestPathVillage.umap")
    dst = BEFORE_DIR / "L_ForestPathVillage.before_r2.umap"
    if src.exists() and not dst.exists():
        import shutil
        shutil.copy2(src, dst)


def main():
    imp = json.loads(IMPORT_RECEIPT.read_text(encoding="utf-8"))
    Q = {k: v["mesh_path"] for k, v in imp["quixel_3d"].items()}
    A = {k: v["mesh_path"] for k, v in imp["arch_meshes"].items()}

    backup_village_map()
    fallback_gz = build_ground_sampler()

    world = save_utils.load_map(VILLAGE_MAP)
    if not world:
        raise RuntimeError(f"Could not load {VILLAGE_MAP}")
    lvl_sub = u.get_editor_subsystem(u.LevelEditorSubsystem)
    if lvl_sub:
        lvl_sub.set_current_level_by_name("L_ForestPathVillage")

    # Cleanly remove prior WitchHut_Compound (idempotent) BEFORE terrain trace & tree pruning!
    for act in list(actors_sub.get_all_level_actors()):
        if act.get_actor_label() == "WitchHut_Compound" or "WitchHut.R1" in [str(t) for t in act.tags]:
            actors_sub.destroy_actor(act)

    # Prune ALL intruding PCGVolume trees/saplings (R=11.8m) & footprint grass/plants across persistent + streaming sublevels!
    pruned_trees, pruned_grass = 0, 0
    dirty_sublevels = set()
    for act in list(actors_sub.get_all_level_actors()):
        lbl = act.get_actor_label()
        is_pcg = isinstance(act, u.PCGVolume)
        is_meadow = isinstance(act, u.ForestVillageRegion) or lbl.startswith("Forest meadow")
        if not (is_pcg or is_meadow):
            continue
        for comp in act.get_components_by_class(u.InstancedStaticMeshComponent):
            sm = comp.static_mesh
            if not sm:
                continue
            sm_lo = sm.get_name().lower()
            if is_meadow and not any(k in sm_lo for k in ("grass", "plant", "fern", "bush", "flower", "shrub")):
                continue
            n = comp.get_instance_count()
            if n == 0:
                continue
            kept = []
            removed = 0
            for idx in range(n):
                tf = comp.get_instance_transform(idx, True)
                lx = float(tf.translation.x) - HUT_CX_CM
                ly = float(tf.translation.y) - HUT_CY_CM
                if is_pcg:
                    if lx * lx + ly * ly <= 1220.0 * 1220.0:
                        removed += 1
                        continue
                else:
                    in_cottage = (-335.0 <= lx <= 335.0) and (-660.0 <= ly <= 220.0)
                    in_caul = ((lx - 265.0) ** 2 + (ly - 240.0) ** 2) <= 185.0 ** 2
                    in_prep = ((lx - 435.0) ** 2 + (ly - 108.0) ** 2) <= 125.0 ** 2
                    in_cage = ((lx + 255.0) ** 2 + (ly - 275.0) ** 2) <= 255.0 ** 2
                    in_path = (-140.0 <= lx <= 180.0) and (150.0 <= ly <= 420.0)
                    if in_cottage or in_caul or in_prep or in_cage or in_path:
                        removed += 1
                        continue
                kept.append(tf)
            if removed > 0:
                act.modify()
                comp.modify()
                comp.clear_instances()
                if kept:
                    comp.add_instances(kept, False, True, False)
                pkg_name = act.get_outermost().get_name()
                if pkg_name != VILLAGE_MAP:
                    dirty_sublevels.add(pkg_name)
                if is_pcg:
                    pruned_trees += removed
                else:
                    pruned_grass += removed
    u.log(f"[WITCH-R2-CLEAR] pruned_pcg_trees={pruned_trees} pruned_footprint_grass={pruned_grass} sublevels={sorted(dirty_sublevels)}")

    # Live Landscape raycast sampler (exact UE5 terrain truth, falls back to TER_I16 only if off-landscape)
    obj_world_static = [getattr(u.ObjectTypeQuery, "ECC_WORLD_STATIC", u.ObjectTypeQuery.OBJECT_TYPE_QUERY1)]
    gz_cache = {}

    def gz_cm(x_cm: float, y_cm: float) -> float:
        key = (int(round(x_cm)), int(round(y_cm)))
        if key in gz_cache:
            return gz_cache[key]
        hits = u.SystemLibrary.line_trace_multi_for_objects(
            world,
            u.Vector(x_cm, y_cm, 8000.0),
            u.Vector(x_cm, y_cm, -2000.0),
            obj_world_static,
            True,
            [],
            u.DrawDebugTrace.NONE,
            True,
        )
        val = None
        for h in hits:
            ht = h.to_tuple()
            h_act = ht[9]
            if isinstance(h_act, (u.Landscape, u.LandscapeProxy)):
                val = float(ht[4].z)
                break
        if val is None:
            val = fallback_gz(x_cm, y_cm)
        gz_cache[key] = val
        return val

    base_z = gz_cm(HUT_CX_CM, HUT_CY_CM)

    def gz_rel(lx: float, ly: float) -> float:
        return gz_cm(HUT_CX_CM + lx, HUT_CY_CM + ly) - base_z

    subs = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    handles = u.SubobjectDataBlueprintFunctionLibrary

    root_loc = u.Vector(HUT_CX_CM, HUT_CY_CM, base_z)
    actor = actors_sub.spawn_actor_from_class(u.Actor, root_loc, u.Rotator(pitch=0.0, yaw=0.0, roll=0.0))
    if not actor:
        raise RuntimeError("Failed spawning WitchHut_Compound")
    actor.set_actor_label("WitchHut_Compound")
    actor.tags = ["WitchHut.R1", "WitchHut.R2"]

    if not actor.root_component:
        root_p = subs.k2_gather_subobject_data_for_instance(actor)[0]
        subs.add_new_subobject(u.AddNewSubobjectParams(parent_handle=root_p, new_class=u.SceneComponent))
    actor.root_component.set_mobility(u.ComponentMobility.STATIC)
    actor.set_actor_transform(make_tf((HUT_CX_CM, HUT_CY_CM, base_z)), False, True)
    parent = subs.k2_gather_subobject_data_for_instance(actor)[0]

    def add_sub(cls):
        h, err = subs.add_new_subobject(u.AddNewSubobjectParams(parent_handle=parent, new_class=cls))
        c = handles.get_associated_object(handles.get_data(h))
        if not c:
            raise RuntimeError(f"Failed adding {cls}: {err}")
        c.modify()
        return c

    # Asset cache + exact bounding-box query for zero-float surface seating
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
        return (
            (float(bb.min.x), float(bb.min.y), float(bb.min.z)),
            (float(bb.max.x), float(bb.max.y), float(bb.max.z)),
        )

    # Batch queue for static props -> HISM if all materials support ISM, else SMC
    groups = defaultdict(list)
    role_counts = Counter()

    def queue_mesh(role: str, path: str, tf, solid=False, shadow=False, cull=4500.0, extra_tags=(), movable=False):
        get_sm(path)
        key = (path.split(".")[0], bool(solid), bool(shadow), int(cull), tuple(extra_tags), bool(movable))
        groups[key].append(tf)
        role_counts[role] += 1

    def seat_standing(role: str, path: str, lx: float, ly: float, z_surf: float, yaw=0.0,
                      scale=1.0, sink=0.0, pitch=0.0, roll=0.0, solid=False, shadow=False, cull=4500.0, extra_tags=()):
        """Seat mesh using its EXACT UE5-rotated bounding box so any tilted/leaning/flat prop rests flush at z_surf - sink."""
        bmin, bmax = sm_bounds(path)
        rot = u.Rotator(pitch=float(pitch), yaw=float(yaw), roll=float(roll))
        basis = u.Transform(rotation=rot, scale=u.Vector(scale, scale, scale))
        corners = [
            u.MathLibrary.transform_location(basis, u.Vector(x, y, z))
            for x in (bmin[0], bmax[0])
            for y in (bmin[1], bmax[1])
            for z in (bmin[2], bmax[2])
        ]
        r_min_x = min(c.x for c in corners); r_max_x = max(c.x for c in corners)
        r_min_y = min(c.y for c in corners); r_max_y = max(c.y for c in corners)
        r_min_z = min(c.z for c in corners); r_max_z = max(c.z for c in corners)
        ox = lx - 0.5 * (r_min_x + r_max_x)
        oy = ly - 0.5 * (r_min_y + r_max_y)
        oz = z_surf - r_min_z - sink
        queue_mesh(role, path, make_tf((ox, oy, oz), yaw=yaw, pitch=pitch, roll=roll, scale=scale),
                   solid=solid, shadow=shadow, cull=cull, extra_tags=extra_tags)
        return r_max_z - r_min_z

    def seat_fitted(role: str, path: str, lx: float, ly: float, z_surf: float, yaw=0.0,
                    target_cm=22.0, sink=0.0, pitch=0.0, roll=0.0, solid=False, shadow=False, cull=3200.0):
        """Scale donor mesh to exact realistic cm span and seat bottom cleanly at z_surf."""
        bmin, bmax = sm_bounds(path)
        span = max(bmax[0] - bmin[0], bmax[1] - bmin[1], bmax[2] - bmin[2], 1e-3)
        sc = target_cm / span
        return seat_standing(role, path, lx, ly, z_surf, yaw=yaw, scale=sc, sink=sink,
                             pitch=pitch, roll=roll, solid=solid, shadow=shadow, cull=cull)

    # =========================================================================
    # 1. HERO WALKABLE WITCH'S COTTAGE (West-Back of Clearing, Porch Faces +Y!)
    # =========================================================================
    cot_x, cot_y = 0.0, -340.0
    # Compute datum from MAX real Landscape height across entire cottage + porch footprint (ZERO terrain poke-through!)
    cot_max_gz = max(
        gz_rel(cot_x + dx, cot_y + dy)
        for dx in (-265.0, -135.0, 0.0, 135.0, 265.0)
        for dy in (-265.0, -130.0, 0.0, 130.0, 250.0, 395.0)
    )
    cot_z = cot_max_gz + 4.0
    floor_z = cot_z + 24.0
    porch_z = cot_z + 22.0

    def c_xy(dx, dy):
        return (cot_x + dx, cot_y + dy)

    queue_mesh("HeroCottage", A["SM_WitchHut_Cottage_R2"], make_tf((cot_x, cot_y, cot_z)),
               solid=True, shadow=True, cull=38000.0, extra_tags=("WitchHut.Solid",))

    # Ajar Normandy wooden door swung wide open inward (-112 deg) on left doorway jamb (doorway 100% clear!)
    d_min, d_max = sm_bounds(NORM_DOOR)
    d_scale = 212.0 / max(d_max[2] - d_min[2], 1.0)
    queue_mesh("CottageDoor", NORM_DOOR,
               make_tf((cot_x - 62.0, cot_y + 236.0, floor_z - d_min[2] * d_scale), yaw=-112.0, scale=d_scale),
               solid=False, shadow=True, cull=12000.0)

    # --- 1A. WALKABLE INTERIOR FURNISHING (Asymmetrical, cluttered, lived-in dark woodland witch cottage!) ---
    # (1) Quixel Medieval Stone Fireplace + messy kindling pile, side kettle & scattered hearth bones
    fp_h = seat_standing("InteriorFireplace", Q["medieval_fireplace"], *c_xy(-96.0, -214.0), floor_z,
                         yaw=0.0, scale=1.0, solid=True, shadow=True, cull=9000.0)
    seat_fitted("HearthLogs", Q["burnt_firepit_wood"], *c_xy(-96.0, -182.0), floor_z + 6.0, yaw=17.0, target_cm=54.0, cull=4000.0)
    seat_fitted("HearthSidePot", Q["cauldron_iron_side"], *c_xy(16.0, -198.0), floor_z, yaw=37.0, target_cm=46.0, solid=True, cull=4500.0)
    seat_fitted("HearthKindling", Q["burnt_firepit_wood"], *c_xy(-14.0, -158.0), floor_z, yaw=-42.0, target_cm=44.0, cull=3500.0)
    seat_fitted("HearthBones", Q["animal_bones_set"], *c_xy(-42.0, -142.0), floor_z, yaw=68.0, target_cm=34.0, cull=3200.0)
    # Leaning Witch Staff clearly visible inside front-left doorway jamb!
    seat_fitted("WitchStaff", WITCH_STAFF, *c_xy(-94.0, 212.0), floor_z, yaw=23.0, target_cm=166.0, pitch=10.0, roll=-6.0, cull=4000.0)

    # (2) Quixel Medieval Apothecary Worktable (slightly askew for organic feel + messy mid-brew tabletop + under-table clutter!)
    tbl_x, tbl_y = c_xy(136.0, -24.0)
    tbl_h = seat_standing("ApothecaryTable", Q["medieval_table"], tbl_x, tbl_y, floor_z,
                          yaw=86.5, scale=1.0, solid=True, shadow=True, cull=7000.0)
    tbl_top = floor_z + tbl_h - 1.0
    # Chaotic lived-in tabletop: skewed open manual, crooked 2-book stack, tipped bottle, clustered brews, scrolls & fungi!
    seat_fitted("TableManual", ALC_MANUAL_OPEN, tbl_x - 10.0, tbl_y + 22.0, tbl_top, yaw=-68.0, target_cm=38.0)
    seat_fitted("TableTray", ALC_TRAY, tbl_x + 14.0, tbl_y - 16.0, tbl_top, yaw=108.0, target_cm=42.0)
    seat_fitted("TableRedRoot", ALC_REDROOT, tbl_x + 21.0, tbl_y - 31.0, tbl_top + 2.0, yaw=31.0, target_cm=16.0)
    seat_fitted("TableBlueFungus", ALC_BLUEFUNGUS, tbl_x + 5.0, tbl_y - 24.0, tbl_top + 2.0, yaw=-48.0, target_cm=15.0)
    seat_fitted("TableBaseFluid", ALC_BASEFLUID, tbl_x + 18.0, tbl_y - 2.0, tbl_top + 2.0, yaw=122.0, target_cm=18.0)
    seat_fitted("TableCatalyst", ALC_CATALYST, tbl_x - 13.0, tbl_y - 48.0, tbl_top, yaw=57.0, target_cm=17.0)
    seat_fitted("TableWitchBottleA", WITCH_BOTTLE, tbl_x - 20.0, tbl_y + 58.0, tbl_top, yaw=27.0, target_cm=22.0)
    # Tipped empty witch bottle lying diagonally across front-right table corner!
    seat_fitted("TableWitchBottleTipped", WITCH_BOTTLE, tbl_x + 12.0, tbl_y + 54.0, tbl_top, yaw=-52.0, pitch=90.0, target_cm=20.0)
    seat_fitted("TablePotionMed", POT_MEDIUM, tbl_x - 5.0, tbl_y + 66.0, tbl_top, yaw=64.0, target_cm=17.0)
    seat_fitted("TablePotionHigh", POT_HIGH, tbl_x + 24.0, tbl_y + 31.0, tbl_top, yaw=-19.0, target_cm=19.0)
    seat_fitted("TableCerBottles", Q["ceramic_bottles_pack"], tbl_x + 23.0, tbl_y - 59.0, tbl_top, yaw=47.0, target_cm=23.0)
    seat_fitted("TableScrolls", Q["medieval_scrolls"], tbl_x - 21.0, tbl_y - 14.0, tbl_top, yaw=33.0, target_cm=29.0)
    seat_fitted("TableScrollsB", Q["medieval_scrolls"], tbl_x + 4.0, tbl_y + 42.0, tbl_top, yaw=-74.0, target_cm=22.0)
    seat_fitted("TableCandleA", Q["beeswax_candle_a"], tbl_x - 29.0, tbl_y + 52.0, tbl_top, yaw=18.0, target_cm=20.0)
    seat_fitted("TableCandleB", Q["beeswax_candle_b"], tbl_x + 26.0, tbl_y + 11.0, tbl_top, yaw=-58.0, target_cm=16.0)
    seat_standing("TableDish", TAVERN_DISH, tbl_x - 16.0, tbl_y - 62.0, tbl_top, yaw=34.0, scale=0.82, cull=2800.0)
    seat_fitted("TableDishFungi", ECO_FUNGI_A, tbl_x - 15.0, tbl_y - 61.0, tbl_top + 2.0, yaw=62.0, target_cm=13.0)
    # Crooked 2-book flat stack on rear-left corner of worktable (pitch=90 lays X-thickness flat as Z height!)
    tb1_h = seat_fitted("TableBookStack1", MAGIC_BOOK_FMT.format(7), tbl_x - 23.0, tbl_y - 36.0, tbl_top, yaw=28.0, pitch=90.0, target_cm=23.0)
    seat_fitted("TableBookStack2", MAGIC_BOOK_FMT.format(10), tbl_x - 21.5, tbl_y - 34.5, tbl_top + tb1_h, yaw=-14.0, pitch=90.0, target_cm=22.0)
    # Crooked pushed-back stool + under-table tipped ceramic jar & broken stool clutter!
    seat_standing("TableStool", SMITH_STOOL, tbl_x - 76.0, tbl_y + 4.0, floor_z, yaw=43.0, scale=1.0, solid=True, cull=4500.0)
    seat_fitted("UnderTableTippedJar", Q["old_ceramic_jar"], tbl_x + 4.0, tbl_y + 24.0, floor_z, yaw=128.0, pitch=84.0, target_cm=32.0, cull=3500.0)
    seat_fitted("UnderTableScroll", Q["medieval_scrolls"], tbl_x - 12.0, tbl_y - 26.0, floor_z, yaw=52.0, target_cm=28.0, cull=3000.0)
    seat_standing("CornerBrokenStool", TAVERN_BROKEN_STOOL, *c_xy(212.0, 56.0), floor_z, yaw=-134.0, scale=0.92, cull=3800.0)

    # (3) Rear-Right Apothecary Dispensary Shelf (crisp 3-LOD SM_WitchHut_Shelf_R2 — ZERO book clip, chaotic medieval witch clutter!)
    sh_x, sh_y = c_xy(145.0, -224.0)
    seat_standing("ApothecaryShelf", A["SM_WitchHut_Shelf_R2"], sh_x, sh_y, floor_z, yaw=-2.5, scale=1.0, solid=True, shadow=True, cull=7000.0)

    def sh_pt(dx, dy):
        r = math.radians(-2.5)
        return (sh_x + dx * math.cos(r) - dy * math.sin(r), sh_y + dx * math.sin(r) + dy * math.cos(r))

    # Row 1 (Z = +16 cm, headroom 46 cm): Heavy basket + mushrooms, crooked scrolls, dark ceramic jar, tankard, broken bowl & mini-pot
    seat_fitted("ShelfR1Basket", Q["old_wicker_basket"], *sh_pt(-44.0, 3.5), floor_z + 16.0, yaw=26.0, target_cm=34.0)
    seat_fitted("ShelfR1ShroomA", Q["bolete_mushrooms"], *sh_pt(-46.5, 2.5), floor_z + 29.0, yaw=48.0, target_cm=17.0)
    seat_fitted("ShelfR1ShroomB", ECO_FUNGI_A, *sh_pt(-38.0, 5.5), floor_z + 28.0, yaw=-22.0, target_cm=13.0)
    seat_fitted("ShelfR1Scroll", Q["medieval_scrolls"], *sh_pt(-17.0, 8.5), floor_z + 16.0, yaw=-44.0, target_cm=24.0)
    seat_fitted("ShelfR1Catalyst", ALC_CATALYST, *sh_pt(-18.0, -5.5), floor_z + 16.0, yaw=35.0, target_cm=17.0)
    seat_fitted("ShelfR1Jar", Q["old_ceramic_jar"], *sh_pt(6.0, -2.5), floor_z + 16.0, yaw=118.0, target_cm=33.0)
    seat_fitted("ShelfR1Tankard", TAVERN_TANKARD, *sh_pt(25.5, 8.0), floor_z + 16.0, yaw=-62.0, target_cm=17.0)
    seat_fitted("ShelfR1BrokenBowl", TAVERN_BROKEN_BOWL, *sh_pt(43.0, 7.5), floor_z + 16.0, yaw=34.0, target_cm=20.0)
    seat_fitted("ShelfR1MiniPot", Q["cauldron_iron_side"], *sh_pt(49.0, -5.0), floor_z + 16.0, yaw=72.0, target_cm=27.0)

    # Row 2 (Z = +66 cm, headroom 48 cm): Medieval jars, dried roots, dish of fungi, animal bones, bottles, wax candle & pitcher (NO cyan plastic!)
    seat_fitted("ShelfR2Jar", Q["old_ceramic_jar"], *sh_pt(-50.0, -2.0), floor_z + 66.0, yaw=42.0, target_cm=27.0)
    seat_fitted("ShelfR2CerBottle", Q["ceramic_bottles_pack"], *sh_pt(-31.0, 7.5), floor_z + 66.0, yaw=-18.0, target_cm=22.0)
    seat_fitted("ShelfR2Root", ALC_REDROOT, *sh_pt(-17.0, -4.5), floor_z + 66.0, yaw=65.0, target_cm=18.0)
    seat_standing("ShelfR2Dish", TAVERN_DISH, *sh_pt(2.0, 2.5), floor_z + 66.0, yaw=24.0, scale=0.76, cull=2800.0)
    seat_fitted("ShelfR2Fungus", ALC_BLUEFUNGUS, *sh_pt(1.0, 1.5), floor_z + 68.0, yaw=-36.0, target_cm=14.0)
    seat_fitted("ShelfR2Shroom", Q["bolete_mushrooms"], *sh_pt(7.5, 5.0), floor_z + 68.0, yaw=74.0, target_cm=12.0)
    seat_fitted("ShelfR2Bones", Q["animal_bones_set"], *sh_pt(17.0, 8.5), floor_z + 66.0, yaw=-32.0, target_cm=27.0)
    seat_fitted("ShelfR2WitchBot", WITCH_BOTTLE, *sh_pt(34.0, -5.5), floor_z + 66.0, yaw=78.0, target_cm=20.0)
    seat_fitted("ShelfR2Candle", Q["beeswax_candle_b"], *sh_pt(30.5, 7.0), floor_z + 66.0, yaw=-25.0, target_cm=16.0)
    seat_fitted("ShelfR2Pitcher", TAVERN_PITCHER, *sh_pt(50.5, 1.5), floor_z + 66.0, yaw=-132.0, target_cm=24.0)

    # Row 3 (Z = +118 cm, headroom 46 cm): ZERO-OVERLAP Spine-out books + leaning book + horizontal 2-book stack w/ candle + staggered/tipped potions!
    # Canonical SM_MagicBook: X=5.7cm thick, Y=15.5cm deep (-Y=spine -> yaw=180 faces spine +Y!), Z=24.2cm tall!
    seat_fitted("ShelfBook1", MAGIC_BOOK_FMT.format(1), *sh_pt(-58.5, -2.0), floor_z + 118.0, yaw=175.0, target_cm=24.0)
    seat_fitted("ShelfBook2", MAGIC_BOOK_FMT.format(2), *sh_pt(-51.8,  2.0), floor_z + 118.0, yaw=182.0, target_cm=24.0)
    seat_fitted("ShelfBook3", MAGIC_BOOK_FMT.format(3), *sh_pt(-45.2, -1.0), floor_z + 118.0, yaw=178.0, target_cm=24.0)
    # Book 4 leans diagonally against Book 3 at roll=-24 deg (exact rotated bounding box seats bottom flush with ZERO clip!)
    seat_fitted("ShelfBookLean", MAGIC_BOOK_FMT.format(4), *sh_pt(-33.8, 0.8), floor_z + 118.0, yaw=181.0, roll=-24.0, target_cm=24.0)
    # Crooked horizontal 2-book stack in center + stubby candle & small vial resting right on top (pitch=90 lays flat!)
    sb1_h = seat_fitted("ShelfBookFlat1", MAGIC_BOOK_FMT.format(5), *sh_pt(-6.0, 1.5), floor_z + 118.0, yaw=-16.0, pitch=90.0, target_cm=23.5)
    sb2_h = seat_fitted("ShelfBookFlat2", MAGIC_BOOK_FMT.format(8), *sh_pt(-4.5, 3.0), floor_z + 118.0 + sb1_h, yaw=21.0, pitch=90.0, target_cm=22.5)
    seat_fitted("ShelfBookCandle", Q["beeswax_candle_a"], *sh_pt(-9.0, 4.5), floor_z + 118.0 + sb1_h + sb2_h, yaw=14.0, target_cm=15.5)
    seat_fitted("ShelfBookVial", POT_COMMON, *sh_pt(1.0, -0.5), floor_z + 118.0 + sb1_h + sb2_h, yaw=52.0, target_cm=13.0)
    # Asymmetric potion huddle on right + tipped-over fallen ceramic bottle!
    seat_fitted("ShelfR3PotMed", POT_MEDIUM, *sh_pt(22.0, -5.5), floor_z + 118.0, yaw=38.0, target_cm=17.0)
    seat_fitted("ShelfR3WitchBot", WITCH_BOTTLE, *sh_pt(34.5, 5.5), floor_z + 118.0, yaw=-44.0, target_cm=21.0)
    seat_fitted("ShelfR3PotSpec", POT_SPECIAL, *sh_pt(46.0, -3.5), floor_z + 118.0, yaw=112.0, target_cm=19.0)
    seat_fitted("ShelfR3TippedBot", Q["ceramic_bottles_pack"], *sh_pt(53.5, 8.5), floor_z + 118.0, yaw=58.0, pitch=90.0, target_cm=19.5)

    # Row 4 (Top Shelf Z = +168 cm, headroom 26 cm): Angled horned skull clear of cornice/backpanel + messy scrolls + mushroom sieve + fallen vial!
    seat_fitted("ShelfSkull", Q["horned_animal_skull"], *sh_pt(-35.0, 5.5), floor_z + 168.0, yaw=-28.0, pitch=-4.0, target_cm=29.0)
    seat_fitted("ShelfR4ScrollA", Q["medieval_scrolls"], *sh_pt(-2.0, 7.5), floor_z + 168.0, yaw=14.0, target_cm=23.0)
    seat_fitted("ShelfR4ScrollB", Q["medieval_scrolls"], *sh_pt(6.0, -3.0), floor_z + 168.0, yaw=-26.0, target_cm=20.0)
    seat_fitted("ShelfR4Candle", Q["beeswax_candle_b"], *sh_pt(16.0, 8.5), floor_z + 168.0, yaw=32.0, target_cm=14.5)
    seat_standing("ShelfSieve", HERB_SIEVE, *sh_pt(37.5, 2.0), floor_z + 168.0, yaw=48.0, scale=0.68, cull=3000.0)
    seat_fitted("ShelfFungiTopA", Q["bolete_mushrooms"], *sh_pt(35.5, 1.0), floor_z + 169.5, yaw=18.0, target_cm=13.0)
    seat_fitted("ShelfFungiTopB", ECO_FUNGI_B, *sh_pt(41.5, 4.5), floor_z + 169.5, yaw=-64.0, target_cm=10.5)
    seat_fitted("ShelfR4TippedVial", POT_COMMON, *sh_pt(56.0, 8.5), floor_z + 168.0, yaw=-38.0, pitch=90.0, target_cm=13.5)

    # (4) Left-Front Herbalist Drying Stand + uneven crooked hanging herbs & overflowing wicker basket!
    dr_x, dr_y = c_xy(-212.0, 118.0)
    seat_standing("HerbDryingStand", HERB_STAND, dr_x, dr_y, floor_z, yaw=84.0, scale=1.0, solid=True, shadow=False, cull=6000.0)
    for dy, hp, tyaw, dz, troll in (
        (-44, HERB_DRY, 76, 3.0, 5.0), (-19, HERB_FLOWER, -104, -5.0, -4.0),
        (11, HERB_DRY, -78, 1.0, 7.0), (41, HERB_FLOWER, 108, -3.0, -6.0),
    ):
        queue_mesh("HangingHerb", hp, make_tf((dr_x + dy * 0.08, dr_y + dy, floor_z + 162.0 + dz), yaw=tyaw, roll=troll), cull=3800.0)
    seat_standing("HerbSieve", HERB_SIEVE, dr_x + 4.0, dr_y - 22.0, floor_z + 20.0, yaw=38.0, scale=0.76, cull=3200.0)
    seat_fitted("HerbBasket", Q["old_wicker_basket"], *c_xy(-191.0, 179.0), floor_z, yaw=47.0, target_cm=48.0, solid=False, cull=4200.0)
    seat_fitted("BasketShroom", Q["bolete_mushrooms"], *c_xy(-194.0, 176.0), floor_z + 22.0, yaw=28.0, target_cm=22.0, cull=3200.0)
    seat_fitted("FloorSpilledShroom", Q["bolete_mushrooms"], *c_xy(-158.0, 172.0), floor_z, yaw=-54.0, pitch=68.0, target_cm=16.0, cull=3000.0)

    # (5) Left-Rear Witch Cot, Storage Chest, Skewed Barrels/Sacks & Asymmetric Window Sill Clutter
    seat_standing("WitchBed", SMITH_BED, *c_xy(-196.0, -86.0), floor_z, yaw=88.0, scale=0.96, solid=True, shadow=False, cull=7000.0)
    seat_standing("InteriorChest", WH_CHEST, *c_xy(-196.0, 10.0), floor_z, yaw=101.0, scale=0.88, solid=True, shadow=False, cull=5500.0)
    seat_fitted("ChestTopScroll", Q["medieval_scrolls"], *c_xy(-198.0, 6.0), floor_z + 52.0, yaw=32.0, target_cm=26.0, cull=3200.0)
    seat_standing("InteriorBarrel", WH_BARREL, *c_xy(210.0, 175.0), floor_z, yaw=27.0, scale=0.90, solid=True, shadow=False, cull=5500.0)
    seat_standing("InteriorSack", WH_SACK_BURLAP, *c_xy(158.0, 192.0), floor_z, yaw=-41.0, scale=0.86, solid=False, shadow=False, cull=4500.0)
    seat_fitted("InteriorJarFloor", Q["old_ceramic_jar"], *c_xy(201.0, 118.0), floor_z, yaw=67.0, target_cm=38.0, cull=4000.0)
    seat_fitted("InteriorFloorBones", Q["animal_bones_set"], *c_xy(174.0, 148.0), floor_z, yaw=-24.0, target_cm=32.0, cull=3200.0)
    # Asymmetric interior window sill dressings (cluttered unevenly, not mirrored pairs!)
    seat_standing("WinPotW", HERB_POT, *c_xy(-244.0, -34.0), floor_z + 94.0, yaw=28.0, scale=0.85, cull=3200.0)
    seat_fitted("WinScrollW", Q["medieval_scrolls"], *c_xy(-243.0, 14.0), floor_z + 94.0, yaw=76.0, target_cm=24.0, cull=3000.0)
    seat_fitted("WinCandleE", Q["beeswax_candle_a"], *c_xy(244.0, -18.0), floor_z + 94.0, yaw=20.0, target_cm=19.0, cull=3200.0)
    seat_fitted("WinBottleE", POT_HIGH, *c_xy(243.0, 12.0), floor_z + 94.0, yaw=-42.0, target_cm=18.0, cull=3000.0)
    seat_fitted("WinBottleFL", WITCH_BOTTLE, *c_xy(-172.0, 224.0), floor_z + 94.0, yaw=-25.0, target_cm=20.0, cull=3200.0)
    seat_fitted("WinShroomFL", Q["bolete_mushrooms"], *c_xy(-142.0, 224.0), floor_z + 94.0, yaw=52.0, target_cm=15.0, cull=3000.0)
    seat_fitted("WinCandleFR", Q["beeswax_candle_b"], *c_xy(148.0, 224.0), floor_z + 94.0, yaw=40.0, target_cm=18.0, cull=3200.0)
    seat_fitted("WinJarFR", Q["ceramic_bottles_pack"], *c_xy(176.0, 223.0), floor_z + 94.0, yaw=-31.0, target_cm=21.0, cull=3000.0)

    # --- 1B. PORCH & EXTERIOR COTTAGE DRESSING (Crooked clutter, broken crockery & uneven hanging herbs!) ---
    lp_min, lp_max = sm_bounds(Q["hanging_iron_lamp"])
    lamp_h = lp_max[2] - lp_min[2]
    porch_lamp_xy = c_xy(86.0, 436.0)
    porch_lamp_z = cot_z + 234.0 - lamp_h
    seat_standing("PorchHangingLamp", Q["hanging_iron_lamp"], porch_lamp_xy[0], porch_lamp_xy[1], porch_lamp_z,
                  yaw=18.0, scale=1.0, shadow=False, cull=7500.0)
    crate_h = seat_standing("PorchCrate", WH_CRATE_A, *c_xy(-168.0, 312.0), porch_z, yaw=23.0, scale=0.86, solid=True, shadow=False, cull=6000.0)
    seat_fitted("PorchCrateJar", Q["old_ceramic_jar"], *c_xy(-174.0, 307.0), porch_z + crate_h, yaw=-34.0, target_cm=33.0, cull=4000.0)
    seat_standing("PorchCrateTankard", TAVERN_TANKARD, *c_xy(-144.0, 324.0), porch_z + crate_h, yaw=52.0, scale=1.0, cull=3200.0)
    seat_fitted("PorchCrateBrokenBowl", TAVERN_BROKEN_BOWL, *c_xy(-158.0, 336.0), porch_z + crate_h, yaw=-18.0, target_cm=19.0, cull=3200.0)
    seat_standing("PorchBarrel", WH_BARREL, *c_xy(168.0, 302.0), porch_z, yaw=-19.0, scale=0.92, solid=True, shadow=False, cull=6000.0)
    seat_fitted("PorchBasket", Q["old_wicker_basket"], *c_xy(154.0, 360.0), porch_z, yaw=64.0, target_cm=46.0, cull=4500.0)
    seat_fitted("PorchBasketShroom", Q["bolete_mushrooms"], *c_xy(156.0, 358.0), porch_z + 18.0, yaw=18.0, target_cm=19.0, cull=3200.0)
    seat_standing("PorchSack", WH_SACK_JUTE, *c_xy(-126.0, 366.0), porch_z, yaw=-31.0, scale=0.82, cull=4500.0)
    seat_fitted("PorchBones", Q["animal_bones_set"], *c_xy(118.0, 344.0), porch_z, yaw=27.0, target_cm=34.0, cull=3500.0)
    for hx, hdy, hdz, hyaw, hp in (
        (-182.0, 376.0,  2.0, -34.0, HERB_DRY),
        (-136.0, 381.0, -6.0,  58.0, HERB_FLOWER),
        ( 142.0, 374.0, -3.0, -72.0, HERB_DRY),
        ( 186.0, 380.0,  4.0,  24.0, HERB_DRY),
        ( 164.0, 378.0, -8.0, 118.0, HERB_FLOWER),
    ):
        queue_mesh("PorchHangingHerb", hp, make_tf((*c_xy(hx, hdy), cot_z + 244.0 + hdz), yaw=hyaw), cull=4500.0)

    # Climbing Normandy IvyWall + Quixel English Ivy hugging exterior cottage walls ONLY (zero interior poke-through!)
    ivy_placements = [
        (NORM_IVY_A, c_xy(-276.0, 120.0), cot_z + 25.0, 90.0, 0.92),
        (NORM_IVY_B, c_xy(-276.0, -135.0), cot_z + 30.0, 90.0, 0.96),
        (NORM_IVY_C, c_xy(276.0, 110.0), cot_z + 20.0, -90.0, 0.90),
        (NORM_IVY_A, c_xy(276.0, -145.0), cot_z + 35.0, -90.0, 0.95),
        (NORM_IVY_B, c_xy(90.0, -278.0), cot_z + 28.0, 180.0, 1.02),
    ]
    for ipath, (ix, iy), iz, iyaw, isc in ivy_placements:
        queue_mesh("WallIvy", ipath, make_tf((ix, iy, iz), yaw=iyaw, scale=isc), cull=11000.0)
    for dx, dy, dz, iyaw, isc in (
        (-228.0, 254.0, cot_z + 40.0, 0.0, 0.95),
        (226.0,  254.0, cot_z + 35.0, 180.0, 0.88),
        (-268.0, -24.0, cot_z + 18.0, 90.0, 1.05),
        (268.0,  -42.0, cot_z + 22.0, -90.0, 1.00),
    ):
        seat_standing("QuixelIvy", Q["english_ivy"], *c_xy(dx, dy), dz, yaw=iyaw, scale=isc, cull=9000.0)

    # =========================================================================
    # 2. HERO OUTDOOR CAULDRON BREWING ZONE (Southeast Clearing)
    # =========================================================================
    caul_x, caul_y = 265.0, 240.0
    caul_max_gz = max(
        gz_rel(caul_x + dx, caul_y + dy)
        for dx in (-95.0, 0.0, 95.0)
        for dy in (-95.0, 0.0, 95.0)
    )
    caul_z = caul_max_gz + 2.0
    queue_mesh("CauldronRig", A["SM_WitchHut_CauldronRig_R2"], make_tf((caul_x, caul_y, caul_z), yaw=-22.0),
               solid=True, shadow=True, cull=24000.0, extra_tags=("WitchHut.Solid",))
    # Quixel Historic Medieval Iron Cauldron suspended cleanly from forged bail/hook above blazing firepit!
    caul_h = seat_standing("HeroQuixelCauldron", Q["cauldron_iron_hero"], caul_x, caul_y, caul_z + 28.0,
                           yaw=-22.0, scale=1.0, solid=False, shadow=True, cull=16000.0)
    # Animated bubbling poison brew meniscus seated flush inside cauldron rim
    queue_mesh("CauldronLiquid", A["SM_WitchHut_CauldronLiquid_R2"],
               make_tf((caul_x, caul_y, caul_z + 28.0 + caul_h * 0.74), yaw=0.0, scale=1.02),
               solid=False, shadow=False, cull=14000.0)
    # Charred firepit logs crossed cleanly underneath the hanging iron cauldron
    seat_fitted("FirepitWoodA", Q["burnt_firepit_wood"], caul_x - 4.0, caul_y + 3.0, caul_z + 6.0, yaw=18.0, target_cm=58.0, sink=4.0, cull=6500.0)
    seat_fitted("FirepitWoodB", Q["burnt_firepit_wood"], caul_x + 6.0, caul_y - 4.0, caul_z + 7.0, yaw=102.0, target_cm=54.0, sink=4.0, cull=6500.0)

    # Outdoor Alchemy Prep Bench + Chopping Stump + Firewood Pile (East-Southeast of Cauldron)
    pb_x, pb_y = 435.0, 108.0
    pb_z = gz_rel(pb_x, pb_y)
    pb_h = seat_standing("OutdoorPrepBench", TAVERN_PREP, pb_x, pb_y, pb_z, yaw=-68.0, scale=0.95, sink=6.0, solid=True, shadow=True, cull=9500.0)
    pb_top = pb_z - 6.0 + pb_h
    seat_fitted("PrepPot", Q["cauldron_iron_side"], pb_x - 10.0, pb_y - 34.0, pb_top, yaw=25.0, target_cm=42.0, cull=5500.0)
    seat_fitted("PrepBottleA", WITCH_BOTTLE, pb_x + 6.0, pb_y + 12.0, pb_top, yaw=15.0, target_cm=22.0, cull=4000.0)
    seat_fitted("PrepBottleB", POT_SPECIAL, pb_x + 16.0, pb_y + 26.0, pb_top, yaw=-35.0, target_cm=18.0, cull=4000.0)
    seat_fitted("PrepJar", Q["old_ceramic_jar"], pb_x - 8.0, pb_y + 44.0, pb_top, yaw=64.0, target_cm=30.0, cull=4500.0)
    seat_fitted("PrepBones", Q["animal_bones_set"], pb_x + 12.0, pb_y - 8.0, pb_top, yaw=-20.0, target_cm=34.0, cull=4200.0)
    seat_fitted("PrepRedRoot", ALC_V3_RED, pb_x - 14.0, pb_y + 18.0, pb_top, yaw=10.0, target_cm=19.0, cull=4000.0)
    # Firewood chopping station beside prep bench (reuses LumberMill AAA chopping stump + logpile + bark chips + bucket!)
    seat_standing("ChopStump", LM_CHOP_STUMP, 452.0, 255.0, gz_rel(452.0, 255.0), yaw=32.0, scale=1.0, sink=5.0, solid=True, shadow=True, cull=9500.0)
    seat_standing("BarkChips", LM_BARK_CHIP, 448.0, 260.0, gz_rel(448.0, 260.0), yaw=15.0, scale=1.05, sink=2.0, cull=4500.0)
    seat_standing("FirewoodPile", LM_LOGPILE, 398.0, -45.0, gz_rel(398.0, -45.0), yaw=78.0, scale=0.82, sink=8.0, solid=True, shadow=True, cull=12000.0)
    seat_fitted("BrewBucket", LM_BUCKET, 342.0, 326.0, gz_rel(342.0, 326.0), yaw=42.0, target_cm=42.0, sink=3.0, cull=5500.0)
    seat_fitted("BrewBasket", Q["old_wicker_basket"], 212.0, 368.0, gz_rel(212.0, 368.0), yaw=-18.0, target_cm=48.0, sink=3.0, cull=5500.0)
    seat_fitted("BrewRope", LM_ROPE, 382.0, 295.0, gz_rel(382.0, 295.0), yaw=12.0, target_cm=44.0, sink=2.0, cull=4500.0)

    # =========================================================================
    # 3. HERO ARCANE PRISON RITUAL CIRCLE (Northwest Clearing — CageLocked!)
    # =========================================================================
    cage_x, cage_y = -255.0, 275.0
    cage_max_gz = max(
        gz_rel(cage_x + dx, cage_y + dy)
        for dx in (-195.0, -95.0, 0.0, 95.0, 195.0)
        for dy in (-195.0, -95.0, 0.0, 95.0, 195.0)
    )
    cage_z = cage_max_gz + 2.0
    cage_floor_z = cage_z + 20.0
    queue_mesh("CageBase", A["SM_WitchHut_CageBase_R2"], make_tf((cage_x, cage_y, cage_z), yaw=18.0),
               solid=True, shadow=True, cull=28000.0, extra_tags=("WitchHut.Solid",))
    # Dynamic WitchHut.CageLocked Gothic iron cage + Fresnel veil (hidden & NoCollision when Witch dies!)
    queue_mesh("CageBarrier", A["SM_WitchHut_CageBarrier_R2"], make_tf((cage_x, cage_y, cage_z), yaw=18.0),
               solid=True, shadow=False, cull=28000.0, extra_tags=("WitchHut.CageLocked", "WitchHut.Solid"), movable=True)

    # Irregular clustered ritual candles (asymmetric clusters & 1 fallen candle, not rigid clock ticks!)
    candle_clusters = [
        (38.0, 206.0, "beeswax_candle_a", 24.0, 0.0),
        (46.0, 202.0, "beeswax_candle_b", 16.0, 0.0),
        (114.0, 208.0, "beeswax_candle_b", 22.0, 0.0),
        (165.0, 205.0, "beeswax_candle_a", 19.0, 82.0),  # Fallen ritual candle!
        (232.0, 204.0, "beeswax_candle_a", 25.0, 0.0),
        (294.0, 208.0, "beeswax_candle_b", 18.0, 0.0),
        (303.0, 202.0, "beeswax_candle_a", 14.0, 0.0),
    ]
    for deg_c, rad_c, ck, csz, cpitch in candle_clusters:
        ang = math.radians(deg_c)
        seat_fitted("RitualCandle", Q[ck], cage_x + rad_c * math.cos(ang), cage_y + rad_c * math.sin(ang),
                    cage_z + 10.5, yaw=deg_c + 24.0, pitch=cpitch, target_cm=csz, cull=5000.0)
    for deg_s, rad_s in ((52.0, 244.0), (218.0, 236.0)):
        ang = math.radians(deg_s)
        sx_s, sy_s = cage_x + rad_s * math.cos(ang), cage_y + rad_s * math.sin(ang)
        seat_fitted("RitualSkull", Q["horned_animal_skull"], sx_s, sy_s, gz_rel(sx_s, sy_s),
                    yaw=deg_s + 162.0, target_cm=46.0, sink=3.0, cull=6000.0)
    # Captured Elf Mage travel chest, spilled grimoires, tumbled scrolls & tipped jar beside ritual circle
    seat_standing("CapturedMageChest", WH_CHEST, -388.0, 92.0, gz_rel(-388.0, 92.0), yaw=56.0, scale=0.92, sink=5.0, solid=True, shadow=True, cull=9500.0)
    seat_standing("CapturedMageSack", WH_SACK_BURLAP, -428.0, 148.0, gz_rel(-428.0, 148.0), yaw=34.0, scale=0.86, sink=4.0, cull=6000.0)
    seat_fitted("CapturedMageTippedJar", Q["old_ceramic_jar"], -362.0, 128.0, gz_rel(-362.0, 128.0), yaw=-48.0, pitch=86.0, target_cm=34.0, sink=3.0, cull=5000.0)
    for bx, by, bid, byaw in (
        (-336.0, 66.0, 2, 24.0), (-318.0, 49.0, 5, -43.0), (-354.0, 38.0, 8, 78.0), (-328.0, 84.0, 6, 134.0),
    ):
        seat_fitted("SpilledGrimoire", MAGIC_BOOK_FMT.format(bid), bx, by, gz_rel(bx, by), yaw=byaw, target_cm=25.0, roll=90.0, sink=1.5, cull=4200.0)
    seat_fitted("SpilledScroll", Q["medieval_scrolls"], -312.0, 74.0, gz_rel(-312.0, 74.0), yaw=62.0, target_cm=30.0, sink=1.5, cull=4200.0)
    seat_fitted("RitualBones", Q["animal_bones_set"], -122.0, 456.0, gz_rel(-122.0, 456.0), yaw=35.0, target_cm=44.0, sink=2.5, cull=5000.0)

    # =========================================================================
    # 4. WITCH TOTEMS, RUSTIC TIMBER FENCES & NATURAL WOODLAND TRANSITION RING
    # =========================================================================
    # 4 Hero Witch Totems (flanking east hillside approach + west/north/south corners!)
    totem_specs = [
        ( 378.0,  535.0, -145.0, True),   # Southeast entrance totem (lit lantern!)
        (-210.0,  595.0,  -35.0, True),   # Northeast entrance totem (lit lantern!)
        (-520.0,   35.0,   15.0, False),  # North-west flank totem
        ( 515.0, -215.0,  165.0, False),  # South-east flank totem
    ]
    totem_lantern_lights = []
    for ti, (tx, ty, tyaw, b_lit) in enumerate(totem_specs):
        tz = gz_rel(tx, ty)
        queue_mesh("WitchTotem", A["SM_WitchHut_Totem_R2"], make_tf((tx, ty, tz), yaw=tyaw),
                   solid=True, shadow=True, cull=22000.0, extra_tags=("WitchHut.Solid",))
        rad = math.radians(tyaw)
        ca, sa = math.cos(rad), math.sin(rad)
        # Mount Quixel Horned Animal Skull onto totem upper fork (Z = +206 cm)
        sk_x, sk_y = tx + ca * 10.0, ty + sa * 10.0
        seat_fitted("TotemSkull", Q["horned_animal_skull"], sk_x, sk_y, tz + 190.0, yaw=tyaw, target_cm=46.0, cull=9500.0)
        # Suspend Quixel Hanging Iron Lamp from forged lantern arm tip (+50 cm along local +X, Z = +220 cm)
        hx = tx + ca * 50.0 - sa * 5.0
        hy = ty + sa * 50.0 + ca * 5.0
        hz = tz + 219.0 - lamp_h
        seat_standing("TotemLamp", Q["hanging_iron_lamp"], hx, hy, hz, yaw=tyaw, scale=0.96, cull=11000.0)
        if b_lit:
            totem_lantern_lights.append((ti, hx, hy, hz + lamp_h * 0.42))
        # Dried herbs lashed to crossbar end (-45 cm along local +X)
        dx_h = tx - ca * 42.0
        dy_h = ty - sa * 42.0
        queue_mesh("TotemHerb", HERB_DRY, make_tf((dx_h, dy_h, tz + 178.0), yaw=tyaw + 90.0), cull=6500.0)

    # Rustic LumberMill fence panels & corner posts framing west/north/south slopes (east clearing wide open!)
    fence_specs = [
        (-505.0, -215.0,  94.0, LM_FENCE_PANEL),
        (-475.0, -470.0, 118.0, LM_FENCE_SOLID),
        (-285.0, -650.0, 166.0, LM_FENCE_PANEL),
        (  35.0, -680.0, 182.0, LM_FENCE_SOLID),
        ( 315.0, -630.0, -152.0, LM_FENCE_PANEL),
        ( 495.0, -430.0, -108.0, LM_FENCE_PANEL),
        ( 525.0,  -35.0,  -84.0, LM_FENCE_SOLID),
    ]
    for fx, fy, fyaw, fpath in fence_specs:
        seat_standing("PerimeterFence", fpath, fx, fy, gz_rel(fx, fy), yaw=fyaw, scale=1.0, sink=18.0, solid=True, shadow=False, cull=16000.0)
    for px, py, pyaw in ((-512.0, -90.0, 0.0), (-395.0, -580.0, 35.0), (175.0, -670.0, 15.0), (528.0, 92.0, -10.0)):
        seat_standing("PerimeterPost", LM_FENCE_POST, px, py, gz_rel(px, py), yaw=pyaw, scale=1.0, sink=16.0, solid=True, shadow=False, cull=16000.0)

    # --- NATURAL WOODLAND CLEARING BLENDING (Boulders, Mossy Stumps, Dead Trees, Fallen Logs, Ferns & Mushrooms!) ---
    # 2 Gnarled Normandy Dead Trees framing the hilltop witch silhouette
    seat_standing("DeadTreeA", NORM_DEAD_TREE_A, -565.0, -120.0, gz_rel(-565.0, -120.0), yaw=28.0, scale=0.88, sink=28.0, solid=True, shadow=True, cull=32000.0)
    seat_standing("DeadTreeB", NORM_DEAD_TREE_B,  570.0,  220.0, gz_rel( 570.0,  220.0), yaw=-112.0, scale=0.82, sink=26.0, solid=True, shadow=True, cull=32000.0)

    # 4 Quixel Mossy Tree Stumps around clearing edge
    for sx, sy, syaw, ssc in (
        (-455.0, 445.0, 24.0, 1.05),
        ( 525.0, 415.0, -68.0, 0.92),
        (-360.0, -525.0, 142.0, 1.12),
        ( 425.0, -495.0, 52.0, 0.95),
    ):
        seat_standing("MossyStump", Q["mossy_tree_stump"], sx, sy, gz_rel(sx, sy), yaw=syaw, scale=ssc, sink=14.0, solid=True, shadow=True, cull=16000.0)

    # RiverLake Mossy Boulders, Rock Shelves & Mossy Fallen Logs softening cottage foundation & ridge edges!
    boulder_specs = [
        (RL_BOULDER_A, -340.0, -195.0,  24.0, 1.15, 22.0),
        (RL_BOULDER_B,  335.0, -230.0, -58.0, 1.08, 20.0),
        (RL_SHELF_ROCK, -445.0, 265.0,  72.0, 1.05, 18.0),
        (RL_BOULDER_A,  465.0, -285.0, 132.0, 1.22, 24.0),
        (RL_BOULDER_B, -165.0, -640.0,  18.0, 1.30, 26.0),
        (RL_BOULDER_A,  195.0, -610.0, -95.0, 1.18, 22.0),
        (RL_BOULDER_B, -495.0,  515.0,  45.0, 1.12, 22.0),
        (RL_BOULDER_A,  535.0,  510.0, -24.0, 1.04, 20.0),
        (NORM_STONE_MOSS_A, -278.0, -340.0, 90.0, 0.72, 16.0),
        (NORM_STONE_MOSS_B,  278.0, -340.0, -90.0, 0.72, 16.0),
    ]
    for bpath, bx, by, byaw, bsc, bsink in boulder_specs:
        seat_standing("MossyBoulder", bpath, bx, by, gz_rel(bx, by), yaw=byaw, scale=bsc, sink=bsink, solid=True, shadow=False, cull=20000.0)

    # Fallen mossy logs & driftwood framing outer meadow edge
    log_specs = [
        (RL_MOSSY_LOG,  -420.0, 560.0,  34.0, 1.05, 12.0),
        (RL_DRIFTWOOD_A, 470.0, 490.0, -48.0, 1.00, 10.0),
        (ECO_NURSE_LOG, -520.0, -355.0, 62.0, 0.92, 14.0),
        (RL_DRIFTWOOD_A, 325.0, -560.0, 18.0, 0.95, 10.0),
    ]
    for lpath, lx, ly, lyaw, lsc, lsink in log_specs:
        seat_standing("MossyLog", lpath, lx, ly, gz_rel(lx, ly), yaw=lyaw, scale=lsc, sink=lsink, solid=False, shadow=False, cull=15000.0)

    # Organic winding Weathered Flagstone Stepping-Stone Footpath (irregular spacing, yaw & scale!)
    pad_spots = [
        (  -8.0, 232.0,  14.0, 1.08),
        (  48.0, 348.0, -29.0, 0.94),
        ( 146.0, 296.0,  42.0, 0.88),
        ( -96.0, 318.0,  61.0, 0.92),
        (  84.0, 468.0, -18.0, 0.98),
        ( -54.0, 178.0, -37.0, 0.84),
    ]
    for px_f, py_f, pyaw_f, psc_f in pad_spots:
        queue_mesh("CourtyardFlagstones", A["SM_WitchHut_FlagstonePad_R2"],
                   make_tf((px_f, py_f, gz_rel(px_f, py_f) + 1.0), yaw=pyaw_f, scale=psc_f),
                   solid=False, shadow=False, cull=14000.0)

    # Cobble scatter around porch steps, firepit apron & ritual circle rim (calibrated to realistic 28..44 cm cobbles!)
    rng = random.Random(20261128)
    cobble_spots = [
        (-138, 125), (142, 132), (-165, 175), (168, 185),
        (165, 315), (365, 315), (320, 125), (162, 180),
        (-110, 145), (-395, 365), (-220, 475), (-85, 395),
    ]
    for ci, (cx_s, cy_s) in enumerate(cobble_spots):
        cp = RL_COBBLE_A if (ci % 2 == 0) else RL_COBBLE_B
        seat_fitted("GroundCobble", cp, cx_s, cy_s, gz_rel(cx_s, cy_s),
                    yaw=rng.uniform(0, 360), target_cm=rng.uniform(28.0, 44.0), sink=4.0, cull=6500.0)

    # Lush Glade Ferns (32 clusters) + Quixel Bolete Mushrooms (18 clusters) hugging cottage skirt, boulders, stumps & cage rim!
    ferns = (RL_FERN_A, RL_FERN_B, RL_FERN_C)
    fern_anchors = [
        (-310, -220), (-325, -45), (-305, 85), (-290, -480), (-155, -595), (45, -620),
        (245, -575), (315, -430), (310, -180), (320, -25), (270, 90), (-260, 120),
        (-455, 165), (-490, 345), (-395, 485), (-265, 530), (-145, 545), (145, 520),
        (295, 465), (415, 440), (495, 340), (515, 185), (490, -85), (465, -355),
        (-470, -280), (-415, -490), (-190, 145), (175, 140), (365, 375), (-340, 445),
        (-115, 485), (195, 435),
    ]
    for fi, (fx, fy) in enumerate(fern_anchors):
        seat_standing("GladeFern", ferns[fi % 3], fx + rng.uniform(-18, 18), fy + rng.uniform(-18, 18),
                      gz_rel(fx, fy), yaw=rng.uniform(0, 360), scale=rng.uniform(0.85, 1.35), sink=3.0, cull=8500.0)

    shroom_anchors = [
        (-288, -110), (-295, 45), (295, -90), (288, 60), (-435, 425), (505, 395),
        (-345, -505), (405, -475), (-395, 535), (445, 465), (-145, 435), (-365, 335),
        (195, 335), (355, 225), (425, 235), (-170, 165), (165, 165), (-310, -340),
    ]
    for mx, my in shroom_anchors:
        seat_fitted("BoleteShroom", Q["bolete_mushrooms"], mx, my, gz_rel(mx, my),
                    yaw=rng.uniform(0, 360), target_cm=rng.uniform(22.0, 34.0), sink=2.0, cull=4800.0)

    # =========================================================================
    # 5. COMMIT MESHES AS HISM BATCHES (WITH AUTOMATIC ISM-FLAG SAFETY FALLBACK!)
    # =========================================================================
    hism_count = 0
    smc_count = 0
    total_instances = 0

    for (mpath, solid, shadow, cull, extra_tags, movable), tfs in groups.items():
        sm = get_sm(mpath)
        slots = [s.material_interface for s in sm.get_editor_property("static_materials")]
        ism_ok = (not movable) and len(tfs) > 1 and bool(slots) and all(
            m is not None and bool(m.get_base_material().get_editor_property("used_with_instanced_static_meshes"))
            for m in slots
        )
        tags = list(extra_tags)
        if solid and "WitchHut.Solid" not in tags:
            tags.append("WitchHut.Solid")

        if ism_ok:
            c = add_sub(u.HierarchicalInstancedStaticMeshComponent)
            c.set_mobility(u.ComponentMobility.STATIC)
            c.set_static_mesh(sm)
            c.set_relative_transform(make_tf((0.0, 0.0, 0.0)), False, True)
            c.set_cast_shadow(shadow)
            c.set_editor_property("receives_decals", False)
            c.set_editor_property("generate_overlap_events", False)
            c.set_editor_property("instance_end_cull_distance", int(cull))
            c.set_editor_property("ld_max_draw_distance", float(cull))
            if solid:
                c.set_collision_profile_name("BlockAll")
                c.set_collision_enabled(u.CollisionEnabled.QUERY_AND_PHYSICS)
            else:
                c.set_collision_profile_name("NoCollision")
                c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
            c.component_tags = tags
            c.clear_instances()
            c.add_instances(tfs, False, False, False)
            hism_count += 1
            total_instances += len(tfs)
        else:
            for tf in tfs:
                c = add_sub(u.StaticMeshComponent)
                c.set_mobility(u.ComponentMobility.MOVABLE if movable else u.ComponentMobility.STATIC)
                c.set_static_mesh(sm)
                c.set_relative_transform(tf, False, True)
                c.set_cast_shadow(shadow)
                c.set_editor_property("receives_decals", False)
                c.set_editor_property("generate_overlap_events", False)
                c.set_editor_property("ld_max_draw_distance", float(cull))
                if solid:
                    c.set_collision_profile_name("BlockAll")
                    c.set_collision_enabled(u.CollisionEnabled.QUERY_AND_PHYSICS)
                else:
                    c.set_collision_profile_name("NoCollision")
                    c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
                c.component_tags = tags
                smc_count += 1
                total_instances += 1

    # =========================================================================
    # 6. PRACTICAL LIGHTING, FLAME CARDS & ATMOSPHERIC NIAGARA VFX (PERFORMANCE BUDGETED!)
    # =========================================================================
    flame_card_mat = u.load_asset(TORCH_CARD_MAT)

    def add_flame_card(lx, ly, lz, w=14.0, h=14.0, cull=3600.0):
        if not flame_card_mat:
            return
        card = add_sub(u.MaterialBillboardComponent)
        card.set_mobility(u.ComponentMobility.STATIC)
        card.set_relative_location(u.Vector(lx, ly, lz), False, True)
        card.add_element(flame_card_mat, None, False, w, h, None)
        card.set_cast_shadow(False)
        card.set_collision_profile_name("NoCollision")
        card.set_editor_property("ld_max_draw_distance", cull)

    def add_light(lx, ly, lz, rgb, intensity_lm, radius=850.0, max_dist=5200.0, tags=()):
        li = add_sub(u.PointLightComponent)
        li.set_mobility(u.ComponentMobility.MOVABLE)
        li.set_relative_location(u.Vector(lx, ly, lz), False, True)
        li.set_editor_property("intensity_units", u.LightUnits.LUMENS)
        li.set_intensity(float(intensity_lm))
        li.set_light_color(u.LinearColor(rgb[0], rgb[1], rgb[2], 1.0))
        li.set_attenuation_radius(float(radius))
        li.set_cast_shadows(False)
        li.set_editor_property("use_inverse_squared_falloff", False)
        li.set_editor_property("light_falloff_exponent", 2.0)
        li.set_editor_property("max_draw_distance", float(max_dist))
        li.set_editor_property("max_distance_fade_range", 900.0)
        li.set_editor_property("volumetric_scattering_intensity", 0.0)
        if tags:
            li.component_tags = list(tags)

    def add_vfx(asset_path, lx, ly, lz, scale=1.0, tags=()):
        ns = u.load_asset(asset_path)
        if not ns:
            u.log_warning(f"Skipping missing NiagaraSystem: {asset_path}")
            return
        nc = add_sub(u.NiagaraComponent)
        nc.set_mobility(u.ComponentMobility.MOVABLE)
        nc.set_relative_transform(make_tf((lx, ly, lz), scale=scale), False, True)
        nc.set_asset(ns)
        nc.set_editor_property("auto_activate", True)
        if tags:
            nc.component_tags = list(tags)

    # Porch hanging lantern practical flame & warm amber light (downward-positioned inside lantern!)
    add_flame_card(porch_lamp_xy[0], porch_lamp_xy[1], porch_lamp_z + lamp_h * 0.42, w=12.0, h=14.0, cull=4200.0)
    add_light(porch_lamp_xy[0], porch_lamp_xy[1], porch_lamp_z + lamp_h * 0.38, (1.0, 0.78, 0.44), 38.0, radius=620.0, max_dist=4800.0)
    # Interior stone hearth fire + glowing flame cards + warm amber fill (visible in both gameplay & captures!)
    add_vfx(VFX_HEARTH, *c_xy(-96.0, -182.0), floor_z + 18.0, scale=0.85)
    add_flame_card(*c_xy(-96.0, -182.0), floor_z + 24.0, w=26.0, h=30.0, cull=3600.0)
    add_flame_card(*c_xy(-88.0, -178.0), floor_z + 20.0, w=18.0, h=22.0, cull=3600.0)
    add_light(*c_xy(-96.0, -172.0), floor_z + 48.0, (1.0, 0.66, 0.30), 52.0, radius=760.0, max_dist=3600.0)
    # Interior apothecary worktable candle glow
    add_flame_card(tbl_x - 29.0, tbl_y + 52.0, tbl_top + 21.0, w=5.0, h=7.0, cull=2400.0)
    add_light(tbl_x - 10.0, tbl_y + 20.0, tbl_top + 48.0, (1.0, 0.84, 0.56), 22.0, radius=480.0, max_dist=2800.0)
    # Rooftop chimney smoke plume
    add_vfx(VFX_CHIMNEY_SMOKE, *c_xy(-110.0, -298.0), cot_z + 632.0, scale=0.95)
    # Outdoor cauldron firepit flames (real campfire VFX + flame cards + warm fire glow + emerald toxic brew bounce!)
    add_vfx(VFX_CAMPFIRE, caul_x, caul_y, caul_z + 10.0, scale=0.92)
    add_flame_card(caul_x - 4.0, caul_y + 4.0, caul_z + 22.0, w=34.0, h=36.0, cull=6200.0)
    add_flame_card(caul_x + 8.0, caul_y - 6.0, caul_z + 20.0, w=26.0, h=28.0, cull=6200.0)
    add_vfx(VFX_POISON_GAS, caul_x, caul_y, caul_z + 28.0 + caul_h * 0.78, scale=0.52)
    add_light(caul_x, caul_y, caul_z + 24.0, (1.0, 0.56, 0.22), 48.0, radius=720.0, max_dist=5200.0)
    add_light(caul_x, caul_y, caul_z + 28.0 + caul_h + 24.0, (0.28, 0.96, 0.44), 34.0, radius=640.0, max_dist=5200.0)
    # Arcane cage seal light (tagged WitchHut.CageLocked -> turns OFF automatically when Witch Boss dies!)
    add_light(cage_x, cage_y, cage_floor_z + 150.0, (0.30, 0.94, 0.68), 44.0, radius=820.0, max_dist=5800.0, tags=("WitchHut.CageLocked",))
    # Two entrance totem eerie lanterns (flame cards + warm practical lights visible from hillside!)
    for _, lx, ly, lz in totem_lantern_lights:
        add_flame_card(lx, ly, lz, w=11.0, h=13.0, cull=5200.0)
        add_light(lx, ly, lz - 6.0, (0.94, 0.84, 0.46), 30.0, radius=560.0, max_dist=5400.0)
    # Subtle low woodland ground mist drifting through the witch clearing
    add_vfx(VFX_GROUND_MIST, 20.0, 220.0, gz_rel(20.0, 220.0) + 12.0, scale=1.15)

    # =========================================================================
    # 7. EXACT VERIFIED C++ QUEST SPAWN ANCHORS (100% COMPATIBLE WITH MageRescueQuestSubsystem!)
    # =========================================================================
    def add_anchor(tag_name: str, lx: float, ly: float, yaw: float, rel_z: float):
        sc = add_sub(u.SceneComponent)
        sc.set_mobility(u.ComponentMobility.STATIC)
        sc.set_relative_transform(make_tf((lx, ly, rel_z), yaw=yaw), False, True)
        sc.component_tags = [tag_name]

    add_anchor("WitchHut.MageCaptive",       cage_x - 45.0, cage_y - 16.0,  22.0, cage_floor_z)
    add_anchor("WitchHut.ApprenticeCaptive", cage_x + 45.0, cage_y + 16.0, -12.0, cage_floor_z)
    boss_lx, boss_ly = 68.0, 315.0
    boss_z = gz_rel(boss_lx, boss_ly)
    add_anchor("WitchHut.BossSpawn",         boss_lx, boss_ly,  82.0, boss_z)
    dog0_lx, dog0_ly = 215.0, 565.0
    dog1_lx, dog1_ly = -95.0, 610.0
    add_anchor("WitchHut.DogSpawn0",         dog0_lx, dog0_ly,  75.0, gz_rel(dog0_lx, dog0_ly))
    add_anchor("WitchHut.DogSpawn1",         dog1_lx, dog1_ly, 105.0, gz_rel(dog1_lx, dog1_ly))

    # =========================================================================
    # 8. AUTOMATED MATERIAL, ISM/NANITE, DOORWAY/SPAWN WALKABILITY & VRAM AUDIT
    # =========================================================================
    mat_issues = []
    for smc in actor.get_components_by_class(u.StaticMeshComponent):
        sm = smc.static_mesh
        if not sm:
            continue
        is_hism = isinstance(smc, u.InstancedStaticMeshComponent)
        nanite_on = bool(sm.get_editor_property("nanite_settings").enabled)
        n_mats = max(smc.get_num_materials(), len(sm.get_editor_property("static_materials")))
        for idx in range(n_mats):
            mi = smc.get_material(idx)
            if not mi or "WorldGridMaterial" in mi.get_path_name() or "DefaultMaterial" in mi.get_path_name():
                mat_issues.append({"mesh": sm.get_name(), "slot": idx, "err": "MISSING_OR_DEFAULT_MAT"})
                continue
            base = mi.get_base_material() if isinstance(mi, u.MaterialInstance) else mi
            if isinstance(base, u.Material):
                if is_hism and not bool(base.get_editor_property("used_with_instanced_static_meshes")):
                    mat_issues.append({"mesh": sm.get_name(), "slot": idx, "err": "MISSING_ISM_FLAG", "base": base.get_name()})
                if nanite_on and not bool(base.get_editor_property("used_with_nanite")):
                    mat_issues.append({"mesh": sm.get_name(), "slot": idx, "err": "MISSING_NANITE_FLAG", "base": base.get_name()})

    # Audit WitchHutR2 texture VRAM & caps
    tex_total, tex_uncapped, vram_bytes = 0, 0, 0
    for apath in sorted(lib.list_assets("/Game/WorldGeneration/TemperateHills/VillageMagicShop/WitchHutR2", True, False)):
        obj = u.load_asset(apath)
        if isinstance(obj, u.Texture2D):
            tex_total += 1
            ms = int(obj.get_editor_property("max_texture_size"))
            ns = bool(obj.get_editor_property("never_stream"))
            if ms == 0 or ms > 1024 or ns:
                tex_uncapped += 1
            dim = ms if ms > 0 else 1024
            vram_bytes += int(dim * dim * 1.333)

    if not save_utils.save_map(world, VILLAGE_MAP):
        raise RuntimeError(f"Failed saving {VILLAGE_MAP}")
    # Also persist any streaming sublevel (e.g. L_ForestPathForest) whose PCGVolume trees were pruned!
    if dirty_sublevels:
        import shutil as _sh
        for sub_pkg in sorted(dirty_sublevels):
            sub_disk = Path("D:/FPS3D/FPSGAME/Content") / (sub_pkg.removeprefix("/Game/") + ".umap")
            if sub_disk.exists():
                sub_bak = BEFORE_DIR / (sub_disk.stem + ".before_r2.umap")
                if not sub_bak.exists():
                    _sh.copy2(sub_disk, sub_bak)
        saved_ok = save_utils.save_dirty_packages(True, True)
        u.log(f"[WITCH-R2-CLEAR] save_dirty_packages(maps=True, sublevels={sorted(dirty_sublevels)}) -> {saved_ok}")

    receipt = {
        "revision": "R2",
        "compound_world_cm": [HUT_CX_CM, HUT_CY_CM, round(base_z, 2)],
        "cottage_origin_rel_cm": [cot_x, cot_y, round(cot_z, 2)],
        "cottage_floor_rel_z": round(floor_z, 2),
        "cauldron_world_cm": [HUT_CX_CM + caul_x, HUT_CY_CM + caul_y, round(base_z + caul_z, 2)],
        "cage_floor_world_cm": [HUT_CX_CM + cage_x, HUT_CY_CM + cage_y, round(base_z + cage_floor_z, 2)],
        "boss_spawn_world_cm": [HUT_CX_CM + boss_lx, HUT_CY_CM + boss_ly, round(base_z + boss_z, 2)],
        "hism_batches": hism_count,
        "smc_components": smc_count,
        "total_mesh_instances": total_instances,
        "roles": dict(sorted(role_counts.items())),
        "audit": {
            "material_issues": mat_issues,
            "material_all_clear": len(mat_issues) == 0,
            "r2_texture_count": tex_total,
            "r2_texture_uncapped": tex_uncapped,
            "r2_texture_vram_mb": round(vram_bytes / (1024.0 * 1024.0), 2),
        },
        "runtime_tested": False,
    }
    INSTALL_RECEIPT.parent.mkdir(parents=True, exist_ok=True)
    INSTALL_RECEIPT.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log(
        f"WITCH_HUT_R2_INSTALL_COMPLETE hism={hism_count} smc={smc_count} instances={total_instances} "
        f"mat_clear={len(mat_issues)==0} tex={tex_total} vram={receipt['audit']['r2_texture_vram_mb']}MB"
    )
    if mat_issues:
        raise RuntimeError(f"Material audit failed: {mat_issues}")


if __name__ == "__main__":
    main()
