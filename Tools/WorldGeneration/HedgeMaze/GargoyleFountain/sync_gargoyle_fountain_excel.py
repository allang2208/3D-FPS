"""Backup & sync Desktop Excel workbook `08 树篱迷宫` for HedgeMaze Event #16:
  「石像鬼喷泉 (`gargoyleFountain`)」

Strictly respects user workflow:
  - Registers asset, event ID, scope & ClearwaterV2/T3-jet summary in `08 树篱迷宫` (Rows 68-71).
  - Leaves Option rows 68-70 completely blank for the user to author later (NO invented choices/checks/rewards).
  - Keeps Row 71 as the active placeholder safe-leave row (`暂且离开`).
  - Shifts footer note cleanly to Row 73 and updates R02 & console shortcut list.
"""
from __future__ import annotations

import shutil
from copy import copy
from datetime import datetime
from pathlib import Path
import openpyxl

EXCEL_PATH = Path(r"C:\Users\allan\Desktop\矿洞随机事件_判定与奖励模型_20261211.xlsx")
BACKUP_DIR = Path(r"F:\FPSGAMEData\ArtProduction\HedgeMaze\20261221-GargoyleFountain\ExcelBackups")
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
    orig_footer_row = 69
    for r in range(64, ws_bak.max_row + 1):
        v = ws_bak.cell(r, 1).value
        if isinstance(v, str) and v.startswith("注："):
            orig_footer_row = r
            break

    # Unmerge any existing ranges at row >= 68 (idempotent)
    to_unmerge = [str(rng) for rng in list(ws.merged_cells.ranges) if rng.min_row >= 68]
    for rng_str in to_unmerge:
        ws.unmerge_cells(rng_str)

    for r in range(68, max(ws.max_row + 1, 75)):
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
        "专属事件 #15「荆棘独轮车（thornWheelbarrow，清除后撑横杆下悬空残块及游离碎枝+重构双侧锻铁拉环与3D荆棘蔷薇古银徽盾吊牌已接入、选项待设计）」及"
        "专属事件 #16「石像鬼喷泉（gargoyleFountain，2.93×2.69×2.15m 哥特石像鬼石池+认可版 ClearwaterV2Rain 水体与 T3 风格重力嘴部喷流/水冠/飞沫已接入、选项待设计）」。"
        "5 个通用事件（冒险者遗物/神秘宝箱/古老女神像/恶魔雕像/诡异的镜子）与矿洞共用，详见「02 逐事件映射」；"
        "基准按 T1~T10（Base=27/16/8/0/−7/−15/−22/−30/−37/−45）与 [10%, 99%] 曲线计算。"
    )

    # Copy exact formatting from Rows 64-67 (thornWheelbarrow) into Rows 68-71 (gargoyleFountain)
    for offset in range(4):
        src_r = 64 + offset
        dst_r = 68 + offset
        ws.row_dimensions[dst_r].height = ws.row_dimensions[src_r].height or 42
        for c in range(1, 17):
            copy_style(ws.cell(src_r, c), ws.cell(dst_r, c))

    # Populate Rows 68-71 cleanly (NO invented gameplay options/checks/rewards!)
    ws.cell(68, 1).value = "gargoyleFountain"
    ws.cell(68, 2).value = "石像鬼喷泉\n（选项待设计）"
    ws.cell(68, 4).value = (
        "【树篱迷宫专属池 #16 · 石像鬼喷泉（已接入认可版 ClearwaterV2Rain 水体与 T3 风格嘴部重力喷水/水冠/飞沫，选项待后续开发）】\n"
        "• 视觉构型：2.93×2.69×2.15 m 哥特石灰岩石像鬼喷泉（微埋 -1.2 cm 贴地）；后方尖拱石壁盘附枯黑古根与层菌，中央石台蹲踞振翼獠牙石像鬼并垂挂锈铁断链；八角深石池内蓄 30.1 cm 清澈活水（水面 Z=40.83 cm、池沿 51.06 cm），一股重力抛物线清泉自石像鬼咽喉深处涌过下颚、越过断链倾入池心前部，激起扇贝状半透明水冠、飞溅水珠、碎浪白沫与逐圈扩散的落水同心涟漪。\n"
        "• 性能与水体工艺：清除 16 处零散游离微碎块；主体 SM_HM_GF_Fountain（195,683 面，Nanite 开启，explicit_tangents=True，fallback_relative_error=0.25 产出 73,485 回退面，3 个解析 KBoxElem CTF_USE_SIMPLE_AS_COMPLEX；M_HM_GF_Fountain 含 2K BC/N + 1K ORM 流送贴图与池内毛细湿润加深带）；水盆 SM_HM_GF_BasinWater（Non-Nanite 4,512 面，无碰撞）绑定基于最新认可版 /Game/Fluids/ClearwaterV2Rain/M_CWR_Cup 的 MI_HM_GF_BasinWater（动态世界坐标 SpringOrigin 精准对齐落水点，支持落水涟漪、白沫、焦散、雨纹与 RiverPilotFX 击水波场）；喷流 SM_HM_GF_WaterJet（Non-Nanite 6,508 面，M_HM_GF_WaterJet 复用 T3 沉陷圣泉 ClearwaterV2 四族重力水柱着色并做 Local→World WPO 任意朝向免疫），叠加 3D 衰减细流环境音（0 Tick、专服/专服 PIE 零分配零开销）。\n"
        "• 当前接入状态：已加入树篱迷宫专属单房池（第 15 项单房专属）并随模块化过渡房自动刷新；当前互动仅展示外观描述与「暂且离开」，不消耗节点。"
    )
    for r in range(68, 72):
        ws.cell(r, 3).value = "待定（金/红）"

    # Rows 68-70: Intentionally blank option slots for user to author later
    for r in range(68, 71):
        for c in range(5, 17):
            ws.cell(r, c).value = None
        ws.row_dimensions[r].height = 38

    # Row 71: Active safe-leave placeholder option
    ws.cell(71, 5).value = "暂且离开"
    ws.cell(71, 6).value = "无检定"
    for c in (7, 8, 9, 10, 11, 13, 15):
        ws.cell(71, c).value = "—"
    ws.cell(71, 12).value = "事件选项与内容待后续开发；不计入节点消耗"
    ws.cell(71, 14).value = "无"
    ws.cell(71, 16).value = "无"
    ws.row_dimensions[71].height = 28

    ws.merge_cells("A68:A71")
    ws.merge_cells("B68:B71")
    ws.merge_cells("D68:D71")

    # Row 72 spacer + Row 73 footer note
    ws.row_dimensions[72].height = 12
    for c in range(1, 17):
        copy_style(ws_bak.cell(orig_footer_row, c), ws.cell(73, c))
    ws.row_dimensions[73].height = ws_bak.row_dimensions[orig_footer_row].height or 48
    ws.cell(73, 1).value = (
        "注：后续新增树篱迷宫随机事件直接在本表末行续写（保持 16 列格式与灯色着色）；"
        "标准开发流程、UI 尺寸与文案规格见技能「ue5-dungeon-random-event-workflow」。"
        "快捷调试指令：fps.HedgeMaze.TeleportHiddenPassage / TeleportWanderingWatcher / TeleportBriarGallowsAltar / "
        "TeleportLanternHuskWorkbench / TeleportStrangeLeafPile / TeleportThornboundPenitent / TeleportEerieGlowDeadTree / "
        "TeleportGhostRose / TeleportClockworkMusicBench / TeleportWhisperingDovecote / TeleportEerieStoneUrn / "
        "TeleportCreakingWardrobe / TeleportVineboundHarp / TeleportInvertedHourglass / TeleportThornWheelbarrow / TeleportGargoyleFountain / GiveHorrificEyeball / "
        "fps.Dungeon.SpawnWanderingWatcher / fps.Dungeon.SpawnBriarGallowsAltar / fps.Dungeon.SpawnLanternHuskWorkbench / "
        "fps.Dungeon.SpawnStrangeLeafPile / fps.Dungeon.SpawnThornboundPenitent / fps.Dungeon.SpawnEerieGlowDeadTree / "
        "fps.Dungeon.SpawnGhostRose / fps.Dungeon.SpawnClockworkMusicBench / fps.Dungeon.SpawnWhisperingDovecote / "
        "fps.Dungeon.SpawnEerieStoneUrn / fps.Dungeon.SpawnCreakingWardrobe / fps.Dungeon.SpawnVineboundHarp / "
        "fps.Dungeon.SpawnInvertedHourglass / fps.Dungeon.SpawnThornWheelbarrow / fps.Dungeon.SpawnGargoyleFountain。"
    )
    ws.merge_cells("A73:P73")

    try:
        wb.save(EXCEL_PATH)
        print(f"[SYNC] Saved {EXCEL_PATH} ({SHEET_NAME}: Rows 68-71 = gargoyleFountain, Row 73 = Footer)")
    except PermissionError:
        staged_dir = BACKUP_DIR.parent / "ExcelSynced"
        staged_dir.mkdir(parents=True, exist_ok=True)
        staged = staged_dir / f"{EXCEL_PATH.stem}_synced{EXCEL_PATH.suffix}"
        wb.save(staged)
        print(f"[SYNC_LOCKED] Desktop Excel open; saved synced copy to {staged}")


if __name__ == "__main__":
    main()
