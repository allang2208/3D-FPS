"""Step 6B: Atomically register M16A2 Legendary Body "晨曦裁决 · 圣契枪身系统"
into Content/ColdSteelData/{gunsmith,items,status_effects}.json with full passive stats,
"圣律共鸣" & 3.5m "圣辉净化波" descriptions, and status-bar definitions.
"""
import json
from pathlib import Path

ROOT = Path(r"D:\FPS3D\FPSGAME\Content\ColdSteelData")
GS_PATH = ROOT / "gunsmith.json"
ITEMS_PATH = ROOT / "items.json"
STATUS_PATH = ROOT / "status_effects.json"

WEAPON_ID = "ue_m16a2"
OPT_ID = "m16a2_dawn_verdict_system"
PLAN_ID = f"mod_plan_{WEAPON_ID}_body_{OPT_ID}"
MESH_PATH = "/Game/Weapons/M16A2/DawnVerdict_20261214/SK_M16_DawnVerdict_Manny.SK_M16_DawnVerdict_Manny"


def update_gunsmith():
    data = json.loads(GS_PATH.read_text(encoding="utf-8-sig"))
    m16 = next((w for w in data["weapons"] if w.get("id") == WEAPON_ID), None)
    if m16 is None:
        raise RuntimeError(f"Missing weapon {WEAPON_ID} in gunsmith.json")

    allowed = m16.setdefault("allowed", [])
    if "body" not in allowed:
        allowed.insert(0, "body")
    # M16A2 initially exposes a single bottom-rail tactical slot (zero secondary side mount).
    if "tactical_secondary" in allowed:
        allowed.remove("tactical_secondary")

    body_opts = [
        {
            "id": "false",
            "name": "M16A2 原厂枪身",
            "description": "原厂标准阳极氧化铝合金提把机匣与肋纹护木。",
            "effects": [],
            "stats": {},
            "special_effects": [],
        },
        {
            "id": OPT_ID,
            "name": "晨曦裁决 · 圣契枪身系统",
            "mesh": MESH_PATH,
            "description": (
                "M16A2 专属传说级圣契主题枪身改造。暖象牙白哑光陶瓷与香槟古金镶边重构经典固定提把机匣与六边形棱面护木，"
                "左侧机匣平嵌 24 切面通透金色晶石核心，护木长窗显露熔金导能管，弹匣井前缘设三道暗金散热鳃，"
                "支持长按左键持续全自动三连发，并保留原厂机瞄、导轨瞄具、枪口、前握把、弹匣、后握把、枪托与下方导轨战术挂件全部 8 槽配件兼容。"
            ),
            "effects": [
                {"text": "有效射程+25%（120→150m）", "benefit": 1},
                {"text": "后坐力-20%", "benefit": 1},
                {"text": "稳定性+20%", "benefit": 1},
                {"text": "物理伤害+15%", "benefit": 1},
                {"text": "长按左键可持续全自动三连发", "benefit": 1},
                {"text": "保留全部 8 槽配件兼容", "benefit": 1},
            ],
            "stats": {
                "range_mult": 1.25,
                "recoil_mult": 0.80,
                "stability_mult": 1.20,
                "physical_damage_mult": 1.15,
            },
            "special_effects": [
                "圣律共鸣｜连续打出完整三连发命中叠 1 层「圣律」（上限 5 层，每层持续 5 秒，到期仅减少 1 层并重新计次）。每层提供暴击伤害 +5%、射击组间间隔 -10%（满 5 层暴击伤害 +25%、组间间隔 -50%）。",
                "圣辉净化波｜满 5 层时，下一轮完整三连发命中在目标处引爆 3.5 m 圣辉净化波：对范围内敌方造成魔法伤害（以智力为主、精神为辅，零耗蓝），并按伤害值的 25% 为 3.5 m 内所有友方单位恢复生命值（10 秒内置冷却）。可触发时枪身散热孔散发耀眼金光，进入冷却后光线暗淡。",
            ],
        },
    ]

    opts = m16.setdefault("options", {})
    new_opts = {"body": body_opts}
    for k, v in opts.items():
        if k != "body":
            new_opts[k] = v
    m16["options"] = new_opts

    GS_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("UPDATED gunsmith.json:", WEAPON_ID, "stats=", body_opts[1]["stats"])


