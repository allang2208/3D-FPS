"""Install dual-state Village Tailor Shop (Plot 08, `Village_08_TailorShop`) into L_AbandonedVillage.umap.

Replaces original Normandy House 08 (`08_NorthRuined`, directly behind `03_Herbalist`) cleanly:
  - Ruined state (`VillageTailorShop.Ruin`, visible + solid by default):
      Transfers original House 08 Normandy ruin instances via `transfer_ruin` (preserves exact
      authentic ruined cottage before repair!).
  - Repaired state (`VillageTailorShop.Restored`, hidden + NoCollision by default):
      Expanded 2-storey Normandy Tailor Atelier (8.80 x 9.20 m, matching 06_Bakery / 07_MagicShop / 09_Gunshop),
      100% secondary-developed Fab Quixel Megascans PBR materials, 5 interactive AColdSteelWindow casements,
      hanging wrought-iron Tailor Guild trade sign, bespoke showroom & 2F fitting salon furniture,
      curated real in-game clothing & armor SM_* showcase dressing (Knight Plate 5-pc, Arcane Templar 5-pc,
      Blue Mage set, Field Ranger & Chainmail gear, Modern Tactical 5-pc, Workwear, Belts, Gloves, Boots,
      Expedition Backpacks — ZERO float, ZERO clip, 100% lightweight runtime Pickup meshes!),
      dedicated 1F South-West workshop bay reserved for live interactive AHillsTailorWorkshop (SM_TailoringWorkbench),
      ue5-lighting-workflow compliant interior lighting (k=6.5, R=1050, IES_PendantCone, NoShadow, InvExp=0.78),
      and updated Village_InteriorVision_08_服装店 (ABuildingDaylight).
"""
from __future__ import annotations

from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import sys

import unreal as ue

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[2]
sys.path[:0] = [str(HERE.parent / "AbandonedVillage"), str(HERE.parent / "VillageBlacksmith")]
from author_shop import BARREL, CRATE, KIT, require, shell_transform  # noqa: E402
from layout_geometry import plot_geometry  # noqa: E402
from room_daylight import RESIDENTIAL_DAYLIGHT, apply_daylight  # noqa: E402
from repair_house_instances import transfer_ruin  # noqa: E402

SITE = "VillageTailorShop.Site"
RUIN = "VillageTailorShop.Ruin"
RESTORED = "VillageTailorShop.Restored"
SOLID = "VillageTailorShop.Solid"
WINDOW = "VillageTailorShop.Window"
GROUP = "VillageTailorShop.Group."

PKG = "/Game/WorldGeneration/TemperateHills/VillageTailorShop"
ARCH = f"{PKG}/Architecture"
FIXT = f"{PKG}/Fixtures"
DISP = f"{PKG}/DisplayGarments"
CASEMENT = "/Game/WorldGeneration/TemperateHills/VillageBakery/Architecture/SM_Bakery_"

# R3 Full-Scale 1:1 Village NPC Display Garments (+0 MB extra VRAM, zero shrinking!)
D_BARD_WIN   = f"{DISP}/SM_TailorDisplay_BardWindow"
D_CLERK_WIN  = f"{DISP}/SM_TailorDisplay_ClerkWindow"
D_SALON_GOWN = f"{DISP}/SM_TailorDisplay_SalonGown"
D_SMITH_HUNG = f"{DISP}/SM_TailorDisplay_SmithHung"
D_BAKER_HUNG = f"{DISP}/SM_TailorDisplay_BakerHung"
D_BARD_HUNG  = f"{DISP}/SM_TailorDisplay_BardHung"
D_CLERK_HUNG = f"{DISP}/SM_TailorDisplay_ClerkWaistcoatHung"

# Approved WitchHut-R6 forged candlesticks & candle micro-flame shader (ue5-lighting-workflow compliant!)
WHR6_CANDLESTICK = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/WitchHutR6/Props/SM_WH_Candlestick_R6"
WHR6_CANDLE_FLAME_MAT = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/WitchHutR6/Materials/M_WH_CandleFlame_R6"
ENGINE_PLANE = "/Engine/BasicShapes/Plane"
WH_CRATE = "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/SM_xchoej3_tier_2/StaticMeshes/SM_WarehouseQuixel_CrateA"
WH_CHEST = "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/SM_vigiaeoga_tier_2/StaticMeshes/SM_WarehouseQuixel_Chest"
WH_BASKET = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/WitchHutR2/Props/old_wicker_basket/ukqpfhsaw_tier_2/StaticMeshes/SM_WHQ_old_wicker_basket"
WH_JAR = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/WitchHutR2/Props/old_ceramic_jar/tjrmefwiw_tier_2/StaticMeshes/SM_WHQ_old_ceramic_jar"
WH_JUG = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/WitchHutR6/Props/SM_WH_StonewareJug_R6"
WH_HERB_POT = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/WitchHutR6/Props/SM_WH_WindowHerbPot_R6"
TAVERN_PLANTER = "/Game/WorldGeneration/VillageTavern/PolishV2/Meshes/SM_TavernV2_TablePlanterPot"
ROSE_A = "/Game/ForestPathStudy/VillageRegion/Plains/Shrubs/SM_PlainsBeachRose_A"
ROSE_B = "/Game/ForestPathStudy/VillageRegion/Plains/Shrubs/SM_PlainsBeachRose_B"
WAITING_BENCH = "/Game/WorldGeneration/TemperateHills/VillageGunshop/Fixtures/SM_Gunshop_WaitingBench_R2"
MILL_SACK = "/Game/WorldGeneration/TemperateHills/VillageWindmill/Yard/Meshes/SM_MillTiedSack"
FLAGSTONE = "/Game/WorldGeneration/TemperateHills/OldChapel/Meshes/SM_ChapelYardPathStone"
NORMANDY_STONE_A = "/Game/UnrealNormandy/StaticMeshes/SM_Stone_00A"
NORMANDY_STONE_B = "/Game/UnrealNormandy/StaticMeshes/SM_Stone_01A"
NORMANDY_STONE_C = "/Game/UnrealNormandy/StaticMeshes/SM_Stone_02A"
NORMANDY_LANTERN = "/Game/UnrealNormandy/StaticMeshes/SM_Props_Lantern_02A"
PORTICO_LANTERN_MAT = f"{PKG}/Materials/MI_Tailor_PorticoLantern"
IES_PENDANT = "/Game/WorldGeneration/TemperateHills/ShopLighting/IES/IES_PendantCone"

# Existing real clothing, armor, hat, boot, glove, belt & backpack SM_* Pickup meshes (all verified 45/45!)
G_AT_CUIRASS   = "/Game/Characters/ModularOutfit20260924/ArcaneTemplarSet20261202/Display/SM_AT_Cuirass_Pickup"
G_AT_LEGS      = "/Game/Characters/ModularOutfit20260924/ArcaneTemplarSet20261202/Display/SM_AT_Legs_Pickup"
G_AT_HELMET    = "/Game/Characters/ModularOutfit20260924/ArcaneTemplarSet20261202/Display/SM_AT_Helmet_Pickup"
G_AT_GAUNTLETS = "/Game/Characters/ModularOutfit20260924/ArcaneTemplarSet20261202/Display/SM_AT_Gauntlets_Pickup"
G_AT_BOOTS     = "/Game/Characters/ModularOutfit20260924/ArcaneTemplarSet20261202/Display/SM_AT_Boots_Pickup"

G_KP_CUIRASS   = "/Game/Characters/ModularOutfit20260924/KnightPlateSet20261201/Display/SM_KP_Cuirass_Pickup"
G_KP_LEGS      = "/Game/Characters/ModularOutfit20260924/KnightPlateSet20261201/Display/SM_KP_Legs_Pickup"
G_KP_HELMET    = "/Game/Characters/ModularOutfit20260924/KnightPlateSet20261201/Display/SM_KP_Helmet_Pickup"
G_KP_GAUNTLETS = "/Game/Characters/ModularOutfit20260924/KnightPlateSet20261201/Display/SM_KP_Gauntlets_Pickup"
G_KP_BOOTS     = "/Game/Characters/ModularOutfit20260924/KnightPlateSet20261201/Display/SM_KP_Boots_Pickup"

G_BM_HAT       = "/Game/Characters/ModularOutfit20260924/BlueMageHat20261019/Pickups/SM_BlueMageHat_Pickup"
G_BM_PANTS     = "/Game/Characters/ModularOutfit20260924/BlueMagePants20261019/Pickups/SM_BlueMagePants"
G_BM_BOOTS     = "/Game/Characters/ModularOutfit20260924/BlueMageBoots20261019/Pickups/SM_BlueMageBoots"
G_BM_GLOVE     = "/Game/Characters/ModularOutfit20260924/BlueMageGloves20261019/Pickups/SM_BlueMageGlove_Pickup"

G_FR_TOP       = "/Game/Characters/ModularOutfit20260924/FieldRangerTop20261020/TailoredFinish20261021/Pickups/SM_FieldRangerTop"
G_FR_HAT       = "/Game/Characters/ModularOutfit20260924/FieldRangerFeatherHat20261021/Pickups/SM_RangerFeatherHat"
G_FR_PANTS     = "/Game/Characters/ModularOutfit20260924/RangerLeatherPants20261021/RealisticCutV3/Pickups/SM_RangerLeatherPants"
G_LEATHER_BOOTS= "/Game/Characters/ModularOutfit20260924/LeatherBootsUpgrade20261022/TailoredV2/Pickups/SM_LeatherBoots"

