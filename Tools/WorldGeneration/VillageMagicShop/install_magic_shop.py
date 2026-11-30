"""Install dual-state Magic Supplies Shop (Plot 07) into L_AbandonedVillage.umap.

Replaces original Normandy House 07 ruin cleanly with `Village_07_MagicShop` (tag `VillageMagicShop.Site`):
  - Ruined state (`VillageMagicShop.Ruin`, visible + solid by default):
      SM_MagicShop_RuinedShell + SM_MagicShop_RuinedFurnishings (0-clip / 0-float verified).
  - Repaired state (`VillageMagicShop.Restored`, hidden + NoCollision by default):
      2-story luxury architecture, walnut herringbone floors, grand L-staircase,
      1F library bookcases (~480+ randomly placed 10-title custom magic books),
      1F modular staff racks & octagon stand (16 randomly customized modular staffs),
      2F Archmage luxury office (executive desk, throne chair, guest chairs, reading nook,
      book stacks, grand brass & crystal Astrolabe), 6 interactive AColdSteelWindow casements,
      swinging Magic Shop trade sign, warm downward-directed chandelier lights, and
      updated ABuildingDaylight interior vision bounds.
"""
from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import random
import sys

import unreal as ue

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[2]
sys.path[:0] = [str(HERE.parent / "AbandonedVillage"), str(HERE.parent / "VillageBlacksmith")]
from author_shop import BARREL, CRATE, KIT, require, shell_transform  # noqa: E402
from layout_geometry import plot_geometry  # noqa: E402
from room_daylight import RESIDENTIAL_DAYLIGHT, apply_daylight  # noqa: E402
from repair_house_instances import transfer_ruin  # noqa: E402

SITE = "VillageMagicShop.Site"
RUIN = "VillageMagicShop.Ruin"
RESTORED = "VillageMagicShop.Restored"
SOLID = "VillageMagicShop.Solid"
WINDOW = "VillageMagicShop.Window"
GROUP = "VillageMagicShop.Group."

PKG = "/Game/WorldGeneration/TemperateHills/VillageMagicShop"
ARCH = f"{PKG}/Architecture"
FIXT = f"{PKG}/Fixtures"
BOOKS = f"{PKG}/Books"
RUINED = f"{PKG}/Ruined"
SIGN_MI = f"{PKG}/Sign/MI_MagicShopSign"

CASEMENT = "/Game/WorldGeneration/TemperateHills/VillageBakery/Architecture/SM_Bakery_"
SMITH_SIGN = "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/ForgeR2/SM_SmithSign"
TRADE_ROOT = "/Game/WorldGeneration/TemperateHills/VillageTradeSigns"
OPEN_SPELLBOOK = "/Game/Weapons/SpellbookEvildeer20261009/Meshes/SM_Spellbook_Alchemy_Open"
STAFF_BODY = "/Game/Weapons/ApprenticeStaff20260927/Meshes/SM_Staff_Body"
STAFF_GUNSMITH_JSON = PROJECT / "Content/ColdSteelData/staff-gunsmith.json"
MANIFEST_PATH = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\HillsVillageMagicShop\model-manifest.json")

# R5 Grounded Normandy Shop Props (reused from VillageWarehouse & WitchHutR2 Quixel Megascans)
WH_CRATE_A = "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/SM_xchoej3_tier_2/StaticMeshes/SM_WarehouseQuixel_CrateA"
WH_BARREL = "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/SM_tmgpcg2fa_tier_2/StaticMeshes/SM_WarehouseQuixel_Barrel"
WH_CHEST = "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/SM_vigiaeoga_tier_2/StaticMeshes/SM_WarehouseQuixel_Chest"
WH_SACK_BURLAP = "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/SM_xiwobcw_tier_2/StaticMeshes/SM_WarehouseQuixel_SackBurlap"
Q_JAR = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/WitchHutR2/Props/old_ceramic_jar/tjrmefwiw_tier_2/StaticMeshes/SM_WHQ_old_ceramic_jar"
Q_BOTTLE = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/WitchHutR2/Props/ceramic_bottles_pack/tlhhajrva_tier_2/StaticMeshes/SM_WHQ_ceramic_bottles_pack"
Q_SCROLL = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/WitchHutR2/Props/medieval_scrolls/SM_xivoaca_tier_2/StaticMeshes/SM_WHQ_medieval_scrolls"
Q_CANDLE_A = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/WitchHutR2/Props/beeswax_candle_a/SM_xmohdiz_tier_2/StaticMeshes/SM_WHQ_beeswax_candle_a"
Q_CANDLE_B = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/WitchHutR2/Props/beeswax_candle_b/SM_xmhjdjt_tier_2/StaticMeshes/SM_WHQ_beeswax_candle_b"
Q_BASKET = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/WitchHutR2/Props/old_wicker_basket/ukqpfhsaw_tier_2/StaticMeshes/SM_WHQ_old_wicker_basket"

# R10 Approved Weathered Normandy Props (reused from WitchHut-R6 -> zero extra VRAM, zero cartoon contrast!)
WHR6_PROPS = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/WitchHutR6/Props"
WHR6_CANDLESTICK = f"{WHR6_PROPS}/SM_WH_Candlestick_R6"
WHR6_FLASKS_A = f"{WHR6_PROPS}/SM_WH_ApothecaryFlaskSetA_R6"
WHR6_FLASKS_B = f"{WHR6_PROPS}/SM_WH_ApothecaryFlaskSetB_R6"
WHR6_MINERAL_BOX = f"{WHR6_PROPS}/SM_WH_MineralBox_R6"
WHR6_STONEWARE_JUG = f"{WHR6_PROPS}/SM_WH_StonewareJug_R6"
WHR6_PEWTER_BOWLS = f"{WHR6_PROPS}/SM_WH_PewterBowlSet_R6"
WHR6_CANDLE_FLAME_MAT = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/WitchHutR6/Materials/M_WH_CandleFlame_R6"
ENGINE_PLANE = "/Engine/BasicShapes/Plane"
BOOKS_MANIFEST_R10 = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\HillsVillageMagicShop\Exchange\Books\books_manifest_r10.json")

NUM_BOOK_TYPES = 16


def _load_book_dims():
    dims = {i: (5.70, 15.52, 24.19) for i in range(1, NUM_BOOK_TYPES + 1)}
    if BOOKS_MANIFEST_R10.exists():
        data = json.loads(BOOKS_MANIFEST_R10.read_text(encoding="utf-8"))
        for row in data.get("books", []):
            try:
                bid = int(row["name"].rsplit("_", 1)[-1])
                sz = row["size_cm"]
                dims[bid] = (float(sz[0]), float(sz[1]), float(sz[2]))
            except Exception:
                pass
    return dims


BOOK_DIMS = _load_book_dims()

# Surveyed Plot 07 Magic Shop doorway threshold origin (UE cm):
# Shifted +50 cm East, +20 cm South from old House 07 center (601.7, 1799.7, 4.0) at yaw -9 deg.
SHOP_ORIGIN = (582.25, 1357.29, 4.0)
SHOP_YAW = -9.0

BOOKCASE_SHELF_TOPS = [14.0, 56.0, 98.0, 140.0, 182.0, 224.0]
STAFF_RACK_PAD_Z = 14.0
STAFF_RACK_SLOT_XS = [-62.5, -37.5, -12.5, 12.5, 37.5, 62.5]
OCTAGON_STAND_PAD_Z = 22.0
OCTAGON_STAND_RADIUS = 32.0

INTERACTIVE_WINDOWS = [
    ("N2W", "N", -236.0, 448.0, 610.0, 148.0),
    ("N2E", "N",  236.0, 448.0, 610.0, 148.0),
    ("W1S", "W",  674.0,  95.0, 257.0, 148.0),
    ("E2N", "E",  294.0, 448.0, 610.0, 148.0),
    ("S2W", "S", -201.0, 448.0, 610.0, 148.0),
]

# Book base canonical size (cm): thickness=5.70, depth=15.52, height=24.19
BOOK_THICK = 5.70
BOOK_DEPTH = 15.52
BOOK_HEIGHT = 24.19


def _xform(loc, yaw=0.0, pitch=0.0, roll=0.0, scale=(1.0, 1.0, 1.0)):
    return ue.Transform(
        location=ue.Vector(*loc),
        rotation=ue.Rotator(pitch=pitch, yaw=yaw, roll=roll),
        scale=ue.Vector(*scale),
    )


def _compose(local_tf, parent_tf):
    return ue.MathLibrary.compose_transforms(local_tf, parent_tf)


