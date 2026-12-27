"""Authoritative generator for Special & Legendary Weapon Modification Blueprints (mod_plan_*).

Single source of truth:
  - Evaluates the exact ColdSteelModification::Tier(weapon, slot, option_id) rules from
    Source/FPSGAME/Weapons/GunsmithModificationTier.h across all live gunsmith JSON catalogs.
  - Emits clean, deterministic `mod_plan_*` items into Content/ColdSteelData/items.json
    (preserving all existing items, craft_plan_*, and generic template entries untouched)
    plus a manifest JSON under F:/FPSGAMEData/ArtProduction/SourceAssets/Items/EquipmentBlueprint/20261213-ModPlans/.

Usage:
  python generate_modification_plans.py --dry-run
  python generate_modification_plans.py --apply
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path

DATA_DIR = Path(r"D:/FPS3D/FPSGAME/Content/ColdSteelData")
ITEMS_JSON = DATA_DIR / "items.json"
OUT_MANIFEST = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Items/EquipmentBlueprint/20261213-ModPlans/modification_plans_manifest.json")

SPECIAL_ICON = "Icons/WovenScroll/mod_blueprint_special.png"
LEGENDARY_ICON = "Icons/WovenScroll/mod_blueprint_legendary.png"
SCROLL_MESH = "/Game/Items/MagicScroll/Woven/SM_WovenScroll.SM_WovenScroll"
SPECIAL_MAT = "/Game/Items/MagicScroll/Woven/MI_DesignGold.MI_DesignGold"
LEGENDARY_MAT = "/Game/Items/MagicScroll/Woven/MI_DesignRed.MI_DesignRed"

SLOT_LABELS_FALLBACK = {
    "optic": "瞄具",
    "muzzle": "枪口",
    "underbarrel": "下挂",
    "grip": "握把",
    "reargrip": "后握把",
    "grip_body": "握把本体",
    "magazine": "弹匣",
    "stock": "枪托",
    "body": "枪身/机匣",
    "bolt": "枪机拉柄",
    "trigger": "扳机",
    "tactical": "战术挂件",
    "tactical_secondary": "战术挂件",
    "blade_1": "刃身",
    "blade_2": "符文",
    "blade_material": "刃材",
    "guard": "护手",
    "pommel": "配重/柄尾",
    "lanyard": "刀绳/吊饰",
    "rune": "符文",
    "head_mount": "锤座",
    "hammer_heads": "锤头",
    "riser": "弓把",
    "stabilizer": "减震杆",
    "string": "弓弦",
    "sight": "瞄具",
    "crown": "杖冠",
    "head_crystal": "杖首魔晶",
    "tail_charm": "杖尾挂饰",
    "boss": "盾心",
    "wood_material": "盾面木料",
    "grip_strap": "握把绑带",
    "rim": "盾缘包边",
}


def eval_mod_tier(weapon: str, slot: str, opt_id: str) -> str:
    """1:1 exact mirror of ColdSteelModification::Tier(Weapon, SlotKey, Id) in GunsmithModificationTier.h."""
    if not opt_id or opt_id in ("false", "none", "factory", "default"):
        return "common"

    # Legendary & Special explicit rules (exact top-to-bottom order of GunsmithModificationTier.h)
    if weapon == "ue_akm" and slot == "body" and opt_id in ("iron_sturgeon_red_ridge", "black_falcon_chassis"):
        return "legendary"
    if weapon == "ue_a762" and slot == "body" and opt_id in ("a762_em_rail_system", "a762_amethyst_energy_system"):
        return "legendary"
    if weapon == "ue_apprentice_staff":
        if slot == "crown" and opt_id in ("spike_crown", "current_crown", "wreath_crown", "heat_crown"):
            return "legendary"
        if slot == "head_crystal" and opt_id in ("frozen_crystal", "magma_core", "jade_spirit_crystal", "storm_core"):
            return "special"
        if slot == "tail_charm" and opt_id in ("ice_soul_pendant", "thunder_bell", "purification_vine", "flame_pendant"):
            return "special"
        return "common"

    if weapon == "ue_zhanmadao" and slot == "grip" and opt_id == "pojun_longhaft":
        return "special"
    if slot == "underbarrel" and opt_id == "lmg_stability_foregrip" and weapon in ("ue_m249", "ue_lmg201", "ue_pkm_lowpoly"):
        return "special"
    if weapon == "ue_highland_claymore" and slot == "blade_1" and opt_id in ("highland_broadblade", "highland_ridge_piercer"):
        return "legendary"
    if weapon == "ue_forged_steel_greatsword" and slot == "blade_1" and opt_id in ("hollow_blade", "executioner_blade"):
        return "legendary"
    if weapon == "ue_forged_steel_greatsword" and slot == "pommel" and opt_id in ("ring_chain_pommel", "fishtail_pommel"):
        return "special"
    if weapon == "ue_tactical_hatchet" and slot == "blade_1" and opt_id in ("hatchet_ghost_scythe", "hatchet_falcon_edge"):
        return "legendary"
    if weapon == "ue_tactical_hatchet" and slot == "grip" and opt_id in ("hatchet_grip_long", "hatchet_grip_agile"):
        return "special"
    if weapon in ("ue_tactical_hatchet", "ue_kukri", "ue_crystal_dagger") and slot == "pommel" and opt_id in ("knife_pommel_chenheng", "knife_pommel_yangu"):
        return "special"
    if weapon == "ue_rune_sword" and slot == "blade_material" and opt_id in ("time_sand_gold", "frost_crystal"):
        return "legendary"
    if weapon == "ue_frost_crystal_sword" and slot == "blade_material" and opt_id in ("red_magic_crystal", "high_energy_magic_crystal"):
        return "special"
    if slot == "blade_material" and opt_id in ("damascus_steel", "meteoric_iron"):
        return "special"
    if weapon == "ue_highland_claymore" and slot == "blade_material" and opt_id in ("blackthorn_steel", "whitehart_mithril"):
        return "special"
    if weapon == "ue_tactical_hatchet" and slot == "lanyard" and opt_id in ("hatchet_lanyard_ember_wedge", "hatchet_lanyard_raven_whistle"):
        return "special"
    if weapon == "ue_kukri" and slot == "lanyard" and opt_id in ("kukri_lanyard_relentless", "kukri_lanyard_decisive"):
        return "legendary"
    if weapon == "ue_m24" and slot == "stock" and opt_id == "m24_carbon_spine_stock":
        return "special"
    if slot == "stock" and opt_id == "sniper_skeleton_stock" and weapon in ("ue_m24", "ue_svd", "ue_svch"):
        return "special"
    if weapon == "ue_m24" and slot == "body" and opt_id == "m24_advanced_action":
        return "special"
    if weapon == "ue_m24" and slot == "bolt" and opt_id == "m24_carbon_light_bolt":
        return "special"
    if weapon == "ue_thunder_god_hammer" and slot == "head_mount" and opt_id in ("guan_lei_seat", "ji_lei_seat"):
        return "legendary"
    if weapon == "ue_thunder_god_hammer" and slot == "pommel" and opt_id in ("lei_xi_pommel", "zhen_ting_pommel"):
        return "special"
    if weapon == "ue_thunder_god_hammer" and slot == "rune" and opt_id in ("lei_ming_rune", "hui_xiang_rune"):
        return "special"
    if weapon == "ue_thunder_god_hammer" and slot == "grip" and opt_id in ("static_field_grip", "coil_grip"):
        return "special"
    if weapon == "ue_kukri" and slot == "blade_1" and opt_id in ("hunter_blade", "canine_blade"):
        return "special"
    if weapon == "ue_crystal_dagger" and slot == "blade_2" and opt_id == "crystal_rune_astral_eclipse":
        return "legendary"
    if weapon == "ue_crystal_dagger" and slot == "blade_1" and opt_id in ("crescent_recurve_blade", "crystal_strata_blade"):
        return "special"
    if weapon == "bow_frontier_compound" and slot == "riser" and opt_id in ("frontier_eclipse", "frontier_aurora"):
        return "legendary"
    if weapon == "bow_frontier_compound" and slot == "stabilizer" and opt_id in ("shade_compact", "far_ridge"):
        return "special"
    if slot == "string" and opt_id in ("highland_mountain_echo", "highland_cadence"):
        return "special"
    if weapon == "bow_woodsteel" and slot == "sight" and opt_id == "highland_peakwatch_3_6x":
        return "special"
    if weapon == "bow_woodsteel" and slot == "riser" and opt_id in ("highland_far_peak", "highland_cloudpiercer"):
        return "special"
    if weapon in ("ue_steel_warhammer", "ue_runebound_warhammer", "ue_thunder_god_hammer") and slot == "head_mount" and opt_id in ("ancient_breaking_seal_seat", "storm_drive_seat", "conical_seat"):
        return "special"
    if weapon == "ue_runebound_warhammer" and slot == "pommel" and opt_id in ("empowered_mana_orb", "star_tide_core"):
        return "special"
    if weapon == "ue_runebound_warhammer" and slot == "rune" and opt_id in ("swift_mana_rune", "destruction_mana_rune"):
        return "special"
    if slot == "muzzle" and opt_id == "sniper_heavy_suppressor" and weapon in ("ue_svd", "ue_svch"):
        return "special"
    if slot == "muzzle" and opt_id == "sniper_zhiming" and weapon in ("ue_m24", "ue_svd", "ue_svch"):
        return "special"
    if weapon == "ue_rune_sword" and slot == "guard" and opt_id in ("twin_star_guard", "starfall_nexus_guard"):
        return "legendary"
    if weapon == "ue_saiga12k" and slot == "stock" and opt_id == "saiga12k_bump_stock":
        return "special"
    if weapon == "ue_saiga12k" and slot == "magazine" and opt_id == "saiga12k_drum20":
        return "legendary"
    if weapon == "ue_steel_warhammer" and slot == "hammer_heads" and opt_id == "meteor_core":
        return "legendary"
    if weapon == "ue_runebound_warhammer" and slot == "hammer_heads" and opt_id in ("star_oath_sealing_anvil", "final_toll_soul_bell"):
        return "legendary"
    if slot == "optic" and opt_id == "thermal_scope":
        return "legendary"
    if slot == "trigger" and opt_id == "legendary_full_auto_trigger" and weapon in ("ue_m1911", "ue_pit_viper2011"):
        return "legendary"
    if slot == "stock" and opt_id == "legendary_adjustable_tactical_stock":
        return "legendary"
    if slot in ("tactical", "tactical_secondary") and opt_id == "blessed_laser":
        return "legendary"
    if weapon == "ue_xuanchi_zhenyue" and slot == "blade_2" and opt_id in ("zhenmo_rune", "jingang_rune"):
        return "legendary"
    if weapon == "ue_zhanmadao" and slot == "blade_2" and opt_id == "beiwei_rune":
        return "special"
    if weapon == "ue_frost_crystal_sword" and slot == "blade_1" and opt_id in ("star_marrow", "rift_piercer"):
        return "legendary"
    if weapon == "ue_zhanmadao" and slot == "blade_2" and opt_id in ("chixiao_rune", "zhufeng_rune"):
        return "legendary"
    if slot == "hammer_heads" and opt_id == "pointed_hammer":
        return "special"
    if weapon == "ue_wooden_buckler":
        if slot == "boss" and opt_id in ("spiked_iron_boss", "lightweight_flat_boss", "openwork_lattice_boss"):
            return "special"
        if slot == "wood_material" and opt_id in ("tanned_leather_wrap", "ironwood_inlay", "conductive_silver_walnut"):
            return "special"
        if slot == "grip_strap" and opt_id in ("lightweight_wrapped_grip", "forged_steel_leather_grip"):
            return "special"
        if slot == "rim" and opt_id in ("notched_lightweight_rim", "serrated_bladed_rim"):
            return "special"

    # Trailing Special group
    if weapon == "ue_pit_viper2011" and slot == "reargrip" and opt_id == "pit_viper_vip_scales":
        return "special"
    if weapon == "ue_pit_viper2011" and slot == "muzzle" and opt_id == "pit_viper_si_compensator":
        return "special"
    if weapon == "ue_dan_wesson715" and slot == "reargrip" and opt_id == "dw715_target_wood_grip":
        return "special"
    if weapon == "ue_g18" and slot == "magazine" and opt_id == "g18_drum_50":
        return "special"
    if slot == "muzzle" and opt_id in ("shotgun_choke", "shotgun_birdcage_flash_hider", "shotgun_suppressor", "shotgun_duckbill"):
        return "special"
    if slot == "magazine" and ((weapon == "ue_super90" and opt_id == "super90_extended_tube") or (weapon == "ue_m870" and opt_id == "m870_tube_extension")):
        return "special"
    if weapon == "ue_m870" and slot == "trigger" and opt_id == "m870_lightweight_trigger_kit":
        return "special"
    if weapon in ("ue_frost_crystal_sword", "ue_rune_sword") and slot == "pommel" and opt_id in ("pommel_mana_orb", "ballast_rune"):
        return "special"
    if weapon == "ue_xuanchi_zhenyue" and slot == "guard" and opt_id == "panchi_zhanyue":
        return "special"
    if weapon == "ue_rsh12" and slot == "muzzle" and opt_id in ("rsh12_heavy_suppressor", "rsh12_large_caliber_brake"):
        return "special"
    if weapon == "ue_rsh12" and slot == "grip_body" and opt_id in ("rsh12_heavy_grip", "rsh12_quickdraw_grip"):
        return "special"
    if weapon == "ue_rsh12" and slot == "optic" and opt_id in ("rsh12_square_sight", "rsh12_tactical_square_sight"):
        return "special"
    if weapon == "ue_zhanmadao" and slot == "blade_1" and opt_id in ("yanling_edge", "tengyun_dragon"):
        return "special"
    if weapon in ("ue_tang_dao", "ue_xuanchi_zhenyue"):
        if slot == "blade_1" and opt_id in ("yanling_edge", "tengyun_dragon"):
            return "special"
        if slot == "blade_2" and opt_id in ("auspicious_cloud_rune", "mountain_rune"):
            return "special"
        if slot == "guard" and opt_id in ("xuan_cloud_dragon", "phoenix_feather"):
            return "special"
        if slot == "pommel" and opt_id in ("yanling_breaker", "tiger_mountain"):
            return "special"
    if weapon == "ue_highland_claymore":
        if slot == "blade_2" and opt_id in ("wild_rune", "highland_oath_rune"):
            return "special"
        if slot == "guard" and opt_id in ("highland_cloven_guard", "highland_gale_wing"):
            return "special"
        if slot == "pommel" and opt_id in ("highland_thorn_crown", "highland_gale_oath"):
            return "special"
    if weapon == "ue_frost_crystal_sword" and slot == "blade_2" and opt_id == "spirit_burst_rune":
        return "special"
    if weapon == "ue_rune_sword" and slot == "blade_2" and opt_id in ("golden_glow_rune", "silver_glow_rune"):
        return "special"
    if weapon == "ue_ash12":
        if slot == "muzzle" and opt_id in ("ash12_tactical_suppressor", "ash12_tactical_brake"):
            return "special"
        if slot == "stock" and opt_id == "ash12_cheek_rest":
            return "special"
    return "common"


def collect_all_gunsmith_options() -> list[dict]:
    """Reads all live gunsmith catalogs identically to UGunsmithSystem::Initialize()."""
    records: list[dict] = []
    seen_triples: set[tuple[str, str, str]] = set()

    def add_opt(w_id: str, w_name: str, slot: str, slot_label: str, opt: dict, source_file: str):
        opt_id = str(opt.get("id", "")).strip()
        if not opt_id:
            return
        norm_slot = "tactical" if slot == "tactical_secondary" else slot
        tier = eval_mod_tier(w_id, slot, opt_id)
        if tier == "common":
            return
        triple = (w_id, norm_slot, opt_id)
        if triple in seen_triples:
            return
        seen_triples.add(triple)
        effects = []
        for e in opt.get("effects", []):
            if isinstance(e, dict) and e.get("text"):
                effects.append(str(e["text"]).strip())
            elif isinstance(e, str) and e.strip():
                effects.append(e.strip())
        records.append({
            "weapon_id": w_id,
            "weapon_name": w_name,
            "slot": norm_slot,
            "slot_label": slot_label or SLOT_LABELS_FALLBACK.get(norm_slot, "配件"),
            "option_id": opt_id,
            "option_name": str(opt.get("name", opt_id)).strip(),
            "description": str(opt.get("description", "")).strip(),
            "effects": effects,
            "tier": tier,
            "source_file": source_file,
        })

    # 1. Firearms: gunsmith.json
    gs = json.loads((DATA_DIR / "gunsmith.json").read_text(encoding="utf-8"))
    slot_labels = dict(zip(gs.get("slots", []), gs.get("categories", [])))
    slot_labels["grip_body"] = "握把本体"
    common_opts = gs.get("common_options", {})
    lmg_opts = gs.get("lmg_options", {})

    for w in gs.get("weapons", []):
        w_id = w["id"]
        w_name = w.get("name", w_id)
        allowed = set(w.get("allowed", []))
        opts_by_slot = {k: list(v) for k, v in w.get("options", {}).items()}
        inherit_common = w.get("inherit_common_options", True)
        if inherit_common or w_id == "ue_m24":
            for sk, slist in common_opts.items():
                if not inherit_common and sk != "tactical":
                    continue
                allowed.add(sk)
                cur = opts_by_slot.setdefault(sk, [])
                existing = {x.get("id") for x in cur}
                for e in slist:
                    if e.get("id") not in existing:
                        cur.append(e)
        if w_id in ("ue_m249", "ue_lmg201", "ue_pkm_lowpoly"):
            for sk, slist in lmg_opts.items():
                allowed.add(sk)
                cur = opts_by_slot.setdefault(sk, [])
                existing = {x.get("id") for x in cur}
                for e in slist:
                    if e.get("id") not in existing:
                        cur.append(e)
        for sk in sorted(allowed):
            for opt in opts_by_slot.get(sk, []):
                add_opt(w_id, w_name, sk, slot_labels.get(sk, ""), opt, "gunsmith.json")

    # 2. All other gunsmith catalogs (melee, warhammer, bow, staff, shield, tools, daggers, etc.)
    other_files = [
        "melee-gunsmith.json",
        "crystal-dagger-gunsmith.json",
        "kukri-gunsmith.json",
        "tactical-hatchet-gunsmith.json",
        "warhammer-gunsmith.json",
        "runebound-warhammer-gunsmith.json",
        "thunder-god-hammer-gunsmith.json",
        "bow-gunsmith.json",
        "staff-gunsmith.json",
        "shield-gunsmith.json",
        "tool-gunsmith.json",
    ]
    # Also scan shared files referenced by melee/warhammer
    shared_opts_lookup: dict[str, dict] = {}
    for sf in ("shared-axe-blade-options.json", "shared-knife-blade-options.json", "shared-knife-component-options.json", "shared-sword-pommels.json", "common-hammer-grips.json", "common-hammer-heads.json", "common-hammer-pommels.json", "common-hammer-seats.json"):
        p = DATA_DIR / sf
        if p.exists():
            sd = json.loads(p.read_text(encoding="utf-8"))
            def index_shared(o):
                if isinstance(o, dict):
                    if "id" in o and "name" in o:
                        shared_opts_lookup[o["id"]] = o
                    for v in o.values():
                        index_shared(v)
                elif isinstance(o, list):
                    for v in o:
                        index_shared(v)
            index_shared(sd)

    for fn in other_files:
        p = DATA_DIR / fn
        if not p.exists():
            continue
        d = json.loads(p.read_text(encoding="utf-8"))
        # Resolve default weapon IDs belonging to this catalog file
        file_weapons: list[str] = []
        if isinstance(d.get("weapon"), str) and d["weapon"]:
            file_weapons = [d["weapon"]]
        elif isinstance(d.get("weapons"), list):
            for w in d["weapons"]:
                if isinstance(w, dict) and w.get("id"):
                    file_weapons.append(str(w["id"]))
                elif isinstance(w, str) and w:
                    file_weapons.append(w)

        for col in d.get("columns", []):
            if not isinstance(col, dict):
                continue
            sk = str(col.get("key", "")).strip()
            slot_label = str(col.get("name", "")).strip() or SLOT_LABELS_FALLBACK.get(sk, "配件")
            for opt in col.get("options", []):
                if not isinstance(opt, dict):
                    continue
                opt_weapons = opt.get("weapons")
                target_weapons = [str(x) for x in opt_weapons] if isinstance(opt_weapons, list) and opt_weapons else file_weapons
                for w_id in target_weapons:
                    add_opt(w_id, w_id, sk, slot_label, opt, fn)

    # Also check shared hammer/knife parts that C++ injects dynamically from shared JSON files!
    cpp_shared_injections = [
        ("ue_tactical_hatchet", "战术手斧", "pommel", "knife_pommel_chenheng", "shared-knife-component-options.json"),
        ("ue_kukri", "尼泊尔弯刀", "pommel", "knife_pommel_chenheng", "shared-knife-component-options.json"),
        ("ue_crystal_dagger", "蓝晶短匕", "pommel", "knife_pommel_chenheng", "shared-knife-component-options.json"),
        ("ue_tactical_hatchet", "战术手斧", "pommel", "knife_pommel_yangu", "shared-knife-component-options.json"),
        ("ue_kukri", "尼泊尔弯刀", "pommel", "knife_pommel_yangu", "shared-knife-component-options.json"),
        ("ue_crystal_dagger", "蓝晶短匕", "pommel", "knife_pommel_yangu", "shared-knife-component-options.json"),
        ("ue_steel_warhammer", "锻钢战锤", "head_mount", "ancient_breaking_seal_seat", "common-hammer-seats.json"),
        ("ue_runebound_warhammer", "符文战锤", "head_mount", "ancient_breaking_seal_seat", "common-hammer-seats.json"),
        ("ue_thunder_god_hammer", "雷神之锤", "head_mount", "ancient_breaking_seal_seat", "common-hammer-seats.json"),
        ("ue_steel_warhammer", "锻钢战锤", "head_mount", "storm_drive_seat", "common-hammer-seats.json"),
        ("ue_runebound_warhammer", "符文战锤", "head_mount", "storm_drive_seat", "common-hammer-seats.json"),
        ("ue_thunder_god_hammer", "雷神之锤", "head_mount", "storm_drive_seat", "common-hammer-seats.json"),
        ("ue_steel_warhammer", "锻钢战锤", "head_mount", "conical_seat", "common-hammer-seats.json"),
        ("ue_runebound_warhammer", "符文战锤", "head_mount", "conical_seat", "common-hammer-seats.json"),
        ("ue_thunder_god_hammer", "雷神之锤", "head_mount", "conical_seat", "common-hammer-seats.json"),
        ("ue_steel_warhammer", "锻钢战锤", "hammer_heads", "pointed_hammer", "common-hammer-heads.json"),
        ("ue_runebound_warhammer", "符文战锤", "hammer_heads", "pointed_hammer", "common-hammer-heads.json"),
        ("ue_thunder_god_hammer", "雷神之锤", "hammer_heads", "pointed_hammer", "common-hammer-heads.json"),
    ]
    for w_id, w_name, sk, oid, sf in cpp_shared_injections:
        opt = shared_opts_lookup.get(oid, {"id": oid, "name": oid})
        add_opt(w_id, w_name, sk, SLOT_LABELS_FALLBACK.get(sk, ""), opt, sf)

    return records


def build_plan_items(records: list[dict], existing_items: dict) -> tuple[dict[str, dict], list[dict]]:
    """Deduplicates genuinely shared multi-weapon options into 1 clean blueprint each,
    while keeping weapon-specific options scoped to their exact weapon.
    """
    # Group by (tier, slot, option_id)
    groups: dict[tuple[str, str, str], list[dict]] = defaultdict(list)
    for r in records:
        groups[(r["tier"], r["slot"], r["option_id"])].append(r)

    # Resolve canonical Chinese weapon names from items.json + bows.json + staffs.json + production_tools.json
    extra_names: dict[str, str] = {}
    for extra_fn in ("bows.json", "staffs.json", "production_tools.json"):
        ep = DATA_DIR / extra_fn
        if not ep.exists():
            continue
        ed = json.loads(ep.read_text(encoding="utf-8"))
        if isinstance(ed, dict):
            for k, v in ed.items():
                if isinstance(v, dict) and v.get("name"):
                    extra_names[str(v.get("id", k))] = str(v["name"])
            for list_key in ("bows", "staffs", "tools", "items", "weapons"):
                if isinstance(ed.get(list_key), list):
                    for row in ed[list_key]:
                        if isinstance(row, dict) and row.get("id") and row.get("name"):
                            extra_names[str(row["id"])] = str(row["name"])
        elif isinstance(ed, list):
            for row in ed:
                if isinstance(row, dict) and row.get("id") and row.get("name"):
                    extra_names[str(row["id"])] = str(row["name"])

    def weapon_cn(w_id: str, fallback: str) -> str:
        row = existing_items.get(w_id)
        if isinstance(row, dict) and row.get("name"):
            return str(row["name"])
        if w_id in extra_names:
            return extra_names[w_id]
        return fallback

    new_items: dict[str, dict] = {}
    manifest_rows: list[dict] = []

    for (tier, slot, opt_id), entries in sorted(groups.items(), key=lambda kv: (0 if kv[0][0] == "legendary" else 1, kv[0][1], kv[0][2])):
        weapons = sorted({e["weapon_id"] for e in entries})
        weapon_names = [weapon_cn(w, next(e["weapon_name"] for e in entries if e["weapon_id"] == w)) for w in weapons]
        rep = entries[0]
        opt_name = rep["option_name"]
        slot_label = rep["slot_label"]
        desc_body = rep["description"]
        effects = rep["effects"]

        # Truly universal / multi-weapon shared blueprints vs weapon-specific blueprints
        is_universal_wild = opt_id in (
            "thermal_scope", "blessed_laser", "legendary_adjustable_tactical_stock",
            "damascus_steel", "meteoric_iron",
            "shotgun_choke", "shotgun_birdcage_flash_hider", "shotgun_suppressor", "shotgun_duckbill",
            "highland_mountain_echo", "highland_cadence",
        )
        is_shared = is_universal_wild or len(weapons) > 1

        if is_shared:
            plan_id = f"mod_plan_shared_{slot}_{opt_id}"
            if len(weapons) >= 5 or is_universal_wild:
                scope_label = (
                    "通用枪械" if slot in ("optic", "stock", "tactical") else
                    "通用霰弹枪" if "shotgun" in opt_id else
                    "通用刀剑" if slot == "blade_material" else
                    "通用弓类" if slot == "string" else
                    "通用武器"
                )
            else:
                scope_label = " / ".join(weapon_names)
            title = f"改造设计图·{opt_name}"
        else:
            w_id = weapons[0]
            w_cn = weapon_names[0]
            plan_id = f"mod_plan_{w_id}_{slot}_{opt_id}"
            scope_label = w_cn
            title = f"改造设计图·{w_cn}·{opt_name}"

        is_leg = (tier == "legendary")
        ribbon_cn = "红绳" if is_leg else "金绳"
        tier_cn = "传说级改造" if is_leg else "特殊改造"
        effect_summary = "；".join(effects[:4]) if effects else desc_body
        full_desc = (
            f"{ribbon_cn}封装的【{tier_cn}】设计图（适用：{scope_label} · {slot_label}）。"
            f"在背包中右键使用，消耗一卷并记入《设计图册》，永久解锁工匠改造台的「{opt_name}」项目。"
            + (f" 效果：{effect_summary}。" if effect_summary else "")
            + " 已学会的设计图可在任意商店出售。"
        )

        # Match existing craft_plan_* + mod_blueprint_* conventions seamlessly
        item_entry = {
            "id": plan_id,
            "name": title,
            "type": "传说改造件设计图" if is_leg else "特殊改造件设计图",
            "category": "blueprint",
            "rarity": "legendary" if is_leg else "mythic",
            "grade": "legendary" if is_leg else "mythic",
            "modification_tier": tier,
            "mod_slot": slot,
            "mod_option": opt_id,
            "mod_option_name": opt_name,
            "mod_slot_label": slot_label,
            "mod_weapons": ["*"] if is_universal_wild else weapons,
            "mod_scope_label": scope_label,
            "grid_w": 1,
            "grid_h": 2,
            "stack": 1,
            "stack_max": 9,
            "maxStack": 9,
            "inventory_unit": "卷",
            "price": 800 if is_leg else 360,
            "sell_souls": 400 if is_leg else 180,
            "icon": LEGENDARY_ICON if is_leg else SPECIAL_ICON,
            "ue_icon": LEGENDARY_ICON if is_leg else SPECIAL_ICON,
            "icon_fallback": title,
            "world_mesh": SCROLL_MESH,
            "world_material": LEGENDARY_MAT if is_leg else SPECIAL_MAT,
            "desc": full_desc,
            "stats": [
                {"name": "改造档位", "value": tier_cn},
                {"name": "适用武器", "value": scope_label},
                {"name": "安装槽位", "value": slot_label},
            ],
        }
        new_items[plan_id] = item_entry
        manifest_rows.append({
            "id": plan_id,
            "name": title,
            "tier": tier,
            "slot": slot,
            "option_id": opt_id,
            "option_name": opt_name,
            "weapons": item_entry["mod_weapons"],
            "scope_label": scope_label,
            "sell_souls": item_entry["sell_souls"],
        })

    return new_items, manifest_rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    existing_items = json.loads(ITEMS_JSON.read_text(encoding="utf-8"))
    records = collect_all_gunsmith_options()
    new_items, manifest_rows = build_plan_items(records, existing_items)

    leg_cnt = sum(1 for r in manifest_rows if r["tier"] == "legendary")
    spec_cnt = sum(1 for r in manifest_rows if r["tier"] == "special")
    print(f"Extracted raw (weapon,slot,opt) non-common triples: {len(records)}")
    print(f"Generated unique modification blueprints: total={len(manifest_rows)} (legendary={leg_cnt}, special={spec_cnt})")

    for tier in ("legendary", "special"):
        print(f"\n--- {tier.upper()} ({sum(1 for r in manifest_rows if r['tier'] == tier)}) ---")
        for r in manifest_rows:
            if r["tier"] == tier:
                print(f"  {r['id']:54s} | {r['name']} | [{r['scope_label']} · {r['slot']}]")

    if args.apply:
        # Remove any stale previous mod_plan_* keys and insert fresh deterministic block
        cleaned = {k: v for k, v in existing_items.items() if not str(k).startswith("mod_plan_")}
        for k, v in new_items.items():
            cleaned[k] = v
        ITEMS_JSON.write_text(json.dumps(cleaned, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        OUT_MANIFEST.parent.mkdir(parents=True, exist_ok=True)
        OUT_MANIFEST.write_text(json.dumps({
            "schema_version": 1,
            "total": len(manifest_rows),
            "legendary": leg_cnt,
            "special": spec_cnt,
            "plans": manifest_rows,
        }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"\nAPPLIED {len(new_items)} mod_plan_* entries into {ITEMS_JSON}")
        print(f"Wrote manifest: {OUT_MANIFEST}")


if __name__ == "__main__":
    main()
