"""Publish Sovereign Arcane-Templar Heavy Plate-Robe (ArcaneTemplarSet20261202) safely and atomically into:
  - Content/ColdSteelData/Icons/ArcaneTemplarSet20261202/ue_arcane_templar_*.png (+ Icons/ue_arcane_templar_*.png)
  - Content/ColdSteelData/items.json (5 items, preserving BOM & existing entries)
  - Content/ColdSteelData/source-combat-items.json (live combat tuning mirror)
  - Content/ColdSteelData/modular_outfits.json (Jason & Kaitlin: Cuirass+ChaosClothRobe + 24 1P Sleeves,
    Gauntlets + 24 1P Hands, Leg Armor + 5 boot cuts, Boots + cross-trouser shoe_fit_meshes!)
  - Content/ColdSteelData/player_body.json (Jason & Kaitlin head_equipment[ue_arcane_templar_helmet] via config_transaction.py)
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

SET = P / "SourceAssets/ArcaneTemplarSet20261202"
CAT = P / "Content/ColdSteelData"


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

    # 1. Dual-path sync all 5 transparent PNG icons
    icon_receipt = {}
    for iid in (
        "ue_arcane_templar_helmet",
        "ue_arcane_templar_cuirass",
        "ue_arcane_templar_gauntlets",
        "ue_arcane_templar_legs",
        "ue_arcane_templar_boots",
    ):
        src = SET / "Icons" / f"{iid}.png"
        if not src.is_file():
            raise RuntimeError(f"Missing icon PNG: {src}")
        b = src.read_bytes()
        h = hashlib.sha256(b).hexdigest()
        for dst in (CAT / "Icons/ArcaneTemplarSet20261202" / f"{iid}.png", CAT / "Icons" / f"{iid}.png"):
            atomic_write_bytes(dst, b)
            icon_receipt[str(dst.relative_to(P))] = h
            print(f"ICON_SYNCED {dst.relative_to(P)} sha={h[:12]}", flush=True)

    # 2. Insert or update all 5 Arcane-Templar Heavy Plate-Robe items in items.json
    items_path = CAT / "items.json"
    raw_items = items_path.read_bytes()
    if not (before_dir / "items.before.json").exists():
        (before_dir / "items.before.json").write_bytes(raw_items)
    items_bom = raw_items.startswith(b"\xef\xbb\xbf")
    items_text = raw_items.decode("utf-8-sig")
    items_data = json.loads(items_text)

    at_set_desc = "苍穹秘典重铠五件套：集齐五件额外获得暴击抵抗 +15%、所有动作体力消耗 -15%。"
    new_items = {
        "ue_arcane_templar_helmet": {
            "id": "ue_arcane_templar_helmet",
            "name": "苍穹冠盔",
            "category": "equipment",
            "type": "头部装备",
            "equipSlot": "helmet",
            "stack_max": 1,
            "maxStack": 1,
            "price": 125,
            "grid_w": 2,
            "grid_h": 2,
            "defense": {"base": 26, "perEnhance": 2.2, "enhanceCurve": 0.32, "magicBase": 3, "magicPerEnhance": 0.95, "magicEnhanceCurve": 0.02},
            "enhancement": {"maxLevel": 10},
            "bonusStats": {"maxHpPercent": 0.06, "critRes": 8, "castSpeedPercent": 0.06},
            "bonusPerEnhance": {},
            "armorSet": "arcane_templar",
            "setBonusDesc": at_set_desc,
            "desc": "秘银白钢与烤蓝纵槽锻造的圣殿闭面冠盔。高耸穹顶脊梁环绕锤揲古金哥特尖刺额冠，窄视缝配六道尖拱呼吸槽、锁环护喉与古金滚边V形护项，专为近战施法圣殿骑士打造。",
            "ue_icon": "Icons/ArcaneTemplarSet20261202/ue_arcane_templar_helmet.png",
            "icon_fallback": "盔",
            "world_mesh": verify_pkg(saved_core["pickup"]["ue_arcane_templar_helmet"]["asset"]),
            "world_material": "",
            "ue_equipment_icon_mesh": "",
            "ue_icon_pitch": 0,
            "ue_icon_yaw": 0,
            "ue_icon_roll": 0,
        },
        "ue_arcane_templar_cuirass": {
            "id": "ue_arcane_templar_cuirass",
            "name": "苍穹秘典法袍胸铠",
            "category": "equipment",
            "type": "上衣",
            "equipSlot": "armor",
            "stack_max": 1,
            "maxStack": 1,
            "price": 210,
            "grid_w": 3,
            "grid_h": 4,
            "defense": {"base": 40, "perEnhance": 3.5, "enhanceCurve": 0.50, "magicBase": 7, "magicPerEnhance": 2.85, "magicEnhanceCurve": 0.06},
            "enhancement": {"maxLevel": 10},
            "bonusStats": {"maxHpPercent": 0.12, "con": 4, "critRes": 12, "magicCooldownPercent": -0.08, "moveSpeedPercent": -0.04},
            "bonusPerEnhance": {},
            "armorSet": "arcane_templar",
            "setBonusDesc": at_set_desc,
            "desc": "法袍与哥特全板重铠融合的魔战大礼甲。深鸦曜石重磅绒呢立领内衬暗红酒丝绸，左肩耸立尖拱护颈挡板，右肩斜披古金几何织锦披肩并扣以圆形锤金徽章；白银烤蓝双色纵槽胸甲配中央菱形金徽、平顺纵脊背甲、双层折面胯甲与前开后叉真实物理摆动法袍下摆。",
            "ue_icon": "Icons/ArcaneTemplarSet20261202/ue_arcane_templar_cuirass.png",
            "icon_fallback": "袍",
            "world_mesh": verify_pkg(saved_core["pickup"]["ue_arcane_templar_cuirass"]["asset"]),
            "world_material": "",
            "ue_equipment_icon_mesh": "",
            "ue_icon_pitch": 0,
            "ue_icon_yaw": 0,
            "ue_icon_roll": 0,
        },
        "ue_arcane_templar_gauntlets": {
            "id": "ue_arcane_templar_gauntlets",
            "name": "苍穹秘银护手",
            "category": "equipment",
            "type": "手套",
            "equipSlot": "gloves",
            "stack_max": 1,
            "maxStack": 1,
            "price": 75,
            "grid_w": 2,
            "grid_h": 2,
            "defense": {"base": 12, "perEnhance": 1.1, "enhanceCurve": 0.14, "magicBase": 2, "magicPerEnhance": 0.75, "magicEnhanceCurve": 0.02},
            "enhancement": {"maxLevel": 10},
            "bonusStats": {"meleeDamagePercent": 0.08, "castSpeedPercent": 0.06, "magicCostPercent": -0.05, "reloadSpeed": -0.06},
            "bonusPerEnhance": {},
            "armorSet": "arcane_templar",
            "setBonusDesc": at_set_desc,
            "desc": "秘银白钢纵槽沙漏阔口分指板甲护手。古金包边配双道哑光玄黑牛皮腕扣、古金指节护棱与五指独立铰接叠片，掌面保留贴合黑革便于持剑、结印与操控法书。",
            "ue_icon": "Icons/ArcaneTemplarSet20261202/ue_arcane_templar_gauntlets.png",
            "icon_fallback": "手",
            "world_mesh": verify_pkg(saved_core["pickup"]["ue_arcane_templar_gauntlets"]["asset"]),
            "world_material": "",
            "ue_equipment_icon_mesh": "",
            "ue_icon_pitch": 0,
            "ue_icon_yaw": 0,
            "ue_icon_roll": 0,
        },
        "ue_arcane_templar_legs": {
            "id": "ue_arcane_templar_legs",
            "name": "苍穹纵槽腿甲",
            "category": "equipment",
            "type": "裤装",
            "equipSlot": "pants",
            "stack_max": 1,
            "maxStack": 1,
            "price": 140,
            "grid_w": 2,
            "grid_h": 3,
            "defense": {"base": 24, "perEnhance": 2.1, "enhanceCurve": 0.28, "magicBase": 3, "magicPerEnhance": 1.00, "magicEnhanceCurve": 0.02},
            "enhancement": {"maxLevel": 10},
            "bonusStats": {"maxHpPercent": 0.06, "stunResist": 25, "magicCostPercent": -0.05, "moveSpeedPercent": -0.03},
            "bonusPerEnhance": {},
            "armorSet": "arcane_templar",
            "setBonusDesc": at_set_desc,
            "desc": "炭黑金线菱格绗缝内裤配暗钢锁环护裆、秘银烤蓝双色纵槽大腿甲与哥特尖脊护膝。随前开法袍下摆展露锋锐钢甲线条，小腿收口兼容各类战靴。",
            "ue_icon": "Icons/ArcaneTemplarSet20261202/ue_arcane_templar_legs.png",
            "icon_fallback": "腿",
            "world_mesh": verify_pkg(saved_core["pickup"]["ue_arcane_templar_legs"]["asset"]),
            "world_material": "",
            "ue_equipment_icon_mesh": "",
            "ue_icon_pitch": 0,
            "ue_icon_yaw": 0,
            "ue_icon_roll": 0,
        },
        "ue_arcane_templar_boots": {
            "id": "ue_arcane_templar_boots",
            "name": "苍穹尖头战靴",
            "category": "equipment",
            "type": "鞋靴",
            "equipSlot": "boots",
            "stack_max": 1,
            "maxStack": 1,
            "price": 115,
            "grid_w": 2,
            "grid_h": 3,
            "defense": {"base": 14, "perEnhance": 1.3, "enhanceCurve": 0.20, "magicBase": 3, "magicPerEnhance": 1.15, "magicEnhanceCurve": 0.03},
            "enhancement": {"maxLevel": 10},
            "bonusStats": {"stunResist": 25, "meleeStaminaCost": -0.05, "castSpeedPercent": 0.04, "moveSpeedPercent": -0.03},
            "bonusPerEnhance": {},
            "armorSet": "arcane_templar",
            "setBonusDesc": at_set_desc,
            "desc": "修长贴腿的秘银烤蓝双色纵槽闭合胫甲配古金滚边、双道玄黑牛皮腿扣与踝部古金转轴，下接叠片哥特尖头铁靴与深齿战底，可与多种裤装自由混搭。",
            "ue_icon": "Icons/ArcaneTemplarSet20261202/ue_arcane_templar_boots.png",
            "icon_fallback": "靴",
            "world_mesh": verify_pkg(saved_core["pickup"]["ue_arcane_templar_boots"]["asset"]),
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
    print("ITEMS_JSON_PUBLISHED: 5 arcane_templar items", flush=True)

    # 2b. Mirror definition-owned combat tuning into source-combat-items.json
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
    print("SOURCE_COMBAT_ITEMS_PUBLISHED: 5 arcane_templar items", flush=True)

    # 3. Publish into modular_outfits.json for BOTH Jason & Kaitlin!
    mod_path = CAT / "modular_outfits.json"
    raw_mod = mod_path.read_bytes()
    if not (before_dir / "modular_outfits.before.json").exists():
        (before_dir / "modular_outfits.before.json").write_bytes(raw_mod)
    mod_bom = raw_mod.startswith(b"\xef\xbb\xbf")
    mod_text = raw_mod.decode("utf-8-sig")
    mod_data = json.loads(mod_text)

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
            "appearance_family": "ArcaneTemplarSet20261202",
            "first_person_mode": "native_sleeves",
            "wear_mode": "arcane_templar_plate_robe",
            "cloth_simulation": "blue_mage_robe_v1",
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
            "appearance_family": "ArcaneTemplarSet20261202",
            "covers": [2],
            "rig_meshes": {body: verify_pkg(saved_gauntlets[body]["asset"]), **fp_gauntlets},
        }

        leg_default = verify_pkg(saved_core["legs"][f"legs_{body}"]["asset"])
        leg_boot = verify_pkg(saved_core["legs"][f"legs_boot_{body}"]["asset"])
        leg_short = verify_pkg(saved_core["legs"][f"legs_short_{body}"]["asset"])
        leg_high = verify_pkg(saved_core["legs"][f"legs_high_{body}"]["asset"])
        leg_tac = verify_pkg(saved_core["legs"][f"legs_tactical_{body}"]["asset"])
        legs_cfg = {
            "slot": 15,
            "part": "pants",
            "material": "",
            "appearance_family": "ArcaneTemplarSet20261202",
            "rig_meshes": {body: leg_default},
            "rig_world_covers": ref_pants.get("rig_world_covers", {body: [4, 5, 6, 7]}),
            "shoe_fit_meshes": {
                "ue_arcane_templar_boots": {body: leg_boot},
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
            "appearance_family": "ArcaneTemplarSet20261202",
            "rig_meshes": {body: verify_pkg(saved_core["boots"][body]["asset"])},
            "rig_world_covers": ref_boots.get("rig_world_covers", {body: [5, 6, 7]}),
        }

        for iid, cfg in (
            ("ue_arcane_templar_cuirass", cuirass_cfg),
            ("ue_arcane_templar_gauntlets", gauntlet_cfg),
            ("ue_arcane_templar_legs", legs_cfg),
            ("ue_arcane_templar_boots", boots_cfg),
        ):
            if iid in branch["items"]:
                mod_text = json_entries.replace(mod_text, prefix + ["items", iid], cfg)
            else:
                mod_text = json_entries.insert(mod_text, prefix + ["items"], iid, cfg)

        # Cross-register ue_arcane_templar_boots into existing trousers' shoe_fit_meshes
        for existing_pid, p_cfg in branch["items"].items():
            if existing_pid == "ue_arcane_templar_legs":
                continue
            if p_cfg.get("slot") == 15 and isinstance(p_cfg.get("shoe_fit_meshes"), dict):
                sfm = dict(p_cfg["shoe_fit_meshes"])
                fallback_fit = sfm.get("ue_knight_plate_boots") or sfm.get("ue_armored_boots") or sfm.get("ue_leather_boots") or sfm.get("ue_boots")
                if fallback_fit and "ue_arcane_templar_boots" not in sfm:
                    sfm["ue_arcane_templar_boots"] = fallback_fit
                    mod_text = json_entries.replace(mod_text, prefix + ["items", existing_pid, "shoe_fit_meshes"], sfm)

    json.loads(mod_text)
    atomic_write_bytes(mod_path, (b"\xef\xbb\xbf" if mod_bom else b"") + mod_text.encode("utf-8"))
    print("MODULAR_OUTFITS_PUBLISHED: Jason & Kaitlin cuirass(cloth)+sleeves/gauntlets/legs/boots", flush=True)

    # 4. Publish Helmet into player_body.json via official config_transaction.py!
    pb_path = CAT / "player_body.json"
    pb_before = pb_path.read_bytes()
    if not (before_dir / "player_body.before.json").exists():
        (before_dir / "player_body.before.json").write_bytes(pb_before)
    pb_doc = json.loads(pb_before.decode("utf-8-sig"))
    owned = []
    for body, head_key, keys in (
        ("Jason", "jason", ("head_equipment", "ue_arcane_templar_helmet")),
        ("Kaitlin", "kaitlin", ("body_variants", "kaitlin", "head_equipment", "ue_arcane_templar_helmet")),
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
    print("PLAYER_BODY_PUBLISHED: head_equipment[ue_arcane_templar_helmet] for Jason & Kaitlin", flush=True)

    (SET / "published.json").write_text(
        json.dumps(
            {
                "revision": "ArcaneTemplarSet20261202",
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
    print("ARCANE_TEMPLAR_PUBLISH_COMPLETE", flush=True)


if __name__ == "__main__":
    main()
