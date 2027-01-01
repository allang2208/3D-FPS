#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Structural and data-integrity checks for FPSGAME_游戏设计数据库_20261230.xlsx."""
from __future__ import annotations

import collections
import json
from pathlib import Path
import re
import sys

import openpyxl

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_game_database_xlsx as builder  # noqa: E402

XLSX = sys.argv[1] if len(sys.argv) > 1 else str(builder.OUTPUT_PATH)
SCOPES = ("专属改造", "通用改造")
ENCHANT_RARITY_BG = {t.label: builder.BADGE_COLORS[t.color][0] for t in builder.TIERS}


def fill_hex(cell):
    rgb = cell.fill.fgColor.rgb
    return str(rgb)[-6:].upper() if rgb else None

errors: list[str] = []
checks = 0


def check(cond, msg):
    global checks
    checks += 1
    if not cond:
        errors.append(msg)


wb = openpyxl.load_workbook(XLSX, data_only=False)
print(f"workbook: {Path(XLSX).name} | {Path(XLSX).stat().st_size:,} bytes | sheets={len(wb.sheetnames)}")

expected_sheets = [
    "00 首页与说明", "00A 修改指南（数据源与重生成）", "01 怪物总表", "01A 怪物技能明细", "01B 全游戏怪物总览",
    "02 改造件总表", "02A 分武器可装清单", "02B 改造件统计", "02C 改造件平表（可筛选）",
    "03 附魔总表", "03A 附魔条款明细", "03B 附魔参数明细", "03C 附魔与强化规则参数",
    "03D 附魔条款平表（可筛选）", "03E 附魔参数平表（可筛选）",
    "04 随机事件总表", "04A 事件档位与奖励模型", "04B 随机事件统计",
    "05 Buff与Debuff总表", "05A Buff与Debuff统计",
    "06 材料、食物、素材数据库",
    "07 武器基础面板与射程数据库",
]
check(wb.sheetnames == expected_sheets, f"sheet order/names mismatch: {wb.sheetnames}")

print("\n== sheet summary ==")
all_tables = []
for ws in wb.worksheets:
    tnames = list(ws.tables.keys())
    all_tables.extend(tnames)
    charts = len(getattr(ws, "_charts", []))
    merges = len(ws.merged_cells.ranges)
    links = sum(1 for row in ws.iter_rows() for c in row if c.hyperlink)
    print(f"{ws.title:24s} {ws.max_row:4d}x{ws.max_column:2d} tables={tnames} merges={merges:3d} charts={charts} links={links}")

# ---------------------------------------------------------------- global merged-range validity
for ws in wb.worksheets:
    ranges = list(ws.merged_cells.ranges)
    for i, r1 in enumerate(ranges):
        for r2 in ranges[i + 1:]:
            if not (r1.max_row < r2.min_row or r2.max_row < r1.min_row or r1.max_col < r2.min_col or r2.max_col < r1.min_col):
                errors.append(f"overlapping merged ranges on {ws.title}: {r1} / {r2}")
    # tables must not intersect merged ranges
    for tname in ws.tables:
        tbl = ws.tables[tname]
        bounds = openpyxl.worksheet.cell_range.CellRange(tbl.ref)
        for r in ranges:
            if not (bounds.max_row < r.min_row or r.max_row < bounds.min_row or bounds.max_col < r.min_col or r.max_col < bounds.min_col):
                errors.append(f"table {tname} intersects merged range {r} on {ws.title}")
checks += 1

expected_tables = {
    "TblMonsters", "TblMonsterOverview", "TblModInstalls", "TblModsFlat",
    "TblEnchant", "TblEnchantClausesFlat", "TblEnchantParamsFlat", "TblEnchantSystem",
    "TblEvents", "TblEventRules", "TblStatus", "TblSupplies", "TblWeapons",
}
check(len(all_tables) == len(set(all_tables)), f"duplicate table names: {all_tables}")
check(set(all_tables) == expected_tables, f"table name set mismatch: {sorted(all_tables)}")
check(all(n not in all_tables for n in ("TblMonsterSkills", "TblMods", "TblEnchantClauses", "TblEnchantParams")),
      "merged display sheets must not carry Excel tables")

# ---------------------------------------------------------------- 01A monster skills
ws = wb["01A 怪物技能明细"]
print("\n== 01A 怪物技能明细 ==")
h_expected = [
    "怪物序号", "区域范围", "怪物名称", "C++类名", "阶级", "技能序号", "招式 / 技能名称",
    "技能类型", "伤害属性", "对应基础攻击", "招式系数", "单次原始伤害", "满吃段/跳数",
    "满吃总原始伤害", "触发距离 / 射程（cm）", "作用半径（cm）", "冷却 / 节奏",
    "附带控制 / 异常状态", "特殊机制与反制说明", "对玩家实伤估算", "占玩家HP比例", "数据来源",
]
headers = [ws.cell(3, c).value for c in range(1, ws.max_column + 1)]
check(headers == h_expected, f"01A header mismatch: {headers}")
check("按怪物分组合并" in str(ws.cell(1, 1).value), "01A title missing merged-view label")
check(len(ws.tables) == 0, f"01A should have no Excel table: {list(ws.tables.keys())}")
check(ws.auto_filter.ref is None, f"01A should have no AutoFilter: {ws.auto_filter.ref}")
check(ws.freeze_panes == "G4", f"01A freeze panes expected G4, got {ws.freeze_panes}")

skill_blocks = []
cur = None
for r in range(4, ws.max_row + 1):
    v6 = ws.cell(r, 6).value
    if isinstance(v6, (int, float)):
        if int(v6) == 1:
            if cur:
                skill_blocks.append(cur)
            cur = {
                "start": r, "end": r, "skills": [int(v6)],
                "monster_seq": ws.cell(r, 1).value, "region": ws.cell(r, 2).value,
                "name": ws.cell(r, 3).value, "cls": ws.cell(r, 4).value, "rank": ws.cell(r, 5).value,
            }
        else:
            check(cur is not None, f"01A orphan skill row {r}")
            if cur:
                cur["end"] = r
                cur["skills"].append(int(v6))
    else:
        if cur:
            skill_blocks.append(cur)
            cur = None
if cur:
    skill_blocks.append(cur)

data_rows = [r for r in range(4, ws.max_row + 1) if isinstance(ws.cell(r, 6).value, (int, float))]
check(len(data_rows) == 167, f"01A data rows expected 167, got {len(data_rows)}")
check(len(skill_blocks) == 41, f"01A monster blocks expected 41, got {len(skill_blocks)}")
check(len({b["monster_seq"] for b in skill_blocks}) == len(skill_blocks), "01A monster sequence repeated across blocks")
region_block_counts = collections.Counter(b["region"] for b in skill_blocks)
region_row_counts = collections.Counter(b["region"] for b in skill_blocks for _ in b["skills"])
print(f"monster blocks={len(skill_blocks)} skill rows={len(data_rows)} regions(blocks)={dict(region_block_counts)} regions(rows)={dict(region_row_counts)}")
check(region_row_counts == {"矿洞": 70, "树篱迷宫": 97}, f"01A region skill counts mismatch: {region_row_counts}")
check(region_block_counts == {"矿洞": 21, "树篱迷宫": 20}, f"01A region block counts mismatch: {region_block_counts}")

