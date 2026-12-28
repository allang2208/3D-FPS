"""Step 6 — Wire all 13 bespoke V2 4K PBR MaterialInstances into gunsmith.json pistol_grip_surface.variants
and polish visual descriptions (ZERO stat or effect changes!)."""
import json
from pathlib import Path

GS_PATH = Path(r"D:\FPS3D\FPSGAME\Content\ColdSteelData\gunsmith.json")
data = json.loads(GS_PATH.read_text(encoding="utf-8"))

# Verify BEFORE stats/effects snapshot so we assert ZERO stat/effect drift!
before_stats = {}
for o in data.get("pistol_grip_surface_options", []):
    before_stats[o["id"]] = (o.get("stats"), o.get("effects"), o.get("special_effects"))

# Polish shared visual descriptions (pure appearance copy per ue5-modification-copy-standard!)
NEW_DESC = {
    "pistol_grip_granular": "专属客制化炭黑碳化硅细颗粒防滑面，倒角边框与颗粒走向严格平行于手枪握把倾角。",
    "pistol_grip_diamond":  "深炭硫化橡胶精雕菱形防滑纹，CNC 倒角边框与菱格行列严格平行于握把主轴。",
    "pistol_grip_quickdot": "暗石墨战术聚合物六方密排微点防滑面，双阶切边与点阵走向贴合握把倾角。",
}
for o in data.get("pistol_grip_surface_options", []):
    if o["id"] in NEW_DESC:
        o["description"] = NEW_DESC[o["id"]]
    assert (o.get("stats"), o.get("effects"), o.get("special_effects")) == before_stats[o["id"]]

# Bind bespoke per-pistol V2 4K PBR MaterialInstances!
VARIANTS_BY_WEAPON = {
    "ue_m1911": {
        "pistol_grip_granular": {
            "mesh": "/Game/Weapons/PistolGripSurface20260927/M1911/SM_M1911_GripSurface",
            "material": "/Game/Weapons/PistolGripSurface20260927/MaterialsV2/MI_M1911_Grip_Granular_V2",
        },
        "pistol_grip_diamond": {
            "mesh": "/Game/Weapons/PistolGripSurface20260927/M1911/SM_M1911_GripSurface",
            "material": "/Game/Weapons/PistolGripSurface20260927/MaterialsV2/MI_M1911_Grip_Diamond_V2",
        },
        "pistol_grip_quickdot": {
            "mesh": "/Game/Weapons/PistolGripSurface20260927/M1911/SM_M1911_GripSurface",
            "material": "/Game/Weapons/PistolGripSurface20260927/MaterialsV2/MI_M1911_Grip_QuickDot_V2",
        },
    },
    "ue_g18": {
        "pistol_grip_granular": {
            "mesh": "/Game/Weapons/G18/Integrated20260929/Attachments/SM_G18_GripSurface",
            "material": "/Game/Weapons/G18/GripSurfaceV2_20261226/Materials/MI_G18_Grip_Granular_V2",
        },
        "pistol_grip_diamond": {
            "mesh": "/Game/Weapons/G18/Integrated20260929/Attachments/SM_G18_GripSurface",
            "material": "/Game/Weapons/G18/GripSurfaceV2_20261226/Materials/MI_G18_Grip_Diamond_V2",
        },
        "pistol_grip_quickdot": {
            "mesh": "/Game/Weapons/G18/Integrated20260929/Attachments/SM_G18_GripSurface",
            "material": "/Game/Weapons/G18/GripSurfaceV2_20261226/Materials/MI_G18_Grip_QuickDot_V2",
        },
    },
    "ue_pit_viper2011": {
        "pit_viper_vip_scales": {
            "mesh": "/Game/Weapons/PitViper2011/VipGrip20261002/SM_PitViper2011_VipViperGrip",
            "material": "/Game/Weapons/PitViper2011/GripSurfaceV2_20261226/Materials/MI_PV2011_Grip_VipScales_V2",
        },
        "pistol_grip_granular": {
            "mesh": "/Game/Weapons/PitViper2011/Attachments20261002/SM_PitViper2011_GripSurface",
            "material": "/Game/Weapons/PitViper2011/GripSurfaceV2_20261226/Materials/MI_PV2011_Grip_Granular_V2",
        },
        "pistol_grip_diamond": {
            "mesh": "/Game/Weapons/PitViper2011/Attachments20261002/SM_PitViper2011_GripSurface",
            "material": "/Game/Weapons/PitViper2011/GripSurfaceV2_20261226/Materials/MI_PV2011_Grip_Diamond_V2",
        },
        "pistol_grip_quickdot": {
            "mesh": "/Game/Weapons/PitViper2011/Attachments20261002/SM_PitViper2011_GripSurface",
            "material": "/Game/Weapons/PitViper2011/GripSurfaceV2_20261226/Materials/MI_PV2011_Grip_QuickDot_V2",
        },
    },
    "ue_rsh12": {
        "pistol_grip_granular": {
            "mesh": "/Game/Weapons/RSH12/GripSurfaces20261004/SM_RSH12_GripSurface",
            "material": "/Game/Weapons/RSH12/GripSurfaceV2_20261226/Materials/MI_RSH12_Grip_Granular_V2",
        },
        "pistol_grip_diamond": {
            "mesh": "/Game/Weapons/RSH12/GripSurfaces20261004/SM_RSH12_GripSurface",
            "material": "/Game/Weapons/RSH12/GripSurfaceV2_20261226/Materials/MI_RSH12_Grip_Diamond_V2",
        },
        "pistol_grip_quickdot": {
            "mesh": "/Game/Weapons/RSH12/GripSurfaces20261004/SM_RSH12_GripSurface",
            "material": "/Game/Weapons/RSH12/GripSurfaceV2_20261226/Materials/MI_RSH12_Grip_QuickDot_V2",
        },
    },
}

updated = []
for w in data.get("weapons", []):
    wid = w.get("id")
    if wid not in VARIANTS_BY_WEAPON:
        continue
    pgs = w.get("pistol_grip_surface")
    assert pgs is not None, f"Missing pistol_grip_surface on {wid}"
    pgs["variants"] = VARIANTS_BY_WEAPON[wid]
    # Also update Pit Viper VIP Scales visual description (keeping stats/effects 100% untouched!)
    if wid == "ue_pit_viper2011":
        for eo in pgs.get("exclusive_options", []):
            if eo.get("id") == "pit_viper_vip_scales":
                eo["description"] = "2011 VIP 专属曜石黑立体蝮蛇叠鳞，配平行古铜金 PVD 镶边槽与沉头蝮蛇徽章。"
        for opt in w.get("options", {}).get("reargrip", []):
            if opt.get("id") in NEW_DESC:
                opt["description"] = NEW_DESC[opt["id"]]
            elif opt.get("id") == "pit_viper_vip_scales":
                opt["description"] = "2011 VIP 专属曜石黑立体蝮蛇叠鳞，配平行古铜金 PVD 镶边槽与沉头蝮蛇徽章。"
    elif wid == "ue_rsh12":
        for opt in w.get("options", {}).get("reargrip", []):
            if opt.get("id") in NEW_DESC:
                opt["description"] = NEW_DESC[opt["id"]]
    updated.append(wid)

assert set(updated) == set(VARIANTS_BY_WEAPON.keys()), f"Missing weapons: {updated}"
GS_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print("GUNSMITH_JSON_UPDATED_OK:", updated)
