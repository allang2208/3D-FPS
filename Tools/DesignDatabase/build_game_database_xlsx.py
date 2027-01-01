#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build the unified FPSGAME game-design Excel database.

Reads the existing authoritative sources (read-only) and writes one formatted
workbook (21 sheets) with six categories + detail/statistics sheets + merged
display views, filterable flat tables, and a modification guide:

  0. Cover & guide       -> 00 首页与说明 + 00A 修改指南（数据源与重生成）
  1. Monsters            -> Docs/Monsters/矿洞与树篱迷宫怪物数值审计表_20261230.xlsx
                            (01A is a merged-by-monster view)
  2. Equipment-Mods      -> Docs/Weapons/枪械改造件总表_20261227.xlsx + 18 ColdSteelData catalog JSONs
                            (02 is a merged-by-weapon/group view; 02C is the flat filterable table)
  3. Enchantments        -> Content/ColdSteelData/enhancement.json + items.json
                            (03A/03B are merged-by-enchantment views; 03D/03E are flat filterable tables)
  4. Random Events       -> Desktop latest 矿洞随机事件_判定与奖励模型_*.xlsx (no " - 副本")
  5. Buffs / Debuffs     -> Content/ColdSteelData/status_effects.json + dungeon_event_buffs.json
  6. Materials / Food    -> Content/ColdSteelData/items.json + recipe / planting JSONs
                            (06 材料、食物、素材数据库: single classified, filterable table)

Output:
  D:/FPS3D/FPSGAME/Docs/Database/FPSGAME_游戏设计数据库_20261230.xlsx

Usage:
  python -X utf8 Tools/DesignDatabase/build_game_database_xlsx.py