merged_exact = {(r.min_row, r.max_row, r.min_col, r.max_col) for r in ws.merged_cells.ranges}
multi = 0
for b in skill_blocks:
    n = len(b["skills"])
    check(b["skills"] == list(range(1, n + 1)), f"01A block at row {b['start']} skill seq not 1..n: {b['skills']}")
    for c in (1, 2, 3, 4, 5):
        check(ws.cell(b["start"], c).value not in (None, "—", ""), f"01A block {b['start']} col {c} empty")
    if n > 1:
        multi += 1
        for c in range(1, 6):
            check((b["start"], b["end"], c, c) in merged_exact, f"01A missing vertical merge rows {b['start']}-{b['end']} col {c}")
    else:
        for c in range(1, 6):
            check((b["start"], b["end"], c, c) not in merged_exact, f"01A unexpected merge single-row block {b['start']} col {c}")
expected_merges = 2 + 2 + multi * 5  # banners + 2 region headers + 5 identity cols per multi-row block
check(len(ws.merged_cells.ranges) == expected_merges, f"01A merged range count expected {expected_merges}, got {len(ws.merged_cells.ranges)}")
print(f"multi-row blocks={multi} merged ranges={len(ws.merged_cells.ranges)} (expected {expected_merges})")

# compare skill contents and monster metadata to authoritative source
def norm_val(v):
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return round(float(v), 10)
    return builder.clean_cell(v)


md = builder.load_monster_data()
sheet_skill_counter = collections.Counter()
for r in data_rows:
    vals = [norm_val(ws.cell(r, c).value) for c in range(7, 22)]
    sheet_skill_counter[tuple(vals)] += 1
src_skill_counter = collections.Counter(tuple(norm_val(x) for x in s[4:19]) for s in md["skills"])
check(sheet_skill_counter == src_skill_counter, "01A skill detail rows differ from source data")
master_monsters = md["monsters"]
monster_seq_seen = set()
for b in skill_blocks:
    seq = int(b["monster_seq"])
    monster_seq_seen.add(seq)
    m = master_monsters[seq - 1]
    check(b["name"] == m["name"], f"01A block seq {seq} name {b['name']} != {m['name']}")
    check(b["cls"] == m["class"], f"01A block seq {seq} class {b['cls']} != {m['class']}")
    check(b["rank"] == m["rank"], f"01A block seq {seq} rank {b['rank']} != {m['rank']}")
    exp_region = "矿洞" if m["scope"].startswith("矿洞") else "树篱迷宫"
    check(b["region"] == exp_region, f"01A block seq {seq} region {b['region']} != {exp_region}")
missing_seq = [i for i in range(1, 43) if i not in monster_seq_seen]
check(len(missing_seq) == 1, f"01A expected exactly 1 monster without skills, got {missing_seq}")
if missing_seq:
    print("monster with no source skills:", missing_seq, master_monsters[missing_seq[0] - 1]["name"])
check(sum(len(b["skills"]) for b in skill_blocks) == 167, "01A block skill sum != 167")
check(ws.max_row == 2 + 1 + 2 + 167, f"01A row count unexpected: {ws.max_row}")  # banners + header + 2 region rows + 167 data = 172

# ---------------------------------------------------------------- 02 grouped modification view
ws = wb["02 改造件总表"]
print("\n== 02 改造件总表 ==")
m_headers = [
    "序号", "改造归属", "大品类", "子类 / 武器类型", "改造槽位", "改造件ID", "改造件名称",
    "适用武器数", "适用武器", "品阶", "解锁与魂费", "常驻属性修正（effects）",
    "特殊效果 / 机制特效（special_effects）", "底层数值参数（stats）", "外观与装配说明",
    "内部ID / 设计图ID", "数据来源",
]
check(ws.max_column == 17, f"02 max_column expected 17, got {ws.max_column}")
header_rows = [r for r in range(1, ws.max_row + 1) if ws.cell(r, 1).value == "序号"]
check(len(header_rows) == 2, f"02 expected 2 repeated header rows, got {header_rows}")
for hr in header_rows:
    check([ws.cell(hr, c).value for c in range(1, 18)] == m_headers, f"02 header mismatch at row {hr}")
section_rows = [r for r in range(1, ws.max_row + 1) if isinstance(ws.cell(r, 1).value, str) and (ws.cell(r, 1).value.startswith("一、") or ws.cell(r, 1).value.startswith("二、"))]
check(len(section_rows) == 2, f"02 expected 2 section header rows, got {section_rows}")
check(ws.cell(section_rows[0], 1).value.startswith("一、专属改造"), f"02 section 1 title: {ws.cell(section_rows[0], 1).value}")
check(ws.cell(section_rows[1], 1).value.startswith("二、通用改造"), f"02 section 2 title: {ws.cell(section_rows[1], 1).value}")
check(len(ws.tables) == 0, f"02 should have no Excel table: {list(ws.tables.keys())}")
check(ws.auto_filter.ref is None, f"02 should have no AutoFilter: {ws.auto_filter.ref}")
check(ws.freeze_panes == "E5", f"02 freeze panes expected E5, got {ws.freeze_panes}")
mod_all_merged = {(r.min_row, r.max_row, r.min_col, r.max_col) for r in ws.merged_cells.ranges}
for sr in section_rows:
    check((sr, sr, 1, 17) in mod_all_merged, f"02 section header row {sr} not merged A:Q")

mod_blocks = []
cur = None
for r in range(1, ws.max_row + 1):
    v1 = ws.cell(r, 1).value
    v2 = ws.cell(r, 2).value
    if isinstance(v1, (int, float)):
        if v2 in SCOPES:
            if cur:
                mod_blocks.append(cur)
            cur = {
                "start": r, "end": r, "rows": [r],
                "seq": int(v1), "scope": v2, "family": ws.cell(r, 3).value,
                "sub": ws.cell(r, 4).value, "weapon_count": ws.cell(r, 8).value,
                "weapon_display": ws.cell(r, 9).value,
            }
        else:
            check(cur is not None, f"02 orphan data row {r} with col2={v2!r}")
            if cur:
                cur["end"] = r
                cur["rows"].append(r)
                check(ws.cell(r, 2).value is None and ws.cell(r, 8).value is None and ws.cell(r, 9).value is None,
                      f"02 interior merged identity cells not empty at row {r}")
    else:
        if cur:
            mod_blocks.append(cur)
            cur = None
if cur:
    mod_blocks.append(cur)

mod_data_rows = [r for r in range(1, ws.max_row + 1) if isinstance(ws.cell(r, 1).value, (int, float))]
check(len(mod_data_rows) == 359, f"02 data rows expected 359, got {len(mod_data_rows)}")
check([int(ws.cell(r, 1).value) for r in mod_data_rows] == list(range(1, 360)), "02 sequence not 1..359")
exclusive_blocks = [b for b in mod_blocks if b["scope"] == "专属改造"]
general_blocks = [b for b in mod_blocks if b["scope"] == "通用改造"]
exclusive_rows = sum(len(b["rows"]) for b in exclusive_blocks)
general_rows = sum(len(b["rows"]) for b in general_blocks)
print(f"blocks total={len(mod_blocks)} (exclusive={len(exclusive_blocks)}, general={len(general_blocks)}) rows exclusive={exclusive_rows} general={general_rows}")
check(len(exclusive_blocks) == 42, f"exclusive blocks expected 42, got {len(exclusive_blocks)}")
check(len(general_blocks) == 35, f"general blocks expected 35, got {len(general_blocks)}")
check(exclusive_rows == 220, f"exclusive rows expected 220, got {exclusive_rows}")
check(general_rows == 139, f"general rows expected 139, got {general_rows}")
check(len(exclusive_blocks) + len(general_blocks) == len(mod_blocks), "block scope classification mismatch")

