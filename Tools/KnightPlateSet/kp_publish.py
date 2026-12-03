"""Publish Knight Heavy Plate Armor (KnightPlateSet20261201) safely and atomically into:
  - Content/ColdSteelData/Icons/KnightPlateSet20261201/ue_knight_plate_*.png (+ Icons/ue_knight_plate_*.png)
  - Content/ColdSteelData/items.json (5 items, preserving BOM & existing entries)
  - Content/ColdSteelData/modular_outfits.json (Jason & Kaitlin: Cuirass + 24 1P Sleeves, Gauntlets + 24 1P Hands,
    Leg Armor + 5 boot cuts, Boots + cross-trouser shoe_fit_meshes mappings!)
  - Content/ColdSteelData/player_body.json (Jason & Kaitlin head_equipment[ue_knight_plate_helmet] via config_transaction.py)
  - Tools/GarmentWaist/policies.json (register ue_knight_plate_cuirass cleanly)
"""
import hashlib
import json
import os
import runpy
import sys
import tempfile
from pathlib import Path

P = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(P / "Tools/BrownLeatherSet"))
import json_entries

SET = P / "SourceAssets/KnightPlateSet20261201"
CAT = P / "Content/ColdSteelData"
BASE_GAME = "/Game/Characters/ModularOutfit20260924/KnightPlateSet20261201"
PATROL_GAME = "/Game/Characters/ModularOutfit20260924/ModernTacticalSet20261113/PatrolShirtR2"


