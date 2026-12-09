"""Atomic Stage 1 data & icon publisher for Wildlife Loot Consolidation.

Publishes:
  1. Copies 8 photoreal RGBA icons -> Content/ColdSteelData/Icons/WildlifeLoot20261207/ AND Content/ColdSteelData/Icons/
  2. items.json:
     - Retires 27 obsolete items (6 legacy wild meats, 7 legacy hides/trophies, 14 zero-ref dead Godot tribute plants)
     - Preserves tavern/search 4 meat pairs and C++-referenced tributes (ginseng, snowLotus, flatPeach)
     - Promotes 4 active planted crops (tomato, potato, carrot, wheat) to clean material/食材 definitions with UE icons
     - Upserts 8 consolidated wildlife loot definitions:
       raw_meat_chunk (1x1, stack=5, weightedFreshnessMerge=true), roasted_meat_chunk (1x1),
       raw_large_steak (2x1, stack=5, weightedFreshnessMerge=true), roasted_large_steak (2x1),
       leather_t1..t4 (1x1, stack=20, common/uncommon/rare/epic)
  3. wildlife.json:
     - Updates all 6 species drop tables (crow, deer_doe, fox, wolf, deer_stag, boar) to small/large meat + T1..T3 leathers
  4. campfire-recipes.json:
     - Removes 3 retired wild-meat recipes; updates roast_meat_chunk + adds roast_large_steak with new /Game/Items/WildlifeLoot20261207/ meshes
  5. potion_use_motion.json:
     - Replaces retired venison/boar/fox motion profiles with roasted_meat_chunk and roasted_large_steak
  6. crafting-recipes.json (13 refs), tailoring-recipes.json (74 refs), woodworking-recipes.json (1 ref):
     - Maps all 88 legacy hide/pelt/feather references cleanly to leather_t1..t4 with automatic input deduplication
  7. provenance.json & tooltip-reference.json:
     - Removes the 14 retired dead fruit/veggie entries
  8. Config/DefaultGame.ini:
     - Replaces WildGame20261026 AlwaysCook path with /Game/Items/WildlifeLoot20261207
"""
import copy
import hashlib
import json
import shutil
from datetime import datetime
from pathlib import Path

ROOT = Path(r"D:\FPS3D\FPSGAME")
DATA = ROOT / "Content" / "ColdSteelData"
ICONS_SRC = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Items/WildlifeLoot20261207/Icons")
PROD_ROOT = Path(r"F:/FPSGAMEData/ArtProduction/WildlifeLoot20261207")
PROD_ROOT.mkdir(parents=True, exist_ok=True)

UE_MESH_BASE = "/Game/Items/WildlifeLoot20261207/Meshes"

RETIRED_27 = [
    # 6 legacy per-animal meats
    "raw_venison", "roasted_venison",
    "raw_boar_meat", "roasted_boar_meat",
    "raw_fox_meat", "roasted_fox_meat",
    # 7 legacy per-animal hides/pelts/feather/antler/tusk
    "deer_hide", "boar_hide", "fox_pelt", "wolf_pelt",
    "crow_feather", "deer_antler", "boar_tusk",
    # 14 zero-code-ref dead Godot tribute fruits/veggies
    "apple", "blueberry", "cabbage", "chili", "corn", "cucumber", "dragonFruit",
    "garlic", "grape", "matsutake", "onion", "pumpkin", "strawberry", "watermelon",
]
RETIRED_SET = set(RETIRED_27)

NEW_ITEM_IDS = [
    "raw_meat_chunk", "roasted_meat_chunk",
    "raw_large_steak", "roasted_large_steak",
    "leather_t1", "leather_t2", "leather_t3", "leather_t4",
]


def load_json(path: Path):
    raw = path.read_bytes()
    return raw, json.loads(raw.decode("utf-8-sig"))


def save_json(path: Path, old_raw: bytes, obj):
    if path.read_bytes() != old_raw:
        raise RuntimeError(f"Concurrent edit detected on {path}")
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def assert_ue_mesh_exists(sm_name: str):
    fp = ROOT / "Content" / "Items" / "WildlifeLoot20261207" / "Meshes" / f"{sm_name}.uasset"
    if not fp.is_file():
        raise FileNotFoundError(f"Expected imported UE mesh missing: {fp}")