mod_merged = {(r.min_row, r.max_row, r.min_col, r.max_col) for r in ws.merged_cells.ranges}
multi_mod = 0
for b in mod_blocks:
    n = len(b["rows"])
    check(b["rows"] == list(range(b["start"], b["end"] + 1)), f"02 block rows non-contiguous at {b['start']}")
    wc = int(b["weapon_count"])
    if b["scope"] == "专属改造":
        check(wc == 1, f"02 exclusive block {b['start']} weapon_count={wc} != 1")
    else:
        check(wc >= 2, f"02 general block {b['start']} weapon_count={wc} < 2")
    for col in (2, 3, 4, 8, 9):
        check(ws.cell(b["start"], col).value not in (None, "—", ""), f"02 block {b['start']} identity col {col} empty")
    if n > 1:
        multi_mod += 1
        for col in (2, 3, 4, 8, 9):
            check((b["start"], b["end"], col, col) in mod_merged, f"02 missing vertical merge rows {b['start']}-{b['end']} col {col}")
    else:
        for col in (2, 3, 4, 8, 9):
            check((b["start"], b["end"], col, col) not in mod_merged, f"02 unexpected merge single-row block {b['start']} col {col}")
expected_mod_merges = 2 + 2 + multi_mod * 5  # banners + 2 section headers + 5 identity cols per multi-row block
check(len(ws.merged_cells.ranges) == expected_mod_merges, f"02 merged range count expected {expected_mod_merges}, got {len(ws.merged_cells.ranges)}")
print(f"multi-row blocks={multi_mod} merged ranges={len(ws.merged_cells.ranges)} (expected {expected_mod_merges})")

# ---------------------------------------------------------------- 02C flat table
ws_flat = wb["02C 改造件平表（可筛选）"]
print("\n== 02C 改造件平表（可筛选） ==")
f_headers = [
    "序号", "改造归属", "大品类", "子类 / 武器类型", "适用武器数", "适用武器", "改造槽位",
    "改造件ID", "改造件名称", "品阶", "解锁与魂费", "常驻属性修正（effects）",
    "特殊效果 / 机制特效（special_effects）", "底层数值参数（stats）", "外观与装配说明",
    "内部ID / 设计图ID", "数据来源",
]
check([ws_flat.cell(3, c).value for c in range(1, 18)] == f_headers, "02C header mismatch")
check(ws_flat.max_row == 3 + 359 and ws_flat.max_column == 17, f"02C dimensions {ws_flat.max_row}x{ws_flat.max_column}")
check(list(ws_flat.tables.keys()) == ["TblModsFlat"], f"02C tables {list(ws_flat.tables.keys())}")
check(ws_flat.tables["TblModsFlat"].ref == f"A3:Q{3 + 359}", f"02C table ref {ws_flat.tables['TblModsFlat'].ref}")
check(ws_flat.auto_filter.ref == f"A3:Q{3 + 359}", f"02C autofilter {ws_flat.auto_filter.ref}")
check(all(r.max_row <= 2 for r in ws_flat.merged_cells.ranges), "02C must have no merged cells inside data table (only banner merges allowed)")
flat_rows = [list(ws_flat.cell(r, c).value for c in range(1, 18)) for r in range(4, 4 + 359)]
check([r[0] for r in flat_rows] == list(range(1, 360)), "02C sequence not 1..359")
check(collections.Counter(r[1] for r in flat_rows) == {"专属改造": 220, "通用改造": 139}, f"02C scope counts {collections.Counter(r[1] for r in flat_rows)}")
for r in flat_rows:
    wc = int(r[4])
    if r[1] == "专属改造":
        check(wc == 1, f"02C exclusive seq {r[0]} wc={wc}")
    else:
        check(wc >= 2, f"02C general seq {r[0]} wc={wc}")
    check(bool(r[5]) and r[5] != "—", f"02C seq {r[0]} weapon list empty")

# row-by-row alignment 02 (per-row fields) vs 02C
mismatch_02_flat = 0
for r, fr in zip(mod_data_rows, flat_rows):
    vals_02 = (
        int(ws.cell(r, 1).value), ws.cell(r, 5).value, ws.cell(r, 6).value, ws.cell(r, 7).value,
        ws.cell(r, 10).value, ws.cell(r, 11).value, ws.cell(r, 12).value, ws.cell(r, 13).value,
        ws.cell(r, 14).value, ws.cell(r, 15).value, ws.cell(r, 16).value, ws.cell(r, 17).value,
    )
    vals_flat = (
        int(fr[0]), fr[6], fr[7], fr[8], fr[9], fr[10], fr[11], fr[12], fr[13], fr[14], fr[15], fr[16],
    )
    if vals_02 != vals_flat:
        mismatch_02_flat += 1
check(mismatch_02_flat == 0, f"02 vs 02C row detail mismatches: {mismatch_02_flat}")

# verify 02 block identity matches 02C rows for each block
flat_by_seq = {int(r[0]): r for r in flat_rows}
recon_groups = collections.defaultdict(list)
for b in mod_blocks:
    brow = [flat_by_seq[int(ws.cell(r, 1).value)] for r in b["rows"]]
    check(all(r[1] == b["scope"] for r in brow), f"02 block {b['start']} scope differs from 02C")
    check(all(r[2] == b["family"] for r in brow), f"02 block {b['start']} family differs from 02C")
    check(all(r[3] == b["sub"] for r in brow), f"02 block {b['start']} sub differs from 02C")
    check(all(int(r[4]) == int(b["weapon_count"]) for r in brow), f"02 block {b['start']} count differs from 02C")
    if b["scope"] == "专属改造":
        cores = {builder._mod_weapon_core(r[5]) for r in brow}
        check(len(cores) == 1, f"02 exclusive block {b['start']} has multiple weapon cores: {cores}")
        core = next(iter(cores))
        check(str(b["weapon_display"]).endswith(core), f"02 exclusive block {b['start']} display {b['weapon_display']} lacks {core}")
        recon_groups[("专属改造", b["family"], core)].extend(int(r[0]) for r in brow)
    else:
        wlists = {r[5] for r in brow}
        disp = str(b["weapon_display"])
        check(wlists == set(disp.split("\n")), f"02 general block {b['start']} display/wlists mismatch")
        key = ("通用改造", b["family"], int(b["weapon_count"]), tuple(sorted(wlists)))
        recon_groups[key].extend(int(r[0]) for r in brow)
check(len(recon_groups) == 77, f"reconstructed mod groups expected 77, got {len(recon_groups)}")
check(all(v == list(range(v[0], v[-1] + 1)) for v in recon_groups.values()), "reconstructed mod groups are not contiguous blocks")

# compare 02C contents with builder source data
mod_src = builder.load_modification_data()
src_counter = collections.Counter(
    (
        builder.clean_cell(r["family"]), builder.clean_cell(r["sub"]), builder.clean_cell(r["slot_label"]),
        builder.clean_cell(r["opt_id"]), builder.clean_cell(r["name"]), builder.clean_cell(r["tier"]),
        builder.clean_cell(r["unlock"]), builder.clean_cell(r["effects"]), builder.clean_cell(r["specials"]),
        builder.clean_cell(r["stats"]), builder.clean_cell(r["desc"]), builder.clean_cell(r["raw_id"]),
    )
    for r in mod_src["master"]
)
flat_counter = collections.Counter(tuple(r[2:4] + r[6:10] + r[10:16]) for r in flat_rows)
check(flat_counter == src_counter, "02C content differs from modification source master")