def update_items():
    data = json.loads(ITEMS_PATH.read_text(encoding="utf-8-sig"))
    plan = {
        "id": PLAN_ID,
        "name": "改造设计图·M16A2·晨曦裁决 · 圣契枪身系统",
        "type": "传说改造件设计图",
        "category": "blueprint",
        "rarity": "legendary",
        "grade": "legendary",
        "modification_tier": "legendary",
        "mod_slot": "body",
        "mod_option": OPT_ID,
        "mod_option_name": "晨曦裁决 · 圣契枪身系统",
        "mod_slot_label": "枪身主体",
        "mod_weapons": [WEAPON_ID],
        "mod_scope_label": "M16A2",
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
        "icon_fallback": "改造设计图·M16A2·晨曦裁决 · 圣契枪身系统",
        "world_mesh": "/Game/Items/MagicScroll/Woven/SM_WovenScroll.SM_WovenScroll",
        "world_material": "/Game/Items/MagicScroll/Woven/MI_DesignRed.MI_DesignRed",
        "desc": (
            "红绳封装的【传说级改造】设计图（适用：M16A2 · 枪身主体）。"
            "在背包中右键使用，消耗一卷并记入《设计图册》，永久解锁工匠改造台的「晨曦裁决 · 圣契枪身系统」："
            "有效射程 +25%（120→150m）、后坐力 -20%、稳定性 +20%、物理伤害 +15%，长按左键可持续全自动三连发，保留全部 8 槽配件兼容；"
            "专属【圣律共鸣】完整三连发命中叠层提升暴击伤害与三连发节奏，满 5 层下一轮完整三连发命中零耗蓝引爆 3.5 m【圣辉净化波】（智力主/精神副魔法伤害 + 伤害值 25% 治疗范围内全部友方，10s 冷却）。"
            "已学会的设计图可在任意商店出售。"
        ),
        "stats": [
            {"name": "改造档位", "value": "传说级改造"},
            {"name": "适用武器", "value": "M16A2"},
            {"name": "安装槽位", "value": "枪身主体"},
        ],
    }
    data[PLAN_ID] = plan
    ITEMS_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("UPDATED items.json:", PLAN_ID)


def update_status_effects():
    data = json.loads(STATUS_PATH.read_text(encoding="utf-8-sig"))
    entries = data["effects"]
    new_entries = [
        {
            "type": "sacredCadence",
            "name": "圣律",
            "icon": "律",
            "color": "#f5c84c",
            "description": "M16A2「晨曦裁决 · 圣契枪身系统」专属状态：完整三连发命中叠 1 层（上限 5 层，每层持续 5 秒，到期仅减少 1 层并重新计次）。每层暴击伤害 +5%、三连发射击组间间隔 -10%；满 5 层且圣辉未冷却时枪身散热孔散发耀眼金光，下一轮完整三连发命中零耗蓝引爆 3.5 m 圣辉净化波（智力主/精神副魔法伤害，并以伤害值 25% 治疗范围内全部友方，10 秒冷却）。",
            "kind": "buff",
            "group": "triggered",
        },
        {
            "type": "sacredCadenceCooldown",
            "name": "圣辉冷却",
            "icon": "辉",
            "color": "#8e7650",
            "description": "M16A2「晨曦裁决 · 圣契枪身系统」圣辉净化波 10 秒内置冷却中，枪身散热孔光线暗淡；冷却期间仍可维持与叠加「圣律」层数，冷却结束后散热孔重燃耀眼金光。",
            "kind": "buff",
            "group": "triggered",
        },
    ]
    for item in new_entries:
        idx = next((i for i, e in enumerate(entries) if e.get("type") == item["type"]), None)
        if idx is not None:
            entries[idx] = item
        else:
            entries.append(item)
    STATUS_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("UPDATED status_effects.json: sacredCadence, sacredCadenceCooldown")


if __name__ == "__main__":
    update_gunsmith()
    update_items()
    update_status_effects()
