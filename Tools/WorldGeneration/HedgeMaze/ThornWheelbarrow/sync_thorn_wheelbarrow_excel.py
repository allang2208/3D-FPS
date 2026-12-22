"""Backup & sync Desktop Excel workbook `08 树篱迷宫` for HedgeMaze Event #15:
  「荆棘独轮车 (`thornWheelbarrow`)」

Strictly respects user workflow:
  - Registers asset, event ID, scope & visual/performance summary in `08 树篱迷宫` (Rows 64-67).
  - Leaves Option rows 64-66 completely blank for the user to author later (NO invented choices/checks/rewards).
  - Keeps Row 67 as the active placeholder safe-leave row (`暂且离开`).
  - Shifts footer note cleanly to Row 69 and updates R02 & console shortcut list.
"""
from __future__ import annotations

import shutil
from copy import copy
from datetime import datetime
from pathlib import Path
import openpyxl

EXCEL_PATH = Path(r"C:\Users\allan\Desktop\矿洞随机事件_判定与奖励模型_20261211.xlsx")
BACKUP_DIR = Path(r"F:\FPSGAMEData\ArtProduction\HedgeMaze\20261220-ThornWheelbarrow\ExcelBackups")
SHEET_NAME = "08 树篱迷宫"


def copy_style(src_cell, dst_cell):
    if src_cell.has_style:
        dst_cell.font = copy(src_cell.font)
        dst_cell.fill = copy(src_cell.fill)
        dst_cell.border = copy(src_cell.border)
        dst_cell.alignment = copy(src_cell.alignment)
        dst_cell.number_format = src_cell.number_format


