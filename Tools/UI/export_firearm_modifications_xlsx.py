#!/usr/bin/env python3
"""
Export the complete FPSGAME firearm modification catalog from authoritative game data
(Content/ColdSteelData/gunsmith.json + items.json + C++ GunsmithModificationTier.h /
GunsmithSystem.cpp / GunsmithRefitMode.h rules) into a structured, styled Excel workbook.

Output (WORKFLOW.md §4.1):
  D:/FPS3D/FPSGAME/Docs/Weapons/枪械改造件总表_20261227.xlsx
"""

from __future__ import annotations

import json
import math
import os
import re
from collections import defaultdict
from pathlib import Path
from typing import Any

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

PROJECT_ROOT = Path(r"D:\FPS3D\FPSGAME")
GUNSMITH_PATH = PROJECT_ROOT / "Content" / "ColdSteelData" / "gunsmith.json"
ITEMS_PATH = PROJECT_ROOT / "Content" / "ColdSteelData" / "items.json"
DEFAULT_OUTPUT = PROJECT_ROOT / "Docs" / "Weapons" / "枪械改造件总表_20261227.xlsx"

# ---------------------------------------------------------------------------
# Authoritative C++ rules mirrored 1:1 from Source/FPSGAME/Weapons/*.h/.cpp
# ---------------------------------------------------------------------------
THERMAL_UNSUPPORTED = {
    "ue_m1911", "ue_g18", "ue_pit_viper2011",
    "ue_dan_wesson715", "ue_rsh12", "ue_desert_eagle",
}
EOTH_UNSUPPORTED = {
    "ue_m1911", "ue_m1911_nightjar", "ue_g18",
    "ue_pit_viper2011", "ue_dan_wesson715", "ue_desert_eagle",
}
LPVO_UNSUPPORTED = {
    "ue_m1911", "ue_m1911_nightjar", "ue_g18",
    "ue_pit_viper2011", "ue_dan_wesson715", "ue_rsh12", "ue_desert_eagle",
}
LMG_SUPPORTED = {"ue_m249", "ue_lmg201", "ue_pkm_lowpoly"}
TACTICAL_SECONDARY_SUPPORTED = {
    "ue_akm", "ue_qbz191", "ue_ash12", "ue_a762", "ue_svd",
    "ue_svch", "ue_pkm_lowpoly", "ue_lmg201", "ue_hk416", "ue_saiga12k",
}

WEAPON_CLASS_ORDER = [
    "突击步枪",
    "精确射手步枪",
    "栓动狙击枪",
    "轻机枪",
    "霰弹枪",
    "半自动/全自动手枪",
    "左轮手枪",
]

WEAPON_CLASS_MAP = {
    "ue_m4a1": "突击步枪",
    "ue_akm": "突击步枪",
    "ue_qbz191": "突击步枪",
    "ue_hk416": "突击步枪",
    "ue_m16a2": "突击步枪",
    "ue_a762": "突击步枪",
    "ue_ash12": "突击步枪",
    "ue_svd": "精确射手步枪",
    "ue_svch": "精确射手步枪",
    "ue_m24": "栓动狙击枪",
    "ue_m249": "轻机枪",
    "ue_pkm_lowpoly": "轻机枪",
    "ue_lmg201": "轻机枪",
    "ue_super90": "霰弹枪",
    "ue_m870": "霰弹枪",
    "ue_saiga12k": "霰弹枪",
    "ue_m1911": "半自动/全自动手枪",
    "ue_pit_viper2011": "半自动/全自动手枪",
    "ue_g18": "半自动/全自动手枪",
    "ue_desert_eagle": "半自动/全自动手枪",
    "ue_dan_wesson715": "左轮手枪",
    "ue_rsh12": "左轮手枪",
}

AMMO_LABEL_MAP = {
    "ammo_556": "5.56×45mm",
    "ammo_762": "7.62×39mm",
    "ammo_58": "5.8×42mm",
    "ammo_762x54": "7.62×54mmR",
    "ammo_pkm_762": "7.62×54mmR",
    "ammo_pkm_762x54r": "7.62×54mmR",
    "ammo_308": "7.62×51mm (.308)",
    "ammo_m24_762": "7.62×51mm (.308)",
    "ammo_m24_762x51": "7.62×51mm (.308)",
    "ammo_127": "12.7×55mm",
    "ammo_12g": "12 Gauge 霰弹",
    "ammo_9mm": "9×19mm",
    "ammo_9": "9×19mm",
    "ammo_45acp": ".45 ACP",
    "ammo_357": ".357 Magnum",
    "ammo_50ae": ".50 AE",
}

SLOT_ORDER = [
    "body", "optic", "muzzle", "magazine", "underbarrel",
    "stock", "reargrip", "grip_body", "tactical",
    "trigger", "bolt", "bipod", "reload_device",
]

TIER_ORDER = {"传说级改造": 0, "特殊改造": 1, "普通改造": 2, "原厂默认": 3}

STAT_KEY_CN = {
    "ads_percent": "开镜耗时",
    "recoil_mult": "后坐力倍率",
    "shake_mult": "镜头抖动倍率",
    "stability_mult": "稳定性倍率",
    "equip_speed_bonus": "切枪速度",
    "shot_damage_mult": "单发伤害倍率",
    "physical_damage_mult": "物理伤害倍率",
    "physical_attack_mult": "物理攻击倍率",
    "physical_armor_penetration": "物理护甲穿透",
    "semi_auto_only": "锁定半自动",
    "crit_damage_bonus": "暴击伤害加成",
    "critical_stun_seconds": "暴击眩晕时长",
    "fire_interval_mult": "射击间隔倍率",
    "fire_interval_seconds": "固定射击间隔",
    "bullet_speed_mult": "子弹速度倍率",
    "hip_spread_mult": "腰射散布倍率",
    "pellet_spread_mult": "弹丸散布倍率",
    "range_mult": "有效射程倍率",
    "reload_mult": "换弹耗时倍率",
    "empty_reload_mult": "空仓换弹倍率",
    "mag_delta": "弹匣容量变化",
}