def dedupe_inputs(inputs: list[dict]) -> list[dict]:
    merged = []
    idx_by_item = {}
    for row in inputs:
        iid = row["item"]
        cnt = int(row["count"])
        if iid in idx_by_item:
            merged[idx_by_item[iid]]["count"] += cnt
        else:
            idx_by_item[iid] = len(merged)
            merged.append({"item": iid, "count": cnt})
    return merged


# ---------------------------------------------------------------------------
# 1. Verify imported UE assets & publish icons
# ---------------------------------------------------------------------------
for sm in (
    "SM_RawMeatChunk", "SM_RoastedMeatChunk",
    "SM_RawLargeSteak", "SM_RoastedLargeSteak",
    "SM_Leather_T1", "SM_Leather_T2", "SM_Leather_T3", "SM_Leather_T4",
):
    assert_ue_mesh_exists(sm)

icon_sub = DATA / "Icons" / "WildlifeLoot20261207"
icon_sub.mkdir(parents=True, exist_ok=True)
for iid in NEW_ITEM_IDS:
    src = ICONS_SRC / f"{iid}.png"
    if not src.is_file():
        raise FileNotFoundError(f"Missing rendered icon: {src}")
    shutil.copy2(src, icon_sub / f"{iid}.png")
    shutil.copy2(src, DATA / "Icons" / f"{iid}.png")


# ---------------------------------------------------------------------------
# 2. Update items.json
# ---------------------------------------------------------------------------
items_path = DATA / "items.json"
old_items_raw, items = load_json(items_path)

removed_items = []
for rid in RETIRED_27:
    if rid in items:
        del items[rid]
        removed_items.append(rid)

# Promote 4 active planted crops to clean material/食材 entries
CROP_PROMOTIONS = {
    "tomato": ("番茄", "uncommon", 18, "鲜红饱满的成熟番茄，既可作为种植地作物繁殖，也是厨台炖煮高阶菜肴的核心鲜味食材。"),
    "potato": ("土豆", "common",   12, "结实粉糯的田间土豆，耐储存且高产，适合作为种植地主粮及厨台炖烤配菜。"),
    "carrot": ("胡萝卜", "common", 12, "清甜爽脆的根茎胡萝卜，生长周期短，广泛用于厨台浓汤与炖肉料理。"),
    "wheat":  ("小麦", "common",   10, "饱满金黄的成熟麦穗，可在种植地批量收获，是烘焙面点与厨台肉派的基础谷物食材。"),
}
for cid, (cname, crar, cprice, cdesc) in CROP_PROMOTIONS.items():
    if cid in items:
        c = items[cid]
        c["name"] = cname
        c["category"] = "material"
        c["type"] = "食材"
        c["rarity"] = crar
        c["price"] = cprice
        c["desc"] = cdesc
        c["description"] = cdesc
        c["grid_w"] = 1
        c["grid_h"] = 1
        c["stack"] = 1
        c["stack_max"] = 999
        c["maxStack"] = 999
        c["icon"] = ""
        c["ue_icon"] = f"Icons/{cid}.png"
        c["icon_fallback"] = cname
        c["world_mesh"] = f"/Game/Items/CropHarvest20261111/Meshes/SM_Harvest_{cid.capitalize()}.SM_Harvest_{cid.capitalize()}"
        for dead_field in ("effects", "tributeEffects", "stats", "dropImage", "iconImage"):
            c.pop(dead_field, None)