G_CHAIN_SHIRT  = "/Game/Characters/ModularOutfit20260924/ChainmailTorsoRepair20261021/Pickups/SM_ChainmailShirt"
G_CHAIN_PANTS  = "/Game/Characters/ModularOutfit20260924/TrouserFit20261018/Pickups/SM_ChainmailPants"
G_STEEL_ARMET  = "/Game/Characters/ModularOutfit20260924/SteelArmet20261019/CrownRefine20261020/Pickups/SM_SteelArmet_Pickup"
G_ARMOR_BOOTS  = "/Game/Characters/ModularOutfit20260924/ArmoredBoots20261004/Pickups/SM_ArmoredBoots"

G_TS01_SHIRT   = "/Game/Characters/ModularOutfit20260924/ModernTacticalSet20261113/PatrolShirtR2/Display/SM_TS01_PatrolShirt_Pickup"
G_TS01_PANTS   = "/Game/Characters/ModularOutfit20260924/ModernTacticalSet20261113/FieldTrousersR2/Display/SM_TS01_FieldTrousers_Pickup"
G_TS01_HELMET  = "/Game/Characters/ModularOutfit20260924/ModernTacticalSet20261113/ExfilReferenceR4/Pickups/SM_TS01_Helmet"
G_TS01_BOOTS   = "/Game/Characters/ModularOutfit20260924/ModernTacticalSet20261113/RidgeBootsR2/Display/SM_TS01_RidgeBoots_Pickup"
G_TS01_GLOVES  = "/Game/Characters/ModularOutfit20260924/ModernTacticalSet20261113/CoyoteGlovesR2/Display/SM_TS01_CoyoteGloves_Pickup"

G_WORK_JACKET  = "/Game/Characters/ModularOutfit20260924/WorkwearSet20261024/Pickups/SM_WorkJacket"
G_FIELD_HAT    = "/Game/Characters/ModularOutfit20260924/WorkwearSet20261024/Hat/Pickups/SM_FieldHat_Pickup"
G_ST6_BERET    = "/Game/Characters/ModularOutfit20260924/ST6Beret20261023/SurfaceV2/Pickups/SM_ST6_Beret_Pickup"
G_CHARCOAL_TOP = "/Game/Characters/ModularOutfit20260924/CharcoalGarmentRepair20260930/PickupsV3/SM_Charcoal_Garment"
G_JEANS        = "/Game/Characters/ModularOutfit20260924/LowerBodyEquipment20261003/Pickups/SM_Jeans"
G_CARGO        = "/Game/Characters/ModularOutfit20260924/LowerBodyEquipment20261003/Pickups/SM_Cargo"
G_BOOTS        = "/Game/Characters/ModularOutfit20260924/BootsEquipment20261004/Pickups/SM_Boots"

G_BELT_ARCANE  = "/Game/Characters/ModularOutfit20260924/ArcaneConduitBelt20261025/KeeperFixR2/Pickups/SM_ArcaneConduitBelt"
G_BELT_QUIVER  = "/Game/Characters/ModularOutfit20260924/LeatherQuiverBelt20261025/Pickups/SM_LeatherQuiverBelt"
G_BELT_MELEE   = "/Game/Characters/ModularOutfit20260924/MeleeCombatBelt20261025/IntegrationR1/Pickups/SM_MeleeCombatBelt"
G_BELT_TACT    = "/Game/Characters/ModularOutfit20260924/TacticalMagazineBelt20261024/Pickups/SM_TacticalBelt"

G_PACK_SPEC    = "/Game/Characters/SpecialDutyBackpack20261024/MeshyFitR1_20261024/SM_SpecialDutyBackpack"
G_PACK_FAR     = "/Game/Characters/FarreachBackpack20261024/SlimFitR2_20261024/SM_FarreachBackpack"

G_GLOVE_STEEL  = "/Game/Characters/ModularOutfit20260924/GloveCompanionDetail20260928/Steel/Pickups/SM_Steel_Detail_Pickup"
G_GLOVE_FING   = "/Game/Characters/ModularOutfit20260924/GloveCompanionDetail20260928/Fingerless/Pickups/SM_Fingerless_Detail_Pickup"
G_GLOVE_BLK    = "/Game/Characters/ModularOutfit20260924/BlackLeatherStitchWearV4/Pickups/SM_BlackLeatherDetail_Pickup"

# Relocated Plot 08 doorway threshold origin (UE cm):
# Shifted East from (-1180, -3430) to (-480, -3380), staggered +1.45 m East of 03_Herbalist (-1065) with zero overlap:
#   - East wall (-40) aligns cleanly with Chapel West Courtyard Wall (-40); front portico (-3269) clears Chapel North Wall (-3072) by +1.97 m;
#   - Front doorway (-480, -3380) faces straight South (+Y) dead-center into Chapel Front Plaza between Shrine (-940) and Chapel Gate (-40);
#   - Rear eave (-4347) clears High North Wall (-4766) by +4.19 m.
SHOP_ORIGIN = (-480.0, -3380.0, 4.0)
SHOP_YAW = 180.0

TAILOR_ROAD_CM = [
    (-480.0, -3380.0),
    (-480.0, -2900.0),
    (-490.0, -2450.0),
    (-520.0, -2000.0),
    (-580.0, -1650.0),
    (-660.0, -1340.0),
]

INTERACTIVE_WINDOWS = [
    ("N2W", "N", -236.0, 448.0, 610.0, 148.0),
    ("N2E", "N",  236.0, 448.0, 610.0, 148.0),
    ("W1S", "W",  640.0,  95.0, 257.0, 148.0),
    ("E2N", "E",  294.0, 448.0, 610.0, 148.0),
    ("S2W", "S", -201.0, 448.0, 610.0, 148.0),
]


def _xform(loc, yaw=0.0, pitch=0.0, roll=0.0, scale=(1.0, 1.0, 1.0)):
    return ue.Transform(
        location=ue.Vector(*loc),
        rotation=ue.Rotator(pitch=pitch, yaw=yaw, roll=roll),
        scale=ue.Vector(*scale),
    )


def _compose(local_tf, parent_tf):
    return ue.MathLibrary.compose_transforms(local_tf, parent_tf)


def layout_site(actors, current, plan, kit, subs):
    """Spawn or reuse Village_08_TailorShop and transfer original House 08 Normandy ruin onto [RUIN, SOLID]."""
    house = next(h for h in plan["houses"] if h[0] == "08")
    pieces = kit[house[2]]
    shape = plot_geometry(house, pieces, plan)
    pose = _xform(SHOP_ORIGIN, yaw=SHOP_YAW)

    site = next((a for a in current if SITE in map(str, a.tags)), None)
    if site:
        site.modify()
        site.set_actor_transform(pose, False, True)
        return site, 0

    site = actors.spawn_actor_from_class(ue.Actor, pose.translation)
    site.set_actor_label("Village_08_TailorShop")
    site.tags = [SITE]
    if not site.root_component:
        parent = subs.k2_gather_subobject_data_for_instance(site)[0]
        subs.add_new_subobject(ue.AddNewSubobjectParams(parent_handle=parent, new_class=ue.SceneComponent))
    site.root_component.set_mobility(ue.ComponentMobility.STATIC)
    site.set_actor_transform(pose, False, True)

    scale = plan["house_scale"]
    original = ue.Transform(
        location=(house[3] * 100.0, house[4] * 100.0, 4.0 - shape["floor"] * scale),
        rotation=ue.Rotator(yaw=house[5]),
        scale=(scale, scale, scale),
    )
    expected = defaultdict(list)
    for piece in pieces:
        if not piece["mesh"].endswith(".SM_Door_00A"):
            expected[piece["mesh"].split(".")[0]].append(shell_transform(piece, original).translation)
    transferred = transfer_ruin(
        current,
        site,
        expected,
        shape,
        prefix="VillageTailorShop",
        loose_furniture={KIT + "TimberBed", KIT + "OakTable", KIT + "OakShelf", KIT + "Bench", BARREL, CRATE},
    )
    return site, transferred


def _dist_to_polyline(px, py, pts):
    best = 1e9
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        dx, dy = bx - ax, by - ay
        l2 = dx * dx + dy * dy
        t = 0.0 if l2 < 1e-6 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / l2))
        d = math.hypot(px - (ax + t * dx), py - (ay + t * dy))
        if d < best:
            best = d
    return best


def clear_road_and_plot_foliage(current):
    """Remove only static grass/flower ISM instances intruding on the relocated Tailor Shop pad or its new dirt road."""
    pruned = 0
    details = []
    foliage_tokens = ("grass", "flower", "planttype", "weed", "fern")
    for act in current:
        lbl = act.get_actor_label()
        if SITE in map(str, act.tags) or "TailorShop" in lbl:
            continue
        for comp in act.get_components_by_class(ue.InstancedStaticMeshComponent):
            sm = comp.static_mesh
            if not sm:
                continue
            mname = sm.get_name()
            if not any(tok in mname.lower() for tok in foliage_tokens):
                continue
            n = int(comp.get_instance_count())
            if n == 0:
                continue
            to_remove = []
            for idx in range(n):
                p = comp.get_instance_transform(idx, True).translation
                px, py = float(p.x), float(p.y)
                in_shop = (-1000.0 <= px <= 35.0) and (-4360.0 <= py <= -2930.0)
                # Broad-canopy PlantTypeA shrubs overhang ~120 cm; keep full 2.4 m lane unobstructed.
                road_clear = 205.0 if "planttypea" in mname.lower() else 165.0
                on_road = _dist_to_polyline(px, py, TAILOR_ROAD_CM) <= road_clear
                if in_shop or on_road:
                    to_remove.append(idx)
            if to_remove:
                comp.modify()
                for idx in reversed(to_remove):
                    comp.remove_instance(idx)
                pruned += len(to_remove)
                details.append({"actor": lbl, "mesh": mname, "removed": len(to_remove)})
    return pruned, details


