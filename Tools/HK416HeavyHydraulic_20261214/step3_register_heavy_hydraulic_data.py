"""
Step 3: Idempotently register HK416 Legendary Body System "液压重锤重工系统"
        (hk416_heavy_hydraulic_system) across:
          - Content/ColdSteelData/gunsmith.json      (ue_hk416 -> options.body)
          - Content/ColdSteelData/items.json         (mod_plan_ue_hk416_body_hk416_heavy_hydraulic_system)
          - Content/ColdSteelData/skills.json        (hk416HeavyPierce)
          - Content/ColdSteelData/status_effects.json (hk416HydraulicStabilize, hk416HeavyPierce)
"""

import json
from pathlib import Path

DATA_DIR = Path(r"D:\FPS3D\FPSGAME\Content\ColdSteelData")


def upsert_gunsmith():
    p = DATA_DIR / "gunsmith.json"
    d = json.loads(p.read_text(encoding="utf-8-sig"))
    hk = next(w for w in d["weapons"] if w.get("id") == "ue_hk416")
    body_opts = hk["options"].setdefault("body", [])

    entry = {
        "id": "hk416_heavy_hydraulic_system",
        "name": "液压重锤重工系统",
        "mesh": "/Game/Weapons/HK416/HeavyHydraulic_20261214/SK_HK416_HeavyHydraulic_Manny.SK_HK416_HeavyHydraulic_Manny",
        "description": "HK416 专属传说级工业重火力枪身改造。整块 CNC 切削钨灰铝合金镂空护木与强化上机匣取代原厂包覆，两侧对称挂载赭黄工业液压阀块与双联镀铬重型缓冲活塞杆，前段半开放骨架完全裸露 120 孔热蓝彩虹回火钛合金散热枪管套与双腔 CNC 矩形重型制退器；完整保留原厂机瞄、导轨瞄具、全系枪口、前握把、后托（与可调式战术后托同轴直连）、后握把与弹匣兼容。",
        "effects": [
            {"text": "物理伤害+30%", "benefit": 1},
            {"text": "护甲穿透+15%", "benefit": 1},
            {"text": "换弹速度+15%", "benefit": 1},
            {"text": "护木两侧安装双联液压系统，无法装备护木侧挂件（保留枪口槽位）", "benefit": 0},
        ],
        "stats": {
            "physical_damage_mult": 1.30,
            "physical_armor_penetration": 0.15,
            "reload_mult": 0.8695652173913043,
            "empty_reload_mult": 0.8695652173913043,
        },
        "special_effects": [
            "液压稳压｜持续连射时双联镀铬液压杆逐步锁紧，每连续发射 5 发叠加 1 层「液压稳压」（上限 6 层，停火 5 秒后逐层衰减）：每层降低后坐力 -5%、护甲穿透 +5%（满层后坐力 -30%、护甲穿透 +30%），枪管内芯随层数升温泛红。",
            "重穿模式｜专属 G 键主动技能（持续 15 秒，结束后冷却 15 秒）：液压杆切换高冲程重击拍击，期间「液压稳压」不减少持续时间；射速锁定 300 发/分钟、伤害 +500%，每发化为加粗高动能熔金穿甲热弹（穿透 5 名目标、每发造成武器伤害 50% 的韧性伤害、命中已破韧目标时暴击伤害 +50%，命中目标触发近战重击音效反馈）。",
        ],
    }

    idx = next((i for i, o in enumerate(body_opts) if o.get("id") == entry["id"]), None)
    if idx is None:
        body_opts.append(entry)
    else:
        body_opts[idx] = entry
    p.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"SYNCED gunsmith.json: hk416_heavy_hydraulic_system (total HK416 body options={len(body_opts)})")