def main():
    assert EXCEL_PATH.exists(), f"Missing Excel workbook: {EXCEL_PATH}"
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = BACKUP_DIR / f"{EXCEL_PATH.stem}_backup_{ts}{EXCEL_PATH.suffix}"
    shutil.copy2(EXCEL_PATH, backup_path)
    print(f"[BACKUP] {backup_path}")

    wb = openpyxl.load_workbook(EXCEL_PATH)
    ws = wb[SHEET_NAME]

    # Locate existing footer row (should be Row 65 after invertedHourglass)
    wb_bak = openpyxl.load_workbook(backup_path)
    ws_bak = wb_bak[SHEET_NAME]
    orig_footer_row = 65
    for r in range(60, ws_bak.max_row + 1):
        v = ws_bak.cell(r, 1).value
        if isinstance(v, str) and v.startswith("注："):
            orig_footer_row = r
            break

    # Unmerge any existing ranges at row >= 64 (idempotent)
    to_unmerge = [str(rng) for rng in list(ws.merged_cells.ranges) if rng.min_row >= 64]
    for rng_str in to_unmerge:
        ws.unmerge_cells(rng_str)

    for r in range(64, max(ws.max_row + 1, 71)):
        for c in range(1, 17):
            ws.cell(r, c).value = None

    # Update R02 overview banner
    ws.cell(2, 1).value = (
        "格式对齐「02 逐事件映射」16 列标准；共收录树篱迷宫专属事件 #1「隐藏通道（hiddenPassage）」全 4 阶段节点"
        "（外围守卫石门 → 1 号前厅《伪全知之书》→ 2 号隐藏首领殿堂『魔眼菌丝树精』→ 3 号秘宝库宝箱）、"
        "专属红光事件 #2「游荡的观者（wanderingWatcher）」、专属红光事件 #3「荆棘绞笼祭坛（briarGallowsAltar）」、"
        "专属金光事件 #4「畸偶缝灯龛工作台（lanternHuskWorkbench）」、专属事件 #5「奇怪的落叶堆（strangeLeafPile，大纲待定稿）」、"
        "专属事件 #6「荆棘苦修者石像（thornboundPenitent，资产已接入、选项待设计）」、"
        "专属金光事件 #7「诡异的幽光枯树（eerieGlowDeadTree，资产与青色幽光已接入、选项待设计）」、"
        "专属金光事件 #8「幽灵蔷薇（ghostRose，资产与花朵青色幽光已接入、选项待设计）」、"
        "专属事件 #9「发条八音盒长椅（clockworkMusicBench，资产已接入、选项待设计）」、"
        "专属事件 #10「低语鸽舍（whisperingDovecote，鸽舍与中央精雕鸽子已接入、选项待设计）」、"
        "专属事件 #11「诡异石瓮（eerieStoneUrn，石瓮掏空内腔+深绿水体+青色连片烟雾已接入、选项待设计）」、"
        "专属事件 #12「咯吱作响的衣柜（creakingWardrobe，哥特衣柜+门缝青色幽光与薄雾+01 号旧木板咯吱环境音已定版、选项待设计）」、"
        "专属事件 #13「藤缠竖琴（vineboundHarp，349 万面高模分区保 UV 减面保留全弦与弦轴细节+漂浮光粒已接入、选项待设计）」、"
        "专属事件 #14「逆流骨灰沙漏（invertedHourglass，哥特腰轴可翻转铁冠亭+微划痕清透古玻璃+3D 上下骨灰沙堆与逆流光沙已接入、选项待设计）」及"
        "专属事件 #15「荆棘独轮车（thornWheelbarrow，清除后撑横杆下悬空残块及游离碎枝+重构双侧锻铁拉环与3D荆棘蔷薇古银徽盾吊牌已接入、选项待设计）」。"
        "5 个通用事件（冒险者遗物/神秘宝箱/古老女神像/恶魔雕像/诡异的镜子）与矿洞共用，详见「02 逐事件映射」；"
        "基准按 T1~T10（Base=27/16/8/0/−7/−15/−22/−30/−37/−45）与 [10%, 99%] 曲线计算。"
    )

    # Copy exact formatting from Rows 60-63 (invertedHourglass) into Rows 64-67 (thornWheelbarrow)
    for offset in range(4):
        src_r = 60 + offset
        dst_r = 64 + offset
        ws.row_dimensions[dst_r].height = ws.row_dimensions[src_r].height or 42
        for c in range(1, 17):
            copy_style(ws.cell(src_r, c), ws.cell(dst_r, c))

    # Populate Rows 64-67 cleanly (NO invented gameplay options/checks/rewards!)
    ws.cell(64, 1).value = "thornWheelbarrow"
    ws.cell(64, 2).value = "荆棘独轮车\n（选项待设计）"
    ws.cell(64, 4).value = (
        "【树篱迷宫专属池 #15 · 荆棘独轮车（已清理后撑横杆悬空残块并精雕重构双侧锻铁拉环与 3D 荆棘蔷薇古银吊牌，选项待后续开发）】\n"
        "• 视觉构型：停驻于 2.40×2.17 m 八角青苔石板台上的 1:1 哥特雕花橡木独轮车（轮径 65.5 cm、扶手 73.3 cm、车沿 86.8 cm、荆棘拱顶 109.4 cm，微埋 -1.2 cm）；车斗饰以哥特尖拱浮雕与锈红铁箍，车内堆满灰白碎石与翻涌带刺枯黑荆棘，盘根自石板爬升缠绕支腿与木轮；车厢两侧锻铁大拉环与锁链各悬垂一枚 3D 立体荆棘蔷薇纹章古银徽盾（含 7 枚铆钉、双阶倒角框、五瓣哥特蔷薇浮雕与八面棱锥坠饰）。\n"
        "• 性能与资产工艺：清除全部 7 处游离悬空残块（含图 1 后撑横杆下双残片与侧板/轮辐碎刺），以零破洞平面拟合+2D 调和橡木补绘修复原糊化吊牌区域；SM_HM_TWB_Wheelbarrow（120,469 面，Nanite 开启，explicit_tangents=True，fallback_relative_error=0.25 产出 53,838 回退面，2 个解析 KBoxElem CTF_USE_SIMPLE_AS_COMPLEX）；槽 0 M_HM_TWB_Wheelbarrow 复用 2K BC/N + 1K ORM 流送贴图，槽 1 M_HM_TWB_PendantMetal 走 24 射线 BVH AO 顶点色古银/锻铁着色（+0 MB 新增贴图显存、0 Tick、专服零开销）。\n"
        "• 当前接入状态：已加入树篱迷宫专属单房池（第 14 项单房专属）并随模块化过渡房自动刷新；当前互动仅展示外观描述与「暂且离开」，不消耗节点。"
    )
    for r in range(64, 68):
        ws.cell(r, 3).value = "待定（金/红）"

    # Rows 64-66: Intentionally blank option slots for user to author later
    for r in range(64, 67):
        for c in range(5, 17):
            ws.cell(r, c).value = None
        ws.row_dimensions[r].height = 38

    # Row 67: Active safe-leave placeholder option
    ws.cell(67, 5).value = "暂且离开"
    ws.cell(67, 6).value = "无检定"
    for c in (7, 8, 9, 10, 11, 13, 15):
        ws.cell(67, c).value = "—"
    ws.cell(67, 12).value = "事件选项与内容待后续开发；不计入节点消耗"
    ws.cell(67, 14).value = "无"
    ws.cell(67, 16).value = "无"
    ws.row_dimensions[67].height = 28

    ws.merge_cells("A64:A67")
    ws.merge_cells("B64:B67")
    ws.merge_cells("D64:D67")

    # Row 68 spacer + Row 69 footer note
    ws.row_dimensions[68].height = 12
    for c in range(1, 17):
        copy_style(ws_bak.cell(orig_footer_row, c), ws.cell(69, c))
    ws.row_dimensions[69].height = ws_bak.row_dimensions[orig_footer_row].height or 48
    ws.cell(69, 1).value = (
        "注：后续新增树篱迷宫随机事件直接在本表末行续写（保持 16 列格式与灯色着色）；"
        "标准开发流程、UI 尺寸与文案规格见技能「ue5-dungeon-random-event-workflow」。"
        "快捷调试指令：fps.HedgeMaze.TeleportHiddenPassage / TeleportWanderingWatcher / TeleportBriarGallowsAltar / "
        "TeleportLanternHuskWorkbench / TeleportStrangeLeafPile / TeleportThornboundPenitent / TeleportEerieGlowDeadTree / "
        "TeleportGhostRose / TeleportClockworkMusicBench / TeleportWhisperingDovecote / TeleportEerieStoneUrn / "
        "TeleportCreakingWardrobe / TeleportVineboundHarp / TeleportInvertedHourglass / TeleportThornWheelbarrow / GiveHorrificEyeball / "
        "fps.Dungeon.SpawnWanderingWatcher / fps.Dungeon.SpawnBriarGallowsAltar / fps.Dungeon.SpawnLanternHuskWorkbench / "
        "fps.Dungeon.SpawnStrangeLeafPile / fps.Dungeon.SpawnThornboundPenitent / fps.Dungeon.SpawnEerieGlowDeadTree / "
        "fps.Dungeon.SpawnGhostRose / fps.Dungeon.SpawnClockworkMusicBench / fps.Dungeon.SpawnWhisperingDovecote / "
        "fps.Dungeon.SpawnEerieStoneUrn / fps.Dungeon.SpawnCreakingWardrobe / fps.Dungeon.SpawnVineboundHarp / "
        "fps.Dungeon.SpawnInvertedHourglass / fps.Dungeon.SpawnThornWheelbarrow。"
    )
    ws.merge_cells("A69:P69")

    try:
        wb.save(EXCEL_PATH)
        print(f"[SYNC] Saved {EXCEL_PATH} ({SHEET_NAME}: Rows 64-67 = thornWheelbarrow, Row 69 = Footer)")
    except PermissionError:
        staged_dir = BACKUP_DIR.parent / "ExcelSynced"
        staged_dir.mkdir(parents=True, exist_ok=True)
        staged = staged_dir / f"{EXCEL_PATH.stem}_synced{EXCEL_PATH.suffix}"
        wb.save(staged)
        print(f"[SYNC_LOCKED] Desktop Excel open; saved synced copy to {staged}")


if __name__ == "__main__":
    main()