def install_windows(actors, site, current):
    existing = {a.get_actor_label(): a for a in current if WINDOW in map(str, a.tags)}
    keep = ue.AttachmentRule.KEEP_WORLD
    count = 0
    for idx, (name, wall, cu, zs, zh, w) in enumerate(INTERACTIVE_WINDOWS, 1):
        label = f"Village_08_TailorShop_Window_{idx:02d}_{name}"
        cz = 0.5 * (zs + zh)
        # Exact Bakery 11.0 cm outward pintle offset (wall center +12 - 23 = -11.0):
        # seats pintle plates flush on WinJL/JR (-5.0), clears closed sash (-5.7..-10.4), centers indoor sill latch on Y=+31.5 sill!
        if wall == "N":
            loc, yaw = (cu, -11.0, cz), -90.0
        elif wall == "S":
            loc, yaw = (cu, 931.0, cz), 90.0
        elif wall == "W":
            loc, yaw = (-451.0, cu, cz), 180.0
        else:
            loc, yaw = (451.0, cu, cz), 0.0
        scale = ((w - 2.4) / 148.0, (w - 2.4) / 148.0, (zh - zs - 2.4) / 162.0)
        local = _xform(loc, yaw=yaw, scale=scale)
        world = _compose(local, site.get_actor_transform())
        win = existing.pop(label, None)
        if not win:
            win = actors.spawn_actor_from_class(ue.ColdSteelWindow, world.translation, world.rotation.rotator())
            win.set_actor_label(label)
        win.modify()
        win.tags = [WINDOW]
        win.attach_to_actor(site, "None", keep, keep, keep, False)
        win.set_actor_transform(world, False, True)
        win.set_editor_property("use_authored_hinges", True)
        win.set_editor_property("authored_left_hinge", ue.Vector(0, -74, 0))
        win.set_editor_property("authored_right_hinge", ue.Vector(0, 74, 0))
        win.set_editor_property("fixed_swing_direction", 1)
        win.set_editor_property("open_angle_degrees", 96)
        win.set_editor_property("open_seconds", 0.85)
        meshes = {c.get_name(): c for c in win.get_components_by_class(ue.StaticMeshComponent)}
        for comp_name, path in (
            ("WindowFrame", CASEMENT + "WindowPintles"),
            ("WindowLeafLeft", CASEMENT + "CasementLeft"),
            ("WindowLeafRight", CASEMENT + "CasementRight"),
        ):
            meshes[comp_name].modify()
            meshes[comp_name].set_static_mesh(require(path))
            meshes[comp_name].set_editor_property("receives_decals", False)
        win.call_method("RefreshAuthoredGeometry")
        win.set_actor_hidden_in_game(True)
        win.set_actor_enable_collision(False)
        count += 1
    for retired in existing.values():
        actors.destroy_actor(retired)
    return count


