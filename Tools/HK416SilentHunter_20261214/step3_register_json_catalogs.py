"""
Step 3: Atomically register HK416 Legendary Receiver "寂静猎手消音一体化系统"
        into Content/ColdSteelData/gunsmith.json & Content/ColdSteelData/items.json.

Exact User-Specified Stats:
  - 无法使用枪口改造 (integrated suppressor, hides muzzle slot in UI + strips in Normalize)
  - 有效射程 -25%  -> range_mult: 0.75              (90 m -> 67.5 m)
  - 射速 -15%      -> fire_interval_mult: 1 / 0.85   (0.075 s / 800 RPM -> 0.088235 s / 680 RPM)
  - 伤害 +35%      -> physical_damage_mult: 1.35     (30 -> 40.5)
  - 后坐力 -25%    -> recoil_mult: 0.75              (100 -> 75)
  - 稳定性 +15%    -> stability_mult: 1.15
"""

import json
from pathlib import Path

ROOT = Path(r"D:\FPS3D\FPSGAME\Content\ColdSteelData")
GS_PATH = ROOT / "gunsmith.json"
ITEMS_PATH = ROOT / "items.json"

WEAPON_ID = "ue_hk416"
OPT_ID = "hk416_silent_hunter_system"
PLAN_ID = f"mod_plan_{WEAPON_ID}_body_{OPT_ID}"
MESH_PATH = "/Game/Weapons/HK416/SilentHunter_20261214/SK_HK416_SilentHunter_Manny.SK_HK416_SilentHunter_Manny"


def update_gunsmith():
    data = json.loads(GS_PATH.read_text(encoding="utf-8"))
    hk = next((w for w in data["weapons"] if w.get("id") == WEAPON_ID), None)
    if hk is None:
        raise RuntimeError(f"Missing weapon {WEAPON_ID} in gunsmith.json")

    allowed = hk.setdefault("allowed", [])
    if "body" not in allowed:
        allowed.insert(0, "body")

    body_opts = [
        {
            "id": "false",
            "name": "HK416 原厂枪身",
            "description": "原厂标准阳极氧化铝合金机匣、四面战术导轨与外露消焰枪口。",
            "effects": [],
            "stats": {},
            "special_effects": [],
        },
        {
            "id": OPT_ID,
            "name": "寂静猎手消音一体化系统",
            "mesh": MESH_PATH,
            "description": (
                "HK416 专属传说级消音一体化隐身枪身改造。整块 CNC 缎面枪铁与锻造碳纤维折面护木无缝衔接，"
                "上机匣切削为隐身钻石多面体装甲并内嵌熔橙微光散热槽，前段以一体化楔形多面体消音罩与三阶斜切排焰孔取代外露枪管，"
                "弹匣井外覆锻碳折面护板；完整保留原厂机瞄、导轨瞄具、全系前握把、后托、后握把、扩容弹匣与弹鼓兼容。"
            ),
            "effects": [
                {"text": "伤害+35%", "benefit": 1},
                {"text": "后坐力-25%", "benefit": 1},
                {"text": "稳定性+15%", "benefit": 1},
                {"text": "有效射程-25%", "benefit": -1},
                {"text": "射速-15%", "benefit": -1},
                {"text": "集成消音一体化枪口，无法装备枪口改造件", "benefit": 0},
            ],
            "stats": {
                "physical_damage_mult": 1.35,
                "recoil_mult": 0.75,
                "stability_mult": 1.15,
                "range_mult": 0.75,
                "fire_interval_mult": 1.0 / 0.85,
            },
            "special_effects": [
                "消音一体化｜内置隐身楔形消音系统，显著降低枪声、枪口火光与开火声响警戒范围；装备后隐藏枪口选项卡且无法安装其他枪口改造件。"
            ],
        },
    ]

    # Put "body" cleanly in options dict
    opts = hk.setdefault("options", {})
    opts["body"] = body_opts

    GS_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("UPDATED gunsmith.json:", WEAPON_ID, "allowed=", hk["allowed"], "body_ids=", [x["id"] for x in body_opts])


def update_items():
    data = json.loads(ITEMS_PATH.read_text(encoding="utf-8"))
    plan = {
        "id": PLAN_ID,
        "name": "改造设计图·HK416·寂静猎手消音一体化系统",
        "type": "传说改造件设计图",
        "category": "blueprint",
        "rarity": "legendary",
        "grade": "legendary",
        "modification_tier": "legendary",
        "mod_slot": "body",
        "mod_option": OPT_ID,
        "mod_option_name": "寂静猎手消音一体化系统",
        "mod_slot_label": "枪身主体",
        "mod_weapons": [WEAPON_ID],
        "mod_scope_label": "HK416",
        "grid_w": 1,
        "grid_h": 2,
        "stack": 1,
        "stack_max": 9,
        "maxStack": 9,
        "inventory_unit": "卷",
        "price": 800,
        "sell_souls": 400,
        "icon": "Icons/WovenScroll/mod_blueprint_legendary.png",
        "ue_icon": "Icons/WovenScroll/mod_blueprint_legendary.png",
        "icon_fallback": "改造设计图·HK416·寂静猎手消音一体化系统",
        "world_mesh": "/Game/Items/MagicScroll/Woven/SM_WovenScroll.SM_WovenScroll",
        "world_material": "/Game/Items/MagicScroll/Woven/MI_DesignRed.MI_DesignRed",
        "desc": (
            "红绳封装的【传说级改造】设计图（适用：HK416 · 枪身主体）。"
            "在背包中右键使用，消耗一卷并记入《设计图册》，永久解锁工匠改造台的「寂静猎手消音一体化系统」项目。 "
            "效果：伤害+35%；后坐力-25%；稳定性+15%；有效射程-25%；射速-15%；内置消音一体化枪口（降低枪声与枪口火光），使用时无法使用枪口改造。 "
            "已学会的设计图可在任意商店出售。"
        ),
        "stats": [
            {"name": "改造档位", "value": "传说级改造"},
            {"name": "适用武器", "value": "HK416"},
            {"name": "安装槽位", "value": "枪身主体"},
        ],
    }
    data[PLAN_ID] = plan
    ITEMS_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("UPDATED items.json:", PLAN_ID)


if __name__ == "__main__":
    update_gunsmith()
    update_items()
