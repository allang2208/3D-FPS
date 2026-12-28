r"""Step 5 — Update gunsmith.json, items.json & DefaultGame.ini for DesertEagleGunsmith_20261227.

Safely deep-copies the exact 2026-12-25 balanced universal semi-auto pistol options from `ue_m1911`
(optic, muzzle, tactical, legendary_full_auto_trigger) while preserving `ue_desert_eagle`'s
existing `base` stats and `de50_match_trigger` 100% untouched, adding:
  - 6-slot allowed list: ["optic", "muzzle", "trigger", "tactical", "magazine", "reargrip"]
  - Remove `"inherit_common_options": false` (matching ue_m1911 / ue_pit_viper2011 / ue_g18 so blessed_laser inherits)
  - `magazine`: factory 7-round `.50 AE` + `ext_mag` (+3 发 -> 10 发, reload_mult 1.1, ads_percent 0.05)
  - `pistol_grip_surface`: `SM_DesertEagle_GripSurface` + `MI_DE50_Grip_{Granular,Diamond,QuickDot}_V2`
  - `items.json`: add `"ue_desert_eagle"` (sorted) to `mod_plan_shared_{trigger_legendary_full_auto_trigger,muzzle_multi_caliber_suppressor,muzzle_vex_30m_heavy}`
  - `DefaultGame.ini`: ensure `+DirectoriesToAlwaysCook=(Path="/Game/Weapons/DesertEagle/Gunsmith20261227")`
"""
import copy
import json
from pathlib import Path

ROOT = Path(r"D:\FPS3D\FPSGAME")
GS_PATH    = ROOT / r"Content\ColdSteelData\gunsmith.json"
ITEMS_PATH = ROOT / r"Content\ColdSteelData\items.json"
INI_PATH   = ROOT / r"Config\DefaultGame.ini"

# 1. Update gunsmith.json
gs = json.loads(GS_PATH.read_text(encoding="utf-8"))
m1911 = next(w for w in gs["weapons"] if w["id"] == "ue_m1911")
de50  = next(w for w in gs["weapons"] if w["id"] == "ue_desert_eagle")

de50["allowed"] = ["optic", "muzzle", "trigger", "tactical", "magazine", "reargrip"]
de50.pop("inherit_common_options", None)

# Deep-copy universal options from ue_m1911 so every stat/effect/special_effect matches 2026-12-25 table verbatim
opts = de50["options"]

# Optic (fixed top Weaver barrel rail!)
optic_opts = copy.deepcopy(m1911["options"]["optic"])
for o in optic_opts:
    if o["id"] == "false":
        o["description"] = "使用 .50 Desert Eagle 原厂机械瞄具。"
    elif o["id"] == "holographic":
        o["description"] = "通用 1× 环形全息瞄准镜，直接夹持于沙漠之鹰固定枪管顶导轨。"
    elif o["id"] == "panoramic_red_dot":
        o["description"] = "通用 1× 宽视窗薄框红点，直接夹持于沙漠之鹰固定枪管顶导轨。"
opts["optic"] = optic_opts

# Muzzle (all 6 universal pistol muzzles: true, tactical_suppressor, brake, titanium_brake, multi_caliber_suppressor, vex_30m_heavy)
muzzle_opts = copy.deepcopy(m1911["options"]["muzzle"])
for o in muzzle_opts:
    if o["id"] == "false":
        o["description"] = "使用 .50 Desert Eagle 原厂重型八角枪口。"
opts["muzzle"] = muzzle_opts

# Tactical (false, laser, flashlight; blessed_laser auto-inherited via common_options!)
opts["tactical"] = copy.deepcopy(m1911["options"]["tactical"])

# Trigger (preserve false + de50_match_trigger 100% untouched, append shared legendary_full_auto_trigger!)
trig_opts = [o for o in opts.get("trigger", []) if o["id"] != "legendary_full_auto_trigger"]
auto_trig = copy.deepcopy(next(o for o in m1911["options"]["trigger"] if o["id"] == "legendary_full_auto_trigger"))
trig_opts.append(auto_trig)
opts["trigger"] = trig_opts