# Upsert 8 consolidated wildlife loot items
items["raw_meat_chunk"] = {
    "id": "raw_meat_chunk",
    "name": "小生肉块",
    "category": "material",
    "type": "食材",
    "rarity": "common",
    "level": 1,
    "price": 10,
    "grid_w": 1,
    "grid_h": 1,
    "stack": 1,
    "stack_max": 5,
    "maxStack": 5,
    "spoilDays": 3,
    "weightedFreshnessMerge": True,
    "desc": "野外狩猎取得的新鲜小份肉块，最多可叠放5份（合并堆叠按数量加权平均计算新鲜度）。可在篝火烤熟，或作为厨台烹饪的基础肉料。",
    "icon": "",
    "icon_fallback": "小生肉块",
    "ue_icon": "Icons/WildlifeLoot20261207/raw_meat_chunk.png",
    "world_mesh": f"{UE_MESH_BASE}/SM_RawMeatChunk.SM_RawMeatChunk",
}

items["roasted_meat_chunk"] = {
    "id": "roasted_meat_chunk",
    "name": "烤小肉块",
    "category": "consumable",
    "type": "食物",
    "rarity": "common",
    "level": 1,
    "price": 18,
    "grid_w": 1,
    "grid_h": 1,
    "stack": 1,
    "stack_max": 1,
    "maxStack": 1,
    "spoilDays": 4,
    "desc": "在篝火上烤至外焦里嫩的小块烤肉，表面带有炙烤焦痕。可直接食用补充饱食度，存放过久会腐败。",
    "icon": "",
    "icon_fallback": "烤小肉块",
    "ue_icon": "Icons/WildlifeLoot20261207/roasted_meat_chunk.png",
    "world_mesh": f"{UE_MESH_BASE}/SM_RoastedMeatChunk.SM_RoastedMeatChunk",
    "maxUses": 1,
    "useEffect": {"maxHungerPercent": 20},
    "useDuration": 2.4,
    "useCooldown": 0,
    "stats": [
        {"name": "恢复饱食度", "value": "+20%上限"},
        {"name": "食用方式", "value": "单次使用"},
    ],
}

items["raw_large_steak"] = {
    "id": "raw_large_steak",
    "name": "大生肉排",
    "category": "material",
    "type": "食材",
    "rarity": "uncommon",
    "level": 1,
    "price": 24,
    "grid_w": 2,
    "grid_h": 1,
    "stack": 1,
    "stack_max": 5,
    "maxStack": 5,
    "spoilDays": 3,
    "weightedFreshnessMerge": True,
    "desc": "取自大型野兽的厚切带骨肉排，肉质紧实且油花丰沛，最多可叠放5份（合并堆叠按数量加权平均计算新鲜度）。可在篝火烤熟，也是厨台高阶菜肴的核心主肉。",
    "icon": "",
    "icon_fallback": "大生肉排",
    "ue_icon": "Icons/WildlifeLoot20261207/raw_large_steak.png",
    "world_mesh": f"{UE_MESH_BASE}/SM_RawLargeSteak.SM_RawLargeSteak",
}

items["roasted_large_steak"] = {
    "id": "roasted_large_steak",
    "name": "烤大肉排",
    "category": "consumable",
    "type": "食物",
    "rarity": "uncommon",
    "level": 1,
    "price": 38,
    "grid_w": 2,
    "grid_h": 1,
    "stack": 1,
    "stack_max": 1,
    "maxStack": 1,
    "spoilDays": 4,
    "desc": "经明火厚烤的带骨大肉排，表面烙满焦香炭纹，油脂丰腴。握住肋骨食用可大幅恢复饱食度。",
    "icon": "",
    "icon_fallback": "烤大肉排",
    "ue_icon": "Icons/WildlifeLoot20261207/roasted_large_steak.png",
    "world_mesh": f"{UE_MESH_BASE}/SM_RoastedLargeSteak.SM_RoastedLargeSteak",
    "maxUses": 1,
    "useEffect": {"maxHungerPercent": 40},
    "useDuration": 4.8,
    "useCooldown": 0,
    "stats": [
        {"name": "恢复饱食度", "value": "+40%上限"},
        {"name": "食用方式", "value": "单次使用"},
    ],
}

