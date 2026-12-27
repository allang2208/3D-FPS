#!/usr/bin/env python3
"""Apply FirearmExclusiveModRebalance_20261227 (24 exclusive firearm mods + DW715 Special tier blueprint).

Authoritative changes confirmed by user from 枪械改造件总表_20261225.xlsx Sheet 3 (枪械专属改造件):
- 24 exclusive firearm options updated in Content/ColdSteelData/gunsmith.json (both effects & stats)
  strictly adhering to Docs/UI/modification-part-copy-standard-20261223.md.
- M24 m24_advanced_action: crit_damage_bonus merged to +25% (0.25) per user confirmation.
- M249 m249_side_mag_45: kept at 2026-12-26 LMGBoxReloadTiming values (-55% / -59%) per user confirmation.
- Dan-Wesson 715 dw715_target_wood_grip: promoted to Special tier (1000/200 souls) with new gold blueprint
  mod_plan_ue_dan_wesson715_reargrip_dw715_target_wood_grip in Content/ColdSteelData/items.json.
- Syncs desc of all affected existing mod_plan_* blueprints in items.json.
- Updates BOTH options.reargrip AND pistol_grip_surface.exclusive_options for pit_viper_vip_scales.
"""
from __future__ import annotations

import json
from pathlib import Path

PROJECT_ROOT = Path(r"D:\FPS3D\FPSGAME")
GUNSMITH_PATH = PROJECT_ROOT / "Content" / "ColdSteelData" / "gunsmith.json"
ITEMS_PATH = PROJECT_ROOT / "Content" / "ColdSteelData" / "items.json"