# ---------------------------------------------------------------- 02A install table
ws_inst = wb["02A 分武器可装清单"]
print("\n== 02A 分武器可装清单 ==")
i_headers = [
    "序号", "改造归属", "大品类", "子类 / 武器类型", "武器ID", "武器名称", "改造槽位", "选项ID", "改造件名称",
    "是否原厂默认", "品阶", "解锁与魂费", "常驻属性修正（effects）", "特殊效果 / 机制特效（special_effects）",
    "底层数值参数（stats）", "内部ID / 图纸ID", "数据来源",
]
check([ws_inst.cell(3, c).value for c in range(1, 18)] == i_headers, "02A header mismatch")
check(ws_inst.max_row == 3 + 1109 and ws_inst.max_column == 17, f"02A dimensions {ws_inst.max_row}x{ws_inst.max_column}")
check(list(ws_inst.tables.keys()) == ["TblModInstalls"], f"02A tables {list(ws_inst.tables.keys())}")
check(ws_inst.tables["TblModInstalls"].ref == f"A3:Q{3 + 1109}", f"02A table ref {ws_inst.tables['TblModInstalls'].ref}")
check(ws_inst.auto_filter.ref == f"A3:Q{3 + 1109}", f"02A autofilter {ws_inst.auto_filter.ref}")
inst_rows = [list(ws_inst.cell(r, c).value for c in range(1, 18)) for r in range(4, 4 + 1109)]
check([r[0] for r in inst_rows] == list(range(1, 1110)), "02A sequence not 1..1109")
inst_scope = collections.Counter(r[1] for r in inst_rows)
check(inst_scope == {"专属改造": 220, "通用改造": 889}, f"02A scope counts {inst_scope}")
check(all(r[1] in SCOPES for r in inst_rows), "02A invalid scope value")
inst_family = collections.Counter(r[2] for r in inst_rows)
print(f"install rows={len(inst_rows)} scope={dict(inst_scope)} family={dict(inst_family)}")
# cross-check scope classification against 02C master by actual weapon membership
master_scope_sets = collections.defaultdict(set)
for r in flat_rows:
    for wn in builder.parse_weapon_members(r[5], r[2]):
        master_scope_sets[(r[2], r[6], r[7], wn)].add(r[1])
check(all(len(v) == 1 for v in master_scope_sets.values()), "02C has conflicting scopes for same weapon+slot+option")
mism_scope = 0
unmatched_scope = 0
for r in inst_rows:
    found = master_scope_sets.get((r[2], r[6], r[7], r[5]))
    if not found:
        unmatched_scope += 1
    elif next(iter(found)) != r[1]:
        mism_scope += 1
print(f"02A scope lookup vs 02C (per weapon): unmatched={unmatched_scope} mismatched={mism_scope}")
check(unmatched_scope == 0, f"02A rows unmatched to master: {unmatched_scope}")
check(mism_scope == 0, f"02A scope mismatches vs master: {mism_scope}")

# ---------------------------------------------------------------- 02B stats
ws_st = wb["02B 改造件统计"]
print("\n== 02B 改造件统计 ==")
check(len(ws_st._charts) == 2, f"02B charts expected 2, got {len(ws_st._charts)}")
hdr1 = [ws_st.cell(5, c).value for c in range(1, 13)]
h1_expected = ["大品类", "去重词条数", "专属改造", "通用改造", "可装组合数", "涉及武器数", "槽位数", "传说级", "特殊改造", "普通改造", "原厂默认", "含特殊机制"]
check(hdr1 == h1_expected, f"02B table1 header mismatch: {hdr1}")
# find total row for table1 (row with 合计)
total_rows = [r for r in range(1, ws_st.max_row + 1) if ws_st.cell(r, 1).value == "合计"]
check(len(total_rows) == 3, f"02B expected 3 total rows, got {total_rows}")
fams = ["枪械", "弓", "近战", "战锤", "盾牌", "法杖", "生产工具"]
check([ws_st.cell(r, 1).value for r in range(6, 13)] == fams, "02B family list mismatch")
sum_cols = [0] * 12
for i, fam in enumerate(fams):
    row = [ws_st.cell(6 + i, c).value for c in range(1, 13)]
    fw = [r for r in flat_rows if r[2] == fam]
    fi = [r for r in inst_rows if r[2] == fam]
    exp = [
        fam, len(fw), sum(1 for r in fw if r[1] == "专属改造"), sum(1 for r in fw if r[1] == "通用改造"),
        len(fi), len({r[5] for r in fi}), len({r[6] for r in fi}),
        sum(1 for r in fw if r[9] == "传说级改造"), sum(1 for r in fw if r[9] == "特殊改造"),
        sum(1 for r in fw if r[9] == "普通改造"), sum(1 for r in fw if r[9] == "原厂默认"),
        sum(1 for r in fw if r[12] not in (None, "—", "")),
    ]
    check(row == exp, f"02B family row {fam} mismatch: {row} vs {exp}")
    for c in range(1, 12):
        if isinstance(row[c], (int, float)):
            sum_cols[c] += row[c]
t1 = [ws_st.cell(total_rows[0], c).value for c in range(1, 13)]
check(t1[0] == "合计" and t1[1:] == sum_cols[1:], f"02B total1 mismatch: {t1} vs sums {sum_cols}")
check(t1[1:7] == [359, 220, 139, 1109, 42, 53], f"02B total1 key counts unexpected: {t1}")
print("table1 totals:", t1)
# table 3 scope summary
scope_rows = []
for r in range(1, ws_st.max_row + 1):
    v = ws_st.cell(r, 1).value
    if v in SCOPES or (v == "合计" and ws_st.cell(r, 2).value == "—"):
        scope_rows.append([ws_st.cell(r, c).value for c in range(1, 6)])
check(len(scope_rows) == 3, f"02B scope summary rows unexpected: {scope_rows}")
if len(scope_rows) == 3:
    check(scope_rows[0] == ["专属改造", "仅 1 件武器可用", 220, 220, 42], f"02B scope row exclusive: {scope_rows[0]}")
    check(scope_rows[1] == ["通用改造", "≥2 件武器共用", 139, 889, 35], f"02B scope row general: {scope_rows[1]}")
    check(scope_rows[2] == ["合计", "—", 359, 1109, 77], f"02B scope row total: {scope_rows[2]}")
# charts references point to table1 columns (header row 5, data rows 6-12)
chart_refs = [ser.val.numRef.f for ch in ws_st._charts for ser in ch.series]
print("02B chart refs:", chart_refs)
check(len(chart_refs) == 2, f"02B expected 2 chart series, got {chart_refs}")
check(any("$B$6:$B$12" in ref for ref in chart_refs), f"02B missing words chart series B6:B12: {chart_refs}")
check(any("$E$6:$E$12" in ref for ref in chart_refs), f"02B missing installs chart series E6:E12: {chart_refs}")

# ---------------------------------------------------------------- 03A/03B grouped enchantment views + 03D/03E flat tables
print("\n== 03A/03B 附魔分组合并视图 + 03D/03E 平表 ==")
en_src = builder.load_enchantment_data()
en_master_by_sid = {r[1]: r for r in en_src["master"]}
scroll_sid_order = [r[1] for r in en_src["master"]]
scroll_count = len(scroll_sid_order)
clause_count = len(en_src["clauses"])
param_count = len(en_src["params"])
clause_ref = f"A3:K{3 + clause_count}"
param_ref = f"A3:L{3 + param_count}"