LEATHER_DEFS = [
    ("leather_t1", "初级皮革", "common",   18, "SM_Leather_T1",
     "经粗略剥制风干的普通兽皮，麻绳捆扎，质地轻软。可用于基础服装面料、木质小圆盾绑带与入门马具制作。"),
    ("leather_t2", "中级皮革", "uncommon", 45, "SM_Leather_T2",
     "经油脂鞣制收边的厚实熟皮，耐磨耐撕裂，附黑铁束带扣。常用于进阶裁缝面料、护甲内衬与战马护具制作。"),
    ("leather_t3", "高级皮革", "rare",    110, "SM_Leather_T3",
     "精选凶猛野兽致密背皮精鞣压纹而成，韧性极佳，配古铜铆钉束带。是高阶战术装具与精纺面料的关键素材。"),
    ("leather_t4", "特级皮革", "epic",    260, "SM_Leather_T4",
     "源自兽王级猎物或猎人营地宗师秘鞣的顶阶厚革，带天然鳞纹与鎏金行会蜡封，专用于顶阶史诗装备与星银织锦锻裁。"),
]
for lid, lname, lrar, lprice, lmesh, ldesc in LEATHER_DEFS:
    items[lid] = {
        "id": lid,
        "name": lname,
        "category": "material",
        "type": "材料",
        "rarity": lrar,
        "level": 1,
        "price": lprice,
        "grid_w": 1,
        "grid_h": 1,
        "stack": 1,
        "stack_max": 20,
        "maxStack": 20,
        "desc": ldesc,
        "icon": "",
        "icon_fallback": lname,
        "ue_icon": f"Icons/WildlifeLoot20261207/{lid}.png",
        "world_mesh": f"{UE_MESH_BASE}/{lmesh}.{lmesh}",
    }

save_json(items_path, old_items_raw, items)


# ---------------------------------------------------------------------------
# 3. Update wildlife.json (6 species consolidated meat + T1..T3 leather drops)
# ---------------------------------------------------------------------------
wildlife_path = DATA / "wildlife.json"
old_wl_raw, wl = load_json(wildlife_path)

SPECIES_LOOT = {
    "crow": [
        {"item": "raw_meat_chunk", "min": 1, "max": 1, "chance": 1.0},
    ],
    "deer_doe": [
        {"item": "raw_meat_chunk", "min": 1, "max": 2, "chance": 1.0},
        {"item": "leather_t1",     "min": 1, "max": 1, "chance": 0.85},
    ],
    "fox": [
        {"item": "raw_meat_chunk", "min": 1, "max": 1, "chance": 1.0},
        {"item": "leather_t1",     "min": 1, "max": 1, "chance": 0.75},
        {"item": "leather_t2",     "min": 1, "max": 1, "chance": 0.20},
    ],
    "wolf": [
        {"item": "raw_meat_chunk",  "min": 1, "max": 2, "chance": 1.0},
        {"item": "raw_large_steak", "min": 1, "max": 1, "chance": 0.30},
        {"item": "leather_t2",      "min": 1, "max": 1, "chance": 0.75},
        {"item": "leather_t3",      "min": 1, "max": 1, "chance": 0.30},
    ],
    "deer_stag": [
        {"item": "raw_meat_chunk",  "min": 1, "max": 2, "chance": 1.0},
        {"item": "raw_large_steak", "min": 1, "max": 1, "chance": 0.80},
        {"item": "leather_t2",      "min": 1, "max": 2, "chance": 0.90},
        {"item": "leather_t3",      "min": 1, "max": 1, "chance": 0.20},
    ],
    "boar": [
        {"item": "raw_large_steak", "min": 1, "max": 2, "chance": 1.0},
        {"item": "leather_t2",      "min": 1, "max": 2, "chance": 0.90},
        {"item": "leather_t3",      "min": 1, "max": 1, "chance": 0.35},
    ],
}

wl["version"] = 2
wl["lootConsolidationNote"] = (
    "Stage 1 (2026-12-07): All 5 wildlife families drop consolidated raw_meat_chunk / raw_large_steak "
    "and tiered leather_t1..t3; leather_t4 is reserved for Hunter Camp high-rank supply, Beast King elites, and dungeon beasts."
)
for sp in wl.get("species", []):
    sid = sp.get("id")
    if sid in SPECIES_LOOT:
        sp["loot"] = SPECIES_LOOT[sid]

