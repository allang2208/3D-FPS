"""Step 6B: Atomically register M16A2 2nd Legendary Body "星陨仪轨 · 精密星图枪身系统"
(m16a2_astral_orrery_system) into Content/ColdSteelData/{gunsmith,items}.json, preserving
M16A2 Factory AND Dawn Verdict body options intact!

Exact User-Specified Passive & Stats:
  - Firing Mode: Synchronized 5-bullet Quincunx Volley (square 4 corners + center dot per trigger pull)
    * 0–50 m: ZERO spread (parallel precision geometric constellation)
    * >50 m: Subtle progressive distance-based outward dispersion
  - Attack Power (物理攻击力): +15%  (physical_attack_mult: 1.15)
  - Physical Armor Penetration (物理穿透): +15%  (physical_armor_penetration: 0.15)
  - Recoil (后坐力): +35%  (recoil_mult: 1.35)
  - Stability (稳定性): -15%  (stability_mult: 0.85)
"""
import json
from pathlib import Path

ROOT = Path(r"D:\FPS3D\FPSGAME\Content\ColdSteelData")
GS_PATH = ROOT / "gunsmith.json"
ITEMS_PATH = ROOT / "items.json"

WEAPON_ID = "ue_m16a2"
OPT_ID = "m16a2_astral_orrery_system"
PLAN_ID = f"mod_plan_{WEAPON_ID}_body_{OPT_ID}"
MESH_PATH = "/Game/Weapons/M16A2/AstralOrrery_20261215/SK_M16_AstralOrrery_Manny.SK_M16_AstralOrrery_Manny"


def update_gunsmith():
    data = json.loads(GS_PATH.read_text(encoding="utf-8-sig"))
    m16 = next((w for w in data["weapons"] if w.get("id") == WEAPON_ID), None)
    if m16 is None:
        raise RuntimeError(f"Missing weapon {WEAPON_ID} in gunsmith.json")

    allowed = m16.setdefault("allowed", [])
    if "body" not in allowed:
        allowed.insert(0, "body")

    astral_opt = {
        "id": OPT_ID,
        "name": "星陨仪轨 · 精密星图枪身系统",
        "mesh": MESH_PATH,
        "description": (
            "M16A2 专属传说级高精度科幻仪轨枪身改造。以冷铣拉丝钢一体裂刃、镜面锻造碳纤维镂空菱形舱与 31 mm 无补偿器方形光导枪管重构上机匣与护木，"
            "核心内置三轴同心悬浮陀螺环与星蓝奇点球核（开火与蓄力时高速超频旋转并绽放全息流光弧）。"
            "轻点左键触发「星图五联齐射」（单次齐射 5 枚正方形四角加中心点精密弹丸，50 m 内零扩散，超出后随距离逐步散布）；"
            "长按左键无需切换开火模式即可蓄力 1.5s 发射零耗弹「星陨电浆炮」，命中目标或硬表面引爆大范围蓝色电浆能量爆炸（智力主/精神副高额魔法伤害），射后剧烈上抬并手动替换过热球核与仪轨环。"
        ),
        "effects": [
            {"text": "轻点·星图齐射：单次发射5颗子弹（正方形四角+中心点，50m内零扩散）", "benefit": 1},
            {"text": "长按1.5s·星陨电浆炮：零耗弹发射高额智/精电浆爆炸，射后替换球核", "benefit": 1},
            {"text": "物理攻击力+15%", "benefit": 1},
            {"text": "物理穿透+15%", "benefit": 1},
            {"text": "后坐力+35%", "benefit": -1},
            {"text": "稳定性-15%", "benefit": -1},
        ],
        "stats": {
            "physical_damage_mult": 1.15,
            "physical_armor_penetration": 0.15,
            "recoil_mult": 1.35,
            "stability_mult": 0.85,
        },
        "special_effects": [
            "星图五联齐射｜轻点左键单次同步齐射 5 颗子弹（消耗至多 5 发弹药，呈正方形四角 + 中心点分布），50 m 内零扩散并行，超出 50 m 后随距离逐步细微散布。",
            "星陨超载电浆炮｜无需切换开火模式，长按左键蓄力 1.5 s（零弹药消耗，空匣也可蓄力）发射强化星陨电浆炮；蓄力时三轴陀螺环急剧加速、球核与方形枪管高能闪耀，命中任意敌人或硬表面触发 3.8 m 蓝色电浆能量爆炸，造成高额智力（主）与精神（副）魔法伤害，射后伴随重型枪口上抬并执行专属球核与仪轨环替换动作。",
        ],
    }

    opts = m16.setdefault("options", {})
    body_opts = list(opts.get("body", []))
    idx = next((i for i, o in enumerate(body_opts) if o.get("id") == OPT_ID), None)
    if idx is not None:
        body_opts[idx] = astral_opt
    else:
        body_opts.append(astral_opt)
    opts["body"] = body_opts

    GS_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("UPDATED gunsmith.json:", WEAPON_ID, OPT_ID, "stats=", astral_opt["stats"])


def update_items():
    data = json.loads(ITEMS_PATH.read_text(encoding="utf-8-sig"))
    plan = {
        "id": PLAN_ID,
        "name": "改造设计图·M16A2·星陨仪轨 · 精密星图枪身系统",
        "type": "传说改造件设计图",
        "category": "blueprint",
        "rarity": "legendary",
        "grade": "legendary",
        "modification_tier": "legendary",
        "mod_slot": "body",
        "mod_option": OPT_ID,
        "mod_option_name": "星陨仪轨 · 精密星图枪身系统",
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
        "icon_fallback": "改造设计图·M16A2·星陨仪轨 · 精密星图枪身系统",
        "world_mesh": "/Game/Items/MagicScroll/Woven/SM_WovenScroll.SM_WovenScroll",
        "world_material": "/Game/Items/MagicScroll/Woven/MI_DesignRed.MI_DesignRed",
        "desc": (
            "红绳封装的【传说级改造】设计图（适用：M16A2 · 枪身主体）。"
            "在背包中右键使用，消耗一卷并记入《设计图册》，永久解锁工匠改造台的「星陨仪轨 · 精密星图枪身系统」："
            "轻点左键单次齐射 5 颗子弹（正方形四角 + 中心点分布，50 m 内零扩散，超出 50 m 后随距离逐步散布）；"
            "长按左键 1.5 s 无需切换模式即可零耗弹发射「星陨电浆炮」，命中敌人或硬表面触发蓝色电浆爆炸（高额智力主/精神副魔法伤害），射后重型上抬并手动替换过热球核与仪轨环；"
            "物理攻击力 +15%、物理穿透 +15%、后坐力 +35%、稳定性 -15%，保留全部 8 槽配件兼容。"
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


if __name__ == "__main__":
    update_gunsmith()
    update_items()