def compute_tier(weapon_id: str, slot: str, opt_id: str) -> str:
    """Exact mirror of ColdSteelModification::Tier in GunsmithModificationTier.h."""
    if slot == "magazine" and weapon_id in ("ue_qbz191", "ue_lmg201") and opt_id in (
        "qbz191_obsidian_magazine", "polymer_extended_magazine"
    ):
        return "特殊改造"
    if weapon_id == "ue_qbz191":
        if slot == "body" and opt_id in ("qbz191_obsidian_system", "qbz191_argent_system"):
            return "传说级改造"
        if (slot, opt_id) in {
            ("stock", "qbz191_obsidian_stock"), ("magazine", "qbz191_obsidian_magazine"),
            ("reargrip", "qbz191_obsidian_grip"), ("muzzle", "qbz191_obsidian_brake"),
            ("stock", "qbz191_argent_stock"), ("reargrip", "qbz191_argent_grip"),
            ("muzzle", "qbz191_argent_brake"),
        }:
            return "特殊改造"
    if weapon_id == "ue_ash12" and slot == "body" and opt_id in ("ash12_eclipse_x_system", "ash12_roseline_system"):
        return "传说级改造"
    if weapon_id == "ue_akm" and slot == "body" and opt_id in ("iron_sturgeon_red_ridge", "black_falcon_chassis"):
        return "传说级改造"
    if weapon_id == "ue_a762" and slot == "body" and opt_id in ("a762_em_rail_system", "a762_amethyst_energy_system"):
        return "传说级改造"
    if weapon_id == "ue_m4a1" and slot == "body" and opt_id in ("m4a1_frost_arcane_system", "m4a1_energy_accelerator_system"):
        return "传说级改造"
    if weapon_id == "ue_hk416" and slot == "body" and opt_id in ("hk416_silent_hunter_system", "hk416_heavy_hydraulic_system"):
        return "传说级改造"
    if weapon_id == "ue_m16a2" and slot == "body" and opt_id in ("m16a2_dawn_verdict_system", "m16a2_astral_orrery_system"):
        return "传说级改造"
    if weapon_id == "ue_ash12" and (
        (slot == "stock" and opt_id in ("ash12_eclipse_cheek", "ash12_roseline_cheek"))
        or (slot == "magazine" and opt_id in (
            "ash12_eclipse_magazine", "ash12_eclipse_long_magazine",
            "ash12_roseline_magazine", "ash12_roseline_long_magazine",
        ))
    ):
        return "特殊改造"
    if weapon_id == "ue_m4a1" and (
        (slot == "stock" and opt_id == "m4a1_energy_accel_stock")
        or (slot == "magazine" and opt_id in ("m4a1_energy_accel_magazine", "m4a1_energy_accel_ext_magazine"))
    ):
        return "特殊改造"
    if slot == "underbarrel" and opt_id == "lmg_stability_foregrip" and weapon_id in LMG_SUPPORTED:
        return "特殊改造"
    if weapon_id == "ue_m24" and (
        (slot == "stock" and opt_id == "m24_carbon_spine_stock")
        or (slot == "body" and opt_id == "m24_advanced_action")
        or (slot == "bolt" and opt_id == "m24_carbon_light_bolt")
    ):
        return "特殊改造"
    if slot == "stock" and opt_id == "sniper_skeleton_stock" and weapon_id in ("ue_m24", "ue_svd", "ue_svch"):
        return "特殊改造"
    if slot == "muzzle" and opt_id == "sniper_heavy_suppressor" and weapon_id in ("ue_svd", "ue_svch"):
        return "特殊改造"
    if slot == "muzzle" and opt_id == "sniper_zhiming" and weapon_id in ("ue_m24", "ue_svd", "ue_svch"):
        return "特殊改造"
    if weapon_id == "ue_saiga12k" and slot == "stock" and opt_id == "saiga12k_bump_stock":
        return "特殊改造"
    if weapon_id == "ue_saiga12k" and slot == "magazine" and opt_id == "saiga12k_drum20":
        return "传说级改造"
    if slot == "optic" and opt_id == "thermal_scope":
        return "传说级改造"
    if slot == "muzzle" and opt_id == "vex_30m_heavy":
        return "传说级改造"
    if slot == "muzzle" and opt_id in ("multi_caliber_suppressor", "titanium_brake"):
        return "特殊改造"
    if slot == "stock" and opt_id == "qr_performance":
        return "特殊改造"
    if slot == "trigger" and opt_id == "legendary_full_auto_trigger" and weapon_id in ("ue_m1911", "ue_pit_viper2011"):
        return "传说级改造"
    if slot == "stock" and opt_id == "legendary_adjustable_tactical_stock":
        return "传说级改造"
    if slot in ("tactical", "tactical_secondary") and opt_id == "blessed_laser":
        return "传说级改造"
    if (weapon_id == "ue_pit_viper2011" and slot == "reargrip" and opt_id == "pit_viper_vip_scales"):
        return "特殊改造"
    if (weapon_id == "ue_pit_viper2011" and slot == "muzzle" and opt_id == "pit_viper_si_compensator"):
        return "特殊改造"
    if (weapon_id == "ue_dan_wesson715" and slot == "reargrip" and opt_id == "dw715_target_wood_grip"):
        return "特殊改造"
    if (weapon_id == "ue_g18" and slot == "magazine" and opt_id == "g18_drum_50"):
        return "特殊改造"
    if slot == "muzzle" and opt_id in (
        "shotgun_choke", "shotgun_birdcage_flash_hider", "shotgun_suppressor", "shotgun_duckbill"
    ):
        return "特殊改造"
    if slot == "magazine" and (
        (weapon_id == "ue_super90" and opt_id == "super90_extended_tube")
        or (weapon_id == "ue_m870" and opt_id == "m870_tube_extension")
    ):
        return "特殊改造"
    if weapon_id == "ue_m870" and slot == "trigger" and opt_id == "m870_lightweight_trigger_kit":
        return "特殊改造"
    if weapon_id == "ue_rsh12" and (
        (slot == "muzzle" and opt_id in ("rsh12_heavy_suppressor", "rsh12_large_caliber_brake"))
        or (slot == "grip_body" and opt_id in ("rsh12_heavy_grip", "rsh12_quickdraw_grip"))
        or (slot == "optic" and opt_id in ("rsh12_square_sight", "rsh12_tactical_square_sight"))
    ):
        return "特殊改造"
    if weapon_id == "ue_ash12" and (
        (slot == "muzzle" and opt_id in ("ash12_tactical_suppressor", "ash12_tactical_brake"))
        or (slot == "stock" and opt_id == "ash12_cheek_rest")
    ):
        return "特殊改造"
    return "普通改造"


def bundled_body_owner(weapon_id: str, slot: str, opt_id: str) -> str | None:
    """Return owner legendary body display name if this part is auto-unlocked with a body."""
    if weapon_id == "ue_qbz191":
        if (slot, opt_id) in {
            ("stock", "qbz191_obsidian_stock"), ("magazine", "qbz191_obsidian_magazine"),
            ("reargrip", "qbz191_obsidian_grip"), ("muzzle", "qbz191_obsidian_brake"),
        }:
            return "碳纤维螺旋过热系统"
        if (slot, opt_id) in {
            ("stock", "qbz191_argent_stock"), ("reargrip", "qbz191_argent_grip"),
            ("muzzle", "qbz191_argent_brake"),
        }:
            return "散热鳞甲枪机系统"
    if weapon_id == "ue_ash12":
        if (slot, opt_id) in {
            ("stock", "ash12_eclipse_cheek"), ("magazine", "ash12_eclipse_magazine"),
            ("magazine", "ash12_eclipse_long_magazine"),
        }:
            return "蚀日 · ECLIPSE-X"
        if (slot, opt_id) in {
            ("stock", "ash12_roseline_cheek"), ("magazine", "ash12_roseline_magazine"),
            ("magazine", "ash12_roseline_long_magazine"),
        }:
            return "蔷薇线 · ROSELINE"
    if weapon_id == "ue_m4a1" and slot == "magazine" and opt_id == "m4a1_energy_accel_magazine":
        return "能量加速系统"
    return None


def normalize_effect_text(raw: str) -> str:
    """Mirror ColdSteelGunsmithText::NormalizeSpacingAndSigns."""
    t = raw.strip().replace("＋", "+").replace("−", "-").replace("－", "-")
    if not t:
        return ""
    sign_idx = -1
    for i in range(1, len(t)):
        if t[i] in "+-" and i + 1 < len(t) and t[i + 1].isdigit():
            sign_idx = i
            break
    if sign_idx != -1:
        prefix = t[:sign_idx].rstrip()
        suffix = t[sign_idx:].strip()
        for unit in ("发", "ms", "cm", "m/s", "层"):
            if suffix.endswith(unit) and len(suffix) > len(unit) and suffix[-len(unit) - 1].isdigit():
                suffix = suffix[:-len(unit)] + " " + unit
        if suffix.endswith("s") and not suffix.endswith("ms") and not suffix.endswith("m/s") and len(suffix) > 1 and suffix[-2].isdigit():
            suffix = suffix[:-1] + " s"
        if suffix.endswith("m") and not suffix.endswith("cm") and len(suffix) > 1 and suffix[-2].isdigit():
            suffix = suffix[:-1] + " m"
        t = f"{prefix} {suffix}"
    return t


def format_effects(effects: list[dict[str, Any]]) -> str:
    lines = []
    for e in effects or []:
        txt = normalize_effect_text(e.get("text", ""))
        if not txt:
            continue
        ben = e.get("benefit", 0)
        mark = "▲ " if ben > 0 else ("▼ " if ben < 0 else "· ")
        lines.append(f"{mark}{txt}")
    return "\n".join(lines) if lines else "无数值修正（视野/外观适配）"