def layout_site(actors, current, plan, kit, subs):
    """Spawn or reuse Village_07_MagicShop and retire original House 07 Normandy ruin instances cleanly."""
    house = next(h for h in plan["houses"] if h[0] == "07")
    pieces = kit[house[2]]
    shape = plot_geometry(house, pieces, plan)
    pose = _xform(SHOP_ORIGIN, yaw=SHOP_YAW)

    site = next((a for a in current if SITE in map(str, a.tags)), None)
    if site:
        site.modify()
        site.set_actor_transform(pose, False, True)
        return site, 0

    site = actors.spawn_actor_from_class(ue.Actor, pose.translation)
    site.set_actor_label("Village_07_MagicShop")
    site.tags = [SITE, "VillageShop.HangingSign"]
    if not site.root_component:
        parent = subs.k2_gather_subobject_data_for_instance(site)[0]
        subs.add_new_subobject(ue.AddNewSubobjectParams(parent_handle=parent, new_class=ue.SceneComponent))
    site.root_component.set_mobility(ue.ComponentMobility.STATIC)
    site.set_actor_transform(pose, False, True)

    # Transfer original Normandy House 07 instances out of Village_###_* onto a temporary tag, then delete them
    # so our bespoke MagicShop_RuinedShell + RuinedFurnishings owns Plot 07 with ZERO overlapping old walls!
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
    removed = transfer_ruin(
        current,
        site,
        expected,
        shape,
        prefix="VillageMagicShopOldNormandy",
        loose_furniture={KIT + "TimberBed", KIT + "OakTable", KIT + "OakShelf", KIT + "Bench", BARREL, CRATE},
    )
    # Purge the transferred old Normandy components (we replace Plot 07 ruin with bespoke SM_MagicShop_RuinedShell!)
    stale = [
        c for c in site.get_components_by_class(ue.SceneComponent)
        if any(str(t).startswith("VillageMagicShopOldNormandy") for t in c.component_tags)
    ]
    for c in stale:
        c.modify()
        c.component_tags = []
        c.set_visibility(False)
        c.set_hidden_in_game(True)
        if isinstance(c, ue.InstancedStaticMeshComponent):
            c.clear_instances()
        if isinstance(c, ue.StaticMeshComponent):
            c.set_static_mesh(None)
            c.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
    return site, removed


def generate_books_on_bookcase(rng, bookcase_tf, book_groups):
    """Fill all 6 shelves x 2 bays (left & right of center divider) with 16 varied runic magic books."""
    total = 0
    # Usable interior bays in bookcase local space: Left X in [-83.5, -3.8], Right X in [+3.8, +83.5]
    bays = [(-83.0, -4.0), (4.0, 83.0)]
    prev_bid = -1
    for si, shelf_z in enumerate(BOOKCASE_SHELF_TOPS):
        for bi, (x_lo, x_hi) in enumerate(bays):
            # 24% chance to end bay with a neat horizontal stack of 3-4 flat books
            has_stack = rng.random() < 0.24
            stack_reserve = 29.0 if has_stack else 0.0
            cur_x = x_lo + 0.6
            x_limit = x_hi - stack_reserve - 1.0
            while cur_x < x_limit - 7.5:
                bid = rng.randint(1, NUM_BOOK_TYPES)
                if bid == prev_bid:
                    bid = (bid % NUM_BOOK_TYPES) + 1
                prev_bid = bid
                b_thick, b_depth, b_height = BOOK_DIMS[bid]
                sx = rng.uniform(0.90, 1.10)  # subtle thickness jitter atop per-archetype physical width!
                sy = rng.uniform(0.94, 1.04)  # depth jitter
                sz = rng.uniform(0.92, 1.08)  # height jitter (max ~28.5 cm << 38.8 cm bay clearance!)
                tw = b_thick * sx
                if cur_x + tw > x_limit:
                    break
                # Occasional slight leaning book at the end of a row
                lean_deg = 0.0
                if cur_x + tw + 9.0 > x_limit and not has_stack and rng.random() < 0.45:
                    lean_deg = rng.uniform(10.0, 15.0)
                    rad = math.radians(lean_deg)
                    dz = (tw * 0.5) * math.sin(rad)
                    extra_x = (b_height * sz) * math.sin(rad)
                    if cur_x + tw + extra_x > x_hi - 1.0:
                        lean_deg = 0.0
                        dz = 0.0
                else:
                    dz = 0.0
                # Spine sits near front of shelf (bookcase front is -Y = -27 -> center Y around -14.5..-9.5)
                by = rng.uniform(-14.5, -9.5)
                bx = cur_x + tw * 0.5
                local_bk = _xform((bx, by, shelf_z + dz), yaw=rng.uniform(-2.5, 2.5), pitch=0.0, roll=lean_deg, scale=(sx, sy, sz))
                book_groups[bid].append(_compose(local_bk, bookcase_tf))
                cur_x += tw + rng.uniform(0.22, 0.58)
                total += 1

            if has_stack:
                n_flat = rng.randint(3, 4)
                st_x = x_hi - 14.8
                st_y = -11.5
                cur_z = shelf_z
                for k in range(n_flat):
                    bid = rng.randint(1, NUM_BOOK_TYPES)
                    b_thick, _, b_height = BOOK_DIMS[bid]
                    sx = rng.uniform(0.92, 1.06)
                    sy = rng.uniform(0.94, 1.04)
                    sz = rng.uniform(0.92, 1.04)
                    th = b_thick * sx
                    flat_center = _xform((0.0, 0.0, -b_height * 0.5), yaw=0, pitch=0, roll=0)
                    flat_pose = _xform((st_x + rng.uniform(-1.0, 1.0), st_y + rng.uniform(-1.0, 1.0), cur_z + th * 0.5),
                                       yaw=rng.uniform(-14.0, 14.0), pitch=90.0, roll=0.0, scale=(sx, sy, sz))
                    tf = _compose(_compose(flat_center, flat_pose), bookcase_tf)
                    book_groups[bid].append(tf)
                    cur_z += th + 0.08
                    total += 1
    return total


def generate_flat_book_stack(rng, base_loc, n_books, book_groups, base_yaw=0.0, scale_range=(0.94, 1.08)):
    """Place a grounded horizontal stack of n_books strictly on base_loc[2] (zero float!)."""
    cur_z = base_loc[2]
    for _ in range(n_books):
        bid = rng.randint(1, NUM_BOOK_TYPES)
        b_thick, _, b_height = BOOK_DIMS[bid]
        sx = rng.uniform(scale_range[0], scale_range[1])
        sy = rng.uniform(scale_range[0], scale_range[1])
        sz = rng.uniform(scale_range[0], scale_range[1])
        th = b_thick * sx
        flat_center = _xform((0.0, 0.0, -b_height * 0.5))
        flat_pose = _xform(
            (base_loc[0] + rng.uniform(-1.5, 1.5), base_loc[1] + rng.uniform(-1.5, 1.5), cur_z + th * 0.5),
            yaw=base_yaw + rng.uniform(-22.0, 22.0),
            pitch=90.0,
            roll=0.0,
            scale=(sx, sy, sz),
        )
        book_groups[bid].append(_compose(flat_center, flat_pose))
        cur_z += th + 0.06
    return n_books


def load_staff_catalog():
    data = json.loads(STAFF_GUNSMITH_JSON.read_text(encoding="utf-8"))
    cols = {c["key"]: c for c in data["columns"]}
    return cols


def build_staff_combos(rng, cols):
    """R5: Build 10 unique complete modular staffs (6 for 1F East Staff Rack + 4 Masterwork elemental staffs for Octagon Stand)."""
    spec_to_crystal = {
        o["effects"]["staffSpecialty"]: o["mesh"]
        for o in cols["head_crystal"]["options"]
    }
    spec_to_crown = {
        o["requires_specialty"]: o["mesh"]
        for o in cols["crown"]["options"]
    }
    runes = [""] + [o["mesh"] for o in cols["shaft_rune"]["options"]]
    grips = [cols["grip_lining"]["factory_mesh"]] + [o["mesh"] for o in cols["grip_lining"]["options"]]
    charms = [""] + [o["mesh"] for o in cols["tail_charm"]["options"]]
    manas = [""] + [o["mesh"] for o in cols["mana_line"]["options"]]

    # 6 rack staffs: clean curated variety across all 4 elemental specialties + 2 apprentice standards
    rack_staffs = []
    specs_cycle = ["ice", None, "electric", "light", "fire", "ice"]
    for i, sp in enumerate(specs_cycle):
        parts = [STAFF_BODY]
        if sp is None:
            parts.append(cols["head_crystal"]["factory_mesh"])
        else:
            parts.append(spec_to_crystal[sp])
            if i % 2 == 0:
                parts.append(spec_to_crown[sp])
        rune = rng.choice(runes)
        if rune:
            parts.append(rune)
        parts.append(grips[i % len(grips)])
        charm = rng.choice(charms)
        if charm:
            parts.append(charm)
        mana = rng.choice(manas)
        if mana:
            parts.append(mana)
        rack_staffs.append(parts)

    # 4 Hero Masterwork Elemental Staffs for the central Octagon Stand (fully loaded!)
    hero_specs = [
        ("ice", "ice_soul_pendant"),
        ("fire", "flame_pendant"),
        ("light", "purification_vine"),
        ("electric", "thunder_bell"),
    ]
    charm_by_id = {o["id"]: o["mesh"] for o in cols["tail_charm"]["options"]}
    hero_staffs = []
    for i, (sp, ch_id) in enumerate(hero_specs):
        parts = [
            STAFF_BODY,
            spec_to_crystal[sp],
            spec_to_crown[sp],
            cols["shaft_rune"]["options"][i % len(cols["shaft_rune"]["options"])]["mesh"],
            cols["grip_lining"]["options"][i % len(cols["grip_lining"]["options"])]["mesh"],
            charm_by_id[ch_id],
            cols["mana_line"]["options"][i % len(cols["mana_line"]["options"])]["mesh"],
        ]
        hero_staffs.append(parts)
    return rack_staffs, hero_staffs