# flat tables first (source cross-checks)
ws_clause_flat = wb["03D 附魔条款平表（可筛选）"]
ws_param_flat = wb["03E 附魔参数平表（可筛选）"]
clause_flat_headers = ["序号", "附魔ID", "附魔名称", "条款序号", "条款标签", "条款内容", "原文段落", "数据来源"] + builder.TIER_HEADERS
param_flat_headers = ["序号", "附魔ID", "附魔名称", "参数键", "原始值", "值类型", "参数名称", "数据来源"] + builder.TIER_HEADERS + ["标准显示值"]
check([ws_clause_flat.cell(3, c).value for c in range(1, 12)] == clause_flat_headers, "03D header mismatch")
check([ws_param_flat.cell(3, c).value for c in range(1, 13)] == param_flat_headers, "03E header mismatch")
check(ws_clause_flat.max_row == 3 + clause_count and ws_clause_flat.max_column == 11, f"03D dimensions {ws_clause_flat.max_row}x{ws_clause_flat.max_column}")
check(ws_param_flat.max_row == 3 + param_count and ws_param_flat.max_column == 12, f"03E dimensions {ws_param_flat.max_row}x{ws_param_flat.max_column}")
check(list(ws_clause_flat.tables.keys()) == ["TblEnchantClausesFlat"], f"03D tables {list(ws_clause_flat.tables.keys())}")
check(list(ws_param_flat.tables.keys()) == ["TblEnchantParamsFlat"], f"03E tables {list(ws_param_flat.tables.keys())}")
check(ws_clause_flat.tables["TblEnchantClausesFlat"].ref == clause_ref, f"03D table ref {ws_clause_flat.tables['TblEnchantClausesFlat'].ref}")
check(ws_param_flat.tables["TblEnchantParamsFlat"].ref == param_ref, f"03E table ref {ws_param_flat.tables['TblEnchantParamsFlat'].ref}")
check(ws_clause_flat.auto_filter.ref == clause_ref and ws_param_flat.auto_filter.ref == param_ref, "03D/03E autofilter mismatch")
check(all(r.max_row <= 2 for r in ws_clause_flat.merged_cells.ranges), "03D must have no merged cells inside data")
check(all(r.max_row <= 2 for r in ws_param_flat.merged_cells.ranges), "03E must have no merged cells inside data")
clause_flat_rows = [[ws_clause_flat.cell(r, c).value for c in range(1, 12)] for r in range(4, 4 + clause_count)]
param_flat_rows = [[ws_param_flat.cell(r, c).value for c in range(1, 13)] for r in range(4, 4 + param_count)]
check([r[0] for r in clause_flat_rows] == list(range(1, clause_count + 1)), "03D sequence differs from source")
check([r[0] for r in param_flat_rows] == list(range(1, param_count + 1)), "03E sequence differs from source")
check(collections.Counter(tuple(norm_val(v) for v in r) for r in clause_flat_rows) ==
      collections.Counter(tuple(norm_val(v) for v in r) for r in en_src["clauses"]), "03D differs from enhancement source clauses")
check(collections.Counter(tuple(norm_val(v) for v in r) for r in param_flat_rows) ==
      collections.Counter(tuple(norm_val(v) for v in r) for r in en_src["params"]), "03E differs from enhancement source params")

# expected per-enchantment effect rows derived from flat tables
flat_clause_effects = {}
for fr in clause_flat_rows:
    sid, ci, label, content = fr[1], int(fr[3]), fr[4], fr[5]
    flat_clause_effects[(sid, ci)] = f"【{label}】{content}"
flat_param_effects = {}
flat_param_lists = collections.OrderedDict()
for fr in param_flat_rows:
    flat_param_lists.setdefault(fr[1], []).append(fr)
for sid, frs in flat_param_lists.items():
    for i, fr in enumerate(frs, 1):
        flat_param_effects[(sid, i)] = builder.parameter_line(fr)


def validate_enchant_view(sheet_name, expected_headers, expected_rows_count, expected_blocks_count, expected_effect_map):
    ws = wb[sheet_name]
    check([ws.cell(3, c).value for c in range(1, 9)] == expected_headers, f"{sheet_name} header mismatch")
    check(ws.max_column == 8 and ws.max_row == 3 + expected_rows_count, f"{sheet_name} dimensions {ws.max_row}x{ws.max_column}")
    check(len(ws.tables) == 0, f"{sheet_name} should have no Excel table: {list(ws.tables.keys())}")
    check(ws.auto_filter.ref is None, f"{sheet_name} should have no AutoFilter: {ws.auto_filter.ref}")
    check(ws.freeze_panes == "G4", f"{sheet_name} freeze panes expected G4, got {ws.freeze_panes}")
    check("按附魔分组合并" in str(ws.cell(1, 1).value), f"{sheet_name} title lacks grouping label")
    data_rows = [r for r in range(4, ws.max_row + 1) if isinstance(ws.cell(r, 7).value, (int, float))]
    check(len(data_rows) == expected_rows_count, f"{sheet_name} data rows expected {expected_rows_count}, got {len(data_rows)}")
    blocks = []
    cur = None
    for r in data_rows:
        v2 = ws.cell(r, 2).value
        if v2 not in (None, ""):
            if cur:
                blocks.append(cur)
            cur = {
                "start": r, "end": r, "rows": [r], "sid": v2, "seq": ws.cell(r, 1).value,
                "name": ws.cell(r, 3).value, "slot": ws.cell(r, 4).value,
                "restrict": ws.cell(r, 5).value, "rarity": ws.cell(r, 6).value,
            }
        else:
            check(cur is not None, f"{sheet_name} orphan row {r} without 附魔ID")
            if cur:
                cur["end"] = r
                cur["rows"].append(r)
                for cidx in (1, 3, 4, 5, 6):
                    check(ws.cell(r, cidx).value is None, f"{sheet_name} merged identity cell non-empty at row {r} col {cidx}")
    if cur:
        blocks.append(cur)
    check(len(blocks) == expected_blocks_count, f"{sheet_name} blocks expected {expected_blocks_count}, got {len(blocks)}")
    check(sum(len(b["rows"]) for b in blocks) == expected_rows_count, f"{sheet_name} block rows sum mismatch")
    check([b["sid"] for b in blocks] == scroll_sid_order, f"{sheet_name} block order differs from source catalog")
    merged_set = {(rg.min_row, rg.max_row, rg.min_col, rg.max_col) for rg in ws.merged_cells.ranges}
    multi = 0
    seen_effects = set()
    for b in blocks:
        n = len(b["rows"])
        m = en_master_by_sid[b["sid"]]
        check(b["seq"] == m[0] and b["name"] == m[2] and b["slot"] == m[3] and b["restrict"] == m[4] and b["rarity"] == m[7],
              f"{sheet_name} block {b['sid']} identity differs from 03 master")
        exp_bg = ENCHANT_RARITY_BG.get(m[7])
        check(exp_bg is not None and fill_hex(ws.cell(b["start"], 6)) == exp_bg,
              f"{sheet_name} block {b['sid']} rarity fill {fill_hex(ws.cell(b['start'], 6))} != {exp_bg} for {m[7]}")
        check([int(ws.cell(r, 7).value) for r in b["rows"]] == list(range(1, n + 1)),
              f"{sheet_name} block {b['sid']} item seq not 1..n")
        for r in b["rows"]:
            idx = int(ws.cell(r, 7).value)
            effect = ws.cell(r, 8).value
            exp_effect = expected_effect_map.get((b["sid"], idx))
            check(exp_effect is not None and effect == exp_effect,
                  f"{sheet_name} effect mismatch {b['sid']}#{idx}: {effect!r} vs {exp_effect!r}")
            seen_effects.add((b["sid"], idx))
        if n > 1:
            multi += 1
            for cidx in range(1, 7):
                check((b["start"], b["end"], cidx, cidx) in merged_set,
                      f"{sheet_name} missing vertical merge rows {b['start']}-{b['end']} col {cidx}")
        else:
            for cidx in range(1, 7):
                check((b["start"], b["end"], cidx, cidx) not in merged_set,
                      f"{sheet_name} unexpected merge single-row block {b['start']} col {cidx}")
    check(len(seen_effects) == expected_rows_count, f"{sheet_name} effect coverage {len(seen_effects)} != {expected_rows_count}")
    expected_merges = 2 + multi * 6  # banner rows + 6 merged identity cols per multi-row block
    check(len(ws.merged_cells.ranges) == expected_merges,
          f"{sheet_name} merged range count expected {expected_merges}, got {len(ws.merged_cells.ranges)}")
    print(f"{sheet_name}: blocks={len(blocks)} rows={expected_rows_count} multi-row={multi} merged={len(ws.merged_cells.ranges)} (expected {expected_merges})")
    return blocks


