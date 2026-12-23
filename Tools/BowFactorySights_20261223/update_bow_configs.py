"""Backup and update Content/ColdSteelData/bows.json & bow-gunsmith.json for all 3 bows' 1x factory sights & icons."""
import json
import shutil
from pathlib import Path

ROOT = Path(r"D:\FPS3D\FPSGAME")
DATA = ROOT / r"Content\ColdSteelData"
BACKUP = ROOT / r"Work\BowFactorySights_20261223\Before"
BACKUP.mkdir(parents=True, exist_ok=True)

DARK_SIGHT = "/Game/Weapons/BowFactorySights_20261223/Dark/SM_DarkBow_HunterIronSight.SM_DarkBow_HunterIronSight"
WS_SIGHT = "/Game/Weapons/BowFactorySights_20261223/WoodSteel/SM_WoodSteel_HighlandIronSight.SM_WoodSteel_HighlandIronSight"

# 1) Backups (preserve original pre-change snapshots once)
for rel in (
    "bows.json",
    "bow-gunsmith.json",
    "Icons/bow_dark.png",
    "Icons/bow_woodsteel.png",
    "Icons/bow_frontier_compound.png",
):
    src = DATA / rel
    dst = BACKUP / rel.replace("/", "_")
    if src.exists() and not dst.exists():
        shutil.copy2(src, dst)

# 2) Update bows.json
bows_path = DATA / "bows.json"
bows = json.loads(bows_path.read_text(encoding="utf-8"))

bd = bows["bow_dark"]
bd["bow_part_sight_mesh"] = DARK_SIGHT
bd["bow_part_sight_material"] = ""
bd["bow_part_sight_rods"] = 0
bd["bow_part_sight_scale"] = 1.0
bd["bow_part_sight_location_cm"] = "0,0,0"
bd["bow_part_sight_rotation_deg"] = "0,0,0"
bd["bow_ads_sight_cm"] = "-3.5,-7.8,16.5"
bd["bow_ads_sight_distance_cm"] = 56.0
bd["bow_ads_fov_scale"] = 0.84
bd["bow_scope_magnification"] = 1
bd["bow_presentation_revision"] = 40

bw = bows["bow_woodsteel"]
bw["bow_part_sight_mesh"] = WS_SIGHT
bw["bow_part_sight_material"] = ""
bw["bow_part_sight_rods"] = 0
bw["bow_part_sight_scale"] = 1.0
bw["bow_part_sight_location_cm"] = "0,0,0"
bw["bow_part_sight_rotation_deg"] = "0,0,0"
bw["bow_ads_sight_cm"] = "-0.4,-7.5,17.6"
bw["bow_ads_sight_distance_cm"] = 56.0
bw["bow_ads_fov_scale"] = 0.84
bw["bow_scope_magnification"] = 1
bw["bow_presentation_revision"] = 40

bows_path.write_text(json.dumps(bows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

# 3) Update bow-gunsmith.json
gs_path = DATA / "bow-gunsmith.json"
gs = json.loads(gs_path.read_text(encoding="utf-8"))

for col in gs["columns"]:
    if col["key"] == "sight":
        col["default"] = "猎林木铜开放环瞄"
        col["description"] = "猎手长弓出厂标配 1× 开放式木铜环瞄，宽口径古铜护环嵌胡桃木外圈，双束蜡麻固定，内设暖琥珀主点与两枚苍翠测距微点。"
        col["factory_visual"] = {
            "bow_part_sight_mesh": DARK_SIGHT,
            "bow_part_sight_rods": 0,
            "bow_part_sight_scale": 1.0,
            "bow_part_sight_location_cm": "0,0,0",
            "bow_part_sight_rotation_deg": "0,0,0",
            "bow_ads_sight_cm": "-3.5,-7.8,16.5",
            "bow_ads_sight_distance_cm": 56,
            "bow_scope_magnification": 1,
            "bow_part_sight_material": "",
        }

for w in gs["weapons"]:
    wid = w["id"]
    if wid == "bow_dark":
        w.setdefault("part_overrides", {}).setdefault("sight", {})["false"] = {
            "name": "猎林木铜开放环瞄",
            "description": "猎手长弓出厂标配 1× 开放式木铜环瞄，宽口径古铜护环嵌胡桃木外圈，双束蜡麻固定，内设暖琥珀主点与两枚苍翠测距微点。",
            "appearance": "深木水滴座 · 双束蜡麻 · 古铜宽环三针",
            "visual": {
                "bow_part_sight_mesh": DARK_SIGHT,
                "bow_part_sight_material": "",
                "bow_part_sight_scale": 1.0,
                "bow_part_sight_rods": 0,
                "bow_part_sight_location_cm": "0,0,0",
                "bow_part_sight_rotation_deg": "0,0,0",
                "bow_ads_sight_cm": "-3.5,-7.8,16.5",
                "bow_ads_sight_distance_cm": 56,
                "bow_scope_magnification": 1,
            },
        }
    elif wid == "bow_woodsteel":
        w["part_overrides"]["sight"]["false"] = {
            "name": "高地锻钢测距环瞄",
            "description": "高地长弓出厂标配 1× 锻钢开放环瞄，贴合上弓根护钢片的曲面钢座配胡桃木嵌片与黄铜微调旋钮，宽口径拉丝银边护环内设翡翠绿主点、两枚远射琥珀点与底部水平泡。",
            "appearance": "锻钢鞍座 · 银边宽环 · 绿主点三针水平泡",
            "visual": {
                "bow_part_sight_mesh": WS_SIGHT,
                "bow_part_sight_material": "",
                "bow_part_sight_scale": 1.0,
                "bow_part_sight_rods": 0,
                "bow_part_sight_location_cm": "0,0,0",
                "bow_part_sight_rotation_deg": "0,0,0",
                "bow_ads_sight_cm": "-0.4,-7.5,17.6",
                "bow_ads_sight_distance_cm": 56,
                "bow_scope_magnification": 1,
            },
        }
        w.setdefault("factory_icon_sources", {})["sight"] = "bow_woodsteel_sight_false"
    elif wid == "bow_frontier_compound":
        w.setdefault("factory_icon_sources", {})["sight"] = "bow_frontier_compound_sight_false_r4"

gs_path.write_text(json.dumps(gs, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print("BOW_CONFIGS_UPDATED_OK")