def format_special_effects(specials: list[str]) -> str:
    cleaned = [s.strip() for s in (specials or []) if s and s.strip()]
    if not cleaned:
        return "—"
    if len(cleaned) == 1:
        return cleaned[0]
    return "\n".join(f"{i + 1}. {s}" for i, s in enumerate(cleaned))


def format_stats_raw(stats: dict[str, Any]) -> str:
    if not stats:
        return "—"
    parts = []
    for k in sorted(stats.keys()):
        v = stats[k]
        cn = STAT_KEY_CN.get(k, k)
        if k == "semi_auto_only":
            if v:
                parts.append(f"{cn}=是")
        elif k in ("ads_percent", "equip_speed_bonus", "physical_armor_penetration", "crit_damage_bonus"):
            pct = float(v) * 100.0
            parts.append(f"{cn}={pct:+.1f}%".replace(".0%", "%"))
        elif k == "mag_delta":
            parts.append(f"{cn}={int(v):+d} 发")
        elif k == "fire_interval_seconds":
            parts.append(f"{cn}={float(v)*1000:.0f} ms")
        elif k == "critical_stun_seconds":
            parts.append(f"{cn}={float(v):g} s")
        else:
            parts.append(f"{cn}=×{float(v):.4g}")
    return "；".join(parts) if parts else "—"


def format_unlock_cost(tier: str, is_factory_default: bool, bundle_owner: str | None, plan_id: str) -> str:
    if is_factory_default:
        return "原厂自带（免解锁；换回 100 魂）"
    if tier == "传说级改造":
        return "红色传说设计图｜解锁 2000 魂 / 更换 500 魂"
    if tier == "特殊改造":
        if bundle_owner and not plan_id:
            return f"随「{bundle_owner}」解锁（免费附带；更换 200 魂）"
        if bundle_owner and plan_id:
            return f"金色特殊设计图 或 随「{bundle_owner}」解锁｜1000 魂 / 换 200 魂"
        return "金色特殊设计图｜解锁 1000 魂 / 更换 200 魂"
    return "免设计图｜解锁 500 魂 / 更换 100 魂"