clause_blocks = validate_enchant_view(
    "03A 附魔条款明细",
    ["附魔序号", "附魔ID", "附魔名称", "槽位", "适用限制", "稀有度", "条款序号", "附魔效果（条款）"],
    clause_count, scroll_count, flat_clause_effects,
)
param_blocks = validate_enchant_view(
    "03B 附魔参数明细",
    ["附魔序号", "附魔ID", "附魔名称", "槽位", "适用限制", "稀有度", "参数序号", "附魔效果（参数）"],
    param_count, scroll_count, flat_param_effects,
)

# ---------------------------------------------------------------- other sheets counts
print("\n== other sheets ==")
counts_expected = {
    "01 怪物总表": (42, ["TblMonsters"]),
    "01B 全游戏怪物总览": (63, ["TblMonsterOverview"]),
    "03 附魔总表": (scroll_count, ["TblEnchant"]),
    "03C 附魔与强化规则参数": (len(en_src["top"]), ["TblEnchantSystem"]),
    "03D 附魔条款平表（可筛选）": (clause_count, ["TblEnchantClausesFlat"]),
    "03E 附魔参数平表（可筛选）": (param_count, ["TblEnchantParamsFlat"]),
    "04 随机事件总表": (161, ["TblEvents"]),
    "04A 事件档位与奖励模型": (10, ["TblEventRules"]),
}
for sname, (cnt, tnames) in counts_expected.items():
    w = wb[sname]
    check(list(w.tables.keys()) == tnames, f"{sname} tables {list(w.tables.keys())} != {tnames}")
    check(w.max_row == 3 + cnt, f"{sname} data rows expected {cnt}, got {w.max_row - 3}")
    check(w.cell(3, 1).value not in (None, ""), f"{sname} row3 col1 header is empty")
    print(f"{sname}: {w.max_row - 3} rows OK")

# 05 Buff/Debuff is checked against the live JSON snapshot (its row count changes with source edits)
sd_src = builder.load_status_data()
sp_src = builder.load_supply_data()
wp_src = builder.load_weapon_data()
w05 = wb["05 Buff与Debuff总表"]
check(list(w05.tables.keys()) == ["TblStatus"], f"05 tables {list(w05.tables.keys())} != ['TblStatus']")
check(w05.max_row == 3 + len(sd_src["rows"]), f"05 rows expected {len(sd_src['rows'])}, got {w05.max_row - 3}")
check(w05.auto_filter.ref == f"A3:O{3 + len(sd_src['rows'])}", f"05 autofilter {w05.auto_filter.ref}")
print(f"05 Buff与Debuff总表: {w05.max_row - 3} rows OK (source {len(sd_src['rows'])})")

freeze_expected = {
    "01 怪物总表": "D4", "01B 全游戏怪物总览": "D4", "02A 分武器可装清单": "F4",
    "02C 改造件平表（可筛选）": "E4", "03 附魔总表": "D4", "03D 附魔条款平表（可筛选）": "D4",
    "03E 附魔参数平表（可筛选）": "D4", "04 随机事件总表": "E4",
    "04A 事件档位与奖励模型": "B4", "05 Buff与Debuff总表": "D4", "06 材料、食物、素材数据库": "F4",
    "07 武器基础面板与射程数据库": "F4",
}
for sname, fp in freeze_expected.items():
    check(wb[sname].freeze_panes == fp, f"{sname} freeze panes {wb[sname].freeze_panes} != {fp}")

check(len(list(wb["01 怪物总表"].conditional_formatting)) == 2, "01 expected 2 conditional formatting rules (data bars)")
check(len(list(wb["01A 怪物技能明细"].conditional_formatting)) == 1, "01A expected 1 conditional formatting rule (ratio data bar)")
check(len(list(wb["04A 事件档位与奖励模型"].conditional_formatting)) == 1, "04A expected 1 conditional formatting rule (success color scale)")
master03 = wb["03 附魔总表"]
check(master03.tables["TblEnchant"].ref == f"A3:U{3 + scroll_count}", "03 table range")
check([master03.cell(3, col).value for col in (6, 7, 8)] ==
      ["出售所得（灵魂/张）", "附魔消耗（魔法粉尘/次）", "稀有度"], "03 terminology")
for row_idx, src in enumerate(en_src["master"], 4):
    check([master03.cell(row_idx, c).value for c in (16, 17, 18, 19, 20, 21)] == src[15:21], f"03 keys row {row_idx}")
    check([master03.cell(row_idx, c).value for c in (6, 7)] == src[5:7], f"03 sell_souls/dust row {row_idx}")
for sheet in (ws_clause_flat, ws_param_flat):
    for row_idx in range(4, sheet.max_row + 1):
        badge = sheet.cell(row_idx, 9)
        check(fill_hex(badge) == ENCHANT_RARITY_BG.get(badge.value), f"{sheet.title} rarity at {row_idx}")
for row_idx, row in enumerate(param_flat_rows, 4):
    check(ws_param_flat.cell(row_idx, 12).number_format == builder.parameter_display(row[3], row[4])[1],
          f"03E display format at {row_idx}")
rarities03 = [wb["03 附魔总表"].cell(r, 8).value for r in range(4, 4 + scroll_count)]
check(rarities03 == [r[7] for r in en_src["master"]] and set(rarities03) == set(ENCHANT_RARITY_BG),
      f"03 enchantment rarity labels unexpected: {collections.Counter(rarities03)}")
for r in range(4, 4 + scroll_count):
    rar = wb["03 附魔总表"].cell(r, 8).value
    check(fill_hex(wb["03 附魔总表"].cell(r, 8)) == ENCHANT_RARITY_BG.get(rar),
          f"03 row {r} rarity fill {fill_hex(wb['03 附魔总表'].cell(r, 8))} != {ENCHANT_RARITY_BG.get(rar)} for {rar}")

chart_expected = {"00 首页与说明": 1, "02B 改造件统计": 2, "04A 事件档位与奖励模型": 1, "04B 随机事件统计": 2, "05A Buff与Debuff统计": 2}
total_charts = 0
for sname, n in chart_expected.items():
    got = len(wb[sname]._charts)
    total_charts += got
    check(got == n, f"{sname} charts expected {n}, got {got}")
check(total_charts == 8, f"total charts expected 8, got {total_charts}")
print(f"charts total={total_charts} OK")

# ---------------------------------------------------------------- cover navigation/hyperlinks/content
ws_cov = wb["00 首页与说明"]
links = []
for row in ws_cov.iter_rows():
    for cell in row:
        if cell.hyperlink and cell.hyperlink.target:
            links.append((cell.value, cell.hyperlink.target))
linked_sheets = set()
bad_links = []
for text, target in links:
    m = re.match(r"^#?'([^']+)'!", target)
    if not m:
        bad_links.append(target)
        continue
    sheet_name = m.group(1)
    if sheet_name not in wb.sheetnames:
        bad_links.append(target)
    linked_sheets.add(sheet_name)