# (weapon_id, slot, option_id) -> {"effects": [...], "stats": {...}}
UPDATES: dict[tuple[str, str, str], dict] = {
    # --- QBZ-191 6 suite pieces ---
    ("ue_qbz191", "muzzle", "qbz191_argent_brake"): {
        "effects": [
            {"text": "子弹物理伤害 +10%", "benefit": 1},
            {"text": "后坐力 -15%", "benefit": 1},
            {"text": "枪械稳定性 +15%", "benefit": 1},
            {"text": "腰射散布 -35%", "benefit": 1},
        ],
        "stats": {
            "physical_damage_mult": 1.1,
            "recoil_mult": 0.85,
            "stability_mult": 1.15,
            "hip_spread_mult": 0.65,
        },
    },
    ("ue_qbz191", "muzzle", "qbz191_obsidian_brake"): {
        "effects": [
            {"text": "子弹物理伤害 +10%", "benefit": 1},
            {"text": "后坐力 -25%", "benefit": 1},
            {"text": "枪械稳定性 +25%", "benefit": 1},
        ],
        "stats": {
            "physical_damage_mult": 1.1,
            "recoil_mult": 0.75,
            "stability_mult": 1.25,
        },
    },
    ("ue_qbz191", "stock", "qbz191_argent_stock"): {
        "effects": [
            {"text": "子弹物理伤害 +5%", "benefit": 1},
            {"text": "后坐力 -5%", "benefit": 1},
            {"text": "枪械稳定性 +5%", "benefit": 1},
            {"text": "腰射散布 -25%", "benefit": 1},
        ],
        "stats": {
            "physical_damage_mult": 1.05,
            "recoil_mult": 0.95,
            "stability_mult": 1.05,
            "hip_spread_mult": 0.75,
        },
    },
    ("ue_qbz191", "stock", "qbz191_obsidian_stock"): {
        "effects": [
            {"text": "子弹物理伤害 +5%", "benefit": 1},
            {"text": "后坐力 -15%", "benefit": 1},
            {"text": "枪械稳定性 +10%", "benefit": 1},
            {"text": "开镜耗时 -10%", "benefit": 1},
        ],
        "stats": {
            "physical_damage_mult": 1.05,
            "recoil_mult": 0.85,
            "stability_mult": 1.1,
            "ads_percent": -0.1,
        },
    },
    ("ue_qbz191", "reargrip", "qbz191_argent_grip"): {
        "effects": [
            {"text": "后坐力 -5%", "benefit": 1},
            {"text": "腰射散布 -15%", "benefit": 1},
            {"text": "开镜耗时 -10%", "benefit": 1},
            {"text": "暴击伤害 +10%", "benefit": 1},
        ],
        "stats": {
            "recoil_mult": 0.95,
            "hip_spread_mult": 0.85,
            "ads_percent": -0.1,
            "crit_damage_bonus": 0.1,
        },
    },
    ("ue_qbz191", "reargrip", "qbz191_obsidian_grip"): {
        "effects": [
            {"text": "后坐力 -10%", "benefit": 1},
            {"text": "枪械稳定性 +10%", "benefit": 1},
            {"text": "开镜耗时 -10%", "benefit": 1},
            {"text": "暴击伤害 +10%", "benefit": 1},
        ],
        "stats": {
            "recoil_mult": 0.9,
            "stability_mult": 1.1,
            "ads_percent": -0.1,
            "crit_damage_bonus": 0.1,
        },
    },

    # --- M24 (3 items) ---
    ("ue_m24", "body", "m24_advanced_action"): {
        "effects": [
            {"text": "子弹物理伤害 +10%", "benefit": 1},
            {"text": "暴击伤害 +25%", "benefit": 1},
            {"text": "后坐力 -10%", "benefit": 1},
            {"text": "枪械稳定性 +20%", "benefit": 1},
        ],
        "stats": {
            "physical_damage_mult": 1.1,
            "crit_damage_bonus": 0.25,
            "recoil_mult": 0.9,
            "stability_mult": 1.2,
        },
    },
    ("ue_m24", "muzzle", "m24_factory_suppressor"): {
        "effects": [
            {"text": "子弹物理伤害 +5%", "benefit": 1},
            {"text": "暴击伤害 +15%", "benefit": 1},
            {"text": "后坐力 -15%", "benefit": 1},
            {"text": "枪械稳定性 +20%", "benefit": 1},
            {"text": "开镜耗时 +10%", "benefit": -1},
            {"text": "子弹速度 -25%", "benefit": -1},
        ],
        "stats": {
            "physical_damage_mult": 1.05,
            "crit_damage_bonus": 0.15,
            "recoil_mult": 0.85,
            "stability_mult": 1.2,
            "ads_percent": 0.1,
            "bullet_speed_mult": 0.75,
        },
    },
    ("ue_m24", "stock", "m24_carbon_spine_stock"): {
        "effects": [
            {"text": "暴击伤害 +10%", "benefit": 1},
            {"text": "后坐力 -15%", "benefit": 1},
            {"text": "枪械稳定性 +35%", "benefit": 1},
            {"text": "换弹耗时 -20%", "benefit": 1},
        ],
        "stats": {
            "crit_damage_bonus": 0.1,
            "recoil_mult": 0.85,
            "stability_mult": 1.35,
            "reload_mult": 0.8,
        },
    },

    # --- Shotguns (2 items) ---
    ("ue_super90", "magazine", "super90_extended_tube"): {
        "effects": [
            {"text": "弹匣容量 +3 发", "benefit": 1},
        ],
        "stats": {
            "mag_delta": 3,
        },
    },
    ("ue_saiga12k", "magazine", "saiga12k_drum20"): {
        "effects": [
            {"text": "开镜耗时 +10%", "benefit": -1},
            {"text": "换弹耗时 +30%", "benefit": -1},
            {"text": "弹匣容量 +12 发", "benefit": 1},
        ],
        "stats": {
            "mag_delta": 12,
            "reload_mult": 1.3,
            "ads_percent": 0.1,
        },
    },

    # --- Pistols (3 items) ---
    ("ue_g18", "trigger", "g18_controlled_trigger"): {
        "effects": [
            {"text": "后坐力 -15%", "benefit": 1},
            {"text": "射速 -17%", "benefit": -1},
        ],
        "stats": {
            "fire_interval_mult": 1.2,
            "recoil_mult": 0.85,
        },
    },
    ("ue_pit_viper2011", "muzzle", "pit_viper_si_compensator"): {
        "effects": [
            {"text": "子弹物理伤害 +10%", "benefit": 1},
            {"text": "后坐力 -15%", "benefit": 1},
            {"text": "枪械稳定性 +10%", "benefit": 1},
            {"text": "腰射散布 -10%", "benefit": 1},
            {"text": "开镜耗时 -5%", "benefit": 1},
        ],
        "stats": {
            "physical_damage_mult": 1.1,
            "recoil_mult": 0.85,
            "stability_mult": 1.1,
            "hip_spread_mult": 0.9,
            "ads_percent": -0.05,
        },
    },
    ("ue_pit_viper2011", "reargrip", "pit_viper_vip_scales"): {
        "effects": [
            {"text": "后坐力 -10%", "benefit": 1},
            {"text": "枪械稳定性 +10%", "benefit": 1},
            {"text": "腰射散布 -25%", "benefit": 1},
        ],
        "stats": {
            "recoil_mult": 0.9,
            "stability_mult": 1.1,
            "hip_spread_mult": 0.75,
        },
    },

    # --- Dan-Wesson 715 (7 items; dw715_target_wood_grip promoted to Special!) ---
    ("ue_dan_wesson715", "optic", "dw715_handgun_scope_2x"): {
        "effects": [
            {"text": "开镜耗时 +15%", "benefit": -1},
            {"text": "暴击伤害 +10%", "benefit": 1},
        ],
        "stats": {
            "ads_percent": 0.15,
            "crit_damage_bonus": 0.1,
        },
    },
    ("ue_dan_wesson715", "muzzle", "dw715_muzzle_brake"): {
        "effects": [
            {"text": "子弹物理伤害 +10%", "benefit": 1},
            {"text": "枪械稳定性 +15%", "benefit": 1},
            {"text": "后坐力 -10%", "benefit": 1},
            {"text": "开镜耗时 +8%", "benefit": -1},
        ],
        "stats": {
            "physical_damage_mult": 1.1,
            "stability_mult": 1.15,
            "recoil_mult": 0.9,
            "ads_percent": 0.08,
        },
    },
    ("ue_dan_wesson715", "muzzle", "dw715_compact_compensator"): {
        "effects": [
            {"text": "子弹物理伤害 +10%", "benefit": 1},
            {"text": "后坐力 -10%", "benefit": 1},
            {"text": "枪械稳定性 +8%", "benefit": 1},
            {"text": "开镜耗时 -5%", "benefit": 1},
        ],
        "stats": {
            "physical_damage_mult": 1.1,
            "recoil_mult": 0.9,
            "stability_mult": 1.08,
            "ads_percent": -0.05,
        },
    },
    ("ue_dan_wesson715", "muzzle", "dw715_target_muzzle_weight"): {
        "effects": [
            {"text": "子弹物理伤害 +10%", "benefit": 1},
            {"text": "后坐力 -20%", "benefit": 1},
            {"text": "枪械稳定性 +20%", "benefit": 1},
            {"text": "开镜耗时 +15%", "benefit": -1},
        ],
        "stats": {
            "physical_damage_mult": 1.1,
            "recoil_mult": 0.8,
            "stability_mult": 1.2,
            "ads_percent": 0.15,
        },
    },
    ("ue_dan_wesson715", "reargrip", "dw715_target_wood_grip"): {
        "effects": [
            {"text": "后坐力 -10%", "benefit": 1},
            {"text": "枪械稳定性 +10%", "benefit": 1},
            {"text": "开镜耗时 -5%", "benefit": 1},
        ],
        "stats": {
            "recoil_mult": 0.9,
            "stability_mult": 1.1,
            "ads_percent": -0.05,
        },
    },
    ("ue_dan_wesson715", "reargrip", "dw715_compact_grip"): {
        "effects": [
            {"text": "枪械稳定性 -10%", "benefit": -1},
            {"text": "开镜耗时 -15%", "benefit": 1},
        ],
        "stats": {
            "stability_mult": 0.9,
            "ads_percent": -0.15,
        },
    },
    ("ue_dan_wesson715", "reargrip", "dw715_rubber_grip"): {
        "effects": [
            {"text": "后坐力 -5%", "benefit": 1},
            {"text": "枪械稳定性 +10%", "benefit": 1},
            {"text": "开镜耗时 +10%", "benefit": -1},
        ],
        "stats": {
            "recoil_mult": 0.95,
            "stability_mult": 1.1,
            "ads_percent": 0.1,
        },
    },

    # --- RSH-12 (3 items) ---
    ("ue_rsh12", "muzzle", "rsh12_large_caliber_brake"): {
        "effects": [
            {"text": "子弹物理伤害 +10%", "benefit": 1},
            {"text": "暴击伤害 +10%", "benefit": 1},
            {"text": "后坐力 -35%", "benefit": 1},
            {"text": "枪械稳定性 +40%", "benefit": 1},
            {"text": "开镜耗时 +15%", "benefit": -1},
        ],
        "stats": {
            "physical_damage_mult": 1.1,
            "crit_damage_bonus": 0.1,
            "recoil_mult": 0.65,
            "stability_mult": 1.4,
            "ads_percent": 0.15,
        },
    },
    ("ue_rsh12", "muzzle", "rsh12_heavy_suppressor"): {
        "effects": [
            {"text": "子弹物理伤害 +5%", "benefit": 1},
            {"text": "暴击伤害 +20%", "benefit": 1},
            {"text": "后坐力 -25%", "benefit": 1},
            {"text": "枪械稳定性 +25%", "benefit": 1},
            {"text": "开镜耗时 +15%", "benefit": -1},
            {"text": "子弹速度 -20%", "benefit": -1},
        ],
        "stats": {
            "physical_damage_mult": 1.05,
            "crit_damage_bonus": 0.2,
            "recoil_mult": 0.75,
            "stability_mult": 1.25,
            "ads_percent": 0.15,
            "bullet_speed_mult": 0.8,
        },
    },
    ("ue_rsh12", "grip_body", "rsh12_heavy_grip"): {
        "effects": [
            {"text": "后坐力 -15%", "benefit": 1},
            {"text": "枪械稳定性 +15%", "benefit": 1},
            {"text": "开镜耗时 +10%", "benefit": -1},
        ],
        "stats": {
            "recoil_mult": 0.85,
            "stability_mult": 1.15,
            "ads_percent": 0.1,
        },
    },
}


