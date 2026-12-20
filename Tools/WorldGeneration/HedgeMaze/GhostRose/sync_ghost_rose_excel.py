"""Backup & sync Desktop Excel workbook `08 树篱迷宫` for HedgeMaze Gold Event #8:
  「幽灵蔷薇 (`ghostRose`)」

Per user instruction (2026-12-18): gold event, name fixed, options designed later -> anything not yet designed stays blank.
  - Rows 36-39: event identity (A/B/C/D merged), option rows 36-38 left blank, Row 39 = active safe-leave row.
  - Footer note moves to Row 41; R02 overview and console shortcut list updated.
Idempotent: re-running clears Row 36+ and rewrites the same layout. Original workbook is backed up first.
"""
from __future__ import annotations

import shutil
from copy import copy
from datetime import datetime
from pathlib import Path

import openpyxl

EXCEL_PATH = Path(r"C:\Users\allan\Desktop\矿洞随机事件_判定与奖励模型_20261211.xlsx")
BACKUP_DIR = Path(r"F:\FPSGAMEData\ArtProduction\HedgeMaze\20261218-GhostRose\ExcelBackups")
SHEET_NAME = "08 树篱迷宫"
FIRST = 36          # first event row
LEAVE = FIRST + 3   # safe-leave row
FOOTER = FIRST + 5  # footer note row
GOLD_TEMPLATE = 20  # lanternHuskWorkbench rows 20-23 (gold styling)


def copy_style(src, dst):
    if src.has_style:
        dst.font = copy(src.font)
        dst.fill = copy(src.fill)
        dst.border = copy(src.border)
        dst.alignment = copy(src.alignment)
        dst.number_format = src.number_format


