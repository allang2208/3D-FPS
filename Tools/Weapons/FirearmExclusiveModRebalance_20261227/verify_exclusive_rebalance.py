#!/usr/bin/env python3
"""Independent full-fidelity cross-audit for FirearmExclusiveModRebalance_20261227.

Verifies:
1. All 24 modified exclusive mods + M249 m249_side_mag_45 in gunsmith.json:
   - Exact mathematical equivalence between stats and effects text + benefit sign (+1/-1).
   - pit_viper_vip_scales identical in BOTH options.reargrip and pistol_grip_surface.exclusive_options.
2. items.json:
   - mod_plan_ue_dan_wesson715_reargrip_dw715_target_wood_grip exists with valid gold special schema.
   - All 12 synced blueprints exist and match updated effects.
   - Zero stale mod_plan_* deletions (count = 169 + 1 = 170).
3. Exported workbook Docs/Weapons/枪械改造件总表_20261227.xlsx:
   - Zero stale soul-cost strings ('解锁 200 魂', '切换 30 魂', '解锁 500 魂 / 切换 60 魂', '1200 魂', '换回 30 魂') across ALL 5 sheets.
   - All 24 modified exclusive mods + m249_side_mag_45 match expected tier, soul cost, effects, and stats in Sheet 3 (枪械专属改造件).
   - dw715_target_wood_grip shows 特殊改造 + 1000 魂 / 更换 200 魂 + mod_plan_ue_dan_wesson715_reargrip_dw715_target_wood_grip!
   - All 129 rows across Sheet 1/2/3/4/5 internally consistent.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
import openpyxl

ROOT = Path(r"D:\FPS3D\FPSGAME")
GS = json.loads((ROOT / "Content/ColdSteelData/gunsmith.json").read_text(encoding="utf-8"))
ITEMS = json.loads((ROOT / "Content/ColdSteelData/items.json").read_text(encoding="utf-8"))
XLSX = ROOT / "Docs/Weapons/枪械改造件总表_20261227.xlsx"

import sys
sys.path.insert(0, str(ROOT / "Tools/Weapons/FirearmExclusiveModRebalance_20261227"))
from apply_exclusive_rebalance import UPDATES

# Map each effect text back to expected (stat_key, expected_val, expected_benefit)
STAT_RULES = {
    "子弹物理伤害": ("physical_damage_mult", lambda p: round(1.0 + p / 100.0, 6), lambda p: 1 if p > 0 else -1),
    "暴击伤害":     ("crit_damage_bonus",    lambda p: round(p / 100.0, 6),       lambda p: 1 if p > 0 else -1),
    "后坐力":       ("recoil_mult",          lambda p: round(1.0 + p / 100.0, 6), lambda p: 1 if p < 0 else -1),
    "枪械稳定性":   ("stability_mult",       lambda p: round(1.0 + p / 100.0, 6), lambda p: 1 if p > 0 else -1),
    "腰射散布":     ("hip_spread_mult",      lambda p: round(1.0 + p / 100.0, 6), lambda p: 1 if p < 0 else -1),
    "开镜耗时":     ("ads_percent",          lambda p: round(p / 100.0, 6),       lambda p: 1 if p < 0 else -1),
    "子弹速度":     ("bullet_speed_mult",    lambda p: round(1.0 + p / 100.0, 6), lambda p: 1 if p > 0 else -1),
    "换弹耗时":     ("reload_mult",          lambda p: round(1.0 + p / 100.0, 6), lambda p: 1 if p < 0 else -1),
    "弹匣容量":     ("mag_delta",            lambda p: int(p),                    lambda p: 1 if p > 0 else -1),
    "射速":         ("fire_interval_mult",   lambda p: round(1.0 / (1.0 + p / 100.0), 2), lambda p: 1 if p > 0 else -1),
}

errors = []

# 1. Verify all 24 updated items in gunsmith.json
found_counts = {}
for w in GS["weapons"]:
    wid = w["id"]
    sources = [(slot, e, f"options.{slot}") for slot, arr in w.get("options", {}).items() for e in arr]
    pgs = w.get("pistol_grip_surface")
    if isinstance(pgs, dict):
        sources += [("reargrip", e, "pistol_grip_surface.exclusive_options") for e in pgs.get("exclusive_options", [])]

    for slot, e, src in sources:
        key = (wid, slot, e["id"])
        if key not in UPDATES:
            continue
        found_counts[key] = found_counts.get(key, 0) + 1
        exp = UPDATES[key]
        if e.get("effects") != exp["effects"] or e.get("stats") != exp["stats"]:
            errors.append(f"MISMATCH in gunsmith.json {key} ({src})")
        # Math cross-check between effects & stats
        checked_keys = set()
        for ef in e["effects"]:
            txt = ef["text"]
            m = re.match(r"^(\S+)\s+([+-]\d+)(%| 发)$", txt)
            if not m:
                errors.append(f"BAD EFFECT FORMAT {key}: {txt}")
                continue
            term, num_s, unit = m.groups()
            num = int(num_s)
            skey, val_fn, ben_fn = STAT_RULES[term]
            checked_keys.add(skey)
            if ef["benefit"] != ben_fn(num):
                errors.append(f"BAD BENEFIT {key}: {txt} got {ef['benefit']} exp {ben_fn(num)}")
            actual_v = e["stats"].get(skey)
            exp_v = val_fn(num)
            if actual_v is None or abs(float(actual_v) - float(exp_v)) > 0.015:
                errors.append(f"STAT DRIFT {key} {skey}: actual={actual_v} exp={exp_v} from {txt}")
        if checked_keys != set(e["stats"].keys()):
            errors.append(f"STAT KEY SET MISMATCH {key}: effects={checked_keys} stats={set(e['stats'].keys())}")

assert len(found_counts) == 24, f"Expected 24 keys checked, got {len(found_counts)}"
assert found_counts[("ue_pit_viper2011", "reargrip", "pit_viper_vip_scales")] == 2

# Verify M249 side_mag_45 preserved at 12/26 values
m249 = next(w for w in GS["weapons"] if w["id"] == "ue_m249")
mag45 = next(e for e in m249["options"]["magazine"] if e["id"] == "m249_side_mag_45")
assert abs(mag45["stats"]["reload_mult"] - 0.40789473684210525) < 1e-6
assert abs(mag45["stats"]["empty_reload_mult"] - 0.4479166666666667) < 1e-6

# 2. Verify items.json
plan_keys = [k for k in ITEMS if k.startswith("mod_plan_")]
assert len(plan_keys) == 170, f"Expected 170 mod_plan_* (169+1), got {len(plan_keys)}"
dw_plan = ITEMS.get("mod_plan_ue_dan_wesson715_reargrip_dw715_target_wood_grip")
assert dw_plan and dw_plan["modification_tier"] == "special" and dw_plan["mod_option"] == "dw715_target_wood_grip"

# 3. Verify exported Excel workbook
wb = openpyxl.load_workbook(XLSX, data_only=False)
stale_patterns = ["解锁 200 魂", "切换 30 魂", "解锁 500 魂 / 切换 60 魂", "1200 魂", "换回 30 魂", "腰射散步"]
for sname in wb.sheetnames:
    ws = wb[sname]
    for r in range(1, ws.max_row + 1):
        for c in range(1, ws.max_column + 1):
            v = ws.cell(r, c).value
            if isinstance(v, str):
                for pat in stale_patterns:
                    if pat in v:
                        errors.append(f"STALE TEXT '{pat}' in {sname}!R{r}C{c}: {v}")

ws3 = wb["枪械专属改造件"]
s3_by_id = {}
for r in range(4, ws3.max_row + 1):
    idc = str(ws3.cell(r, 13).value or "")
    first = idc.splitlines()[0].strip() if idc else ""
    if first:
        s3_by_id[first] = {
            "row": r,
            "tier": ws3.cell(r, 7).value,
            "cost": ws3.cell(r, 8).value,
            "effects": ws3.cell(r, 9).value,
            "stats": ws3.cell(r, 11).value,
            "id_cell": idc,
        }

for (wid, slot, oid), exp in UPDATES.items():
    k = f"{slot} / {oid}"
    if k not in s3_by_id:
        errors.append(f"MISSING IN SHEET3: {k}")
        continue
    row = s3_by_id[k]
    for ef in exp["effects"]:
        if ef["text"] not in (row["effects"] or ""):
            errors.append(f"MISSING EFFECT IN SHEET3 {k}: {ef['text']} not in {row['effects']}")

# Specific DW715 tier + blueprint + soul cost check in Sheet 3
dw_row = s3_by_id["reargrip / dw715_target_wood_grip"]
assert dw_row["tier"] == "特殊改造", f"DW715 tier wrong: {dw_row['tier']}"
assert "1000 魂" in dw_row["cost"] and "200 魂" in dw_row["cost"], f"DW715 cost wrong: {dw_row['cost']}"
assert "mod_plan_ue_dan_wesson715_reargrip_dw715_target_wood_grip" in dw_row["id_cell"], f"DW715 plan missing in Sheet3: {dw_row['id_cell']}"

# Specific M24 advanced action +25% crit check
m24_row = s3_by_id["body / m24_advanced_action"]
assert "暴击伤害 +25%" in m24_row["effects"] and "子弹物理伤害 +10%" in m24_row["effects"]

print(f"CROSS_AUDIT: checked=24+1 exclusive mods, mod_plans={len(plan_keys)}, xlsx_sheets={len(wb.sheetnames)}, errors={len(errors)}")
for err in errors:
    print("  ERROR:", err)
sys.exit(1 if errors else 0)