def install_tailor_shop(actors, plan, kit):
    subs = ue.get_engine_subsystem(ue.SubobjectDataSubsystem)
    helpers = ue.SubobjectDataBlueprintFunctionLibrary
    current = list(actors.get_all_level_actors())

    site, transferred_ruin = layout_site(actors, current, plan, kit, subs)
    parent = subs.k2_gather_subobject_data_for_instance(site)[0]

    # Preserve existing transferred RUIN components so re-runs are 100% idempotent!
    preserved_ruin_comps = {
        c for c in site.get_components_by_class(ue.SceneComponent)
        if RUIN in map(str, c.component_tags)
    }

    existing_restored = {}
    for c in site.get_components_by_class(ue.SceneComponent):
        if c == site.root_component or c in preserved_ruin_comps:
            continue
        for t in map(str, c.component_tags):
            if t.startswith(GROUP):
                existing_restored[t[len(GROUP):]] = c
                break

    kept_comps = set(preserved_ruin_comps)

    def component(key, cls):
        c = existing_restored.get(key)
        if c and isinstance(c, cls):
            c.modify()
            c.set_visibility(False)
            c.set_hidden_in_game(True)
            kept_comps.add(c)
            return c
        handle, err = subs.add_new_subobject(ue.AddNewSubobjectParams(parent_handle=parent, new_class=cls))
        c = helpers.get_associated_object(helpers.get_data(handle))
        if not c:
            raise RuntimeError(f"Failed creating {key}: {err}")
        c.set_visibility(False)
        c.set_hidden_in_game(True)
        kept_comps.add(c)
        return c

    meshes = {}

    def asset(path):
        if path not in meshes:
            meshes[path] = require(path)
        return meshes[path]

    groups = defaultdict(list)
    roles = Counter()

    def add_mesh(role, path, tf, solid=True, cast_shadow=True, draw_dist=0.0):
        asset(path)
        groups[(path, solid, cast_shadow, draw_dist)].append(tf)
        roles[role] += 1

    def add_grounded(role, path, x, y, z_surface, yaw=0.0, pitch=0.0, roll=0.0, scale=1.0,
                     solid=False, cast_shadow=False, draw_dist=2800.0):
        """Place mesh centered at (x, y) with exact rotated bounding-box Z_min touching z_surface (0.0 mm float!)."""
        m = asset(path)
        bb = m.get_bounding_box()
        xs = [float(bb.min.x), float(bb.max.x)]
        ys = [float(bb.min.y), float(bb.max.y)]
        zs = [float(bb.min.z), float(bb.max.z)]
        rot_tf = _xform((0, 0, 0), yaw=yaw, pitch=pitch, roll=roll, scale=(scale, scale, scale))
        corners = [ue.MathLibrary.transform_location(rot_tf, ue.Vector(ix, iy, iz)) for ix in xs for iy in ys for iz in zs]
        min_x = min(float(v.x) for v in corners)
        max_x = max(float(v.x) for v in corners)
        min_y = min(float(v.y) for v in corners)
        max_y = max(float(v.y) for v in corners)
        min_z = min(float(v.z) for v in corners)
        ox = x - 0.5 * (min_x + max_x)
        oy = y - 0.5 * (min_y + max_y)
        oz = z_surface - min_z
        add_mesh(role, path, _xform((ox, oy, oz), yaw=yaw, pitch=pitch, roll=roll, scale=(scale, scale, scale)),
                 solid=solid, cast_shadow=cast_shadow, draw_dist=draw_dist)

    # ==================== 1. REPAIRED 2-STOREY ARCHITECTURE ====================
    for nm, solid in (
        ("SM_TailorShop_Shell",   True),
        ("SM_TailorShop_Floors",  True),
        ("SM_TailorShop_Roof",    True),
        ("SM_TailorShop_Stair",   True),
        ("SM_TailorShop_Joinery", True),
    ):
        add_mesh(nm, f"{ARCH}/{nm}", _xform((0, 0, 0)), solid=solid, cast_shadow=True)

    # Hanging Wrought-Iron Tailor Guild Sign beside front portico (X=-142, Y=0, Z=344)!
    # Portico Hanging Lantern is emitted below as a standalone SMC with clamped MI_Tailor_PorticoLantern (Emissive 16 vs 20,000!).
    add_mesh("TradeSign", f"{ARCH}/SM_TailorShop_TradeSign", _xform((-142.0, 0.0, 344.0)), solid=False, cast_shadow=True, draw_dist=4200.0)

    # ==================== 1B. PLAN-A EXTERIOR FRONTAGE, FLAGSTONES & COURTYARD DRESSING (+0 MB VRAM) ====================
    # All exterior frontage elements carry RESTORED tag -> hidden in Ruined state, revealed cleanly on Repair!
    # Local ground datum is Z = -4.0 cm (World Z = 0.0 cm).
    # 1) Bedded Normandy Flagstone Walkway (12 slabs of SM_ChapelYardPathStone, matching Bakery/Gunshop benchmark):
    #    Fans cleanly from EntryStep_Upper (Y=-44) across the 2.4 m doorway apron into the Chapel Plaza dirt road (Y=-418).
    flag_mesh = asset(FLAGSTONE)
    fbb = flag_mesh.get_bounding_box()
    fspan = fbb.max - fbb.min
    froot = ue.Vector(0.5 * (fbb.min.x + fbb.max.x), 0.5 * (fbb.min.y + fbb.max.y), fbb.min.z)
    tailor_flags = [
        # (local_x, local_y, length_x, width_y, yaw_deg, top_local_z)
        (-42.0,  -78.0, 84.0, 54.0,   4.0, -2.0),
        ( 46.0,  -80.0, 82.0, 52.0,  -6.0, -2.0),
        (-68.0, -132.0, 74.0, 48.0,  12.0, -2.2),
        (  4.0, -130.0, 82.0, 54.0,  -4.0, -2.1),
        ( 74.0, -135.0, 72.0, 46.0, -11.0, -2.2),
        (-34.0, -188.0, 78.0, 52.0,   7.0, -2.3),
        ( 40.0, -194.0, 72.0, 48.0,  -9.0, -2.3),
        ( -8.0, -248.0, 84.0, 54.0,   5.0, -2.4),
        (-46.0, -304.0, 70.0, 46.0,  -8.0, -2.5),
        ( 28.0, -308.0, 74.0, 48.0,  11.0, -2.5),
        (-12.0, -364.0, 76.0, 50.0,  -6.0, -2.6),
        ( 14.0, -418.0, 68.0, 44.0,   9.0, -2.7),
    ]
    for fx, fy, flen, fwid, fyaw, ftop in tailor_flags:
        fthick = 7.0
        fscale = ue.Vector(flen / float(fspan.x), fwid / float(fspan.y), fthick / float(fspan.z))
        frame = _xform((fx, fy, ftop - fthick), yaw=fyaw, scale=(float(fscale.x), float(fscale.y), float(fscale.z)))
        pose = _compose(_xform((-float(froot.x), -float(froot.y), -float(froot.z))), frame)
        add_mesh("FrontFlagstone", FLAGSTONE, pose, solid=False, cast_shadow=False, draw_dist=4200.0)

    # 2) Symmetrical Portico Flanking Stoneware Rose Planters (local X=+/-142, Y=-46 -> lush botanical framing, 100% door clear!)
    for sx, rmesh, ryaw in ((-1.0, ROSE_B, -24.0), (1.0, ROSE_A, 32.0)):
        px, py = sx * 142.0, -46.0
        add_grounded("FrontPlanter", TAVERN_PLANTER, px, py, -4.2, yaw=sx * 18.0, scale=1.48, solid=False, cast_shadow=True, draw_dist=3600.0)
        add_grounded("FrontRose",    rmesh,          px, py, 16.8, yaw=ryaw,      scale=0.29, solid=False, cast_shadow=False, draw_dist=3600.0)

    # 3) Symmetrical Outer Storefront Corner Stoneware Planters with Blooming Mini Rose Shrubs (top Z <= 63 cm << 72 cm sill!)
    for sx, rmesh, ryaw, rsc in ((-1.0, ROSE_A, 28.0, 0.36), (1.0, ROSE_B, -42.0, 0.38)):
        px, py = sx * 396.0, -46.0
        add_grounded("FrontPlanter", TAVERN_PLANTER, px, py, -4.2, yaw=sx * 16.0, scale=1.68, solid=False, cast_shadow=True, draw_dist=3600.0)
        add_grounded("FrontRose",    rmesh,          px, py, 19.5, yaw=ryaw,      scale=rsc,  solid=False, cast_shadow=False, draw_dist=3600.0)

    # 4) Under West Storefront Display Window (local X=+170..+360, strictly <= 58 cm -> ZERO window glass occlusion!)
    add_grounded("FrontPlanter", WH_HERB_POT,    218.0, -34.0, -4.2, yaw=34.0,  scale=1.38, solid=False, cast_shadow=False, draw_dist=3200.0)
    add_grounded("FrontPlanter", TAVERN_PLANTER, 298.0, -36.0, -4.2, yaw=-12.0, scale=1.52, solid=False, cast_shadow=False, draw_dist=3200.0)
    add_grounded("FrontRose",    ROSE_B,         298.0, -36.0, 17.5, yaw=64.0,  scale=0.33, solid=False, cast_shadow=False, draw_dist=3200.0)

    # 5) West Forecourt Scenic Customer Waiting Bench (local X=+385, Y=-205, world (-865, -3175), yaw=-72 deg facing ESE
    #    toward flagstones & Chapel Plaza; 1.29 m clear south of West window + 1.82 m clear of Herbalist yard wall, 0 leg overlap!)
    add_grounded("FrontBench",  WAITING_BENCH, 385.0, -205.0, -4.2, yaw=-72.0, scale=0.95, solid=True,  cast_shadow=True,  draw_dist=4200.0)

    # 6) Under East Storefront Display Window (Tailor linen basket, dye jar, jug & tied flax bale; all <= 50 cm << 72 cm sill!)
    add_grounded("FrontProp",    WH_BASKET,  -202.0, -38.0, -4.2, yaw=-18.0, scale=0.88, solid=False, cast_shadow=True,  draw_dist=3400.0)
    add_grounded("FrontProp",    WH_JAR,     -252.0, -34.0, -4.2, yaw=14.0,  scale=0.94, solid=False, cast_shadow=False, draw_dist=3200.0)
    add_grounded("FrontProp",    WH_JUG,     -226.0, -56.0, -4.2, yaw=-35.0, scale=1.02, solid=False, cast_shadow=False, draw_dist=3000.0)
    add_grounded("FrontProp",    MILL_SACK,  -304.0, -34.0, -4.2, yaw=12.0,  scale=0.84, solid=False, cast_shadow=True,  draw_dist=3400.0)
    add_grounded("FrontPlanter", WH_HERB_POT,-354.0, -34.0, -4.2, yaw=-26.0, scale=1.35, solid=False, cast_shadow=False, draw_dist=3200.0)

    # 7) Chapel NW Courtyard Outer Corner Softening Pocket (local (-362, -312) -> world (-118, -3068), nestled right at
    #    the Chapel NW outer stone corner (-75, -3055); 2.1 m clear of shop east corner & 2.4 m clear of dirt road!)
    add_grounded("CornerRose",  ROSE_B,           -362.0, -312.0, -4.5, yaw=25.0,  scale=0.56, solid=False, cast_shadow=False, draw_dist=3800.0)
    add_grounded("CornerStone", NORMANDY_STONE_A, -332.0, -296.0, -7.5, yaw=18.0,  scale=2.35, solid=False, cast_shadow=False, draw_dist=3400.0)
    add_grounded("CornerStone", NORMANDY_STONE_B, -378.0, -278.0, -6.5, yaw=-32.0, scale=2.10, solid=False, cast_shadow=False, draw_dist=3400.0)
    add_grounded("CornerStone", NORMANDY_STONE_C, -336.0, -342.0, -7.0, yaw=52.0,  scale=2.20, solid=False, cast_shadow=False, draw_dist=3400.0)

    # ==================== 2. 1F SHOWROOM & WORKSHOP FURNITURE ====================
    # Note: 1F South-West alcove (-268, 756, 0, yaw=180) is cleanly reserved for the live AHillsTailorWorkshop (SM_TailoringWorkbench)!
    stand_l_tf = _xform((-165.0, 265.0, 0.0), yaw=18.0)
    stand_r_tf = _xform(( 165.0, 265.0, 0.0), yaw=-18.0)
    add_mesh("ArmorStand",   f"{FIXT}/SM_TailorShop_ArmorStand",   stand_l_tf, solid=True, cast_shadow=True)
    add_mesh("ArmorStand",   f"{FIXT}/SM_TailorShop_ArmorStand",   stand_r_tf, solid=True, cast_shadow=True)
    add_mesh("BoltRack",     f"{FIXT}/SM_TailorShop_BoltRack",     _xform((-383.0, 225.0, 0.0), yaw=90.0), solid=True, cast_shadow=True)
    rack_e_tf = _xform((380.0, 240.0, 0.0), yaw=-90.0)
    add_mesh("GarmentRack",  f"{FIXT}/SM_TailorShop_GarmentRack",  rack_e_tf, solid=True, cast_shadow=True)
    # Master Showcase Counter with R2 Brass-and-Glass Haberdashery Vitrine (100% clear of all 8 AVillageTailorClerk stops!)
    add_mesh("Counter",      f"{FIXT}/SM_TailorShop_Counter",      _xform((110.0, 610.0, 0.0), yaw=0.0), solid=True, cast_shadow=True)
    # Dark-frame Tailor Guild Tariff & Pattern Board in West plaster bay (Y=365..530)
    add_mesh("PatternBoard", f"{FIXT}/SM_TailorShop_PatternBoard", _xform((-415.5, 447.5, 196.0), yaw=90.0), solid=False, cast_shadow=False, draw_dist=2800.0)

    # R2 1F High Wall Shelves (Z >= 256 cm -> 100% above head/clerk height!), Framed Couture Engravings & Wall Sconces!
    add_mesh("HighShelf",    f"{FIXT}/SM_TailorShop_HighShelf",    _xform(( 415.5, 275.0, 262.0), yaw=-90.0), solid=False, cast_shadow=False, draw_dist=2800.0)
    add_mesh("HighShelf",    f"{FIXT}/SM_TailorShop_HighShelf",    _xform(( -85.0, 895.5, 256.0), yaw=0.0),   solid=False, cast_shadow=False, draw_dist=2800.0)
    add_mesh("CoutureFrame", f"{FIXT}/SM_TailorShop_CoutureFrame", _xform((-110.0, 895.5, 178.0), yaw=0.0),   solid=False, cast_shadow=False, draw_dist=2800.0)
    add_mesh("CoutureFrame", f"{FIXT}/SM_TailorShop_CoutureFrame", _xform((-268.0, 895.5, 224.0), yaw=0.0),   solid=False, cast_shadow=False, draw_dist=2800.0)

    # R3 Storefront Display Windows (deck Z=78.5): FULL-SCALE 1:1 Village NPC Couture Outfits facing out (-Y) toward street!
    # West Window: Bard Embroidered Doublet + Cape + Sash (yaw=188 deg subtle turn toward front entrance!)
    # East Window: Royal Claret-Burgundy & Antique-Gold Couture Gown (yaw=172 deg subtle turn toward front entrance!)
    add_mesh("WindowGarment", D_BARD_WIN,  _xform((-265.0, 62.0, 78.5), yaw=188.0), solid=False, cast_shadow=True, draw_dist=3600.0)
    add_mesh("WindowGarment", D_CLERK_WIN, _xform(( 265.0, 62.0, 78.5), yaw=172.0), solid=False, cast_shadow=True, draw_dist=3600.0)

    # Grounded Quixel supply props tucked cleanly under rear high-stair gallery (100% walkway & workbench clear!)
    add_grounded("ShopProp", WH_CHEST,   -72.0, 845.0, 0.0, yaw=12.0,  scale=0.66, solid=True,  cast_shadow=True)
    add_grounded("ShopProp", WH_BASKET,  -12.0, 850.0, 0.0, yaw=-22.0, scale=0.72, solid=False, cast_shadow=False)
    add_grounded("ShopProp", WH_CRATE,   225.0, 725.0, 0.0, yaw=12.0,  scale=0.74, solid=True,  cast_shadow=True)

    # ==================== 3. 2F FITTING SALON & MASTER TAILOR ATELIER ====================
    # Every single 2F window (N2W, N2C, N2E, W2N, E2N, S2W) kept 100% unobstructed!
    # R2 Luxury Curtained Velvet Fitting Pavilion framing the Live Optical Tri-Fold Mirror against West wall!
    # Note: SM_TailorShop_FittingMirror is emitted below as a standalone StaticMeshComponent tagged VillageTailorShop.LiveMirror!
    add_mesh("FittingAlcove",  f"{FIXT}/SM_TailorShop_FittingAlcove",  _xform((-356.0, 580.0, 370.0), yaw=90.0), solid=False, cast_shadow=True)
    add_mesh("Stool",          f"{FIXT}/SM_TailorShop_Stool",          _xform((-212.0, 565.0, 370.0), yaw=0.0),  solid=True,  cast_shadow=True)
    # 2F Salon Hero Dress Form: 1:1 Sapphire Herringbone Couture Gown facing fitting salon (yaw=32 deg -> (-0.53, +0.85))!
    add_mesh("SalonGarment",   D_SALON_GOWN,                           _xform(( 105.0, 125.0, 370.0), yaw=32.0), solid=True,  cast_shadow=True)
    # Master Tailor's Sculpted Canvas Dressmaker Form tucked cleanly beside 2F Drafting Desk (clear of N2E & E2N windows!)
    add_mesh("Mannequin",      f"{FIXT}/SM_TailorShop_Mannequin",      _xform(( 352.0,  86.0, 370.0), yaw=38.0), solid=True,  cast_shadow=True)
    add_mesh("ArmorStand",     f"{FIXT}/SM_TailorShop_ArmorStand",     _xform((-205.0, 195.0, 370.0), yaw=135.0), solid=True, cast_shadow=True)
    add_mesh("DraftingDesk",   f"{FIXT}/SM_TailorShop_DraftingDesk",   _xform((295.0, 225.0, 370.0), yaw=-90.0), solid=True, cast_shadow=True)
    add_mesh("Chair",          f"{FIXT}/SM_TailorShop_Chair",          _xform((210.0, 225.0, 370.0), yaw=-90.0), solid=True, cast_shadow=True)
    # 2F BoltRack & DisplayCabinet against 100% solid West wall bays (zero overlap with W2N, N2E, or S2W!)
    add_mesh("BoltRack",       f"{FIXT}/SM_TailorShop_BoltRack",       _xform((-384.0, 142.0, 370.0), yaw=90.0), solid=True, cast_shadow=True)
    add_mesh("DisplayCabinet", f"{FIXT}/SM_TailorShop_DisplayCabinet", _xform((-384.0, 780.0, 370.0), yaw=90.0), solid=True, cast_shadow=True)
    # 2F PatternBoard + R2 High Wall Shelf + Symmetrical Framed Couture Plates + Woven Basket (staircase landing kept 100% open!)
    add_mesh("PatternBoard",   f"{FIXT}/SM_TailorShop_PatternBoard",   _xform(( 415.5, 605.0, 540.0), yaw=-90.0), solid=False, cast_shadow=False, draw_dist=2800.0)
    add_mesh("HighShelf",      f"{FIXT}/SM_TailorShop_HighShelf",      _xform(( 415.5, 115.0, 565.0), yaw=-90.0), solid=False, cast_shadow=False, draw_dist=2800.0)
    add_mesh("CoutureFrame",   f"{FIXT}/SM_TailorShop_CoutureFrame",   _xform((-109.0,  24.5, 545.0), yaw=180.0), solid=False, cast_shadow=False, draw_dist=2800.0)
    add_mesh("CoutureFrame",   f"{FIXT}/SM_TailorShop_CoutureFrame",   _xform(( 109.0,  24.5, 545.0), yaw=180.0), solid=False, cast_shadow=False, draw_dist=2800.0)
    add_mesh("CoutureFrame",   f"{FIXT}/SM_TailorShop_CoutureFrame",   _xform(( -45.0, 895.5, 548.0), yaw=0.0),   solid=False, cast_shadow=False, draw_dist=2800.0)
    add_grounded("ShopProp2F", WH_BASKET,  -265.0, 825.0, 370.0, yaw=28.0,  scale=0.72, solid=False, cast_shadow=False)

    # 4 Wrought-Iron & Warm-Glass Atelier Chandeliers (bolted flush to 1F beams Z=352 & 2F trusses Z=692!)
    for cloc in ((0.0, 248.0, 352.0), (20.0, 625.0, 352.0), (0.0, 255.0, 692.0), (0.0, 480.0, 692.0)):
        add_mesh("Chandelier", f"{FIXT}/SM_TailorShop_Chandelier", _xform(cloc), solid=False, cast_shadow=False, draw_dist=3600.0)

    # Approved WitchHut-R6 forged candlesticks + R2 Forged-Iron Wall Sconces (all paired with real WHR6 micro-flames!)
    candlestick_wicks = []

    def add_candlestick(x, y, z_floor, yaw=0.0, scale=0.86):
        m = asset(WHR6_CANDLESTICK)
        bb = m.get_bounding_box()
        cx = 0.5 * (float(bb.min.x) + float(bb.max.x)) * scale
        cy = 0.5 * (float(bb.min.y) + float(bb.max.y)) * scale
        rad = math.radians(yaw)
        ox = x - (cx * math.cos(rad) - cy * math.sin(rad))
        oy = y - (cx * math.sin(rad) + cy * math.cos(rad))
        oz = z_floor - float(bb.min.z) * scale
        tf = _xform((ox, oy, oz), yaw=yaw, scale=(scale, scale, scale))
        add_mesh("Candlestick", WHR6_CANDLESTICK, tf, solid=False, cast_shadow=False, draw_dist=2400.0)
        wick_loc = ue.MathLibrary.transform_location(tf, ue.Vector(0.35, 0.20, 20.55))
        candlestick_wicks.append((float(wick_loc.x), float(wick_loc.y), float(wick_loc.z) + 1.8 * scale, scale))

    def add_wall_sconce(x, y, z, yaw):
        tf = _xform((x, y, z), yaw=yaw)
        add_mesh("WallSconce", f"{FIXT}/SM_TailorShop_WallSconce", tf, solid=False, cast_shadow=False, draw_dist=2600.0)
        wick = ue.MathLibrary.transform_location(tf, ue.Vector(0.0, -18.0, 17.6))
        candlestick_wicks.append((float(wick.x), float(wick.y), float(wick.z), 0.78))

    add_candlestick(196.0, 597.0, 94.0, yaw=22.0, scale=0.86)
    add_candlestick(316.0, 162.0, 448.0, yaw=-18.0, scale=0.84)
    for sx, sy, sz, syaw in (
        (-415.5, 750.0, 206.0,  90.0),
        ( 415.5, 405.0, 206.0, -90.0),
        (-205.0, 895.5, 212.0,   0.0),
        ( -18.0, 895.5, 212.0,   0.0),
        (-415.5, 444.0, 548.0,  90.0),
        ( 415.5, 488.0, 548.0, -90.0),
    ):
        add_wall_sconce(sx, sy, sz, syaw)

    # ==================== 4. EXISTING REAL CLOTHING & ARMOR SHOWCASE DRESSING ====================
    # A. 1F West Storefront Display Window Bay (deck Z=78.5, flanking 1:1 Bard Doublet Pedestal!)
    add_grounded("ArmorDisplay", G_LEATHER_BOOTS, -334.0, 58.0,  78.5, yaw=168.0, scale=0.96, cast_shadow=False)
    add_grounded("ArmorDisplay", G_FIELD_HAT,     -194.0, 54.0,  78.5, yaw=196.0, scale=1.00, cast_shadow=False)
    add_grounded("ArmorDisplay", G_BELT_MELEE,    -196.0, 78.0,  78.5, yaw=180.0, scale=0.90, cast_shadow=False)

    # B. 1F East Storefront Display Window Bay (deck Z=78.5, flanking 1:1 Royal Claret Couture Gown Pedestal!)
    add_grounded("ArmorDisplay", G_BM_BOOTS,      194.0, 58.0,  78.5, yaw=192.0, scale=0.96, cast_shadow=False)
    add_grounded("ArmorDisplay", G_FR_HAT,        334.0, 54.0,  78.5, yaw=164.0, scale=1.00, cast_shadow=False)
    add_grounded("ArmorDisplay", G_BELT_ARCANE,   330.0, 78.0,  78.5, yaw=180.0, scale=0.92, cast_shadow=False)

    # C. 1F Left Hero Armor Pedestal (-165, 265, yaw 18): Complete KNIGHT PLATE 5-Piece Set!
    def place_on_stand(stand_tf, mesh_path, lx, ly, lz, lyaw=0.0, lpitch=0.0, lroll=0.0, scale=1.0, shadow=False):
        m = asset(mesh_path)
        bb = m.get_bounding_box()
        xs, ys, zs = [float(bb.min.x), float(bb.max.x)], [float(bb.min.y), float(bb.max.y)], [float(bb.min.z), float(bb.max.z)]
        rot_tf = _xform((0, 0, 0), yaw=lyaw, pitch=lpitch, roll=lroll, scale=(scale, scale, scale))
        corners = [ue.MathLibrary.transform_location(rot_tf, ue.Vector(ix, iy, iz)) for ix in xs for iy in ys for iz in zs]
        min_x, max_x = min(float(v.x) for v in corners), max(float(v.x) for v in corners)
        min_y, max_y = min(float(v.y) for v in corners), max(float(v.y) for v in corners)
        min_z = min(float(v.z) for v in corners)
        ox = lx - 0.5 * (min_x + max_x)
        oy = ly - 0.5 * (min_y + max_y)
        oz = lz - min_z
        local = _xform((ox, oy, oz), yaw=lyaw, pitch=lpitch, roll=lroll, scale=(scale, scale, scale))
        add_mesh("HeroArmor", mesh_path, _compose(local, stand_tf), solid=False, cast_shadow=shadow, draw_dist=3200.0)

    # Knight Plate (Left Stand facing entering player: exact Jason ClipFix20261205 BindPose at uniform 1.00 scale -> 0 pelvis/waist/boot overlap!)
    place_on_stand(stand_l_tf, G_KP_BOOTS,      0.00, -3.32,  24.00, lyaw=180.0, scale=1.00, shadow=False)
    place_on_stand(stand_l_tf, G_KP_LEGS,      -0.02,  1.10,  37.90, lyaw=180.0, scale=1.00, shadow=False)
    place_on_stand(stand_l_tf, G_KP_CUIRASS,    0.00, -0.37, 100.92, lyaw=180.0, scale=1.00, shadow=True)
    place_on_stand(stand_l_tf, G_KP_HELMET,     0.00,  1.06, 171.94, lyaw=180.0, scale=1.00, shadow=True)
    place_on_stand(stand_l_tf, G_KP_GAUNTLETS, 30.00, -18.00, 24.00, lyaw=165.0, scale=0.90, shadow=False)

    # Arcane Templar (Right Stand facing entering player!)
    place_on_stand(stand_r_tf, G_AT_BOOTS,      0.0, -4.0,  24.0, lyaw=180.0, scale=1.00, shadow=False)
    place_on_stand(stand_r_tf, G_AT_LEGS,       0.0,  1.0,  42.0, lyaw=180.0, scale=0.96, shadow=False)
    place_on_stand(stand_r_tf, G_AT_CUIRASS,    0.0,  2.0,  58.0, lyaw=180.0, scale=0.98, shadow=True)
    place_on_stand(stand_r_tf, G_AT_HELMET,     0.0,  4.0, 174.0, lyaw=180.0, scale=1.00, shadow=True)
    place_on_stand(stand_r_tf, G_AT_GAUNTLETS, 30.0, -18.0, 24.0, lyaw=165.0, scale=0.90, shadow=False)

    # D. 1F East Wall Garment Hanging Rack (380, 240, yaw -90): Hung Tops + Upper Hats/Helmets + Lower Boots!
    def place_on_rack(mesh_path, lx, ly, lz, lyaw=0.0, lpitch=0.0, lroll=0.0, scale=1.0, anchor="bottom"):
        m = asset(mesh_path)
        bb = m.get_bounding_box()
        xs, ys, zs = [float(bb.min.x), float(bb.max.x)], [float(bb.min.y), float(bb.max.y)], [float(bb.min.z), float(bb.max.z)]
        rot_tf = _xform((0, 0, 0), yaw=lyaw, pitch=lpitch, roll=lroll, scale=(scale, scale, scale))
        corners = [ue.MathLibrary.transform_location(rot_tf, ue.Vector(ix, iy, iz)) for ix in xs for iy in ys for iz in zs]
        min_x, max_x = min(float(v.x) for v in corners), max(float(v.x) for v in corners)
        min_y, max_y = min(float(v.y) for v in corners), max(float(v.y) for v in corners)
        min_z, max_z = min(float(v.z) for v in corners), max(float(v.z) for v in corners)
        ox = lx - 0.5 * (min_x + max_x)
        oy = ly - 0.5 * (min_y + max_y)
        oz = (lz - max_z) if anchor == "top" else (lz - min_z)
        local = _xform((ox, oy, oz), yaw=lyaw, pitch=lpitch, roll=lroll, scale=(scale, scale, scale))
        add_mesh("RackGarment", mesh_path, _compose(local, rack_e_tf), solid=False, cast_shadow=False, draw_dist=2800.0)

    # R3: 4 FULL-SCALE 1:1 Village NPC hung garments suspended directly on widened 236 cm CoatRod (Z=174.0 cm)!
    # Mesh origin Z=0 is the exact brass hook center on the rod; local front is +Y -> lyaw~180 faces -Y (out into showroom!),
    # with 5.5-8.7 cm clean air gaps between bays (ZERO shrinking, ZERO sleeve overlap, ZERO wall clip!).
    for gmesh, lx, lyaw in (
        (D_SMITH_HUNG, -81.0, 178.0),
        (D_BAKER_HUNG, -27.0, 182.0),
        (D_BARD_HUNG,   27.0, 179.0),
        (D_CLERK_HUNG,  80.0, 181.0),
    ):
        add_mesh("RackGarment", gmesh, _compose(_xform((lx, 0.0, 174.0), yaw=lyaw), rack_e_tf),
                 solid=False, cast_shadow=True, draw_dist=3200.0)
    # Upper Hat & Helmet shelf (widened R3 HatShelf Z=198.0!)
    place_on_rack(G_STEEL_ARMET,  -82.0, 0.0, 198.0, lyaw=180.0, scale=0.96)
    place_on_rack(G_BM_HAT,       -28.0, 0.0, 198.0, lyaw=180.0, scale=0.88)
    place_on_rack(G_FIELD_HAT,     28.0, 0.0, 198.0, lyaw=172.0, scale=0.98)
    place_on_rack(G_ST6_BERET,     82.0, 0.0, 198.0, lyaw=188.0, scale=1.05)
    # Lower Boot shelf (Z=16.0, spread cleanly across widened 236 cm boot slats!)
    place_on_rack(G_LEATHER_BOOTS,-80.0, 0.0,  16.0, lyaw=180.0, scale=0.92)
    place_on_rack(G_ARMOR_BOOTS,  -26.0, 0.0,  16.0, lyaw=180.0, scale=0.92)
    place_on_rack(G_BOOTS,         26.0, 0.0,  16.0, lyaw=180.0, scale=0.92)
    place_on_rack(G_TS01_BOOTS,    80.0, 0.0,  16.0, lyaw=180.0, scale=0.94)

    # E. 1F Master Tailor Counter (+110, 610): Belts, Gloves & Folded Trousers (clear of glass vitrine X=6..66 & candlestick 196!)
    # Countertop Z=94.0 (leather mat at X=+70..+158) — 3 distinct well-spaced glove pairs with clean breathing room!
    add_grounded("CounterGear", G_GLOVE_STEEL,  86.0, 600.0, 94.6, yaw=15.0,  scale=0.90)
    add_grounded("CounterGear", G_GLOVE_BLK,   118.0, 601.0, 94.6, yaw=-10.0, scale=0.90)
    add_grounded("CounterGear", G_GLOVE_FING,  150.0, 602.0, 94.6, yaw=20.0,  scale=0.90)
    # Front Mid Cubby Shelf (Z=52.0, Left Bay X=8..106, Right Bay X=114..212 -> 100% clear of divider X=108..112!)
    add_grounded("CounterGear", G_BELT_MELEE,   46.0, 590.0, 52.0, yaw=180.0, scale=0.84)
    add_grounded("CounterGear", G_BM_GLOVE,     88.0, 590.0, 52.0, yaw=165.0, scale=0.94)
    add_grounded("CounterGear", G_BELT_TACT,   148.0, 590.0, 52.0, yaw=180.0, scale=0.84)
    add_grounded("CounterGear", G_TS01_GLOVES, 192.0, 590.0, 52.0, yaw=195.0, scale=0.94)
    # Front Bottom Cubby Shelf (Z=14.0, Y=581..603) — neatly folded trousers
    add_grounded("CounterGear", G_JEANS,        56.0, 589.0, 14.0, yaw=90.0,  scale=0.68)
    add_grounded("CounterGear", G_CARGO,       158.0, 589.0, 14.0, yaw=90.0,  scale=0.68)

    # F. 2F Modern Tactical & Expedition Gear Showcase (Z=370.0) — Tactical Stand facing salon & mirror cleanly!
    stand_2f_tf = _xform((-205.0, 195.0, 370.0), yaw=135.0)
    place_on_stand(stand_2f_tf, G_TS01_BOOTS,   0.0, -4.0,  24.0, lyaw=180.0, scale=1.00)
    place_on_stand(stand_2f_tf, G_TS01_SHIRT,   0.0,  2.0, 102.0, lyaw=0.0,   lroll=90.0, scale=0.96, shadow=True)
    place_on_stand(stand_2f_tf, G_TS01_HELMET,  0.0,  2.0, 154.0, lyaw=180.0, scale=1.02, shadow=True)
    place_on_stand(stand_2f_tf, G_TS01_GLOVES, 28.0, -16.0, 24.0, lyaw=165.0, scale=0.95)
    # Folded tactical trousers neatly displayed flat atop 2F Master Drafting Desk (Z=448.0)
    add_grounded("AtelierGear", G_TS01_PANTS,   288.0, 255.0, 448.0, yaw=82.0,  scale=0.82, cast_shadow=False)
    # Expedition Backpacks (front pouches facing East +X into 2F salon!) & Flat-Laid Quiver Belt on West DisplayCabinet (-384, 780, top Z=462.0!)
    add_grounded("AtelierGear", G_PACK_SPEC,   -384.0, 728.0, 462.0, yaw=82.0,  scale=0.82, cast_shadow=True)
    add_grounded("AtelierGear", G_PACK_FAR,    -384.0, 792.0, 462.0, yaw=98.0,  scale=0.80, cast_shadow=True)
    add_grounded("AtelierGear", G_BELT_QUIVER, -384.0, 845.0, 462.0, yaw=90.0,  pitch=90.0, scale=0.78, cast_shadow=False)

    # ==================== 5. COMMIT MESH COMPONENTS (ISM WITH SMC FALLBACK) ====================
    ordinary_meshes = {}

    def fit_comp(key, cls, mesh, pose, solid, cast_shadow, draw_dist):
        c = component(key, cls)
        c.set_mobility(ue.ComponentMobility.STATIC)
        c.set_relative_transform(pose, False, True)
        c.set_static_mesh(mesh)
        tags = [RESTORED, GROUP + key]
        if solid:
            tags.extend([SOLID, "HillsStaticSupport"])
        c.component_tags = tags
        c.set_collision_profile_name("BlockAll" if solid else "NoCollision")
        c.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
        c.set_editor_property("receives_decals", False)
        c.set_editor_property("generate_overlap_events", False)
        c.set_cast_shadow(cast_shadow)
        if draw_dist > 0.0:
            c.set_editor_property("ld_max_draw_distance", draw_dist)
        return c

    for (path, solid, cast_shadow, draw_dist), poses in groups.items():
        mesh = meshes[path]
        finishes = [slot.material_interface for slot in mesh.static_materials]
        if not finishes or not all(finishes):
            raise RuntimeError(f"Missing material on {path}")
        key = f"{RESTORED}.{path.rsplit('/', 1)[-1]}.{'S' if solid else 'A'}.{'Sh' if cast_shadow else 'Ns'}.D{int(draw_dist)}"
        ism_ok = all(
            mat.get_base_material().get_editor_property("used_with_instanced_static_meshes")
            for mat in finishes
        )
        if ism_ok and len(poses) > 1:
            c = fit_comp(key, ue.InstancedStaticMeshComponent, mesh, _xform((0, 0, 0)), solid, cast_shadow, draw_dist)
            c.clear_instances()
            c.add_instances(poses, False, False, False)
            if draw_dist > 0.0:
                c.set_editor_property("instance_end_cull_distance", int(draw_dist))
        else:
            for i, pose in enumerate(poses):
                fit_comp(f"{key}.{i}", ue.StaticMeshComponent, mesh, pose, solid, cast_shadow, draw_dist)
            if len(poses) > 1:
                ordinary_meshes[path] = len(poses)

    # ==================== 5B. STANDALONE LIVE OPTICAL FITTING MIRROR + CLAMPED PORTICO LANTERN ====================
    # UTavernMirrorReflectionComponent requires a non-instanced StaticMeshComponent tagged VillageTailorShop.LiveMirror!
    mirror_mesh = asset(f"{FIXT}/SM_TailorShop_FittingMirror")
    mc = component("LiveMirror.FittingMirror", ue.StaticMeshComponent)
    mc.set_mobility(ue.ComponentMobility.STATIC)
    mc.set_static_mesh(mirror_mesh)
    mc.set_relative_transform(_xform((-356.0, 580.0, 370.0), yaw=90.0), False, True)
    mc.component_tags = [RESTORED, SOLID, "VillageTailorShop.LiveMirror", f"{GROUP}LiveMirror.FittingMirror"]
    mc.set_collision_profile_name("BlockAll")
    mc.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
    mc.set_cast_shadow(True)
    mc.set_editor_property("receives_decals", False)
    mc.set_editor_property("generate_overlap_events", False)
    roles["FittingMirror"] += 1

    lantern_mesh = asset(NORMANDY_LANTERN)
    lantern_mat = require(PORTICO_LANTERN_MAT)
    lbb = lantern_mesh.get_bounding_box()
    l_sc = 0.88
    l_ox = 0.0 - 0.5 * (float(lbb.min.x) + float(lbb.max.x)) * l_sc
    l_oy = -56.0 - 0.5 * (float(lbb.min.y) + float(lbb.max.y)) * l_sc
    l_oz = 272.0 - float(lbb.min.z) * l_sc
    lc_comp = component("PorticoLantern.Clamped", ue.StaticMeshComponent)
    lc_comp.set_mobility(ue.ComponentMobility.STATIC)
    lc_comp.set_static_mesh(lantern_mesh)
    lc_comp.set_material(0, lantern_mat)
    lc_comp.set_relative_transform(_xform((l_ox, l_oy, l_oz), scale=(l_sc, l_sc, l_sc)), False, True)
    lc_comp.component_tags = [RESTORED, f"{GROUP}PorticoLantern.Clamped"]
    lc_comp.set_collision_profile_name("NoCollision")
    lc_comp.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
    lc_comp.set_cast_shadow(False)
    lc_comp.set_editor_property("receives_decals", False)
    lc_comp.set_editor_property("generate_overlap_events", False)
    lc_comp.set_editor_property("ld_max_draw_distance", 3600.0)
    roles["PorticoLantern"] += 1

    # ==================== 6. APPROVED CANDLE MICRO-FLAMES (WitchHutR6 material!) ====================
    flame_mesh = asset(ENGINE_PLANE)
    flame_mat = require(WHR6_CANDLE_FLAME_MAT)
    for fi, (wx, wy, wz, fsc) in enumerate(candlestick_wicks):
        for qi, qyaw in enumerate((0.0, 90.0)):
            fc = component(f"CandleFlame.{fi:02d}.{qi}", ue.StaticMeshComponent)
            fc.set_mobility(ue.ComponentMobility.STATIC)
            fc.set_static_mesh(flame_mesh)
            fc.set_material(0, flame_mat)
            fc.set_relative_transform(
                _xform((wx, wy, wz), yaw=qyaw, pitch=0.0, roll=90.0, scale=(0.032 * fsc, 0.048 * fsc, 0.032 * fsc)),
                False,
                True,
            )
            fc.component_tags = [RESTORED, f"{GROUP}CandleFlame.{fi:02d}.{qi}"]
            fc.set_collision_profile_name("NoCollision")
            fc.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
            fc.set_cast_shadow(False)
            fc.set_editor_property("receives_decals", False)
            fc.set_editor_property("generate_overlap_events", False)
            fc.set_editor_property("ld_max_draw_distance", 2200.0)

    # ==================== 7. R2 CALIBRATED UE5-LIGHTING-WORKFLOW RIG (BENCHMARKED TO BAKERY R2 & HERBALIST R2!) ====================
    # Fixes R1 lighting inversion (R1 had chandeliers at 1.25 vs omni bounce fill at 2.35!).
    # R2: Hero chandeliers drive sculpted warm downward focal pools (I=4.15..4.35, k=6.5, IES_PendantCone, pitch=-90 deg),
    # subordinate room bounce fills (I=1.45..1.55, k=5.5, Spec=0.05) preserve deep shadow contrast,
    # plus 2 Storefront Bay warm accent pools + 1 Portico Entrance Lantern for rich nighttime exterior glow!
    ies_cone = require(IES_PENDANT)
    warm_gold = ue.LinearColor(1.00, 0.85, 0.64, 1.0)
    warm_salon = ue.LinearColor(1.00, 0.86, 0.66, 1.0)
    soft_bounce = ue.LinearColor(0.96, 0.86, 0.72, 1.0)
    warm_display = ue.LinearColor(1.00, 0.84, 0.60, 1.0)
    lantern_warm = ue.LinearColor(1.00, 0.80, 0.54, 1.0)

    lights_spec = [
        # 4 Hero Chandeliers (IES_PendantCone downward pools, matching Bakery R2 / Herbalist R2!)
        dict(name="Chandelier1F_North", loc=(  0.0, 248.0, 268.0), intensity=4.35, falloff=6.5, radius=1050.0,
             src=26.0, soft=48.0, inv_exp=0.78, spec=0.22, color=warm_gold, ies=ies_cone, max_draw=2600.0, fade=550.0, no_ies=False),
        dict(name="Chandelier1F_South", loc=( 20.0, 625.0, 268.0), intensity=4.25, falloff=6.5, radius=1050.0,
             src=26.0, soft=48.0, inv_exp=0.78, spec=0.22, color=warm_gold, ies=ies_cone, max_draw=2600.0, fade=550.0, no_ies=False),
        dict(name="Chandelier2F_North", loc=(  0.0, 255.0, 608.0), intensity=4.15, falloff=6.5, radius=1050.0,
             src=26.0, soft=48.0, inv_exp=0.78, spec=0.20, color=warm_salon, ies=ies_cone, max_draw=2600.0, fade=550.0, no_ies=False),
        dict(name="Chandelier2F_South", loc=(  0.0, 480.0, 608.0), intensity=4.10, falloff=6.5, radius=1050.0,
             src=26.0, soft=48.0, inv_exp=0.78, spec=0.20, color=warm_salon, ies=ies_cone, max_draw=2600.0, fade=550.0, no_ies=False),
        # 2 Subordinate Soft Bounce Fills (lifts dark walnut grain without flattening contrast!)
        dict(name="Room1F_FillBounce",  loc=(-15.0, 420.0, 210.0), intensity=2.10, falloff=5.5, radius=1020.0,
             src=95.0, soft=115.0, inv_exp=0.80, spec=0.05, color=soft_bounce, ies=None, max_draw=2400.0, fade=500.0, no_ies=True),
        dict(name="Room2F_FillBounce",  loc=(-20.0, 380.0, 535.0), intensity=1.75, falloff=5.5, radius=980.0,
             src=95.0, soft=115.0, inv_exp=0.80, spec=0.05, color=soft_bounce, ies=None, max_draw=2400.0, fade=500.0, no_ies=True),
        # 2 Dedicated Warm Craft/Salon Accent Pools (illuminates SW Stone Workbench Alcove & 2F Velvet Fitting Pavilion!)
        dict(name="Workbench1F_Alcove", loc=(-245.0, 690.0, 232.0), intensity=2.40, falloff=6.5, radius=740.0,
             src=42.0, soft=68.0, inv_exp=0.78, spec=0.12, color=warm_gold, ies=None, max_draw=2400.0, fade=500.0, no_ies=True),
        dict(name="Fitting2F_Alcove",   loc=(-245.0, 560.0, 565.0), intensity=2.35, falloff=6.8, radius=680.0,
             src=36.0, soft=58.0, inv_exp=0.78, spec=0.14, color=warm_salon, ies=None, max_draw=2400.0, fade=500.0, no_ies=True),
        # 2 Storefront Display Window Warm Accent Pools (shifted forward to Y=46 to warm-sculpt front of 1:1 Bard & Claret Couture!)
        dict(name="Storefront_West",    loc=(-265.0,  46.0, 226.0), intensity=2.45, falloff=6.8, radius=540.0,
             src=24.0, soft=42.0, inv_exp=0.78, spec=0.16, color=warm_display, ies=None, max_draw=2400.0, fade=500.0, no_ies=True),
        dict(name="Storefront_East",    loc=( 265.0,  46.0, 226.0), intensity=2.45, falloff=6.8, radius=540.0,
             src=24.0, soft=42.0, inv_exp=0.78, spec=0.16, color=warm_display, ies=None, max_draw=2400.0, fade=500.0, no_ies=True),
        dict(name="Portico_Lantern",    loc=(   0.0, -56.0, 276.0), intensity=1.15, falloff=7.2, radius=520.0,
             src=28.0, soft=46.0, inv_exp=0.62, spec=0.06, color=lantern_warm, ies=None, max_draw=2600.0, fade=550.0, no_ies=True),
    ]
    for sp in lights_spec:
        lp = component(f"Lamp.{sp['name']}", ue.PointLightComponent)
        tags_l = [RESTORED, f"{GROUP}Lamp.{sp['name']}", "VillageInterior.AuthoredSoft"]
        if sp["no_ies"]:
            tags_l.append("VillageInterior.NoIES")
        lp.component_tags = tags_l
        lp.set_mobility(ue.ComponentMobility.MOVABLE)
        rot = ue.Rotator(pitch=-90.0, yaw=0.0, roll=0.0) if sp["ies"] else ue.Rotator(pitch=0.0, yaw=0.0, roll=0.0)
        lp.set_relative_location_and_rotation(ue.Vector(*sp["loc"]), rot, False, True)
        lp.set_use_inverse_squared_falloff(False)
        lp.set_intensity_units(ue.LightUnits.UNITLESS)
        lp.set_intensity(sp["intensity"])
        lp.set_light_falloff_exponent(sp["falloff"])
        lp.set_attenuation_radius(sp["radius"])
        lp.set_source_radius(sp["src"])
        lp.set_soft_source_radius(sp["soft"])
        lp.set_source_length(0.0)
        lp.set_inverse_exposure_blend(sp["inv_exp"])
        lp.set_specular_scale(sp["spec"])
        lp.set_use_temperature(False)
        lp.set_light_color(sp["color"])
        lp.set_cast_shadows(False)
        lp.set_volumetric_scattering_intensity(0.0)
        lp.set_max_draw_distance(sp["max_draw"])
        lp.set_max_distance_fade_range(sp["fade"])
        if sp["ies"]:
            lp.set_ies_texture(sp["ies"])
            lp.set_editor_property("use_ies_brightness", False)
        else:
            lp.set_ies_texture(None)

    # ==================== 8. INTERACTIVE WINDOWS + ROAD FOLIAGE CLEAR + ZERO-ZOMBIE CLEANUP + DAYLIGHT VOLUME ====================
    window_count = install_windows(actors, site, current)
    foliage_pruned, foliage_pruned_details = clear_road_and_plot_foliage(current)

    retired_count = 0
    for comp_any in list(site.get_components_by_class(ue.SceneComponent)):
        if comp_any == site.root_component or comp_any in kept_comps:
            continue
        comp_any.modify()
        comp_any.component_tags = []
        comp_any.set_visibility(False)
        comp_any.set_hidden_in_game(True)
        if isinstance(comp_any, ue.InstancedStaticMeshComponent):
            comp_any.clear_instances()
        if isinstance(comp_any, ue.StaticMeshComponent):
            comp_any.set_static_mesh(None)
            comp_any.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
        retired_count += 1

    room = next((a for a in current if a.get_actor_label().startswith("Village_InteriorVision_08_")), None)
    if room:
        room.modify()
        room.set_actor_label("Village_InteriorVision_08_服装店")
        room.set_actor_transform(site.get_actor_transform(), False, True)
        room.set_editor_property("room_minimum", ue.Vector(-416.0, 24.0, 0.0))
        room.set_editor_property("room_maximum", ue.Vector(416.0, 896.0, 720.0))
        # Calibrated to match Herbalist R2 & Bakery R2 exact filmic contrast targets!
        apply_daylight(room, {
            **RESIDENTIAL_DAYLIGHT,
            "exposure_compensation": 0.88,
            "additional_dark_adaptation_stops": 3.2,
            "entrance_transition_cm": 75.0,
            "shadow_contrast": 0.45,
            "highlight_contrast": 0.65,
        })

    # ==================== 9. STRICT PRE-SAVE AUTOMATED AUDIT GATE ====================
    # Verifies all 8 AVillageTailorClerk patrol stops, SW AHillsTailorWorkshop bay, Ruin integrity & light caps!
    audit_errors = []
    solid_1f = []
    ruin_instances = 0
    lights_checked = 0
    for comp in site.get_components_by_class(ue.SceneComponent):
        tags = set(map(str, comp.component_tags))
        if RUIN in tags and isinstance(comp, ue.InstancedStaticMeshComponent):
            ruin_instances += int(comp.get_instance_count())
        if isinstance(comp, ue.StaticMeshComponent) and RESTORED in tags and SOLID in tags:
            sm = comp.static_mesh
            if not sm:
                continue
            mname = sm.get_name()
            if mname.startswith("SM_TailorShop_") and mname in (
                "SM_TailorShop_Shell", "SM_TailorShop_Floors", "SM_TailorShop_Roof", "SM_TailorShop_Stair", "SM_TailorShop_Joinery"
            ):
                continue
            bb = sm.get_bounding_box()
            tfs = [comp.get_instance_transform(i, False) for i in range(int(comp.get_instance_count()))] if isinstance(comp, ue.InstancedStaticMeshComponent) else [
                ue.Transform(location=comp.get_editor_property("relative_location"),
                             rotation=comp.get_editor_property("relative_rotation"),
                             scale=comp.get_editor_property("relative_scale3d"))
            ]
            for itf in tfs:
                pts = [ue.MathLibrary.transform_location(itf, ue.Vector(x, y, z))
                       for x in (bb.min.x, bb.max.x) for y in (bb.min.y, bb.max.y) for z in (bb.min.z, bb.max.z)]
                lo = [min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)]
                hi = [max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)]
                if lo[2] < 190.0 and hi[2] > 5.0:
                    solid_1f.append((mname, lo, hi))
        elif isinstance(comp, ue.PointLightComponent) and RESTORED in tags:
            lights_checked += 1
            if comp.intensity > 4.6:
                audit_errors.append(f"Light {comp.get_name()} intensity {comp.intensity:.2f} > 4.6")
            if comp.use_inverse_squared_falloff:
                audit_errors.append(f"Light {comp.get_name()} InvSq=True")
            if comp.light_falloff_exponent < 5.4:
                audit_errors.append(f"Light {comp.get_name()} falloff {comp.light_falloff_exponent:.2f} < 5.5")
            if comp.cast_shadows:
                audit_errors.append(f"Light {comp.get_name()} cast_shadows=True")

    # Verify all 8 AVillageTailorClerk stops (VillageTailorClerk.cpp exact coordinates, r >= 34 cm!)
    clerk_stops = [
        ("Stop0_Counter",    ( 108.0, 705.0)),
        ("Stop1_StaffAisle", ( -65.0, 700.0)),
        ("Stop2_Greeting",   (   0.0, 445.0)),
        ("Stop3_BoltRack",   (-292.0, 235.0)),
        ("Stop4_Patterns",   (-315.0, 448.0)),
        ("Stop5_Garments",   ( 285.0, 245.0)),
        ("Stop6_Workbench",  (-235.0, 595.0)),
        ("Stop7_CounterFrt", ( 108.0, 492.0)),
    ]
    for sname, (nx, ny) in clerk_stops:
        for mname, lo, hi in solid_1f:
            cx = max(lo[0], min(nx, hi[0]))
            cy = max(lo[1], min(ny, hi[1]))
            dist = math.hypot(nx - cx, ny - cy)
            if dist < 34.0:
                audit_errors.append(f"Clerk {sname} ({nx},{ny}) collides with {mname} (dist={dist:.1f} cm < 34)")

    # Verify SW AHillsTailorWorkshop bay (-268, 756) clear of solid 1F fixtures
    wb_lo, wb_hi = [-398.0, 670.0, 0.0], [-138.0, 865.0, 175.0]
    for mname, lo, hi in solid_1f:
        if (lo[0] < wb_hi[0] and hi[0] > wb_lo[0]
                and lo[1] < wb_hi[1] and hi[1] > wb_lo[1]
                and lo[2] < wb_hi[2] and hi[2] > wb_lo[2]):
            audit_errors.append(f"SW Workbench bay overlaps {mname}: {lo}..{hi}")

    # Verify front central entry axis (local X in [-115..+115], Y in [-420..0]) is 100% clear of solid exterior props
    for mname, lo, hi in solid_1f:
        if lo[0] < 115.0 and hi[0] > -115.0 and lo[1] < 0.0 and hi[1] > -420.0:
            audit_errors.append(f"Front entry walkway blocked by solid {mname}: {lo}..{hi}")

    if ruin_instances < 90:
        audit_errors.append(f"Expected >= 90 Ruin instances preserved, found {ruin_instances}")

    if audit_errors:
        raise RuntimeError("TailorShop R2 pre-save audit FAILED:\n  " + "\n  ".join(audit_errors))

    return {
        "plot": "08",
        "site_label": site.get_actor_label(),
        "origin_cm": list(SHOP_ORIGIN),
        "yaw_deg": SHOP_YAW,
        "transferred_ruin_instances": transferred_ruin,
        "preserved_ruin_instances": ruin_instances,
        "zombie_components_neutralized": retired_count,
        "interactive_windows": window_count,
        "road_foliage_pruned": foliage_pruned,
        "road_foliage_pruned_details": foliage_pruned_details,
        "interior_lights": lights_checked,
        "clerk_stops_verified": len(clerk_stops),
        "audit_status": "PASS",
        "workbench_local_cm": [-268.0, 756.0, 0.0],
        "workbench_local_yaw_deg": 180.0,
        "roles": dict(roles),
        "ordinary_mesh_fallbacks": ordinary_meshes,
    }