def atomic_write_bytes(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(data)
        tpath = Path(tmp.name)
    try:
        os.replace(tpath, path)
    finally:
        tpath.unlink(missing_ok=True)


def verify_pkg(ref):
    disk = P / "Content" / (ref.removeprefix("/Game/").split(".")[0] + ".uasset")
    if not disk.is_file():
        raise RuntimeError(f"Missing UE package on disk: {disk} (ref={ref})")
    return ref


def main():
    before_dir = SET / "Before"
    before_dir.mkdir(parents=True, exist_ok=True)

    saved_core = json.loads((SET / "saved-core.json").read_bytes())
    saved_sleeves = json.loads((SET / "saved-sleeves.json").read_bytes())
    saved_gauntlets = json.loads((SET / "saved-gauntlets.json").read_bytes())

    # 1. Sync all 5 480x480 transparent UI icons to both deployed paths
    icon_receipt = {}
    for iid in (
        "ue_knight_plate_helmet",
        "ue_knight_plate_cuirass",
        "ue_knight_plate_gauntlets",
        "ue_knight_plate_legs",
        "ue_knight_plate_boots",
    ):
        src = SET / "Icons" / f"{iid}.png"
        if not src.is_file():
            raise RuntimeError(f"Missing icon PNG: {src}")
        b = src.read_bytes()
        h = hashlib.sha256(b).hexdigest()
        for dst in (CAT / "Icons/KnightPlateSet20261201" / f"{iid}.png", CAT / "Icons" / f"{iid}.png"):
            atomic_write_bytes(dst, b)
            icon_receipt[str(dst.relative_to(P))] = h
            print(f"ICON_SYNCED {dst.relative_to(P)} sha={h[:12]}", flush=True)

    # 2. Insert or update all 5 Knight Heavy Plate items in items.json
    items_path = CAT / "items.json"
    raw_items = items_path.read_bytes()
    if not (before_dir / "items.before.json").exists():
        (before_dir / "items.before.json").write_bytes(raw_items)
    items_bom = raw_items.startswith(b"\xef\xbb\xbf")
    items_text = raw_items.decode("utf-8-sig")
    items_data = json.loads(items_text)

    kp_set_desc = "骑士重板甲五件套：集齐五件额外获得暴击抵抗 +25%、负面状态持续时间 -25%。"
    new_items = {
        "ue_knight_plate_helmet": {
            "id": "ue_knight_plate_helmet",
            "name": "骑士护面盔",
            "category": "equipment",
            "type": "头部装备",
            "equipSlot": "helmet",
            "stack_max": 1,
            "maxStack": 1,
            "price": 110,
            "grid_w": 2,
            "grid_h": 2,
            "defense": {"base": 32, "perEnhance": 2.8, "enhanceCurve": 0.4},
            "enhancement": {"maxLevel": 10},
            "bonusStats": {"maxHpPercent": 0.08, "critRes": 10, "castSpeedPercent": -0.06},
            "bonusPerEnhance": {},
            "armorSet": "knight_plate",
            "setBonusDesc": kp_set_desc,
            "desc": "淬火暗钢锻造的实战哥特闭面护面盔。尖顶放射凹槽盔冠配窄视缝可掀面甲、做旧古铜眉边、呼吸孔与三层叠片护项，兼顾高防护与颈肩活动净空。",
            "ue_icon": "Icons/KnightPlateSet20261201/ue_knight_plate_helmet.png",
            "icon_fallback": "盔",
            "world_mesh": verify_pkg(saved_core["pickup"]["ue_knight_plate_helmet"]["asset"]),
            "world_material": "",
            "ue_equipment_icon_mesh": "",
            "ue_icon_pitch": 0,
            "ue_icon_yaw": 0,
            "ue_icon_roll": 0,
        },
        "ue_knight_plate_cuirass": {
            "id": "ue_knight_plate_cuirass",
            "name": "骑士板甲胸铠",
            "category": "equipment",
            "type": "上衣",
            "equipSlot": "armor",
            "stack_max": 1,
            "maxStack": 1,
            "price": 180,
            "grid_w": 3,
            "grid_h": 3,
            "defense": {"base": 50, "perEnhance": 4.4, "enhanceCurve": 0.62},
            "enhancement": {"maxLevel": 10},
            "bonusStats": {"maxHpPercent": 0.15, "con": 6, "critRes": 15, "moveSpeedPercent": -0.06, "meleeAttackSpeed": -0.05},
            "bonusPerEnhance": {},
            "armorSet": "knight_plate",
            "setBonusDesc": kp_set_desc,
            "desc": "淬火暗钢哥特全板胸铠与铰接臂甲。鼓腹中脊胸甲饰放射锻纹与古铜卷边，平顺背甲兼容各类背包；紧凑叠片护肩、扇翼护肘、双片铰接前臂甲与三层腹甲胯甲全套配齐，内衬深棕菱格棉甲与腋肘黑化锁环。",
            "ue_icon": "Icons/KnightPlateSet20261201/ue_knight_plate_cuirass.png",
            "icon_fallback": "甲",
            "world_mesh": verify_pkg(saved_core["pickup"]["ue_knight_plate_cuirass"]["asset"]),
            "world_material": "",
            "ue_equipment_icon_mesh": "",
            "ue_icon_pitch": 0,
            "ue_icon_yaw": 0,
            "ue_icon_roll": 0,
        },
        "ue_knight_plate_gauntlets": {
            "id": "ue_knight_plate_gauntlets",
            "name": "骑士板甲护手",
            "category": "equipment",
            "type": "手套",
            "equipSlot": "gloves",
            "stack_max": 1,
            "maxStack": 1,
            "price": 65,
            "grid_w": 2,
            "grid_h": 2,
            "defense": {"base": 15, "perEnhance": 1.4, "enhanceCurve": 0.18},
            "enhancement": {"maxLevel": 10},
            "bonusStats": {"meleeDamagePercent": 0.12, "str": 4, "reloadSpeed": -0.10, "bowDrawSpeed": -0.10, "castSpeedPercent": -0.06},
            "bonusPerEnhance": {},
            "armorSet": "knight_plate",
            "setBonusDesc": kp_set_desc,
            "desc": "沙漏阔口淬火暗钢分指板甲护手。古铜包边手腕套配双道深栗鞍革掌侧扣带、古铜指节防击棱与五指独立铰接叠片，掌面保留柔软鞍革以便持盾、握剑与瞄准操作。",
            "ue_icon": "Icons/KnightPlateSet20261201/ue_knight_plate_gauntlets.png",
            "icon_fallback": "手",
            "world_mesh": verify_pkg(saved_core["pickup"]["ue_knight_plate_gauntlets"]["asset"]),
            "world_material": "",
            "ue_equipment_icon_mesh": "",
            "ue_icon_pitch": 0,
            "ue_icon_yaw": 0,
            "ue_icon_roll": 0,
        },
        "ue_knight_plate_legs": {
            "id": "ue_knight_plate_legs",
            "name": "骑士腿甲衬裤",
            "category": "equipment",
            "type": "裤装",
            "equipSlot": "pants",
            "stack_max": 1,
            "maxStack": 1,
            "price": 125,
            "grid_w": 2,
            "grid_h": 3,
            "defense": {"base": 30, "perEnhance": 2.6, "enhanceCurve": 0.36},
            "enhancement": {"maxLevel": 10},
            "bonusStats": {"maxHpPercent": 0.07, "stunResist": 35, "moveSpeedPercent": -0.05},
            "bonusPerEnhance": {},
            "armorSet": "knight_plate",
            "setBonusDesc": kp_set_desc,
            "desc": "深棕菱格棉甲衬裤配黑化锁环护裆、前侧暗钢大腿甲与哥特扇翼折片护膝。双道深栗鞍革腿带固定，小腿收口可与各类战靴独立衔接。",
            "ue_icon": "Icons/KnightPlateSet20261201/ue_knight_plate_legs.png",
            "icon_fallback": "腿",
            "world_mesh": verify_pkg(saved_core["pickup"]["ue_knight_plate_legs"]["asset"]),
            "world_material": "",
            "ue_equipment_icon_mesh": "",
            "ue_icon_pitch": 0,
            "ue_icon_yaw": 0,
            "ue_icon_roll": 0,
        },
        "ue_knight_plate_boots": {
            "id": "ue_knight_plate_boots",
            "name": "骑士胫甲战靴",
            "category": "equipment",
            "type": "鞋靴",
            "equipSlot": "boots",
            "stack_max": 1,
            "maxStack": 1,
            "price": 105,
            "grid_w": 2,
            "grid_h": 3,
            "defense": {"base": 18, "perEnhance": 1.6, "enhanceCurve": 0.24},
            "enhancement": {"maxLevel": 10},
            "bonusStats": {"stunResist": 35, "meleeStaminaCost": -0.06, "moveSpeedPercent": -0.05},
            "bonusPerEnhance": {},
            "armorSet": "knight_plate",
            "setBonusDesc": kp_set_desc,
            "desc": "贴合小腿曲线的暗钢闭合胫甲配古铜滚边与双道深栗鞍革腿扣，踝部铜铆转轴衔接五层叠片铁靴与圆钝实战护头，下衬厚齿纹战底，可与多种长裤自由混搭。",
            "ue_icon": "Icons/KnightPlateSet20261201/ue_knight_plate_boots.png",
            "icon_fallback": "靴",
            "world_mesh": verify_pkg(saved_core["pickup"]["ue_knight_plate_boots"]["asset"]),
            "world_material": "",
            "ue_equipment_icon_mesh": "",
            "ue_icon_pitch": 0,
            "ue_icon_yaw": 0,
            "ue_icon_roll": 0,
        },
    }

    for iid, entry in new_items.items():
        if iid in items_data:
            items_text = json_entries.replace(items_text, [iid], entry)
        else:
            items_text = json_entries.insert(items_text, [], iid, entry)
    json.loads(items_text)
    atomic_write_bytes(items_path, (b"\xef\xbb\xbf" if items_bom else b"") + items_text.encode("utf-8"))
    print("ITEMS_JSON_PUBLISHED: 5 knight_plate items", flush=True)

    # 2b. Mirror definition-owned combat tuning into source-combat-items.json (so existing player saves update live!)
    sci_path = CAT / "source-combat-items.json"
    raw_sci = sci_path.read_bytes()
    if not (before_dir / "source-combat-items.before.json").exists():
        (before_dir / "source-combat-items.before.json").write_bytes(raw_sci)
    sci_bom = raw_sci.startswith(b"\xef\xbb\xbf")
    sci_text = raw_sci.decode("utf-8-sig")
    sci_data = json.loads(sci_text)
    for iid, entry in new_items.items():
        sci_entry = {
            "name": entry["name"],
            "defense": entry["defense"],
            "enhancement": entry["enhancement"],
            "bonusStats": entry["bonusStats"],
            "bonusPerEnhance": entry["bonusPerEnhance"],
            "armorSet": entry["armorSet"],
            "setBonusDesc": entry["setBonusDesc"],
        }
        if iid in sci_data:
            sci_text = json_entries.replace(sci_text, [iid], sci_entry)
        else:
            sci_text = json_entries.insert(sci_text, [], iid, sci_entry)
    json.loads(sci_text)
    atomic_write_bytes(sci_path, (b"\xef\xbb\xbf" if sci_bom else b"") + sci_text.encode("utf-8"))
    print("SOURCE_COMBAT_ITEMS_PUBLISHED: 5 knight_plate items", flush=True)

    # 3. Publish into modular_outfits.json for BOTH Jason & Kaitlin!
    mod_path = CAT / "modular_outfits.json"
    raw_mod = mod_path.read_bytes()
    if not (before_dir / "modular_outfits.before.json").exists():
        (before_dir / "modular_outfits.before.json").write_bytes(raw_mod)
    mod_bom = raw_mod.startswith(b"\xef\xbb\xbf")
    mod_text = raw_mod.decode("utf-8-sig")
    mod_data = json.loads(mod_text)

    # Shared 24 1P sleeve meshes & 24 1P gauntlet meshes
    fp_sleeves = {rig: verify_pkg(info["asset"]) for rig, info in saved_sleeves.items()}
    fp_gauntlets = {rig: verify_pkg(info["asset"]) for rig, info in saved_gauntlets.items() if rig not in ("Jason", "Kaitlin")}

    for body, prefix in (("Jason", []), ("Kaitlin", ["body_variants", "kaitlin"])):
        branch = mod_data if body == "Jason" else mod_data["body_variants"]["kaitlin"]
        ref_vest = branch["items"]["ue_modern_kevlar_vest"]
        ref_pants = branch["items"]["ue_modern_tactical_pants"]
        ref_boots = branch["items"]["ue_modern_tactical_boots"]

        world_cuirass = verify_pkg(saved_core["cuirass"][f"{body}_world"]["asset"])
        owner_cuirass = verify_pkg(saved_core["cuirass"][f"{body}_owner"]["asset"])

        cuirass_cfg = {
            "slot": 7,
            "part": "shirt",
            "material": "",
            "appearance_family": "KnightPlateSet20261201",
            "first_person_mode": "native_sleeves",
            "wear_mode": "gothic_plate_cuirass_and_vambraces",
            "covers": list(ref_vest.get("covers", [0, 1, 3])),
            "world_covers": list(ref_vest.get("world_covers", [0, 1, 3, 8, 9])),
            "base_material_overrides": ref_vest.get("base_material_overrides", {}),
            "bare_wrist_materials": ref_vest.get("bare_wrist_materials", {}),
            "rig_meshes": {body: world_cuirass, **fp_sleeves},
            "owner_body_meshes": {body: owner_cuirass},
        }

        gauntlet_cfg = {
            "slot": 3,
            "part": "gloves",
            "material": "",
            "appearance_family": "KnightPlateSet20261201",
            "covers": [2],
            "rig_meshes": {body: verify_pkg(saved_gauntlets[body]["asset"]), **fp_gauntlets},
        }

        # Map all footwear types cleanly to our 5 tailored leg-armor boot cuts!
        leg_default = verify_pkg(saved_core["legs"][f"legs_{body}"]["asset"])
        leg_boot = verify_pkg(saved_core["legs"][f"legs_boot_{body}"]["asset"])
        leg_short = verify_pkg(saved_core["legs"][f"legs_short_{body}"]["asset"])
        leg_high = verify_pkg(saved_core["legs"][f"legs_high_{body}"]["asset"])
        leg_tac = verify_pkg(saved_core["legs"][f"legs_tactical_{body}"]["asset"])
        legs_cfg = {
            "slot": 15,
            "part": "pants",
            "material": "",
            "appearance_family": "KnightPlateSet20261201",
            "rig_meshes": {body: leg_default},
            "rig_world_covers": ref_pants.get("rig_world_covers", {body: [4, 5, 6, 7]}),
            "shoe_fit_meshes": {
                "ue_knight_plate_boots": {body: leg_boot},
                "ue_armored_boots": {body: leg_boot},
                "ue_boots": {body: leg_short},
                "ue_st6_tactical_boots": {body: leg_short},
                "ue_leather_boots": {body: leg_high},
                "ue_blue_mage_boots": {body: leg_high},
                "ue_modern_tactical_boots": {body: leg_tac},
            },
        }

        boots_cfg = {
            "slot": 13,
            "part": "boots",
            "material": "",
            "appearance_family": "KnightPlateSet20261201",
            "rig_meshes": {body: verify_pkg(saved_core["boots"][body]["asset"])},
            "rig_world_covers": ref_boots.get("rig_world_covers", {body: [5, 6, 7]}),
        }

        for iid, cfg in (
            ("ue_knight_plate_cuirass", cuirass_cfg),
            ("ue_knight_plate_gauntlets", gauntlet_cfg),
            ("ue_knight_plate_legs", legs_cfg),
            ("ue_knight_plate_boots", boots_cfg),
        ):
            if iid in branch["items"]:
                mod_text = json_entries.replace(mod_text, prefix + ["items", iid], cfg)
            else:
                mod_text = json_entries.insert(mod_text, prefix + ["items"], iid, cfg)

        # Cross-register ue_knight_plate_boots into existing trousers' shoe_fit_meshes (copying their ue_armored_boots fit!)
        for existing_pid, p_cfg in branch["items"].items():
            if existing_pid == "ue_knight_plate_legs":
                continue
            if p_cfg.get("slot") == 15 and isinstance(p_cfg.get("shoe_fit_meshes"), dict):
                sfm = dict(p_cfg["shoe_fit_meshes"])
                fallback_fit = sfm.get("ue_armored_boots") or sfm.get("ue_leather_boots") or sfm.get("ue_boots")
                if fallback_fit and "ue_knight_plate_boots" not in sfm:
                    sfm["ue_knight_plate_boots"] = fallback_fit
                    mod_text = json_entries.replace(mod_text, prefix + ["items", existing_pid, "shoe_fit_meshes"], sfm)

    json.loads(mod_text)
    atomic_write_bytes(mod_path, (b"\xef\xbb\xbf" if mod_bom else b"") + mod_text.encode("utf-8"))
    print("MODULAR_OUTFITS_PUBLISHED: Jason & Kaitlin cuirass/sleeves/gauntlets/legs/boots", flush=True)

    # 4. Publish Helmet into player_body.json via official config_transaction.py!
    pb_path = CAT / "player_body.json"
    pb_before = pb_path.read_bytes()
    if not (before_dir / "player_body.before.json").exists():
        (before_dir / "player_body.before.json").write_bytes(pb_before)
    pb_doc = json.loads(pb_before.decode("utf-8-sig"))
    owned = []
    for body, head_key, keys in (
        ("Jason", "jason", ("head_equipment", "ue_knight_plate_helmet")),
        ("Kaitlin", "kaitlin", ("body_variants", "kaitlin", "head_equipment", "ue_knight_plate_helmet")),
    ):
        parent = pb_doc
        for k in keys[:-1]:
            parent = parent[k]
        parent[keys[-1]] = {
            "static_mesh": verify_pkg(saved_core["helmets"][body]["asset"]),
            "attach_bone": "head",
            "covers_scalp_hair": True,
            "hide_head_mesh": True,
            "fits": {
                head_key: {
                    "location": [0, 0, 0],
                    "rotation": [0, 0, 0],
                    "scale": [1, 1, 1],
                }
            },
        }
        owned.append(keys)
    pb_receipt = runpy.run_path(str(P / "Tools/PlayerBody/config_transaction.py"))["commit"](
        pb_path, pb_before, pb_doc, owned_paths=owned, producer=__file__
    )
    print("PLAYER_BODY_PUBLISHED: head_equipment[ue_knight_plate_helmet] for Jason & Kaitlin", flush=True)

    # Write final publication receipt
    (SET / "published.json").write_text(
        json.dumps(
            {
                "revision": "KnightPlateSet20261201",
                "items": list(new_items.keys()),
                "icons": icon_receipt,
                "sleeves_1p_count": len(fp_sleeves),
                "gauntlets_1p_count": len(fp_gauntlets),
                "player_body_receipt": pb_receipt,
                "runtime_tested": False,
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    print("KNIGHT_PLATE_PUBLISH_COMPLETE", flush=True)


if __name__ == "__main__":
    main()