def build_catalog():
    g = json.loads(GUNSMITH_PATH.read_text(encoding="utf-8"))
    items = json.loads(ITEMS_PATH.read_text(encoding="utf-8"))

    slot_cn_map = dict(zip(g["slots"], g["categories"]))
    slot_cn_map["grip_body"] = "握把本体"

    # Build mod_plan lookup
    plan_lookup: dict[tuple[str, str, str], tuple[str, str]] = {}
    for pid, pdata in items.items():
        if not isinstance(pdata, dict) or not pid.startswith("mod_plan_"):
            continue
        pslot = pdata.get("mod_slot", "")
        popt = pdata.get("mod_option", "")
        pname = pdata.get("name", pid)
        for pw in pdata.get("mod_weapons", []):
            plan_lookup[(pw, pslot, popt)] = (pid, pname)

    def find_plan(weapon_id: str, slot: str, opt_id: str) -> tuple[str, str]:
        if (weapon_id, slot, opt_id) in plan_lookup:
            return plan_lookup[(weapon_id, slot, opt_id)]
        if ("*", slot, opt_id) in plan_lookup:
            return plan_lookup[("*", slot, opt_id)]
        return ("", "")

    weapons_meta = []
    per_weapon_records = []

    for w in g["weapons"]:
        wid = w["id"]
        wname = w["name"]
        wclass = WEAPON_CLASS_MAP.get(wid, "其他枪械")
        allowed = list(w.get("allowed", []))
        options = {k: list(v) for k, v in w.get("options", {}).items()}
        origins = {(k, e["id"]): "weapon" for k, arr in options.items() for e in arr}

        inherit_common = w.get("inherit_common_options", True)
        if inherit_common or wid == "ue_m24":
            for slot, arr in g.get("common_options", {}).items():
                if (not inherit_common) and slot != "tactical":
                    continue
                if slot not in allowed:
                    allowed.append(slot)
                merged = list(options.get(slot, []))
                for entry in arr:
                    oid = entry["id"]
                    if slot == "optic" and oid == "thermal_scope" and wid in THERMAL_UNSUPPORTED:
                        continue
                    if slot == "optic" and oid == "eoth_holographic" and wid in EOTH_UNSUPPORTED:
                        continue
                    if slot == "optic" and oid == "lpvo_1_6x" and wid in LPVO_UNSUPPORTED:
                        continue
                    if not any(x["id"] == oid for x in merged):
                        merged.append(entry)
                        origins[(slot, oid)] = "common_options"
                options[slot] = merged

        if wid in LMG_SUPPORTED:
            for slot, arr in g.get("lmg_options", {}).items():
                if slot not in allowed:
                    allowed.append(slot)
                merged = list(options.get(slot, []))
                for entry in arr:
                    oid = entry["id"]
                    if not any(x["id"] == oid for x in merged):
                        merged.append(entry)
                        origins[(slot, oid)] = "lmg_options"
                options[slot] = merged

        has_pistol_grip_surface = False
        pgs = w.get("pistol_grip_surface")
        if isinstance(pgs, dict) and pgs.get("mesh"):
            has_pistol_grip_surface = True
            merged = list(g.get("pistol_grip_surface_options", []))
            for e in merged:
                origins[("reargrip", e["id"])] = "pistol_grip_surface_options"
            for e in pgs.get("exclusive_options", []):
                merged.append(e)
                origins[("reargrip", e["id"])] = "pistol_grip_exclusive"
            options["reargrip"] = merged
            if "reargrip" not in allowed:
                allowed.append("reargrip")

        default_parts = w.get("default_parts", {})
        base = w.get("base", {})
        ammo_id = base.get("ammo_item_id", "")

        weapons_meta.append({
            "id": wid,
            "name": wname,
            "class": wclass,
            "ammo": AMMO_LABEL_MAP.get(ammo_id, ammo_id),
            "mag_size": base.get("mag_size", ""),
            "damage": base.get("damage", ""),
            "allowed_slots": [s for s in allowed if s != "tactical_secondary"],
            "dual_tactical": wid in TACTICAL_SECONDARY_SUPPORTED,
            "toughness_damage": bool(w.get("toughness_damage", False)),
            "toughness_range_limited": bool(w.get("toughness_range_limited", False)),
            "hit_stagger": bool(w.get("hit_stagger", False)),
        })

        for slot in allowed:
            if slot == "tactical_secondary":
                continue
            for entry in options.get(slot, []):
                oid = entry["id"]
                if slot == "optic" and oid == "thermal_scope" and wid in THERMAL_UNSUPPORTED:
                    continue
                if slot == "optic" and oid == "eoth_holographic" and wid in EOTH_UNSUPPORTED:
                    continue
                if slot == "optic" and oid == "lpvo_1_6x" and wid in LPVO_UNSUPPORTED:
                    continue
                if oid in ("false", "none", ""):
                    continue

                is_default = (default_parts.get(slot) == oid)
                # Skip empty factory default stock m24_cheekrest (zero stats & zero specials)
                if is_default and not entry.get("effects") and not entry.get("special_effects") and not entry.get("stats"):
                    continue

                slot_label = slot_cn_map.get(slot, slot)
                if slot == "reargrip" and has_pistol_grip_surface:
                    slot_label = "握把防滑纹"
                elif wid == "ue_m24" and slot == "stock":
                    slot_label = "枪托"

                tier = "原厂默认" if (is_default and wid == "ue_m24" and oid == "m24_custom_scope_6x") else compute_tier(wid, slot, oid)
                bundle_owner = bundled_body_owner(wid, slot, oid)
                plan_id, plan_name = find_plan(wid, slot, oid)
                desc = (entry.get("description") or "").strip()
                app = (entry.get("appearance") or "").strip()
                note_text = desc if (desc and app and app in desc) else ("；".join(x for x in (desc, app) if x) or "—")

                per_weapon_records.append({
                    "weapon_id": wid,
                    "weapon_name": wname,
                    "weapon_class": wclass,
                    "slot": slot,
                    "slot_label": slot_label,
                    "opt_id": oid,
                    "name": entry.get("name", oid),
                    "tier": tier,
                    "is_default": is_default,
                    "bundle_owner": bundle_owner,
                    "plan_id": plan_id,
                    "plan_name": plan_name,
                    "effects_raw": entry.get("effects", []),
                    "effects_text": format_effects(entry.get("effects", [])),
                    "specials_raw": entry.get("special_effects", []),
                    "specials_text": format_special_effects(entry.get("special_effects", [])),
                    "has_special": bool(entry.get("special_effects")),
                    "stats_raw": entry.get("stats", {}),
                    "stats_text": format_stats_raw(entry.get("stats", {})),
                    "desc_text": note_text,
                    "unlock_text": format_unlock_cost(tier, is_default, bundle_owner, plan_id),
                    "origin": origins.get((slot, oid), "weapon"),
                })

    # Determine shared vs exclusive by unique (slot, opt_id)
    by_pair = defaultdict(list)
    for rec in per_weapon_records:
        by_pair[(rec["slot"], rec["opt_id"])].append(rec)

    def classify_scope(slot: str, opt_id: str, recs: list[dict]) -> str:
        n = len(recs)
        if n == 1:
            r = recs[0]
            if r["is_default"]:
                return "枪械专属（原厂自带）"
            if r["bundle_owner"]:
                return "枪械专属（套件联动）"
            return "枪械专属"
        # n >= 2: distinguish broad universal (>=7 guns) vs subclass/multi-gun shared (2..6 guns)
        if n >= 7:
            return "全枪/长枪通用"
        return "同类多枪共用"

    # Annotate scope onto per_weapon_records
    for (slot, oid), recs in by_pair.items():
        scope = classify_scope(slot, oid, recs)
        for r in recs:
            r["scope"] = scope
            r["scope_broad"] = "枪械专属" if len(recs) == 1 else ("全枪/长枪通用" if len(recs) >= 7 else "同类多枪共用")

    # Build deduplicated Shared table (splitting by distinct effect/stat variant if any differ!)
    shared_rows = []
    exclusive_rows = []

    for (slot, oid), recs in by_pair.items():
        if len(recs) == 1:
            r = recs[0]
            exclusive_rows.append({
                "scope": r["scope"],
                "scope_broad": "枪械专属",
                "weapon_class": r["weapon_class"],
                "weapon_names": r["weapon_name"],
                "weapon_count": 1,
                "slot": slot,
                "slot_label": r["slot_label"],
                "opt_id": oid,
                "name": r["name"],
                "tier": r["tier"],
                "unlock_text": r["unlock_text"],
                "effects_text": r["effects_text"],
                "specials_text": r["specials_text"],
                "has_special": "是" if r["has_special"] else "否",
                "stats_text": r["stats_text"],
                "desc_text": r["desc_text"],
                "id_pair": f"{slot} / {oid}" + (f"\n图纸: {r['plan_id']}" if r["plan_id"] else ""),
            })
        else:
            # Group by exact (effects_text, specials_text, stats_text, tier) so varying subclasses never lose precision
            variant_groups = defaultdict(list)
            for r in recs:
                sig = (r["effects_text"], r["specials_text"], r["stats_text"], r["tier"])
                variant_groups[sig].append(r)

            multi_variant = len(variant_groups) > 1
            for sig, vrecs in variant_groups.items():
                first = vrecs[0]
                wnames = [x["weapon_name"] for x in sorted(
                    vrecs, key=lambda x: (WEAPON_CLASS_ORDER.index(x["weapon_class"]), x["weapon_name"])
                )]
                classes_present = sorted(
                    set(x["weapon_class"] for x in vrecs),
                    key=lambda c: WEAPON_CLASS_ORDER.index(c),
                )
                # Concise human-friendly scope description
                if len(wnames) >= 20:
                    scope_desc = f"全枪系通用（{len(wnames)} 把）：" + "、".join(wnames)
                elif len(wnames) >= 14:
                    scope_desc = f"长枪通用（{len(wnames)} 把）：" + "、".join(wnames)
                else:
                    scope_desc = f"{'/'.join(classes_present)}（{len(wnames)} 把）：" + "、".join(wnames)

                # Name suffix when split by subclass variant
                disp_name = first["name"]
                if multi_variant:
                    if len(wnames) <= 3:
                        disp_name = f"{first['name']}（{' / '.join(wnames)}）"
                    else:
                        disp_name = f"{first['name']}（{'/'.join(classes_present)}）"

                # Check if factory default on any gun (e.g., hk416_stock / hk416_reargrip)
                def_guns = [x["weapon_name"] for x in vrecs if x["is_default"]]
                unlock_str = first["unlock_text"]
                if def_guns:
                    unlock_str = f"{'、'.join(def_guns)} 原厂自带；其余枪械：{format_unlock_cost(first['tier'], False, None, first['plan_id'])}"

                # Check if bundled on QBZ-191 while also usable on 201
                if oid == "qbz191_obsidian_magazine":
                    unlock_str = "金色特殊设计图｜1000 魂 / 换 200 魂（QBZ-191 装「碳纤维螺旋过热系统」自动附带）"

                # Prefer canonical/longest description
                best_desc = max((x["desc_text"] for x in vrecs), key=len)
                if slot == "tactical":
                    best_desc = best_desc + "\n注：10 把长枪支持双战术挂件槽（同装双镭射仅取最高阶生效）。"

                plan_ids = sorted(set(x["plan_id"] for x in vrecs if x["plan_id"]))
                id_str = f"{slot} / {oid}" + (f"\n图纸: {' / '.join(plan_ids)}" if plan_ids else "")

                shared_rows.append({
                    "scope": "全枪/长枪通用" if len(recs) >= 7 else "同类多枪共用",
                    "scope_broad": "全枪/长枪通用" if len(recs) >= 7 else "同类多枪共用",
                    "weapon_class": " / ".join(classes_present),
                    "weapon_names": scope_desc,
                    "weapon_count": len(wnames),
                    "slot": slot,
                    "slot_label": first["slot_label"],
                    "opt_id": oid,
                    "name": disp_name,
                    "tier": first["tier"],
                    "unlock_text": unlock_str,
                    "effects_text": first["effects_text"],
                    "specials_text": first["specials_text"],
                    "has_special": "是" if first["has_special"] else "否",
                    "stats_text": first["stats_text"],
                    "desc_text": best_desc,
                    "id_pair": id_str,
                })

    # Sort cleanly
    shared_rows.sort(key=lambda r: (
        0 if r["scope_broad"] == "全枪/长枪通用" else 1,
        SLOT_ORDER.index(r["slot"]) if r["slot"] in SLOT_ORDER else 99,
        TIER_ORDER.get(r["tier"], 9),
        -r["weapon_count"],
        r["name"],
    ))
    exclusive_rows.sort(key=lambda r: (
        WEAPON_CLASS_ORDER.index(r["weapon_class"]) if r["weapon_class"] in WEAPON_CLASS_ORDER else 99,
        r["weapon_names"],
        SLOT_ORDER.index(r["slot"]) if r["slot"] in SLOT_ORDER else 99,
        TIER_ORDER.get(r["tier"], 9),
        r["name"],
    ))
    per_weapon_records.sort(key=lambda r: (
        WEAPON_CLASS_ORDER.index(r["weapon_class"]) if r["weapon_class"] in WEAPON_CLASS_ORDER else 99,
        r["weapon_name"],
        SLOT_ORDER.index(r["slot"]) if r["slot"] in SLOT_ORDER else 99,
        0 if r["scope_broad"] == "枪械专属" else (1 if r["scope_broad"] == "同类多枪共用" else 2),
        TIER_ORDER.get(r["tier"], 9),
        r["name"],
    ))
    weapons_meta.sort(key=lambda w: (
        WEAPON_CLASS_ORDER.index(w["class"]) if w["class"] in WEAPON_CLASS_ORDER else 99,
        w["name"],
    ))

    return weapons_meta, shared_rows, exclusive_rows, per_weapon_records