def patch_gunsmith() -> dict[tuple[str, str, str], dict]:
    data = json.loads(GUNSMITH_PATH.read_text(encoding="utf-8"))
    applied: dict[tuple[str, str, str], int] = {}

    for w in data["weapons"]:
        wid = w["id"]
        for slot, arr in w.get("options", {}).items():
            for entry in arr:
                key = (wid, slot, entry["id"])
                if key in UPDATES:
                    entry["effects"] = UPDATES[key]["effects"]
                    entry["stats"] = UPDATES[key]["stats"]
                    applied[key] = applied.get(key, 0) + 1
        pgs = w.get("pistol_grip_surface")
        if isinstance(pgs, dict):
            for entry in pgs.get("exclusive_options", []):
                key = (wid, "reargrip", entry["id"])
                if key in UPDATES:
                    entry["effects"] = UPDATES[key]["effects"]
                    entry["stats"] = UPDATES[key]["stats"]
                    applied[key] = applied.get(key, 0) + 1

    missing = set(UPDATES.keys()) - set(applied.keys())
    assert not missing, f"Missed gunsmith entries: {missing}"
    assert applied[("ue_pit_viper2011", "reargrip", "pit_viper_vip_scales")] == 2, (
        "Expected pit_viper_vip_scales updated in both options.reargrip and pistol_grip_surface.exclusive_options"
    )

    GUNSMITH_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"PATCHED gunsmith.json: {len(applied)} exclusive mods ({sum(applied.values())} total definitions updated)")
    return UPDATES