def main():
    assert EXCEL_PATH.exists(), f"Missing Excel workbook: {EXCEL_PATH}"
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    backup = BACKUP_DIR / f"{EXCEL_PATH.stem}_backup_{datetime.now():%Y%m%d_%H%M%S}{EXCEL_PATH.suffix}"
    shutil.copy2(EXCEL_PATH, backup)
    print(f"[BACKUP] {backup}")

    wb = openpyxl.load_workbook(EXCEL_PATH)
    ws = wb[SHEET_NAME]

    # Locate & capture the existing footer note (style + text) before clearing
    footer_src = None
    for r in range(FIRST - 4, ws.max_row + 1):
        v = ws.cell(r, 1).value
        if isinstance(v, str) and v.startswith("注："):
            footer_src = r
            break
    assert footer_src is not None, "Footer note row not found"
    footer_styles = [copy(ws.cell(footer_src, c)._style) for c in range(1, 17)]
    footer_height = ws.row_dimensions[footer_src].height or 24

    for rng in [str(x) for x in ws.merged_cells.ranges if x.min_row >= FIRST]:
        ws.unmerge_cells(rng)
    for r in range(FIRST, max(ws.max_row + 1, FOOTER + 2)):
        for c in range(1, 17):
            cell = ws.cell(r, c)
            cell.value = None
            cell.style = "Normal"

    ws.cell(2, 1).value = (
        "格式对齐「02 逐事件映射」16 列标准；共收录树篱迷宫专属事件 #1「隐藏通道（hiddenPassage）」全 4 阶段节点"
        "（外围守卫石门 → 1 号前厅《伪全知之书》→ 2 号隐藏首领殿堂『魔眼菌丝树精』→ 3 号秘宝库宝箱）、"
        "专属红光事件 #2「游荡的观者（wanderingWatcher）」、专属红光事件 #3「荆棘绞笼祭坛（briarGallowsAltar）」、"
        "专属金光事件 #4「畸偶缝灯龛工作台（lanternHuskWorkbench）」、专属事件 #5「奇怪的落叶堆（strangeLeafPile，大纲待定稿）」、"
        "专属事件 #6「荆棘苦修者石像（thornboundPenitent，资产已接入、选项待设计）」"
        "、专属金光事件 #7「诡异的幽光枯树（eerieGlowDeadTree，资产与青色幽光已接入、选项待设计）」"
        "及专属金光事件 #8「幽灵蔷薇（ghostRose，资产与花朵青色幽光已接入、选项待设计）」。"
        "5 个通用事件（冒险者遗物/神秘宝箱/古老女神像/恶魔雕像/诡异的镜子）与矿洞共用，详见「02 逐事件映射」；"
        "基准按 T1~T10（Base=27/16/8/0/−7/−15/−22/−30/−37/−45）与 [10%, 99%] 曲线计算。"
    )

    for k in range(4):
        src_r, dst_r = GOLD_TEMPLATE + k, FIRST + k
        for c in range(1, 17):
            copy_style(ws.cell(src_r, c), ws.cell(dst_r, c))
        ws.row_dimensions[dst_r].height = 38
    ws.row_dimensions[FIRST].height = 64
    ws.row_dimensions[LEAVE].height = 36

    ws.cell(FIRST, 1).value = "ghostRose"
    ws.cell(FIRST, 2).value = "幽灵蔷薇\n（选项待设计）"
    ws.cell(FIRST, 4).value = (
        "【树篱迷宫专属池 #8 · 特殊金色事件 · 幽灵蔷薇（资产、花朵青色幽光与占位节点已接入，事件选项与内容待后续设计）】\n"
        "• 视觉构型：高 2.40 m（占地 1.12 × 1.45 m）苍白荆棘蔷薇树，两股带刺老藤自盘根土丘拧绞而上，灰绿叶片间绽放 6 朵苍白蔷薇与 2 枚花苞；"
        "花瓣透出缓慢呼吸脉动的青色幽光（花心更亮），13 粒青色光点绕花浮游。\n"
        "• UE 资产：/Game/Dungeons/HedgeMaze/GhostRose/Meshes/SM_HM_GRS_GhostRoseTree（Nanite 开启、2 个解析盒体碰撞、2K BC/N + 1K ORM，花面朝 +X 入口来路）"
        " + SM_HM_GRS_PetalMotes（光点，仅客户端，复用幽光枯树光粒材质）。\n"
        "• 当前接入状态：已加入树篱迷宫专属随机事件池（第 7 项）；交互仅展示开场描述与「暂不触碰，转身离开」，不消耗节点。"
    )
    for r in range(FIRST, LEAVE + 1):
        ws.cell(r, 3).value = "金"

    # Rows FIRST..FIRST+2: option slots intentionally blank (to be designed later)
    ws.cell(LEAVE, 5).value = "暂不触碰，转身离开"
    ws.cell(LEAVE, 6).value = "无检定"
    for c in (7, 8, 9, 10, 11, 13, 15):
        ws.cell(LEAVE, c).value = "—"
    ws.cell(LEAVE, 12).value = "不计入节点消耗，可稍后折返"
    ws.cell(LEAVE, 14).value = "无"
    ws.cell(LEAVE, 16).value = "无"

    for col in ("A", "B", "D"):
        ws.merge_cells(f"{col}{FIRST}:{col}{LEAVE}")

    ws.row_dimensions[FOOTER - 1].height = 12
    for c in range(1, 17):
        ws.cell(FOOTER, c)._style = copy(footer_styles[c - 1])
    ws.row_dimensions[FOOTER].height = footer_height
    ws.cell(FOOTER, 1).value = (
        "注：后续新增树篱迷宫随机事件直接在本表末行续写（保持 16 列格式与灯色着色）；"
        "标准开发流程、UI 尺寸与文案规格见技能「ue5-dungeon-random-event-workflow」。"
        "快捷调试指令：fps.HedgeMaze.TeleportHiddenPassage / TeleportWanderingWatcher / TeleportBriarGallowsAltar / "
        "TeleportLanternHuskWorkbench / TeleportStrangeLeafPile / TeleportThornboundPenitent / TeleportEerieGlowDeadTree / TeleportGhostRose / GiveHorrificEyeball / "
        "fps.Dungeon.SpawnWanderingWatcher / fps.Dungeon.SpawnBriarGallowsAltar / fps.Dungeon.SpawnLanternHuskWorkbench / "
        "fps.Dungeon.SpawnStrangeLeafPile / fps.Dungeon.SpawnThornboundPenitent / fps.Dungeon.SpawnEerieGlowDeadTree / fps.Dungeon.SpawnGhostRose。"
    )
    ws.merge_cells(f"A{FOOTER}:P{FOOTER}")

    wb.save(EXCEL_PATH)
    print(f"[SYNC] Saved {EXCEL_PATH} ({SHEET_NAME}: Rows {FIRST}-{LEAVE} = ghostRose, Row {FOOTER} = Footer)")


if __name__ == "__main__":
    main()
