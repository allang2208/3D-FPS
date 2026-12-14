"""Idempotently sync M4A1 base recoil tuning + Energy Accelerator System & exclusive Energy Magazines
in gunsmith.json and blueprint scrolls in items.json!"""

import json
from pathlib import Path

ROOT = Path(r"D:\FPS3D\FPSGAME")
GS_PATH = ROOT / "Content/ColdSteelData/gunsmith.json"
IT_PATH = ROOT / "Content/ColdSteelData/items.json"


def upsert_option(opt_list: list, entry: dict):
    eid = entry["id"]
    for i, cur in enumerate(opt_list):
        if cur.get("id") == eid:
            opt_list[i] = entry
            return "updated"
    opt_list.append(entry)
    return "added"


def sync_gunsmith():
    gs = json.loads(GS_PATH.read_text(encoding="utf-8-sig"))
    m4 = next(w for w in gs["weapons"] if w.get("id") == "ue_m4a1")

    # 1) Tune M4A1 base recoil lower, especially horizontal recoil!
    m4["base"]["recoil"] = 76
    m4["base"]["camera_shake"] = 82
    m4["base"]["horizontal_recoil_mult"] = 0.55
    print("GUNSMITH ue_m4a1.base: recoil=76, camera_shake=82, horizontal_recoil_mult=0.55")

    # 2) Energy Accelerator System + Stock + RearGrip + Exclusive Energy Magazines
    entries_single = {
        "body": {
            "id": "m4a1_energy_accelerator_system",
            "name": "能量加速系统",
            "mesh": "/Game/Weapons/M4/EnergyAccelerator_20261213/SK_M4_EnergyAccelerator_HK416.SK_M4_EnergyAccelerator_HK416",
            "description": "M4A1 专属传说级银锋电磁能量加速枪身改造。航空级 CNC 拉丝钛银护罩与双铜感应环重构枪管，前段悬浮三环电磁加速腔贯通电青高能轴向电浆束与跃动电弧，左侧机匣嵌合球形聚能核心。改造后隐藏枪口改造位并自动替换原厂弹匣为专属「聚能弹匣」。",
            "effects": [
                {"text": "子弹速度+100%", "benefit": 1},
                {"text": "暴击伤害+25%", "benefit": 1},
                {"text": "枪械稳定度+15%", "benefit": 1},
                {"text": "后坐力-15%", "benefit": 1},
                {"text": "无法装备枪口改造件，仅可使用专属聚能系列弹匣", "benefit": -1},
            ],
            "stats": {
                "bullet_speed_mult": 2.0,
                "crit_damage_bonus": 0.25,
                "stability_mult": 1.15,
                "recoil_mult": 0.85,
            },
            "special_effects": [
                "专属聚能弹匣｜解锁能量加速系统时同步解锁「聚能弹匣」并替换原厂弹匣，改造后隐藏枪口选项卡且无法使用通用弹匣（仅可装配聚能弹匣 / 聚能加长弹匣）。",
                "聚能充能｜全自动模式下开火命中目标获得 1 层「聚能」（持续时间无限，上限 100 层，每层提升半自动模式伤害 +2%）；叠加层数越高，枪身核心与环状电弧特效越强、光效越亮。",
                "聚能齐射（V 键切换）｜按 V 切换至半自动模式，单次开火消耗弹匣内全部剩余子弹，伤害为消耗子弹伤害之和 × 25% × (1 + 2% × 聚能层数)；半自动模式射击后、切换武器或死亡时清空聚能层数。",
            ],
        },
        "stock": {
            "id": "m4a1_energy_accel_stock",
            "name": "银锋能量后托",
            "description": "源自银锋能量加速步枪的 CNC 钛银镂空三角骨架后托，带碳纤维贴腮垫与精准对位缓冲接口，可无缝适配原厂、霜穹秘仪与能量加速全系 M4A1 机匣。",
            "effects": [
                {"text": "后坐力-14%", "benefit": 1},
                {"text": "稳定性+18%", "benefit": 1},
                {"text": "开镜耗时-10%", "benefit": 1},
            ],
            "stats": {
                "recoil_mult": 0.86,
                "stability_mult": 1.18,
                "ads_percent": -0.1,
            },
            "special_effects": [],
        },
        "reargrip": {
            "id": "m4a1_energy_accel_reargrip",
            "name": "银锋战术握把",
            "description": "银锋能量加速系统配套人体工学聚合物战术握把，斜纹防滑侧板与加深指槽提供稳定控枪手感，无缝适配全系 M4A1 机匣。",
            "effects": [
                {"text": "后坐力-10%", "benefit": 1},
                {"text": "稳定性+12%", "benefit": 1},
                {"text": "开镜耗时-6%", "benefit": 1},
            ],
            "stats": {
                "recoil_mult": 0.9,
                "stability_mult": 1.12,
                "ads_percent": -0.06,
            },
            "special_effects": [],
        },
    }

    for slot, entry in entries_single.items():
        st = upsert_option(m4["options"][slot], entry)
        print(f"GUNSMITH ue_m4a1.{slot}.{entry['id']}: {st}")

    mag_entries = [
        {
            "id": "m4a1_energy_accel_magazine",
            "name": "聚能弹匣",
            "description": "能量加速系统专属拆分弹匣，解锁能量加速系统时同步解锁并替换原厂弹匣。两侧嵌入九格电青充能指示条，随「聚能」层数提升同步增亮。",
            "effects": [
                {"text": "后坐力-10%", "benefit": 1},
                {"text": "弹容量+5", "benefit": 1},
            ],
            "stats": {
                "recoil_mult": 0.9,
                "mag_delta": 5,
            },
            "special_effects": [
                "能量加速系统专属｜解锁「能量加速系统」时同步解锁，替换原厂弹匣且仅限装备能量加速系统的 M4A1 使用。",
            ],
        },
        {
            "id": "m4a1_energy_accel_ext_magazine",
            "name": "聚能加长弹匣",
            "description": "沿用加长弹匣结构延展的高容量聚能弹匣，保留标准供弹塔与弹匣井锁口，侧翼充能条扩展至十三格高能电青光栅，显著提升单次半自动聚能齐射的总弹量上限。",
            "effects": [
                {"text": "后坐力-10%", "benefit": 1},
                {"text": "弹容量+10", "benefit": 1},
                {"text": "换弹时间+15%", "benefit": -1},
            ],
            "stats": {
                "recoil_mult": 0.9,
                "mag_delta": 10,
                "reload_mult": 1.15,
            },
            "special_effects": [
                "能量加速系统专属｜仅限装备「能量加速系统」的 M4A1 使用，可大幅放大单次半自动聚能齐射的弹量基数。",
            ],
        },
    ]

    for entry in mag_entries:
        st = upsert_option(m4["options"]["magazine"], entry)
        print(f"GUNSMITH ue_m4a1.magazine.{entry['id']}: {st}")

    GS_PATH.write_text(json.dumps(gs, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def make_plan(slot: str, slot_label: str, opt_id: str, opt_name: str, is_legendary: bool, effect_summary: str) -> dict:
    plan_id = f"mod_plan_ue_m4a1_{slot}_{opt_id}"
    tier_str = "legendary" if is_legendary else "special"
    rarity = "legendary" if is_legendary else "mythic"
    tier_cn = "传说级改造" if is_legendary else "特殊改造"
    type_cn = "传说改造件设计图" if is_legendary else "特殊改造件设计图"
    cord = "红绳" if is_legendary else "金绳"
    icon = "Icons/WovenScroll/mod_blueprint_legendary.png" if is_legendary else "Icons/WovenScroll/mod_blueprint_special.png"
    wmat = "/Game/Items/MagicScroll/Woven/MI_DesignRed.MI_DesignRed" if is_legendary else "/Game/Items/MagicScroll/Woven/MI_DesignGold.MI_DesignGold"
    price = 800 if is_legendary else 360
    return {
        "id": plan_id,
        "name": f"改造设计图·M4A1·{opt_name}",
        "type": type_cn,
        "category": "blueprint",
        "rarity": rarity,
        "grade": rarity,
        "modification_tier": tier_str,
        "mod_slot": slot,
        "mod_option": opt_id,
        "mod_option_name": opt_name,
        "mod_slot_label": slot_label,
        "mod_weapons": ["ue_m4a1"],
        "mod_scope_label": "M4A1",
        "grid_w": 1,
        "grid_h": 2,
        "stack": 1,
        "stack_max": 9,
        "maxStack": 9,
        "inventory_unit": "卷",
        "price": price,
        "sell_souls": price // 2,
        "icon": icon,
        "ue_icon": icon,
        "icon_fallback": f"改造设计图·M4A1·{opt_name}",
        "world_mesh": "/Game/Items/MagicScroll/Woven/SM_WovenScroll.SM_WovenScroll",
        "world_material": wmat,
        "desc": f"{cord}封装的【{tier_cn}】设计图（适用：M4A1 · {slot_label}）。在背包中右键使用，消耗一卷并记入《设计图册》，永久解锁工匠改造台的「{opt_name}」项目。 效果：{effect_summary} 已学会的设计图可在任意商店出售。",
        "stats": [
            {"name": "改造档位", "value": tier_cn},
            {"name": "适用武器", "value": "M4A1"},
            {"name": "安装槽位", "value": slot_label},
        ],
    }


def sync_items():
    items = json.loads(IT_PATH.read_text(encoding="utf-8-sig"))

    # Remove old standalone blueprint for 聚能弹匣 (now auto-unlocked simultaneously with 能量加速系统!)
    old_mag_plan = "mod_plan_ue_m4a1_magazine_m4a1_energy_accel_magazine"
    if old_mag_plan in items:
        del items[old_mag_plan]
        print(f"ITEMS {old_mag_plan}: removed (auto-unlocked with 能量加速系统)")

    plans = [
        make_plan("body", "枪身主体", "m4a1_energy_accelerator_system", "能量加速系统", True,
                  "子弹速度+100%；暴击伤害+25%；枪械稳定度+15%；后坐力-15%；同步解锁专属「聚能弹匣」（隐藏枪口位）；支持 V 键切换半自动全弹齐射与 100 层无限「聚能」叠伤（+2%/层），层数越高光效越强。"),
        make_plan("stock", "枪托", "m4a1_energy_accel_stock", "银锋能量后托", False,
                  "后坐力-14%；稳定性+18%；开镜耗时-10%。"),
        make_plan("reargrip", "后握把", "m4a1_energy_accel_reargrip", "银锋战术握把", False,
                  "后坐力-10%；稳定性+12%；开镜耗时-6%。"),
        make_plan("magazine", "弹匣", "m4a1_energy_accel_ext_magazine", "聚能加长弹匣", False,
                  "后坐力-10%；弹容量+10；换弹时间+15%；仅限装备「能量加速系统」的 M4A1 使用，配备十三格发光充能条。"),
    ]
    for p in plans:
        existed = p["id"] in items
        items[p["id"]] = p
        print(f"ITEMS {p['id']}: {'updated' if existed else 'added'}")
    IT_PATH.write_text(json.dumps(items, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sync_gunsmith()
    sync_items()
    print("SYNC_JSON_COMPLETE")