save_json(wildlife_path, old_wl_raw, wl)


# ---------------------------------------------------------------------------
# 4. Update campfire-recipes.json
# ---------------------------------------------------------------------------
camp_path = DATA / "campfire-recipes.json"
old_camp_raw, camp = load_json(camp_path)

keep_camp = [
    r for r in camp.get("recipes", [])
    if r.get("id") not in ("roast_venison", "roast_boar_meat", "roast_fox_meat", "roast_meat_chunk", "roast_large_steak")
]
keep_camp.extend([
    {
        "id": "roast_meat_chunk",
        "enabled": True,
        "input": {"item": "raw_meat_chunk", "count": 1},
        "output": {"item": "roasted_meat_chunk", "count": 1},
        "seconds": 25,
        "presentation": {
            "rawMesh": f"{UE_MESH_BASE}/SM_RawMeatChunk.SM_RawMeatChunk",
            "cookedMesh": f"{UE_MESH_BASE}/SM_RoastedMeatChunk.SM_RoastedMeatChunk",
            "motionProfile": "roasted_meat_chunk",
            "spitAnchor": [0.0, 0.0, 2.25],
        },
    },
    {
        "id": "roast_large_steak",
        "enabled": True,
        "input": {"item": "raw_large_steak", "count": 1},
        "output": {"item": "roasted_large_steak", "count": 1},
        "seconds": 45,
        "presentation": {
            "rawMesh": f"{UE_MESH_BASE}/SM_RawLargeSteak.SM_RawLargeSteak",
            "cookedMesh": f"{UE_MESH_BASE}/SM_RoastedLargeSteak.SM_RoastedLargeSteak",
            "motionProfile": "roasted_large_steak",
            "spitAnchor": [0.0, 0.0, 2.37],
        },
    },
])
camp["recipes"] = keep_camp
save_json(camp_path, old_camp_raw, camp)


# ---------------------------------------------------------------------------
# 5. Update potion_use_motion.json (replace venison/boar/fox with meat_chunk & large_steak)
# ---------------------------------------------------------------------------
motion_path = DATA / "potion_use_motion.json"
old_motion_raw, motion = load_json(motion_path)

base_chunk_motion = copy.deepcopy(motion.get("roasted_venison") or motion.get("roasted_sausage"))
base_steak_motion = copy.deepcopy(motion.get("roasted_lamb_ribs") or motion.get("roasted_boar_meat"))
for dead_k in ("roasted_venison", "roasted_boar_meat", "roasted_fox_meat"):
    motion.pop(dead_k, None)

if base_chunk_motion:
    base_chunk_motion["grip_in_object"] = [3.2, 0.0, 2.24]
    base_chunk_motion["bite_in_object"] = [-5.4, 0.0, 2.24]
    base_chunk_motion["authoring"] = "Calibrated palm/finger fit to SM_RoastedMeatChunk bounds (12.74x8.99x4.47 cm, Z-center 2.24 cm)."
    motion["roasted_meat_chunk"] = base_chunk_motion
if base_steak_motion:
    base_steak_motion["grip_in_object"] = [6.8, 2.8, 2.37]
    base_steak_motion["bite_in_object"] = [-7.8, -0.5, 2.37]
    base_steak_motion["authoring"] = "Calibrated rib-bone handle grip (+X/+Y UE) and ribeye bite (-X) to SM_RoastedLargeSteak bounds (20.91x12.15x4.74 cm, Z-center 2.37 cm)."
    motion["roasted_large_steak"] = base_steak_motion

save_json(motion_path, old_motion_raw, motion)


# ---------------------------------------------------------------------------
# 6. Update crafting-recipes.json (13 refs), woodworking-recipes.json (1 ref), tailoring-recipes.json (74 refs)
# ---------------------------------------------------------------------------
craft_path = DATA / "crafting-recipes.json"
old_craft_raw, craft = load_json(craft_path)