check(not bad_links, f"invalid cover hyperlinks: {bad_links}")
check(linked_sheets == set(wb.sheetnames), f"cover links missing sheets: {set(wb.sheetnames) - linked_sheets}")
# all 17 guide rows? category links + guide links
guide_sheets = []
for r in range(1, ws_cov.max_row + 1):
    v2 = ws_cov.cell(r, 2).value
    v3 = ws_cov.cell(r, 3).value
    for col, v in ((2, v2), (3, v3)):
        cell = ws_cov.cell(r, col)
        if cell.hyperlink and v in wb.sheetnames:
            guide_sheets.append(v)
check(set(guide_sheets) == set(wb.sheetnames), f"cover guide missing sheets: {set(wb.sheetnames) - set(guide_sheets)}")
for required_sheet in ("00A 修改指南（数据源与重生成）", "02C 改造件平表（可筛选）", "03D 附魔条款平表（可筛选）", "03E 附魔参数平表（可筛选）", "07 武器基础面板与射程数据库"):
    check(any(v == required_sheet for v in guide_sheets), f"cover guide missing {required_sheet} hyperlink")
check(len(links) == 30, f"cover hyperlinks expected 30 (7 category + 22 guide + guide shortcut), got {len(links)}")
print(f"cover hyperlinks={len(links)} linked_sheets={len(linked_sheets)} guide_targets={len(set(guide_sheets))}")

# 00A modification guide sheet
ws_guide = wb["00A 修改指南（数据源与重生成）"]
check(ws_guide.max_column == 6, f"00A max_column expected 6, got {ws_guide.max_column}")
check("修改指南" in str(ws_guide.cell(1, 1).value), "00A title missing 修改指南")
check(len(ws_guide.tables) == 0 and ws_guide.auto_filter.ref is None, "00A should be a plain guide sheet without tables/filters")
guide_text = "\n".join(str(cell.value) for row in ws_guide.iter_rows() for cell in row if cell.value is not None)
for needle in ("矿洞与树篱迷宫怪物数值审计表_20261230.xlsx", "枪械改造件总表_20261227.xlsx",
               "enhancement.json", "status_effects.json", "build_game_database_xlsx.py",
               "validate_game_database_xlsx.py", "00A 修改指南"):
    check(needle in guide_text, f"00A guide missing text: {needle}")
check(f"{len(sd_src['rows'])} 条状态" in guide_text, f"00A guide status count is stale (source {len(sd_src['rows'])})")
check("材料·食物·素材" in guide_text and "06 材料、食物、素材数据库" in guide_text, "00A guide missing supply database entry")
check(f"共 {len(sp_src['rows'])} 条" in guide_text, f"00A guide supply count is stale (source {len(sp_src['rows'])})")
check("武器基础面板与射程" in guide_text and "07 武器基础面板与射程数据库" in guide_text, "00A guide missing weapon database entry")
check(f"共 {len(wp_src['rows'])} 条" in guide_text, f"00A guide weapon count is stale (source {len(wp_src['rows'])})")
print("00A guide sheet checks OK")

# 06 materials / food / supplies database
print("\n== 06 材料、食物、素材数据库 ==")
ws_sup = wb["06 材料、食物、素材数据库"]
sup_headers = [
    "序号", "分类", "游戏类型", "物品ID", "名称", "品阶", "效果 / 用途摘要", "配方 / 获取来源",
    "价格", "售价灵魂", "堆叠上限", "占格", "腐烂天数", "描述", "图标资源", "模型资源", "数据来源",
]
sup_count = len(sp_src["rows"])
check([ws_sup.cell(3, c).value for c in range(1, 18)] == sup_headers, "06 header mismatch")
check(ws_sup.max_column == 17 and ws_sup.max_row == 3 + sup_count, f"06 dimensions {ws_sup.max_row}x{ws_sup.max_column}")
check(list(ws_sup.tables.keys()) == ["TblSupplies"], f"06 tables {list(ws_sup.tables.keys())}")
check(ws_sup.tables["TblSupplies"].ref == f"A3:Q{3 + sup_count}", f"06 table ref {ws_sup.tables['TblSupplies'].ref}")
check(ws_sup.auto_filter.ref == f"A3:Q{3 + sup_count}", f"06 autofilter {ws_sup.auto_filter.ref}")
check(all(r.max_row <= 2 for r in ws_sup.merged_cells.ranges), "06 must have no merged cells inside data")
check(ws_sup.freeze_panes == "F4", f"06 freeze panes expected F4, got {ws_sup.freeze_panes}")
sup_data = [[ws_sup.cell(r, c).value for c in range(1, 18)] for r in range(4, 4 + sup_count)]
check([r[0] for r in sup_data] == list(range(1, sup_count + 1)), "06 sequence mismatch")
sup_counts = collections.Counter(r[1] for r in sup_data)
# R3 adds the five blue/red pairs to the physical-ammunition catalogue.
check(sup_counts == sp_src["counts"] == {"材料": 65, "食物": 42, "素材": 73, "消耗品": 16},
      f"06 category counts unexpected: {sup_counts} / source {sp_src['counts']}")
# categories must be contiguous in the requested order
sup_class_seq = [r[1] for r in sup_data]
check(sup_class_seq == sorted(sup_class_seq, key=lambda x: builder.SUPPLY_CLASS_ORDER.index(x)), "06 categories are not grouped in order")
for row_idx, fr in enumerate(sup_data, 4):
    cls = fr[1]
    exp_bg = builder.SUPPLY_CLASS_FILLS.get(cls, (None, None))[0]
    check(fill_hex(ws_sup.cell(row_idx, 2)) == exp_bg, f"06 category fill at row {row_idx}: {fill_hex(ws_sup.cell(row_idx, 2))} != {exp_bg} ({cls})")
    exp_rar_bg = ENCHANT_RARITY_BG.get(fr[5])
    check(exp_rar_bg is not None and fill_hex(ws_sup.cell(row_idx, 6)) == exp_rar_bg,
          f"06 rarity fill at row {row_idx}: {fill_hex(ws_sup.cell(row_idx, 6))} != {exp_rar_bg} ({fr[5]})")
    for cidx in (2, 3, 4, 5, 6, 7, 8, 14, 15, 16, 17):
        check(fr[cidx - 1] not in (None, ""), f"06 empty required cell row {row_idx} col {cidx}")
# compare core fields with builder source rows (strings, numbers normalized)
def _norm_sup(v):
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        f = float(v)
        return str(int(f)) if f.is_integer() else str(f)
    return str(v) if v is not None else ""

mism_sup = 0
for fr, src in zip(sup_data, sp_src["rows"]):
    fields = (0, 1, 2, 3, 4, 5, 6, 7, 11, 13, 14, 15, 16)
    if tuple(_norm_sup(fr[i]) for i in fields) != tuple(_norm_sup(src[i]) for i in fields):
        mism_sup += 1
check(mism_sup == 0, f"06 rows differ from builder source in {mism_sup} rows")
# spot check recipe reverse lookup and effect spelling
by_id = {r[3]: r for r in sup_data}
for material, ore in (("leadIngot", "铅矿石"), ("tungstenIngot", "钨矿石")):
    row = by_id.get(material)
    check(row is not None and row[1] == "材料" and row[11] == "2×1" and _norm_sup(row[10]) == "999"
          and f"高炉：{ore}×2 → {row[4]}×1" in str(row[7]) and "附加精炼工程" in str(row[7])
          and "蒸汽工坊" in str(row[7]) and f"MI_{material}" in str(row[15]),
          f"06 new ingot source/usage missing: {material}")