def upsert_items():
    p = DATA_DIR / "items.json"
    d = json.loads(p.read_text(encoding="utf-8-sig"))
    plan_id = "mod_plan_ue_hk416_body_hk416_heavy_hydraulic_system"
    d[plan_id] = {
        "id": plan_id,
        "name": "改造设计图·HK416·液压重锤重工系统",
        "type": "传说改造件设计图",
        "category": "blueprint",
        "rarity": "legendary",
        "grade": "legendary",
        "modification_tier": "legendary",
        "mod_slot": "body",
        "mod_option": "hk416_heavy_hydraulic_system",
        "mod_option_name": "液压重锤重工系统",
        "mod_slot_label": "枪身主体",
        "mod_weapons": ["ue_hk416"],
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
        "icon_fallback": "改造设计图·HK416·液压重锤重工系统",
        "world_mesh": "/Game/Items/MagicScroll/Woven/SM_WovenScroll.SM_WovenScroll",
        "world_material": "/Game/Items/MagicScroll/Woven/MI_DesignRed.MI_DesignRed",
        "desc": "红绳封装的【传说级改造】设计图（适用：HK416 · 枪身主体）。在背包中右键使用，消耗一卷并记入《设计图册》，永久解锁工匠改造台的「液压重锤重工系统」项目。 效果：物理伤害+30%；护甲穿透+15%；换弹速度+15%；护木两侧为双联液压装置（锁定侧挂件，保留枪口槽位）；核心被动【液压稳压】：每连射5发叠1层（上限6层，停火5秒逐层衰减），每层后坐力-5%、护甲穿透+5%；专属G键【重穿模式】（持续15秒，冷却15秒）：液压稳压不衰减、射速锁定300发/分钟、伤害+500%、高动能加粗热弹穿透5名目标、每发造成武器伤害50%韧性伤害、命中破韧目标暴击伤害+50%并触发近战重击音效。 已学会的设计图可在任意商店出售。",
        "stats": [
            {"name": "改造档位", "value": "传说级改造"},
            {"name": "适用武器", "value": "HK416"},
            {"name": "安装槽位", "value": "枪身主体"},
        ],
    }
    p.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"SYNCED items.json: {plan_id}")


def upsert_skills():
    p = DATA_DIR / "skills.json"
    d = json.loads(p.read_text(encoding="utf-8-sig"))
    d["hk416HeavyPierce"] = {
        "name": "重穿模式",
        "icon": "Skills/hk416_heavy_pierce_cold_steel.png",
        "description": "HK416「液压重锤重工系统」专属能力：按 G 切换双联液压杆高冲程重击拍击，持续 15 秒（结束后进入 15 秒冷却）。期间「液压稳压」不减少持续时间，射速锁定 300 发/分钟，伤害 +500%，每发化为高动能加粗穿甲热弹：穿透 5 名目标、每发造成武器伤害 50% 的韧性伤害、命中已破韧目标时暴击伤害 +50%，并伴随近战重击命中音效与熔金弹道特效。",
    }
    p.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("SYNCED skills.json: hk416HeavyPierce")


def upsert_status_effects():
    p = DATA_DIR / "status_effects.json"
    d = json.loads(p.read_text(encoding="utf-8-sig"))
    effs = d["effects"]
    new_entries = [
        {
            "type": "hk416HydraulicStabilize",
            "name": "液压稳压",
            "icon": "压",
            "color": "#e5a838",
            "description": "HK416「液压重锤重工系统」核心被动：每连续发射 5 发叠加 1 层（上限 6 层，停火 5 秒逐层衰减），每层降低后坐力 -5%、护甲穿透 +5%；「重穿模式」期间持续时间锁定不衰减。",
            "kind": "buff",
            "group": "triggered",
        },
        {
            "type": "hk416HeavyPierce",
            "name": "重穿模式",
            "icon": "穿",
            "color": "#ff6a1a",
            "description": "HK416「液压重锤重工系统」专属高冲程模式：持续 15 秒。「液压稳压」不衰减，射速锁定 300 发/分钟，伤害 +500%，每发化为高动能穿甲热弹（穿透 5 名目标、造成武器伤害 50% 韧性伤害、命中已破韧目标暴击伤害 +50%）。",
            "kind": "buff",
            "group": "triggered",
        },
    ]
    for ne in new_entries:
        idx = next((i for i, e in enumerate(effs) if e.get("type") == ne["type"]), None)
        if idx is None:
            effs.append(ne)
        else:
            effs[idx] = ne
    p.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("SYNCED status_effects.json: hk416HydraulicStabilize, hk416HeavyPierce")


if __name__ == "__main__":
    upsert_gunsmith()
    upsert_items()
    upsert_skills()
    upsert_status_effects()
    print("HEAVY_HYDRAULIC_DATA_REGISTERED_OK")