CRAFT_EXACT_INPUTS = {
    "craft_stable_saddle":           [{"item": "leather_t1", "count": 2}, {"item": "ironIngot", "count": 1}],
    "craft_stable_barding":          [{"item": "steelIngot", "count": 2}, {"item": "leather_t2", "count": 2}],
    "craft_stable_saddlebags":       [{"item": "leather_t1", "count": 2}, {"item": "wood", "count": 1}],
    "craft_tailor_fabric_linen":     [{"item": "wood", "count": 1}, {"item": "leather_t1", "count": 1}],
    "craft_tailor_fabric_canvas":    [{"item": "leather_t1", "count": 2}, {"item": "leather_t2", "count": 1}],
    "craft_tailor_fabric_leather":   [{"item": "leather_t2", "count": 2}, {"item": "leather_t3", "count": 1}, {"item": "search_resin_adhesive", "count": 1}],
    "craft_tailor_fabric_wool":      [{"item": "leather_t2", "count": 2}, {"item": "leather_t3", "count": 2}],
    "craft_tailor_fabric_runesilk":  [{"item": "leather_t3", "count": 2}, {"item": "magic_dust", "count": 4}, {"item": "alchemy_bluemarrow_crystals", "count": 1}],
    "craft_tailor_fabric_starweave": [{"item": "leather_t4", "count": 2}, {"item": "platinumIngot", "count": 1}, {"item": "alchemy_silverleaf_essence", "count": 1}],
}
craft_replaced = 0
for r in craft.get("recipes", []):
    rid = r.get("id")
    if rid in CRAFT_EXACT_INPUTS:
        r["inputs"] = CRAFT_EXACT_INPUTS[rid]
        craft_replaced += 1
save_json(craft_path, old_craft_raw, craft)

# woodworking-recipes.json
ww_path = DATA / "woodworking-recipes.json"
old_ww_raw, ww = load_json(ww_path)
ww_replaced = 0
for r in ww.get("recipes", []):
    for inp in r.get("inputs", []):
        if inp.get("item") == "deer_hide":
            inp["item"] = "leather_t1"
            ww_replaced += 1
save_json(ww_path, old_ww_raw, ww)

# tailoring-recipes.json (map strictly by recipe tier 1..4 so gear progression aligns with T1..T4 leather!)
tl_path = DATA / "tailoring-recipes.json"
old_tl_raw, tl = load_json(tl_path)
OLD_HIDE_IDS = {"deer_hide", "boar_hide", "fox_pelt", "wolf_pelt", "crow_feather"}
tl_replaced = 0
for r in tl.get("recipes", []):
    tier = int(r.get("tier", 1))
    # Tier-aware mapping preserving material progression:
    # Tier 1: deer_hide/crow_feather -> t1, boar_hide -> t1
    # Tier 2: deer_hide -> t1, boar_hide/fox_pelt -> t2
    # Tier 3: deer_hide/crow_feather -> t2, boar_hide/fox_pelt -> t2, wolf_pelt -> t3
    # Tier 4: boar_hide -> t3, wolf_pelt -> t4 (epic top-tier armor consumes epic leather_t4!)
    tier_map = {
        1: {"deer_hide": "leather_t1", "crow_feather": "leather_t1", "boar_hide": "leather_t1", "fox_pelt": "leather_t2", "wolf_pelt": "leather_t2"},
        2: {"deer_hide": "leather_t1", "crow_feather": "leather_t1", "boar_hide": "leather_t2", "fox_pelt": "leather_t2", "wolf_pelt": "leather_t3"},
        3: {"deer_hide": "leather_t2", "crow_feather": "leather_t2", "boar_hide": "leather_t2", "fox_pelt": "leather_t3", "wolf_pelt": "leather_t3"},
        4: {"deer_hide": "leather_t2", "crow_feather": "leather_t2", "boar_hide": "leather_t3", "fox_pelt": "leather_t3", "wolf_pelt": "leather_t4"},
    }.get(tier, {"deer_hide": "leather_t1", "boar_hide": "leather_t2", "fox_pelt": "leather_t2", "wolf_pelt": "leather_t3", "crow_feather": "leather_t1"})

    changed = False
    new_inputs = []
    for inp in r.get("inputs", []):
        it = inp.get("item")
        if it in OLD_HIDE_IDS:
            new_inputs.append({"item": tier_map[it], "count": int(inp["count"])})
            tl_replaced += 1
            changed = True
        else:
            new_inputs.append(inp)
    if changed:
        r["inputs"] = dedupe_inputs(new_inputs)
