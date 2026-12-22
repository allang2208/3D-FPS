"""Backup & sync Desktop Excel workbook `08 树篱迷宫` for HedgeMaze Event #17:
  「枯树悬灯石槽 (`witheredLanternTrough`)」

Strictly respects user workflow:
  - Registers asset, event ID, scope & Nanite/2K-glass-glow summary in `08 树篱迷宫` (Rows 72-75).
  - Leaves Option rows 72-74 completely blank for the user to author later (NO invented choices/checks/rewards).
  - Keeps Row 75 as the active placeholder safe-leave row (`暂且离开`).
  - Shifts footer note cleanly to Row 77 and updates R02 & console shortcut list.
"""
from __future__ import annotations

import shutil
from copy import copy
from datetime import datetime
from pathlib import Path
import openpyxl

EXCEL_PATH = Path(r"C:\Users\allan\Desktop\矿洞随机事件_判定与奖励模型_20261211.xlsx")
BACKUP_DIR = Path(r"F:\FPSGAMEData\ArtProduction\HedgeMaze\20261221-WitheredLanternTrough\ExcelBackups")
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

    wb_bak = openpyxl.load_workbook(backup_path)
    ws_bak = wb_bak[SHEET_NAME]
    orig_footer_row = 73
    for r in range(68, ws_bak.max_row + 1):
        v = ws_bak.cell(r, 1).value
        if isinstance(v, str) and v.startswith("注："):
            orig_footer_row = r
            break

    # Unmerge any existing ranges at row >= 72 (idempotent)
    to_unmerge = [str(rng) for rng in list(ws.merged_cells.ranges) if rng.min_row >= 72]
    for rng_str in to_unmerge:
        ws.unmerge_cells(rng_str)

    for r in range(72, max(ws.max_row + 1, 80)):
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
        "专属事件 #14「逆流骨灰沙漏（invertedHourglass，哥特腰轴可翻转铁冠亭+微划痕清透古玻璃+3D 上下骨灰沙堆与逆流光沙已接入、选项待设计）」、"
        "专属事件 #15「荆棘独轮车（thornWheelbarrow，清除后撑横杆下悬空残块及游离碎枝+重构双侧锻铁拉环与3D荆棘蔷薇古银徽盾吊牌已接入、选项待设计）」、"
        "专属事件 #16「石像鬼喷泉（gargoyleFountain，2.93×2.69×2.15m 哥特石像鬼石池+认可版 ClearwaterV2Rain 水体与 T3 风格重力嘴部喷流/水冠/飞沫已接入、选项待设计）」及"
        "专属事件 #17「枯树悬灯石槽（witheredLanternTrough，2.70×1.16×2.02m 破损哥特铁箍石槽+破壁枯树鬼手悬灯+镂空哥特铁窗与半透明磨砂玻璃+内腔铁烛台/幽青灵火芯与幽幽青光已接入、选项待设计）」。"
        "5 个通用事件（冒险者遗物/神秘宝箱/古老女神像/恶魔雕像/诡异的镜子）与矿洞共用，详见「02 逐事件映射」；"
        "基准按 T1~T10（Base=27/16/8/0/−7/−15/−22/−30/−37/−45）与 [10%, 99%] 曲线计算。"
    )

    # Copy exact formatting from Rows 68-71 (gargoyleFountain) into Rows 72-75 (witheredLanternTrough)
    for offset in range(4):
        src_r = 68 + offset
        dst_r = 72 + offset
        ws.row_dimensions[dst_r].height = ws.row_dimensions[src_r].height or 42
        for c in range(1, 17):
            copy_style(ws.cell(src_r, c), ws.cell(dst_r, c))

    # Populate Rows 72-75 cleanly (NO invented gameplay options/checks/rewards!)
    ws.cell(72, 1).value = "witheredLanternTrough"
    ws.cell(72, 2).value = "枯树悬灯石槽\n（选项待设计）"
    ws.cell(72, 4).value = (
        "【树篱迷宫专属池 #17 · 枯树悬灯石槽（V2：镂空哥特铁窗 + 半透明磨砂玻璃 + 内腔铁烛台与幽青灵火芯 + 幽幽青光，选项待后续开发）】\n"
        "• 视觉构型：2.70×1.16×2.02 m 破损哥特铁箍石槽（微埋 -1.2 cm 贴地，+X 阔面朝向玩家）；二阶石板上横陈铆接锈铁带与垂挂铁链的雕花石槽，中央槽壁被苍白枯树破石顶裂，盘根蔓延至石阶且树干丛生枯菌；扭曲如鬼手的枯枝顶端提着一盏镂空六角哥特铁框半透明提灯，透过半透明磨砂玻璃可见内腔锻铁烛台与一簇轻曳呼吸的幽青灵火，向外散出幽幽青光映亮鬼手、枯菌与石槽裂缘。\n"
        "• 性能与工艺：主体 SM_HM_WLT_Trough（196,005 面，Nanite 开启，explicit_tangents=True，fallback_relative_error=0.25，2 解析 KBoxElem CTF_USE_SIMPLE_AS_COMPLEX；M_HM_WLT_Trough 含 2K BC/N DX + 1K OptiX AO/ORM 流送贴图与内腔青光反弹）；独立客户端子件 SM_HM_WLT_LanternGlass（Non-Nanite 480 面，M_HM_WLT_LanternGlass 为 SM6 BLEND_TRANSLUCENT / TLM_SURFACE 菲涅尔半透明磨砂玻璃，SortPriority=1，+0 MB 贴图显存）与 SM_HM_WLT_LanternCore（Non-Nanite 748 面，M_HM_WLT_LanternCore 为 SM6 BLEND_TRANSLUCENT / Unlit 幽青灵火芯 + GPU WPO 微曳，SortPriority=0），叠加 1 盏无阴影幽青点光 WltLanternGlowLight（k=6.8、半径 380 cm、0 体积雾、0 Tick、专服/专服 PIE 零分配）。\n"
        "• 当前接入状态：已加入树篱迷宫专属单房池（第 16 项单房专属）并随模块化过渡房固定锚点刷新；当前互动仅展示两段式幽青悬灯外观描述与「暂且离开」，不消耗节点。"
    )
    for r in range(72, 76):
        ws.cell(r, 3).value = "待定（金/红）"

    # Rows 72-74: Intentionally blank option slots for user to author later
    for r in range(72, 75):
        for c in range(5, 17):
            ws.cell(r, c).value = None
        ws.row_dimensions[r].height = 38

    # Row 75: Active safe-leave placeholder option
    ws.cell(75, 5).value = "暂且离开"
    ws.cell(75, 6).value = "无检定"
    for c in (7, 8, 9, 10, 11, 13, 15):
        ws.cell(75, c).value = "—"
    ws.cell(75, 12).value = "事件选项与内容待后续开发；不计入节点消耗"
    ws.cell(75, 14).value = "无"
    ws.cell(75, 16).value = "无"
    ws.row_dimensions[75].height = 28

    ws.merge_cells("A72:A75")
    ws.merge_cells("B72:B75")
    ws.merge_cells("D72:D75")

    # Row 76 spacer + Row 77 footer note
    ws.row_dimensions[76].height = 12
    for c in range(1, 17):
        copy_style(ws_bak.cell(orig_footer_row, c), ws.cell(77, c))
    ws.row_dimensions[77].height = ws_bak.row_dimensions[orig_footer_row].height or 48
    ws.cell(77, 1).value = (
        "注：后续新增树篱迷宫随机事件直接在本表末行续写（保持 16 列格式与灯色着色）；"
        "标准开发流程、UI 尺寸与文案规格见技能「ue5-dungeon-random-event-workflow」。"
        "快捷调试指令：fps.HedgeMaze.TeleportHiddenPassage / TeleportWanderingWatcher / TeleportBriarGallowsAltar / "
        "TeleportLanternHuskWorkbench / TeleportStrangeLeafPile / TeleportThornboundPenitent / TeleportEerieGlowDeadTree / "
        "TeleportGhostRose / TeleportClockworkMusicBench / TeleportWhisperingDovecote / TeleportEerieStoneUrn / "
        "TeleportCreakingWardrobe / TeleportVineboundHarp / TeleportInvertedHourglass / TeleportThornWheelbarrow / "
        "TeleportGargoyleFountain / TeleportWitheredLanternTrough / GiveHorrificEyeball / "
        "fps.Dungeon.SpawnWanderingWatcher / fps.Dungeon.SpawnBriarGallowsAltar / fps.Dungeon.SpawnLanternHuskWorkbench / "
        "fps.Dungeon.SpawnStrangeLeafPile / fps.Dungeon.SpawnThornboundPenitent / fps.Dungeon.SpawnEerieGlowDeadTree / "
        "fps.Dungeon.SpawnGhostRose / fps.Dungeon.SpawnClockworkMusicBench / fps.Dungeon.SpawnWhisperingDovecote / "
        "fps.Dungeon.SpawnEerieStoneUrn / fps.Dungeon.SpawnCreakingWardrobe / fps.Dungeon.SpawnVineboundHarp / "
        "fps.Dungeon.SpawnInvertedHourglass / fps.Dungeon.SpawnThornWheelbarrow / fps.Dungeon.SpawnGargoyleFountain / "
        "fps.Dungeon.SpawnWitheredLanternTrough。"
    )
    ws.merge_cells("A77:P77")

    try:
        wb.save(EXCEL_PATH)
        print(f"[SYNC] Saved {EXCEL_PATH} ({SHEET_NAME}: Rows 72-75 = witheredLanternTrough, Row 77 = Footer)")
    except PermissionError:
        staged_dir = BACKUP_DIR.parent / "ExcelSynced"
        staged_dir.mkdir(parents=True, exist_ok=True)
        staged = staged_dir / f"{EXCEL_PATH.stem}_synced{EXCEL_PATH.suffix}"
        wb.save(staged)
        print(f"[SYNC_LOCKED] Desktop Excel open; saved synced copy to {staged}")


if __name__ == "__main__":
    main()