# ---------------------------------------------------------------------------
# Excel Visual Styling Helpers (Cold Steel Editorial Palette)
# ---------------------------------------------------------------------------
FONT_FAMILY = "Microsoft YaHei"

FILL_TITLE = PatternFill("solid", fgColor="141E2E")
FILL_SUBTITLE = PatternFill("solid", fgColor="1E2C42")
FILL_HEADER = PatternFill("solid", fgColor="24364E")
FILL_SECTION = PatternFill("solid", fgColor="2B3F5C")
FILL_ZEBRA = PatternFill("solid", fgColor="F5F8FC")
FILL_WHITE = PatternFill("solid", fgColor="FFFFFF")
FILL_TOTAL = PatternFill("solid", fgColor="E9EFF7")
FILL_SPECIAL_BG = PatternFill("solid", fgColor="FFFDF2")

TIER_STYLES = {
    "传说级改造": (PatternFill("solid", fgColor="FDE8E8"), Font(name=FONT_FAMILY, size=10, bold=True, color="B41E26")),
    "特殊改造":   (PatternFill("solid", fgColor="FEF4D6"), Font(name=FONT_FAMILY, size=10, bold=True, color="966000")),
    "普通改造":   (PatternFill("solid", fgColor="EDF2F7"), Font(name=FONT_FAMILY, size=10, bold=False, color="334155")),
    "原厂默认":   (PatternFill("solid", fgColor="E6F4EC"), Font(name=FONT_FAMILY, size=10, bold=True, color="1D6B44")),
}

SCOPE_STYLES = {
    "全枪/长枪通用":       (PatternFill("solid", fgColor="E5F0FA"), Font(name=FONT_FAMILY, size=10, bold=True, color="1C4E80")),
    "同类多枪共用":        (PatternFill("solid", fgColor="EEE8FD"), Font(name=FONT_FAMILY, size=10, bold=True, color="55329B")),
    "枪械专属":            (PatternFill("solid", fgColor="FDEEE2"), Font(name=FONT_FAMILY, size=10, bold=True, color="A54200")),
    "枪械专属（套件联动）": (PatternFill("solid", fgColor="FCE7D6"), Font(name=FONT_FAMILY, size=10, bold=True, color="993800")),
    "枪械专属（原厂自带）": (PatternFill("solid", fgColor="E6F4EC"), Font(name=FONT_FAMILY, size=10, bold=True, color="1D6B44")),
}

THIN_BORDER = Border(
    left=Side(style="thin", color="D5DEE8"),
    right=Side(style="thin", color="D5DEE8"),
    top=Side(style="thin", color="D5DEE8"),
    bottom=Side(style="thin", color="D5DEE8"),
)
HEADER_BORDER = Border(
    left=Side(style="thin", color="3D5370"),
    right=Side(style="thin", color="3D5370"),
    top=Side(style="medium", color="D4AF5A"),
    bottom=Side(style="medium", color="D4AF5A"),
)
TOTAL_BORDER = Border(
    left=Side(style="thin", color="B8C7D9"),
    right=Side(style="thin", color="B8C7D9"),
    top=Side(style="medium", color="24364E"),
    bottom=Side(style="double", color="24364E"),
)


def visual_len(s: str) -> float:
    total = 0.0
    for ch in s:
        if ord(ch) > 127:
            total += 1.95
        else:
            total += 1.0
    return total


def estimate_row_height(values: list[Any], col_widths: list[float], min_h: float = 24.0) -> float:
    max_lines = 1
    for val, width in zip(values, col_widths):
        if val is None:
            continue
        text = str(val)
        eff_w = max(6.0, width - 3.2)
        lines = 0
        for para in text.split("\n"):
            if not para:
                lines += 1
            else:
                lines += max(1, math.ceil(visual_len(para) / eff_w))
        if lines > max_lines:
            max_lines = lines
    return max(min_h, max_lines * 16.5 + 12.0)


def write_banner(ws, max_col: int, title: str, subtitle: str):
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=max_col)
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=max_col)
    c1 = ws.cell(1, 1, title)
    c1.font = Font(name=FONT_FAMILY, size=15, bold=True, color="FFFFFF")
    c1.fill = FILL_TITLE
    c1.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[1].height = 32

    c2 = ws.cell(2, 1, subtitle)
    c2.font = Font(name=FONT_FAMILY, size=9.5, color="E3C479")
    c2.fill = FILL_SUBTITLE
    c2.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[2].height = 22


def style_table_header(ws, row_idx: int, headers: list[str], col_widths: list[float]):
    ws.row_dimensions[row_idx].height = 28
    for col_idx, (h, w) in enumerate(zip(headers, col_widths), start=1):
        cell = ws.cell(row_idx, col_idx, h)
        cell.font = Font(name=FONT_FAMILY, size=10.5, bold=True, color="FFFFFF")
        cell.fill = FILL_HEADER
        cell.border = HEADER_BORDER
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        ws.column_dimensions[get_column_letter(col_idx)].width = w


def apply_detail_table(
    ws,
    title: str,
    subtitle: str,
    headers: list[str],
    col_widths: list[float],
    rows_data: list[list[Any]],
    center_cols: set[int],
    scope_col: int | None,
    tier_col: int | None,
    special_col: int | None,
    bold_cols: set[int],
):
    ws.views.sheetView[0].showGridLines = True
    write_banner(ws, len(headers), title, subtitle)
    header_row = 3
    style_table_header(ws, header_row, headers, col_widths)

    for idx, rvals in enumerate(rows_data, start=1):
        r = header_row + idx
        zebra_fill = FILL_WHITE if idx % 2 == 1 else FILL_ZEBRA
        for c, val in enumerate(rvals, start=1):
            cell = ws.cell(r, c, val)
            cell.border = THIN_BORDER
            cell.fill = zebra_fill
            cell.font = Font(name=FONT_FAMILY, size=10, bold=(c in bold_cols), color="1E293B")
            cell.alignment = Alignment(
                horizontal="center" if c in center_cols else "left",
                vertical="center",
                wrap_text=True,
            )
            if scope_col and c == scope_col and str(val) in SCOPE_STYLES:
                cell.fill, cell.font = SCOPE_STYLES[str(val)]
            elif tier_col and c == tier_col and str(val) in TIER_STYLES:
                cell.fill, cell.font = TIER_STYLES[str(val)]
            elif special_col and c == special_col and str(val).strip() not in ("", "—"):
                cell.fill = FILL_SPECIAL_BG
                cell.font = Font(name=FONT_FAMILY, size=9.5, color="3B2A0A")

        ws.row_dimensions[r].height = estimate_row_height(rvals, col_widths, min_h=24.0)

    ws.freeze_panes = f"A{header_row + 1}"
    last_col = get_column_letter(len(headers))
    ws.auto_filter.ref = f"A{header_row}:{last_col}{header_row + len(rows_data)}"
    ws.page_setup.orientation = ws.ORIENTATION_LANDSCAPE
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True