ammo_file = Path(sp_src["items_path"]).with_name("ammo_types.json")
ammo_ids = {a["id"] for a in json.loads(ammo_file.read_text(encoding="utf-8-sig"))["types"] if a.get("enabled")}
ammo_ids.update(("g18_pulse_marker", "astral_orrery_core"))
for group, blue in (("ammo_9", "p"), ("ammo_50ae", "p"), ("ammo_127", "ps"),
                    ("ammo_pkm_762x54r", "ps"), ("ammo_m24_762x51", "ps")):
    for suffix in (blue, "ap"):
        ammo_id = group+"_"+suffix
        row = by_id.get(ammo_id)
        pen, scale = ("20%", "1.05") if suffix == "ap" else ("10%", "1")
        check(ammo_id in ammo_ids and row is not None and f"弹种伤害 ×{scale}" in str(row[6])
              and f"物理护甲穿透 {pen}" in str(row[6]) and "蒸汽工坊·个人排单" in str(row[7])
              and "枪械工作台·弹药制造" in str(row[7]) and f"SM_{ammo_id}." in str(row[15]),
              f"06 missing tier, recipe or model for {ammo_id}")
for recipe in json.loads(ammo_file.with_name("ammo-crafting-recipes.json").read_text(encoding="utf-8-sig"))["recipes"]:
    output = recipe["output"]["item"]
    row = by_id.get(output)
    check(row is not None and "蒸汽工坊·个人排单" in str(row[7]) and "枪械工作台·弹药制造" in str(row[7]),
          f"06 gun bench / workshop recipe missing: {output}")
    if output.startswith("ammo_"):
        check(row is not None and "弹种伤害" in str(row[6]) and "物理护甲穿透" in str(row[6]),
              f"06 ammunition effect missing: {output}")
for ammo_id in sorted(ammo_ids):
    row = by_id.get(ammo_id)
    check(row is not None and _norm_sup(row[10]) == "999" and row[11] == "2×1",
          f"06 missing ammunition or incorrect stack/footprint: {ammo_id}")
check("高炉" in str(by_id["ironIngot"][7]) and "铁锭" in str(by_id["ironIngot"][7]), "06 ironIngot recipe hint missing")
check("厨台" in str(by_id["dish_tomato_stir_fry_pork"][7]) and "西红柿" in str(by_id["dish_tomato_stir_fry_pork"][7]), "06 dish recipe hint missing")
check("篝火" in str(by_id["roasted_chicken_leg"][7]), "06 roasted chicken recipe hint missing")
check("种植地" in str(by_id["tomato"][7]), "06 tomato planting hint missing")
check("炼金锅" in str(by_id["hp_potion"][7]), "06 potion recipe hint missing")
check("弹药制造" in str(by_id["ammo_762"][7]), "06 ammo recipe hint missing")
check("保质期" in str(by_id["bread"][6]) and "饥饿度" in str(by_id["bread"][6]), f"06 bread effect unexpected: {by_id['bread'][6]}")
check("英" not in str(by_id["bread"][5]), "06 rarity label not localized")
print(f"06 supplies: rows={sup_count} counts={dict(sup_counts)} categories/rarity fills OK")

# 07 weapons base stats & range database
print("\n== 07 武器基础面板与射程数据库 ==")
ws_wp = wb["07 武器基础面板与射程数据库"]
wp_headers = [
    "序号", "武器大类", "游戏类型标签", "武器ID", "武器名称",
    "有效射程 / 攻击距离（m）", "满衰减距离（2×，m）", "弹速 / 满拉箭速（m/s）",
    "公式基础伤害", "强化固定成长 / 级", "属性成长公式",
    "射击间隔 / 蓄力耗时（s）", "弹匣容量", "换弹 / 搭箭耗时（s）",
    "默认弹药与机制标记", "数据来源",
]
wp_count = len(wp_src["rows"])
check([ws_wp.cell(3, c).value for c in range(1, 17)] == wp_headers, "07 header mismatch")
check(ws_wp.max_column == 16 and ws_wp.max_row == 3 + wp_count, f"07 dimensions {ws_wp.max_row}x{ws_wp.max_column}")
check(list(ws_wp.tables.keys()) == ["TblWeapons"], f"07 tables {list(ws_wp.tables.keys())}")
check(ws_wp.tables["TblWeapons"].ref == f"A3:P{3 + wp_count}", f"07 table ref {ws_wp.tables['TblWeapons'].ref}")
check(ws_wp.auto_filter.ref == f"A3:P{3 + wp_count}", f"07 autofilter {ws_wp.auto_filter.ref}")
check(all(r.max_row <= 2 for r in ws_wp.merged_cells.ranges), "07 must have no merged cells inside data")
check(ws_wp.freeze_panes == "F4", f"07 freeze panes expected F4, got {ws_wp.freeze_panes}")
wp_data = [[ws_wp.cell(r, c).value for c in range(1, 17)] for r in range(4, 4 + wp_count)]
check([r[0] for r in wp_data] == list(range(1, wp_count + 1)), "07 sequence mismatch")
wp_counts = collections.Counter(r[1] for r in wp_data)
check(wp_counts == wp_src["counts"], f"07 category counts mismatch: {wp_counts} vs {wp_src['counts']}")
wp_class_seq = [r[1] for r in wp_data]
check(wp_class_seq == sorted(wp_class_seq, key=lambda x: builder.WEAPON_CLASS_ORDER.index(x)), "07 categories are not grouped in order")
for row_idx, fr in enumerate(wp_data, 4):
    exp_bg = builder.WEAPON_CLASS_FILLS.get(fr[1], (None, None))[0]
    check(fill_hex(ws_wp.cell(row_idx, 2)) == exp_bg, f"07 class fill at row {row_idx}: {fill_hex(ws_wp.cell(row_idx, 2))} != {exp_bg}")
mism_wp = sum(
    1 for fr, src in zip(wp_data, wp_src["rows"])
    if tuple(_norm_sup(fr[i]) for i in range(16)) != tuple(_norm_sup(src[i]) for i in range(16))
)
check(mism_wp == 0, f"07 rows differ from builder source in {mism_wp} rows")
wp_by_id = {r[3]: r for r in wp_data}
for wid, exp_range in (
    ("ue_m4a1", 42.5), ("ue_akm", 50), ("ue_qbz191", 47.5), ("ue_ash12", 42.5),
    ("ue_m16a2", 60), ("ue_a762", 52.5), ("ue_hk416", 45),
    ("ue_m249", 60), ("ue_pkm_lowpoly", 80), ("ue_lmg201", 65),
    ("ue_svd", 150), ("ue_svch", 160), ("ue_m24", 325),
    ("bow_dark", 140), ("bow_woodsteel", 160), ("bow_frontier_compound", 140),
    ("ue_m1911", 45), ("ue_g18", 35), ("ue_desert_eagle", 55),
    ("ue_super90", 30), ("ue_725", 50), ("ue_m870", 35), ("ue_saiga12k", 25),
):
    row = wp_by_id.get(wid)
    check(row is not None and abs(float(row[5]) - exp_range) < 1e-6 and abs(float(row[6]) - exp_range * 2.0) < 1e-6,
          f"07 range mismatch for {wid}: got {row[5] if row else None}/{row[6] if row else None}, expected {exp_range}/{exp_range * 2}")
print(f"07 weapons: rows={wp_count} counts={dict(wp_counts)} ranges/fills OK")

# ensure merged-sheet view titles/subtitles reflect new layout
check("专属" in str(wb["02 改造件总表"].cell(1, 1).value) and "通用" in str(wb["02 改造件总表"].cell(1, 1).value), "02 title lacks exclusive/general labels")
check("按怪物分组合并" in str(wb["01A 怪物技能明细"].cell(1, 1).value), "01A title lacks grouping label")

wb.close()

print(f"\nchecks executed: {checks}")
if errors:
    print(f"FAILED with {len(errors)} error(s):")
    for e in errors[:80]:
        print(" -", e)
    sys.exit(1)
print("ALL CHECKS PASSED")