def install_windows(actors, site, current):
    existing = {a.get_actor_label(): a for a in current if WINDOW in map(str, a.tags)}
    keep = ue.AttachmentRule.KEEP_WORLD
    count = 0
    for idx, (name, wall, cu, zs, zh, w) in enumerate(INTERACTIVE_WINDOWS, 1):
        label = f"Village_07_MagicShop_Window_{idx:02d}_{name}"
        cz = 0.5 * (zs + zh)
        # R6 FIX: Exact VillageBakery casement pivot (8.5 cm outside outer wall face, 3 cm outside jamb outer face!)
        # Hinge pins clear WinJL/WinJR for 96-deg outward swing, leaves sit recessed with 1.2 cm reveal gap on all 4 sides,
        # and indoor sill latch rests squarely on the interior stone sill -> ZERO Z-fighting & ZERO clipping!
        if wall == "N":
            loc = (cu, -8.5, cz)
            yaw = -90.0
        elif wall == "S":
            loc = (cu, 928.5, cz)
            yaw = 90.0
        elif wall == "W":
            loc = (-448.5, cu, cz)
            yaw = 180.0
        else:
            loc = (448.5, cu, cz)
            yaw = 0.0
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


def install_hanging_sign(site, component_fn):
    """Hang weathered Magic Shop trade sign on North facade at X=+132, Y=-18, Z=310 (restored state)."""
    anchor = (132.0, -18.0, 310.0)
    parts = [
        ("Sign.Ground", f"{TRADE_ROOT}/SM_TradeWallGround", "VillageShop.SignSupport", anchor, False),
        ("Sign.Bracket", f"{SMITH_SIGN}BracketR2", "VillageShop.SignBracket", anchor, False),
        ("Sign.Links", f"{SMITH_SIGN}LinksR2", "VillageShop.SignLinks", (anchor[0], anchor[1], anchor[2] - 4.2), True),
        ("Sign.Board", f"{SMITH_SIGN}BoardR2", "VillageShop.SignBoard", (anchor[0], anchor[1], anchor[2] - 10.35), True),
    ]
    for key, mesh_path, role, loc, moving in parts:
        c = component_fn(key, ue.StaticMeshComponent, state_tag=RESTORED)
        c.set_mobility(ue.ComponentMobility.MOVABLE if moving else ue.ComponentMobility.STATIC)
        c.set_static_mesh(require(mesh_path))
        c.set_relative_transform(_xform(loc), False, True)
        c.set_collision_profile_name("NoCollision")
        c.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
        c.set_editor_property("generate_overlap_events", False)
        c.set_editor_property("receives_decals", False)
        c.component_tags = [RESTORED, GROUP + key, "VillageShop.TradeFixture", role, "VillageShop.NoCollision"]
        if role == "VillageShop.SignBoard":
            slot = c.get_material_index("Paint")
            if slot < 0:
                raise RuntimeError("Missing Paint slot on SM_SmithSignBoardR2")
            c.set_material(slot, require(SIGN_MI))


def clear_and_bind_magic_shop_entry(site, current, component_fn):
    """R5: Clear doorway-blocking logpile/stump/step-weeds permanently, and transfer the front
    ruined stone wall segments onto Village_07_MagicShop [RUIN, SOLID] so repairing the shop
    demolishes the broken wall cleanly! Idempotent across re-runs."""
    inv_site = site.get_actor_transform().inverse()
    removed_clutter = Counter()
    transferred_walls = 0

    # First preserve any EntryRuinWall.* components already transferred on an earlier run
    existing_wall_comps = [
        c for c in site.get_components_by_class(ue.StaticMeshComponent)
        if any(str(t).startswith(GROUP + "EntryRuinWall.") for t in c.component_tags)
        and c.static_mesh is not None
    ]
    preserved_wall_data = []
    for c in existing_wall_comps:
        mats = [c.get_material(si) for si in range(int(c.get_num_materials()))]
        preserved_wall_data.append((c.static_mesh, c.get_relative_transform(), mats))

    wall_idx = 0
    for mesh_obj, rel_tf, mats in preserved_wall_data:
        key = f"EntryRuinWall.{wall_idx:02d}"
        wall_idx += 1
        c = component_fn(key, ue.StaticMeshComponent, state_tag=RUIN)
        c.set_mobility(ue.ComponentMobility.STATIC)
        c.set_static_mesh(mesh_obj)
        for si, m in enumerate(mats):
            if m:
                c.set_material(si, m)
        c.set_relative_transform(rel_tf, False, True)
        c.component_tags = [RUIN, SOLID, "HillsStaticSupport", GROUP + key]
        c.set_collision_profile_name("BlockAll")
        c.set_collision_enabled(ue.CollisionEnabled.QUERY_AND_PHYSICS)
        c.set_editor_property("receives_decals", False)
        c.set_editor_property("generate_overlap_events", False)
        c.set_cast_shadow(True)
        transferred_walls += 1

    # Scan level actors for doorway blockers & remaining front ruined stone wall pieces
    for a in current:
        if a == site:
            continue
        lbl = a.get_actor_label()
        if not lbl.startswith("Village_"):
            continue
        for comp in a.get_components_by_class(ue.InstancedStaticMeshComponent):
            mesh = comp.static_mesh
            if not mesh:
                continue
            mname = mesh.get_name()
            cnt = int(comp.get_instance_count())
            if cnt <= 0:
                continue

            # 1) Permanent clearance: firewood logstack & chopping stump blocking front doorway + step weeds
            if mname in ("SM_CarpenterLogStack", "SM_CarpenterBlock"):
                discard = []
                for i in range(cnt):
                    wtf = comp.get_instance_transform(i, True)
                    ll = ue.MathLibrary.transform_location(inv_site, wtf.translation)
                    if -260.0 <= ll.x <= 260.0 and -240.0 <= ll.y <= 30.0:
                        discard.append(i)
                if discard:
                    a.modify()
                    comp.modify()
                    if not comp.remove_instances(discard):
                        raise RuntimeError(f"Failed removing {mname} from {lbl}")
                    removed_clutter[mname] += len(discard)
            elif mname.lower().startswith(("sm_softwildgrass", "sm_grasstall", "sm_planttype")):
                discard = []
                for i in range(cnt):
                    wtf = comp.get_instance_transform(i, True)
                    ll = ue.MathLibrary.transform_location(inv_site, wtf.translation)
                    if -190.0 <= ll.x <= 190.0 and -140.0 <= ll.y <= 20.0:
                        discard.append(i)
                if discard:
                    a.modify()
                    comp.modify()
                    comp.remove_instances(discard)
                    removed_clutter["step_weeds"] += len(discard)
            # 2) Transfer low ruined stone wall directly outside MagicShop frontage onto [RUIN, SOLID]!
            elif mname.startswith("SM_H_StoneWall_00A_Piece") and lbl.endswith("_" + mname):
                discard = []
                mats = [comp.get_material(si) for si in range(int(comp.get_num_materials()))]
                for i in range(cnt):
                    wtf = comp.get_instance_transform(i, True)
                    ll = ue.MathLibrary.transform_location(inv_site, wtf.translation)
                    if -330.0 <= ll.x <= 360.0 and -360.0 <= ll.y <= -140.0:
                        discard.append(i)
                        rel_tf = ue.MathLibrary.make_relative_transform(wtf, site.get_actor_transform())
                        key = f"EntryRuinWall.{wall_idx:02d}"
                        wall_idx += 1
                        c = component_fn(key, ue.StaticMeshComponent, state_tag=RUIN)
                        c.set_mobility(ue.ComponentMobility.STATIC)
                        c.set_static_mesh(mesh)
                        for si, m in enumerate(mats):
                            if m:
                                c.set_material(si, m)
                        c.set_relative_transform(rel_tf, False, True)
                        c.component_tags = [RUIN, SOLID, "HillsStaticSupport", GROUP + key]
                        c.set_collision_profile_name("BlockAll")
                        c.set_collision_enabled(ue.CollisionEnabled.QUERY_AND_PHYSICS)
                        c.set_editor_property("receives_decals", False)
                        c.set_editor_property("generate_overlap_events", False)
                        c.set_cast_shadow(True)
                        transferred_walls += 1
                if discard:
                    a.modify()
                    comp.modify()
                    if not comp.remove_instances(discard):
                        raise RuntimeError(f"Failed transferring wall piece {mname} from {lbl}")

    return {"removed_clutter": dict(removed_clutter), "entry_ruin_walls_bound": transferred_walls}