def build_overview_sheet(ws, weapons_meta, shared_rows, exclusive_rows, per_weapon_records, all_rows):
    ws.views.sheetView[0].showGridLines = True
    max_col = 12
    write_banner(
        ws,
        max_col,
        "FPSGAME 枪械改造件总表 · 总览与统计面板",
        "数据真源：Content/ColdSteelData/gunsmith.json + items.json + GunsmithModificationTier.h / GunsmithSystem.cpp / GunsmithRefitMode.h（全公式自动汇总，2026-12-27）",
    )

    all_end = 3 + len(all_rows)
    pw_end = 3 + len(per_weapon_records)

    # Section A: KPI Summary Strip
    ws.cell(4, 1, "一、全局核心指标（自动公式汇总）").font = Font(name=FONT_FAMILY, size=11, bold=True, color="FFFFFF")
    ws.merge_cells("A4:L4")
    for c in range(1, max_col + 1):
        ws.cell(4, c).fill = FILL_SECTION
    ws.row_dimensions[4].height = 24

    kpi_headers = [
        "可改造枪械数", "全量词条数(去重)", "全枪/长枪通用", "同类多枪共用",
        "枪械专属", "含特殊机制特效", "传说级改造", "特殊改造",
        "普通改造", "原厂自带专属", "分枪械可装实例总数", "支持双战术挂件枪械",
    ]
    kpi_formulas = [
        f"=COUNTA(A28:A{27 + len(weapons_meta)})",
        f"=COUNTA('全量一表汇总'!A4:A{all_end})",
        f'=COUNTIF(\'全量一表汇总\'!B4:B{all_end},"全枪/长枪通用")',
        f'=COUNTIF(\'全量一表汇总\'!B4:B{all_end},"同类多枪共用")',
        f'=COUNTIF(\'全量一表汇总\'!B4:B{all_end},"枪械专属*")',
        f'=COUNTIF(\'全量一表汇总\'!K4:K{all_end},"是")',
        f'=COUNTIF(\'全量一表汇总\'!G4:G{all_end},"传说级改造")',
        f'=COUNTIF(\'全量一表汇总\'!G4:G{all_end},"特殊改造")',
        f'=COUNTIF(\'全量一表汇总\'!G4:G{all_end},"普通改造")',
        f'=COUNTIF(\'全量一表汇总\'!G4:G{all_end},"原厂默认")',
        f"=COUNTA('分枪械完整清单'!A4:A{pw_end})",
        f'=COUNTIF(G28:G{27 + len(weapons_meta)},"支持")',
    ]
    ws.row_dimensions[5].height = 30
    ws.row_dimensions[6].height = 32
    for idx, (h, fml) in enumerate(zip(kpi_headers, kpi_formulas), start=1):
        ch = ws.cell(5, idx, h)
        ch.font = Font(name=FONT_FAMILY, size=9.5, bold=True, color="FFFFFF")
        ch.fill = FILL_HEADER
        ch.border = THIN_BORDER
        ch.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

        cv = ws.cell(6, idx, fml)
        cv.font = Font(name=FONT_FAMILY, size=14, bold=True, color="162030")
        cv.fill = PatternFill("solid", fgColor="EEF4FB")
        cv.border = THIN_BORDER
        cv.alignment = Alignment(horizontal="center", vertical="center")
        cv.number_format = "#,##0"

    # Highlight legendary / special / exclusive KPIs
    ws.cell(6, 5).fill, ws.cell(6, 5).font = PatternFill("solid", fgColor="FDEEE2"), Font(name=FONT_FAMILY, size=14, bold=True, color="A54200")
    ws.cell(6, 6).fill, ws.cell(6, 6).font = PatternFill("solid", fgColor="FFF8DF"), Font(name=FONT_FAMILY, size=14, bold=True, color="8C5A00")
    ws.cell(6, 7).fill, ws.cell(6, 7).font = PatternFill("solid", fgColor="FDE8E8"), Font(name=FONT_FAMILY, size=14, bold=True, color="B41E26")
    ws.cell(6, 8).fill, ws.cell(6, 8).font = PatternFill("solid", fgColor="FEF4D6"), Font(name=FONT_FAMILY, size=14, bold=True, color="966000")

    # Section B: Slot x Scope x Tier Matrix (Rows 8..24) + Cost Rules side table (Cols I..L)
    ws.merge_cells("A8:H8")
    ws.cell(8, 1, "二、按改造槽位 × 归属分类 × 品阶统计（全量去重词条）").font = Font(name=FONT_FAMILY, size=10.5, bold=True, color="FFFFFF")
    for c in range(1, 9):
        ws.cell(8, c).fill = FILL_SECTION

    ws.merge_cells("J8:L8")
    ws.cell(8, 10, "三、枪匠台改造解锁与灵魂消耗规则").font = Font(name=FONT_FAMILY, size=10.5, bold=True, color="FFFFFF")
    for c in range(10, 13):
        ws.cell(8, c).fill = FILL_SECTION
    ws.row_dimensions[8].height = 24

    mat_headers = ["改造槽位", "词条合计", "全枪/长枪通用", "同类多枪共用", "枪械专属", "传说级改造", "特殊改造", "含机制特效"]
    ws.row_dimensions[9].height = 24
    for c, h in enumerate(mat_headers, start=1):
        cell = ws.cell(9, c, h)
        cell.font = Font(name=FONT_FAMILY, size=10, bold=True, color="FFFFFF")
        cell.fill = FILL_HEADER
        cell.border = HEADER_BORDER
        cell.alignment = Alignment(horizontal="center", vertical="center")

    # Unique slot labels in display order
    slot_labels_ordered = []
    for s in SLOT_ORDER:
        for r in all_rows:
            if r["slot"] == s and r["slot_label"] not in slot_labels_ordered:
                slot_labels_ordered.append(r["slot_label"])

    start_mat = 10
    for i, slabel in enumerate(slot_labels_ordered):
        r = start_mat + i
        ws.row_dimensions[r].height = 21
        fill = FILL_WHITE if i % 2 == 0 else FILL_ZEBRA
        vals = [
            slabel,
            f'=COUNTIF(\'全量一表汇总\'!E4:E{all_end},A{r})',
            f'=COUNTIFS(\'全量一表汇总\'!E4:E{all_end},A{r},\'全量一表汇总\'!B4:B{all_end},"全枪/长枪通用")',
            f'=COUNTIFS(\'全量一表汇总\'!E4:E{all_end},A{r},\'全量一表汇总\'!B4:B{all_end},"同类多枪共用")',
            f'=COUNTIFS(\'全量一表汇总\'!E4:E{all_end},A{r},\'全量一表汇总\'!B4:B{all_end},"枪械专属*")',
            f'=COUNTIFS(\'全量一表汇总\'!E4:E{all_end},A{r},\'全量一表汇总\'!G4:G{all_end},"传说级改造")',
            f'=COUNTIFS(\'全量一表汇总\'!E4:E{all_end},A{r},\'全量一表汇总\'!G4:G{all_end},"特殊改造")',
            f'=COUNTIFS(\'全量一表汇总\'!E4:E{all_end},A{r},\'全量一表汇总\'!K4:K{all_end},"是")',
        ]
        for c, v in enumerate(vals, start=1):
            cell = ws.cell(r, c, v)
            cell.fill = fill
            cell.border = THIN_BORDER
            cell.font = Font(name=FONT_FAMILY, size=10, bold=(c in (1, 2)), color="1E293B")
            cell.alignment = Alignment(horizontal="center" if c > 1 else "left", vertical="center")
            if c > 1:
                cell.number_format = "#,##0"

    tot_mat_row = start_mat + len(slot_labels_ordered)
    ws.row_dimensions[tot_mat_row].height = 24
    ws.cell(tot_mat_row, 1, "合计").font = Font(name=FONT_FAMILY, size=10, bold=True, color="141E2E")
    ws.cell(tot_mat_row, 1).fill = FILL_TOTAL
    ws.cell(tot_mat_row, 1).border = TOTAL_BORDER
    ws.cell(tot_mat_row, 1).alignment = Alignment(horizontal="left", vertical="center")
    for c in range(2, 9):
        col_l = get_column_letter(c)
        cell = ws.cell(tot_mat_row, c, f"=SUM({col_l}{start_mat}:{col_l}{tot_mat_row - 1})")
        cell.font = Font(name=FONT_FAMILY, size=10, bold=True, color="141E2E")
        cell.fill = FILL_TOTAL
        cell.border = TOTAL_BORDER
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.number_format = "#,##0"

    # Right side: Pricing & Rules Table (Cols J..L, Rows 9..17)
    rule_headers = ["品阶 / 规则项", "解锁与切换成本", "图纸与联动规则"]
    for offset, h in enumerate(rule_headers):
        cell = ws.cell(9, 10 + offset, h)
        cell.font = Font(name=FONT_FAMILY, size=10, bold=True, color="FFFFFF")
        cell.fill = FILL_HEADER
        cell.border = HEADER_BORDER
        cell.alignment = Alignment(horizontal="center", vertical="center")

    rule_rows = [
        ("普通改造", "解锁 500 魂 / 更换 100 魂", "免图纸，枪匠台直接开放"),
        ("特殊改造", "解锁 1000 魂 / 更换 200 魂", "需学习金色特殊改造设计图（套件件可随枪身免费解锁）"),
        ("传说级改造", "解锁 2000 魂 / 更换 500 魂", "需学习红色传说改造设计图（枪身/热成像/VEX/赐福镭射等）"),
        ("原厂默认件", "免解锁 / 换回 100 魂", "拆除改造件恢复原厂配置统一收取 100 魂"),
        ("单枪实例解锁", "按武器实例独立保存", "同型第二把枪需重新付魂解锁，但设计图全账号永久记住"),
        ("通用 vs 同类共用", "按适用范围细分", "全枪/长枪通用(≥7枪)；同类多枪共用(2~6枪)；枪械专属(仅1枪)"),
        ("双战术挂件槽", "10 把长枪支持双挂件", "主/副槽共用战术目录；双镭射同时安装时仅最高阶生效"),
        ("联动套件说明", "安装传说枪身自动解锁", "QBZ-191 碳纤/鳞甲套件、ASH-12 蚀日/蔷薇套件、M4 聚能弹匣"),
        ("J 键调试模式", "0 魂 / 全开放", "仅用于调试预览与测试，不计入正式付费解锁记录"),
    ]
    for i, (r1, r2, r3) in enumerate(rule_rows):
        rr = 10 + i
        fill = FILL_WHITE if i % 2 == 0 else FILL_ZEBRA
        for offset, val in enumerate((r1, r2, r3)):
            cell = ws.cell(rr, 10 + offset, val)
            cell.fill = fill
            cell.border = THIN_BORDER
            cell.font = Font(name=FONT_FAMILY, size=9.5, bold=(offset == 0), color="1E293B")
            cell.alignment = Alignment(horizontal="center" if offset == 0 else "left", vertical="center", wrap_text=True)
            if offset == 0 and val in TIER_STYLES:
                cell.fill, cell.font = TIER_STYLES[val]
        if ws.row_dimensions[rr].height is None or ws.row_dimensions[rr].height < 34:
            ws.row_dimensions[rr].height = 34

    # Section D: 22 Firearms Overview Table (Starts at row 26)
    sec_d_row = max(tot_mat_row + 2, 26)
    ws.merge_cells(start_row=sec_d_row, start_column=1, end_row=sec_d_row, end_column=max_col)
    ws.cell(sec_d_row, 1, "四、全部 22 把可改造枪械一览（动态统计自「分枪械完整清单」）").font = Font(
        name=FONT_FAMILY, size=10.5, bold=True, color="FFFFFF"
    )
    for c in range(1, max_col + 1):
        ws.cell(sec_d_row, c).fill = FILL_SECTION
    ws.row_dimensions[sec_d_row].height = 24

    w_headers = [
        "枪械名称", "枪械ID", "枪种分类", "弹药口径", "基础伤害 / 弹容",
        "可改槽位数", "双战术挂件", "基础削韧 / 硬直", "通用+共用件数",
        "专属件数", "传说 / 特殊件数", "可用改造件总数",
    ]
    wh_row = sec_d_row + 1
    ws.row_dimensions[wh_row].height = 26
    for c, h in enumerate(w_headers, start=1):
        cell = ws.cell(wh_row, c, h)
        cell.font = Font(name=FONT_FAMILY, size=10, bold=True, color="FFFFFF")
        cell.fill = FILL_HEADER
        cell.border = HEADER_BORDER
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    # Fix KPI references to match exact weapon start row!
    w_start = wh_row + 1
    w_end = w_start + len(weapons_meta) - 1
    ws.cell(6, 1, f"=COUNTA(A{w_start}:A{w_end})")
    ws.cell(6, 12, f'=COUNTIF(G{w_start}:G{w_end},"支持")')

    for i, wm in enumerate(weapons_meta):
        r = w_start + i
        ws.row_dimensions[r].height = 22
        fill = FILL_WHITE if i % 2 == 0 else FILL_ZEBRA
        traits = []
        if wm["toughness_damage"]:
            traits.append("射程内削韧" if wm["toughness_range_limited"] else "自带削韧")
        if wm["hit_stagger"]:
            traits.append("命中硬直")
        trait_str = " / ".join(traits) if traits else "常规"
        slot_cnt = len(wm["allowed_slots"]) + (1 if wm["dual_tactical"] else 0)

        vals = [
            wm["name"],
            wm["id"],
            wm["class"],
            wm["ammo"],
            f"{wm['damage']} 伤 / {wm['mag_size']} 发",
            slot_cnt,
            "支持" if wm["dual_tactical"] else "单槽",
            trait_str,
            f'=COUNTIFS(\'分枪械完整清单\'!C4:C{pw_end},A{r},\'分枪械完整清单\'!E4:E{pw_end},"全枪/长枪通用")+COUNTIFS(\'分枪械完整清单\'!C4:C{pw_end},A{r},\'分枪械完整清单\'!E4:E{pw_end},"同类多枪共用")',
            f'=COUNTIFS(\'分枪械完整清单\'!C4:C{pw_end},A{r},\'分枪械完整清单\'!E4:E{pw_end},"枪械专属*")',
            f'=COUNTIFS(\'分枪械完整清单\'!C4:C{pw_end},A{r},\'分枪械完整清单\'!H4:H{pw_end},"传说级改造")&" 传 / "&COUNTIFS(\'分枪械完整清单\'!C4:C{pw_end},A{r},\'分枪械完整清单\'!H4:H{pw_end},"特殊改造")&" 特"',
            f"=I{r}+J{r}",
        ]
        for c, v in enumerate(vals, start=1):
            cell = ws.cell(r, c, v)
            cell.fill = fill
            cell.border = THIN_BORDER
            cell.font = Font(name=FONT_FAMILY, size=10, bold=(c in (1, 12)), color="1E293B")
            cell.alignment = Alignment(horizontal="left" if c in (1, 2, 3, 4) else "center", vertical="center")
            if c in (6, 9, 10, 12):
                cell.number_format = "#,##0"

    wtot = w_end + 1
    ws.row_dimensions[wtot].height = 24
    ws.cell(wtot, 1, "全部 22 把枪械合计").font = Font(name=FONT_FAMILY, size=10, bold=True, color="141E2E")
    for c in range(1, max_col + 1):
        cell = ws.cell(wtot, c)
        cell.fill = FILL_TOTAL
        cell.border = TOTAL_BORDER
        cell.alignment = Alignment(horizontal="center" if c > 1 else "left", vertical="center")
        cell.font = Font(name=FONT_FAMILY, size=10, bold=True, color="141E2E")
    ws.cell(wtot, 9, f"=SUM(I{w_start}:I{w_end})").number_format = "#,##0"
    ws.cell(wtot, 10, f"=SUM(J{w_start}:J{w_end})").number_format = "#,##0"
    ws.cell(wtot, 12, f"=SUM(L{w_start}:L{w_end})").number_format = "#,##0"

    overview_widths = [20, 20, 19, 20, 17, 13, 13, 16, 16, 17, 25, 38]
    for c, w in enumerate(overview_widths, start=1):
        ws.column_dimensions[get_column_letter(c)].width = w

    ws.freeze_panes = "A4"
    ws.page_setup.orientation = ws.ORIENTATION_LANDSCAPE
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True