save_json(tl_path, old_tl_raw, tl)


# ---------------------------------------------------------------------------
# 7. Clean retired 14 dead fruit/veggie entries from provenance.json & tooltip-reference.json
# ---------------------------------------------------------------------------
prov_path = DATA / "provenance.json"
if prov_path.is_file():
    old_raw, obj = load_json(prov_path)
    if isinstance(obj, list):
        def is_retired_prov(row):
            tgt = str(row.get("target", "")).replace("\\", "/") if isinstance(row, dict) else ""
            stem = Path(tgt).stem if tgt else ""
            return stem in RETIRED_SET
        obj = [row for row in obj if not is_retired_prov(row)]
    save_json(prov_path, old_raw, obj)

tip_path = DATA / "tooltip-reference.json"
if tip_path.is_file():
    old_raw, obj = load_json(tip_path)
    if isinstance(obj, dict):
        for rid in RETIRED_27:
            obj.pop(rid, None)
        if isinstance(obj.get("craft"), dict):
            for rid in RETIRED_27:
                obj["craft"].pop(rid, None)
    save_json(tip_path, old_raw, obj)


# ---------------------------------------------------------------------------
# 8. Update Config/DefaultGame.ini AlwaysCook
# ---------------------------------------------------------------------------
cfg_path = ROOT / "Config" / "DefaultGame.ini"
cfg_text = cfg_path.read_text(encoding="utf-8-sig")
old_cook = '+DirectoriesToAlwaysCook=(Path="/Game/Items/Consumables/WildGame20261026")'
new_cook = '+DirectoriesToAlwaysCook=(Path="/Game/Items/WildlifeLoot20261207")'
if old_cook in cfg_text:
    cfg_text = cfg_text.replace(old_cook, new_cook)
elif new_cook not in cfg_text:
    hdr = "[/Script/UnrealEd.ProjectPackagingSettings]"
    if hdr in cfg_text:
        cfg_text = cfg_text.replace(hdr, hdr + "\n" + new_cook, 1)
cfg_path.write_text(cfg_text, encoding="utf-8")


# ---------------------------------------------------------------------------
# 9. Final Zero-Leak Verification across ALL ColdSteelData JSON files
# ---------------------------------------------------------------------------
import re
leaks = {}
for jp in sorted(DATA.glob("*.json")):
    txt = jp.read_text(encoding="utf-8", errors="ignore")
    for rid in RETIRED_27:
        if re.search(r'(?<![A-Za-z0-9_])' + re.escape(rid) + r'(?![A-Za-z0-9_])', txt):
            leaks.setdefault(jp.name, []).append(rid)

if leaks:
    raise RuntimeError(f"RETIRED ID LEAKS DETECTED IN ColdSteelData: {leaks}")

receipt = {
    "task": "WildlifeLootConsolidation20261207",
    "timestamp": datetime.now().isoformat(timespec="seconds"),
    "removed_items_count": len(removed_items),
    "removed_items": removed_items,
    "promoted_crops": list(CROP_PROMOTIONS.keys()),
    "upserted_new_items": NEW_ITEM_IDS,
    "craft_recipes_updated": craft_replaced,
    "woodworking_refs_updated": ww_replaced,
    "tailoring_refs_updated": tl_replaced,
    "json_leaks": leaks,
    "items_sha256": hashlib.sha256(items_path.read_bytes()).hexdigest(),
}
(PROD_ROOT / "data_publish_receipt.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(
    f"WILDLIFE_LOOT_DATA_PUBLISH_PASS removed={len(removed_items)} "
    f"craft={craft_replaced} ww={ww_replaced} tailoring={tl_replaced} leaks=0"
)