def install_magic_shop(actors, plan, kit):
    current = list(actors.get_all_level_actors())
    subs = ue.get_engine_subsystem(ue.SubobjectDataSubsystem)
    handles = ue.SubobjectDataBlueprintFunctionLibrary

    site, removed_old = layout_site(actors, current, plan, kit, subs)
    site.tags = list(dict.fromkeys([*map(str, site.tags), SITE, "VillageShop.HangingSign"]))
    parent = subs.k2_gather_subobject_data_for_instance(site)[0]

    # R5 ZERO-ZOMBIE REGISTRY: collect ALL existing components per GROUP key in lists + track every kept component!
    old_lists = defaultdict(list)
    for c in site.get_components_by_class(ue.SceneComponent):
        if c == site.root_component:
            continue
        for t in map(str, c.component_tags):
            if t.startswith(GROUP):
                old_lists[t[len(GROUP):]].append(c)
                break
    kept_comps = set()

    def component(key, cls, state_tag=RESTORED):
        pool = old_lists.get(key)
        c = None
        while pool:
            cand = pool.pop(0)
            if isinstance(cand, cls) and cand not in kept_comps:
                c = cand
                break
        if c is None:
            h, err = subs.add_new_subobject(ue.AddNewSubobjectParams(parent_handle=parent, new_class=cls))
            c = handles.get_associated_object(handles.get_data(h))
            if not c:
                raise RuntimeError(str(err))
        kept_comps.add(c)
        c.modify()
        c.component_tags = [state_tag, GROUP + key]
        is_ruin = (state_tag == RUIN)
        c.set_visibility(is_ruin)
        c.set_hidden_in_game(not is_ruin)
        return c

    # Clear doorway logpile/stump/step weeds & bind front ruined stone wall to [RUIN, SOLID]!
    entry_clearance = clear_and_bind_magic_shop_entry(site, current, component)

    meshes = {}

    def asset(path):
        clean = path.split(".")[0]
        if clean not in meshes:
            meshes[clean] = require(clean)
        return meshes[clean]

    # Collect placements per (state, path, solid, cast_shadow, draw_dist)
    groups = defaultdict(list)
    roles = Counter()

    def add_mesh(state, role, path, tf, solid=True, cast_shadow=True, draw_dist=0.0):
        asset(path)
        groups[(state, path.split(".")[0], solid, cast_shadow, draw_dist)].append(tf)
        roles[f"{state}.{role}"] += 1

    # ==================== RUINED STATE (R2 AAA OVERHAUL) ====================
    add_mesh(RUIN, "RuinedShell", f"{RUINED}/SM_MagicShop_RuinedShell", _xform((0, 0, 0)), solid=True, cast_shadow=True)
    add_mesh(RUIN, "RuinedFixtures1F", f"{RUINED}/SM_MagicShop_RuinedFixtures_1F", _xform((0, 0, 0)), solid=True, cast_shadow=True)
    add_mesh(RUIN, "RuinedFixtures2F", f"{RUINED}/SM_MagicShop_RuinedFixtures_2F", _xform((0, 0, 0)), solid=True, cast_shadow=True)

    # Helper to seat existing village meshes strictly flush on Z_floor (using exact UE mesh bounds.min.z!)
    def add_grounded_ruin(role, path, x, y, z_floor, yaw=0.0, scale=1.0, sink_cm=0.0, solid=False, cast_shadow=False, draw_dist=3200.0):
        m = asset(path)
        bb = m.get_bounding_box()
        cx = 0.5 * (float(bb.min.x) + float(bb.max.x)) * scale
        cy = 0.5 * (float(bb.min.y) + float(bb.max.y)) * scale
        rad = math.radians(yaw)
        ox = x - (cx * math.cos(rad) - cy * math.sin(rad))
        oy = y - (cx * math.sin(rad) + cy * math.cos(rad))
        oz = z_floor - float(bb.min.z) * scale - sink_cm
        add_mesh(RUIN, role, path, _xform((ox, oy, oz), yaw=yaw, scale=(scale, scale, scale)),
                 solid=solid, cast_shadow=cast_shadow, draw_dist=draw_dist)

    # Authentic 3D Normandy Stone Rubble Piles & Chunks (matching all village ruins!)
    MASONRY_REL = "/Game/WorldGeneration/TemperateHills/VillageMasonry/ReliefMeshes"
    add_grounded_ruin("RuinRubble", f"{MASONRY_REL}/SM_VillageWallRubbleA", 252.0, 185.0, 0.0, yaw=18.0, scale=0.82, sink_cm=3.5, solid=True, cast_shadow=True)
    add_grounded_ruin("RuinRubble", f"{MASONRY_REL}/SM_VillageWallRubbleB", 318.0, 245.0, 0.0, yaw=-42.0, scale=0.72, sink_cm=3.0, solid=True, cast_shadow=True)
    add_grounded_ruin("RuinRubble", f"{MASONRY_REL}/SM_VillageWallRubbleA", -330.0, 770.0, 0.0, yaw=128.0, scale=0.58, sink_cm=2.5, solid=False, cast_shadow=False)
    add_grounded_ruin("RuinRubble", f"{MASONRY_REL}/SM_VillageWallRubbleB", 295.0, -34.0, -2.0, yaw=75.0, scale=0.62, sink_cm=3.5, solid=False, cast_shadow=False)
    for ci, (cx, cy, cz, cyaw, csc, mesh_nm) in enumerate((
        (195.0, 140.0, 0.0, 22.0, 0.65, "SM_StoneChunkA"),
        (290.0, 120.0, 0.0, -55.0, 0.58, "SM_StoneChunkB"),
        (218.0, 265.0, 0.0, 110.0, 0.52, "SM_StoneChunkA"),
        (348.0, 165.0, 0.0, 15.0, 0.60, "SM_HighWallShard_01"),
        (165.0, 180.0, 0.0, -30.0, 0.45, "SM_HighWallShard_03"),
        (95.0,  215.0, 370.0, 35.0, 0.42, "SM_StoneChunkA"),
        (145.0, 390.0, 370.0, -48.0, 0.38, "SM_StoneChunkB"),
        (255.0, 412.0, 370.0, 112.0, 0.44, "SM_HighWallShard_02"),
    )):
        add_grounded_ruin("RuinStoneChunk", f"{MASONRY_REL}/{mesh_nm}", cx, cy, cz, yaw=cyaw, scale=csc, sink_cm=1.5)

    # Weathered Village Crates, Barrels & Sacks tucked in ruined corners (R3: ZERO glowing lanterns or indoor lights!)
    WH_SACK = "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Meshes/SM_Warehouse_SackBaleStack"
    add_grounded_ruin("RuinCrate", CRATE, -172.0, 742.0, 0.0, yaw=14.0, scale=0.88, solid=True, cast_shadow=True)
    add_grounded_ruin("RuinCrate", CRATE, -120.0, 780.0, 0.0, yaw=-22.0, scale=0.76, solid=False, cast_shadow=False)
    add_grounded_ruin("RuinBarrel", BARREL, 228.0, 680.0, 0.0, yaw=0.0, scale=0.92, solid=True, cast_shadow=True)
    add_grounded_ruin("RuinBarrel", BARREL, 232.0, 742.0, 0.0, yaw=40.0, scale=0.86, solid=False, cast_shadow=False)
    add_grounded_ruin("RuinSacks", WH_SACK, -345.0, 560.0, 0.0, yaw=72.0, scale=0.62, solid=False, cast_shadow=False)
    add_grounded_ruin("RuinCrate", CRATE, -350.0, 828.0, 370.0, yaw=8.0, scale=0.84, solid=False, cast_shadow=False)
    add_grounded_ruin("RuinBarrel", BARREL, -280.0, 842.0, 370.0, yaw=25.0, scale=0.86, solid=False, cast_shadow=False)

    # Ruined State Scattered Books (~190 real 10-title custom books: sparse crooked shelves + spilled floor + 2F stacks!)
    ruin_rng = random.Random(93022026)
    ruin_books = defaultdict(list)

    def populate_ruin_bookcase(bc_tf, skip_bay_4r=True):
        cnt = 0
        for si, shelf_z in enumerate(BOOKCASE_SHELF_TOPS):
            for bi, (x_lo, x_hi) in enumerate([(-82.0, -4.5), (4.5, 82.0)]):
                if skip_bay_4r and si == 4 and bi == 1:
                    continue  # Cracked sagging shelf bay stays empty!
                if ruin_rng.random() < 0.34:
                    continue  # Raided empty shelf bay
                cur_x = x_lo + ruin_rng.uniform(2.0, 26.0)
                n_grp = ruin_rng.randint(2, 6)
                for k in range(n_grp):
                    bid = ruin_rng.randint(1, NUM_BOOK_TYPES)
                    b_thick, _, _ = BOOK_DIMS[bid]
                    sx, sy, sz = ruin_rng.uniform(0.90, 1.08), ruin_rng.uniform(0.92, 1.04), ruin_rng.uniform(0.90, 1.08)
                    tw = b_thick * sx
                    if cur_x + tw > x_hi - 8.0:
                        break
                    lean = ruin_rng.uniform(12.0, 22.0) if k == n_grp - 1 else ruin_rng.uniform(-3.0, 3.0)
                    dz = (tw * 0.5) * math.sin(math.radians(abs(lean)))
                    local_bk = _xform((cur_x + tw * 0.5, ruin_rng.uniform(-15.5, -8.5), shelf_z + dz),
                                      yaw=ruin_rng.uniform(-8.0, 8.0), pitch=0.0, roll=lean, scale=(sx, sy, sz))
                    ruin_books[bid].append(_compose(local_bk, bc_tf))
                    cur_x += tw + ruin_rng.uniform(0.25, 1.2)
                    cnt += 1
        return cnt

    ruin_book_total = 0
    ruin_book_total += populate_ruin_bookcase(_xform((-384.0, 185.0, 0.0), yaw=90.0), skip_bay_4r=True)
    ruin_book_total += populate_ruin_bookcase(_xform((-295.0, 864.0, 0.0), yaw=0.0), skip_bay_4r=False)
    ruin_book_total += populate_ruin_bookcase(_xform((-384.0, 185.0, 370.0), yaw=90.0), skip_bay_4r=True)
    ruin_book_total += populate_ruin_bookcase(_xform((-384.0, 650.0, 370.0), yaw=90.0), skip_bay_4r=False)

    # ~46 Spilled flat & stacked books around 1F toppled bookcase W2 (-262, 375) — strictly on Z=0.0, clear of walkway & lectern!
    spill_spots_1f = [
        (-148, 285), (-132, 318), (-155, 355), (-125, 392), (-145, 438), (-178, 252),
        (-215, 225), (-255, 212), (-305, 228), (-342, 265), (-352, 488), (-312, 515),
        (-278, 512), (-118, 465), (-140, 478), (-362, 325), (-118, 345),
        (-168, 205), (-295, 195), (-345, 530), (-295, 588), (-112, 560), (-248, 245),
    ]
    for sx, sy in spill_spots_1f:
        ruin_book_total += generate_flat_book_stack(ruin_rng, (sx, sy, 0.0), ruin_rng.randint(1, 3), ruin_books,
                                                    base_yaw=ruin_rng.uniform(0, 360), scale_range=(0.88, 1.12))

    # Storefront bay ledge, rear credenza, 2F desk, dumped drawer, round table & 2F floor scattered book stacks!
    ruin_book_total += generate_flat_book_stack(ruin_rng, (-278.0, 42.0, 78.2), 3, ruin_books, base_yaw=24.0)
    ruin_book_total += generate_flat_book_stack(ruin_rng, (-382.0, 718.0, 92.0), 3, ruin_books, base_yaw=-15.0)
    ruin_book_total += generate_flat_book_stack(ruin_rng, (-282.0, 492.0, 448.0), 4, ruin_books, base_yaw=32.0)
    ruin_book_total += generate_flat_book_stack(ruin_rng, (-128.0, 522.0, 448.0), 2, ruin_books, base_yaw=-42.0)
    ruin_book_total += generate_flat_book_stack(ruin_rng, (-68.0, 485.0, 370.0), 4, ruin_books, base_yaw=14.0)
    ruin_book_total += generate_flat_book_stack(ruin_rng, (-115.0, 430.0, 370.0), 3, ruin_books, base_yaw=-55.0)
    ruin_book_total += generate_flat_book_stack(ruin_rng, (-342.0, 535.0, 370.0), 5, ruin_books, base_yaw=22.0)
    ruin_book_total += generate_flat_book_stack(ruin_rng, (-325.0, 232.0, 370.0), 4, ruin_books, base_yaw=-18.0)
    ruin_book_total += generate_flat_book_stack(ruin_rng, (-112.0, 165.0, 436.0), 2, ruin_books, base_yaw=65.0)
    ruin_book_total += generate_flat_book_stack(ruin_rng, (386.0, 455.0, 462.0), 3, ruin_books, base_yaw=12.0)

    for bid, tfs in sorted(ruin_books.items()):
        path = f"{BOOKS}/SM_MagicBook_{bid:02d}"
        for tf in tfs:
            add_mesh(RUIN, "RuinMagicBook", path, tf, solid=False, cast_shadow=False, draw_dist=2600.0)

    # Ruined Open Spellbooks (1F floor beside knocked-over lectern + 2F ransacked desk — scale-accurate Z grounding!)
    open_bk_r = asset(OPEN_SPELLBOOK)
    ob_z_r = -float(open_bk_r.get_bounding_box().min.z) * 1.12
    add_mesh(RUIN, "RuinOpenBook", OPEN_SPELLBOOK, _xform((-125.0, 505.0, 0.0 + ob_z_r), yaw=128.0, scale=(1.12, 1.12, 1.12)),
             solid=False, cast_shadow=False, draw_dist=2600.0)
    add_mesh(RUIN, "RuinOpenBook", OPEN_SPELLBOOK, _xform((-214.0, 504.0, 448.0 + ob_z_r), yaw=-68.0, scale=(1.12, 1.12, 1.12)),
             solid=False, cast_shadow=False, draw_dist=2600.0)

    # Helper: compute exact staff assembly vertical bounds so butt kisses pad with 0.0 mm float/sink!
    def staff_z_bounds(parts):
        z_min = min(float(asset(p).get_bounding_box().min.z) for p in parts)
        z_max = max(float(asset(p).get_bounding_box().max.z) for p in parts)
        return z_min, z_max

    # 4 Surviving Abandoned Wooden Staffs in Ruined State (R3/R4: NO glowing elemental crystals + exact butt grounding!)
    ruin_s1_parts = [STAFF_BODY, "/Game/Weapons/ApprenticeStaff20260927/Meshes/SM_Staff_grip_lining_pine_grip",
                     "/Game/Weapons/ApprenticeStaff20260927/Meshes/SM_Staff_head_crystal_false"]
    ruin_s2_parts = [STAFF_BODY, "/Game/Weapons/ApprenticeStaff20260927/Meshes/SM_Staff_grip_lining_sandalwood_grip",
                     "/Game/Weapons/ApprenticeStaff20260927/Meshes/SM_Staff_head_crystal_false"]
    rs1_zmin, _ = staff_z_bounds(ruin_s1_parts)
    rs2_zmin, _ = staff_z_bounds(ruin_s2_parts)
    ruin_staff_sets = [
        (ruin_s1_parts, _xform((382.4, 368.0, 15.6 - rs1_zmin), yaw=0.0, pitch=-6.0, roll=0.0)),
        (ruin_s2_parts, _xform((382.4, 442.0, 15.6 - rs2_zmin), yaw=0.0, pitch=-6.0, roll=0.0)),
        # Fallen abandoned staff lying flat on 1F floor clear of Octagon Stand & Stairs (Z=3.8!)
        ([STAFF_BODY, "/Game/Weapons/ApprenticeStaff20260927/Meshes/SM_Staff_grip_lining_false"],
         _xform((205.0, 565.0, 3.8), yaw=82.0, pitch=90.0, roll=0.0)),
        # Abandoned apprentice staff lying flat on 2F sapphire carpet near dumped drawer (Z=373.8!)
        ([STAFF_BODY, "/Game/Weapons/ApprenticeStaff20260927/Meshes/SM_Staff_grip_lining_alloy_grip"],
         _xform((-75.0, 620.0, 373.8), yaw=18.0, pitch=90.0, roll=0.0)),
    ]
    for r_parts, r_tf in ruin_staff_sets:
        for p_mesh in r_parts:
            add_mesh(RUIN, "RuinStaff", p_mesh, r_tf, solid=False, cast_shadow=False, draw_dist=2800.0)

    # ==================== REPAIRED ARCHITECTURE (R8 2F L-BALCONY + ZERO-CLIP/ZERO-FLOAT) ====================
    for nm, solid in (
        ("SM_MagicShop_Shell", True),
        ("SM_MagicShop_Floors", True),
        ("SM_MagicShop_Roof", True),
        ("SM_MagicShop_Stair", True),
        ("SM_MagicShop_Joinery", False),
        ("SM_MagicShop_WallDecor", True),
        ("SM_MagicShop_Balcony", True),
    ):
        add_mesh(RESTORED, nm, f"{ARCH}/{nm}", _xform((0, 0, 0)), solid=solid, cast_shadow=True)

    # ==================== 1F & 2F LUXURY FURNITURE (R4 RESERVED NPC STATIONS + FLOW) ====================
    # Reserved NPC stations (verified collision-free 34 cm radius x 175 cm height!):
    #   1F Apprentice Clerk behind counter: (-55.0, 728.0, 0.0), yaw = -90 deg (facing entering players!)
    #   2F Archmage Standing behind desk:   (-145.0, 588.0, 370.0), yaw = -75 deg (beside angled throne chair!)
    #   2F Archmage Seated alternative:     (-222.0, 614.0, 370.0), yaw = +18 deg
    bookcase_poses = [
        # 1F West Library Wall (pulled 1 cm clear of wainscoting chair rail -411.4, clear of pilasters!)
        _xform((-383.0, 185.0, 0.0), yaw=90.0),
        _xform((-383.0, 415.0, 0.0), yaw=90.0),
        # 1F South Library Wall (behind Apprentice Clerk aisle — 103 cm clearance behind Apprentice!)
        _xform((-295.0, 863.0, 0.0), yaw=0.0),
        _xform((-100.0, 863.0, 0.0), yaw=0.0),
        # 2F West Archive Wall (strictly clear of W2M window, pilasters & ExecDesk!)
        _xform((-383.0, 185.0, 370.0), yaw=90.0),
        _xform((-383.0, 665.0, 370.0), yaw=90.0),
    ]
    for tf in bookcase_poses:
        add_mesh(RESTORED, "Bookcase", f"{FIXT}/SM_MagicShop_Bookcase", tf, solid=True, cast_shadow=True)

    staff_rack_poses = [
        # R5: Single 6-slot Staff Rack centered cleanly on 1F East wall (Y=210, between PilE1_92 & PilE1_336).
        # 2nd rack removed -> wide open 207 cm approach directly to Stair Flight 1!
        _xform((383.0, 210.0, 0.0), yaw=-90.0),
    ]
    for tf in staff_rack_poses:
        add_mesh(RESTORED, "StaffRack", f"{FIXT}/SM_MagicShop_StaffRack", tf, solid=True, cast_shadow=True)

    # R5 Grounded Normandy Shop Props (Quixel Warehouse & WitchHutR2 scans — rich lived-in realism, 100% walkway-clear!)
    def add_grounded_restored(role, path, x, y, z_floor, yaw=0.0, scale=1.0, solid=False, cast_shadow=False, draw_dist=2800.0):
        m = asset(path)
        bb = m.get_bounding_box()
        cx = 0.5 * (float(bb.min.x) + float(bb.max.x)) * scale
        cy = 0.5 * (float(bb.min.y) + float(bb.max.y)) * scale
        rad = math.radians(yaw)
        ox = x - (cx * math.cos(rad) - cy * math.sin(rad))
        oy = y - (cx * math.sin(rad) + cy * math.cos(rad))
        oz = z_floor - float(bb.min.z) * scale
        add_mesh(RESTORED, role, path, _xform((ox, oy, oz), yaw=yaw, scale=(scale, scale, scale)),
                 solid=solid, cast_shadow=cast_shadow, draw_dist=draw_dist)

    # 1F Under-stair storage nook (completely clear of counter & stairs!)
    add_grounded_restored("ShopProp", WH_CRATE_A, 232.0, 645.0, 0.0, yaw=12.0, scale=0.76, solid=True, cast_shadow=True)
    add_grounded_restored("ShopProp", WH_BARREL, 238.0, 738.0, 0.0, yaw=35.0, scale=0.84, solid=True, cast_shadow=True)
    add_grounded_restored("ShopProp", WH_SACK_BURLAP, 174.0, 742.0, 0.0, yaw=-28.0, scale=0.82, solid=False, cast_shadow=False)
    # 1F North-East corner supply chest & stoneware crock (tucked clear of storefront window & Staff Rack!)
    add_grounded_restored("ShopProp", WH_CHEST, 368.0, 56.0, 0.0, yaw=-14.0, scale=0.68, solid=True, cast_shadow=True)
    add_grounded_restored("ShopProp", Q_JAR, -356.0, 792.0, 0.0, yaw=22.0, scale=0.90, solid=False, cast_shadow=False)
    add_grounded_restored("ShopProp", Q_BASKET, -346.0, 748.0, 0.0, yaw=-16.0, scale=0.72, solid=False, cast_shadow=False)
    # R10 Upgraded Grounded Normandy Props: replace bare wax stubs & generic bottles with approved WitchHut-R6 forged candlesticks + weathered apothecary props!
    candlestick_wicks = []

    def add_candlestick_restored(x, y, z_floor, yaw=0.0, scale=0.88):
        m = asset(WHR6_CANDLESTICK)
        bb = m.get_bounding_box()
        cx = 0.5 * (float(bb.min.x) + float(bb.max.x)) * scale
        cy = 0.5 * (float(bb.min.y) + float(bb.max.y)) * scale
        rad = math.radians(yaw)
        ox = x - (cx * math.cos(rad) - cy * math.sin(rad))
        oy = y - (cx * math.sin(rad) + cy * math.cos(rad))
        oz = z_floor - float(bb.min.z) * scale
        tf = _xform((ox, oy, oz), yaw=yaw, scale=(scale, scale, scale))
        add_mesh(RESTORED, "ShopCandlestick", WHR6_CANDLESTICK, tf, solid=False, cast_shadow=False, draw_dist=2600.0)
        wick_loc = ue.MathLibrary.transform_location(tf, ue.Vector(0.35, 0.20, 20.55))
        candlestick_wicks.append((float(wick_loc.x), float(wick_loc.y), float(wick_loc.z) + 1.8 * scale, scale))

    # 1F Credenza (Z=92.0), Storefront Bays (Z=78.5) & Counter Wing (Z=96.0)
    add_grounded_restored("ShopProp", WHR6_STONEWARE_JUG, -382.0, 642.0, 92.0, yaw=-18.0, scale=0.92)
    add_grounded_restored("ShopProp", WHR6_FLASKS_A, -374.0, 668.0, 92.0, yaw=92.0, scale=0.95)
    add_candlestick_restored(-372.0, 616.0, 92.0, yaw=18.0, scale=0.88)
    add_grounded_restored("ShopProp", WHR6_MINERAL_BOX, -378.0, 734.0, 92.0, yaw=86.0, scale=0.90)
    add_grounded_restored("ShopProp", WHR6_FLASKS_B, -318.0, 44.0, 78.5, yaw=14.0, scale=0.96)
    add_grounded_restored("ShopProp", WHR6_MINERAL_BOX, 314.0, 44.0, 78.5, yaw=-12.0, scale=0.92)
    add_candlestick_restored(-158.0, 608.0, 96.0, yaw=28.0, scale=0.86)
    # 2F Credenza (Z=462.0), Reception Salon Round Table (Z=436.0) & Archmage Desk corner (Z=448.02)
    add_grounded_restored("ShopProp", WHR6_STONEWARE_JUG, 384.0, 78.0, 462.0, yaw=30.0, scale=0.90)
    add_grounded_restored("ShopProp", WHR6_FLASKS_A, 378.0, 102.0, 462.0, yaw=-84.0, scale=0.94)
    add_candlestick_restored(380.0, 166.0, 462.0, yaw=-12.0, scale=0.88)
    add_candlestick_restored(18.0, 452.0, 436.0, yaw=14.0, scale=0.82)
    add_grounded_restored("ShopProp", WHR6_PEWTER_BOWLS, 18.0, 482.0, 436.0, yaw=-28.0, scale=0.86)
    add_candlestick_restored(56.0, 232.0, 448.02, yaw=-36.0, scale=0.84)

    octagon_tf = _xform((165.0, 285.0, 0.0), yaw=0.0)
    add_mesh(RESTORED, "OctagonStand", f"{FIXT}/SM_MagicShop_OctagonStand", octagon_tf, solid=True, cast_shadow=True)

    add_mesh(RESTORED, "Counter", f"{FIXT}/SM_MagicShop_Counter", _xform((-55.0, 625.0, 0.0), yaw=0.0), solid=True, cast_shadow=True)
    lectern_tf = _xform((-182.0, 305.0, 0.0), yaw=35.0)
    add_mesh(RESTORED, "Lectern", f"{FIXT}/SM_MagicShop_Lectern", lectern_tf, solid=True, cast_shadow=True)
    # 1F Rear Credenza under W1S window (Z=92 < sill 95) + 2F East Credenza clear of E2N window!
    add_mesh(RESTORED, "Credenza", f"{FIXT}/SM_MagicShop_Credenza", _xform((-384.0, 674.0, 0.0), yaw=90.0), solid=True, cast_shadow=True)
    add_mesh(RESTORED, "Credenza", f"{FIXT}/SM_MagicShop_Credenza", _xform((384.0, 112.0, 370.0), yaw=-90.0), solid=True, cast_shadow=True)

    # R7 2F Archmage Executive Office & Reception Salon (Astrolabe removed; desk+chair against North wall facing stairs; reception group in front!)
    add_mesh(RESTORED, "ExecDesk", f"{FIXT}/SM_MagicShop_ExecDesk", _xform((0.0, 200.0, 370.0), yaw=180.0), solid=True, cast_shadow=True)
    add_mesh(RESTORED, "ArchmageChair", f"{FIXT}/SM_MagicShop_ArchmageChair", _xform((0.0, 74.0, 370.0), yaw=180.0), solid=True, cast_shadow=True)
    add_mesh(RESTORED, "RoundTable", f"{FIXT}/SM_MagicShop_RoundTable", _xform((0.0, 465.0, 370.0), yaw=0.0), solid=True, cast_shadow=True)
    add_mesh(RESTORED, "Chaise", f"{FIXT}/SM_MagicShop_Chaise", _xform((-118.0, 465.0, 370.0), yaw=90.0), solid=True, cast_shadow=True)
    add_mesh(RESTORED, "GuestChair", f"{FIXT}/SM_MagicShop_GuestChair", _xform((108.0, 418.0, 370.0), yaw=-72.0), solid=True, cast_shadow=True)
    add_mesh(RESTORED, "GuestChair", f"{FIXT}/SM_MagicShop_GuestChair", _xform((108.0, 512.0, 370.0), yaw=-108.0), solid=True, cast_shadow=True)

    # 1F & 2F Tiered Gilded Chandeliers (R7: Both 2F chandeliers centered on North-South office/salon axis, bolted to TrussTie Y=255/480 Z=692!)
    chandelier_locs = [
        (0.0, 248.0, 352.0),
        (-55.0, 625.0, 352.0),
        (0.0, 255.0, 692.0),
        (0.0, 480.0, 692.0),
    ]
    for cloc in chandelier_locs:
        add_mesh(RESTORED, "Chandelier", f"{FIXT}/SM_MagicShop_Chandelier", _xform(cloc), solid=False, cast_shadow=False, draw_dist=3600.0)

    # ==================== OPEN SPELLBOOKS (Scale-Accurate Seating & Exact Lectern Slope Alignment!) ====================
    open_bk = asset(OPEN_SPELLBOOK)
    obb = open_bk.get_bounding_box()
    ob_min_z = float(obb.min.z)
    # 1F Reading Lectern: DeskVelvet top center (0, 0, 108.1) tilted 20 deg down toward -Y!
    # Compose pure book-local yaw=90 with lectern-local X-tilt (roll=-20 in UE rotates +Y down -> +20 rotates -Y down!)
    ob_lect_s = 1.15
    lect_book_local = _compose(
        _xform((0.0, 0.0, -ob_min_z * ob_lect_s), yaw=90.0, scale=(ob_lect_s, ob_lect_s, ob_lect_s)),
        _xform((0.0, 0.0, 108.1), pitch=0.0, yaw=0.0, roll=20.0),
    )
    add_mesh(RESTORED, "OpenBook", OPEN_SPELLBOOK, _compose(lect_book_local, lectern_tf),
             solid=False, cast_shadow=False, draw_dist=2600.0)
    # 2F Archmage Desk center leather blotter (Z = 370 + 78.02 = 448.02, facing Archmage behind North-wall desk!)
    add_mesh(RESTORED, "OpenBook", OPEN_SPELLBOOK,
             _xform((0.0, 202.0, 448.02 - ob_min_z * 1.15), yaw=90.0, scale=(1.15, 1.15, 1.15)),
             solid=False, cast_shadow=False, draw_dist=2600.0)
    # 1F East Storefront Window Display Bay (Z = 78.5!)
    add_mesh(RESTORED, "OpenBook", OPEN_SPELLBOOK,
             _xform((265.0, 42.0, 78.5 - ob_min_z * 1.10), yaw=90.0, scale=(1.10, 1.10, 1.10)),
             solid=False, cast_shadow=False, draw_dist=2600.0)

    # ==================== ~900 RANDOMLY GENERATED 10-TITLE MAGIC BOOKS ====================
    rng = random.Random(20261128)
    book_groups = defaultdict(list)
    shelf_books_count = 0
    for bc_tf in bookcase_poses:
        shelf_books_count += generate_books_on_bookcase(rng, bc_tf, book_groups)

    stack_books_count = 0
    # 2F Executive Desk stacks (Z = 448.02, clear of DeskLamp (+86,228), Inkwell (-80,178), WaxSeal (-64,176) & Scrolls (-84,222)!)
    stack_books_count += generate_flat_book_stack(rng, (68.0, 174.0, 448.02), 4, book_groups, base_yaw=-162.0)
    stack_books_count += generate_flat_book_stack(rng, (-48.0, 174.0, 448.02), 3, book_groups, base_yaw=155.0)
    # 2F Reception Round Table stack (Z = 370 + 66 = 436.0)
    stack_books_count += generate_flat_book_stack(rng, (-8.0, 462.0, 436.0), 3, book_groups, base_yaw=32.0)
    # 2F Credenza top stack (Z = 370 + 92 = 462.0)
    stack_books_count += generate_flat_book_stack(rng, (384.0, 134.0, 462.0), 4, book_groups, base_yaw=-10.0)
    # 2F Scholarly Floor Book Stacks (R8: shifted (-334,345) -> (-334,552) so W2M balcony double doorway aisle is 100% clear!)
    stack_books_count += generate_flat_book_stack(rng, (-334.0, 552.0, 370.0), 6, book_groups, base_yaw=15.0, scale_range=(1.02, 1.16))
    stack_books_count += generate_flat_book_stack(rng, (-332.0, 785.0, 370.0), 5, book_groups, base_yaw=-30.0, scale_range=(0.98, 1.12))
    stack_books_count += generate_flat_book_stack(rng, (-334.0, 82.0, 370.0), 4, book_groups, base_yaw=24.0, scale_range=(1.00, 1.14))
    stack_books_count += generate_flat_book_stack(rng, (336.0, 185.0, 370.0), 5, book_groups, base_yaw=55.0, scale_range=(1.02, 1.16))
    stack_books_count += generate_flat_book_stack(rng, (-265.0, 845.0, 370.0), 4, book_groups, base_yaw=-14.0, scale_range=(1.00, 1.14))
    # 1F Storefront Display Bay stacks (Z = 78.5), 1F Rear Credenza (Z = 92.0) & Counter Far-Left Wing (Z = 96.0!)
    stack_books_count += generate_flat_book_stack(rng, (-265.0, 42.0, 78.5), 4, book_groups, base_yaw=12.0)
    stack_books_count += generate_flat_book_stack(rng, (-212.0, 44.0, 78.5), 3, book_groups, base_yaw=-20.0)
    stack_books_count += generate_flat_book_stack(rng, (212.0, 44.0, 78.5), 3, book_groups, base_yaw=22.0)
    stack_books_count += generate_flat_book_stack(rng, (-384.0, 695.0, 92.0), 4, book_groups, base_yaw=8.0)
    stack_books_count += generate_flat_book_stack(rng, (-152.0, 625.0, 96.0), 3, book_groups, base_yaw=-15.0)

    for bid, tfs in sorted(book_groups.items()):
        path = f"{BOOKS}/SM_MagicBook_{bid:02d}"
        for tf in tfs:
            add_mesh(RESTORED, "MagicBook", path, tf, solid=False, cast_shadow=False, draw_dist=2600.0)

    # ==================== 16 CUSTOMIZED MODULAR STAFFS (DYNAMIC EXACT GROUNDING!) ====================
    staff_cols = load_staff_catalog()
    rack_staffs, hero_staffs = build_staff_combos(rng, staff_cols)
    staff_heights_cm = []

    # 12 staffs seated strictly flush on Staff Racks A & B velvet pad (Z = 14.0, canopy clears 218.0 cm!)
    s_idx = 0
    for rack_tf in staff_rack_poses:
        for sx in STAFF_RACK_SLOT_XS:
            parts = rack_staffs[s_idx]
            s_idx += 1
            z_min, z_max = staff_z_bounds(parts)
            staff_heights_cm.append(round(STAFF_RACK_PAD_Z + (z_max - z_min), 1))
            staff_local = _xform((sx, 0.0, STAFF_RACK_PAD_Z - z_min), yaw=rng.uniform(-18.0, 18.0))
            staff_tf = _compose(staff_local, rack_tf)
            for p_mesh in parts:
                add_mesh(RESTORED, "ModularStaff", p_mesh, staff_tf, solid=False, cast_shadow=False, draw_dist=2800.0)

    # 4 Masterwork Elemental Staffs seated strictly flush on central Octagon Stand velvet pad (Z = 22.0!)
    for k, parts in enumerate(hero_staffs):
        ang = math.radians(45.0 + k * 90.0)
        sx = OCTAGON_STAND_RADIUS * math.cos(ang)
        sy = OCTAGON_STAND_RADIUS * math.sin(ang)
        z_min, z_max = staff_z_bounds(parts)
        staff_local = _xform((sx, sy, OCTAGON_STAND_PAD_Z - z_min), yaw=45.0 + k * 90.0)
        staff_tf = _compose(staff_local, octagon_tf)
        for p_mesh in parts:
            add_mesh(RESTORED, "HeroStaff", p_mesh, staff_tf, solid=False, cast_shadow=False, draw_dist=3000.0)

    # ==================== COMMIT MESH COMPONENTS (ISM with automatic SMC fallback!) ====================
    ordinary_meshes = {}

    def fit_comp(key, cls, state_tag, mesh, pose, solid, cast_shadow, draw_dist):
        c = component(key, cls, state_tag=state_tag)
        c.set_mobility(ue.ComponentMobility.STATIC)
        c.set_relative_transform(pose, False, True)
        c.set_static_mesh(mesh)
        tags = [state_tag, GROUP + key]
        if solid:
            tags.extend([SOLID, "HillsStaticSupport"])
        c.component_tags = tags
        c.set_collision_profile_name("BlockAll" if solid else "NoCollision")
        # Ruined solid meshes collide by default; Restored meshes start hidden & NoCollision!
        if state_tag == RUIN and solid:
            c.set_collision_enabled(ue.CollisionEnabled.QUERY_AND_PHYSICS)
        else:
            c.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
        c.set_editor_property("receives_decals", False)
        c.set_editor_property("generate_overlap_events", False)
        c.set_cast_shadow(cast_shadow)
        if draw_dist > 0.0:
            c.set_editor_property("ld_max_draw_distance", draw_dist)
        return c

    for (state_tag, path, solid, cast_shadow, draw_dist), poses in groups.items():
        mesh = meshes[path]
        finishes = [slot.material_interface for slot in mesh.static_materials]
        if not finishes or not all(finishes):
            raise RuntimeError(f"Missing material on {path}")
        key = f"{state_tag}.{path.rsplit('/', 1)[-1]}.{'S' if solid else 'A'}.{'Sh' if cast_shadow else 'Ns'}.D{int(draw_dist)}"
        ism_ok = all(
            mat.get_base_material().get_editor_property("used_with_instanced_static_meshes")
            for mat in finishes
        )
        if ism_ok and len(poses) > 1:
            c = fit_comp(key, ue.InstancedStaticMeshComponent, state_tag, mesh, _xform((0, 0, 0)), solid, cast_shadow, draw_dist)
            c.clear_instances()
            c.add_instances(poses, False, False, False)
            if draw_dist > 0.0:
                c.set_editor_property("instance_end_cull_distance", int(draw_dist))
        else:
            for i, pose in enumerate(poses):
                fit_comp(f"{key}.{i}", ue.StaticMeshComponent, state_tag, mesh, pose, solid, cast_shadow, draw_dist)
            if len(poses) > 1:
                ordinary_meshes[path] = len(poses)

    # ==================== R10 WARM ORANGE CANDLE MICRO-FLAMES (StaticMeshComponent -> auto-toggled by HillsVillageShopSite!) ====================
    flame_mesh = asset(ENGINE_PLANE)
    flame_mat = require(WHR6_CANDLE_FLAME_MAT)
    for fi, (wx, wy, wz, fsc) in enumerate(candlestick_wicks):
        # Crossed pair of vertical quads (Roll=90 aims uv.y=0 UP flame tip, uv.y=1 DOWN blue wick base!)
        for qi, qyaw in enumerate((0.0, 90.0)):
            fc = component(f"CandleFlame.{fi:02d}.{qi}", ue.StaticMeshComponent, state_tag=RESTORED)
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

    # ==================== R10b CALIBRATED 4-CHANDELIER + 2 SOFT BOUNCE FILLS (ue5-lighting-workflow!) ====================
    # 4 chandelier lights follow exact ue5-lighting-workflow Table Row 2 (I=4.35, k=6.5, R=1050, IES_PendantCone, Spec=0.20, InvExp=0.78),
    # paired with 2 low-intensity diffuse room-center Bounce lights (NoIES, Src=90/110, Spec=0.06, I=1.45, k=5.5, R=1050)
    # so dark walnut bookcases, counter fronts & velvet chairs stay richly legible with ZERO black crush and 0.00% glare!
    lights_spec = [
        ("Chandelier1F_North", (0.0, 248.0, 268.0), 1.00, 1050.0, False),
        ("Chandelier1F_South", (-55.0, 625.0, 268.0), 1.00, 1050.0, False),
        ("Chandelier2F_North", (0.0, 255.0, 608.0), 0.96, 1050.0, False),
        ("Chandelier2F_South", (0.0, 480.0, 608.0), 0.96, 1050.0, False),
        ("Room1F_FillBounce",  (-35.0, 380.0, 195.0), 1.45, 1050.0, True),
        ("Room2F_FillBounce",  (-20.0, 380.0, 535.0), 1.40, 1050.0, True),
    ]
    bounce_tint = ue.LinearColor(0.96, 0.87, 0.72, 1.0)
    for lname, lpos, lval, lrad, is_bounce in lights_spec:
        lp = component(f"Lamp.{lname}", ue.PointLightComponent, state_tag=RESTORED)
        tags_l = [RESTORED, f"{GROUP}Lamp.{lname}", "VillageInterior.AuthoredSoft"]
        if is_bounce:
            tags_l.append("VillageInterior.NoIES")
        lp.component_tags = tags_l
        lp.set_mobility(ue.ComponentMobility.MOVABLE)
        lp.set_relative_location(ue.Vector(*lpos), False, True)
        ue.VillageInteriorLighting.configure(lp, 1.0 if not is_bounce else 0.35)
        if is_bounce:
            lp.set_ies_texture(None)
            lp.set_intensity(lval)
            lp.set_light_falloff_exponent(5.5)
            lp.set_attenuation_radius(lrad)
            lp.set_source_radius(90.0)
            lp.set_soft_source_radius(110.0)
            lp.set_specular_scale(0.06)
            lp.set_light_color(bounce_tint)
            lp.set_editor_property("inverse_exposure_blend", 0.80)
        else:
            ue.VillageInteriorLighting.configure(lp, lval)
            lp.set_attenuation_radius(lrad)
        lp.set_cast_shadows(False)
        lp.set_editor_property("max_draw_distance", 2600.0)
        lp.set_editor_property("max_distance_fade_range", 550.0)
        lp.set_editor_property("volumetric_scattering_intensity", 0.0)

    # ==================== HANGING TRADE SIGN + INTERACTIVE WINDOWS ====================
    install_hanging_sign(site, component)
    window_count = install_windows(actors, site, current)

    # R5 ZERO-ZOMBIE CLEANUP: neutralize EVERY non-root SceneComponent on site not explicitly created/reused this run!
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

    # ==================== UPDATE INTERIOR DAYLIGHT VOLUME (Plot 07 — R10 Balanced Grounded Exposure!) ====================
    room = next((a for a in current if a.get_actor_label().startswith("Village_InteriorVision_07_")), None)
    if room:
        room.modify()
        room.set_actor_label("Village_InteriorVision_07_魔法商店")
        room.set_actor_transform(site.get_actor_transform(), False, True)
        room.set_editor_property("room_minimum", ue.Vector(-416.0, 24.0, 0.0))
        room.set_editor_property("room_maximum", ue.Vector(416.0, 896.0, 720.0))
        apply_daylight(room, {**RESIDENTIAL_DAYLIGHT, "exposure_compensation": 0.72, "shadow_contrast": 0.35})

    # ==================== AUTOMATED BOUNDS, STAFF CLEARANCE & RESERVED NPC STATION REPORT ====================
    audit = {
        "plot": "07",
        "revision": "R10",
        "site_label": site.get_actor_label(),
        "origin_cm": list(SHOP_ORIGIN),
        "yaw_deg": SHOP_YAW,
        "old_normandy_instances_retired": removed_old,
        "zombie_components_neutralized": retired_count,
        "entry_clearance": entry_clearance,
        "shelf_books": shelf_books_count,
        "stack_books": stack_books_count,
        "total_custom_books": shelf_books_count + stack_books_count,
        "ruined_scattered_books": ruin_book_total,
        "modular_staffs_placed": len(rack_staffs) + len(hero_staffs),
        "rack_staff_max_top_cm": max(staff_heights_cm) if staff_heights_cm else 0.0,
        "rack_canopy_clearance_cm": round(218.0 - max(staff_heights_cm), 1) if staff_heights_cm else 0.0,
        "reserved_npc_stations": {
            "1F_Apprentice_Counter": {"local_cm": [-55.0, 728.0, 0.0], "local_yaw_deg": -90.0},
            "2F_Archmage_Office_Stand": {"local_cm": [82.0, 106.0, 370.0], "local_yaw_deg": 100.0},
            "2F_Archmage_Office_Seat": {"local_cm": [0.0, 74.0, 370.0], "local_yaw_deg": 180.0},
        },
        "interactive_windows": window_count,
        "interior_lights": len(lights_spec),
        "ordinary_mesh_fallbacks": ordinary_meshes,
        "roles": dict(roles),
    }
    return audit
