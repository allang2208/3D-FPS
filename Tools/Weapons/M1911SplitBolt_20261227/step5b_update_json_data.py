"""Step 5b (Game R3): Register M1911 Split-Bolt Body (m1911_split_bolt) and
Separated SB2 Frameless Sapphire Micro-Reflex Optic (m1911_sb2_micro_reflex)
in Content/ColdSteelData/gunsmith.json & items.json — STRICT ZERO STATS / ZERO SPECIAL EFFECTS!
"""
import json
from pathlib import Path

DATA_DIR = Path(r"D:\FPS3D\FPSGAME\Content\ColdSteelData")
GUNSMITH_PATH = DATA_DIR / "gunsmith.json"
ITEMS_PATH = DATA_DIR / "items.json"

# 1. Update gunsmith.json
gs = json.loads(GUNSMITH_PATH.read_text(encoding="utf-8"))
m1911 = next(w for w in gs["weapons"] if w["id"] == "ue_m1911")

if "body" not in m1911["allowed"]:
    m1911["allowed"].insert(0, "body")

m1911["options"]["body"] = [
    {
        "id": "false",
        "name": "原厂枪身",
        "description": "使用 M1911 原厂锻钢套筒、单槽防尘罩与经典木质握把。",
        "stats": {},
        "effects": [],
        "special_effects": [],
    },
    {
        "id": "m1911_split_bolt",
        "name": "裂栓协议 · M1911-SB2 枪身",
        "mesh": "/Game/Weapons/M1911/SplitBolt_20261227/SK_N9_SplitBolt_Manny.SK_N9_SplitBolt_Manny",
        "description": "M1911 专属传说级分裂套筒枪身改造。采用锻造碳纤固定式前罩、双侧液压阻尼连杆、电光冰蓝分裂光缝、镜面拉丝后套筒与双侧平齐蓝宝石数显屏，搭配一体式三槽战术下导轨、内凹 .578-28 通用螺纹枪口、CNC 双切口扳机护圈、超薄锻碳包边菱纹防滑握把片与可视透窗弹匣；兼容单持、双持及全槽位配件（数值与特殊效果待后续设定）。",
        "effects": [],
        "stats": {},
        "special_effects": [],
    },
]

optic_list = [o for o in m1911["options"].get("optic", []) if o.get("id") != "m1911_sb2_micro_reflex"]
optic_list.append({
    "id": "m1911_sb2_micro_reflex",
    "name": "SB2 无框蓝宝石微型反射镜",
    "mesh": "/Game/Weapons/M1911/SplitBolt_20261227/Meshes/SM_SB2_MicroReflex_M1911.SM_SB2_MicroReflex_M1911",
    "description": "裂栓协议独立拆装 1× 无框蓝宝石微型反射瞄具，采用哑黑 DLC 精加工基座与电光冰蓝倒角透光镜片，内置光学无穷远全息冰蓝尖顶准星与中心精瞄点，同时适配裂栓协议与原厂 M1911 套筒（数值与特殊效果待后续设定）。",
    "effects": [],
    "stats": {},
    "special_effects": [],
})
m1911["options"]["optic"] = optic_list

# Reorder options keys so "body" sits cleanly at front (matching ue_desert_eagle)
opts = m1911["options"]
ordered_opts = {"body": opts["body"]}
for k, v in opts.items():
    if k != "body":
        ordered_opts[k] = v
m1911["options"] = ordered_opts

GUNSMITH_PATH.write_text(json.dumps(gs, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print("GUNSMITH_JSON_UPDATED_OK")

# 2. Update items.json with Legendary Body Scroll + Special Optic Scroll (Zero Stats!)
items = json.loads(ITEMS_PATH.read_text(encoding="utf-8"))

items["mod_plan_ue_m1911_body_m1911_split_bolt"] = {
    "id": "mod_plan_ue_m1911_body_m1911_split_bolt",
    "name": "改造设计图·M1911·裂栓协议 · M1911-SB2 枪身",
    "type": "传说改造件设计图",
    "category": "blueprint",
    "rarity": "legendary",
    "grade": "legendary",
    "modification_tier": "legendary",
    "mod_slot": "body",
    "mod_option": "m1911_split_bolt",
    "mod_option_name": "裂栓协议 · M1911-SB2 枪身",
    "mod_slot_label": "枪身主体",
    "mod_weapons": ["ue_m1911"],
    "mod_scope_label": "M1911",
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
    "icon_fallback": "改造设计图·M1911·裂栓协议 · M1911-SB2 枪身",
    "world_mesh": "/Game/Items/MagicScroll/Woven/SM_WovenScroll.SM_WovenScroll",
    "world_material": "/Game/Items/MagicScroll/Woven/MI_DesignRed.MI_DesignRed",
    "desc": "红绳封装的【传说级改造】设计图（适用：M1911 · 枪身主体）。在背包中右键使用，消耗一卷并记入《设计图册》，永久解锁工匠改造台的「裂栓协议 · M1911-SB2 枪身」项目。完整兼容单持、双持及全部通用配件（数值与特殊效果待后续设定）。已学会的设计图可在任意商店出售。",
    "stats": [
        {"name": "改造档位", "value": "传说级改造"},
        {"name": "适用武器", "value": "M1911"},
        {"name": "安装槽位", "value": "枪身主体"},
    ],
}

items["mod_plan_ue_m1911_optic_m1911_sb2_micro_reflex"] = {
    "id": "mod_plan_ue_m1911_optic_m1911_sb2_micro_reflex",
    "name": "改造设计图·M1911·SB2 无框蓝宝石微型反射镜",
    "type": "特殊改造件设计图",
    "category": "blueprint",
    "rarity": "mythic",
    "grade": "mythic",
    "modification_tier": "special",
    "mod_slot": "optic",
    "mod_option": "m1911_sb2_micro_reflex",
    "mod_option_name": "SB2 无框蓝宝石微型反射镜",
    "mod_slot_label": "瞄具",
    "mod_weapons": ["ue_m1911"],
    "mod_scope_label": "M1911",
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
    "icon_fallback": "改造设计图·M1911·SB2 无框蓝宝石微型反射镜",
    "world_mesh": "/Game/Items/MagicScroll/Woven/SM_WovenScroll.SM_WovenScroll",
    "world_material": "/Game/Items/MagicScroll/Woven/MI_DesignGold.MI_DesignGold",
    "desc": "金绳封装的【特殊改造】设计图（适用：M1911 · 瞄具）。在背包中右键使用，消耗一卷并记入《设计图册》，永久解锁工匠改造台的「SB2 无框蓝宝石微型反射镜」项目。内置光学无穷远冰蓝尖顶全息准星，适配原厂与裂栓协议 M1911（数值与特殊效果待后续设定）。已学会的设计图可在任意商店出售。",
    "stats": [
        {"name": "改造档位", "value": "特殊改造"},
        {"name": "适用武器", "value": "M1911"},
        {"name": "安装槽位", "value": "瞄具"},
    ],
}

ITEMS_PATH.write_text(json.dumps(items, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print("ITEMS_JSON_UPDATED_OK")