def export_workbook(output_path: Path = DEFAULT_OUTPUT):
    weapons_meta, shared_rows, exclusive_rows, per_weapon_records = build_catalog()
    all_rows = shared_rows + exclusive_rows

    wb = openpyxl.Workbook()
    ws_overview = wb.active
    ws_overview.title = "总览统计"
    ws_shared = wb.create_sheet("通用改造件")
    ws_exclusive = wb.create_sheet("枪械专属改造件")
    ws_all = wb.create_sheet("全量一表汇总")
    ws_per_weapon = wb.create_sheet("分枪械完整清单")

    # Sheet 2: 通用改造件 (Universal + Subclass Shared)
    shared_headers = [
        "序号", "归属分类", "改造槽位", "改造件名称", "品阶", "解锁与魂费",
        "适用枪数", "适用枪械范围", "常驻属性修正（effects）", "特殊效果 / 机制特效（special_effects）",
        "底层数值参数（stats）", "外观与装配说明", "内部ID / 设计图ID",
    ]
    shared_widths = [8, 17, 14, 25, 14, 30, 12, 36, 30, 50, 32, 36, 36]
    shared_table = [
        [
            i, r["scope"], r["slot_label"], r["name"], r["tier"], r["unlock_text"],
            r["weapon_count"], r["weapon_names"], r["effects_text"], r["specials_text"],
            r["stats_text"], r["desc_text"], r["id_pair"],
        ]
        for i, r in enumerate(shared_rows, start=1)
    ]
    apply_detail_table(
        ws_shared,
        "FPSGAME 枪械通用 / 共用改造件总表",
        f"共 {len(shared_rows)} 条通用与同类共用词条（含 3 款按枪种细分数值的扩容弹匣/骨架狙击托/管式快装器，零数值遗漏）",
        shared_headers,
        shared_widths,
        shared_table,
        center_cols={1, 2, 3, 5, 7},
        scope_col=2,
        tier_col=5,
        special_col=10,
        bold_cols={4},
    )

    # Sheet 3: 枪械专属改造件
    excl_headers = [
        "序号", "归属分类", "所属枪种", "专属枪械", "改造槽位", "改造件名称",
        "品阶", "解锁与魂费", "常驻属性修正（effects）", "特殊效果 / 机制特效（special_effects）",
        "底层数值参数（stats）", "外观与装配说明", "内部ID / 设计图ID",
    ]
    excl_widths = [8, 22, 18, 18, 14, 28, 14, 32, 32, 56, 34, 38, 38]
    excl_table = [
        [
            i, r["scope"], r["weapon_class"], r["weapon_names"], r["slot_label"], r["name"],
            r["tier"], r["unlock_text"], r["effects_text"], r["specials_text"],
            r["stats_text"], r["desc_text"], r["id_pair"],
        ]
        for i, r in enumerate(exclusive_rows, start=1)
    ]
    apply_detail_table(
        ws_exclusive,
        "FPSGAME 枪械专属改造件总表",
        f"共 {len(exclusive_rows)} 款单枪专属改造件（含全部 14 款传说枪身系统、专属套件、专属枪口/弹匣/栓机/脚架/扳机/速装器）",
        excl_headers,
        excl_widths,
        excl_table,
        center_cols={1, 2, 3, 4, 5, 7},
        scope_col=2,
        tier_col=7,
        special_col=10,
        bold_cols={6},
    )

    # Sheet 4: 全量一表汇总
    all_headers = [
        "序号", "归属分类", "所属枪种", "适用枪械（数）", "改造槽位", "改造件名称",
        "品阶", "解锁与魂费", "常驻属性修正（effects）", "特殊效果 / 机制特效（special_effects）",
        "含特效", "底层数值参数（stats）", "外观与装配说明", "内部ID / 设计图ID",
    ]
    all_widths = [8, 22, 18, 32, 14, 28, 14, 30, 32, 52, 10, 32, 36, 36]
    all_table = [
        [
            i, r["scope"], r["weapon_class"], r["weapon_names"], r["slot_label"], r["name"],
            r["tier"], r["unlock_text"], r["effects_text"], r["specials_text"],
            r["has_special"], r["stats_text"], r["desc_text"], r["id_pair"],
        ]
        for i, r in enumerate(all_rows, start=1)
    ]
    apply_detail_table(
        ws_all,
        "FPSGAME 枪械改造件全量一表汇总（支持自由筛选）",
        f"合计 {len(all_rows)} 条去重词条（通用/共用 {len(shared_rows)} 条 + 枪械专属 {len(exclusive_rows)} 条），可按归属分类 / 槽位 / 品阶 / 含特效快速筛选",
        all_headers,
        all_widths,
        all_table,
        center_cols={1, 2, 5, 7, 11},
        scope_col=2,
        tier_col=7,
        special_col=10,
        bold_cols={6},
    )

    # Sheet 5: 分枪械完整清单 (all 22 firearms x all installable parts)
    pw_headers = [
        "序号", "枪种分类", "枪械名称", "改造槽位", "归属分类", "改造件名称",
        "是否原厂默认", "品阶", "解锁与魂费", "常驻属性修正（effects）",
        "特殊效果 / 机制特效（special_effects）", "底层数值参数（stats）", "内部ID",
    ]
    pw_widths = [8, 18, 18, 14, 22, 26, 14, 14, 30, 30, 50, 30, 32]
    pw_table = [
        [
            i, r["weapon_class"], r["weapon_name"], r["slot_label"], r["scope"], r["name"],
            "是（原厂）" if r["is_default"] else "否", r["tier"], r["unlock_text"],
            r["effects_text"], r["specials_text"], r["stats_text"], f"{r['slot']} / {r['opt_id']}",
        ]
        for i, r in enumerate(per_weapon_records, start=1)
    ]
    apply_detail_table(
        ws_per_weapon,
        "FPSGAME 分枪械完整改造清单（22 把枪械逐槽展开）",
        f"共 {len(per_weapon_records)} 条枪械-改造件可装组合；筛选「枪械名称」即可查看单把枪的完整可装目录",
        pw_headers,
        pw_widths,
        pw_table,
        center_cols={1, 2, 3, 4, 5, 7, 8},
        scope_col=5,
        tier_col=8,
        special_col=11,
        bold_cols={6},
    )

    # Sheet 1: 总览统计 (built after detail sheets so row bounds are exact)
    build_overview_sheet(ws_overview, weapons_meta, shared_rows, exclusive_rows, per_weapon_records, all_rows)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(output_path)

    print(f"EXPORTED: {output_path}")
    print(f"  Firearms: {len(weapons_meta)}")
    print(f"  Shared/Universal rows: {len(shared_rows)} (broad={sum(1 for r in shared_rows if r['scope_broad']=='全枪/长枪通用')}, subclass={sum(1 for r in shared_rows if r['scope_broad']=='同类多枪共用')})")
    print(f"  Exclusive rows: {len(exclusive_rows)}")
    print(f"  All master rows: {len(all_rows)}")
    print(f"  Per-weapon rows: {len(per_weapon_records)}")
    print(f"  Rows with special_effects (master): {sum(1 for r in all_rows if r['has_special']=='是')}")
    print(f"  Legendary (master): {sum(1 for r in all_rows if r['tier']=='传说级改造')} | Special (master): {sum(1 for r in all_rows if r['tier']=='特殊改造')} | Common (master): {sum(1 for r in all_rows if r['tier']=='普通改造')}")


if __name__ == "__main__":
    export_workbook()