# Magazine (factory 7-rd .50 AE + +3 extended .50 AE mag -> 10 rounds!)
opts["magazine"] = [
    {
        "id": "false",
        "name": "原厂弹匣",
        "description": "原厂 7 发 .50 AE 钢制单排弹匣，保持紧凑握柄轮廓。",
        "effects": [],
        "stats": {},
        "special_effects": [],
    },
    {
        "id": "ext_mag",
        "name": "扩容弹匣",
        "description": "沿原厂弹匣倾角向下延长并配 CNC 扩容底座，可多装 3 发 .50 AE 弹药。",
        "effects": [
            {"text": "开镜耗时 +5%", "benefit": -1},
            {"text": "换弹耗时 +10%", "benefit": -1},
            {"text": "弹匣容量 +3 发", "benefit": 1},
        ],
        "stats": {
            "mag_delta": 3,
            "reload_mult": 1.1,
            "ads_percent": 0.05,
        },
        "special_effects": [],
    },
]

# Bespoke 4K PBR Grip Surface binding (auto-merges pistol_grip_surface_options into options.reargrip at runtime!)
de50["pistol_grip_surface"] = {
    "mesh": "/Game/Weapons/DesertEagle/Gunsmith20261227/Meshes/SM_DesertEagle_GripSurface",
    "bone": "WPN_root",
    "variants": {
        "pistol_grip_granular": {
            "mesh": "/Game/Weapons/DesertEagle/Gunsmith20261227/Meshes/SM_DesertEagle_GripSurface",
            "material": "/Game/Weapons/DesertEagle/Gunsmith20261227/Materials/MI_DE50_Grip_Granular_V2",
        },
        "pistol_grip_diamond": {
            "mesh": "/Game/Weapons/DesertEagle/Gunsmith20261227/Meshes/SM_DesertEagle_GripSurface",
            "material": "/Game/Weapons/DesertEagle/Gunsmith20261227/Materials/MI_DE50_Grip_Diamond_V2",
        },
        "pistol_grip_quickdot": {
            "mesh": "/Game/Weapons/DesertEagle/Gunsmith20261227/Meshes/SM_DesertEagle_GripSurface",
            "material": "/Game/Weapons/DesertEagle/Gunsmith20261227/Materials/MI_DE50_Grip_QuickDot_V2",
        },
    },
}

# Update traits cleanly (concise, matching ue_pit_viper2011)
de50["traits"] = [
    {"icon": "mechanic", "text": "半自动，使用 .50 AE 弹药，每匣 7 发。"},
    {"icon": "special",  "text": "末发后套筒保持后锁，换上新弹匣后由拇指解脱；支持单持、双持与法杖副手。"},
    {"icon": "neutral",  "text": "瞄具、枪口、弹匣、握把防滑纹、扳机与战术挂件全部可改造。"},
]

GS_PATH.write_text(json.dumps(gs, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print("GUNSMITH_UPDATED_OK:", [k for k in de50["options"].keys()], "allowed=", de50["allowed"])

# 2. Update items.json (add ue_desert_eagle to the 3 shared legendary/blueprint mod plans)
items = json.loads(ITEMS_PATH.read_text(encoding="utf-8"))
arr = items if isinstance(items, list) else (items["items"] if "items" in items and isinstance(items["items"], list) else list(items.values()))
target_plans = {
    "mod_plan_shared_trigger_legendary_full_auto_trigger",
    "mod_plan_shared_muzzle_multi_caliber_suppressor",
    "mod_plan_shared_muzzle_vex_30m_heavy",
}
touched_plans = []
for it in arr:
    if isinstance(it, dict) and it.get("id") in target_plans:
        mw = it.get("mod_weapons", [])
        if "ue_desert_eagle" not in mw:
            mw.append("ue_desert_eagle")
            mw.sort()
            it["mod_weapons"] = mw
        touched_plans.append((it["id"], len(mw)))
assert len(touched_plans) == 3, f"Expected 3 plans, got {touched_plans}"
ITEMS_PATH.write_text(json.dumps(items, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print("ITEMS_UPDATED_OK:", touched_plans)

# 3. Update DefaultGame.ini (+DirectoriesToAlwaysCook)
cook_line = '+DirectoriesToAlwaysCook=(Path="/Game/Weapons/DesertEagle/Gunsmith20261227")'
ini_text = INI_PATH.read_text(encoding="utf-8")
if cook_line not in ini_text:
    anchor = '+DirectoriesToAlwaysCook=(Path="/Game/Weapons/Holographic_20261223")'
    assert anchor in ini_text, "Missing AlwaysCook anchor in DefaultGame.ini"
    ini_text = ini_text.replace(anchor, anchor + "\n" + cook_line, 1)
    INI_PATH.write_text(ini_text, encoding="utf-8")
    print("DEFAULTGAME_INI_UPDATED_OK: added", cook_line)
else:
    print("DEFAULTGAME_INI_ALREADY_OK:", cook_line)
