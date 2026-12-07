"""Transactional JSON Data Publisher for TS01-H Shadow Graphite Heavy Tactical 5-Piece Set.
Backs up all modified JSONs to `F:/FPSGAMEData/ArtProduction/HeavyTacticalSet20261207/Before/` first,
then atomically publishes:
  1. `Content/ColdSteelData/items.json` (5 independent heavy_tactical equipment entries)
  2. `Content/ColdSteelData/source-combat-items.json` (authoritative combat tuning entries)
  3. `Content/ColdSteelData/modular_outfits.json` (Jason + Kaitlin vest/pants/gloves/boots + 24 1P sleeves + 25 gloves + shoe_fits + slot-10 belt heavy_vest routes)
  4. `Content/ColdSteelData/player_body.json` (Jason + Kaitlin `ue_heavy_tactical_helmet` with `hat_hair_mode=deep_helmet`, `follow_body_pose=true`, `hide_head_mesh=false`, `first_person_overlay=MI_HelmetVisor_HeavyTactical`)
  5. `Content/ColdSteelData/tailoring-recipes.json` (5 Tier-4 tailoring recipes for heavy_tactical set)
"""
import copy
import json
import shutil
from pathlib import Path

P = Path(r"D:\FPS3D\FPSGAME")
DATA = P / "Content/ColdSteelData"
PROD = Path(r"F:/FPSGAMEData/ArtProduction/HeavyTacticalSet20261207")
BAK = PROD / "Before"
BAK.mkdir(parents=True, exist_ok=True)
DEST = "/Game/Characters/ModularOutfit20260924/HeavyTacticalSet20261207"

SET_ID = "heavy_tactical"
SET_NAME = "暗影重装战术套装"
SET_BONUS_DESC = "暗影重装战术五件套：集齐五件额外获得防御力 +15%、暴击抵抗 +16%、枪械后坐力 -10%、枪械稳定性 +12%、负面状态持续时间 -15%。"


def backup_and_load(fp):
    fp = Path(fp)
    bak = BAK / fp.name
    if not bak.exists():
        shutil.copy2(fp, bak)
    return json.loads(fp.read_text(encoding="utf-8-sig"))


def save_atomic(fp, obj):
    fp = Path(fp)
    tmp = fp.with_suffix(fp.suffix + ".writing")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(fp)