def patch_items() -> None:
    items = json.loads(ITEMS_PATH.read_text(encoding="utf-8"))

    # 1. Add new Special blueprint for Dan-Wesson 715 加大型靶射木握把
    dw715_plan_id = "mod_plan_ue_dan_wesson715_reargrip_dw715_target_wood_grip"
    items[dw715_plan_id] = {
        "id": dw715_plan_id,
        "name": "改造设计图·Dan-Wesson 715·加大型靶射木握把",
        "type": "特殊改造件设计图",
        "category": "blueprint",
        "rarity": "mythic",
        "grade": "mythic",
        "modification_tier": "special",
        "mod_slot": "reargrip",
        "mod_option": "dw715_target_wood_grip",
        "mod_option_name": "加大型靶射木握把",
        "mod_slot_label": "后握把",
        "mod_weapons": ["ue_dan_wesson715"],
        "mod_scope_label": "Dan-Wesson 715",
        "grid_w": 1,
        "grid_h": 2,
        "stack": 1,
        "stack_max": 9,
        "maxStack": 9,
        "inventory_unit": "卷",
        "price": 360,
        "sell_souls": 180,
        "icon": "Icons/WovenScroll/mod_blueprint_special.png",
        "ue_icon": "Icons/WovenScroll/mod_blueprint_special.png",
        "icon_fallback": "改造设计图·Dan-Wesson 715·加大型靶射木握把",
        "world_mesh": "/Game/Items/MagicScroll/Woven/SM_WovenScroll.SM_WovenScroll",
        "world_material": "/Game/Items/MagicScroll/Woven/MI_DesignGold.MI_DesignGold",
        "desc": (
            "金绳封装的【特殊改造】设计图（适用：Dan-Wesson 715 · 后握把）。"
            "在背包中右键使用，消耗一卷并记入《设计图册》，永久解锁工匠改造台的「加大型靶射木握把」项目。"
            " 效果：后坐力 -10%；枪械稳定性 +10%；开镜耗时 -5%。 已学会的设计图可在任意商店出售。"
        ),
        "stats": [
            {"name": "改造档位", "value": "特殊改造"},
            {"name": "适用武器", "value": "Dan-Wesson 715"},
            {"name": "安装槽位", "value": "后握把"},
        ],
    }

    # 2. Sync desc of every existing mod_plan_* whose exclusive part's effects changed
    plan_desc_updates = {
        "mod_plan_ue_m24_body_m24_advanced_action": (
            "金绳封装的【特殊改造】设计图（适用：M24 · 枪身/机匣）。"
            "在背包中右键使用，消耗一卷并记入《设计图册》，永久解锁工匠改造台的「先进枪机系统」项目。"
            " 效果：子弹物理伤害 +10%；暴击伤害 +25%；后坐力 -10%；枪械稳定性 +20%；解锁枪托、后握把与战术挂件接口。"
            " 已学会的设计图可在任意商店出售。"
        ),
        "mod_plan_ue_m24_stock_m24_carbon_spine_stock": (
            "金绳封装的【特殊改造】设计图（适用：M24 · 枪托）。"
            "在背包中右键使用，消耗一卷并记入《设计图册》，永久解锁工匠改造台的「玄脊碳纤维枪托」项目。"
            " 效果：暴击伤害 +10%；后坐力 -15%；枪械稳定性 +35%；换弹耗时 -20%。 已学会的设计图可在任意商店出售。"
        ),
        "mod_plan_ue_super90_magazine_super90_extended_tube": (
            "金绳封装的【特殊改造】设计图（适用：M4 Super90 · 弹匣）。"
            "在背包中右键使用，消耗一卷并记入《设计图册》，永久解锁工匠改造台的「加长管式弹仓」项目。"
            " 效果：弹匣容量 +3 发。 已学会的设计图可在任意商店出售。"
        ),
        "mod_plan_ue_saiga12k_magazine_saiga12k_drum20": (
            "红绳封装的【传说级改造】设计图（适用：Saiga 12K · 弹匣）。"
            "在背包中右键使用，消耗一卷并记入《设计图册》，永久解锁工匠改造台的「大弹鼓」项目。"
            " 效果：开镜耗时 +10%；换弹耗时 +30%；弹匣容量 +12 发。 已学会的设计图可在任意商店出售。"
        ),
        "mod_plan_ue_pit_viper2011_muzzle_pit_viper_si_compensator": (
            "金绳封装的【特殊改造】设计图（适用：Pit Viper 2011 · 枪口）。"
            "在背包中右键使用，消耗一卷并记入《设计图册》，永久解锁工匠改造台的「SI 枪口补偿器」项目。"
            " 效果：子弹物理伤害 +10%；后坐力 -15%；枪械稳定性 +10%；腰射散布 -10%；开镜耗时 -5%。"
            " 已学会的设计图可在任意商店出售。"
        ),
        "mod_plan_ue_pit_viper2011_reargrip_pit_viper_vip_scales": (
            "金绳封装的【特殊改造】设计图（适用：Pit Viper 2011 · 后握把）。"
            "在背包中右键使用，消耗一卷并记入《设计图册》，永久解锁工匠改造台的「蝮蛇防滑纹」项目。"
            " 效果：后坐力 -10%；枪械稳定性 +10%；腰射散布 -25%。 已学会的设计图可在任意商店出售。"
        ),
        "mod_plan_ue_rsh12_muzzle_rsh12_large_caliber_brake": (
            "金绳封装的【特殊改造】设计图（适用：RSH-12 · 枪口）。"
            "在背包中右键使用，消耗一卷并记入《设计图册》，永久解锁工匠改造台的「RSH 大口径枪口制退器」项目。"
            " 效果：子弹物理伤害 +10%；暴击伤害 +10%；后坐力 -35%；枪械稳定性 +40%；开镜耗时 +15%。"
            " 已学会的设计图可在任意商店出售。"
        ),
        "mod_plan_ue_rsh12_muzzle_rsh12_heavy_suppressor": (
            "金绳封装的【特殊改造】设计图（适用：RSH-12 · 枪口）。"
            "在背包中右键使用，消耗一卷并记入《设计图册》，永久解锁工匠改造台的「RSH 大口径消音器」项目。"
            " 效果：子弹物理伤害 +5%；暴击伤害 +20%；后坐力 -25%；枪械稳定性 +25%；开镜耗时 +15%；子弹速度 -20%。"
            " 已学会的设计图可在任意商店出售。"
        ),
        "mod_plan_ue_rsh12_grip_body_rsh12_heavy_grip": (
            "金绳封装的【特殊改造】设计图（适用：RSH-12 · 握把本体）。"
            "在背包中右键使用，消耗一卷并记入《设计图册》，永久解锁工匠改造台的「RSH 加重握把」项目。"
            " 效果：后坐力 -15%；枪械稳定性 +15%；开镜耗时 +10%。 已学会的设计图可在任意商店出售。"
        ),
        "mod_plan_ue_qbz191_muzzle_qbz191_argent_brake": (
            "在背包中使用后记入《设计图册》，可在工匠改造台单独选装 QBZ-191 的「鳞甲补偿器」。"
            "适用于原厂枪身、碳纤维螺旋过热系统和散热鳞甲枪机系统。"
            " 效果：子弹物理伤害 +10%；后坐力 -15%；枪械稳定性 +15%；腰射散布 -35%。"
            " 已学会鳞甲枪身设计图的角色可直接选装，余卷可出售。"
        ),
        "mod_plan_ue_qbz191_stock_qbz191_argent_stock": (
            "在背包中使用后记入《设计图册》，可在工匠改造台单独选装 QBZ-191 的「鳞甲后托」。"
            "适用于原厂枪身、碳纤维螺旋过热系统和散热鳞甲枪机系统。"
            " 效果：子弹物理伤害 +5%；后坐力 -5%；枪械稳定性 +5%；腰射散布 -25%。"
            " 已学会鳞甲枪身设计图的角色可直接选装，余卷可出售。"
        ),
        "mod_plan_ue_qbz191_reargrip_qbz191_argent_grip": (
            "在背包中使用后记入《设计图册》，可在工匠改造台单独选装 QBZ-191 的「鳞甲后握把」。"
            "适用于原厂枪身、碳纤维螺旋过热系统和散热鳞甲枪机系统。"
            " 效果：后坐力 -5%；腰射散布 -15%；开镜耗时 -10%；暴击伤害 +10%。"
            " 已学会鳞甲枪身设计图的角色可直接选装，余卷可出售。"
        ),
    }
    synced = 0
    skipped = []
    for pid, new_desc in plan_desc_updates.items():
        if pid not in items:
            skipped.append(pid)
            continue
        items[pid]["desc"] = new_desc
        synced += 1

    ITEMS_PATH.write_text(json.dumps(items, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"PATCHED items.json: added 1 new Special blueprint ({dw715_plan_id}) + synced {synced} existing blueprint descs (skipped {len(skipped)} not-yet-published ids)")


if __name__ == "__main__":
    patch_gunsmith()
    patch_items()