"""
from __future__ import annotations

import collections
import glob
import json
import math
import os
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path
from typing import NamedTuple

import openpyxl
from openpyxl.chart import BarChart, Reference
from openpyxl.formatting.rule import ColorScaleRule, DataBarRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_ROOT = PROJECT_ROOT / "Content" / "ColdSteelData"
DOCS_ROOT = PROJECT_ROOT / "Docs"
OUTPUT_PATH = DOCS_ROOT / "Database" / "FPSGAME_游戏设计数据库_20261230.xlsx"
DESKTOP_OUTPUT_PATH = Path.home() / "Desktop" / "FPSGAME_游戏设计数据库.xlsx"

FONT_FAMILY = "Microsoft YaHei"
THIN = Side(style="thin", color="D9E2EC")
THIN_BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
ACCENT = {
    "monster": "7A2E2E",
    "mod": "1F4E79",
    "enchant": "5B3A8C",
    "event": "8A5A12",
    "status": "2F6B4F",
    "supply": "6B4F2A",
    "weapon": "1E3A5F",
    "neutral": "1F2937",
}
SECTION_FILLS = {
    "monster": "F8ECEC",
    "mod": "EAF2FA",
    "enchant": "F2EDFA",
    "event": "FBF3E4",
    "status": "EBF5EF",
    "supply": "FBF4E8",
    "weapon": "E8F0F8",
    "neutral": "EEF2F7",
}
PCT_FORMAT = '0.0%'
PCT2_FORMAT = '0.00%'


# --------------------------------------------------------------------------- helpers
def cjk_width(text: str) -> int:
    return sum(2 if ord(ch) > 127 else 1 for ch in text)


def text_line_count(value, width: float) -> int:
    """Rough wrapped-line count for Microsoft YaHei in an Excel column."""
    if not isinstance(value, str) or not value:
        return 1
    per_line = max(4.0, float(width) * 1.05)
    return sum(max(1, math.ceil(cjk_width(part) / per_line)) for part in value.split("\n"))


def clean_text(value) -> str:
    if value is None:
        return ""
    text = str(value).replace("\r\n", "\n").replace("\r", "\n")
    return text.strip()


def clean_cell(value, dash: str = "—"):
    if value is None:
        return dash
    if isinstance(value, str):
        text = value.strip()
        return text if text else dash
    return value


def num_or_none(value):
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
            return None
        return value
    text = str(value).strip().replace(",", "").replace("%", "").replace("＋", "+").replace("−", "-")
    if not text or text in ("—", "-", "N/A"):
        return None
    try:
        f = float(text)
        return int(f) if f.is_integer() else f
    except ValueError:
        return None


def num_or_text(value):
    n = num_or_none(value)
    return n if n is not None else clean_cell(value)


def round_half_up(value: float) -> int:
    return int(math.floor(float(value) + 0.5)) if value >= 0 else -int(math.floor(-float(value) + 0.5))


def fmt_pct_value(value, digits: int = 1):
    n = num_or_none(value)
    if n is None:
        return "—"
    return f"{float(n) * 100:.{digits}f}%"


def file_stamp(path: Path) -> str:
    try:
        return datetime.fromtimestamp(path.stat().st_mtime).strftime("%Y-%m-%d %H:%M")
    except OSError:
        return "—"


def find_latest(pattern: str, exclude_substrings: tuple[str, ...] = ()) -> Path:
    files = [Path(p) for p in glob.glob(pattern) if Path(p).is_file() and not Path(p).name.startswith("~$")]
    files = [p for p in files if not any(ex in p.name for ex in exclude_substrings)]
    if not files:
        raise FileNotFoundError(pattern)
    return max(files, key=lambda p: p.stat().st_mtime)


# --------------------------------------------------------------------------- styles/workbook helpers
def setup_sheet(ws, accent_key: str, widths: list[float], freeze: str | None = "A4"):
    ws.sheet_view.showGridLines = False
    ws.sheet_view.zoomScale = 90
    ws.sheet_properties.tabColor = ACCENT[accent_key]
    for idx, width in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(idx)].width = width
    if freeze:
        ws.freeze_panes = freeze
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.print_options.horizontalCentered = True


def banner(ws, title: str, subtitle: str, ncols: int, accent_key: str):
    accent = ACCENT[accent_key]
    soft = SECTION_FILLS[accent_key]
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=ncols)
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=ncols)
    c1 = ws.cell(1, 1, title)
    c1.font = Font(name=FONT_FAMILY, size=15, bold=True, color="FFFFFF")
    c1.fill = PatternFill("solid", fgColor=accent)
    c1.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[1].height = 32
    c2 = ws.cell(2, 1, subtitle)
    c2.font = Font(name=FONT_FAMILY, size=9.5, color="52606D")
    c2.fill = PatternFill("solid", fgColor=soft)
    c2.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True, indent=1)
    ws.row_dimensions[2].height = 28
    for r in (1, 2):
        for c in range(1, ncols + 1):
            ws.cell(r, c).fill = PatternFill("solid", fgColor=accent if r == 1 else soft)


def write_table_sheet(
    wb,
    sheet_title: str,
    accent_key: str,
    title_banner: str,
    subtitle: str,
    headers: list[str],
    rows: list[list],
    widths: list[float],
    table_name: str,
    *,
    header_row: int = 3,
    style_cell=None,
    center_cols: set[int] | None = None,
    number_formats: dict[int, str] | None = None,
    row_height_cap: int = 100,
    table_style: str = "TableStyleMedium2",
    freeze: str = "A4",
):
    ws = wb.create_sheet(sheet_title)
    ncols = len(headers)
    setup_sheet(ws, accent_key, widths, freeze=freeze)
    banner(ws, title_banner, subtitle, ncols, accent_key)
    accent = ACCENT[accent_key]
    header_fill = PatternFill("solid", fgColor=accent)
    header_font = Font(name=FONT_FAMILY, size=9.5, bold=True, color="FFFFFF")
    for col_idx, h in enumerate(headers, 1):
        cell = ws.cell(header_row, col_idx, h)
        cell.font = header_font
        cell.fill = header_fill
        cell.border = THIN_BORDER
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[header_row].height = 42

    rows = rows or [["—"] * ncols]
    center_cols = center_cols or set()
    number_formats = number_formats or {}
    data_font = Font(name=FONT_FAMILY, size=9.5, color="1E293B")
    for r_off, row in enumerate(rows):
        r = header_row + 1 + r_off
        values = list(row) + ["—"] * max(0, ncols - len(row))
        values = values[:ncols]
        max_lines = 1
        for c, val in enumerate(values, 1):
            cell = ws.cell(r, c, clean_cell(val))
            cell.font = data_font
            cell.border = THIN_BORDER
            align_h = "center" if c in center_cols or isinstance(val, (int, float)) else "left"
            cell.alignment = Alignment(horizontal=align_h, vertical="top", wrap_text=True)
            fmt = number_formats.get(c)
            if fmt:
                cell.number_format = fmt
            if style_cell:
                style_cell(ws, cell, r, c, val)
            if isinstance(val, str) and "\n" in val:
                max_lines = max(max_lines, val.count("\n") + 1)
            if isinstance(val, str) and len(val) > 0:
                per_line = max(4, widths[c - 1] * 1.05)
                lines = sum(max(1, math.ceil(cjk_width(part) / per_line)) for part in val.split("\n"))
                max_lines = max(max_lines, lines)
        ws.row_dimensions[r].height = max(20, min(row_height_cap, max_lines * 13.2 + 5))

    last_row = header_row + len(rows)
    last_col = get_column_letter(ncols)
    ref = f"A{header_row}:{last_col}{last_row}"
    table = Table(displayName=table_name, ref=ref)
    table.tableStyleInfo = TableStyleInfo(
        name=table_style, showFirstColumn=False, showLastColumn=False,
        showRowStripes=True, showColumnStripes=False,
    )
    ws.add_table(table)
    ws.auto_filter.ref = ref
    ws.sheet_view.selection[0].activeCell = "A1"
    ws.sheet_view.selection[0].sqref = "A1"
    return ws


def badge_fill(cell, color: str, font_color: str | None = None, bold: bool = True):
    cell.fill = PatternFill("solid", fgColor=color)
    cell.font = Font(name=FONT_FAMILY, size=9.5, bold=bold, color=font_color or "1E293B")


def tier_style(cell, value):
    text = str(value or "")
    if "传说" in text:
        badge_fill(cell, "FDE2E1", "9B1C1C")
    elif "特殊" in text:
        badge_fill(cell, "FEF3C7", "854D0E")
    elif "原厂" in text:
        badge_fill(cell, "E5E7EB", "374151", bold=False)
    elif "普通" in text:
        badge_fill(cell, "E0F2FE", "075985", bold=False)


# Single vocabulary for the game UI and Excel. The workbook uses light
# backgrounds for legibility while the guide lists the actual game sRGB values.
TERMS_PATH = PROJECT_ROOT / "Source/FPSGAME/Items/ItemDisplayTerms.h"
RELOAD_HEADER = PROJECT_ROOT / "Source/FPSGAME/Weapons/WeaponStatEvaluation.h"
R12_HEADER = PROJECT_ROOT / "Source/FPSGAME/Dungeons/MineCavernVaultLoot.h"
OUTPOST_HEADER = PROJECT_ROOT / "Source/FPSGAME/WorldGeneration/VillageOutpostUpgrades.h"
SKILLS_PATH = DATA_ROOT / "skills.json"


def term_rows(macro):
    for line in TERMS_PATH.read_text(encoding="utf-8-sig").splitlines():
        row = line.strip()
        if row.startswith(macro + "("):
            yield json.loads("[" + row.removeprefix(macro + "(").removesuffix(",").removesuffix(")") + "]")


class RarityTier(NamedTuple):
    rank: int
    key: str
    label: str
    color: str
    srgb: str


TIERS = [RarityTier(rank, *fields) for rank, fields in enumerate(term_rows("FPS_RARITY_ROW"), 1)]
TIER_BY_KEY = {tier.key: tier for tier in TIERS}
TIER_BY_LABEL = {tier.label: tier for tier in TIERS}
BADGE_COLORS = {
    "灰": ("E5E7EB", "374151"),
    "绿": ("DCFCE7", "166534"),
    "蓝": ("DBEAFE", "1E40AF"),
    "紫": ("EDE9FE", "5B21B6"),
    "金": ("FEF3C7", "92400E"),
    "红": ("FDE2E1", "9B1C1C"),
}
RARITY_LEGEND = " / ".join(f"{t.label}（{t.color}）" for t in TIERS)


def enchant_rarity_style(cell, value):
    tier = TIER_BY_LABEL[value]
    badge_fill(cell, *BADGE_COLORS[tier.color], bold=tier.rank > 1)


def rank_style(cell, value):
    text = str(value or "")
    if text == "Boss":
        badge_fill(cell, "FDE2E1", "9B1C1C")
    elif text == "Lord":
        badge_fill(cell, "EDE9FE", "5B21B6")
    elif text == "Elite":
        badge_fill(cell, "FEF3C7", "92400E")
    elif text == "Normal":
        badge_fill(cell, "DCFCE7", "166534", bold=False)


def kind_style(cell, value):
    text = str(value or "")
    if text == "增益" or text == "buff":
        badge_fill(cell, "DCFCE7", "166534")
    elif text == "减益" or text == "debuff":
        badge_fill(cell, "FEE2E2", "991B1B")
    else:
        badge_fill(cell, "E5E7EB", "374151", bold=False)


def light_style(cell, value):
    text = str(value or "")
    if text == "红":
        badge_fill(cell, "FEE2E2", "B91C1C")
    elif text == "金":
        badge_fill(cell, "FEF3C7", "92400E")
    elif text:
        badge_fill(cell, "E0F2FE", "075985", bold=False)


def add_bar_chart(ws, title: str, cat_col: int, val_col: int, first_row: int, last_row: int,
                  anchor: str, width: float = 15.0, height: float = 9.0,
                  horizontal: bool = False):
    chart = BarChart()
    chart.type = "bar" if horizontal else "col"
    chart.style = 10
    chart.title = title
    chart.y_axis.title = ""
    chart.x_axis.title = ""
    data = Reference(ws, min_col=val_col, min_row=first_row, max_row=last_row)
    cats = Reference(ws, min_col=cat_col, min_row=first_row + 1, max_row=last_row)
    chart.add_data(data, titles_from_data=True)
    chart.set_categories(cats)
    chart.legend = None
    chart.width = width
    chart.height = height
    ws.add_chart(chart, anchor)


# --------------------------------------------------------------------------- 1. Monsters
def monster_core(hp, shield, defense, mdef, rank, base_exp):
    hp = float(hp or 0)
    shield = float(shield or 0)
    defense = float(defense or 0)
    mdef = float(mdef or 0)
    phys_dr = defense / (defense + 60.0) if defense + 60.0 else 0.0
    magic_dr = mdef / (mdef + 60.0) if mdef + 60.0 else 0.0
    phys_ehp = round_half_up(hp / (1.0 - phys_dr)) if phys_dr < 1 else 0
    magic_ehp = round_half_up(hp / (1.0 - magic_dr)) if magic_dr < 1 else 0
    shield_ehp = round_half_up((hp + shield) / (1.0 - phys_dr)) if phys_dr < 1 else 0
    rank_mult = {"Boss": 20, "Lord": 4, "Elite": 2, "Normal": 1}.get(str(rank), 1)
    actual_exp = 0 if float(base_exp or 0) <= 0 else max(1, int(float(base_exp or 0) * rank_mult / 5.0))
    soul = int(actual_exp / 2.0)
    return {
        "phys_dr": phys_dr, "magic_dr": magic_dr,
        "phys_ehp": phys_ehp, "magic_ehp": magic_ehp, "shield_ehp": shield_ehp,
        "rank_mult": rank_mult, "actual_exp": actual_exp, "soul": soul,
    }


def fishing_cabin_roster():
    """Read the authored shore slots without duplicating dungeon stat rows."""
    rules = PROJECT_ROOT / "Source/FPSGAME/Tasks/FishingCabinQuestRules.h"
    code = rules.read_text(encoding="utf-8-sig")
    entries = [
        ("ADrownedNunLord", "溺亡修女", "LordCount", "小屋岸边"),
        ("ALanternHuskMonster", "提灯畸偶", "LanternCount", "东溪土路"),
        ("ACandleHuskMonster", "持烛魔偶", "CandleCount", "小屋前院"),
    ]
    return {cls: (label, int(re.search(r"\b" + key + r"\s*=\s*(\d+)\s*;", code)[1]), place)
            for cls, label, key, place in entries}



def hunter_lodge_roster():
    """The mutant belongs to the all-game overview. Never clone it into a dungeon."""
    rules = PROJECT_ROOT / "Source/FPSGAME/Tasks/HunterLodgeQuestRules.h"
    code = rules.read_text(encoding="utf-8-sig")
    entries = [
        ("AMutant3", "突变体-3", "MutantCount", "高台开阔地"),
        ("AFatZombie", "感染者", "InfectedCount", "上山林道、鹿角门外、庭院各 1 只"),
    ]
    return {cls: (label, int(re.search(r"\b" + key + r"\s*=\s*(\d+)\s*;", code)[1]), place)
            for cls, label, key, place in entries}



def sulfur_mine_roster():
    """Fixed mine garrison, in addition to the shared White Cliff dungeon entries."""
    rules = PROJECT_ROOT / "Source/FPSGAME/Tasks/SulfurMineQuestRules.h"
    code = rules.read_text(encoding="utf-8-sig")
    entries = [
        ("ASupportBeamBrute", "顶梁搬运工", "LordCount", "矿场内侧开阔地"),
        ("AMinerZombie", "矿工（十字镐）", "PickaxeCount", "矿场入口与中层台地"),
        ("AHammerMinerZombie", "矿工（短锤）", "HammerCount", "装货场与中层台地"),
    ]
    return {cls: (label, int(re.search(r"\b" + key + r"\s*=\s*(\d+)\s*;", code)[1]), place)
            for cls, label, key, place in entries}



def steam_workshop_roster():
    rules = PROJECT_ROOT / "Source/FPSGAME/Tasks/SteamWorkshopQuestRules.h"
    code = rules.read_text(encoding="utf-8-sig")
    entries = [
        ("AForemanZombie", "矿洞工头", "ForemanCount", "工坊前场"),
        ("ALanternMinerZombie", "提灯矿工", "LanternCount", "运料道内侧"),
        ("ADemolisherMinerZombie", "爆破专家", "DemolisherCount", "工坊前场"),
        ("AMinerZombie", "矿工（十字镐）", "PickaxeCount", "运料道外侧"),
        ("AHammerMinerZombie", "矿工（短锤）", "HammerCount", "运料道内侧"),
    ]
    return {cls: (label, int(re.search(r"\b" + key + r"\s*=\s*(\d+)\s*;", code)[1]), place)
            for cls, label, key, place in entries}


def load_monster_data():
    src = find_latest(str(DOCS_ROOT / "Monsters" / "*.xlsx"))
    wb = openpyxl.load_workbook(src, data_only=True, read_only=True)
    # Lv8 / Lv12 baseline derived from sheet 04 rows (authoritative formulas):
    #  Lv8: CON16, avg15, armor Def24/Mdef16 -> HP330, Def47, Mdef38
    #  Lv12: CON20, avg19, armor Def40/Mdef28 -> HP410, Def69, Mdef56
    lv8_dr_phys = 47.0 / (47.0 + 60.0)
    lv8_dr_magic = 38.0 / (38.0 + 60.0)
    lv8_hp = 330.0
    lv12_dr_phys = 69.0 / (69.0 + 60.0)
    lv12_dr_magic = 56.0 / (56.0 + 60.0)
    lv12_hp = 410.0

    ws01 = wb.worksheets[1]
    mine_monsters = []
    for r in range(5, ws01.max_row + 1):
        v = [ws01.cell(r, c).value for c in range(1, 32)]
        if not isinstance(v[0], (int, float)):
            continue
        hp = num_or_none(v[6]) or 0
        shield = num_or_none(v[7]) or 0
        defense = num_or_none(v[8]) or 0
        mdef = num_or_none(v[9]) or 0
        base_exp = num_or_none(v[20]) or 0
        core = monster_core(hp, shield, defense, mdef, v[5], base_exp)
        mine_monsters.append({
            "scope": "矿洞（白崖采石场溶洞）",
            "seq": len(mine_monsters) + 1,
            "name": clean_cell(v[1]), "class": clean_cell(v[2]), "role": clean_cell(v[3]),
            "lv": num_or_text(v[4]), "rank": clean_cell(v[5]),
            "hp": hp, "shield": shield, "def": defense, "mdef": mdef,
            "crit_res": num_or_text(v[10]),
            "phys_dr": core["phys_dr"], "magic_dr": core["magic_dr"],
            "phys_ehp": core["phys_ehp"], "magic_ehp": core["magic_ehp"], "shield_ehp": core["shield_ehp"],
            "atk_phys": num_or_text(v[16]) if v[16] not in (None, "") else "—",
            "atk_magic": "—",
            "burst": num_or_text(v[17]) if v[17] not in (None, "") else "—",
            "move": clean_cell(v[18]), "aggro": clean_cell(v[19]),
            "base_exp": base_exp, "rank_mult": core["rank_mult"],
            "actual_exp": core["actual_exp"], "soul": core["soul"],
            "tough_class": clean_cell(v[23]), "tough_max": num_or_text(v[24]),
            "tough_reg": clean_cell(v[25]),
            "tags": clean_cell(v[30]),
            "special": clean_cell(v[26]), "spawn": clean_cell(v[27]), "audit": clean_cell(v[28]),
            "source": f"{src.name} › {ws01.title}",
        })
        # keep extra source raw values for skill calculations
        mine_monsters[-1]["_raw_lv"] = v[4]

    ws08 = wb.worksheets[8]
    hedge_monsters = []
    for r in range(5, ws08.max_row + 1):
        v = [ws08.cell(r, c).value for c in range(1, 33)]
        if not isinstance(v[0], (int, float)):
            continue
        hp = num_or_none(v[6]) or 0
        shield = num_or_none(v[7]) or 0
        defense = num_or_none(v[8]) or 0
        mdef = num_or_none(v[9]) or 0
        base_exp = num_or_none(v[20]) or 0
        core = monster_core(hp, shield, defense, mdef, v[5], base_exp)
        hedge_monsters.append({
            "scope": "树篱迷宫（HedgeMaze 异位面）",
            "seq": len(hedge_monsters) + 1,
            "name": clean_cell(v[1]), "class": clean_cell(v[2]), "role": clean_cell(v[3]),
            "lv": num_or_text(v[4]), "rank": clean_cell(v[5]),
            "hp": hp, "shield": shield, "def": defense, "mdef": mdef,
            "crit_res": num_or_text(v[10]),
            "phys_dr": core["phys_dr"], "magic_dr": core["magic_dr"],
            "phys_ehp": core["phys_ehp"], "magic_ehp": core["magic_ehp"], "shield_ehp": core["shield_ehp"],
            "atk_phys": num_or_text(v[16]) if v[16] not in (None, "") else "—",
            "atk_magic": num_or_text(v[31]) if v[31] not in (None, "") else "—",
            "burst": "—",
            "move": clean_cell(v[18]), "aggro": clean_cell(v[19]),
            "base_exp": base_exp, "rank_mult": core["rank_mult"],
            "actual_exp": core["actual_exp"], "soul": core["soul"],
            "tough_class": clean_cell(v[23]), "tough_max": num_or_text(v[24]),
            "tough_reg": clean_cell(v[25]),
            "tags": clean_cell(v[30]),
            "special": clean_cell(v[26]), "spawn": clean_cell(v[27]), "audit": clean_cell(v[28]),
            "source": f"{src.name} › {ws08.title}",
        })

    sulfur = sulfur_mine_roster()
    for monster in mine_monsters:
        placement = sulfur.get(monster["class"])
        if placement:
            label, quantity, location = placement
            monster["spawn"] += f" ｜ 硫磺矿场 · {location} · {label} ×{quantity}（修复前驻守，全队共享）"
            monster["source"] += " + SulfurMineQuestRules.h"

    workshop = steam_workshop_roster()
    for monster in mine_monsters:
        placement = workshop.get(monster["class"])
        if placement:
            label, quantity, location = placement
            monster["spawn"] += f" ｜ 赤岭蒸汽工坊 · {location} · {label} ×{quantity}（修复前驻守，工头援军不计）"
            monster["source"] += " + SteamWorkshopQuestRules.h"

    lodge = hunter_lodge_roster()
    for monster in hedge_monsters:
        placement = lodge.get(monster["class"])
        if placement:
            label, quantity, location = placement
            monster["spawn"] += f" ｜ 高台狩猎小屋 · {location} · {label} ×{quantity}（修复前驻守，全队共享）"
            monster["source"] += " + HunterLodgeQuestRules.h"

    cabin = fishing_cabin_roster()
    for monster in hedge_monsters:
        placement = cabin.get(monster["class"])
        if placement:
            label, quantity, location = placement
            monster["spawn"] += f" ｜ 翠影湖钓鱼小屋 · {location} · {label} ×{quantity}（修复前驻守，全队共享）"
            monster["source"] += " + FishingCabinQuestRules.h"

    # Hedge skill sheet 09 -> compute base/coeff/single/total/player damage; fill max burst.
    base_by_name = {m["name"]: m for m in hedge_monsters}
    base_by_class = {m["class"]: m for m in hedge_monsters}
    ws09 = wb.worksheets[9]
    skill_rows = []
    hedge_burst = collections.defaultdict(float)
    for r in range(5, ws09.max_row + 1):
        v = [ws09.cell(r, c).value for c in range(1, 17)]
        if not isinstance(v[0], (int, float)):
            continue
        name, cls = clean_cell(v[1]), clean_cell(v[2])
        m = base_by_name.get(name) or base_by_class.get(cls)
        attr = clean_cell(v[6])
        coeff = num_or_none(v[8])
        hits = num_or_none(v[10])
        is_phys = "物理" in attr and "魔" not in attr
        if m is not None:
            base_attack = num_or_none(m["atk_phys"] if is_phys else m["atk_magic"])
        else:
            base_attack = None
        single = None
        total = None
        if base_attack is not None and coeff is not None:
            single = round_half_up(float(base_attack) * float(coeff))
            if hits is not None:
                total = round_half_up(float(base_attack) * float(coeff) * float(hits))
        player_dr = lv12_dr_phys if is_phys else lv12_dr_magic
        player_dmg = round_half_up(float(total) * (1.0 - player_dr)) if total is not None else None
        ratio = (player_dmg / lv12_hp) if player_dmg is not None else None
        if total is not None:
            hedge_burst[name] = max(hedge_burst[name], float(total))
        trigger_parts = [x.strip() for x in clean_cell(v[12]).split("｜") if x.strip()]
        trig_range = trigger_parts[0] if trigger_parts else "—"
        trig_radius = trigger_parts[1] if len(trigger_parts) > 1 else "—"
        trig_cd = "｜".join(trigger_parts[2:]) if len(trigger_parts) > 2 else "—"
        skill_rows.append([
            "树篱迷宫", name, cls, clean_cell(v[3]), clean_cell(v[4]), clean_cell(v[5]), attr,
            base_attack if base_attack is not None else "—",
            coeff if coeff is not None else "—",
            single if single is not None else "—",
            hits if hits is not None else "—",
            total if total is not None else "—",
            trig_range, trig_radius, trig_cd, "—", clean_cell(v[13]),
            player_dmg if player_dmg is not None else "—",
            ratio if ratio is not None else "—",
            f"{src.name} › {ws09.title}",
        ])
    for m in hedge_monsters:
        if m["name"] in hedge_burst:
            m["burst"] = int(hedge_burst[m["name"]])

    # Mine skill sheet 02 -> compute player damage at Lv8 (physical vs magic mitigation).
    ws02 = wb.worksheets[2]
    for r in range(5, ws02.max_row + 1):
        v = [ws02.cell(r, c).value for c in range(1, 15)]
        if not isinstance(v[0], (int, float)):
            continue
        attr = clean_cell(v[5])
        raw = num_or_none(v[6])
        is_magic = ("魔" in attr or "火焰" in attr) and "物理" not in attr
        dr = lv8_dr_magic if is_magic else lv8_dr_phys
        player_dmg = round_half_up(float(raw) * (1.0 - dr)) if raw is not None else None
        ratio = (player_dmg / lv8_hp) if player_dmg is not None else None
        raw_total = raw if raw is not None else "—"
        skill_rows.append([
            "矿洞", clean_cell(v[1]), "—", clean_cell(v[2]), clean_cell(v[3]), clean_cell(v[4]), attr,
            "—", "—", raw_total if raw is not None else "—", "—", raw_total,
            clean_cell(v[7]), clean_cell(v[8]), clean_cell(v[9]), clean_cell(v[10]),
            clean_cell(v[11]),
            player_dmg if player_dmg is not None else "—",
            ratio if ratio is not None else "—",
            f"{src.name} › {ws02.title}",
        ])

    # Keep monster skill order mine first, then hedge (already hedge appended after mine? mine appended after hedge; reorder)
    mine_skills = [x for x in skill_rows if x[0] == "矿洞"]
    hedge_skills = [x for x in skill_rows if x[0] == "树篱迷宫"]
    skill_rows = mine_skills + hedge_skills

    # All-game overview sheet 07
    ws07 = wb.worksheets[7]
    overview_rows = []
    for r in range(5, ws07.max_row + 1):
        v = [ws07.cell(r, c).value for c in range(1, 23)]
        if not isinstance(v[0], (int, float)):
            continue
        new_hp = num_or_none(v[7]) or 0
        shield = num_or_none(v[8]) or 0
        new_def = num_or_none(v[10]) or 0
        new_mdef = num_or_none(v[11]) or 0
        new_atk = num_or_text(v[14]) if v[14] not in (None, "") else "—"
        old_base = num_or_none(v[15]) if v[15] is not None else "—"
        new_base = num_or_none(v[16]) or 0
        rank = clean_cell(v[4])
        mult = {"Boss": 20, "Lord": 4, "Elite": 2, "Normal": 1}.get(rank, 1)
        new_phys_ehp = round_half_up((new_hp + shield) * (1.0 + new_def / 60.0))
        new_magic_ehp = round_half_up((new_hp + shield) * (1.0 + new_mdef / 60.0))
        new_exp = 0 if new_base <= 0 else max(1, int(new_base * mult / 5.0))
        new_soul = int(new_exp / 2.0)
        overview_rows.append([
            int(v[0]), clean_cell(v[1]), clean_cell(v[2]), clean_cell(v[3]), rank,
            num_or_text(v[5]), num_or_text(v[6]), new_hp, shield,
            num_or_text(v[9]), new_def, new_mdef, new_phys_ehp, new_magic_ehp,
            new_atk, old_base, new_base, new_exp, new_soul,
            num_or_text(v[19]) if v[19] not in (None, "") else "—",
            clean_cell(v[20]), clean_cell(v[21]),
            f"{src.name} › {ws07.title}",
        ])
        if clean_cell(v[2]) in lodge:
            label, quantity, location = lodge[clean_cell(v[2])]
            overview_rows[-1][3] += "、高台狩猎小屋"
            overview_rows[-1][20] += f" ｜ 高台狩猎小屋 · {location} · {label} ×{quantity}"
            overview_rows[-1][-1] += " + HunterLodgeQuestRules.h"

    wb.close()
    return {
        "source": src,
        "mine": mine_monsters,
        "hedge": hedge_monsters,
        "monsters": mine_monsters + hedge_monsters,
        "skills": skill_rows,
        "overview": overview_rows,
    }


def build_monster_sheets(wb, md):
    rows = []
    for m in md["monsters"]:
        rows.append([
            len(rows) + 1, m["scope"], m["name"], m["class"], m["role"], m["lv"], m["rank"],
            m["hp"], m["shield"], m["def"], m["mdef"], m["crit_res"],
            m["phys_dr"], m["magic_dr"], m["phys_ehp"], m["magic_ehp"], m["shield_ehp"],
            m["atk_phys"], m["atk_magic"], m["burst"], m["move"], m["aggro"],
            m["base_exp"], m["rank_mult"], m["actual_exp"], m["soul"],
            m["tough_class"], m["tough_max"], m["tough_reg"], m["tags"],
            m["special"], m["spawn"], m["audit"], m["source"],
        ])
    headers = [
        "序号", "区域范围", "中文名称", "C++类名", "定位分组", "等级Lv", "阶级Rank",
        "最大生命HP", "护盾/耐久", "物理防御Def", "魔法防御Mdef", "暴击抗性CritRes",
        "物理减伤率", "魔法减伤率", "物理等效HP", "魔法等效HP", "含盾物理EHP",
        "基础物攻", "基础魔攻", "单次最高爆发", "移速（走/跑 cm/s）", "仇恨/脱战半径（cm）",
        "基础经验BaseExp", "阶级经验乘区", "实得经验（全局1/5）", "实得灵魂（经验÷2）",
        "韧性类别", "韧性条上限", "韧性表注册状态", "词条标签",
        "特殊防御/弱点/机制摘要", "刷新位置与配置", "审计问题/调优标注", "数据来源",
    ]
    widths = [6, 24, 22, 24, 16, 7, 9, 10, 9, 10, 10, 10, 9, 9, 11, 11, 12, 9, 9, 11,
              18, 18, 11, 10, 12, 12, 10, 9, 14, 16, 46, 38, 42, 34]
    stat_cols = {8, 9, 10, 11, 15, 16, 17, 23, 25, 26}

    def style(ws, cell, r, c, val):
        if c == 7:
            rank_style(cell, val)
        elif c == 13 or c == 14:
            cell.number_format = PCT_FORMAT
        elif c in stat_cols or c in (18, 19, 20, 28):
            cell.number_format = "#,##0"
            cell.alignment = Alignment(horizontal="center", vertical="top")
        elif c == 16:
            cell.number_format = "#,##0"

    build_rows = []
    for idx, r in enumerate(rows):
        build_rows.append([idx + 1] + r[1:])
    ws = write_table_sheet(
        wb, "01 怪物总表", "monster",
        "01 怪物总表 · 矿洞 22 怪 + 树篱迷宫 20 怪（V16.3 全覆盖平衡与同档微调定稿）",
        f"来源：{md['source'].name}（{file_stamp(md['source'])}）｜单人基线数值（多人联机权威缩放：领主/Boss 1+0.60×(N-1)，普通/精英 1+0.25×(N-1)）；减伤率、物理/魔法EHP、含盾EHP、实得经验与灵魂均已按原表公式固化，可直接筛选/排序/透视。",
        headers, build_rows, widths, "TblMonsters", style_cell=style,
        center_cols={1, 6, 7, 24, 28}, row_height_cap=180, freeze="D4",
    )
    last_monster_row = 3 + len(build_rows)
    ws.conditional_formatting.add(
        f"Q4:Q{last_monster_row}",
        DataBarRule(start_type="num", start_value=0, end_type="max", color="5B9BD5", showValue=True),
    )
    ws.conditional_formatting.add(
        f"T4:T{last_monster_row}",
        DataBarRule(start_type="num", start_value=0, end_type="max", color="ED7D31", showValue=True),
    )

    # 01A skills — grouped and vertically merged by monster (display view, no Table/Filter)
    skill_headers = [
        "怪物序号", "区域范围", "怪物名称", "C++类名", "阶级", "技能序号", "招式 / 技能名称",
        "技能类型", "伤害属性", "对应基础攻击", "招式系数", "单次原始伤害", "满吃段/跳数",
        "满吃总原始伤害", "触发距离 / 射程（cm）", "作用半径（cm）", "冷却 / 节奏",
        "附带控制 / 异常状态", "特殊机制与反制说明", "对玩家实伤估算", "占玩家HP比例", "数据来源",
    ]
    skill_widths = [8, 11, 21, 22, 9, 7, 24, 13, 11, 11, 9, 11, 9, 12, 17, 14, 16, 19, 48, 12, 11, 34]
    ncols = len(skill_headers)

    # Resolve skills to monsters in master order (mine first, then hedge); match by exact name,
    # then by base name for reference-value suffixes such as 镜中虚影（Lv10参考值）.
    def region_short(m):
        return "矿洞" if m["scope"].startswith("矿洞") else "树篱迷宫"

    def base_name(name: str) -> str:
        return str(name).split("（")[0].strip()

    skills_by_key = collections.defaultdict(list)
    for s in md["skills"]:
        skills_by_key[(s[0], s[1])].append(s)
    keys_by_base = collections.defaultdict(list)
    for region_k, name_k in skills_by_key:
        keys_by_base[(region_k, base_name(name_k))].append((region_k, name_k))

    blocks = []
    used_keys = set()
    for mon_idx, m in enumerate(md["monsters"], 1):
        region = region_short(m)
        items = skills_by_key.get((region, m["name"]))
        key = (region, m["name"]) if items is not None else None
        if items is None:
            cands = keys_by_base.get((region, base_name(m["name"])), [])
            if len(cands) == 1:
                key = cands[0]
                items = skills_by_key.get(key)
        if items:
            if key in used_keys:
                raise ValueError(f"Duplicate skill group assignment for {key}")
            used_keys.add(key)
            blocks.append({
                "monster_idx": mon_idx, "region": region, "monster": m,
                "items": list(items), "key": key,
            })
    grouped_count = sum(len(b["items"]) for b in blocks)
    if grouped_count != len(md["skills"]):
        raise ValueError(f"01A skill grouping mismatch: grouped={grouped_count}, source={len(md['skills'])}")
    unlisted = len(md["monsters"]) - len(blocks)

    ws = wb.create_sheet("01A 怪物技能明细")
    setup_sheet(ws, "monster", skill_widths, freeze="G4")
    extra_note = f"；另 {unlisted} 个源表无技能记录的怪物未列" if unlisted else ""
    banner(
        ws,
        f"01A 怪物技能与攻击方式明细 · 按怪物分组合并（{len(blocks)} 怪 / {len(md['skills'])} 条技能）",
        f"合并视图（无 Excel 筛选；同一怪物对应技能纵向合并于同一色块{extra_note}）｜矿洞按 Lv8 基线（HP330 / 物防47 / 魔防38）、树篱迷宫按 Lv12 基线（HP410 / 物防69 / 魔防56）估算实伤；原表未缓存公式列已全部重算固化。",
        ncols, "monster",
    )
    header_fill = PatternFill("solid", fgColor=ACCENT["monster"])
    header_font = Font(name=FONT_FAMILY, size=9.5, bold=True, color="FFFFFF")
    for cidx, h in enumerate(skill_headers, 1):
        cell = ws.cell(3, cidx, h)
        cell.font = header_font
        cell.fill = header_fill
        cell.border = THIN_BORDER
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[3].height = 42

    region_styles = {
        "矿洞": {
            "section_fill": "7A2E2E",
            "medium": Side(style="medium", color="B07A76"),
            "row_fills": ["FFFEFD", "FDF5F4"],
            "id_fills": ["F4DCD8", "EDCFCB"],
        },
        "树篱迷宫": {
            "section_fill": "34506B",
            "medium": Side(style="medium", color="7D95B0"),
            "row_fills": ["FCFDFE", "F3F7FB"],
            "id_fills": ["DCE7F2", "CDDEED"],
        },
    }
    region_sections = [
        ("矿洞", "一、矿洞（白崖采石场溶洞）"),
        ("树篱迷宫", "二、树篱迷宫（HedgeMaze 异位面）"),
    ]
    center_skill_cols = {6, 8, 9, 10, 11, 12, 13, 14, 15, 16, 20, 21}
    data_font = Font(name=FONT_FAMILY, size=9.5, color="1E293B")

    row_cursor = 4
    section_no = 0
    for region, section_prefix in region_sections:
        rblocks = [b for b in blocks if b["region"] == region]
        if not rblocks:
            continue
        section_no += 1
        rs = region_styles[region]
        section_title = (
            f"{'一' if section_no == 1 else '二'}、{section_prefix.split('、', 1)[1]}"
            f" · {len(rblocks)} 个有技能怪物 / {sum(len(b['items']) for b in rblocks)} 条技能"
        )
        ws.merge_cells(start_row=row_cursor, start_column=1, end_row=row_cursor, end_column=ncols)
        sec_cell = ws.cell(row_cursor, 1, section_title)
        sec_cell.font = Font(name=FONT_FAMILY, size=11, bold=True, color="FFFFFF")
        sec_cell.fill = PatternFill("solid", fgColor=rs["section_fill"])
        sec_cell.alignment = Alignment(horizontal="left", vertical="center", indent=1)
        for cidx in range(1, ncols + 1):
            ws.cell(row_cursor, cidx).fill = PatternFill("solid", fgColor=rs["section_fill"])
            ws.cell(row_cursor, cidx).border = Border(
                left=rs["medium"] if cidx == 1 else THIN,
                right=rs["medium"] if cidx == ncols else THIN,
                top=rs["medium"], bottom=rs["medium"],
            )
        ws.row_dimensions[row_cursor].height = 27
        row_cursor += 1

        for bi, block in enumerate(rblocks):
            m = block["monster"]
            items = block["items"]
            n = len(items)
            start_row = row_cursor
            end_row = start_row + n - 1
            row_fill = rs["row_fills"][bi % 2]
            id_fill = rs["id_fills"][bi % 2]
            med = rs["medium"]

            for off, s in enumerate(items):
                rr = start_row + off
                values = [
                    block["monster_idx"] if off == 0 else None,
                    region if off == 0 else None,
                    m["name"] if off == 0 else None,
                    m["class"] if off == 0 else None,
                    m["rank"] if off == 0 else None,
                    off + 1,
                    s[4], s[5], s[6], s[7], s[8], s[9], s[10], s[11],
                    s[12], s[13], s[14], s[15], s[16], s[17], s[18], s[19],
                ]
                max_lines = 1
                for cidx, val in enumerate(values, 1):
                    cell = ws.cell(rr, cidx, clean_cell(val) if val is not None else None)
                    cell.font = data_font
                    if cidx <= 5:
                        cell.fill = PatternFill("solid", fgColor=id_fill)
                        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
                    else:
                        if isinstance(val, str):
                            max_lines = max(max_lines, text_line_count(clean_cell(val), skill_widths[cidx - 1]))
                        cell.fill = PatternFill("solid", fgColor=row_fill)
                        cell.alignment = Alignment(
                            horizontal="center" if cidx in center_skill_cols else "left",
                            vertical="center" if cidx in center_skill_cols else "top",
                            wrap_text=True,
                        )
                        if cidx in (10, 11):
                            cell.number_format = "0.##"
                        elif cidx in (12, 13, 14, 20):
                            cell.number_format = "#,##0"
                        elif cidx == 21:
                            cell.number_format = PCT_FORMAT
                    cell.border = Border(
                        left=med if cidx == 1 else THIN,
                        right=med if cidx == ncols else THIN,
                        top=med if rr == start_row else THIN,
                        bottom=med if rr == end_row else THIN,
                    )
                ws.row_dimensions[rr].height = max(22, min(82, max_lines * 13.2 + 5))

            if n > 1:
                for cidx in range(1, 6):
                    ws.merge_cells(start_row=start_row, start_column=cidx, end_row=end_row, end_column=cidx)
            ws.cell(start_row, 1).font = Font(name=FONT_FAMILY, size=11, bold=True, color=ACCENT["monster"])
            ws.cell(start_row, 2).font = Font(name=FONT_FAMILY, size=8.5, color="475569")
            ws.cell(start_row, 3).font = Font(name=FONT_FAMILY, size=10, bold=True, color="1E293B")
            ws.cell(start_row, 4).font = Font(name=FONT_FAMILY, size=8.5, color="475569")
            rank_style(ws.cell(start_row, 5), m["rank"])
            row_cursor = end_row + 1

    ws.conditional_formatting.add(
        f"U4:U{max(4, row_cursor - 1)}",
        DataBarRule(start_type="num", start_value=0, end_type="max", color="C0504D", showValue=True),
    )
    ws.sheet_view.selection[0].activeCell = "A1"
    ws.sheet_view.selection[0].sqref = "A1"

    # 01B overview
    ov_headers = [
        "序号", "中文名称", "C++类名", "所属区域", "阶级Rank", "等级Lv", "旧HP", "新HP", "护盾/梁",
        "旧Def", "新Def", "新Mdef", "新含盾物理EHP", "新魔法EHP", "新基础ATK",
        "旧BaseExp", "新BaseExp", "新实得EXP（全局1/5）", "新实得灵魂（经验÷2）",
        "韧性条上限", "同档属性拉齐优化要点", "词条标签", "数据来源",
    ]
    ov_widths = [6, 22, 24, 16, 9, 7, 8, 9, 8, 8, 8, 8, 12, 11, 9, 10, 10, 13, 13, 9, 52, 16, 34]

    def style_ov(ws, cell, r, c, val):
        if c == 5:
            rank_style(cell, val)
        elif c in (7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 18, 19, 20):
            cell.number_format = "#,##0"

    write_table_sheet(
        wb, "01B 全游戏怪物总览", "monster",
        "01B 全游戏怪物同档属性总览 · 63 个怪物（2026-12-30 V16.2）",
        f"来源：{md['source'].name} › 07 全游戏怪物同档属性总览（{file_stamp(md['source'])}）｜含旧/新 HP、防御、拉齐后等效 EHP、实得经验/灵魂。",
        ov_headers, md["overview"], ov_widths, "TblMonsterOverview", style_cell=style_ov,
        center_cols={1, 5, 6}, row_height_cap=90, freeze="D4",
    )


# --------------------------------------------------------------------------- 2. Modifications
ITEM_PLAN_TIER = {"legendary": "传说级改造", "special": "特殊改造", "common": "普通改造"}

WID_CN = {
    "bow_dark": "猎手长弓",
    "bow_woodsteel": "高地长弓",
    "bow_frontier_compound": "边境复合弓",
    "tool_axe": "伐木斧",
    "tool_pickaxe": "矿镐",
    "ue_apprentice_staff": "学徒长杖",
}

STAT_KEY_EXTRA = {
    "piercing_damage_mult": "穿甲伤害倍率",
    "stamina_mult": "体力消耗倍率",
    "charge_stamina_mult": "持续拉弓耗体倍率",
    "physical_damage_mult": "物理伤害倍率",
    "physical_attack_mult": "物理攻击力倍率",
    "magic_attack_mult": "魔法攻击力倍率",
    "attack_speed_mult": "攻击速度倍率",
    "attack_interval_mul": "攻击间隔倍率",
    "toughness_damage_mult": "韧性伤害倍率",
    "shockwave_radius_mult": "冲击波范围倍率",
    "range_mult": "最大攻击距离倍率",
    "crit_rate_add": "暴击率",
    "critical_chance_add": "暴击率",
    "critical_damage_bonus": "暴击伤害",
    "melee_critical_chance_add": "暴击率",
    "melee_critical_damage_bonus": "暴击伤害",
    "magic_mp_cost_percent": "魔法消耗调整",
    "martial_damage_mult": "武技伤害倍率",
    "martial_cooldown_mult": "武技冷却倍率",
    "non_throw_shield_skill_damage_mult": "非飞盾盾技伤害倍率",
    "guard_melee_reflect_ratio": "格挡近战反伤比例",
}

NON_GUN_CATALOGS = [
    ("弓", "bow-gunsmith.json", "弓"),
    ("近战", "melee-gunsmith.json", "双手剑"),
    ("近战", "kukri-gunsmith.json", "单手刀"),
    ("近战", "tactical-hatchet-gunsmith.json", "战斧"),
    ("近战", "crystal-dagger-gunsmith.json", "晶牙匕首"),
    ("战锤", "warhammer-gunsmith.json", "战锤"),
    ("战锤", "runebound-warhammer-gunsmith.json", "战锤"),
    ("战锤", "thunder-god-hammer-gunsmith.json", "战锤"),
    ("盾牌", "shield-gunsmith.json", "副手盾"),
    ("法杖", "staff-gunsmith.json", "法杖"),
    ("生产工具", "tool-gunsmith.json", "采集工具"),
]


def format_effects_any(effects):
    if isinstance(effects, list) and effects:
        lines = []
        for e in effects:
            if isinstance(e, dict):
                raw = clean_text(e.get("text", ""))
                if not raw:
                    continue
                ben = e.get("benefit", 0)
                mark = "▲ " if (isinstance(ben, (int, float)) and ben > 0) else ("▼ " if (isinstance(ben, (int, float)) and ben < 0) else "· ")
                text = raw.replace("＋", "+").replace("−", "-").replace("－", "-")
                lines.append(mark + text)
            elif e:
                lines.append(str(e))
        return "\n".join(lines) if lines else "无数值修正（视野/外观适配）"
    if isinstance(effects, dict) and effects:
        return "；".join(f"{STAT_KEY_EXTRA.get(k, k)}={v}" for k, v in effects.items())
    return "无数值修正（视野/外观适配）"


def format_specials_any(specials):
    if not specials:
        return "—"
    if isinstance(specials, dict):
        specials = [f"{k}｜{v}" for k, v in specials.items()]
    cleaned = [clean_text(x) for x in specials if clean_text(x)]
    if not cleaned:
        return "—"
    if len(cleaned) == 1:
        return cleaned[0]
    return "\n".join(f"{i + 1}. {x}" for i, x in enumerate(cleaned))


def format_stats_any(stats):
    if not isinstance(stats, dict) or not stats:
        return "—"
    parts = []
    for k in sorted(stats.keys()):
        v = stats[k]
        cn = STAT_KEY_EXTRA.get(k, k)
        if isinstance(v, bool):
            parts.append(f"{cn}={ '是' if v else '否'}")
        elif isinstance(v, (int, float)):
            parts.append(f"{cn}={v:g}")
        else:
            parts.append(f"{cn}={v}")
    return "；".join(parts) if parts else "—"


def format_unlock_cost_generic(tier: str, is_default: bool, plan_id: str) -> str:
    if is_default:
        return "原厂自带（免解锁；换回 100 魂）"
    if tier == "传说级改造":
        return "红色传说设计图｜解锁 2000 魂 / 更换 500 魂" + ("" if plan_id else "（规则推算）")
    if tier == "特殊改造":
        return "金色特殊设计图｜解锁 1000 魂 / 更换 200 魂" + ("" if plan_id else "（规则推算）")
    return "免设计图｜解锁 500 魂 / 更换 100 魂"


def build_plan_lookup(items: dict):
    exact = {}
    by_option = {}
    for pid, pdata in items.items():
        if not isinstance(pdata, dict) or not pid.startswith("mod_plan_"):
            continue
        pslot = clean_text(pdata.get("mod_slot", ""))
        popt = clean_text(pdata.get("mod_option", ""))
        tier = ITEM_PLAN_TIER.get(clean_text(pdata.get("modification_tier", "")).lower(), "")
        rec = (pid, clean_text(pdata.get("name", pid)), tier)
        for pw in pdata.get("mod_weapons", []) or []:
            exact[(clean_text(pw), pslot, popt)] = rec
            by_option.setdefault((clean_text(pw), popt), rec)
    return exact, by_option


def parse_weapon_members(weapons_text: str, family: str) -> list[str]:
    """Parse actual weapon names from a catalog weapon list or a gun summary string."""
    text = str(weapons_text or "").strip()
    if not text or text == "—":
        return []
    if family == "枪械":
        for sep in ("：", ":"):
            if sep in text:
                text = text.split(sep, 1)[1].strip()
                break
    else:
        text = re.sub(r"[（(]\s*\d+\s*把\s*[）)]\s*$", "", text).strip()
    return [x.strip() for x in text.split("、") if x.strip()]


def load_modification_data():
    # ---- Firearms from the latest gun workbook (already generated from JSON + manual tier rules)
    gun_src = find_latest(str(DOCS_ROOT / "Weapons" / "枪械改造件总表_*.xlsx"))
    gwb = openpyxl.load_workbook(gun_src, data_only=True, read_only=True)
    gun_wb_master = []
    gun_wb_install = []
    ws_all = gwb.worksheets[3]
    for row_idx, v0 in enumerate(ws_all.iter_rows(min_row=4, values_only=True), 4):
        v = list(v0[:14]) + [None] * max(0, 14 - len(v0))
        if not isinstance(v[0], (int, float)):
            continue
        raw_id = clean_cell(v[13], "")
        first_line = raw_id.split("\n")[0]
        opt_id = first_line.split("/")[-1].strip() if "/" in first_line else first_line.strip()
        weapons_text = clean_cell(v[3])
        wm = re.search(r"[（(]\s*(\d+)\s*把\s*[）)]", weapons_text)
        weapon_count = int(wm.group(1)) if wm else 1
        gun_wb_master.append({
            "scope": clean_cell(v[1]), "weapon_class": clean_cell(v[2]), "weapons": weapons_text,
            "weapon_count": weapon_count, "weapon_list": weapons_text,
            "slot": clean_cell(v[4]), "opt_id": opt_id, "name": clean_cell(v[5]),
            "tier": clean_cell(v[6]), "unlock": clean_cell(v[7]),
            "effects": clean_cell(v[8]), "specials": clean_cell(v[9]),
            "has_special": clean_cell(v[10]), "stats": clean_cell(v[11]),
            "desc": clean_cell(v[12]), "raw_id": clean_cell(v[13]),
        })
    ws_pw = gwb.worksheets[4]
    for row_idx, v0 in enumerate(ws_pw.iter_rows(min_row=4, values_only=True), 4):
        v = list(v0[:13]) + [None] * max(0, 13 - len(v0))
        if not isinstance(v[0], (int, float)):
            continue
        raw_id = clean_cell(v[12], "")
        opt_id = raw_id.split("/")[-1].strip() if "/" in raw_id else raw_id.strip()
        gun_wb_install.append({
            "weapon_class": clean_cell(v[1]), "weapon_name": clean_cell(v[2]),
            "slot": clean_cell(v[3]), "scope": clean_cell(v[4]), "name": clean_cell(v[5]),
            "is_default": clean_cell(v[6]), "tier": clean_cell(v[7]), "unlock": clean_cell(v[8]),
            "effects": clean_cell(v[9]), "specials": clean_cell(v[10]),
            "stats": clean_cell(v[11]), "opt_id": opt_id, "raw_id": raw_id,
        })
    gwb.close()

    gunsmith = json.loads((DATA_ROOT / "gunsmith.json").read_text(encoding="utf-8"))
    gun_name_to_id = {clean_text(w.get("name")): clean_text(w.get("id")) for w in gunsmith.get("weapons", [])}
    gun_names = {clean_text(w.get("name")) for w in gunsmith.get("weapons", [])}

    # ---- Other 6 categories from JSON catalogs
    items = json.loads((DATA_ROOT / "items.json").read_text(encoding="utf-8"))
    plan_exact, plan_by_option = build_plan_lookup(items)
    json_cache = {}

    def load_json(name):
        if name not in json_cache:
            fp = DATA_ROOT / name
            json_cache[name] = json.loads(fp.read_text(encoding="utf-8")) if fp.is_file() else None
        return json_cache[name]

    def weapon_display_name(wid):
        if wid in WID_CN:
            return WID_CN[wid]
        it = items.get(wid)
        if isinstance(it, dict) and it.get("name"):
            return clean_text(it.get("name"))
        return wid

    def find_plan(wid, slot_key, opt_id):
        rec = plan_exact.get((wid, slot_key, opt_id))
        if rec:
            return rec
        rec = plan_by_option.get((wid, opt_id))
        if rec:
            return rec
        return ("", "", "")

    def resolve_library(col):
        lib_name = col.get("options_library")
        if not lib_name:
            return [], []
        lib = load_json(lib_name)
        if not isinstance(lib, dict):
            return [], [lib_name]
        base_opts = []
        if isinstance(lib.get("options"), list):
            base_opts = list(lib["options"])
        elif isinstance(lib.get("columns"), list):
            target = col.get("options_column") or col.get("key")
            for lc in lib["columns"]:
                if lc.get("key") == target:
                    base_opts = list(lc.get("options") or [])
                    break
        excluded = set(col.get("excluded_options") or [])
        copy_map = col.get("option_copy") or {}
        out = []
        for o in base_opts:
            if not isinstance(o, dict) or not o.get("id"):
                continue
            oid = o["id"]
            if oid in excluded:
                continue
            merged = dict(o)
            cp = copy_map.get(oid)
            if isinstance(cp, dict):
                merged.update(cp)
            out.append(merged)
        return out, [lib_name]

    non_gun_per_weapon = []
    for family, filename, subfamily in NON_GUN_CATALOGS:
        data = load_json(filename)
        if not isinstance(data, dict):
            print(f"[warn] missing catalog {filename}")
            continue
        weapons = []
        if isinstance(data.get("weapons"), list):
            for w in data["weapons"]:
                if isinstance(w, dict) and w.get("id"):
                    weapons.append(clean_text(w["id"]))
        elif data.get("weapon"):
            weapons.append(clean_text(data["weapon"]))
        columns = data.get("columns") or []
        for wid in weapons:
            wname = weapon_display_name(wid)
            for col in columns:
                if not isinstance(col, dict):
                    continue
                slot_key = clean_text(col.get("key"))
                slot_label = clean_text(col.get("name")) or slot_key
                default_name = clean_text(col.get("default"))
                own_opts = [o for o in (col.get("options") or []) if isinstance(o, dict)]
                lib_opts, lib_files = resolve_library(col)
                combined = []
                seen_ids = set()
                for o in own_opts + lib_opts:
                    oid = clean_text(o.get("id"))
                    if not oid or oid.lower() in ("false", "none", "null") or oid in seen_ids:
                        continue
                    allowed = o.get("weapons")
                    if isinstance(allowed, list) and allowed and wid not in allowed:
                        continue
                    seen_ids.add(oid)
                    combined.append(o)
                for o in combined:
                    oid = clean_text(o.get("id"))
                    name = clean_text(o.get("name")) or oid
                    is_default = bool(default_name and name == default_name)
                    plan_id, plan_name, plan_tier = find_plan(wid, slot_key, oid)
                    opt_tier_raw = clean_text(o.get("tier", "")).lower()
                    tier = ITEM_PLAN_TIER.get(opt_tier_raw) or plan_tier or ("原厂默认" if is_default else "普通改造")
                    if is_default:
                        tier = "原厂默认"
                    effects = o.get("effects")
                    effects_text = format_effects_any(effects)
                    specials_text = format_specials_any(o.get("special_effects"))
                    stats = o.get("stats") if isinstance(o.get("stats"), dict) else {}
                    stats_text = format_stats_any(stats)
                    if isinstance(effects, dict) and effects:
                        extra = format_stats_any(effects)
                        stats_text = extra if stats_text == "—" else stats_text + "；" + extra
                    desc = clean_text(o.get("description"))
                    app = clean_text(o.get("appearance"))
                    note = desc if (desc and app and app in desc) else "；".join(x for x in (desc, app) if x) or "—"
                    source_label = filename + ((" + " + " + ".join(lib_files)) if lib_files else "")
                    non_gun_per_weapon.append({
                        "family": family, "subfamily": subfamily, "weapon_id": wid, "weapon_name": wname,
                        "slot_key": slot_key, "slot_label": slot_label, "opt_id": oid, "name": name,
                        "tier": tier, "is_default": "是" if is_default else "否",
                        "unlock": format_unlock_cost_generic(tier, is_default, plan_id),
                        "effects_text": effects_text, "specials_text": specials_text,
                        "has_special": "否" if specials_text == "—" else "是",
                        "stats_text": stats_text, "desc_text": note,
                        "plan_id": plan_id, "plan_name": plan_name,
                        "source": source_label,
                    })

    # ---- Unified master rows
    master_rows = []
    # Firearms from workbook
    for r in gun_wb_master:
        master_rows.append({
            "family": "枪械", "sub": r["weapon_class"], "weapons": r["weapons"],
            "weapon_count": r.get("weapon_count", 1), "weapon_list": r.get("weapon_list", r["weapons"]),
            "slot_label": r["slot"], "opt_id": r["opt_id"], "name": r["name"],
            "tier": r["tier"], "unlock": r["unlock"], "effects": r["effects"],
            "specials": r["specials"], "stats": r["stats"], "desc": r["desc"],
            "raw_id": r["raw_id"], "source": f"{gun_src.name} › 全量一表汇总（{file_stamp(gun_src)}）",
        })
    # Non-gun grouped by signature
    grouped = collections.OrderedDict()
    for r in non_gun_per_weapon:
        sig = (r["family"], r["slot_key"], r["slot_label"], r["opt_id"], r["tier"],
               r["effects_text"], r["specials_text"], r["stats_text"], r["desc_text"], r["unlock"])
        g = grouped.get(sig)
        if g is None:
            g = {"records": []}
            grouped[sig] = g
        g["records"].append(r)
    for g in grouped.values():
        recs = g["records"]
        weapons_order = []
        sub_order = []
        for r in recs:
            if r["weapon_name"] not in weapons_order:
                weapons_order.append(r["weapon_name"])
            if r["subfamily"] not in sub_order:
                sub_order.append(r["subfamily"])
        first = recs[0]
        plan_ids = sorted({r["plan_id"] for r in recs if r["plan_id"]})
        raw_id = f"{first['slot_key']} / {first['opt_id']}" + (f"\n图纸: {' / '.join(plan_ids)}" if plan_ids else "")
        source_files = sorted({r["source"] for r in recs})
        master_rows.append({
            "family": first["family"], "sub": "/".join(sub_order),
            "weapons": f"{'、'.join(weapons_order)}（{len(weapons_order)} 把）",
            "weapon_count": len(weapons_order), "weapon_list": "、".join(weapons_order),
            "slot_label": first["slot_label"], "opt_id": first["opt_id"], "name": first["name"],
            "tier": first["tier"], "unlock": first["unlock"], "effects": first["effects_text"],
            "specials": first["specials_text"], "stats": first["stats_text"], "desc": first["desc_text"],
            "raw_id": raw_id, "source": " + ".join(source_files),
        })

    # ---- Scope classification: 1 weapon = exclusive, >=2 weapons = shared/general
    for r in master_rows:
        wc = int(r.get("weapon_count") or 1)
        r["weapon_count"] = wc
        r["scope_type"] = "专属改造" if wc <= 1 else "通用改造"

    # Per-weapon scope map: the same option id (e.g. ext_mag) can have both a shared
    # variant and a single-weapon variant, so resolve install rows by actual weapon membership.
    scope_sets = collections.defaultdict(set)
    for r in master_rows:
        for wn in parse_weapon_members(r["weapons"], r["family"]):
            scope_sets[(r["family"], r["slot_label"], r["opt_id"], wn)].add(r["scope_type"])

    def resolve_scope(family, slot, opt_id, weapon_name):
        found = scope_sets.get((family, slot, opt_id, weapon_name))
        if found and len(found) == 1:
            return next(iter(found))
        if found:
            return "通用改造" if "通用改造" in found else next(iter(found))
        return "专属改造"

    # ---- Unified install rows
    install_rows = []
    for r in gun_wb_install:
        wid = "" if r["weapon_name"] not in gun_names else gun_name_to_id.get(r["weapon_name"], "")
        scope_type = resolve_scope("枪械", r["slot"], r["opt_id"], r["weapon_name"])
        install_rows.append({
            "family": "枪械", "sub": r["weapon_class"], "weapon_id": wid, "weapon_name": r["weapon_name"],
            "slot": r["slot"], "opt_id": r["opt_id"], "name": r["name"],
            "is_default": r["is_default"], "tier": r["tier"], "unlock": r["unlock"],
            "effects": r["effects"], "specials": r["specials"], "stats": r["stats"],
            "raw_id": r["raw_id"], "source": f"{gun_src.name} › 分枪械完整清单（{file_stamp(gun_src)}）",
            "scope_type": scope_type,
        })
    for r in non_gun_per_weapon:
        plan_part = f"\n图纸: {r['plan_id']}" if r["plan_id"] else ""
        scope_type = resolve_scope(r["family"], r["slot_label"], r["opt_id"], r["weapon_name"])
        install_rows.append({
            "family": r["family"], "sub": r["subfamily"], "weapon_id": r["weapon_id"],
            "weapon_name": r["weapon_name"], "slot": r["slot_label"], "opt_id": r["opt_id"],
            "name": r["name"], "is_default": r["is_default"], "tier": r["tier"],
            "unlock": r["unlock"], "effects": r["effects_text"], "specials": r["specials_text"],
            "stats": r["stats_text"], "raw_id": f"{r['slot_key']} / {r['opt_id']}{plan_part}",
            "source": r["source"],
            "scope_type": scope_type,
        })

    return {
        "gun_source": gun_src,
        "master": master_rows,
        "install": install_rows,
        "non_gun_per_weapon": non_gun_per_weapon,
        "gun_weapons": gunsmith.get("weapons", []),
    }


MOD_FAMILY_ORDER = {"枪械": 0, "弓": 1, "近战": 2, "战锤": 3, "盾牌": 4, "法杖": 5, "生产工具": 6}
MOD_TIER_ORDER = {"传说级改造": 0, "特殊改造": 1, "普通改造": 2, "原厂默认": 3}
MOD_FAMILY_FILLS = {
    "枪械": "E0F2FE", "弓": "DCFCE7", "近战": "FEF3C7", "战锤": "EDE9FE",
    "盾牌": "E5E7EB", "法杖": "FCE7F3", "生产工具": "E0E7FF",
}
MOD_SCOPE_BADGE = {"专属改造": ("DBEAFE", "1E40AF"), "通用改造": ("DCFCE7", "166534")}


def _mod_weapon_core(weapon_list: str) -> str:
    text = str(weapon_list or "").strip()
    for sep in ("：", ":"):
        if sep in text:
            return text.split(sep)[-1].strip()
    return text


def group_modification_blocks(master):
    """Group deduplicated master rows into exclusive weapon blocks and shared weapon-combination blocks."""
    groups = collections.OrderedDict()
    for r in master:
        wc = int(r.get("weapon_count") or 1)
        scope = r.get("scope_type") or ("专属改造" if wc <= 1 else "通用改造")
        if scope == "专属改造":
            key = (scope, r["family"], _mod_weapon_core(r["weapon_list"]))
        else:
            key = (scope, r["family"], wc, r["weapon_list"])
        groups.setdefault(key, []).append(r)

    blocks = []
    for _, rows in groups.items():
        first = rows[0]
        wc = int(first.get("weapon_count") or 1)
        scope = first.get("scope_type") or ("专属改造" if wc <= 1 else "通用改造")
        family = first["family"]
        subs = list(dict.fromkeys(r["sub"] for r in rows))
        if scope == "专属改造":
            core = _mod_weapon_core(first["weapon_list"])
            weapon_display = f"{' / '.join(subs)}（1 把）：{core}" if family == "枪械" else core
            sort_key = (0, MOD_FAMILY_ORDER.get(family, 9), core.lower(), weapon_display)
        else:
            displays = list(dict.fromkeys(r["weapon_list"] for r in rows))
            weapon_display = "\n".join(displays)
            sort_key = (1, MOD_FAMILY_ORDER.get(family, 9), wc, weapon_display)
        sorted_rows = sorted(
            rows,
            key=lambda r: (MOD_TIER_ORDER.get(r["tier"], 9), str(r["slot_label"]), str(r["name"]), str(r["opt_id"])),
        )
        blocks.append({
            "scope": scope, "family": family, "sub": " / ".join(subs), "weapon_count": wc,
            "weapon_display": weapon_display, "rows": sorted_rows, "sort_key": sort_key,
        })
    blocks.sort(key=lambda b: b["sort_key"])
    return blocks


def build_modification_sheets(wb, mod):
    blocks = group_modification_blocks(mod["master"])
    exclusive_blocks = [b for b in blocks if b["scope"] == "专属改造"]
    general_blocks = [b for b in blocks if b["scope"] == "通用改造"]
    exclusive_count = sum(len(b["rows"]) for b in exclusive_blocks)
    general_count = sum(len(b["rows"]) for b in general_blocks)
    flat_ordered = [r for b in blocks for r in b["rows"]]
    if len(flat_ordered) != len(mod["master"]):
        raise ValueError(f"Modification block grouping mismatch: {len(flat_ordered)} vs {len(mod['master'])}")

    # ------------------------------------------------------------------ 02 grouped merged view
    headers = [
        "序号", "改造归属", "大品类", "子类 / 武器类型", "改造槽位", "改造件ID", "改造件名称",
        "适用武器数", "适用武器", "品阶", "解锁与魂费", "常驻属性修正（effects）",
        "特殊效果 / 机制特效（special_effects）", "底层数值参数（stats）", "外观与装配说明",
        "内部ID / 设计图ID", "数据来源",
    ]
    widths = [6, 12, 9, 24, 14, 26, 25, 10, 38, 12, 30, 34, 58, 40, 40, 30, 42]
    ncols = len(headers)
    data_font = Font(name=FONT_FAMILY, size=9.5, color="1E293B")

    ws = wb.create_sheet("02 改造件总表")
    setup_sheet(ws, "mod", widths, freeze="E5")
    banner(
        ws,
        "02 装备-改造件总表 · 专属 / 通用分区（按武器或武器组合分组合并）",
        f"专属改造（仅 1 件武器可用）{exclusive_count} 条 / {len(exclusive_blocks)} 个武器分块；通用改造（≥2 件武器共用）{general_count} 条 / {len(general_blocks)} 个武器组合分块；合计 {len(flat_ordered)} 条去重词条。"
        f"合并视图（无 Excel 筛选，逐条筛选/排序请用 02C 改造件平表）｜枪械来源：{mod['gun_source'].name}（{file_stamp(mod['gun_source'])}）；其他 6 大品类来源：Content/ColdSteelData 18 份改造目录 JSON。",
        ncols, "mod",
    )
    ws.row_dimensions[2].height = 36

    def put_header(row_idx):
        for cidx, h in enumerate(headers, 1):
            cell = ws.cell(row_idx, cidx, h)
            cell.font = Font(name=FONT_FAMILY, size=9.5, bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor=ACCENT["mod"])
            cell.border = THIN_BORDER
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        ws.row_dimensions[row_idx].height = 42

    def put_section(row_idx, text, fill_color):
        ws.merge_cells(start_row=row_idx, start_column=1, end_row=row_idx, end_column=ncols)
        cell = ws.cell(row_idx, 1, text)
        cell.font = Font(name=FONT_FAMILY, size=11.5, bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor=fill_color)
        cell.alignment = Alignment(horizontal="left", vertical="center", indent=1)
        for cidx in range(1, ncols + 1):
            ws.cell(row_idx, cidx).fill = PatternFill("solid", fgColor=fill_color)
            ws.cell(row_idx, cidx).border = THIN_BORDER
        ws.row_dimensions[row_idx].height = 29

    render_state = {"seq": 0, "row": 3}

    def render_section(section_blocks, title, section_fill, row_fills, id_fills, medium_color):
        put_section(render_state["row"], title, section_fill)
        render_state["row"] += 1
        put_header(render_state["row"])
        render_state["row"] += 1
        med = Side(style="medium", color=medium_color)
        identity_cols = (2, 3, 4, 8, 9)  # 改造归属 / 大品类 / 子类 / 适用武器数 / 适用武器

        for bi, block in enumerate(section_blocks):
            block_rows = block["rows"]
            n = len(block_rows)
            start_row = render_state["row"]
            end_row = start_row + n - 1
            row_fill = row_fills[bi % 2]
            id_fill = id_fills[bi % 2]
            identity = {
                2: block["scope"], 3: block["family"], 4: block["sub"],
                8: block["weapon_count"], 9: block["weapon_display"],
            }
            for off, r in enumerate(block_rows):
                render_state["seq"] += 1
                rr = start_row + off
                row_values = [
                    render_state["seq"], block["scope"], block["family"], block["sub"],
                    r["slot_label"], r["opt_id"], r["name"], block["weapon_count"], r["weapon_list"],
                    r["tier"], r["unlock"], r["effects"], r["specials"], r["stats"],
                    r["desc"], r["raw_id"], r["source"],
                ]
                max_lines = 1
                for cidx, val in enumerate(row_values, 1):
                    is_identity = cidx in identity
                    cell_val = (identity[cidx] if off == 0 else None) if is_identity else val
                    cell = ws.cell(rr, cidx, clean_cell(cell_val) if cell_val is not None else None)
                    cell.font = data_font
                    if is_identity:
                        cell.fill = PatternFill("solid", fgColor=id_fill)
                        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
                    else:
                        if isinstance(cell_val, str) and cell_val:
                            max_lines = max(max_lines, text_line_count(clean_cell(cell_val), widths[cidx - 1]))
                        cell.fill = PatternFill("solid", fgColor=row_fill)
                        center = cidx in (1, 5, 10) or isinstance(val, (int, float))
                        cell.alignment = Alignment(
                            horizontal="center" if center else "left",
                            vertical="center" if cidx in (1, 5, 10) else "top",
                            wrap_text=True,
                        )
                        if cidx == 10:
                            tier_style(cell, cell_val)
                    cell.border = Border(
                        left=med if cidx == 1 else THIN,
                        right=med if cidx == ncols else THIN,
                        top=med if rr == start_row else THIN,
                        bottom=med if rr == end_row else THIN,
                    )
                ws.row_dimensions[rr].height = max(22, min(320, max_lines * 13.2 + 5))

            merged_lines = max(
                text_line_count(block["scope"], widths[1]),
                text_line_count(block["family"], widths[2]),
                text_line_count(block["sub"], widths[3]),
                text_line_count(str(block["weapon_count"]), widths[7]),
                text_line_count(block["weapon_display"], widths[8]),
            )
            required_height = merged_lines * 13.2 + 12
            current_height = sum(ws.row_dimensions[rr].height for rr in range(start_row, end_row + 1))
            if current_height < required_height:
                ws.row_dimensions[start_row].height += required_height - current_height

            if n > 1:
                for cidx in identity_cols:
                    ws.merge_cells(start_row=start_row, start_column=cidx, end_row=end_row, end_column=cidx)
            bg, fg = MOD_SCOPE_BADGE.get(block["scope"], ("E5E7EB", "374151"))
            badge_fill(ws.cell(start_row, 2), bg, fg)
            badge_fill(ws.cell(start_row, 3), MOD_FAMILY_FILLS.get(block["family"], "F1F5F9"), "1E293B")
            ws.cell(start_row, 4).font = Font(name=FONT_FAMILY, size=9.5, bold=True, color="1E293B")
            ws.cell(start_row, 8).font = Font(name=FONT_FAMILY, size=11, bold=True, color=ACCENT["mod"])
            ws.cell(start_row, 8).number_format = "#,##0"
            ws.cell(start_row, 9).font = Font(name=FONT_FAMILY, size=9.5, bold=(block["scope"] == "专属改造"), color="1E293B")
            render_state["row"] = end_row + 1

    render_section(
        exclusive_blocks,
        f"一、专属改造（仅 1 件武器可用） · {exclusive_count} 条词条 / {len(exclusive_blocks)} 个武器分块",
        "1F4E79", ["FFFFFF", "F4F8FC"], ["DCE9F7", "CFE0F2"], "8FAFC9",
    )
    render_section(
        general_blocks,
        f"二、通用改造（≥2 件武器共用） · {general_count} 条词条 / {len(general_blocks)} 个武器组合分块",
        "2F6B4F", ["FFFFFF", "F3FAF5"], ["D8EEE1", "C7E5D3"], "8CBFA4",
    )
    ws.sheet_view.selection[0].activeCell = "A1"
    ws.sheet_view.selection[0].sqref = "A1"

    # ------------------------------------------------------------------ 02A install list (flat Table)
    iheaders = [
        "序号", "改造归属", "大品类", "子类 / 武器类型", "武器ID", "武器名称", "改造槽位", "选项ID", "改造件名称",
        "是否原厂默认", "品阶", "解锁与魂费", "常驻属性修正（effects）", "特殊效果 / 机制特效（special_effects）",
        "底层数值参数（stats）", "内部ID / 图纸ID", "数据来源",
    ]
    iwidths = [6, 11, 9, 24, 22, 20, 14, 26, 25, 10, 12, 30, 34, 58, 40, 30, 42]

    def style_install(ws_, cell, r, c, val):
        if c == 11:
            tier_style(cell, val)
        elif c == 10:
            if str(val) == "是":
                badge_fill(cell, "DCFCE7", "166534")
        elif c == 2:
            bg, fg = MOD_SCOPE_BADGE.get(str(val), ("E5E7EB", "374151"))
            badge_fill(cell, bg, fg)
        elif c == 3:
            badge_fill(cell, MOD_FAMILY_FILLS.get(str(val), "F1F5F9"), "1E293B")

    scope_order = {"专属改造": 0, "通用改造": 1}
    sorted_install = sorted(
        enumerate(mod["install"]),
        key=lambda it: (
            MOD_FAMILY_ORDER.get(it[1]["family"], 9), scope_order.get(it[1]["scope_type"], 9),
            str(it[1]["weapon_name"]), str(it[1]["slot"]),
            MOD_TIER_ORDER.get(it[1]["tier"], 9), str(it[1]["name"]), it[0],
        ),
    )
    irows = []
    for idx, (_, r) in enumerate(sorted_install, 1):
        irows.append([
            idx, r["scope_type"], r["family"], r["sub"], r["weapon_id"] or "—", r["weapon_name"],
            r["slot"], r["opt_id"], r["name"], r["is_default"], r["tier"], r["unlock"],
            r["effects"], r["specials"], r["stats"], r["raw_id"], r["source"],
        ])
    gun_install_count = sum(1 for r in mod["install"] if r["family"] == "枪械")
    excl_install_count = sum(1 for r in mod["install"] if r["scope_type"] == "专属改造")
    gen_install_count = sum(1 for r in mod["install"] if r["scope_type"] == "通用改造")
    write_table_sheet(
        wb, "02A 分武器可装清单", "mod",
        "02A 分武器完整可装改造清单 · 逐武器逐槽展开（标注专属 / 通用）",
        f"共 {len(irows)} 条武器-改造件可装组合（专属改造 {excl_install_count} 条 + 通用改造 {gen_install_count} 条；枪械 {gun_install_count} 条 + 其他品类 {len(irows) - gun_install_count} 条）。"
        "筛选「改造归属」区分专属/通用，筛选「武器名称」查看单件武器全部槽位，筛选「是否原厂默认」区分原厂自带项。",
        iheaders, irows, iwidths, "TblModInstalls", style_cell=style_install,
        center_cols={1, 2, 3, 10, 11}, row_height_cap=320, freeze="F4",
    )

    # ------------------------------------------------------------------ 02B statistics
    ws = wb.create_sheet("02B 改造件统计")
    setup_sheet(ws, "mod", [16, 12, 12, 12, 12, 10, 10, 10, 10, 10, 10, 12], freeze=None)
    banner(
        ws, "02B 改造件统计 · 归属 / 品类 / 品阶 / 武器覆盖",
        "基于 02 / 02A / 02C 实时汇总（静态快照）；右侧为柱状图。归属口径：仅 1 件武器可用 = 专属改造，≥2 件武器共用 = 通用改造。",
        12, "mod",
    )
    fams = ["枪械", "弓", "近战", "战锤", "盾牌", "法杖", "生产工具"]
    tbl_header_font = Font(name=FONT_FAMILY, size=9.5, bold=True, color="FFFFFF")
    tbl_fill = PatternFill("solid", fgColor=ACCENT["mod"])

    def write_stat_table(start_row, title, table_headers, data_rows, total_values=None):
        ws.cell(start_row, 1, title).font = Font(name=FONT_FAMILY, size=11, bold=True, color=ACCENT["mod"])
        hdr_row = start_row + 1
        for cidx, h in enumerate(table_headers, 1):
            cell = ws.cell(hdr_row, cidx, h)
            cell.font = tbl_header_font
            cell.fill = tbl_fill
            cell.border = THIN_BORDER
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        ws.row_dimensions[hdr_row].height = 32
        for ri, vals in enumerate(data_rows):
            row_idx = hdr_row + 1 + ri
            ws.row_dimensions[row_idx].height = 32
            for cidx, val in enumerate(vals, 1):
                cell = ws.cell(row_idx, cidx, val)
                cell.font = Font(name=FONT_FAMILY, size=9.5)
                cell.border = THIN_BORDER
                cell.alignment = Alignment(horizontal="center" if cidx > 1 else "left", vertical="center", wrap_text=True)
                if cidx > 1 and isinstance(val, (int, float)):
                    cell.number_format = "#,##0"
        out_row = hdr_row + len(data_rows)
        if total_values is not None:
            out_row += 1
            ws.row_dimensions[out_row].height = 24
            for cidx, val in enumerate(total_values, 1):
                cell = ws.cell(out_row, cidx, val)
                cell.font = Font(name=FONT_FAMILY, size=9.5, bold=True)
                cell.fill = PatternFill("solid", fgColor="DCE6F1")
                cell.border = THIN_BORDER
                cell.alignment = Alignment(horizontal="center" if cidx > 1 else "left", vertical="center", wrap_text=True)
                if cidx > 1 and isinstance(val, (int, float)):
                    cell.number_format = "#,##0"
        return out_row

    # Table 1: category summary
    headers1 = [
        "大品类", "去重词条数", "专属改造", "通用改造", "可装组合数", "涉及武器数", "槽位数",
        "传说级", "特殊改造", "普通改造", "原厂默认", "含特殊机制",
    ]
    data1 = []
    for fam in fams:
        fr_master = [r for r in mod["master"] if r["family"] == fam]
        fr_install = [r for r in mod["install"] if r["family"] == fam]
        data1.append([
            fam, len(fr_master),
            sum(1 for r in fr_master if r["scope_type"] == "专属改造"),
            sum(1 for r in fr_master if r["scope_type"] == "通用改造"),
            len(fr_install), len({r["weapon_name"] for r in fr_install}), len({r["slot"] for r in fr_install}),
            sum(1 for r in fr_master if r["tier"] == "传说级改造"),
            sum(1 for r in fr_master if r["tier"] == "特殊改造"),
            sum(1 for r in fr_master if r["tier"] == "普通改造"),
            sum(1 for r in fr_master if r["tier"] == "原厂默认"),
            sum(1 for r in fr_master if ("—" not in r["specials"] and r["specials"])),
        ])
    total1 = [
        "合计", len(mod["master"]), exclusive_count, general_count, len(mod["install"]),
        len({(r["family"], r["weapon_name"]) for r in mod["install"]}),
        len({(r["family"], r["slot"]) for r in mod["install"]}),
        sum(1 for r in mod["master"] if r["tier"] == "传说级改造"),
        sum(1 for r in mod["master"] if r["tier"] == "特殊改造"),
        sum(1 for r in mod["master"] if r["tier"] == "普通改造"),
        sum(1 for r in mod["master"] if r["tier"] == "原厂默认"),
        sum(1 for r in mod["master"] if ("—" not in r["specials"] and r["specials"])),
    ]
    total_row = write_stat_table(4, "一、按大品类统计（去重词条 + 专属/通用拆分）", headers1, data1, total1)

    # Table 2: category x scope / tier
    row2 = total_row + 3
    h2 = ["大品类", "专属改造", "通用改造", "传说级改造", "特殊改造", "普通改造", "原厂默认", "合计"]
    data2 = []
    for fam in fams:
        fr_master = [r for r in mod["master"] if r["family"] == fam]
        data2.append([
            fam,
            sum(1 for r in fr_master if r["scope_type"] == "专属改造"),
            sum(1 for r in fr_master if r["scope_type"] == "通用改造"),
            sum(1 for r in fr_master if r["tier"] == "传说级改造"),
            sum(1 for r in fr_master if r["tier"] == "特殊改造"),
            sum(1 for r in fr_master if r["tier"] == "普通改造"),
            sum(1 for r in fr_master if r["tier"] == "原厂默认"), len(fr_master),
        ])
    total2 = [
        "合计", exclusive_count, general_count,
        sum(1 for r in mod["master"] if r["tier"] == "传说级改造"),
        sum(1 for r in mod["master"] if r["tier"] == "特殊改造"),
        sum(1 for r in mod["master"] if r["tier"] == "普通改造"),
        sum(1 for r in mod["master"] if r["tier"] == "原厂默认"), len(mod["master"]),
    ]
    end2 = write_stat_table(row2, "二、品类 × 归属 / 品阶分布（去重词条）", h2, data2, total2)

    # Table 3: scope summary
    row3 = end2 + 3
    h3 = ["改造归属", "判定规则", "去重词条数", "可装组合数", "分块数"]
    data3 = [
        ["专属改造", "仅 1 件武器可用", exclusive_count, excl_install_count, len(exclusive_blocks)],
        ["通用改造", "≥2 件武器共用", general_count, gen_install_count, len(general_blocks)],
    ]
    total3 = ["合计", "—", len(mod["master"]), len(mod["install"]), len(blocks)]
    write_stat_table(row3, "三、改造归属汇总（专属 vs 通用）", h3, data3, total3)

    add_bar_chart(ws, "各大品类改造词条 / 可装组合", 1, 2, 5, total_row - 1, "N4", width=15, height=8.5)
    add_bar_chart(ws, "各大品类可装组合数", 1, 5, 5, total_row - 1, "N24", width=15, height=8.5)

    # ------------------------------------------------------------------ 02C flat filterable table (all fields)
    fheaders = [
        "序号", "改造归属", "大品类", "子类 / 武器类型", "适用武器数", "适用武器", "改造槽位",
        "改造件ID", "改造件名称", "品阶", "解锁与魂费", "常驻属性修正（effects）",
        "特殊效果 / 机制特效（special_effects）", "底层数值参数（stats）", "外观与装配说明",
        "内部ID / 设计图ID", "数据来源",
    ]
    fwidths = [6, 11, 9, 24, 10, 38, 14, 26, 25, 12, 30, 34, 58, 40, 40, 30, 42]

    def style_flat(ws_, cell, r, c, val):
        if c == 10:
            tier_style(cell, val)
        elif c == 2:
            bg, fg = MOD_SCOPE_BADGE.get(str(val), ("E5E7EB", "374151"))
            badge_fill(cell, bg, fg)
        elif c == 3:
            badge_fill(cell, MOD_FAMILY_FILLS.get(str(val), "F1F5F9"), "1E293B")

    frows = []
    for idx, r in enumerate(flat_ordered, 1):
        frows.append([
            idx, r["scope_type"], r["family"], r["sub"], r["weapon_count"], r["weapon_list"],
            r["slot_label"], r["opt_id"], r["name"], r["tier"], r["unlock"], r["effects"],
            r["specials"], r["stats"], r["desc"], r["raw_id"], r["source"],
        ])
    write_table_sheet(
        wb, "02C 改造件平表（可筛选）", "mod",
        f"02C 改造件平表（可筛选）· {len(frows)} 条全字段（专属 {exclusive_count} / 通用 {general_count}）",
        "与 02 合并视图同源同序、无合并单元格；启用 Excel 表格筛选/排序，供检索、排序、透视与复制。"
        "改造归属：仅 1 件武器可用 = 专属改造，≥2 件武器共用 = 通用改造。",
        fheaders, frows, fwidths, "TblModsFlat", style_cell=style_flat,
        center_cols={1, 2, 3, 5, 10}, row_height_cap=320, freeze="E4",
    )


# --------------------------------------------------------------------------- 3. Enchantments
RESTRICT_CN = dict(term_rows("FPS_ENCHANT_TARGET"))
SLOT_CN = {"prefix": "前缀", "suffix": "后缀"}
TIER_HEADERS = ["稀有度", "稀有度档位", "稀有度键"]

# Parameter label and unit convention. Preserve effects values in the raw
# column even where two mechanics store the same concept on different scales.
PARAMETERS = {
    "bloodWolf": ("血狼", "flag"),
    "bloodWolfPhysicalBonus": ("物理伤害", "bonus"),
    "frostHawk": ("霜鸦", "flag"),
    "frostHawkCriticalChanceAdd": ("暴击率", "whole_percent"),
    "azureDragonClaw": ("苍龙", "flag"),
    "azureDragonHitsToSummon": ("激活所需命中次数", "次"),
    "azureDragonActiveSeconds": ("苍龙持续时间", "s"),
    "azureDragonReachMultiplier": ("最大攻击距离", "mult"),
    "azureDragonPhysicalMultiplier": ("物理伤害", "mult"),
    "azureDragonMagicAttackScale": ("魔法攻击力系数", "ratio"),
    "dealerPoker": ("庄家", "flag"),
    "dealerHighCard": ("高牌伤害", "mult"),
    "dealerPair": ("一对伤害", "mult"),
    "dealerTwoPair": ("两对伤害", "mult"),
    "dealerThree": ("三条伤害", "mult"),
    "dealerStraight": ("顺子伤害", "mult"),
    "dealerFlush": ("同花伤害", "mult"),
    "dealerFullHouse": ("葫芦伤害", "mult"),
    "dealerFour": ("四条伤害", "mult"),
    "dealerStraightFlush": ("同花顺伤害", "mult"),
    "wis": ("精神", "add"),
    "str": ("力量", "add"),
    "calmFirearm": ("冷静的", "flag"),
    "composureStabilityPerStack": ("每层枪械稳定性", "bonus"),
    "composureRecoilReductionPerStack": ("每层后坐力", "reduction"),
    "composureSeconds": ("沉着冷静持续时间", "s"),
    "composureMaxStacks": ("沉着冷静上限", "层"),
    "heavyChargeSpeedBonus": ("近战重击蓄力速度", "bonus"),
    "bowDrawSpeedBonus": ("拉弓速度", "bonus"),
    "berserkMelee": ("狂暴的", "flag"),
    "berserkSpeedPerStack": ("每层攻击速度", "bonus"),
    "berserkDecaySeconds": ("狂暴衰减间隔", "s"),
    "berserkMaxStacks": ("狂暴上限", "层"),
    "cowboyReload": ("牛仔", "flag"),
    "riftSlash": ("裂空", "flag"),
    "riftSlashRangeM": ("剑气射程", "m"),
    "riftSlashDamageScale": ("剑气伤害继承比例", "ratio"),
    "riftSlashSpeedM": ("剑气飞行速度", "m/s"),
    "piercingBonus": ("穿透目标", "add"),
    "poisonOnHit": ("命中中毒", "flag"),
    "poisonStacks": ("每次命中施加中毒", "层"),
    "damagePercent": ("武器伤害", "bonus"),
    "attackIntervalMul": ("攻击间隔", "mult"),
    "critRate": ("暴击率", "bonus"),
    "meleeAttackSpeedBonus": ("攻击速度", "bonus"),
    "firearmReloadSpeedBonus": ("换弹速度", "bonus"),
    "moveSpeedPercent": ("移动速度", "bonus"),
    "effectiveRangeBonus": ("有效射程", "bonus"),
    "equippedSpellCooldownPercent": ("魔法技能冷却", "bonus"),
    "enhancedFormulaMultiplier": ("强化公式系数", "mult"),
    "turboRampStartMul": ("初始射击间隔", "mult"),
    "turboRampPeakMul": ("峰值射速下的射击间隔", "mult"),
    "turboRampSeconds": ("加速时间", "s"),
    "convergenceShot": ("汇聚", "flag"),
    "convergenceDamageScale": ("整匣伤害继承比例", "ratio"),
    "bigBlind": ("大盲注", "flag"),
    "wagerCriticalBonusPerStack": ("每层暴击伤害", "bonus"),
    "wagerSeconds": ("赌注持续时间", "s"),
    "wagerMaxStacks": ("赌注上限", "层"),
    "shatterBullet": ("碎裂子弹", "flag"),
    "shatterRadiusM": ("弹射半径", "m"),
    "shatterDamageScale": ("弹射伤害继承比例", "ratio"),
    "electrifiedMelee": ("感电的", "flag"),
    "electrifiedRadiusM": ("放电半径", "m"),
    "electrifiedMinLevel": ("闪电最低等级", "级"),
}


def parameter_display(key, raw):
    """Return the native Excel value, Excel format and human-readable value."""
    _, unit = PARAMETERS.get(key, (key, "raw"))
    if isinstance(raw, bool):
        text = "启用" if raw else "关闭"
        return text, "General", text
    if not isinstance(raw, (int, float)) or unit == "raw":
        return raw, "General", str(raw)
    if key == "enhancedFormulaMultiplier":
        return raw, '"×"0.00', f"×{raw:.2f}"
    value = raw / 100 if unit == "whole_percent" else -raw if unit == "reduction" else raw
    percent = unit in {"bonus", "whole_percent", "reduction", "ratio"}
    magnitude = round(value * 100 if percent else value, 8)
    signed = unit in {"bonus", "whole_percent", "reduction", "add"}
    prefix = "+" if signed and value > 0 else "×" if unit == "mult" else ""
    suffix = "%" if percent else "" if unit in {"mult", "add"} else " " + unit
    decimals = f"{abs(magnitude):.8f}".rstrip("0").partition(".")[2]
    fmt = "0" + ("." + "0" * len(decimals) if decimals else "")
    fmt += "%" if percent else f'"{suffix}"' if suffix else ""
    if signed:
        fmt = f'"+"{fmt};"-"{fmt};{fmt}'
    elif unit == "mult":
        fmt = '"×"' + fmt
    return value, fmt, f"{prefix}{magnitude:g}{suffix}"


def parameter_line(row):
    key, raw, kind, label = row[3:7]
    display = parameter_display(key, raw)[2]
    source = json.dumps(raw) if isinstance(raw, bool) else f"{raw:g}" if isinstance(raw, (float, int)) else raw
    return f"【{label} {display}】{key} = {source}（{kind}）"


def field_camp_prices():
    """The UE runtime, repair tree and workbook share one explicit price per site."""
    s = OUTPOST_HEADER.with_name("VillageOutpostRepairs.h").read_text(encoding="utf-8-sig")
    names = dict(re.findall(r'case EOutpost::(\w+):\s*return TEXT\("([^"]+)"\)',
                            OUTPOST_HEADER.read_text(encoding="utf-8-sig").split("inline const TCHAR* OutpostDisplayName(", 1)[1].split("inline const TCHAR* TrackTitle(", 1)[0]))
    prices = re.findall(r'\{\s*EOutpost::(\w+),\s*TEXT\("(\w+)"\),\s*(\d+),\s*(\d+),\s*(\d+)\s*\}', s)
    if len(prices) != len(names) or {p[0] for p in prices} != set(names) or len({p[1] for p in prices}) != len(prices):
        raise ValueError("营地名称与修复报价不匹配")
    for site, plan, strips, stone, souls in prices:
        branch = ("生产" if site in ("LumberMill", "Quarry", "IronMine") else
                  "奥术" if site in ("Observatory", "WitchHut") else "生活")
        yield (names[site], "高级产出" if int(souls) else "基础产出", int(strips), int(stone), int(souls), branch)



def field_camp_rows():
    """Combine the repair routes with the live roster and village upgrade labels."""
    source = OUTPOST_HEADER.read_text(encoding="utf-8-sig")
    tasks = PROJECT_ROOT / "Source/FPSGAME/Tasks"
    roster = (tasks / "OutpostWildlifeRoster.h").read_text(encoding="utf-8-sig")
    mine = (tasks / "IronMineQuestTypes.h").read_text(encoding="utf-8-sig")
    tower = (tasks / "ScientistRescueQuestTypes.h").read_text(encoding="utf-8-sig")

    def count(text, key):
        return int(re.search(r"\b" + key + r"\s*=\s*(\d+)\s*;", text)[1])

    names = dict(re.findall(r'case EOutpost::(\w+):\s*return TEXT\("([^"]+)"\)',
                            source.split("inline const TCHAR* OutpostDisplayName(", 1)[1].split("inline const TCHAR* TrackTitle(", 1)[0]))
    titles = dict(re.findall(r'case (\w+):\s*return TEXT\("([^"]+)"\)',
                             source.split("inline const TCHAR* TrackTitle(", 1)[1].split("inline const TCHAR* TrackCategory(", 1)[0]))
    wildlife = f"森林狼 ×{count(roster, 'WolfCount')}、精英灰熊 ×{count(roster, 'BearCount')}"
    iron = f"巫婆 ×{count(mine, 'WitchCount')}、感染犬 ×{count(mine, 'DogCount')}、手脑 ×{count(mine, 'HandBrainCount')}"
    cabin = "、".join(f"{label} ×{quantity}" for label, quantity, _ in fishing_cabin_roster().values())
    lodge = "、".join(f"{label} ×{quantity}" for label, quantity, _ in hunter_lodge_roster().values())
    sulfur = "、".join(f"{label} ×{quantity}" for label, quantity, _ in sulfur_mine_roster().values())
    workshop = "、".join(f"{label} ×{quantity}" for label, quantity, _ in steam_workshop_roster().values())
    observatory = f"广场手脑 ×{count(tower, 'HandBrainCount')}、巨手 ×{count(tower, 'FleshHandCount')}，二楼巫婆 ×1"
    rows = [
        ("LumberMill", "酒馆，主线第一章任务五或提前探索", wildlife, "修女汇报 → 生产", "交付建材后通车，推进主线，满足狩猎小屋和女巫小屋的伐木场前置", (0,1,2,3)),
        ("Quarry", "酒馆，修复城墙后可接委托", wildlife, "修女汇报 → 生产", "允许提前清剿。正式修复后开放白崖深窟", (4,5,6,7)),
        ("IronMine", "酒馆，修复城墙后可接委托", iron, "修女汇报 → 生产", "允许提前清剿。正式修复后恢复矿脉和运铁马车", (16,18,17,19,"CastingTrack")),
        ("SulfurMine", "酒馆，清除七个驻守目标", sulfur, "生活 → 交付修复",
         "全员离开中心 37 米范围。修复后满足蒸汽工坊的矿场前置", (33,34,35,36)),
        ("HunterLodge", "酒馆、林道伐木场，清除四个驻守目标", lodge, "生活 → 交付修复",
         "全员离开高台院落。猎获从下一班运木车开始配送", (20,21,22,23)),
        ("WitchHut", "酒馆、魔法商店、伐木场，完成营救魔法师", "击杀山林毒巫，解救师徒，回修女处汇报", "奥术 → 交付占领", "允许提前救人，正式占领后派驻研究员", (8,9,10,11)),
        ("Observatory", "酒馆，解救科学家。常规委托由魔法商店二楼精灵大法师提供", observatory, "三楼救人 → 奥术", "允许提前清剿开门。正式修复后开启研究与收益", (12,13,14,15)),
        ("FishingCabin", "酒馆，清除七个驻守目标", cabin, "生活 → 交付修复",
         "全员离开中心 23 米范围。无需伐木场。渔夫每日 18:00 交付", (24,25,26,27)),
        ("SteamWorkshop", "酒馆、硫磺矿场，清除九个驻守目标", workshop, "生活 → 交付修复",
         "全员离开中心 22 米范围。工头援军不计，铁矿场未通车时由运硫车代送", (28,29,30,31)),
    ]
    for key, trigger, target, finish, note, ids in rows:
        yield (names[key], trigger, target, finish, note, "、".join(titles[str(i)] for i in ids))



def iron_casting_rules():
    """Mine upgrade cost rows, recipe and rescue percentage from the active C++ definitions."""
    source = OUTPOST_HEADER.read_text(encoding="utf-8-sig")

    def number(key):
        match = re.search(r"\b" + key + r"\s*=\s*(\d+)\s*;", source)
        if not match:
            raise ValueError(f"未找到铸造参数 {key}")
        return int(match[1])

    output = re.search(r'\bCastingOutput\s*=\s*TEXT\("([^"]+)"\)', source)
    pricing = source.split("constexpr FUpgradeCost UpgradeCost(", 1)[1].split("case CastingTrack:", 1)[1]
    table = re.search(r"FUpgradeCost\s+T\[5\]\s*=\s*\{(.*?)\};", pricing, re.S)
    costs = [tuple(map(int, row)) for row in re.findall(r"\{\s*(\d+),\s*(\d+),\s*(\d+)\s*\}", table[1])]
    if not output or len(costs) != 5:
        raise ValueError("无法读取赤岭铁矿场合金坯铸造表")
    return dict(costs=costs, output=output[1], iron=number("CastingIron"),
                copper=number("CastingCopper"), rescue=number("EmergencyRescuePercent"))



def boss_vault_rules():
    """Read the two mine profiles and three maze profiles from the gameplay definitions."""
    source = R12_HEADER.read_text(encoding="utf-8-sig")
    rows = {}
    for key in ("Standard", "Construct", "Loadbearer", "Rootseer", "HighPriest"):
        match = re.search(r"\bFRewards\s+" + key + r"\s*=\s*\{\s*(\d+)\s*,\s*(\d+)\s*,\s*\{([^}]+)\}", source)
        if not match:
            raise ValueError(f"缺少领主宝箱奖励定义 {key}")
        weights = [int(token.strip()) for token in match[3].split(",")]
        if len(weights) != len(TIERS) or sum(weights) != 100 or min(weights) < 0:
            raise ValueError(f"领主宝箱 {key} 的卷轴概率与稀有度表不匹配")
        rows[key] = (int(match[1]), int(match[2]), [w / 100 for w in weights])

    def constant(name, kind):
        match = re.search(r"\b" + name + r"\s*=\s*([\d.]+)f?;", source)
        if not match:
            raise ValueError(f"缺少领主宝箱奖励参数 {name}")
        return kind(match[1])

    return (rows, constant("BonusPlanChance", float), constant("A762PlanChance", float),
            constant("EbonyCoreCount", int), constant("GoldIngotCount", int))


def reload_rules():
    # Use the same per-point coefficient as the runtime and its attribute tooltip.
    header = RELOAD_HEADER.read_text(encoding="utf-8-sig")
    match = re.search(r"\bDexReloadSpeedPerPoint\s*=\s*([0-9.]+)\s*;", header)
    if not match:
        raise ValueError(f"{RELOAD_HEADER} 缺少 DexReloadSpeedPerPoint")
    hands = json.loads(SKILLS_PATH.read_text(encoding="utf-8-sig"))["dexterousHands"]
    return float(match.group(1)), hands["reloadSpeedPerLevel"]


def load_enchantment_data():
    enh_path = DATA_ROOT / "enhancement.json"
    items_path = DATA_ROOT / "items.json"
    enh = json.loads(enh_path.read_text(encoding="utf-8"))
    items = json.loads(items_path.read_text(encoding="utf-8"))
    scrolls = enh.get("scrolls", [])
    economics = {}
    basic_series = collections.defaultdict(set)
    master_rows = []
    clause_rows = []
    param_rows = []
    for idx, s in enumerate(scrolls, 1):
        sid = clean_text(s.get("id"))
        name = clean_text(s.get("name"))
        slot = clean_text(s.get("slot"))
        restr = clean_text(s.get("restriction"))
        desc = clean_text(s.get("description"))
        dust = s["dust"]
        item_id = clean_text(s.get("item"))
        item = items.get(item_id) if isinstance(items.get(item_id), dict) else {}
        item_name = clean_text(item.get("name")) or "—"
        rarity = clean_text(item.get("rarity"))
        tier = TIER_BY_KEY[rarity]
        # Sale proceeds are a final soul credit. Do not apply the generic 50%
        # resale rule to scrolls or derive either amount from the other.
        proceeds = item["sell_souls"]
        if any(type(n) is not int or n <= 0 for n in (dust, proceeds)):
            raise ValueError(f"{item_id} 的魔法粉尘消耗与出售所得须为正整数")
        if economics.setdefault(tier.key, (proceeds, dust)) != (proceeds, dust):
            raise ValueError(f"{item_id} 的出售所得或魔法粉尘消耗与同稀有度卷轴不一致")
        series = clean_text(s.get("series"))
        if series:
            rank = s["rank"]
            if rank != tier.rank or not name.endswith("（" + "ⅠⅡⅢⅣⅤⅥ"[tier.rank - 1] + "）") or rank in basic_series[series]:
                raise ValueError(f"{sid} 的系列档位、稀有度或罗马数字不一致")
            basic_series[series].add(rank)
        target = RESTRICT_CN[restr]
        affix = SLOT_CN[slot]
        if item.get("scroll_id") != sid or item.get("grade", rarity) != rarity:
            raise ValueError(f"{item_id} 的附魔 ID 或旧版 grade 与当前目录不一致")
        effects = s.get("effects") if isinstance(s.get("effects"), dict) else {}
        # Clauses
        parts = [p.strip(" \n") for p in re.split(r"(?<=。)\s*(?=[^。｜]{1,18}｜)", desc) if p.strip(" \n")]
        if len(parts) <= 1 and desc:
            parts = [p.strip(" ") for p in desc.split("。") if p.strip(" ")]
        for ci, part in enumerate(parts, 1):
            if "｜" in part:
                label, content = part.split("｜", 1)
                label = label.strip(" 。")
                content = content.strip(" ")
            else:
                label, content = "总述", part.strip(" 。")
            content = content.rstrip("。").strip()
            clause_rows.append([
                len(clause_rows) + 1, sid, name, ci, label, content, part.strip(),
                "enhancement.json › scrolls", tier.label, tier.rank, tier.key,
            ])
        # Params
        for k, v in effects.items():
            kind = "布尔值" if isinstance(v, bool) else "数值" if isinstance(v, (int, float)) else "文本"
            param_rows.append([
                len(param_rows) + 1, sid, name, k, v, kind, PARAMETERS.get(k, (k, "raw"))[0],
                "enhancement.json › scrolls[].effects", tier.label, tier.rank, tier.key,
                parameter_display(k, v)[0],
            ])
        core_summary = "；".join(
            f"{k}={('是' if v is True else '否' if v is False else v)}" for k, v in effects.items()
        ) or "—"
        master_rows.append([
            idx, sid, name, affix, target, proceeds,
            dust, tier.label, item_id, item_name,
            len(effects), core_summary, len(parts), desc,
            "enhancement.json + items.json", tier.rank, tier.key, restr, f"{target} · {affix}附魔",
            "基础通用附魔卷轴" if series else "—", series or "—",
        ])

    for series, ranks in basic_series.items():
        if ranks != {tier.rank for tier in TIERS}:
            raise ValueError(f"基础通用附魔卷轴 {series} 的六档不完整")
    top_rows = []
    top_desc = {
        "version": ("规则版本", "附魔/强化数据版本号"),
        "maxWeaponLevel": ("武器最高强化等级", "武器允许的最高强化等级"),
        "maxArmorLevel": ("护甲最高强化等级", "护甲允许的最高强化等级"),
        "baseSouls": ("强化基础灵魂消耗", "强化起点所需灵魂"),
        "soulGrowth": ("灵魂成长倍率", "每级灵魂消耗按 baseSouls × soulGrowth 的当前等级次方计算，向下取整"),
        "stones": ("强化石基础系数", "强化石公式基础常数（原表）"),
        "stoneBase": ("强化石固定项", "强化石 = stoneBase + stonePerLevel × 目标等级"),
        "stonePerLevel": ("强化石每级增量", "每提高 1 级增加的强化石数量"),
        "weaponIncreasePerLevel": ("武器每级强化增幅", "每强化 1 级的增幅比例，0.01 表示 1%"),
    }
    for i, (k, (label, desc_txt)) in enumerate(top_desc.items(), 1):
        top_rows.append([i, k, enh.get(k, "—"), label + "｜" + desc_txt, "enhancement.json"])
    top_rows.append([len(top_rows) + 1, "scrolls.count", len(scrolls), f"附魔卷轴总数（{len(scrolls)} 张）", "enhancement.json"])
    top_rows.append([len(top_rows) + 1, "scrolls.slots", "prefix / suffix", "附魔槽位：前缀 / 后缀", "enhancement.json"])
    dex_rate, hands_rate = reload_rules()
    for key, value, explanation, origin in (
        ("DexReloadSpeedPerPoint", dex_rate, "每点有效敏捷的换弹速度加成。面板敏捷已含技能和装备，只计一次。", RELOAD_HEADER.name),
        ("dexterousHands.reloadSpeedPerLevel", hands_rate, "巧手每级直接提供的换弹加成。技能提供的敏捷另计入面板敏捷。", SKILLS_PATH.name),
        ("reload.speedStacking", "加算", "速度倍率 = 1 + 敏捷、巧手、雷电迅捷、飞盾协战、地牢、装备、套装、盾牌、紫水晶、枪械附魔和工艺的速度增减之和。", "FirearmReloadFactors.h"),
        ("reload.attachmentTiming", "独立耗时系数", "普通与空仓分别先应用枪械配件耗时系数，再除以换弹速度倍率。双持按每把枪分别计算。", "GunsmithSystem.cpp / WeaponStatEvaluation.cpp"),
    ):
        top_rows.append([len(top_rows) + 1, key, value, explanation, origin])
    return {
        "enh_path": enh_path, "items_path": items_path,
        "master": master_rows, "clauses": clause_rows, "params": param_rows, "top": top_rows,
        "scrolls": scrolls, "economics": economics, "reload_rates": (dex_rate, hands_rate),
    }


def _build_enchantment_group_view(wb, sheet_title, title_banner, subtitle, headers, widths, blocks):
    """Grouped merged display view: one enchantment block, one compact effect cell per row."""
    ncols = len(headers)
    ws = wb.create_sheet(sheet_title)
    setup_sheet(ws, "enchant", widths, freeze="G4")
    banner(ws, title_banner, subtitle, ncols, "enchant")

    header_fill = PatternFill("solid", fgColor=ACCENT["enchant"])
    header_font = Font(name=FONT_FAMILY, size=9.5, bold=True, color="FFFFFF")
    for cidx, h in enumerate(headers, 1):
        cell = ws.cell(3, cidx, h)
        cell.font = header_font
        cell.fill = header_fill
        cell.border = THIN_BORDER
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[3].height = 42

    identity_cols = (1, 2, 3, 4, 5, 6)
    row_fills = ["FDFCFF", "F6F2FC"]
    id_fills = ["E9DFF7", "DCCFF0"]
    med = Side(style="medium", color="9B7EC4")
    data_font = Font(name=FONT_FAMILY, size=9.5, color="1E293B")
    row_cursor = 4
    for bi, block in enumerate(blocks):
        items = block["items"]
        n = len(items)
        start_row = row_cursor
        end_row = start_row + n - 1
        row_fill = row_fills[bi % 2]
        id_fill = id_fills[bi % 2]
        for off, item in enumerate(items):
            rr = start_row + off
            values = [
                block["seq"] if off == 0 else None,
                block["sid"] if off == 0 else None,
                block["name"] if off == 0 else None,
                block["slot"] if off == 0 else None,
                block["restrict"] if off == 0 else None,
                block["rarity"] if off == 0 else None,
                item["seq"], item["effect"],
            ]
            max_lines = text_line_count(item["effect"], widths[7])
            for cidx, val in enumerate(values, 1):
                cell = ws.cell(rr, cidx, clean_cell(val) if val is not None else None)
                cell.font = data_font
                if cidx <= 6:
                    cell.fill = PatternFill("solid", fgColor=id_fill)
                    cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
                else:
                    cell.fill = PatternFill("solid", fgColor=row_fill)
                    if cidx == 7:
                        cell.alignment = Alignment(horizontal="center", vertical="center")
                    else:
                        cell.alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)
                cell.border = Border(
                    left=med if cidx == 1 else THIN,
                    right=med if cidx == ncols else THIN,
                    top=med if rr == start_row else THIN,
                    bottom=med if rr == end_row else THIN,
                )
            ws.row_dimensions[rr].height = max(22, min(160, max_lines * 13.2 + 6))

        required_height = max(
            text_line_count(str(block["sid"]), widths[1]),
            text_line_count(str(block["name"]), widths[2]),
            text_line_count(str(block["slot"]), widths[3]),
            text_line_count(str(block["restrict"]), widths[4]),
            text_line_count(str(block["rarity"]), widths[5]),
        ) * 13.2 + 12
        current_height = sum(ws.row_dimensions[rr].height for rr in range(start_row, end_row + 1))
        if current_height < required_height:
            ws.row_dimensions[start_row].height += required_height - current_height

        if n > 1:
            for cidx in identity_cols:
                ws.merge_cells(start_row=start_row, start_column=cidx, end_row=end_row, end_column=cidx)
        ws.cell(start_row, 1).font = Font(name=FONT_FAMILY, size=11, bold=True, color=ACCENT["enchant"])
        ws.cell(start_row, 2).font = Font(name=FONT_FAMILY, size=9, color="475569")
        ws.cell(start_row, 3).font = Font(name=FONT_FAMILY, size=10, bold=True, color="1E293B")
        slot_val = str(block["slot"])
        if slot_val == "后缀":
            badge_fill(ws.cell(start_row, 4), "EDE9FE", "4C1D95")
        else:
            badge_fill(ws.cell(start_row, 4), "E0F2FE", "075985")
        ws.cell(start_row, 4).alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        enchant_rarity_style(ws.cell(start_row, 6), block["rarity"])
        ws.cell(start_row, 6).alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        row_cursor = end_row + 1

    ws.sheet_view.selection[0].activeCell = "A1"
    ws.sheet_view.selection[0].sqref = "A1"
    return ws


def build_enchantment_sheets(wb, en):
    headers = [
        "序号", "附魔ID", "附魔名称", "槽位", "适用限制", "出售所得（灵魂/张）", "附魔消耗（魔法粉尘/次）", "稀有度",
        "道具ID", "道具名称", "效果键数", "核心效果参数", "条款数", "完整规则说明", "数据来源", "稀有度档位", "稀有度键", "适用限制键", "适用说明", "卷轴类型", "系列键",
    ]
    widths = [7, 23, 21, 9, 25, 23, 27, 12, 38, 34, 11, 45, 10, 76, 32, 15, 16, 24, 38, 23, 21]

    def style(ws, cell, r, c, val):
        if c == 4:
            badge_fill(cell, "EDE9FE" if val == "后缀" else "E0F2FE", "4C1D95" if val == "后缀" else "075985")
        elif c in (6, 7):
            cell.number_format = "#,##0"
            cell.font = Font(name=FONT_FAMILY, size=10, bold=True, color="075985" if c == 6 else "5B21B6")
            cell.fill = PatternFill("solid", fgColor="F0F9FF" if c == 6 else "F5F3FF")
        elif c == 8:
            enchant_rarity_style(cell, val)

    write_table_sheet(
        wb, "03 附魔总表", "enchant",
        f"03 附魔卷轴总表 · {len(en['master'])} 张标准附魔（前缀 / 后缀）",
        f"来源：{en['enh_path'].name}（{file_stamp(en['enh_path'])}）+ items.json（{file_stamp(en['items_path'])}）｜F 列为出售 1 张获得的灵魂，G 列为附魔 1 次消耗的魔法粉尘。六档对照见 00A 第五节。",
        headers, en["master"], widths, "TblEnchant", style_cell=style,
        center_cols={1, 4, 6, 7, 8, 11, 13, 16, 17}, row_height_cap=120, freeze="D4",
    )

    # ---- Grouped merged views: 03A clauses + 03B params (one compact effect cell per row)
    master_by_id = {r[1]: r for r in en["master"]}
    scroll_ids = [r[1] for r in en["master"]]

    def make_blocks(rows, kind):
        grouped = collections.OrderedDict()
        for r in rows:
            grouped.setdefault(r[1], []).append(r)
        if set(grouped.keys()) != set(scroll_ids):
            missing = sorted(set(scroll_ids) - set(grouped.keys()))
            extra = sorted(set(grouped.keys()) - set(scroll_ids))
            raise ValueError(f"Enchantment {kind} blocks mismatch: missing={missing}, extra={extra}")
        blocks = []
        for m in en["master"]:
            sid = m[1]
            items = []
            for i, r in enumerate(grouped[sid], 1):
                if kind == "clause":
                    effect = f"【{r[4]}】{r[5]}"
                else:
                    effect = parameter_line(r)
                items.append({"seq": i, "effect": effect})
            blocks.append({
                "seq": m[0], "sid": m[1], "name": m[2], "slot": m[3],
                "restrict": m[4], "rarity": m[7], "items": items,
            })
        if sum(len(b["items"]) for b in blocks) != len(rows):
            raise ValueError(f"Enchantment {kind} block rows do not cover all {len(rows)} rows")
        return blocks

    clause_blocks = make_blocks(en["clauses"], "clause")
    param_blocks = make_blocks(en["params"], "param")
    g_headers = ["附魔序号", "附魔ID", "附魔名称", "槽位", "适用限制", "稀有度", "条款序号", "附魔效果（条款）"]
    g_headers_p = ["附魔序号", "附魔ID", "附魔名称", "槽位", "适用限制", "稀有度", "参数序号", "附魔效果（参数）"]
    g_widths = [10, 23, 21, 9, 25, 12, 10, 100]

    _build_enchantment_group_view(
        wb, "03A 附魔条款明细",
        f"03A 附魔条款明细 · 按附魔分组合并（{len(clause_blocks)} 张 / {len(en['clauses'])} 条条款）",
        "合并视图（无 Excel 筛选；同一附魔的 附魔序号 / 附魔ID / 附魔名称 / 槽位 / 适用限制 / 稀有度 纵向合并为同一色块，每行仅用单列展示一条「条款标签｜条款内容」）｜由 enhancement.json 每张卷轴 description 按「｜」与句号拆解；逐条筛选 / 原文段落对照请用 03D 附魔条款平表（可筛选）。",
        g_headers, g_widths, clause_blocks,
    )
    _build_enchantment_group_view(
        wb, "03B 附魔参数明细",
        f"03B 附魔参数明细 · 按附魔分组合并（{len(param_blocks)} 张 / {len(en['params'])} 条参数）",
        "同一附魔的身份信息合并显示。【】内是统一单位后的数值，右侧保留原始参数键、数值与类型。按稀有度、参数或数值筛选请用 03E。",
        g_headers_p, g_widths, param_blocks,
    )

    th = ["序号", "参数键", "当前值", "说明", "数据来源"]
    tw = [8, 43, 21, 74, 36]

    def style_rule(ws, cell, r, col, value):
        if col != 3:
            return
        key = ws.cell(r, 2).value
        if key in ("DexReloadSpeedPerPoint", "dexterousHands.reloadSpeedPerLevel"):
            cell.number_format = '"+"0.0%'
        if key.startswith("reload.") or key in ("DexReloadSpeedPerPoint", "dexterousHands.reloadSpeedPerLevel"):
            badge_fill(cell, "EDE9FE", "5B21B6")

    write_table_sheet(
        wb, "03C 附魔与强化规则参数", "enchant",
        "03C 附魔、强化与枪械换弹规则",
        "换弹速度采用加算，枪械配件单独调整耗时。数值来源见 E 列，换弹示例见 00A 第六节。",
        th, en["top"], tw, "TblEnchantSystem", style_cell=style_rule,
        center_cols={1, 3}, row_height_cap=86,
    )

    def style_flat(ws, cell, r, c, value):
        if c == 9:
            enchant_rarity_style(cell, value)
        elif c == 12:
            cell.number_format = parameter_display(ws.cell(r, 4).value, ws.cell(r, 5).value)[1]

    ch = ["序号", "附魔ID", "附魔名称", "条款序号", "条款标签", "条款内容", "原文段落", "数据来源"] + TIER_HEADERS
    cw = [7, 23, 21, 12, 17, 70, 76, 32, 12, 15, 16]
    write_table_sheet(
        wb, "03D 附魔条款平表（可筛选）", "enchant",
        f"03D 附魔条款平表（可筛选）· {len(en['clauses'])} 条逐条拆解",
        "与 03A 同源同序。支持按条款标签、稀有度或稀有度键筛选。按档位升序可从普通排到传说。",
        ch, en["clauses"], cw, "TblEnchantClausesFlat", style_cell=style_flat,
        center_cols={1, 4, 9, 10, 11}, row_height_cap=100, freeze="D4",
    )

    ph = ["序号", "附魔ID", "附魔名称", "参数键", "原始值", "值类型", "参数名称", "数据来源"] + TIER_HEADERS + ["标准显示值"]
    pw = [7, 23, 21, 36, 14, 12, 30, 40, 12, 15, 16, 18]
    write_table_sheet(
        wb, "03E 附魔参数平表（可筛选）", "enchant",
        f"03E 附魔参数平表（可筛选）· {len(en['params'])} 条效果参数",
        "E 列保留原始值。L 列按参数含义显示加减、倍率和单位。按参数名称筛选后，可直接比较不同稀有度的标准显示值。",
        ph, en["params"], pw, "TblEnchantParamsFlat", style_cell=style_flat,
        center_cols={1, 6, 9, 10, 11, 12}, row_height_cap=50, freeze="D4",
    )


# --------------------------------------------------------------------------- 4. Random events
def classify_check(value: str) -> str:
    text = clean_text(value)
    if not text:
        return "无/未标"
    if "战斗" in text or "首领" in text:
        return "战斗 / 首领战"
    if "无检定" in text:
        return "无检定"
    if "随机" in text:
        return "随机"
    if text in ("确定", "固定", "直接") or "确定" in text:
        return "固定 / 确定"
    if any(x in text for x in ("力量", "敏捷", "体质", "智力", "精神", "感知", "魅力", "幸运", "属性")):
        return "属性检定"
    if text in ("—", "-"):
        return "无/未标"
    return "特殊检定"


def risk_label(light: str, tier: str, check_type: str) -> str:
    parts = []
    if light == "红":
        parts.append("红色高危")
    elif light == "金":
        parts.append("金色常规")
    elif light:
        parts.append(light)
    if tier and tier not in ("—", "-", "无"):
        parts.append(f"档位 {tier}")
    if "战斗" in check_type or "首领" in check_type:
        parts.append("首领/战斗")
    return " · ".join(parts) if parts else "常规"


def load_random_event_data():
    desktop = Path.home() / "Desktop"
    # Excel creates a newer ~$ owner file beside an open source workbook.
    candidates = [p for p in desktop.glob("*随机事件*.xlsx")
                  if p.is_file() and not p.name.startswith("~$") and " - " not in p.name]
    src = max(candidates, key=lambda p: p.stat().st_mtime) if candidates else find_latest(
        str(Path(r"F:/FPSGAMEData/ArtProduction/HedgeMaze") / "**" / "*随机事件*.xlsx"),
        exclude_substrings=("ExcelBackups", "backup", "before_", "副本"),
    )
    wb = openpyxl.load_workbook(src, data_only=True, read_only=True)

    def parse_options(sheet_index: int, mode: str):
        ws = wb.worksheets[sheet_index]
        rows = []
        last = {"id": "", "name": "", "light": "", "summary": ""}
        if mode == "02":
            idx = {"id": 0, "name": 1, "light": 2, "summary": 3, "option": 4, "check": 5,
                   "base": 6, "lv20": 7, "tier": 8, "new20": 9, "delta": 10, "brief": 11,
                   "ok_dialog": 12, "ok_reward": 13, "fail_dialog": 14, "fail_cost": 15}
        else:
            idx = {"id": 1, "name": 2, "light": 3, "summary": 4, "option": 5, "check": 6,
                   "base": 7, "lv20": 8, "tier": 9, "new20": 10, "delta": 11, "brief": 12,
                   "ok_dialog": 13, "ok_reward": 14, "fail_dialog": 15, "fail_cost": 16}
        # Sparse source sheets can omit empty cells and the worksheet dimension.
        for row_vals in ws.iter_rows(min_row=5, max_col=idx["fail_cost"] + 1, values_only=True):
            v = list(row_vals)
            eid = clean_text(v[idx["id"]])
            ename = clean_text(v[idx["name"]]).replace("\n", " ")
            light = clean_text(v[idx["light"]])
            summ = clean_text(v[idx["summary"]])
            if eid and not eid.startswith("注"):
                last["id"] = eid
                last["name"] = ename or last["name"]
                last["light"] = light or last["light"]
                last["summary"] = summ or last["summary"]
            else:
                if ename and ename != last["name"]:
                    last["name"] = ename
                if light:
                    last["light"] = light
                if summ:
                    last["summary"] = summ
            opt = clean_text(v[idx["option"]])
            if not opt or opt.startswith("注"):
                continue
            rows.append({
                "event_id": last["id"], "event_name": last["name"], "light": last["light"],
                "event_summary": last["summary"], "option": opt, "check": clean_cell(v[idx["check"]]),
                "base": clean_cell(v[idx["base"]]), "lv20": clean_cell(v[idx["lv20"]]),
                "tier": clean_cell(v[idx["tier"]]), "new20": clean_cell(v[idx["new20"]]),
                "delta": clean_cell(v[idx["delta"]]), "brief": clean_cell(v[idx["brief"]]),
                "ok_dialog": clean_cell(v[idx["ok_dialog"]]), "ok_reward": clean_cell(v[idx["ok_reward"]]),
                "fail_dialog": clean_cell(v[idx["fail_dialog"]]), "fail_cost": clean_cell(v[idx["fail_cost"]]),
                "sheet": ws.title,
            })
        return rows

    rows02 = parse_options(2, "02")
    rows08 = parse_options(8, "08")
    ids08 = {r["event_id"] for r in rows08}
    # Drop sheet02 rows whose event ID is fully covered by sheet08 (e.g. pseudoOmniscienceBook)
    rows02_dedup = [r for r in rows02 if r["event_id"] not in ids08]
    combined = []
    for r in rows02_dedup:
        r2 = dict(r)
        r2["scope"] = "矿洞 / 通用"
        combined.append(r2)
    for r in rows08:
        r2 = dict(r)
        r2["scope"] = "树篱迷宫"
        combined.append(r2)

    # Assign per-event option sequence
    option_seq = collections.Counter()
    event_rows = []
    for r in combined:
        option_seq[r["event_id"]] += 1
        check_type = classify_check(r["check"])
        risk = risk_label(r["light"], r["tier"], check_type)
        event_rows.append([
            len(event_rows) + 1, r["scope"], r["event_id"], r["event_name"], r["light"], r["event_summary"],
            option_seq[r["event_id"]], r["option"], r["check"], check_type,
            r["base"], r["lv20"], r["tier"], r["new20"], r["delta"], r["brief"],
            r["ok_dialog"], r["ok_reward"], r["fail_dialog"], r["fail_cost"], risk,
            f"{src.name} › {r['sheet']}",
        ])

    # Tiers model from sheet 01 + sheet 05
    ws01 = wb.worksheets[1]
    tier_rows = collections.OrderedDict()
    for v0 in ws01.iter_rows(min_row=6, max_row=15, values_only=True):
        v = list(v0[:12]) + [None] * max(0, 12 - len(v0))
        if not v[0] or not str(v[0]).strip().startswith("T"):
            continue
        tier = clean_text(v[0])
        key = tier.split()[0]
        def pct_frac(x):
            n = num_or_none(x)
            return (float(n) / 100.0) if n is not None else "—"
        tier_rows[key] = {
            "tier": tier, "base": num_or_text(v[1]),
            "lv1": pct_frac(v[2]), "lv5": pct_frac(v[3]), "lv10": pct_frac(v[4]),
            "lv15": pct_frac(v[5]), "lv20_avg": pct_frac(v[6]), "lv20_dual": pct_frac(v[7]),
            "lv20_all": pct_frac(v[8]), "lv30": pct_frac(v[9]), "lv40": pct_frac(v[10]),
            "purpose": clean_cell(v[11]),
        }
    ws05 = wb.worksheets[5]
    for v0 in ws05.iter_rows(min_row=5, max_row=14, values_only=True):
        v = list(v0[:9]) + [None] * max(0, 9 - len(v0))
        if not v[0] or not str(v[0]).strip().startswith("T"):
            continue
        tier = clean_text(v[0])
        key = tier.split()[0]
        rec = tier_rows.setdefault(key, {"tier": tier})
        rec.update({
            "rw_pct": num_or_none(v[2]) / 100.0 if num_or_none(v[2]) is not None else "—",
            "ok_value": num_or_text(v[3]), "fail_value": num_or_text(v[4]),
            "expect": num_or_text(v[5]), "ratio": num_or_text(v[6]),
            "share_pct": num_or_none(v[7]) / 100.0 if num_or_none(v[7]) is not None else "—",
            "role": clean_cell(v[8]),
        })
    rule_rows = []
    for key, rec in tier_rows.items():
        rule_rows.append([
            rec.get("tier", key), rec.get("base", "—"),
            rec.get("lv1", "—"), rec.get("lv5", "—"), rec.get("lv10", "—"), rec.get("lv15", "—"),
            rec.get("lv20_avg", "—"), rec.get("lv20_dual", "—"), rec.get("lv20_all", "—"),
            rec.get("lv30", "—"), rec.get("lv40", "—"), rec.get("purpose", "—"),
            rec.get("rw_pct", "—"), rec.get("ok_value", "—"), rec.get("fail_value", "—"),
            rec.get("expect", "—"), rec.get("ratio", "—"), rec.get("share_pct", "—"),
            rec.get("role", "—"), f"{src.name} › 01 判定标准 + 05 奖励预算",
        ])
    wb.close()
    return {"source": src, "rows": event_rows, "rules": rule_rows}


def build_random_event_sheets(wb, ev):
    headers = [
        "序号", "来源范围", "事件ID", "事件名", "灯色", "事件简述", "选项序号", "选项", "检定", "检定类型",
        "现Base", "现Lv20", "建议档", "新Lv20", "Δ", "选项简述", "成功对话", "成功奖励 / 结果",
        "失败对话", "失败 / 代价", "风险标签", "数据来源",
    ]
    widths = [6, 12, 24, 22, 6, 84, 7, 26, 10, 12, 8, 8, 12, 8, 6, 40, 92, 54, 84, 50, 22, 34]
    event_ids = {r[2] for r in ev["rows"]}

    def style(ws, cell, r, c, val):
        if c == 5:
            light_style(cell, val)

    write_table_sheet(
        wb, "04 随机事件总表", "event",
        f"04 随机事件总表 · {len(event_ids)} 个事件 / {len(ev['rows'])} 个事件选项",
        f"来源：{ev['source'].name}（{file_stamp(ev['source'])}）｜合并「02 逐事件映射」（矿洞 / 通用）与「08 树篱迷宫」（树篱迷宫专属池），按 事件ID 去重（同 ID 以树篱迷宫表为准），事件字段逐行展开便于筛选。",
        headers, ev["rows"], widths, "TblEvents", style_cell=style,
        center_cols={1, 2, 5, 7, 10, 11, 12, 13, 14, 15}, row_height_cap=400, freeze="E4",
    )

    rh = ["档位", "Base", "Lv1 裸手(属性10)", "Lv5 全点(属性22)", "Lv10 全点(属性37)",
          "Lv15 全点(属性52)", "Lv20 均摊(19.5)", "Lv20 双专(38.5)", "Lv20 全点(67)",
          "Lv30 全点(97)", "Lv40 全点(127)", "设计用途", "Lv20 全点成功率（奖励表）",
          "建议成功值（魂等价）", "建议失败代价（魂等价）", "期望收益", "成功 / 失败收益比", "占总期望比", "档位定位", "数据来源"]
    rw = [12, 7, 11, 11, 11, 11, 11, 11, 11, 11, 11, 34, 14, 14, 14, 10, 14, 10, 24, 34]

    def style_rule(ws, cell, r, c, val):
        if c == 1:
            badge_fill(cell, "FEF3C7" if "T1 " not in str(val) else "DCFCE7", "78350F" if "T1 " not in str(val) else "166534")
        elif 3 <= c <= 11 or c in (13, 18):
            cell.number_format = PCT_FORMAT

    ws_rule = write_table_sheet(
        wb, "04A 事件档位与奖励模型", "event",
        "04A 事件 T1~T10 判定标准 × 奖励预算模型",
        f"合并「01 判定标准」全等级成功率与「05 奖励预算」成功值 / 失败代价 / 期望收益；来源：{ev['source'].name}。",
        rh, ev["rules"], rw, "TblEventRules", style_cell=style_rule,
        center_cols={1, 2}, row_height_cap=60, freeze="B4",
    )
    if len(ev["rules"]) > 1:
        ws_rule.conditional_formatting.add(
            f"C4:K{3 + len(ev['rules'])}",
            ColorScaleRule(
                start_type="num", start_value=0, start_color="F8696B",
                mid_type="num", mid_value=0.5, mid_color="FFEB84",
                end_type="num", end_value=1, end_color="63BE7B",
            ),
        )
        add_bar_chart(ws_rule, "Lv20 全点成功率 by 档位", 1, 9, 3, 3 + len(ev["rules"]), "V4", width=14, height=8)

    # 04B event stats
    ws = wb.create_sheet("04B 随机事件统计")
    setup_sheet(ws, "event", [18, 12, 12, 14, 12, 12, 12, 12], freeze=None)
    banner(ws, "04B 随机事件统计 · 来源 / 灯色 / 档位分布", "基于 04 随机事件总表汇总（选项粒度，静态快照）。", 8, "event")
    by_scope = collections.OrderedDict()
    by_light = collections.OrderedDict()
    by_tier = collections.OrderedDict()
    event_scope = {}
    for r in ev["rows"]:
        scope, eid, light, tier, ctype, check = r[1], r[2], r[4], r[12], r[9], r[8]
        event_scope[eid] = scope
        rec = by_scope.setdefault(scope, {"events": set(), "options": 0, "check": 0, "no": 0, "combat": 0, "red": 0, "gold": 0})
        rec["events"].add(eid); rec["options"] += 1
        rec["check"] += (ctype in ("属性检定", "特殊检定"))
        rec["no"] += (ctype == "无检定")
        rec["combat"] += ("战斗" in ctype or "首领" in ctype)
        rec["red"] += (light == "红"); rec["gold"] += (light == "金")
        rec2 = by_light.setdefault(light or "—", {"events": set(), "options": 0})
        rec2["events"].add(eid); rec2["options"] += 1
        rec3 = by_tier.setdefault(tier if tier not in ("—", "", None) else "无档位/直接", {"events": set(), "options": 0})
        rec3["events"].add(eid); rec3["options"] += 1

    r0 = 4
    ws.cell(r0, 1, "一、按来源范围").font = Font(name=FONT_FAMILY, size=11, bold=True, color=ACCENT["event"])
    h1 = ["来源范围", "事件数", "选项数", "属性/特殊检定", "无检定选项", "战斗/首领选项", "红色事件", "金色事件"]
    for c, h in enumerate(h1, 1):
        cell = ws.cell(r0 + 1, c, h)
        cell.font = Font(name=FONT_FAMILY, size=9.5, bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor=ACCENT["event"])
        cell.border = THIN_BORDER
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    for i, (scope, rec) in enumerate(by_scope.items()):
        vals = [scope, len(rec["events"]), rec["options"], rec["check"], rec["no"], rec["combat"], rec["red"], rec["gold"]]
        for c, val in enumerate(vals, 1):
            cell = ws.cell(r0 + 2 + i, c, val)
            cell.font = Font(name=FONT_FAMILY, size=9.5)
            cell.border = THIN_BORDER
            cell.alignment = Alignment(horizontal="center" if c > 1 else "left", vertical="center")
    end1 = r0 + 1 + len(by_scope)
    add_bar_chart(ws, "各来源范围选项数", 1, 3, r0 + 1, end1, "J4", width=14, height=8)

    r2 = end1 + 3
    ws.cell(r2, 1, "二、按灯色与建议档位（选项数 / 事件数）").font = Font(name=FONT_FAMILY, size=11, bold=True, color=ACCENT["event"])
    h2 = ["建议档位", "事件数", "选项数"]
    for c, h in enumerate(h2, 1):
        cell = ws.cell(r2 + 1, c, h)
        cell.font = Font(name=FONT_FAMILY, size=9.5, bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor=ACCENT["event"])
        cell.border = THIN_BORDER
        cell.alignment = Alignment(horizontal="center", vertical="center")
    tier_order = [f"T{i}" for i in range(1, 11)]
    ordered_tiers = [k for k in tier_order if k in by_tier] + [k for k in by_tier if k not in tier_order]
    for i, tier in enumerate(ordered_tiers):
        rec = by_tier[tier]
        vals = [tier, len(rec["events"]), rec["options"]]
        for c, val in enumerate(vals, 1):
            cell = ws.cell(r2 + 2 + i, c, val)
            cell.font = Font(name=FONT_FAMILY, size=9.5)
            cell.border = THIN_BORDER
            cell.alignment = Alignment(horizontal="center" if c > 1 else "left", vertical="center")
    end2 = r2 + 1 + len(ordered_tiers)
    add_bar_chart(ws, "各建议档位选项数", 1, 3, r2 + 1, end2, "J23", width=14, height=10, horizontal=True)

    r3 = end2 + 3
    ws.cell(r3, 1, "三、按灯色").font = Font(name=FONT_FAMILY, size=11, bold=True, color=ACCENT["event"])
    for c, h in enumerate(["灯色", "事件数", "选项数"], 1):
        cell = ws.cell(r3 + 1, c, h)
        cell.font = Font(name=FONT_FAMILY, size=9.5, bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor=ACCENT["event"])
        cell.border = THIN_BORDER
        cell.alignment = Alignment(horizontal="center", vertical="center")
    for i, (light, rec) in enumerate(by_light.items()):
        for c, val in enumerate([light, len(rec["events"]), rec["options"]], 1):
            cell = ws.cell(r3 + 2 + i, c, val)
            cell.font = Font(name=FONT_FAMILY, size=9.5)
            cell.border = THIN_BORDER
            cell.alignment = Alignment(horizontal="center" if c > 1 else "left", vertical="center")


# --------------------------------------------------------------------------- 5. Buffs / Debuffs
GROUP_CN = {
    "dungeon_event": "随机事件",
    "combat": "战斗",
    "triggered": "触发 / 技能",
    "shrine": "神龛",
    "weapon": "武器",
    "weapon_passive": "武器被动",
    "persistent": "持久",
    "survival": "生存",
    None: "其他",
    "": "其他",
}
GROUP_ORDER = ["combat", "triggered", "weapon", "weapon_passive", "dungeon_event", "shrine", "persistent", "survival", None, ""]
KIND_CN = {"buff": "增益", "debuff": "减益", "cooldown": "冷却/特殊"}
KIND_ORDER = {"buff": 0, "debuff": 1, "cooldown": 2}
EVENT_EFFECT_CN = {
    "atkPercent": "攻击力",
    "defPercent": "防御力",
    "matkPercent": "魔法攻击力",
    "moveSpeedPercent": "移动速度",
}
TRIGGER_CN = {"success": "成功奖励", "fail": "失败惩罚"}


def load_status_data():
    se_path = DATA_ROOT / "status_effects.json"
    eb_path = DATA_ROOT / "dungeon_event_buffs.json"
    se = json.loads(se_path.read_text(encoding="utf-8")).get("effects", [])
    eb = json.loads(eb_path.read_text(encoding="utf-8"))
    rows = []
    for e in se:
        sid = clean_text(e.get("type"))
        kind = clean_text(e.get("kind"))
        group = e.get("group")
        group_key = clean_text(group) if group is not None else ""
        ev = eb.get(sid)
        trigger = ""
        battles = "—"
        effects_json = "—"
        param_summary = "见效果说明"
        source = "status_effects.json"
        source_type = "状态效果（描述型）"
        if isinstance(ev, dict):
            trig_raw = clean_text(ev.get("trigger"))
            trigger = TRIGGER_CN.get(trig_raw, trig_raw or "—")
            battles = ev.get("battles", "—")
            effects = ev.get("effects") if isinstance(ev.get("effects"), dict) else {}
            effects_json = json.dumps(effects, ensure_ascii=False, separators=(",", ":")) if effects else "—"
            if effects:
                parts = []
                for k, v in effects.items():
                    label = EVENT_EFFECT_CN.get(k, k)
                    if isinstance(v, (int, float)):
                        parts.append(f"{label} {v:+g}%")
                    else:
                        parts.append(f"{label}={v}")
                param_summary = "；".join(parts)
            source = "status_effects.json + dungeon_event_buffs.json"
            source_type = "随机事件增益/减益（结构化）"
        rows.append({
            "id": sid, "name": clean_text(e.get("name")), "kind": kind,
            "kind_cn": KIND_CN.get(kind, kind or "其他"),
            "group": group_key, "group_cn": GROUP_CN.get(group_key, GROUP_CN.get(group, group_key or "其他")),
            "source_type": source_type, "trigger": trigger, "battles": battles,
            "effects_json": effects_json, "param_summary": param_summary,
            "description": clean_text(e.get("description")),
            "icon": clean_text(e.get("icon")), "color": clean_text(e.get("color")),
            "source": source, "in_event_json": bool(ev),
        })
    rows.sort(key=lambda r: (
        GROUP_ORDER.index(r["group"]) if r["group"] in GROUP_ORDER else 99,
        KIND_ORDER.get(r["kind"], 9), r["name"], r["id"],
    ))
    return {"se_path": se_path, "eb_path": eb_path, "rows": rows}


def build_status_sheets(wb, sd):
    headers = [
        "序号", "状态ID", "名称", "类别", "分组", "分组中文", "来源类型", "触发条件", "持续战斗场次",
        "结构化效果参数", "参数摘要", "效果说明", "图标", "颜色", "数据来源",
    ]
    widths = [6, 28, 22, 10, 16, 12, 24, 12, 10, 26, 26, 62, 8, 10, 40]
    event_structured = sum(1 for r in sd["rows"] if r.get("in_event_json"))

    def style(ws, cell, r, c, val):
        if c == 4:
            kind_style(cell, val)
        elif c == 14:
            hexv = str(val or "").strip()
            if re.fullmatch(r"#[0-9a-fA-F]{6}", hexv):
                try:
                    rgb = hexv[1:]
                    rr, gg, bb = int(rgb[0:2], 16), int(rgb[2:4], 16), int(rgb[4:6], 16)
                    lum = 0.299 * rr + 0.587 * gg + 0.114 * bb
                    cell.fill = PatternFill("solid", fgColor=rgb.upper())
                    cell.font = Font(name=FONT_FAMILY, size=9.5, bold=True, color="FFFFFF" if lum < 140 else "1E293B")
                except Exception:
                    pass

    rows = []
    for i, r in enumerate(sd["rows"], 1):
        rows.append([
            i, r["id"], r["name"], r["kind_cn"], r["group"] or "—", r["group_cn"], r["source_type"],
            r["trigger"] or "—", r["battles"], r["effects_json"], r["param_summary"], r["description"],
            r["icon"], r["color"], r["source"],
        ])
    write_table_sheet(
        wb, "05 Buff与Debuff总表", "status",
        f"05 Buff / Debuff 总表 · {len(rows)} 条状态效果（增益 / 减益 / 冷却）",
        f"来源：{sd['se_path'].name}（{file_stamp(sd['se_path'])}）+ {sd['eb_path'].name}（{file_stamp(sd['eb_path'])}）｜随机事件 {event_structured} 条结构化效果已按 状态ID 合并触发条件、持续场次和效果参数；颜色列按实际色值着色。",
        headers, rows, widths, "TblStatus", style_cell=style,
        center_cols={1, 4, 9, 13, 14}, row_height_cap=120, freeze="D4",
    )

    # 05A stats
    ws = wb.create_sheet("05A Buff与Debuff统计")
    setup_sheet(ws, "status", [18, 12, 12, 12, 12, 12, 12], freeze=None)
    banner(ws, "05A Buff / Debuff 统计 · 类别与分组分布", "基于 05 总表静态汇总；包含随机事件结构化 Buff 的效果类型分布。", 7, "status")
    kind_counts = collections.Counter(r["kind_cn"] for r in sd["rows"])
    ws.cell(4, 1, "一、按类别").font = Font(name=FONT_FAMILY, size=11, bold=True, color=ACCENT["status"])
    for c, h in enumerate(["类别", "数量", "占比"], 1):
        cell = ws.cell(5, c, h)
        cell.font = Font(name=FONT_FAMILY, size=9.5, bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor=ACCENT["status"])
        cell.border = THIN_BORDER
        cell.alignment = Alignment(horizontal="center", vertical="center")
    total = len(sd["rows"])
    for i, k in enumerate(["增益", "减益", "冷却/特殊"]):
        cnt = kind_counts.get(k, 0)
        for c, val in enumerate([k, cnt, cnt / total if total else 0], 1):
            cell = ws.cell(6 + i, c, val)
            cell.font = Font(name=FONT_FAMILY, size=9.5)
            cell.border = THIN_BORDER
            cell.alignment = Alignment(horizontal="center" if c > 1 else "left", vertical="center")
            if c == 3:
                cell.number_format = PCT_FORMAT
            if c == 1:
                kind_style(cell, val)
    add_bar_chart(ws, "Buff / Debuff 类别数量", 1, 2, 5, 8, "I4", width=13, height=8)

    # group x kind matrix
    ws.cell(12, 1, "二、按分组 × 类别").font = Font(name=FONT_FAMILY, size=11, bold=True, color=ACCENT["status"])
    h2 = ["分组中文", "增益", "减益", "冷却/特殊", "合计"]
    for c, h in enumerate(h2, 1):
        cell = ws.cell(13, c, h)
        cell.font = Font(name=FONT_FAMILY, size=9.5, bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor=ACCENT["status"])
        cell.border = THIN_BORDER
        cell.alignment = Alignment(horizontal="center", vertical="center")
    groups = []
    for r in sd["rows"]:
        if r["group_cn"] not in groups:
            groups.append(r["group_cn"])
    group_order_pref = ["战斗", "触发 / 技能", "武器", "武器被动", "随机事件", "神龛", "持久", "生存", "其他"]
    groups.sort(key=lambda g: group_order_pref.index(g) if g in group_order_pref else 99)
    for i, g in enumerate(groups):
        sub = [r for r in sd["rows"] if r["group_cn"] == g]
        vals = [g,
                sum(1 for r in sub if r["kind"] == "buff"),
                sum(1 for r in sub if r["kind"] == "debuff"),
                sum(1 for r in sub if r["kind"] == "cooldown"), len(sub)]
        for c, val in enumerate(vals, 1):
            cell = ws.cell(14 + i, c, val)
            cell.font = Font(name=FONT_FAMILY, size=9.5)
            cell.border = THIN_BORDER
            cell.alignment = Alignment(horizontal="center" if c > 1 else "left", vertical="center")
    grp_end = 13 + len(groups)
    add_bar_chart(ws, "各分组状态效果数量", 1, 5, 13, grp_end, "I22", width=14, height=10, horizontal=True)

    # event buff effect key breakdown
    r0 = grp_end + 3
    ws.cell(r0, 1, f"三、随机事件结构化 Buff 效果键分布（{event_structured} 条）").font = Font(name=FONT_FAMILY, size=11, bold=True, color=ACCENT["status"])
    for c, h in enumerate(["效果键", "中文", "正向条目", "负向条目"], 1):
        cell = ws.cell(r0 + 1, c, h)
        cell.font = Font(name=FONT_FAMILY, size=9.5, bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor=ACCENT["status"])
        cell.border = THIN_BORDER
        cell.alignment = Alignment(horizontal="center", vertical="center")
    key_stats = collections.defaultdict(lambda: {"pos": 0, "neg": 0})
    for r in sd["rows"]:
        if not r["in_event_json"] or r["effects_json"] == "—":
            continue
        try:
            eff = json.loads(r["effects_json"])
        except Exception:
            continue
        for k, v in eff.items():
            if isinstance(v, (int, float)):
                key_stats[k]["pos" if v >= 0 else "neg"] += 1
    for i, (k, st) in enumerate(sorted(key_stats.items(), key=lambda kv: -(kv[1]["pos"] + kv[1]["neg"]))):
        for c, val in enumerate([k, EVENT_EFFECT_CN.get(k, k), st["pos"], st["neg"]], 1):
            cell = ws.cell(r0 + 2 + i, c, val)
            cell.font = Font(name=FONT_FAMILY, size=9.5)
            cell.border = THIN_BORDER
            cell.alignment = Alignment(horizontal="center" if c > 2 else "left", vertical="center")


# --------------------------------------------------------------------------- cover
def build_cover(wb, ctx):
    ws = wb.active
    ws.title = "00 首页与说明"
    ws.sheet_view.showGridLines = False
    ws.sheet_view.zoomScale = 95
    ws.sheet_properties.tabColor = ACCENT["neutral"]
    widths = [16, 22, 34, 12, 12, 60, 3, 14, 14, 14, 14, 14]
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    # Title
    ws.merge_cells("A1:F1")
    ws.merge_cells("A2:F2")
    ws["A1"] = "FPSGAME 游戏设计数据库 · EXCEL 表格数据库"
    ws["A1"].font = Font(name=FONT_FAMILY, size=20, bold=True, color="FFFFFF")
    title_fill = PatternFill("solid", fgColor="111827")
    ws["A1"].fill = title_fill
    ws["A1"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[1].height = 42
    ws["A2"] = "七大分类：① 怪物　② 装备-改造件　③ 附魔　④ 随机事件　⑤ Buff / Debuff　⑥ 材料·食物·素材　⑦ 武器基础面板与射程　｜　表格筛选表 + 分组合并视图（01A 技能 / 02 改造件 / 03A 条款 / 03B 参数）；修改步骤与重生成见「00A 修改指南」"
    ws["A2"].font = Font(name=FONT_FAMILY, size=10, color="4B5563")
    sub_fill = PatternFill("solid", fgColor="E5E7EB")
    ws["A2"].fill = sub_fill
    ws["A2"].alignment = Alignment(horizontal="left", vertical="center", wrap_text=True, indent=1)
    ws.row_dimensions[2].height = max(26, min(44, text_line_count(ws["A2"].value, sum(widths[:6])) * 14 + 8))
    for c in range(1, 7):
        ws.cell(1, c).fill = PatternFill("solid", fgColor="111827")
        ws.cell(2, c).fill = PatternFill("solid", fgColor="E5E7EB")
    ws.cell(4, 1, "生成时间：").font = Font(name=FONT_FAMILY, size=9, bold=True, color="6B7280")
    ws.cell(4, 2, datetime.now().strftime("%Y-%m-%d %H:%M:%S")).font = Font(name=FONT_FAMILY, size=9, color="1F2937")
    ws.cell(4, 3, "数据性质：").font = Font(name=FONT_FAMILY, size=9, bold=True, color="6B7280")
    ws.cell(4, 4, "只读快照汇总（不修改源表）").font = Font(name=FONT_FAMILY, size=9, color="1F2937")
    ws.cell(4, 5, "修改入口：").font = Font(name=FONT_FAMILY, size=9, bold=True, color="6B7280")
    guide_link = ws.cell(4, 6, "00A 修改指南（改哪里 / 怎么改 / 重生成）")
    guide_link.hyperlink = "#'00A 修改指南（数据源与重生成）'!A1"
    guide_link.font = Font(name=FONT_FAMILY, size=9, bold=True, color="0563C1", underline="single")

    # Section 1: categories
    ws.cell(5, 1, "一、七大分类总览").font = Font(name=FONT_FAMILY, size=12, bold=True, color=ACCENT["neutral"])
    h1 = ["序号", "分类", "主表", "主表记录数", "明细 / 统计表数", "范围与说明"]
    for c, h in enumerate(h1, 1):
        cell = ws.cell(6, c, h)
        cell.font = Font(name=FONT_FAMILY, size=9.5, bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1F2937")
        cell.border = THIN_BORDER
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[6].height = 24
    cats = ctx["categories"]
    for i, c in enumerate(cats):
        r = 7 + i
        vals = [i + 1, c["label"], c["main_sheet"], c["main_count"], c["detail_count"], c["note"]]
        for col, val in enumerate(vals, 1):
            cell = ws.cell(r, col, val)
            cell.font = Font(name=FONT_FAMILY, size=9.5)
            cell.border = THIN_BORDER
            cell.alignment = Alignment(horizontal="center" if col in (1, 4, 5) else "left", vertical="center", wrap_text=True)
        ws.cell(r, 2).fill = PatternFill("solid", fgColor=SECTION_FILLS[c["accent"]])
        ws.cell(r, 2).font = Font(name=FONT_FAMILY, size=9.5, bold=True, color=ACCENT[c["accent"]])
        link = ws.cell(r, 3)
        link.hyperlink = f"#'{c['main_sheet']}'!A1"
        link.font = Font(name=FONT_FAMILY, size=9.5, bold=True, color="0563C1", underline="single")
        cat_lines = max(
            [text_line_count(v, widths[idx - 1]) for idx, v in enumerate(vals, 1) if isinstance(v, str) and v] or [1]
        )
        ws.row_dimensions[r].height = max(30, min(90, cat_lines * 14 + 8))
    add_bar_chart(ws, "七大分类主表记录数", 2, 4, 6, 6 + len(cats), "H5", width=14, height=9.5, horizontal=True)

    # Section 2: sheet navigation
    nav_row = 7 + len(cats) + 2
    ws.cell(nav_row, 1, "二、全部工作表导航（点击工作表名跳转）").font = Font(name=FONT_FAMILY, size=12, bold=True, color=ACCENT["neutral"])
    h2 = ["分类", "工作表", "主要内容", "记录数"]
    for c, h in enumerate(h2, 1):
        cell = ws.cell(nav_row + 1, c, h)
        cell.font = Font(name=FONT_FAMILY, size=9.5, bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1F2937")
        cell.border = THIN_BORDER
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[nav_row + 1].height = 24
    for i, sh in enumerate(ctx["sheet_guide"]):
        r = nav_row + 2 + i
        vals = [sh["category"], sh["sheet"], sh["desc"], sh["count"]]
        for c, val in enumerate(vals, 1):
            cell = ws.cell(r, c, val)
            cell.font = Font(name=FONT_FAMILY, size=9.5)
            cell.fill = PatternFill("solid", fgColor="F8FAFC" if i % 2 == 0 else "FFFFFF")
            cell.border = THIN_BORDER
            cell.alignment = Alignment(horizontal="center" if c in (1, 4) else "left", vertical="center", wrap_text=True)
        name_cell = ws.cell(r, 2)
        name_cell.hyperlink = f"#'{sh['sheet']}'!A1"
        name_cell.font = Font(name=FONT_FAMILY, size=9.5, bold=True, color="0563C1", underline="single")
        nav_lines = max(text_line_count(sh["desc"], widths[2]), text_line_count(sh["sheet"], widths[1]), 1)
        ws.row_dimensions[r].height = max(24, min(70, nav_lines * 14 + 8))

    # Section 3: sources (merged path / mtime columns for readability)
    src_row = nav_row + 2 + len(ctx["sheet_guide"]) + 2
    ws.cell(src_row, 1, "三、数据源快照（读取时未修改任何源文件；改源入口见 00A 修改指南）").font = Font(name=FONT_FAMILY, size=12, bold=True, color=ACCENT["neutral"])
    src_hdr = src_row + 1
    for c, h in ((1, "来源"), (2, "路径"), (4, "最后修改"), (6, "用于")):
        ws.cell(src_hdr, c, h)
    for c in range(1, 7):
        cell = ws.cell(src_hdr, c)
        cell.font = Font(name=FONT_FAMILY, size=9.5, bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1F2937")
        cell.border = THIN_BORDER
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.merge_cells(start_row=src_hdr, start_column=2, end_row=src_hdr, end_column=3)
    ws.merge_cells(start_row=src_hdr, start_column=4, end_row=src_hdr, end_column=5)
    ws.row_dimensions[src_hdr].height = 24
    for i, s in enumerate(ctx["sources"]):
        r = src_row + 2 + i
        for c, val in ((1, s["name"]), (2, s["path"]), (4, s["mtime"]), (6, s["used"])):
            ws.cell(r, c, val)
        row_fill = PatternFill("solid", fgColor="F8FAFC" if i % 2 == 0 else "FFFFFF")
        for c in range(1, 7):
            cell = ws.cell(r, c)
            cell.font = Font(name=FONT_FAMILY, size=9, color="1E293B")
            cell.fill = row_fill
            cell.border = THIN_BORDER
            cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
        ws.merge_cells(start_row=r, start_column=2, end_row=r, end_column=3)
        ws.merge_cells(start_row=r, start_column=4, end_row=r, end_column=5)
        src_lines = max(
            text_line_count(s["name"], widths[0]),
            text_line_count(s["path"], widths[1] + widths[2]),
            text_line_count(s["mtime"], widths[3] + widths[4]),
            text_line_count(s["used"], widths[5]),
            1,
        )
        ws.row_dimensions[r].height = max(30, min(90, src_lines * 13.5 + 8))

    # Section 4: notes
    note_row = src_row + 2 + len(ctx["sources"]) + 2
    ws.cell(note_row, 1, "四、字段口径与使用说明").font = Font(name=FONT_FAMILY, size=12, bold=True, color=ACCENT["neutral"])
    sd_ctx = ctx.get("sd") or {"rows": []}
    sp_ctx = ctx.get("sp") or {"rows": [], "counts": {}}
    wp_ctx = ctx.get("wp") or {"rows": [], "counts": {}}
    sd_total = len(sd_ctx["rows"])
    sd_kinds = collections.Counter(r["kind_cn"] for r in sd_ctx["rows"])
    sd_event = sum(1 for r in sd_ctx["rows"] if r.get("in_event_json"))
    sp_counts_txt = " / ".join(f"{k} {v}" for k, v in sp_ctx.get("counts", {}).items())
    wp_counts_txt = " / ".join(f"{k} {v}" for k, v in wp_ctx.get("counts", {}).items())
    notes = [
        "1. 数据表版式：第 1 行分类标题、第 2 行口径/来源说明、第 3 行起为表头与数据。01 / 01B / 02A / 02C / 03 / 03C / 03D / 03E / 04 / 04A / 05 / 06 / 07 为 Excel 表格（共 13 个，带筛选/排序/冻结表头与关键列）；01A 怪物技能、02 改造件、03A 附魔条款、03B 附魔参数为分组合并视图（不挂筛选），需要筛选时请用对应平表 01 / 02C / 03D / 03E / 06 / 07；改源入口与重生成流程见 00A 修改指南。",
        "2. 主表与明细通过稳定 ID 关联：怪物 = C++类名 / 中文名；改造件 = 改造归属 + 武器块 + 改造槽位 + 改造件ID；附魔 = 附魔ID / 道具ID；随机事件 = 事件ID；Buff = 状态ID（status_effects type）。",
        "3. 怪物派生数值（减伤率 / 等效HP / 含盾EHP / 实得经验 / 灵魂 / 技能对玩家实伤）按原审计表公式重算固化；玩家基线：矿洞 Lv8（HP330/物防47/魔防38），树篱迷宫 Lv12（HP410/物防69/魔防56）。",
        "4. 改造件：枪械来自 2026-12-27 枪械改造件总表（130 词条 + 629 可装组合）；弓 / 近战 / 战锤 / 盾牌 / 法杖 / 生产工具来自 18 份 ColdSteelData 目录 JSON，公共库与借用列已合并并按武器过滤；未标注品阶的普通件按统一规则推算解锁魂费。归属口径：仅 1 件武器可用 = 专属改造，≥2 件武器共用 = 通用改造；02 按专属/通用分区并按同武器或同武器组合纵向合并，02C 为同源同序的 359 条可筛选平表。",
        "5. 随机事件：以桌面最新主表（非“副本”）为准，合并「02 逐事件映射」与「08 树篱迷宫」并按事件ID去重；成功/失败对话与代价为原表逐字内容；档位与奖励模型合并「01 判定标准 + 05 奖励预算」。",
        f"6. Buff/Debuff：status_effects.json 当前 {sd_total} 条状态全部收录（{sd_kinds.get('增益', 0)} 增益 / {sd_kinds.get('减益', 0)} 减益 / {sd_kinds.get('冷却/特殊', 0)} 冷却或特殊）；其中 {sd_event} 条随机事件 Buff 与 dungeon_event_buffs.json 按 type 合并，补充触发条件、持续场次与结构化 effects。",
        f"7. 色块规则：改造归属（专属=蓝 / 通用=绿）、改造品阶（传说=红 / 特殊=金 / 普通=蓝 / 原厂=灰）；物品稀有度（{RARITY_LEGEND}）；怪物阶级（Boss 红 / Lord 紫 / Elite 橙 / Normal 绿）、事件灯色（红 / 金）、Buff 类别（增益绿 / 减益红 / 冷却灰）；颜色列按原始色值填充。",
        "8. 修改方式：先看 00A 修改指南——只改权威源表 / JSON（不要直接改本工作簿，重生成会覆盖）；关闭正在占用本文件的 Excel / WPS 后运行 `python -X utf8 Tools\\DesignDatabase\\build_game_database_xlsx.py` 重生成，再运行 `validate_game_database_xlsx.py` 复核；本工作簿不反向修改任何源表。",
        "9. 可视化辅助：01 的含盾物理EHP / 单次最高爆发、01A 的占玩家HP比例带数据条；04A 的 Lv1~Lv40 成功率带红-黄-绿刻度；各可筛选表已冻结关键身份列，长文列已按内容自动加高避免截断。",
        f"10. 材料·食物·素材（06）：收录 items.json 的 material / consumable / ammo 与强化材料共 {len(sp_ctx.get('rows', []))} 条（{sp_counts_txt}）；分类列自动填入并按大类着色；品阶复用六档色块；效果摘要取源 stats / useEffect / buffs，配方与获取来源由 ColdSteelData 配方 / 种植 JSON 反查生成，并保留图标与模型资源路径。",
        f"11. 武器基础面板与射程（07）：收录全游戏 {len(wp_ctx.get('rows', []))} 件武器与工具基础面板（{wp_counts_txt}），直读 gunsmith.json / bows.json / items.json / staffs.json / production_tools.json / combat-weapon-formulas.json；远程武器展示有效射程（1×内 100% 满伤）与满衰减距离（2×处 10% 锁底），弓箭在有效射程内零下坠零衰减。",
    ]
    note_width_total = sum(widths[:6])
    for i, text in enumerate(notes):
        r = note_row + 1 + i
        ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=6)
        cell = ws.cell(r, 1, text)
        cell.font = Font(name=FONT_FAMILY, size=9.5, color="1E293B")
        cell.alignment = Alignment(horizontal="left", vertical="top", wrap_text=True, indent=1)
        cell.fill = PatternFill("solid", fgColor="F8FAFC" if i % 2 == 0 else "FFFFFF")
        cell.border = THIN_BORDER
        ws.row_dimensions[r].height = max(30, min(120, text_line_count(text, note_width_total) * 14 + 10))

    # global legend block right side under chart
    leg_row = 26
    ws.cell(leg_row, 8, "色块图例").font = Font(name=FONT_FAMILY, size=10, bold=True, color=ACCENT["neutral"])
    legends = [
        ("专属改造", "DBEAFE", "1E40AF"),
        ("通用改造", "DCFCE7", "166534"),
        ("传说级改造", "FDE2E1", "9B1C1C"),
        ("特殊改造", "FEF3C7", "854D0E"),
        ("普通改造", "E0F2FE", "075985"),
        ("原厂默认", "E5E7EB", "374151"),
        ("分类·材料（靛蓝）", "E0E7FF", "3730A3"),
        ("分类·食物（橙）", "FFEDD5", "9A3412"),
        ("分类·素材（绿）", "DCFCE7", "166534"),
        ("分类·消耗品（粉）", "FCE7F3", "9D174D"),
        *((f"物品·{tier.label}（{tier.color}）", *BADGE_COLORS[tier.color]) for tier in TIERS),
        ("Boss", "FDE2E1", "9B1C1C"),
        ("Lord", "EDE9FE", "5B21B6"),
        ("Elite", "FEF3C7", "92400E"),
        ("Normal", "DCFCE7", "166534"),
        ("红色高危事件", "FEE2E2", "B91C1C"),
        ("金色常规事件", "FEF3C7", "92400E"),
        ("增益 Buff", "DCFCE7", "166534"),
        ("减益 Debuff", "FEE2E2", "991B1B"),
    ]
    for i, (label, bg, fg) in enumerate(legends):
        cell = ws.cell(leg_row + 1 + i, 8, label)
        badge_fill(cell, bg, fg)
        cell.border = THIN_BORDER
        ws.merge_cells(start_row=leg_row + 1 + i, start_column=8, end_row=leg_row + 1 + i, end_column=9)

    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True


def build_modify_guide(wb, ctx):
    """Create 00A modification guide sheet at index 1."""
    ws = wb.create_sheet("00A 修改指南（数据源与重生成）", 1)
    ws.sheet_view.showGridLines = False
    ws.sheet_view.zoomScale = 95
    ws.sheet_properties.tabColor = ACCENT["neutral"]
    widths = [16, 26, 42, 16, 30, 58]
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ncols = 6
    banner(
        ws,
        "00A 修改指南 · 改哪里 / 怎么改 / 如何重生成与复核",
        "本工作簿是源表与 JSON 的只读汇总快照：要修改数值 / 文案，请修改下方权威源文件，再运行生成脚本；直接修改本工作簿会在下次重生成时被覆盖。",
        ncols, "neutral",
    )
    ws.row_dimensions[2].height = 34

    md, mod, en, ev, sd = ctx["md"], ctx["mod"], ctx["en"], ctx["ev"], ctx["sd"]
    sp = ctx.get("sp") or {"rows": [], "counts": {}, "items_path": DATA_ROOT / "items.json", "recipe_files": []}
    wp = ctx.get("wp") or {"rows": [], "counts": {}, "gunsmith_path": DATA_ROOT / "gunsmith.json", "bows_path": DATA_ROOT / "bows.json", "formulas_path": DATA_ROOT / "combat-weapon-formulas.json"}
    dex_rate, hands_rate = en["reload_rates"]

    def style_table_header(row_idx, labels, merges=()):
        # labels: list of (start_col, text); merges: list of (start_col, end_col)
        for cidx, text in labels:
            ws.cell(row_idx, cidx, text)
        for cidx in range(1, ncols + 1):
            cell = ws.cell(row_idx, cidx)
            cell.font = Font(name=FONT_FAMILY, size=9.5, bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="1F2937")
            cell.border = THIN_BORDER
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        for c1, c2 in merges:
            ws.merge_cells(start_row=row_idx, start_column=c1, end_row=row_idx, end_column=c2)
        ws.row_dimensions[row_idx].height = 28

    def section_title(row_idx, text):
        ws.merge_cells(start_row=row_idx, start_column=1, end_row=row_idx, end_column=ncols)
        cell = ws.cell(row_idx, 1, text)
        cell.font = Font(name=FONT_FAMILY, size=12, bold=True, color=ACCENT["neutral"])
        cell.alignment = Alignment(horizontal="left", vertical="center")
        ws.row_dimensions[row_idx].height = 28

    # ---- Section 1: data source / edit entry table
    section_title(4, "一、七大分类：改哪里、对应哪些工作表")
    style_table_header(5, [(1, "分类"), (2, "对应工作表"), (3, "权威源文件 / 目录"), (4, "源格式"),
                           (5, "修改方式"), (6, "关键字段 / 自动派生 / 注意事项")])
    entries = [
        (
            "① 怪物", "01 / 01A / 01B", str(md["source"]), "Excel 源表",
            "用 Excel / WPS 打开源表直接改，保存后重生成",
            "读取 01 / 02 / 07 / 08 / 09 表；减伤率、EHP、含盾 EHP、实得经验 / 灵魂、技能实伤由脚本按公式重算，勿在数据库手改；01A 按怪物名称 / 类名自动分组。",
        ),
        (
            "② 枪械改造件", "02 / 02A / 02B / 02C", str(mod["gun_source"]), "Excel 源表（2026-12-27 快照）",
            "先用现有枪械总表导出流程刷新，再重生成",
            "读取「全量一表汇总」（130 条）与「分枪械完整清单」（629 条）；专属 / 通用按可用武器数自动判定；同一 opt_id 的通用 / 专属变体按实际适用武器匹配。若 gunsmith.json 有更新，先刷新本表再重生成。",
        ),
        (
            "② 其他 6 类改造件", "02 / 02A / 02B / 02C",
            str(DATA_ROOT) + r"\*-gunsmith.json + common/shared/options + items.json",
            "JSON（UTF-8）", "用支持 UTF-8 的编辑器修改 JSON，保存后重生成",
            "18 份改造目录 JSON 合并公共库 / 借用列（options_column、options_library、excluded_options、option_copy）并按武器过滤；设计图匹配 items.json 的 mod_plan_*；未标 tier 的普通件按统一规则推算解锁魂费。",
        ),
        (
            "③ 附魔与强化", "03 / 03A / 03B / 03C / 03D / 03E",
            str(en["enh_path"]) + " + items.json + skills.json\n" + str(TERMS_PATH) + "\n" + str(RELOAD_HEADER), "JSON / C++", "修改目录后重生成。修改 C++ 规则时同步构建 Editor。",
            "附魔消耗读取 enhancement.json 的 dust。出售所得读取 items.json 的 sell_souls，每张按全额结算灵魂。稀有度和适用限制共用 ItemDisplayTerms.h。第四节列出稀有度，第五节列出消耗与售价。03C 和第六节使用枪械换弹系数与巧手参数。",
        ),
        (
            "④ 随机事件", "04 / 04A / 04B",
            str(ev["source"]) + "（桌面最新主表；排除“副本”与备份）", "Excel 源表", "改桌面主表后重生成",
            "读取「02 逐事件映射」+「08 树篱迷宫」并按事件ID去重；档位 / 奖励合并「01 判定标准」+「05 奖励预算」；脚本按修改时间取桌面最新主表，勿留有更新的“副本”。",
        ),
        (
            "⑤ Buff / Debuff", "05 / 05A",
            str(sd["se_path"]) + " + dungeon_event_buffs.json", "JSON（UTF-8）", "改 JSON 后重生成",
            f"status_effects.json 当前 {len(sd['rows'])} 条状态全部收录（{collections.Counter(r['kind_cn'] for r in sd['rows']).get('增益', 0)} 增益 / {collections.Counter(r['kind_cn'] for r in sd['rows']).get('减益', 0)} 减益 / {collections.Counter(r['kind_cn'] for r in sd['rows']).get('冷却/特殊', 0)} 冷却或特殊）；其中 {sum(1 for r in sd['rows'] if r.get('in_event_json'))} 条随机事件 Buff 与 dungeon_event_buffs.json 按 type 合并触发条件、持续战斗场次与结构化 effects。",
        ),
        (
            "⑥ 材料·食物·素材", "06 材料、食物、素材数据库",
            str(sp["items_path"]) + " + ColdSteelData 配方 / 种植 JSON\n（cooking / campfire / alchemy / ammo-crafting / crafting / forging / smelting / woodworking / tailoring / planting_rules）",
            "JSON（UTF-8）", "改 items.json 或对应配方 / 种植 JSON 后重生成",
            f"收录 material / consumable / ammo 与强化材料共 {len(sp['rows'])} 条（" + " / ".join(f"{k} {v}" for k, v in sp["counts"].items()) + "）；分类列按大类自动填入并着色；品阶沿用第四节稀有度色块；效果摘要取源 stats / useEffect / buffs，配方 / 获取来源由配方与种植 JSON 反查生成；保留图标与模型资源路径。",
        ),
        (
            "⑦ 武器基础面板与射程", "07 武器基础面板与射程数据库",
            str(wp["gunsmith_path"]) + "\n+ bows.json / items.json / staffs.json / production_tools.json / combat-weapon-formulas.json",
            "JSON（UTF-8）", "改 gunsmith.json / bows.json / combat-weapon-formulas.json 等源 JSON 后重生成",
            f"收录全游戏武器与工具基础面板共 {len(wp['rows'])} 条（" + " / ".join(f"{k} {v}" for k, v in wp["counts"].items()) + "）；直读有效射程、2×满衰减距离、弹速/箭速、公式基础伤害与强化/属性成长、射速/蓄力、弹容、换弹与削韧标记；修改弓箭 range_cm 时须同步递增 bow_traits_revision 以刷新旧存档。",
        ),
    ]
    row_cursor = 6
    for i, vals in enumerate(entries):
        r = row_cursor + i
        for cidx, val in enumerate(vals, 1):
            cell = ws.cell(r, cidx, val)
            cell.font = Font(name=FONT_FAMILY, size=9.5, bold=(cidx == 1), color="1E293B")
            cell.fill = PatternFill("solid", fgColor="F8FAFC" if i % 2 == 0 else "FFFFFF")
            cell.border = THIN_BORDER
            cell.alignment = Alignment(horizontal="center" if cidx == 1 else "left", vertical="top", wrap_text=True)
        ws.cell(r, 1).fill = PatternFill("solid", fgColor=SECTION_FILLS["neutral"])
        ws.cell(r, 1).alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        max_lines = max(
            [text_line_count(str(v), widths[idx - 1]) for idx, v in enumerate(vals, 1) if v] or [1]
        )
        ws.row_dimensions[r].height = max(30, min(140, max_lines * 13.2 + 8))
    row_cursor = row_cursor + len(entries) + 2

    # ---- Section 2: step-by-step workflow
    section_title(row_cursor, "二、修改与重生成流程（按顺序执行）")
    row_cursor += 1
    style_table_header(row_cursor, [(1, "步骤"), (3, "操作说明")], merges=[(1, 2), (3, 6)])
    row_cursor += 1
    steps = [
        ("1. 关闭占用", "先关闭正在打开本工作簿的 Excel / WPS；否则新文件会因文件被占用而无法覆盖写入正式路径。"),
        ("2. 改权威源", "按上表修改权威源 Excel / JSON 并保存（JSON 使用 UTF-8）。不要直接修改本工作簿中的数据，重生成会覆盖。"),
        ("3. 重生成", r"在工程根 D:\FPS3D\FPSGAME 运行：python -X utf8 Tools\DesignDatabase\build_game_database_xlsx.py"
                       r"（默认写入 Docs\Database 正式工作簿并自动同步更新至桌面主表 C:\Users\allan\Desktop\FPSGAME_游戏设计数据库.xlsx；后续查阅与更新统一以该桌面文件为准；可在命令末尾加候选路径仅输出候选，不覆盖正式与桌面文件）。"),
        ("4. 自动复核", r"运行：python -X utf8 Tools\DesignDatabase\validate_game_database_xlsx.py"
                       r"；全部通过会显示 ALL CHECKS PASSED 与检查项数；失败会列出具体工作表 / 行 / 键差异。"),
    ]
    step_detail_width = widths[2] + widths[3] + widths[4] + widths[5]
    for label, detail in steps:
        r = row_cursor
        ws.cell(r, 1, label)
        ws.cell(r, 3, detail)
        for cidx in range(1, ncols + 1):
            cell = ws.cell(r, cidx)
            cell.border = THIN_BORDER
            cell.fill = PatternFill("solid", fgColor="F8FAFC")
            cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True, indent=1)
        ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=2)
        ws.merge_cells(start_row=r, start_column=3, end_row=r, end_column=6)
        ws.cell(r, 1).font = Font(name=FONT_FAMILY, size=9.5, bold=True, color="FFFFFF")
        ws.cell(r, 1).fill = PatternFill("solid", fgColor="374151")
        ws.cell(r, 1).alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        ws.cell(r, 3).font = Font(name=FONT_FAMILY, size=9.5, color="1E293B")
        lines = max(text_line_count(detail, step_detail_width), 1)
        ws.row_dimensions[r].height = max(28, min(80, lines * 14 + 10))
        row_cursor += 1
    row_cursor += 1

    # ---- Section 3: reading conventions
    section_title(row_cursor, "三、读表约定与可视化辅助")
    row_cursor += 1
    style_table_header(row_cursor, [(1, "项目"), (2, "说明")], merges=[(2, 6)])
    row_cursor += 1
    conventions = [
        ("可筛选表（Excel 表格）", "01 / 01B / 02A / 02C / 03 / 03C / 03D / 03E / 04 / 04A / 05 / 06（共 12 个，带筛选、排序、冻结表头与关键身份列）。"),
        ("分组合并视图（无筛选）", f"01A 怪物技能（41 怪 / 167 条）、02 改造件（专属 42 块 / 通用 35 块）、03A 附魔条款（{len(en['master'])} 张 / {len(en['clauses'])} 条）、03B 附魔参数（{len(en['master'])} 张 / {len(en['params'])} 条）；需要筛选 / 排序时请用对应平表 01 / 02C / 03D / 03E。"),
        ("统计与图表", "00 首页：分类总览 + 柱状图；02B：改造件统计（2 张图）；04A：T1~T10 成功率 + 柱状图；04B：随机事件统计（2 张图）；05A：Buff / Debuff 统计（2 张图）。"),
        ("可视化标记", "01：含盾物理EHP（蓝条）/ 单次最高爆发（橙条）数据条；01A：占玩家HP比例（红条）数据条；04A：Lv1~Lv40 成功率红-黄-绿刻度；04A 档位 T1 绿色、T2~T10 金色。"),
        ("材料·食物·素材", f"06 共 {len(sp['rows'])} 条（" + " / ".join(f"{k} {v}" for k, v in sp["counts"].items()) + "）：分类单元格按 材料（靛蓝）/ 食物（橙）/ 素材（绿）/ 消耗品（粉）着色；品阶沿用第四节六档色块；配方与获取来源由各配方 / 种植 JSON 反查，图标与模型路径原样保留。"),
        ("缺失值与颜色", "「—」表示源表未提供或不适用。物品稀有度见下表。改造件品阶、怪物阶级、事件灯色及状态分类各自独立。"),
        ("基础通用附魔卷轴", "同一系列以Ⅰ～Ⅵ区分六档，名称末尾使用全角括号。03 的 T、U 列可按卷轴类型和系列键筛选。适用范围由各卷轴决定，同槽替换。轻便的提升近战攻击速度，灵活的提升枪械换弹速度，均每档增加 3%，最高 +18%。"),
        ("鞋子、枪弓与法器", "极速的仅限鞋子，移动速度 +2%～+12%。具有远见的仅限枪械或弓，有效射程 +10%～+35%。魔力充沛的仅限法杖或魔法书，魔法技能冷却 -4%～-24%。当前武器组的法杖与魔法书加成相加。"),
        ("附魔参数", "03E 的原始值保留源数据类型。暴击率按键换算，例如 critRate = 0.05 显示 +5%，frostHawkCriticalChanceAdd = 20 显示 +20%。标准显示值用于同属性比较。"),
        ("速度换算", f"轻便的受近战攻速上限约束。枪械每点有效敏捷增加 {dex_rate:.1%} 换弹速度。灵活的与其他换弹速度增量相加。普通、空仓和双持各自按对应枪械的配件修正耗时计算。"),
        ("数据性质", "全部为生成时快照（非 Excel 公式），不反向修改源表；派生数值与分组由 build_game_database_xlsx.py 计算，一致性由 validate_game_database_xlsx.py 校验。"),
    ]
    conv_width_total = sum(widths[1:6])
    for i, (label, detail) in enumerate(conventions):
        r = row_cursor + i
        ws.cell(r, 1, label)
        ws.cell(r, 2, detail)
        for cidx in range(1, ncols + 1):
            cell = ws.cell(r, cidx)
            cell.font = Font(name=FONT_FAMILY, size=9.5, bold=(cidx == 1), color="1E293B")
            cell.fill = PatternFill("solid", fgColor="F8FAFC" if i % 2 == 0 else "FFFFFF")
            cell.border = THIN_BORDER
            cell.alignment = Alignment(horizontal="center" if cidx == 1 else "left", vertical="center", wrap_text=True)
        ws.cell(r, 1).fill = PatternFill("solid", fgColor=SECTION_FILLS["neutral"])
        ws.merge_cells(start_row=r, start_column=2, end_row=r, end_column=6)
        lines = max(text_line_count(detail, conv_width_total), 1)
        ws.row_dimensions[r].height = max(26, min(70, lines * 14 + 8))

    row_cursor += len(conventions) + 1
    section_title(row_cursor, "四、物品稀有度对照（含附魔卷轴）")
    row_cursor += 1
    style_table_header(row_cursor, [(1, "稀有度档位"), (2, "稀有度键"), (3, "稀有度"),
                                    (4, "颜色"), (5, "游戏界面色值（sRGB）"), (6, "附魔卷轴种类数")])
    counts = collections.Counter(row[7] for row in en["master"])
    for tier in TIERS:
        r = row_cursor + tier.rank
        for col, value in enumerate((tier.rank, tier.key, tier.label, tier.color, "#" + tier.srgb, counts[tier.label]), 1):
            cell = ws.cell(r, col, value)
            cell.font = Font(name=FONT_FAMILY, size=10, color="1E293B")
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.border = THIN_BORDER
            cell.fill = PatternFill("solid", fgColor="F8FAFC" if tier.rank % 2 else "FFFFFF")
            if col in (3, 4):
                enchant_rarity_style(cell, tier.label)
        ws.row_dimensions[r].height = 24

    row_cursor += len(TIERS) + 2
    section_title(row_cursor, "五、附魔卷轴出售所得与附魔消耗")
    row_cursor += 1
    style_table_header(row_cursor, [(1, "档位"), (2, "稀有度"), (3, "出售所得（灵魂/张）"),
                                    (4, "附魔消耗\n（魔法粉尘/次）"), (5, "卷轴种类数"), (6, "卷轴名称")])
    ws.row_dimensions[row_cursor].height = 40
    for tier in TIERS:
        r = row_cursor + tier.rank
        souls, dust = en["economics"].get(tier.key, ("—", "—"))
        names = "、".join(row[2] for row in en["master"] if row[7] == tier.label) or "—"
        for col, value in enumerate((tier.rank, tier.label, souls, dust, counts[tier.label], names), 1):
            cell = ws.cell(r, col, value)
            cell.border = THIN_BORDER
            cell.alignment = Alignment(horizontal="left" if col == 6 else "center", vertical="center", wrap_text=True)
            cell.fill = PatternFill("solid", fgColor="F8FAFC" if tier.rank % 2 else "FFFFFF")
            cell.font = Font(name=FONT_FAMILY, size=10, color="1E293B")
            if col == 2:
                enchant_rarity_style(cell, tier.label)
            elif col in (3, 4):
                cell.number_format = "#,##0"
                cell.font = Font(name=FONT_FAMILY, size=10, bold=True, color="075985" if col == 3 else "5B21B6")
                cell.fill = PatternFill("solid", fgColor="F0F9FF" if col == 3 else "F5F3FF")
        ws.row_dimensions[r].height = max(28, text_line_count(names, widths[5] - 3) * 16 + 10)

    row_cursor += len(TIERS) + 2
    section_title(row_cursor, "六、枪械换弹速度加算示例（配件修正后耗时均为 3.00 秒）")
    row_cursor += 1
    style_table_header(row_cursor, [(1, "总敏捷"), (2, "敏捷换弹加成"), (3, "其他换弹速度增量合计"),
                                    (4, "速度倍率"), (5, "换弹耗时（秒）"), (6, "示例配置")])
    # The other equipped speed increments are scenario inputs, independent
    # of the weapon's time coefficients. The skill and scroll read live data.
    nimble = next(s["effects"]["firearmReloadSpeedBonus"] for s in en["scrolls"]
                  if s.get("series") == "nimble" and s.get("rank") == 6)
    regular = 20 * hands_rate + .25
    for i, (dex, other, note) in enumerate((
        (10, 0, "无其他加成"),
        (70, regular, "巧手 20 级，装备与套装合计 +25%"),
        (70, regular + nimble, "巧手 20 级，装备与套装合计 +25%，灵活的（Ⅵ）"),
        (150, regular + nimble, "同上，仅提高总敏捷"),
    ), 1):
        speed = 1 + dex * dex_rate + other
        r = row_cursor + i
        for col, value in enumerate((dex, dex * dex_rate, other, speed, 3 / speed, note), 1):
            cell = ws.cell(r, col, value)
            cell.border = THIN_BORDER
            cell.alignment = Alignment(horizontal="left" if col == 6 else "center", vertical="center", wrap_text=True)
            cell.font = Font(name=FONT_FAMILY, size=10, bold=col == 5, color="5B21B6" if col == 5 else "1E293B")
            cell.fill = PatternFill("solid", fgColor="EDE9FE" if col == 5 else "F8FAFC" if i % 2 else "FFFFFF")
            if col in (2, 3):
                cell.number_format = '0.0%'
            elif col == 4:
                cell.number_format = '0.00"×"'
            elif col == 5:
                cell.number_format = '0.000'
        ws.row_dimensions[r].height = max(30, text_line_count(note, widths[5] - 3) * 16 + 10)

    vaults, plan_chance, a762_chance, ebony_count, gold_count = boss_vault_rules()
    normal, hidden = vaults["Standard"], vaults["Construct"]
    row_cursor += 6
    section_title(row_cursor, "七、白崖深窟 R12 最终宝箱")
    row_cursor += 1
    style_table_header(row_cursor, [(1, "奖励"), (2, "安娜或帕维尔"), (3, "魔晶构造体"),
                                    (4, "单位"), (5, "发放条件"), (6, "说明")])
    rewards = [
        ("强化石", normal[0], hidden[0], "个", "必得", "两条路线均不发放锻造合金坯或灵魂。"),
        ("魔法粉尘", normal[1], hidden[1], "份", "必得", "击败本局隐藏首领魔晶构造体时按隐藏档结算。"),
        ("附魔卷轴", 1, 1, "张", "必得", "先按下表选稀有度，再从该档全部卷轴中等概率抽一张。"),
        ("首通图纸", 1, 1, "张", "开箱者无首通记录", "魔晶双手剑制作图纸。首通也参与下方额外图纸抽取。"),
        ("额外图纸", plan_chance, plan_chance, "概率", "命中时发 1 张", "苍蓝星辉·双手符文剑或符文战锤。优先未学习，学习状态相同时各半。"),
    ]

    def vault_row(values, probability=False, tier_label=False):
        nonlocal row_cursor
        row_cursor += 1
        for col, value in enumerate(values, 1):
            cell = ws.cell(row_cursor, col, value)
            cell.border = THIN_BORDER
            cell.alignment = Alignment(horizontal="left" if col == 6 else "center", vertical="center", wrap_text=True)
            cell.font = Font(name=FONT_FAMILY, size=10, bold=col in (2, 3), color="1E293B")
            cell.fill = PatternFill("solid", fgColor={2: "EEF2FF", 3: "FEF3C7"}.get(col, "F8FAFC"))
            if tier_label and col == 1:
                enchant_rarity_style(cell, value)
            if probability and col in (2, 3):
                cell.number_format = "0%"
        ws.row_dimensions[row_cursor].height = max(35, text_line_count(str(values[-1]), widths[5] - 3) * 16 + 10)

    for row in rewards:
        vault_row(row, probability=row[3] == "概率")
    row_cursor += 2
    style_table_header(row_cursor, [(1, "卷轴稀有度"), (2, "普通首领概率"), (3, "隐藏首领概率"),
                                    (4, "候选数"), (5, "稀有度键"), (6, "可抽取的卷轴")])
    for idx, tier in enumerate(TIERS):
        pool = [row[2] for row in en["master"] if row[7] == tier.label]
        standard_rate, hidden_rate = normal[2][idx], hidden[2][idx]
        if not standard_rate and not hidden_rate:
            continue
        vault_row((tier.label, standard_rate, hidden_rate, len(pool), tier.key, "、".join(pool)),
                  probability=True, tier_label=True)
    row_cursor += 1
    ws.merge_cells(start_row=row_cursor, start_column=1, end_row=row_cursor, end_column=6)
    source_note = ws.cell(row_cursor, 1, "来源　" + R12_HEADER.relative_to(PROJECT_ROOT).as_posix()
                          + "、MineCavernRewardChest.cpp、enhancement.json、items.json。仅适用于白崖深窟最终宝箱。")
    source_note.font = Font(name=FONT_FAMILY, size=9.5, color="52606D")
    source_note.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True, indent=1)
    ws.row_dimensions[row_cursor].height = 38

    row_cursor += 2
    section_title(row_cursor, "八、树篱迷宫领主宝箱与两座地牢的卷轴概率")
    row_cursor += 1
    style_table_header(row_cursor, list(enumerate(
        ("首领", "强化石", "魔法粉尘", "附魔卷轴", "额外材料", "改造设计图"), 1)))
    maze_rows = [
        ("Loadbearer", "负碑刑徒", "—", "—"),
        ("Rootseer", "魔眼菌丝树精", f"乌檀木芯 ×{ebony_count}、金锭 ×{gold_count}",
         f"{a762_chance:.0%} 概率获得「A762·魔力紫水晶能量系统」改造设计图 ×1"),
        ("HighPriest", "黑暗大祭司", "—", "必得随机传说改造设计图 ×1"),
    ]
    for key, name, materials, blueprint in maze_rows:
        stones, dust, _ = vaults[key]
        vault_row((name, stones, dust, 1, materials, blueprint))
        ws.cell(row_cursor, 4).number_format = '0" 张"'
        ws.row_dimensions[row_cursor].height = max(42, ws.row_dimensions[row_cursor].height)

    row_cursor += 2
    headings = ["卷轴稀有度", "矿洞普通", "矿洞隐藏"] + [row[1] for row in maze_rows]
    style_table_header(row_cursor, list(enumerate(headings, 1)))
    profiles = ["Standard", "Construct"] + [row[0] for row in maze_rows]
    for idx, tier in enumerate(TIERS):
        vault_row([tier.label] + [vaults[key][2][idx] for key in profiles], tier_label=True)
        for col in range(2, 7):
            cell = ws.cell(row_cursor, col)
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.number_format = '0%;-0%;"—"'
            cell.fill = PatternFill("solid", fgColor="EEF2FF" if col <= 3 else "E6F5F0")
    for note in (
        "每箱必得 1 张附魔卷轴。先按该列概率选稀有度，再从该档全部有效卷轴中等概率抽取。破折号表示概率为零。隐藏通道与主线宝箱分别抽取，联机全队共享每箱掉落。",
        "负碑刑徒和黑暗大祭司的通关宝箱均已移除锻造合金坯、层压木条、树脂胶包和圣泉白鸢尾。达成沙漏限时条件时，通关宝箱额外发放 1 张随机传说改造设计图。",
        "来源　" + R12_HEADER.relative_to(PROJECT_ROOT).as_posix() + "、MineCavernRewardChest.cpp。卷轴目录与稀有度见 03 系列工作表，隐藏通道宝箱另见 04 随机事件总表。",
    ):
        row_cursor += 1
        ws.merge_cells(start_row=row_cursor, start_column=1, end_row=row_cursor, end_column=6)
        cell = ws.cell(row_cursor, 1, note)
        cell.font = Font(name=FONT_FAMILY, size=10, color="334155")
        cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True, indent=1)
        ws.row_dimensions[row_cursor].height = 40

    casting = sp.get("casting") or iron_casting_rules()
    iron, copper, rescue = casting["iron"], casting["copper"], casting["rescue"]
    row_cursor += 2
    section_title(row_cursor, "九、赤岭铁矿场 · 合金坯铸造")
    row_cursor += 1
    style_table_header(row_cursor, list(enumerate(
        ("目标等级", "升级消耗 · 灵魂", "升级消耗 · 层压木条", "石材", "每日上限（块）", "满产用料（个人主仓）"), 1)))
    for level, (souls, strips, stone) in enumerate(casting["costs"], 1):
        vault_row((f"Lv.{level}", souls, strips, stone, level,
                   f"铁锭 ×{iron * level}、铜锭 ×{copper * level}"))
        ws.cell(row_cursor, 2).number_format = "#,##0"
        ws.cell(row_cursor, 5).fill = PatternFill("solid", fgColor="DCFCE7")
        ws.cell(row_cursor, 5).font = Font(name=FONT_FAMILY, size=11, bold=True, color="166534")
    totals = [sum(column) for column in zip(*casting["costs"])]
    vault_row(("满级累计", *totals, "满级 5 块/日", "升级者支付费用，全村共享等级。用料按玩家单独扣除。"))
    ws.cell(row_cursor, 2).number_format = "#,##0"
    rescued = "、".join(str(max(1, (level * rescue + 50) // 100)) for level in range(1, 6))
    for note in (
        f"配方　铁锭 ×{iron} + 铜锭 ×{copper} → 锻造合金坯 ×1。完成「重夺赤岭铁矿场」并修复矿场后，在修女的野外营地面板升级。新旧存档初始均为 Lv.0，个人铸造默认关闭。",
        "结算　矿石入仓后先冶炼，再铸造，最后供蒸汽工坊加工。铸造免燃料，只用个人主仓的金属锭。材料不足时按可加工数结算，仓满暂存，腾位后补发。",
        f"抢运　重装运铁车队满级，夜袭后达成次日午前抢运条件时，按 {rescue}% 折算当批上限。Lv.1～5 分别为 {rescued} 块。每块用料不变。",
        "来源　" + OUTPOST_HEADER.relative_to(PROJECT_ROOT).as_posix() + "、ColdSteelWarehouseModel.cpp。06 材料表可按物品 ID 查找 " + casting["output"] + "。",
    ):
        row_cursor += 1
        ws.merge_cells(start_row=row_cursor, start_column=1, end_row=row_cursor, end_column=6)
        cell = ws.cell(row_cursor, 1, note)
        cell.font = Font(name=FONT_FAMILY, size=10, color="334155")
        cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True, indent=1)
        ws.row_dimensions[row_cursor].height = 40

    row_cursor += 2
    section_title(row_cursor, "十、野外营地 · 首次修复费用、清剿条件与升级项目")
    for note in (
        "统一前置　修复能源魔晶后，在修女「村庄建设 → 生活」中用木材 ×20 和石块 ×20 重建酒馆。可提前探索、清怪，正式恢复和新购升级需要酒馆。接取委托与实地发现是两条路径。",
        "正式修复　清剿与剧情汇报可先完成。建设树显示库存、需求和缺口。发起人一次性支付，材料依次从背包、夹层和个人主仓扣除。全村共享成果，旧档已运营的营地不追缴。首次修复与后续升级分开计价。",
        "清剿进度　伐木场与采石场沿用旧档的七个位置。前六个对应森林狼，最后一个对应原版精英灰熊。已击杀的位置不再生成。队伍共享世界进度，原有修复状态和升级等级保留。",
        "高台狩猎小屋　感染者 ×3、突变体-3 ×1，可提前清剿，全队共享。重建酒馆并收复林道伐木场后，全员离开院落，在修女「村庄建设 → 生活」交付修复费用。16:35 发车后修复从次日供货。旧档已运营的小屋无需重打。",
        "翠影湖钓鱼小屋　可先清剿，再重建酒馆。与修女交谈，在「村庄建设 → 生活」手动修复。修复时所有玩家离开小屋中心 23 米范围。击杀进度按世界保存，旧档已修复的小屋无需再次清剿。",
        "硫磺矿场　可在重建酒馆前清剿。三个十字镐矿工、三个短锤矿工和顶梁搬运工共七个固定目标。全队共享进度，回修女处从「村庄建设 → 生活」交付修复费用。旧档已修复的矿场无需重新清剿。",
        "赤岭蒸汽工坊　可提前清剿，九个固定目标全队共享，工头援军不计。重建酒馆并修复硫磺矿场后，全员离开工坊中心 22 米范围，回修女处从「村庄建设 → 生活」交付修复费用。铁矿场未通车时由运硫车代送。",
    ):
        row_cursor += 1
        ws.merge_cells(start_row=row_cursor, start_column=1, end_row=row_cursor, end_column=6)
        cell = ws.cell(row_cursor, 1, note)
        cell.font = Font(name=FONT_FAMILY, size=10, color="334155")
        cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True, indent=1)
        ws.row_dimensions[row_cursor].height = 40
    row_cursor += 1
    prices = list(field_camp_prices())
    style_table_header(row_cursor, list(enumerate(("首次修复", "营地类型", "层压木条", "石材", "灵魂", "村庄建设栏目"), 1)))
    for line in prices:
        vault_row(line)
        ws.row_dimensions[row_cursor].height = 27
        for col in range(1, 7):
            cell = ws.cell(row_cursor, col)
            cell.fill = PatternFill("solid", fgColor=("FDF4DE" if line[4] else "EAF6F1") if col < 3 else "F7F9FC")
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            if col in (3, 4, 5):
                cell.number_format = "#,##0"
    vault_row(("全部营地", f"{len(prices)} 处", *(sum(line[i] for line in prices) for i in (2,3,4)), "不含酒馆与升级"))
    ws.row_dimensions[row_cursor].height = 28
    for col in range(1, 7):
        cell = ws.cell(row_cursor, col)
        cell.fill = PatternFill("solid", fgColor="D7E7F8")
        cell.font = Font(name=FONT_FAMILY, size=10, bold=True, color="183D61")
        cell.alignment = Alignment(horizontal="center", vertical="center")
    row_cursor += 2
    style_table_header(row_cursor, list(enumerate(
        ("营地", "任务与其他条件", "清剿或救援目标", "恢复方式", "注意事项", "升级项目"), 1)))
    for values in field_camp_rows():
        vault_row(values)
        ws.row_dimensions[row_cursor].height = max(56, max(
            text_line_count(value, widths[c] - 3) * 16 + 10 for c, value in enumerate(values)))
        ws.cell(row_cursor, 1).font = Font(name=FONT_FAMILY, size=10, bold=True, color="1E293B")
        ws.cell(row_cursor, 4).fill = PatternFill("solid", fgColor="FEF3C7" if values[3] == "未开放" else "DCFCE7")
    row_cursor += 1
    ws.merge_cells(start_row=row_cursor, start_column=1, end_row=row_cursor, end_column=6)
    cell = ws.cell(row_cursor, 1, "来源　VillageOutpostRepairs.h（首次修复价格）、OutpostWildlifeRoster.h、IronMineQuestTypes.h、ScientistRescueQuestTypes.h、TemperateVillagePlans.cpp、VillageOutpostUpgrades.h、VillageOutpostPersistence.cpp、HunterLodgeQuestRules.h、HunterLodgeOutpostSubsystem.cpp、FishingCabinQuestRules.h、FishingCabinFisher.cpp、SteamWorkshopQuestRules.h、SulfurMineQuestRules.h、SulfurMineOperationsSubsystem.cpp")
    cell.font = Font(name=FONT_FAMILY, size=9.5, color="52606D")
    cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True, indent=1)
    ws.row_dimensions[row_cursor].height = 36

    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    return ws


# --------------------------------------------------------------------------- 6. Materials / Food / Supplies
SUPPLY_CLASS_ORDER = ["材料", "食物", "素材", "消耗品"]
SUPPLY_CLASS_FILLS = {
    "材料": ("E0E7FF", "3730A3"),
    "食物": ("FFEDD5", "9A3412"),
    "素材": ("DCFCE7", "166534"),
    "消耗品": ("FCE7F3", "9D174D"),
}
FOOD_TYPES = {"食材", "调料", "食物", "菜肴", "酒饮", "饮料", "腐败食物"}
MATERIAL_TYPES = {"材料", "金属材料", "木工材料", "建材", "检修材料", "裁缝面料", "药剂材料", "制作部件", "高能魔晶", "强化材料"}
CONSUMABLE_TYPES = {"消耗品", "投掷物"}
SUPPLY_TYPE_ORDER = [
    "材料", "金属材料", "木工材料", "建材", "检修材料", "裁缝面料", "药剂材料", "制作部件", "高能魔晶", "强化材料",
    "食材", "调料", "食物", "菜肴", "酒饮", "饮料", "腐败食物",
    "弹药", "改造件设计图", "工程设计图", "机房设备", "检修工具", "文件材料", "文件收集物",
    "焚化区收集物", "生活区收集物", "电气收集物", "树篱迷宫关键遗物", "珍宝",
    "消耗品", "投掷物",
]
SUPPLY_RARITY_ORDER = {tier.label: tier.rank for tier in TIERS}
LOOT_GROUP_CN = {
    "documents": "文件资料",
    "maintenance": "检修 / 设施物资",
    "server_equipment": "机房设备",
    "alchemy": "药剂室",
    "daily_supplies": "日常用品",
}
LOOT_REGION_CN = {"staff_living": "员工生活区"}
USE_EFFECT_LABELS = {
    "hunger": "饥饿", "hydration": "水分", "sanity": "SAN",
    "maxHungerPercent": "饱食度上限%", "maxHpPercent": "最大生命值%", "hp": "生命",
    "mp": "魔法", "maxMpPercent": "最大魔法值%", "maxSanityPercent": "最大SAN值%",
    "alcohol": "醉酒度",
}


def _fmt_num(value):
    n = num_or_none(value)
    if n is None:
        return clean_cell(value)
    if isinstance(n, float) and n.is_integer():
        return int(n)
    return n


def _fmt_signed(value, unit: str = "") -> str:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return f"{value:+g}{unit}"
    return f"{value}{unit}"


def _supply_class(category: str, typ: str) -> str:
    if typ in FOOD_TYPES:
        return "食物"
    if typ in MATERIAL_TYPES or category == "enhancement":
        return "材料"
    if typ in CONSUMABLE_TYPES:
        return "消耗品"
    return "素材"


def _summarize_supply_effect(it: dict, cls: str, typ: str) -> str:
    parts = []
    stats = it.get("stats")
    if isinstance(stats, list):
        for st in stats:
            if isinstance(st, dict):
                n, v = clean_text(st.get("name")), clean_text(st.get("value"))
                if n and v:
                    parts.append(f"{n}：{v}")
            elif st:
                parts.append(clean_text(st))
    elif isinstance(stats, dict):
        for k, v in stats.items():
            parts.append(f"{k}：{v}")

    if not parts and isinstance(it.get("useEffect"), dict):
        for k, v in it["useEffect"].items():
            if isinstance(v, (dict, list)) or v is None:
                continue
            label = USE_EFFECT_LABELS.get(k, k)
            val = ("是" if v else "否") if isinstance(v, bool) else str(v)
            parts.append(f"{label}：{val}")

    desc = clean_text(it.get("desc") or it.get("description"))
    if cls == "食物":
        if not parts:
            if typ == "食材":
                parts.append("食材原料（可用于烹饪 / 烤制）")
            elif typ == "调料":
                parts.append("烹饪调味料")
            elif typ == "腐败食物":
                parts.append("不可食用（食物腐败产物）")
            elif "不能直接食用" in desc:
                parts.append("生食材原料（需烤制，不可直接食用）")
        elif typ == "食物" and "不能直接食用" in desc and not any("生食材" in p for p in parts):
            parts.insert(0, "生食材原料（需烤制，不可直接食用）")

    joined = "；".join(parts)
    buff_parts, buff_durs = [], []
    for b in it.get("buffs") or []:
        if not isinstance(b, dict):
            continue
        label = clean_text(b.get("label"))
        if not label or label in joined or any(label in p for p in parts):
            continue
        buff_parts.append(f"{label}{_fmt_signed(b.get('value'), clean_text(b.get('unit')) or '')}")
        if isinstance(b.get("duration"), (int, float)):
            buff_durs.append(b["duration"])
    if buff_parts:
        if buff_durs:
            d = _fmt_num(max(buff_durs))
            parts.append("增益：" + "、".join(buff_parts) + f"（{d} 秒）")
        else:
            parts.append("增益：" + "、".join(buff_parts))

    joined = "；".join(parts)
    if "菜肴增益" not in joined:
        dish_parts, dish_durs = [], []
        for b in it.get("dishBuffs") or []:
            if not isinstance(b, dict):
                continue
            label = clean_text(b.get("displayName")) or clean_text(b.get("statKey"))
            if not label:
                continue
            dish_parts.append(f"{label} {_fmt_signed(b.get('magnitude'), '%')}")
            if isinstance(b.get("durationSeconds"), (int, float)):
                dish_durs.append(b["durationSeconds"])
        if dish_parts:
            d = f"（{_fmt_num(max(dish_durs))} 秒）" if dish_durs else ""
            parts.append("菜肴增益：" + "、".join(dish_parts) + d)

    joined = "；".join(parts)
    if "保质期" not in joined and it.get("spoilDays") is not None:
        parts.append(f"保质期 {_fmt_num(it['spoilDays'])} 天")
    joined = "；".join(parts)
    mu = it.get("maxUses")
    if isinstance(mu, (int, float)) and mu > 1 and "可饮用次数" not in joined and "使用次数" not in joined:
        parts.append(f"可使用 {_fmt_num(mu)} 次")
    if it.get("abv") is not None and "酒精度" not in "；".join(parts):
        parts.append(f"酒精度 {_fmt_num(it['abv'])}%vol")
    if not parts and desc:
        first_sentence = desc.split("。")[0].strip()
        if first_sentence:
            parts.append(first_sentence if len(first_sentence) <= 48 else first_sentence[:47].rstrip() + "…")
    return "；".join(parts) if parts else "—"


def load_supply_data():
    items_path = DATA_ROOT / "items.json"
    items = json.loads(items_path.read_text(encoding="utf-8"))

    extra_names = {}
    for fname in ("bows.json", "staffs.json", "production_tools.json"):
        p0 = DATA_ROOT / fname
        if p0.is_file():
            try:
                d0 = json.loads(p0.read_text(encoding="utf-8"))
            except Exception:
                d0 = {}
            if isinstance(d0, dict):
                for k, v in d0.items():
                    if isinstance(v, dict) and v.get("name"):
                        extra_names.setdefault(clean_text(k), clean_text(v["name"]))
    ammo_rows = {}
    ammo_p = DATA_ROOT / "ammo_types.json"
    if ammo_p.is_file():
        try:
            d0 = json.loads(ammo_p.read_text(encoding="utf-8"))
        except Exception:
            d0 = {}
        for t in (d0.get("types") or []):
            if isinstance(t, dict) and t.get("id"):
                label = " ".join(x for x in (clean_text(t.get("group_name")), clean_text(t.get("name"))) if x)
                extra_names.setdefault(clean_text(t["id"]), label or clean_text(t["id"]))
                ammo_rows[clean_text(t["id"])] = t

    def item_name(iid):
        iid = clean_text(iid)
        v = items.get(iid)
        if isinstance(v, dict) and v.get("name"):
            return clean_text(v["name"])
        if iid in extra_names:
            return extra_names[iid]
        return iid

    def load_recipe_file(name):
        p = DATA_ROOT / name
        if not p.is_file():
            return {}
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            return d if isinstance(d, dict) else {}
        except Exception as exc:
            print(f"[warn] supply recipe source {name}: {exc}")
            return {}

    def normalize_inputs(raw):
        if isinstance(raw, dict):
            raw = [raw]
        out = []
        if isinstance(raw, list):
            for x in raw:
                if isinstance(x, dict) and clean_text(x.get("item")):
                    out.append((clean_text(x["item"]), _fmt_num(x.get("count", 1))))
        return out

    outputs_by_item = collections.defaultdict(list)
    usages_by_item = collections.defaultdict(list)
    used_recipe_files = []

    def add_recipe(station, product_name, inputs, out_id, out_count, suffix=""):
        out_id = clean_text(out_id)
        product_label = clean_text(product_name) or item_name(out_id) or out_id
        if out_id:
            inputs_txt = "、".join(f"{item_name(i)}×{cnt}" for i, cnt in inputs)
            arrow = f"{inputs_txt} → " if inputs_txt else ""
            outputs_by_item[out_id].append(f"{station}：{arrow}{product_label}×{out_count}{suffix}")
        for iid, cnt in inputs:
            usages_by_item[iid].append((station, product_label, cnt))

    # 1) cooking workbench
    d = load_recipe_file("cooking-recipes.json")
    recs = d.get("recipes") or []
    if recs:
        used_recipe_files.append("cooking-recipes.json")
    for r in recs:
        if not isinstance(r, dict):
            continue
        inputs = normalize_inputs(r.get("inputs"))
        out_id = clean_text(r.get("output"))
        out_cnt = _fmt_num(r.get("outputCount", r.get("count", 1)))
        method = clean_text(r.get("methodLabel") or r.get("method"))
        station = "厨台" + (f"·{method}" if method else "")
        name = clean_text(r.get("name")) or item_name(out_id)
        extras = []
        if r.get("cookSeconds") is not None:
            extras.append(f"{_fmt_num(r['cookSeconds'])} 秒")
        if clean_text(r.get("difficulty")):
            extras.append(clean_text(r.get("difficulty")))
        if r.get("requiredChefLevel") is not None:
            extras.append(f"厨师 Lv{_fmt_num(r['requiredChefLevel'])}")
        suffix = ("（" + "，".join(extras) + "）") if extras else ""
        add_recipe(station, name, inputs, out_id, out_cnt, suffix)

    # 2) campfire roasting
    d = load_recipe_file("campfire-recipes.json")
    recs = d.get("recipes") or []
    if recs:
        used_recipe_files.append("campfire-recipes.json")
    for r in recs:
        if not isinstance(r, dict) or r.get("enabled") is False:
            continue
        inputs = normalize_inputs(r.get("input"))
        out = r.get("output") if isinstance(r.get("output"), dict) else {}
        out_id = clean_text(out.get("item"))
        out_cnt = _fmt_num(out.get("count", 1))
        suffix = f"（{_fmt_num(r['seconds'])} 秒）" if r.get("seconds") is not None else ""
        add_recipe("篝火烤制", item_name(out_id), inputs, out_id, out_cnt, suffix)

    # 3) alchemy
    d = load_recipe_file("alchemy-recipes.json")
    recs = d.get("recipes") or []
    if recs:
        used_recipe_files.append("alchemy-recipes.json")
    for r in recs:
        if not isinstance(r, dict):
            continue
        inputs = normalize_inputs(r.get("inputs"))
        out_id = clean_text(r.get("output"))
        out_cnt = _fmt_num(r.get("count", 1))
        add_recipe("炼金锅", clean_text(r.get("name")) or item_name(out_id), inputs, out_id, out_cnt)

    # The steam press uses the gun bench catalog. Only non-standard items opt in by steam_tier.
    outpost_text = OUTPOST_HEADER.read_text(encoding="utf-8-sig")
    steam_items = {}

    # 4) ammo crafting / crafting / woodworking
    for fname, station in (
        ("ammo-crafting-recipes.json", "枪械工作台·弹药制造"),
        ("crafting-recipes.json", "工作台"),
        ("woodworking-recipes.json", "木工台"),
    ):
        d = load_recipe_file(fname)
        recs = d.get("recipes") or []
        if recs:
            used_recipe_files.append(fname)
        for r in recs:
            if not isinstance(r, dict):
                continue
            inputs = normalize_inputs(r.get("inputs"))
            out = r.get("output") if isinstance(r.get("output"), dict) else {}
            out_id = clean_text(out.get("item"))
            out_cnt = _fmt_num(out.get("count", 1))
            add_recipe(station, item_name(out_id), inputs, out_id, out_cnt)
            if fname == "ammo-crafting-recipes.json" and out_id in items:
                ammo = ammo_rows.get(out_id)
                if ammo is not None:
                    if not ammo.get("enabled", True):
                        continue
                    tier = {"蓝阶": 1, "红阶": 2}.get(ammo.get("tier_name"), 0)
                else:
                    tier = r.get("steam_tier")
                if tier in (0, 1, 2):
                    level = (1, 3, 4)[tier]
                    steam_items[out_id] = level
                    add_recipe(f"蒸汽工坊·个人排单 Lv.{level}", item_name(out_id), inputs, out_id, out_cnt)

    # 5) forging
    d = load_recipe_file("forging-recipes.json")
    recs = d.get("recipes") or []
    if recs:
        used_recipe_files.append("forging-recipes.json")
    for r in recs:
        if not isinstance(r, dict):
            continue
        inputs = normalize_inputs(r.get("inputs"))
        out_id = clean_text(r.get("output"))
        add_recipe("铁匠台", item_name(out_id), inputs, out_id, 1)

    # 6) smelting
    d = load_recipe_file("smelting-recipes.json")
    recs = d.get("recipes") or []
    if recs:
        used_recipe_files.append("smelting-recipes.json")
    for r in recs:
        if not isinstance(r, dict):
            continue
        inputs = normalize_inputs(r.get("input"))
        out = r.get("output") if isinstance(r.get("output"), dict) else {}
        out_id = clean_text(out.get("item"))
        out_cnt = _fmt_num(out.get("count", 1))
        suffix = f"（{_fmt_num(r['seconds'])} 秒）" if r.get("seconds") is not None else ""
        add_recipe("高炉", item_name(out_id), inputs, out_id, out_cnt, suffix)
        if out_id in ("sulfurCake", "leadIngot", "tungstenIngot"):
            is_cake = out_id == "sulfurCake"
            rule = "SulfurCakeLimit" if is_cake else "SulfurIngotLimit"
            cap = re.search(r"\b" + rule + r"\(int32 Rank\)\s*\{ return (\d+) \* FMath::Clamp\(Rank,0,(\d+)\)", outpost_text)
            if not cap:
                raise ValueError("无法读取硫磺矿场加工上限 " + rule)
            limits = "/".join(str(int(cap[1])*rank) for rank in range(1, int(cap[2])+1))
            title = "硫磺提纯" if is_cake else "附加精炼工程"
            add_recipe("硫磺矿场·"+title, item_name(out_id), inputs, out_id, out_cnt,
                       f"（每日上限 {limits} 块，免燃料，个人默认关闭。当天新矿优先，不足取个人主仓，满仓不补发）")

    # 7) tailoring (usage links only matter for materials; outputs can be non-supply equipment)
    d = load_recipe_file("tailoring-recipes.json")
    recs = d.get("recipes") or []
    if recs:
        used_recipe_files.append("tailoring-recipes.json")
    for r in recs:
        if not isinstance(r, dict):
            continue
        inputs = normalize_inputs(r.get("inputs"))
        if not inputs:
            continue
        out_id = clean_text(r.get("output"))
        name = clean_text(r.get("name")) or item_name(out_id)
        add_recipe("服装工作台", name, inputs, out_id, 1)

    # 8) farming (planting rules)
    d = load_recipe_file("planting_rules.json")
    crops = d.get("crops") or []
    if crops:
        used_recipe_files.append("planting_rules.json")
    for c in crops:
        if not isinstance(c, dict):
            continue
        out_id = clean_text(c.get("output_item"))
        if not out_id:
            continue
        in_id = clean_text(c.get("input_item")) or out_id
        in_cnt = _fmt_num(c.get("input_count", 1))
        out_cnt = _fmt_num(c.get("output_count", 1))
        growth = f"（{_fmt_num(c['growth_seconds'])} 秒）" if c.get("growth_seconds") is not None else ""
        outputs_by_item[out_id].append(f"种植地：{item_name(in_id)}×{in_cnt} → {item_name(out_id)}×{out_cnt}{growth}")

    casting = iron_casting_rules()
    casting_inputs = {"ironIngot": casting["iron"], "copperIngot": casting["copper"]}
    casting_recipe = f"赤岭铁矿场·合金坯铸造（铁锭 ×{casting['iron']} + 铜锭 ×{casting['copper']} → 锻造合金坯 ×1，Lv.1～5 每日上限 1～5 块，个人开关默认关闭，详见 00A 第九节）"

    def summarize_usages(entries):
        if not entries:
            return ""
        if len(entries) <= 3:
            return "用于：" + "、".join(f"{st}「{prod}」×{cnt}" for st, prod, cnt in entries)
        station_counts = collections.Counter(st for st, _, _ in entries)
        products = []
        for _, prod, _ in entries:
            if prod not in products:
                products.append(prod)
        shown = "、".join(products[:4])
        more = " 等" if len(products) > 4 else ""
        station_txt = "、".join(f"{st} {n} 条" for st, n in station_counts.most_common())
        return f"用于 {len(entries)} 条配方（{station_txt}）：{shown}{more}"

    selected = []
    for iid, it in items.items():
        if not isinstance(it, dict):
            continue
        cat = clean_text(it.get("category"))
        typ = clean_text(it.get("type"))
        if cat in ("material", "consumable", "ammo") or (cat == "enhancement" and typ == "强化材料"):
            cls = _supply_class(cat, typ)
            selected.append((iid, it, cat, typ, cls))

    def rarity_label(it):
        raw = clean_text(it.get("rarity"))
        tier = TIER_BY_KEY.get(raw)
        return tier.label if tier else (raw or "—")

    def sort_key(entry):
        iid, it, cat, typ, cls = entry
        rar_cn = rarity_label(it)
        return (
            SUPPLY_CLASS_ORDER.index(cls) if cls in SUPPLY_CLASS_ORDER else 99,
            SUPPLY_TYPE_ORDER.index(typ) if typ in SUPPLY_TYPE_ORDER else 99,
            SUPPLY_RARITY_ORDER.get(rar_cn, 99),
            clean_text(it.get("name")), iid,
        )

    selected.sort(key=sort_key)
    counts = collections.Counter()
    rows = []
    for idx, (iid, it, cat, typ, cls) in enumerate(selected, 1):
        counts[cls] += 1
        rarity_cn = rarity_label(it)
        desc = clean_text(it.get("desc") or it.get("description"))
        price = _fmt_num(it["price"]) if it.get("price") is not None else "—"
        sell = _fmt_num(it["sell_souls"]) if it.get("sell_souls") is not None else "—"
        stack_raw = it.get("stack_max", it.get("maxStack"))
        stack = _fmt_num(stack_raw) if stack_raw not in (None, "") else "—"
        if it.get("grid_w") is not None and it.get("grid_h") is not None:
            grid = f"{_fmt_num(it['grid_w'])}×{_fmt_num(it['grid_h'])}"
        else:
            grid = "—"
        spoil = _fmt_num(it["spoilDays"]) if it.get("spoilDays") is not None else "—"
        effect = _summarize_supply_effect(it, cls, typ)
        if iid in steam_items and iid in ammo_rows:
            spec = ammo_rows[iid]
            scale = _fmt_num(spec.get("damage_multiplier", 1))
            pierce = _fmt_num(100 * spec.get("physical_armor_penetration", 0))
            fields = [f"弹种伤害 ×{scale}", f"物理护甲穿透 {pierce}%"]
            if spec.get("target_penetration", 0):
                fields.append(f"额外穿过目标 {spec['target_penetration']} 个")
            if spec.get("range_multiplier", 1) != 1:
                fields.append(f"射程 ×{_fmt_num(spec['range_multiplier'])}")
            if effect and effect != "—":
                fields.append(effect)
            effect = " ｜ ".join(fields)
        src_parts = []
        outs = outputs_by_item.get(iid, [])
        if outs:
            src_parts.append("获取：" + " ｜ ".join(outs[:3]) + (" ｜ …" if len(outs) > 3 else ""))
        else:
            lg, lr = clean_text(it.get("loot_group")), clean_text(it.get("loot_region"))
            if lg or lr:
                label = LOOT_GROUP_CN.get(lg, lg) if lg else ""
                if lr:
                    label += ("·" if label else "") + LOOT_REGION_CN.get(lr, lr)
                src_parts.append(f"获取：探索拾取（{label}）")
            elif "钓鱼" in desc or "上钩" in desc or "渔夫" in desc:
                src_parts.append("获取：钓鱼 / 渔获（见描述）")
            elif "狩猎" in desc:
                src_parts.append("获取：野外狩猎（见描述）")
            elif "矿洞暗溪" in desc and "采集" in desc:
                src_parts.append("获取：矿洞暗溪采集（见描述）")
        if iid == casting["output"]:
            src_parts.append("获取：" + casting_recipe)
            src_parts.append("其他来源：铁匠教学首次 ×2，白崖深窟「工头的黑账本」读账或「危梁悬索绞盘」放箱判定成功各 ×1")
        elif iid in casting_inputs:
            src_parts.append(f"赤岭铁矿场合金坯铸造每块用{item_name(iid)} ×{casting_inputs[iid]}，见 00A 第九节")

        if iid == "wood":
            source = PROJECT_ROOT / "Source/FPSGAME/WorldGeneration/ForestStaticTreeHarvest.cpp"
            tree_defs = source.read_text(encoding="utf-8-sig")
            strip = re.findall(
                r'\{\s*\d+,\s*TEXT\("(Strip\w+)"\),\s*TEXT\("[^"]+"\),\s*TEXT\("[^"]+"\),'
                r'\s*TEXT\("([^"]+)"\),\s*([\d.]+),\s*(\d+),', tree_defs)
            forest = list(dict.fromkeys(
                f"{name}（基础耐久 {float(health):g}，木材 ×{reward}）"
                for _, name, health, reward in strip))
            if forest:
                src_parts.insert(0, "丘陵新增伐木来源　" + "、".join(forest))
        if iid == "stone":
            src_parts.insert(0, "采石产出（ProductionOreRocks::StoneYield）：按岩块大小每块产 3~5 块（小型 3 块 / 中型 ≥95cm 高或 ≥155cm 宽产 4 块 / 大型 ≥145cm 高或 ≥225cm 宽产 5 块）；新手初次在酒馆门前空地清理 6 处一次性废墟碎石（总产 24 块），后续前往白崖采石场或东溪河岸开采")
        usage_txt = summarize_usages(usages_by_item.get(iid, []))
        if usage_txt:
            src_parts.append(usage_txt)
        recipe_txt = " ｜ ".join(src_parts) if src_parts else "—"
        icon = clean_text(it.get("ue_icon") or it.get("icon")) or "—"
        mesh = clean_text(it.get("world_mesh")) or "—"
        if iid in ("leadIngot", "tungstenIngot"):
            mesh = f"/Game/Items/Smelting/Ingot/SM_Ingot · MI_{iid}"
        rows.append([
            idx, cls, typ or "—", iid, clean_text(it.get("name")) or iid, rarity_cn,
            effect, recipe_txt, price, sell, stack, grid, spoil, desc or "—",
            icon, mesh, ("items.json + ammo-crafting-recipes.json" + (" + ammo_types.json" if iid in ammo_rows else ""))
            if iid in steam_items else "items.json + VillageOutpostUpgrades.h"
            if iid in casting_inputs or iid == casting["output"] or iid in ("leadIngot","tungstenIngot","sulfurCake","leadOre","tungstenOre","sulfurOre")
            else "items.json + ForestStaticTreeHarvest.cpp" if iid == "wood"
            else "items.json + ProductionOreRocks.cpp" if iid == "stone" else "items.json",
        ])

    return {
        "items_path": items_path,
        "rows": rows,
        "counts": {k: counts.get(k, 0) for k in SUPPLY_CLASS_ORDER},
        "recipe_files": used_recipe_files,
        "casting": casting,
    }


def build_supply_sheets(wb, sp):
    headers = [
        "序号", "分类", "游戏类型", "物品ID", "名称", "品阶", "效果 / 用途摘要", "配方 / 获取来源",
        "价格", "售价灵魂", "堆叠上限", "占格", "腐烂天数", "描述", "图标资源", "模型资源", "数据来源",
    ]
    widths = [6, 10, 14, 24, 22, 10, 48, 52, 8, 10, 9, 8, 9, 56, 30, 44, 24]

    def style_cell(ws, cell, r, c, val):
        if c == 2:
            bg, fg = SUPPLY_CLASS_FILLS.get(str(val), ("F1F5F9", "1E293B"))
            badge_fill(cell, bg, fg)
        elif c == 6:
            enchant_rarity_style(cell, val)
        elif c == 5:
            cell.font = Font(name=FONT_FAMILY, size=9.5, bold=True, color="1E293B")
        elif c == 14:
            cell.font = Font(name=FONT_FAMILY, size=9, color="475569")

    counts = sp["counts"]
    counts_text = " / ".join(f"{k} {v}" for k, v in counts.items())
    ws = write_table_sheet(
        wb, "06 材料、食物、素材数据库", "supply",
        f"06 材料、食物、素材数据库 · items.json 全量供应品（{len(sp['rows'])} 条：{counts_text}）",
        f"来源：{sp['items_path'].name}（{file_stamp(sp['items_path'])}）+ VillageOutpostUpgrades.h + ColdSteelData 配方 / 种植 JSON（{'、'.join(sp['recipe_files'])}）｜"
        "分类列按 材料 / 食物 / 素材 / 消耗品 自动填入；品阶按 " + RARITY_LEGEND + " 着色；"
        "效果摘要取源 stats / useEffect / buffs，配方与用途由脚本反查生成（「—」表示源 JSON 暂无对应记录）；筛选「分类」或「游戏类型」即可定位。",
        headers, sp["rows"], widths, "TblSupplies", style_cell=style_cell,
        center_cols={1, 2, 3, 6, 9, 10, 11, 12, 13}, row_height_cap=260, freeze="F4",
    )
    ws.row_dimensions[2].height = 44
    return ws


# --------------------------------------------------------------------------- 07 weapons base stats & range
WEAPON_CLASS_ORDER = [
    "突击步枪", "轻机枪", "狙击步枪", "手枪 / 左轮", "霰弹枪", "弓箭", "近战武器", "法杖 / 采集工具",
]
WEAPON_CLASS_FILLS = {
    "突击步枪": ("DBEAFE", "1E40AF"),
    "轻机枪": ("E0E7FF", "3730A3"),
    "狙击步枪": ("FDE2E1", "9B1C1C"),
    "手枪 / 左轮": ("FEF3C7", "854D0E"),
    "霰弹枪": ("FFEDD5", "9A3412"),
    "弓箭": ("DCFCE7", "166534"),
    "近战武器": ("EDE9FE", "5B21B6"),
    "法杖 / 采集工具": ("F1F5F9", "334155"),
}
_ATTR_CN = {"str": "力", "dex": "敏", "con": "体", "int": "智", "wis": "感"}


def _format_formula_attrs(formula: dict | None) -> str:
    if not isinstance(formula, dict):
        return "—"
    attrs = formula.get("attrs") or []
    parts = []
    for a in attrs:
        if not isinstance(a, dict):
            continue
        k = _ATTR_CN.get(clean_text(a.get("key")).lower(), clean_text(a.get("key")))
        base = _fmt_num(a.get("base", 0))
        per = _fmt_num(a.get("perEnhance", 0))
        parts.append(f"{k} {base} (+{per}/级)")
    return " + ".join(parts) if parts else "—"


def _classify_firearm_group(tag: str, wid: str) -> str:
    t = clean_text(tag)
    if "狙" in t or wid in ("ue_svd", "ue_svch", "ue_m24"):
        return "狙击步枪"
    if "机枪" in t or wid in ("ue_m249", "ue_pkm_lowpoly", "ue_lmg201"):
        return "轻机枪"
    if "霰弹" in t or "散弹" in t or wid in ("ue_super90", "ue_725", "ue_m870", "ue_saiga12k"):
        return "霰弹枪"
    if "手枪" in t or "左轮" in t or wid in ("ue_m1911", "ue_pit_viper2011", "ue_g18", "ue_dan_wesson715", "ue_rsh12", "ue_desert_eagle"):
        return "手枪 / 左轮"
    return "突击步枪"


def load_weapon_data():
    gunsmith_path = DATA_ROOT / "gunsmith.json"
    bows_path = DATA_ROOT / "bows.json"
    items_path = DATA_ROOT / "items.json"
    staffs_path = DATA_ROOT / "staffs.json"
    tools_path = DATA_ROOT / "production_tools.json"
    formulas_path = DATA_ROOT / "combat-weapon-formulas.json"
    ammo_path = DATA_ROOT / "ammo_types.json"

    gunsmith = json.loads(gunsmith_path.read_text(encoding="utf-8"))
    bows = json.loads(bows_path.read_text(encoding="utf-8"))
    items = json.loads(items_path.read_text(encoding="utf-8"))
    staffs = json.loads(staffs_path.read_text(encoding="utf-8")) if staffs_path.is_file() else {}
    tools = json.loads(tools_path.read_text(encoding="utf-8")) if tools_path.is_file() else {}
    formulas = json.loads(formulas_path.read_text(encoding="utf-8")) if formulas_path.is_file() else {}
    ammo_raw = json.loads(ammo_path.read_text(encoding="utf-8")) if ammo_path.is_file() else {}
    ammo_map = {clean_text(a.get("id")): a for a in (ammo_raw.get("types") or []) if isinstance(a, dict) and a.get("id")}

    def ammo_label(aid: str) -> str:
        a = ammo_map.get(clean_text(aid))
        if not a:
            return clean_text(aid) or "—"
        g = clean_text(a.get("group_name"))
        n = clean_text(a.get("name"))
        return f"{g} · {n}" if g and n else (g or n or aid)

    def norm_num(v):
        if v is None:
            return "—"
        f = float(v)
        return int(f) if f.is_integer() else round(f, 4)

    raw_records = []

    # 1. Firearms (23) from gunsmith.json
    for w in gunsmith.get("weapons") or []:
        wid = clean_text(w.get("id"))
        name = clean_text(w.get("name"))
        b = w.get("base") or {}
        it = items.get(wid) if isinstance(items.get(wid), dict) else {}
        tag = clean_text(it.get("weaponTypeTag")) or "枪械"
        wclass = _classify_firearm_group(tag, wid)
        eff = float(b.get("effective_range", 40))
        spd = float(b.get("bullet_speed", 90))
        f_entry = formulas.get(wid)
        base_dmg = norm_num(f_entry["base"]) if isinstance(f_entry, dict) and "base" in f_entry else norm_num(b.get("damage"))
        enh_flat = norm_num(f_entry.get("enhanceFlat")) if isinstance(f_entry, dict) and "enhanceFlat" in f_entry else "—"
        attr_txt = _format_formula_attrs(f_entry)
        interval = norm_num(b.get("fire_interval"))
        mag = norm_num(b.get("mag_size"))
        rel = b.get("reload_time")
        erel = b.get("empty_reload_time")
        if rel is not None and erel is not None and erel != rel:
            reload_txt = f"{_fmt_num(rel)} / {_fmt_num(erel)}"
        elif rel is not None:
            reload_txt = f"{_fmt_num(rel)}"
        else:
            reload_txt = "—"
        flags = [f"弹药：{ammo_label(b.get('ammo_item_id', ''))}"]
        if w.get("toughness_damage"):
            flags.append("削韧（射程内限韧）" if w.get("toughness_range_limited") else "削韧")
        if w.get("hit_stagger"):
            flags.append("命中硬直")
        if b.get("burst_count", 1) > 1:
            flags.append(f"{int(b['burst_count'])}连发")
        flags.append("1×内100%，2×处10%锁底")
        raw_records.append((
            WEAPON_CLASS_ORDER.index(wclass),
            wclass, tag, wid, name,
            norm_num(eff), norm_num(eff * 2.0), norm_num(spd),
            base_dmg, enh_flat, attr_txt,
            interval, mag, reload_txt,
            " ｜ ".join(flags),
            "gunsmith.json + combat-weapon-formulas.json",
        ))

    # 2. Bows (3) from bows.json
    for bid, b in bows.items():
        if not isinstance(b, dict):
            continue
        name = clean_text(b.get("name"))
        tag = clean_text(b.get("weaponTypeTag")) or "弓"
        eff_m = float(b.get("range_cm", 28000)) / 100.0
        spd_mps = float(b.get("full_speed_cm", 10000)) / 100.0
        f_entry = formulas.get(bid)
        base_dmg = norm_num(f_entry["base"]) if isinstance(f_entry, dict) and "base" in f_entry else norm_num(b.get("full_damage"))
        enh_flat = norm_num(f_entry.get("enhanceFlat")) if isinstance(f_entry, dict) and "enhanceFlat" in f_entry else "—"
        attr_txt = _format_formula_attrs(f_entry)
        draw_s = norm_num(b.get("draw_seconds"))
        nock_s = f"搭箭 {_fmt_num(b.get('nock_seconds'))}" if b.get("nock_seconds") is not None else "—"
        flags = [
            f"箭矢：{ammo_label(b.get('arrow_ammo', 'arrow_wood'))}",
            f"有效射程内零下坠零衰减（重力 {_fmt_num(b.get('arrow_gravity_cm', 980))} cm/s²）",
            f"traits_rev={b.get('bow_traits_revision', '—')}",
        ]
        raw_records.append((
            WEAPON_CLASS_ORDER.index("弓箭"),
            "弓箭", tag, bid, name,
            norm_num(eff_m), norm_num(eff_m * 2.0), norm_num(spd_mps),
            base_dmg, enh_flat, attr_txt,
            draw_s, "—", nock_s,
            " ｜ ".join(flags),
            "bows.json + combat-weapon-formulas.json",
        ))

    # 3. Melee weapons (excluding wooden torch) from items.json
    for mid, m in items.items():
        if not isinstance(m, dict) or clean_text(m.get("category")) != "weapon_melee":
            continue
        if mid == "ue_wooden_torch":
            continue
        name = clean_text(m.get("name"))
        tag = clean_text(m.get("weaponTypeTag")) or "近战武器"
        reach_cm = m.get("combat_reach_cm") or m.get("melee_reach_cm")
        reach_m = norm_num(float(reach_cm) / 100.0) if reach_cm else "—"
        f_entry = formulas.get(mid)
        base_dmg = norm_num(f_entry["base"]) if isinstance(f_entry, dict) and "base" in f_entry else norm_num(m.get("damage"))
        enh_flat = norm_num(f_entry.get("enhanceFlat")) if isinstance(f_entry, dict) and "enhanceFlat" in f_entry else "—"
        attr_txt = _format_formula_attrs(f_entry)
        notes_m = []
        if m.get("combo_strike_speed"):
            notes_m.append(f"普攻双斩与突刺出手 ×{_fmt_num(m['combo_strike_speed'])}，收势原速")
        if m.get("melee_reach_cm") and m.get("combat_reach_cm") and m["combat_reach_cm"] != m["melee_reach_cm"]:
            notes_m.append(f"基础挥砍 {_fmt_num(m['melee_reach_cm']/100.0)} m / 战斗判距 {_fmt_num(m['combat_reach_cm']/100.0)} m")
        elif reach_cm:
            notes_m.append(f"近战判距 {_fmt_num(float(reach_cm)/100.0)} m（硬上限无距离衰减）")
        raw_records.append((
            WEAPON_CLASS_ORDER.index("近战武器"),
            "近战武器", tag, mid, name,
            reach_m, "—", "—",
            base_dmg, enh_flat, attr_txt,
            "—", "—", "—",
            " ｜ ".join(notes_m) if notes_m else "近战判定（无距离衰减）",
            "items.json + combat-weapon-formulas.json",
        ))

    # 4. Staves & combat production tools (excluding fishing rod)
    for sid, s in staffs.items():
        if not isinstance(s, dict):
            continue
        name = clean_text(s.get("name"))
        tag = clean_text(s.get("weaponTypeTag")) or "法杖"
        atk = s.get("attack") if isinstance(s.get("attack"), dict) else {}
        matk = s.get("matkFormula") if isinstance(s.get("matkFormula"), dict) else {}
        swing_m = norm_num(float(atk["range"]) / 100.0) if atk.get("range") else "—"
        base_m = norm_num(matk.get("base")) if "base" in matk else "—"
        enh_m = norm_num(matk.get("enhanceBase")) if "enhanceBase" in matk else "—"
        attr_m = (
            f"魔攻：智 {_fmt_num(matk.get('intMul', 0))} (+{_fmt_num(matk.get('enhanceIntMul', 0))}/级) + "
            f"感 {_fmt_num(matk.get('wisMul', 0))} (+{_fmt_num(matk.get('enhanceWisMul', 0))}/级)"
            if matk else "法术射程受 MagicRangeMultiplier 加成"
        )
        raw_records.append((
            WEAPON_CLASS_ORDER.index("法杖 / 采集工具"),
            "法杖 / 采集工具", tag, sid, name,
            swing_m, "—", "—",
            base_m, enh_m, attr_m,
            norm_num(float(atk["attackInterval"]) / 1000.0) if atk.get("attackInterval") else "—", "—", "—",
            "施法媒介（各法术自带硬射程上限且受 MagicRangeMultiplier 加成，无距离衰减；近战挥砍 1.1 m）",
            "staffs.json",
        ))
    for tid, t in tools.items():
        if not isinstance(t, dict) or tid == "tool_fishing_rod":
            continue
        name = clean_text(t.get("name"))
        tag = clean_text(t.get("weaponTypeTag")) or "生产工具"
        creach = t.get("combat_reach_cm")
        hreach = t.get("harvest_reach_cm")
        reach_m = norm_num(float(creach) / 100.0) if creach else "—"
        f_entry = formulas.get(tid)
        base_dmg = norm_num(f_entry["base"]) if isinstance(f_entry, dict) and "base" in f_entry else norm_num(t.get("melee_damage"))
        enh_flat = norm_num(f_entry.get("enhanceFlat")) if isinstance(f_entry, dict) and "enhanceFlat" in f_entry else "—"
        attr_txt = _format_formula_attrs(f_entry)
        swing_s = norm_num(t.get("swing_seconds"))
        note_t = f"战斗 {_fmt_num(float(creach)/100.0)} m · 采集 {_fmt_num(float(hreach)/100.0)} m（硬上限无距离衰减）" if creach and hreach else "生产与自卫工具"
        raw_records.append((
            WEAPON_CLASS_ORDER.index("法杖 / 采集工具"),
            "法杖 / 采集工具", tag, tid, name,
            reach_m, "—", "—",
            base_dmg, enh_flat, attr_txt,
            swing_s, "—", "—",
            note_t,
            "production_tools.json + combat-weapon-formulas.json",
        ))

    raw_records.sort(key=lambda r: (r[0], r[3]))
    rows = []
    counts = collections.OrderedDict((c, 0) for c in WEAPON_CLASS_ORDER)
    for seq, rec in enumerate(raw_records, 1):
        wclass = rec[1]
        counts[wclass] = counts.get(wclass, 0) + 1
        rows.append([seq, *rec[1:]])

    return {
        "rows": rows,
        "counts": dict(counts),
        "gunsmith_path": gunsmith_path,
        "bows_path": bows_path,
        "formulas_path": formulas_path,
    }


def build_weapon_sheets(wb, wp):
    headers = [
        "序号", "武器大类", "游戏类型标签", "武器ID", "武器名称",
        "有效射程 / 攻击距离（m）", "满衰减距离（2×，m）", "弹速 / 满拉箭速（m/s）",
        "公式基础伤害", "强化固定成长 / 级", "属性成长公式",
        "射击间隔 / 蓄力耗时（s）", "弹匣容量", "换弹 / 搭箭耗时（s）",
        "默认弹药与机制标记", "数据来源",
    ]
    widths = [6, 13, 14, 24, 22, 16, 15, 16, 13, 14, 34, 16, 10, 16, 44, 34]

    def style_cell(ws, cell, r, c, val):
        if c == 2:
            bg, fg = WEAPON_CLASS_FILLS.get(str(val), ("F1F5F9", "1E293B"))
            badge_fill(cell, bg, fg)
        elif c == 5:
            cell.font = Font(name=FONT_FAMILY, size=9.5, bold=True, color="1E293B")
        elif c in (6, 7) and isinstance(val, (int, float)):
            cell.font = Font(name=FONT_FAMILY, size=9.5, bold=(c == 6), color="1E3A5F")
        elif c == 16:
            cell.font = Font(name=FONT_FAMILY, size=9, color="475569")

    counts_text = " / ".join(f"{k} {v}" for k, v in wp["counts"].items())
    ws = write_table_sheet(
        wb, "07 武器基础面板与射程数据库", "weapon",
        f"07 武器基础面板与射程数据库 · 全量武器与工具（{len(wp['rows'])} 条：{counts_text}）",
        f"来源：gunsmith.json（{file_stamp(wp['gunsmith_path'])}）+ bows.json（{file_stamp(wp['bows_path'])}）+ items.json + staffs.json + production_tools.json + combat-weapon-formulas.json（{file_stamp(wp['formulas_path'])}）｜"
        "远程衰减口径（WeaponDamageFalloff.h）：0~1×有效射程 100% 满伤，1×~2× 线性降至 10%，≥2× 保持 10% 锁底；弓箭在有效射程内零重力下坠、零伤害衰减；近战/工具为硬攻击距离。",
        headers, wp["rows"], widths, "TblWeapons", style_cell=style_cell,
        center_cols={1, 2, 3, 6, 7, 8, 9, 10, 12, 13, 14}, row_height_cap=120, freeze="F4",
    )
    ws.row_dimensions[2].height = 42
    return ws


# --------------------------------------------------------------------------- main
def main():
    started = datetime.now()
    out_path = Path(sys.argv[1]) if len(sys.argv) > 1 else OUTPUT_PATH
    out_path.parent.mkdir(parents=True, exist_ok=True)
    print("[1/7] reading monster audit workbook ...", flush=True)
    md = load_monster_data()
    print("      monsters mine/hedge:", len(md["mine"]), len(md["hedge"]), "skills:", len(md["skills"]), "overview:", len(md["overview"]))
    print("[2/7] reading modification tables/JSON ...", flush=True)
    mod = load_modification_data()
    print("      modifications master/install:", len(mod["master"]), len(mod["install"]))
    print("[3/7] reading enchantments ...", flush=True)
    en = load_enchantment_data()
    print("      scrolls/clauses/params:", len(en["master"]), len(en["clauses"]), len(en["params"]))
    print("[4/7] reading random events ...", flush=True)
    ev = load_random_event_data()
    print("      event options/events:", len(ev["rows"]), len({r[2] for r in ev["rows"]}), "tiers:", len(ev["rules"]))
    print("[5/7] reading buffs/debuffs ...", flush=True)
    sd = load_status_data()
    print("      status effects:", len(sd["rows"]), "event structured:", sum(1 for r in sd["rows"] if r["in_event_json"]))
    print("[6/7] reading materials / food / supplies + recipes ...", flush=True)
    sp = load_supply_data()
    print("      supply items:", len(sp["rows"]), "counts:", sp["counts"], "recipe files:", len(sp["recipe_files"]))
    print("[7/7] reading weapon base stats & ranges ...", flush=True)
    wp = load_weapon_data()
    print("      weapons:", len(wp["rows"]), "counts:", wp["counts"])

    wb = openpyxl.Workbook()
    build_monster_sheets(wb, md)
    build_modification_sheets(wb, mod)
    build_enchantment_sheets(wb, en)
    build_random_event_sheets(wb, ev)
    build_status_sheets(wb, sd)
    build_supply_sheets(wb, sp)
    build_weapon_sheets(wb, wp)
    wb.remove(wb.active) if wb.active and wb.active.title == "Sheet" else None

    # Build cover data
    fams = ["枪械", "弓", "近战", "战锤", "盾牌", "法杖", "生产工具"]
    mod_install_count = len(mod["install"])
    gun_all = sum(1 for r in mod["install"] if r["family"] == "枪械")
    master_blocks = group_modification_blocks(mod["master"])
    excl_blocks = [b for b in master_blocks if b["scope"] == "专属改造"]
    gen_blocks = [b for b in master_blocks if b["scope"] == "通用改造"]
    excl_words = sum(len(b["rows"]) for b in excl_blocks)
    gen_words = sum(len(b["rows"]) for b in gen_blocks)
    categories = [
        {"label": "① 怪物", "main_sheet": "01 怪物总表", "main_count": len(md["monsters"]),
         "detail_count": 2, "accent": "monster",
         "note": "矿洞 22 怪 + 树篱迷宫 20 怪；01A 技能明细按怪物分组合并（167 条），另含全游戏 63 怪总览；派生减伤/EHP/经验/灵魂已固化。"},
        {"label": "② 装备-改造件", "main_sheet": "02 改造件总表", "main_count": len(mod["master"]),
         "detail_count": 3, "accent": "mod",
         "note": f"7 大品类；02 按专属改造 {excl_words} 条（{len(excl_blocks)} 个武器块）/ 通用改造 {gen_words} 条（{len(gen_blocks)} 个武器组合块）分区合并；可装组合 {mod_install_count} 条；02C 为可筛选平表。"},
        {"label": "③ 附魔", "main_sheet": "03 附魔总表", "main_count": len(en["master"]),
         "detail_count": 5, "accent": "enchant",
         "note": f"{len(en['master'])} 张附魔卷轴（前缀 / 后缀）；03A 条款与 03B 参数按附魔分组合并（不挂筛选，每行单列展示一条效果），03D / 03E 为可筛选平表；含强化系统参数。"},
        {"label": "④ 随机事件", "main_sheet": "04 随机事件总表", "main_count": len(ev["rows"]),
         "detail_count": 2, "accent": "event",
         "note": f"{len({r[2] for r in ev['rows']})} 个事件 × 选项明细；合并矿洞/通用与树篱迷宫，含 T1~T10 判定/奖励模型与统计。"},
        {"label": "⑤ Buff / Debuff", "main_sheet": "05 Buff与Debuff总表", "main_count": len(sd["rows"]),
         "detail_count": 1, "accent": "status",
         "note": f"{len(sd['rows'])} 条状态效果（{collections.Counter(r['kind_cn'] for r in sd['rows']).get('增益', 0)} 增益 / {collections.Counter(r['kind_cn'] for r in sd['rows']).get('减益', 0)} 减益 / {collections.Counter(r['kind_cn'] for r in sd['rows']).get('冷却/特殊', 0)} 冷却或特殊）；{sum(1 for r in sd['rows'] if r.get('in_event_json'))} 条随机事件结构化 Buff 已合并触发条件、场次与 effects。"},
        {"label": "⑥ 材料·食物·素材", "main_sheet": "06 材料、食物、素材数据库", "main_count": len(sp["rows"]),
         "detail_count": 0, "accent": "supply",
         "note": " / ".join(f"{k} {v}" for k, v in sp["counts"].items()) + "；items.json 全量供应品（含强化材料与弹药）；分类列自动填入并着色，含效果摘要、配方 / 获取来源、品阶色块与图标 / 模型资源；Excel 表格可筛选。"},
        {"label": "⑦ 武器基础面板", "main_sheet": "07 武器基础面板与射程数据库", "main_count": len(wp["rows"]),
         "detail_count": 0, "accent": "weapon",
         "note": " / ".join(f"{k} {v}" for k, v in wp["counts"].items()) + "；直读 gunsmith.json / bows.json / items.json / staffs.json / production_tools.json / combat-weapon-formulas.json，汇总有效射程、2×满衰减距离、弹速、基础伤害与属性成长公式；Excel 表格可筛选。"},
    ]
    sheet_guide = [
        {"category": "—", "sheet": "00 首页与说明", "desc": "分类总览、工作表导航、数据源快照、字段口径与色块图例", "count": "—"},
        {"category": "—", "sheet": "00A 修改指南（数据源与重生成）", "desc": "改哪里 / 怎么改 / 重生成与复核流程：源文件、稀有度、卷轴售价与消耗、换弹示例、白崖深窟与树篱迷宫宝箱、合金坯铸造、野外营地修复和升级条件", "count": "—"},
        {"category": "① 怪物", "sheet": "01 怪物总表", "desc": "矿洞 + 树篱迷宫全量数值（EHP / 减伤 / 经验 / 机制 / 刷新），关键数值带数据条", "count": len(md["monsters"])},
        {"category": "① 怪物", "sheet": "01A 怪物技能明细", "desc": "按怪物分组合并（同怪技能同一色块）：类型 / 属性 / 系数 / 段数 / 满吃伤害 / 玩家实伤估算", "count": len(md["skills"])},
        {"category": "① 怪物", "sheet": "01B 全游戏怪物总览", "desc": "全游戏 63 怪同档属性拉齐前后对照", "count": len(md["overview"])},
        {"category": "② 改造件", "sheet": "02 改造件总表", "desc": "专属 / 通用分区合并视图：按同武器或同武器组合分块（品阶 / 解锁 / effects / special / stats）", "count": len(mod["master"])},
        {"category": "② 改造件", "sheet": "02A 分武器可装清单", "desc": "逐武器 × 逐槽位可装组合，标注专属/通用与原厂默认（Excel 表格可筛选）", "count": mod_install_count},
        {"category": "② 改造件", "sheet": "02B 改造件统计", "desc": "品类 / 专属通用 / 品阶 / 武器覆盖统计与柱状图", "count": "—"},
        {"category": "② 改造件", "sheet": "02C 改造件平表（可筛选）", "desc": "359 条全字段平表（无合并），与 02 同序，供筛选 / 排序 / 透视", "count": len(mod["master"])},
        {"category": "③ 附魔", "sheet": "03 附魔总表", "desc": f"{len(en['master'])} 张附魔卷轴主表（出售所得灵魂 / 附魔消耗魔法粉尘 / 稀有度 / 规则），Excel 表格可筛选", "count": len(en["master"])},
        {"category": "③ 附魔", "sheet": "03A 附魔条款明细", "desc": "按附魔分组合并视图（同附魔 6 列身份信息纵向合并）；每行单列展示一条「条款标签｜条款内容」", "count": len(en["clauses"])},
        {"category": "③ 附魔", "sheet": "03B 附魔参数明细", "desc": "按附魔分组，逐行对照标准显示值与原始参数键、数值和类型", "count": len(en["params"])},
        {"category": "③ 附魔", "sheet": "03C 附魔与强化规则参数", "desc": "附魔、强化与换弹加算规则，含每点敏捷系数与配件耗时处理", "count": len(en["top"])},
        {"category": "③ 附魔", "sheet": "03D 附魔条款平表（可筛选）", "desc": f"{len(en['clauses'])} 条条款逐条拆解（无合并，保留标签/内容/原文段落，可筛选/排序）", "count": len(en["clauses"])},
        {"category": "③ 附魔", "sheet": "03E 附魔参数平表（可筛选）", "desc": f"{len(en['params'])} 条 effects 键值（保留原始值、标准显示值、稀有度，可筛选/排序）", "count": len(en["params"])},
        {"category": "④ 随机事件", "sheet": "04 随机事件总表", "desc": "事件 × 选项：检定 / 档位 / 成功失败对话与奖励 / 代价", "count": len(ev["rows"])},
        {"category": "④ 随机事件", "sheet": "04A 事件档位与奖励模型", "desc": "T1~T10 成功率曲线 × 奖励预算模型", "count": len(ev["rules"])},
        {"category": "④ 随机事件", "sheet": "04B 随机事件统计", "desc": "来源 / 灯色 / 建议档位分布与图表", "count": "—"},
        {"category": "⑤ Buff", "sheet": "05 Buff与Debuff总表", "desc": "状态ID / 类别 / 分组 / 触发 / 结构化 effects / 说明 / 色值", "count": len(sd["rows"])},
        {"category": "⑤ Buff", "sheet": "05A Buff与Debuff统计", "desc": "类别 / 分组 / 随机事件效果键统计与图表", "count": "—"},
        {"category": "⑥ 材料·食物·素材", "sheet": "06 材料、食物、素材数据库", "desc": "材料 / 食物 / 素材 / 消耗品 逐条分类（分类列着色），含效果摘要、配方 / 获取来源、品阶色块、图标 / 模型资源；Excel 表格可筛选", "count": len(sp["rows"])},
        {"category": "⑦ 武器基础面板", "sheet": "07 武器基础面板与射程数据库", "desc": "全量 23 枪械 / 3 弓箭 / 13 近战 / 1 法杖 / 2 工具基础面板：有效射程、2×满衰减距离、弹速、公式伤害与成长、射速弹容换弹与削韧标记；Excel 表格可筛选", "count": len(wp["rows"])},
    ]
    sources = [
        {"name": "怪物数值审计表（2026-12-30）", "path": str(md["source"]), "mtime": file_stamp(md["source"]),
         "used": "01 怪物总表、01A 怪物技能明细、01B 全游戏怪物总览"},
        {"name": "枪械改造件总表（2026-12-27）", "path": str(mod["gun_source"]), "mtime": file_stamp(mod["gun_source"]),
         "used": "02 改造件总表（枪械部分）、02A 分武器可装清单（枪械部分）、02B 统计、02C 改造件平表"},
        {"name": "18 份改造目录 JSON", "path": str(DATA_ROOT) + r"\*gunsmith.json 等", "mtime": "—",
         "used": "02 改造件总表（弓/近战/战锤/盾牌/法杖/生产工具）、02A 可装清单、02B 统计、02C 平表"},
        {"name": "附魔、强化与换弹", "path": str(en["enh_path"]) + " + items.json + skills.json + " + str(TERMS_PATH.relative_to(PROJECT_ROOT)) + " + " + str(RELOAD_HEADER.relative_to(PROJECT_ROOT)), "mtime": " / ".join(file_stamp(p) for p in (en["enh_path"], en["items_path"], SKILLS_PATH, TERMS_PATH, RELOAD_HEADER)),
         "used": "03 附魔总表、03A/03B 附魔分组合并视图、03C 系统参数、03D/03E 可筛选平表"},
        {"name": "随机事件判定与奖励模型（最新主表）", "path": str(ev["source"]), "mtime": file_stamp(ev["source"]),
         "used": "04 随机事件总表、04A 档位与奖励模型、04B 统计"},
        {"name": "状态效果与随机事件 Buff", "path": str(sd["se_path"]) + " + dungeon_event_buffs.json",
         "mtime": f"{file_stamp(sd['se_path'])} / {file_stamp(sd['eb_path'])}",
         "used": "05 Buff与Debuff总表、05A 统计"},
        {"name": "物品与配方 JSON（材料 / 食物 / 素材）",
         "path": str(sp["items_path"]) + " + 配方 / 种植 JSON",
         "mtime": file_stamp(sp["items_path"]),
         "used": "06 材料、食物、素材数据库"},
        {"name": "武器目录与成长公式 JSON",
         "path": str(wp["gunsmith_path"]) + " + bows.json + items.json + combat-weapon-formulas.json",
         "mtime": " / ".join(file_stamp(p) for p in (wp["gunsmith_path"], wp["bows_path"], wp["formulas_path"])),
         "used": "07 武器基础面板与射程数据库"},
    ]
    # Build cover sheet at front
    cover = wb.create_sheet("00 首页与说明", 0)
    wb.active = 0
    # temporarily move active to cover then call build_cover which uses wb.active
    wb.active = wb.index(cover)
    build_cover(wb, {"categories": categories, "sheet_guide": sheet_guide, "sources": sources, "sd": sd, "sp": sp, "wp": wp})
    build_modify_guide(wb, {"md": md, "mod": mod, "en": en, "ev": ev, "sd": sd, "sp": sp, "wp": wp})
    wb.properties.title = "FPSGAME 游戏设计数据库"
    wb.properties.subject = "怪物 / 装备改造件 / 附魔 / 随机事件 / Buff与Debuff"
    wb.properties.creator = "FPSGAME DesignDatabase Builder"
    wb.properties.description = "Generated from existing source workbooks and ColdSteelData JSON catalogs; read-only source snapshot."
    wb.calculation.fullCalcOnLoad = True
    try:
        wb.save(out_path)
    except PermissionError as exc:
        raise PermissionError(f"无法写入 {out_path}（文件可能正在被 Excel / WPS 打开，请关闭后重试）") from exc
    elapsed = (datetime.now() - started).total_seconds()
    print(f"[done] {out_path} | sheets={len(wb.sheetnames)} | {elapsed:.1f}s")
    if len(sys.argv) <= 1 and out_path.resolve() == OUTPUT_PATH.resolve():
        try:
            DESKTOP_OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(out_path, DESKTOP_OUTPUT_PATH)
            print(f"[sync] desktop updated -> {DESKTOP_OUTPUT_PATH}")
        except PermissionError:
            print(f"[warn] 桌面主表被占用未能覆盖（请关闭 Excel / WPS 后再同步）：{DESKTOP_OUTPUT_PATH}", file=sys.stderr)
    for sh in wb.sheetnames:
        print("  -", sh)


if __name__ == "__main__":
    main()