def main():
    rc = json.loads((PROD / "ue_import_receipt.json").read_text(encoding="utf-8"))

    # === 1 & 2. items.json + source-combat-items.json ===
    items_fp = DATA / "items.json"
    src_fp = DATA / "source-combat-items.json"
    items_db = backup_and_load(items_fp)
    src_db = backup_and_load(src_fp)

    new_items = {
        "ue_heavy_tactical_helmet": {
            "id": "ue_heavy_tactical_helmet",
            "name": "暗影防爆战术头盔",
            "category": "equipment",
            "type": "头部装备",
            "equipSlot": "helmet",
            "stack_max": 1,
            "maxStack": 1,
            "price": 145,
            "grid_w": 2,
            "grid_h": 2,
            "defense": {"base": 24, "perEnhance": 2.1, "enhanceCurve": 0.28, "magicBase": 2, "magicPerEnhance": 0.60, "magicEnhanceCurve": 0.02},
            "enhancement": {"maxLevel": 10},
            "bonusStats": {"maxHpPercent": 0.04, "critRes": 8, "stunResist": 10, "firearmStabilityPercent": 0.05, "moveSpeedPercent": -0.01, "castSpeedPercent": -0.05, "magicCostPercent": 0.04},
            "bonusPerEnhance": {},
            "armorSet": SET_ID,
            "setName": SET_NAME,
            "setBonusDesc": SET_BONUS_DESC,
            "desc": "暗影石墨 5 级防爆重盔。搭载弧面加厚透明聚碳酸酯防爆面罩、CNC 钛灰导轨双侧铰链与额部防水密封护檐，集成蜂窝网罩、Wilcox 夜视支座、ComTac 战术降噪耳机、侧轨 IR 战术灯、Hel-Star 6 顶灯及自适应下巴带。",
            "ue_icon": "Icons/HeavyTacticalSet20261207/ue_heavy_tactical_helmet.png",
            "icon_fallback": "盔",
            "world_mesh": rc["helmet"]["pickup"],
            "world_material": "",
            "ue_equipment_icon_mesh": "",
            "ue_icon_pitch": 0,
            "ue_icon_yaw": 0,
            "ue_icon_roll": 0,
        },
        "ue_heavy_tactical_vest": {
            "id": "ue_heavy_tactical_vest",
            "name": "暗影重装防弹甲",
            "category": "equipment",
            "type": "上身装备",
            "equipSlot": "armor",
            "stack_max": 1,
            "maxStack": 1,
            "price": 230,
            "grid_w": 3,
            "grid_h": 3,
            "defense": {"base": 42, "perEnhance": 3.6, "enhanceCurve": 0.48, "magicBase": 4, "magicPerEnhance": 1.60, "magicEnhanceCurve": 0.04},
            "enhancement": {"maxLevel": 10},
            "bonusStats": {"maxHpPercent": 0.07, "critRes": 10, "firearmRecoilPercent": -0.06, "moveSpeedPercent": -0.05, "castSpeedPercent": -0.05, "magicCostPercent": 0.06},
            "bonusPerEnhance": {},
            "armorSet": SET_ID,
            "setName": SET_NAME,
            "setBonusDesc": SET_BONUS_DESC,
            "desc": "5 级暗影石墨重型复合防弹甲与模块化战术胸挂。配备防弹护颈、双侧硬质复合肩甲、三联步枪弹匣胸挂、护腹护裆防弹板与下挂杂物包、肩带 PTT 通讯与暗红应急灯、腰侧电台与双联手枪弹匣、后背突击水袋包及左臂绑带式战术显示终端。",
            "ue_icon": "Icons/HeavyTacticalSet20261207/ue_heavy_tactical_vest.png",
            "icon_fallback": "甲",
            "world_mesh": rc["heavy_vest"]["pickup"],
            "world_material": "",
            "ue_equipment_icon_mesh": "",
            "ue_icon_pitch": 0,
            "ue_icon_yaw": 0,
            "ue_icon_roll": 0,
        },
        "ue_heavy_tactical_pants": {
            "id": "ue_heavy_tactical_pants",
            "name": "暗影重装战术裤",
            "category": "equipment",
            "type": "下身装备",
            "equipSlot": "pants",
            "stack_max": 1,
            "maxStack": 1,
            "price": 135,
            "grid_w": 2,
            "grid_h": 3,
            "defense": {"base": 22, "perEnhance": 2.0, "enhanceCurve": 0.26, "magicBase": 2, "magicPerEnhance": 0.60, "magicEnhanceCurve": 0.02},
            "enhancement": {"maxLevel": 10},
            "bonusStats": {"maxHpPercent": 0.04, "critRes": 6, "stunResist": 15, "firearmRecoilPercent": -0.04, "moveSpeedPercent": -0.03},
            "bonusPerEnhance": {},
            "armorSet": SET_ID,
            "setName": SET_NAME,
            "setBonusDesc": SET_BONUS_DESC,
            "desc": "暗影石墨重装作战长裤。采用防撕裂高密格子布与曜石风琴弹力裆膝插片，嵌装哑光硬壳复合防弹护膝、多格大腿工具袋及枪灰战术腰扣。",
            "ue_icon": "Icons/HeavyTacticalSet20261207/ue_heavy_tactical_pants.png",
            "icon_fallback": "裤",
            "world_mesh": rc["tgb"]["trousers"]["pickup"],
            "world_material": "",
            "ue_equipment_icon_mesh": "",
            "ue_icon_pitch": 0,
            "ue_icon_yaw": 0,
            "ue_icon_roll": 0,
        },
        "ue_heavy_tactical_gloves": {
            "id": "ue_heavy_tactical_gloves",
            "name": "暗影重装战术手套",
            "category": "equipment",
            "type": "手部装备",
            "equipSlot": "gloves",
            "stack_max": 1,
            "maxStack": 1,
            "price": 115,
            "grid_w": 2,
            "grid_h": 2,
            "defense": {"base": 13, "perEnhance": 1.2, "enhanceCurve": 0.14, "magicBase": 1, "magicPerEnhance": 0.45, "magicEnhanceCurve": 0.01},
            "enhancement": {"maxLevel": 10},
            "bonusStats": {"reloadSpeed": 0.06, "firearmStabilityPercent": 0.04, "castSpeedPercent": -0.04},
            "bonusPerEnhance": {},
            "armorSet": SET_ID,
            "setName": SET_NAME,
            "setBonusDesc": SET_BONUS_DESC,
            "desc": "暗影石墨碳纤维重装战术手套。指背嵌装 2×2 斜纹碳纤维护拳硬壳与 TS01-H 压纹护徽，掌心采用防滑炭灰磨砂麂皮与透气弹力指缝，兼顾防护与快速换弹手感。",
            "ue_icon": "Icons/HeavyTacticalSet20261207/ue_heavy_tactical_gloves.png",
            "icon_fallback": "手",
            "world_mesh": rc["tgb"]["gloves"]["pickup"],
            "world_material": "",
            "ue_equipment_icon_mesh": "",
            "ue_icon_pitch": 0,
            "ue_icon_yaw": 0,
            "ue_icon_roll": 0,
        },
        "ue_heavy_tactical_boots": {
            "id": "ue_heavy_tactical_boots",
            "name": "暗影重装战术靴",
            "category": "equipment",
            "type": "鞋靴装备",
            "equipSlot": "boots",
            "stack_max": 1,
            "maxStack": 1,
            "price": 120,
            "grid_w": 2,
            "grid_h": 3,
            "defense": {"base": 14, "perEnhance": 1.3, "enhanceCurve": 0.18, "magicBase": 2, "magicPerEnhance": 0.65, "magicEnhanceCurve": 0.02},
            "enhancement": {"maxLevel": 10},
            "bonusStats": {"stunResist": 15, "firearmStabilityPercent": 0.03, "moveSpeedPercent": -0.03},
            "bonusPerEnhance": {},
            "armorSet": SET_ID,
            "setName": SET_NAME,
            "setBonusDesc": SET_BONUS_DESC,
            "desc": "暗影石墨高帮重装突击作战靴。炭灰磨砂牛巴革拼接 1000D 弹道考杜拉靴筒、曜石 TPU 环抱护头与高抓地 Vibram 深齿大底，配钛灰快穿金属鞋带钩。",
            "ue_icon": "Icons/HeavyTacticalSet20261207/ue_heavy_tactical_boots.png",
            "icon_fallback": "靴",
            "world_mesh": rc["tgb"]["boots"]["pickup"],
            "world_material": "",
            "ue_equipment_icon_mesh": "",
            "ue_icon_pitch": 0,
            "ue_icon_yaw": 0,
            "ue_icon_roll": 0,
        },
    }

    for iid, entry in new_items.items():
        items_db[iid] = entry
        src_db[iid] = {
            "name": entry["name"],
            "armorSet": entry["armorSet"],
            "setName": entry["setName"],
            "setBonusDesc": entry["setBonusDesc"],
            "defense": entry["defense"],
            "enhancement": entry["enhancement"],
            "bonusStats": entry["bonusStats"],
            "bonusPerEnhance": {},
            "world_mesh": entry["world_mesh"],
            "ue_equipment_icon_mesh": "",
            "desc": entry["desc"],
        }
    save_atomic(items_fp, items_db)
    save_atomic(src_fp, src_db)
    print("PUBLISHED items.json & source-combat-items.json (5 heavy_tactical items)")

    # === 3. modular_outfits.json ===
    outfits_fp = DATA / "modular_outfits.json"
    outfits = backup_and_load(outfits_fp)

    for body_key, rig_name in (("Jason", "Jason"), ("Kaitlin", "Kaitlin")):
        tbl = outfits["items"] if body_key == "Jason" else outfits["body_variants"]["kaitlin"]["items"]
        src_vest = tbl["ue_modern_kevlar_vest"]
        src_pants = tbl["ue_modern_tactical_pants"]
        src_gloves = tbl["ue_modern_tactical_gloves"]
        src_boots = tbl["ue_modern_tactical_boots"]

        # A. Heavy Vest (+ 24 Shadow Graphite 1P sleeves + owner_body_meshes + bare_wrist_materials!)
        hv_rigs = dict(rc["heavy_vest"]["sleeves"])
        hv_rigs[rig_name] = rc["heavy_vest"]["wear"][rig_name]
        tbl["ue_heavy_tactical_vest"] = {
            "slot": 7,
            "part": "shirt",
            "material": "",
            "appearance_family": "TS01HHeavyTactical20261207",
            "first_person_mode": "native_sleeves",
            "wear_mode": "heavy_ballistic_armor_with_chest_rig",
            "covers": list(src_vest.get("covers", [0, 1, 3])),
            "world_covers": list(src_vest.get("world_covers", [0, 1, 3, 8, 9])),
            "bare_wrist_materials": copy.deepcopy(src_vest.get("bare_wrist_materials", {})),
            "base_material_overrides": {
                "Body": {
                    "0": f"{DEST}/Undershirt/Materials/M_H1_PS_Ripstop.M_H1_PS_Ripstop",
                    "1": f"{DEST}/Undershirt/Materials/M_H1_PS_Ripstop.M_H1_PS_Ripstop",
                    "3": f"{DEST}/Undershirt/Materials/M_H1_PS_Jersey.M_H1_PS_Jersey",
                }
            },
            "rig_meshes": hv_rigs,
            "owner_body_meshes": {rig_name: rc["heavy_vest"]["owner"][rig_name]},
        }

        # B. Heavy Trousers (+ all shoe_fit_meshes including exact `_tactical` cuff for ue_heavy_tactical_boots!)
        tr_map = rc["tgb"]["trousers"][rig_name]
        shoe_fits = {}
        for shoe_id, smap in src_pants.get("shoe_fit_meshes", {}).items():
            old_ref = smap.get(rig_name, "")
            if "_tactical_" in old_ref:
                shoe_fits[shoe_id] = {rig_name: tr_map.get("_tactical", tr_map["default"])}
            elif "_boot_" in old_ref:
                shoe_fits[shoe_id] = {rig_name: tr_map.get("_boot", tr_map["default"])}
            elif "_short_" in old_ref:
                shoe_fits[shoe_id] = {rig_name: tr_map.get("_short", tr_map["default"])}
            elif "_high_" in old_ref:
                shoe_fits[shoe_id] = {rig_name: tr_map.get("_high", tr_map["default"])}
            else:
                shoe_fits[shoe_id] = {rig_name: tr_map["default"]}
        shoe_fits["ue_heavy_tactical_boots"] = {rig_name: tr_map.get("_tactical", tr_map["default"])}
        tbl["ue_heavy_tactical_pants"] = {
            "slot": 15,
            "material": "",
            "appearance_family": "TS01HHeavyTactical20261207",
            "rig_meshes": {rig_name: tr_map["default"]},
            "rig_world_covers": copy.deepcopy(src_pants.get("rig_world_covers", {rig_name: [8, 10, 12, 14, 16]})),
            "shoe_fit_meshes": shoe_fits,
        }

        # C. Heavy Gloves (all 25 1P weapon + Body/Jason/Kaitlin rigs!)
        tbl["ue_heavy_tactical_gloves"] = {
            "slot": 3,
            "part": "gloves",
            "material": "",
            "appearance_family": "TS01HHeavyTactical20261207",
            "covers": list(src_gloves.get("covers", [])),
            "rig_meshes": dict(rc["tgb"]["gloves"][rig_name]),
        }

        # D. Heavy Boots
        tbl["ue_heavy_tactical_boots"] = {
            "slot": 13,
            "material": "",
            "appearance_family": "TS01HHeavyTactical20261207",
            "rig_meshes": {rig_name: rc["tgb"]["boots"][rig_name]},
            "rig_world_covers": copy.deepcopy(src_boots.get("rig_world_covers", {rig_name: [4, 11, 13, 15, 16]})),
        }

        # E. Register `ue_heavy_tactical_boots` in existing pants' `shoe_fit_meshes` (mirroring ue_modern_tactical_boots!)
        for pid, pentry in tbl.items():
            if not isinstance(pentry, dict):
                continue
            sfm = pentry.get("shoe_fit_meshes")
            if isinstance(sfm, dict) and "ue_modern_tactical_boots" in sfm and "ue_heavy_tactical_boots" not in sfm:
                sfm["ue_heavy_tactical_boots"] = copy.deepcopy(sfm["ue_modern_tactical_boots"])

        # F. Route all 4 Slot-10 Wearable Belts `shirt_fit_meshes["ue_heavy_tactical_vest"]` cleanly to wide heavy-armor fit!
        for bid in ("ue_tactical_magazine_belt", "ue_leather_quiver_belt", "ue_melee_combat_belt", "ue_arcane_conduit_belt"):
            bentry = tbl.get(bid)
            if isinstance(bentry, dict) and isinstance(bentry.get("shirt_fit_meshes"), dict):
                sf = bentry["shirt_fit_meshes"]
                if "ue_knight_plate_cuirass" in sf:
                    sf["ue_heavy_tactical_vest"] = copy.deepcopy(sf["ue_knight_plate_cuirass"])

    save_atomic(outfits_fp, outfits)
    print("PUBLISHED modular_outfits.json (Jason + Kaitlin full 4-body-piece + 24 sleeves + 25 gloves + belt/boot fits)")

    # === 4. player_body.json ===
    pb_fp = DATA / "player_body.json"
    pb = backup_and_load(pb_fp)
    visor_mi = f"{rc['visor_1p']}.{rc['visor_1p'].rsplit('/', 1)[-1]}"

    pb["head_equipment"]["ue_heavy_tactical_helmet"] = {
        "attach_bone": "head",
        "covers_scalp_hair": False,
        "hide_head_mesh": False,
        "hat_hair_mode": "deep_helmet",
        "skeletal_mesh": rc["helmet"]["Jason"]["asset"],
        "follow_body_pose": True,
        "first_person_overlay": visor_mi,
        "fits": {"jason": {"location": [0, 0, 0], "rotation": [0, 0, 0], "scale": [1, 1, 1]}},
    }
    pb["body_variants"]["kaitlin"]["head_equipment"]["ue_heavy_tactical_helmet"] = {
        "attach_bone": "head",
        "covers_scalp_hair": False,
        "hide_head_mesh": False,
        "hat_hair_mode": "deep_helmet",
        "skeletal_mesh": rc["helmet"]["Kaitlin"]["asset"],
        "follow_body_pose": True,
        "first_person_overlay": visor_mi,
        "fits": {"kaitlin": {"location": [0, 0, 0], "rotation": [0, 0, 0], "scale": [1, 1, 1]}},
    }
    # Propagate all 7 backpack *_by_shirt entries (world_mesh_by_shirt, rigid_pack.*, hanging_pack_by_shirt, backpack_motion.support_by_shirt)
    def _clone_shirt_entries(node):
        cnt = 0
        if isinstance(node, dict):
            if "ue_modern_kevlar_vest" in node and "ue_heavy_tactical_vest" not in node:
                node["ue_heavy_tactical_vest"] = copy.deepcopy(node["ue_modern_kevlar_vest"])
                cnt += 1
            for v in list(node.values()):
                cnt += _clone_shirt_entries(v)
        elif isinstance(node, list):
            for v in node:
                cnt += _clone_shirt_entries(v)
        return cnt

    bp_cloned = _clone_shirt_entries(pb.get("outfits", {})) + _clone_shirt_entries(
        pb.get("body_variants", {}).get("kaitlin", {}).get("outfits", {})
    )
    save_atomic(pb_fp, pb)
    print(f"PUBLISHED player_body.json (Jason + Kaitlin ue_heavy_tactical_helmet + Delta Force 1P glass visor + {bp_cloned} backpack *_by_shirt fits)")

    # === 5. tailoring-recipes.json ===
    tr_fp = DATA / "tailoring-recipes.json"
    tr = backup_and_load(tr_fp)
    recipes = tr.get("recipes", [])
    existing_ids = {r.get("id") for r in recipes}
    clone_pairs = [
        ("tailor_ue_modern_tactical_helmet", "tailor_ue_heavy_tactical_helmet", "ue_heavy_tactical_helmet", "暗影防爆战术头盔"),
        ("tailor_ue_modern_kevlar_vest",     "tailor_ue_heavy_tactical_vest",   "ue_heavy_tactical_vest",   "暗影重装防弹甲"),
        ("tailor_ue_modern_tactical_pants",  "tailor_ue_heavy_tactical_pants",  "ue_heavy_tactical_pants",  "暗影重装战术裤"),
        ("tailor_ue_modern_tactical_gloves", "tailor_ue_heavy_tactical_gloves", "ue_heavy_tactical_gloves", "暗影重装战术手套"),
        ("tailor_ue_modern_tactical_boots",  "tailor_ue_heavy_tactical_boots",  "ue_heavy_tactical_boots",  "暗影重装战术靴"),
    ]
    added_r = 0
    for src_rid, dst_rid, out_item, disp_name in clone_pairs:
        if dst_rid in existing_ids:
            continue
        base_r = next((r for r in recipes if r.get("id") == src_rid), None)
        if base_r:
            nr = copy.deepcopy(base_r)
            nr["id"] = dst_rid
            nr["output"] = out_item
            nr["name"] = disp_name
            nr["armorSet"] = SET_ID
            nr["setName"] = SET_NAME
            nr["patternType"] = f"silhouette_{out_item}"
            nr["tier"] = max(4, int(nr.get("tier", 3)) + 1)
            nr["difficulty"] = "宗师 · 五级重甲精裁"
            recipes.append(nr)
            added_r += 1
    tr["recipes"] = recipes
    save_atomic(tr_fp, tr)
    print(f"PUBLISHED tailoring-recipes.json (+{added_r} recipes)")
    print("PUBLISH_HEAVY_TACTICAL_DATA_COMPLETE")


if __name__ == "__main__":
    main()
