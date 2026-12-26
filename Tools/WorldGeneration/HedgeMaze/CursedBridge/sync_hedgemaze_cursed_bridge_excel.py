"""Backup & sync Desktop Excel workbook `08 树篱迷宫` for HedgeMaze Exclusive Crimson Event #18:
  「诡异的深渊断桥 (`hedgeCursedBridge`)」

Matches exact 17-column schema (Col A = 序号 18, Col B = hedgeCursedBridge, Col C = 诡异的深渊断桥, Col D = 红,
Col E = 事件简述, Cols F..Q = 3 options: 修复桥梁 [T6 力量] / 献祭灵魂 [T6 精神 1888] / 暂时离开).
"""
from __future__ import annotations

import shutil
from copy import copy
from datetime import datetime
from pathlib import Path
import openpyxl

EXCEL_PATH = Path(r"C:\Users\allan\Desktop\矿洞随机事件_判定与奖励模型_20261211.xlsx")
BACKUP_DIR = Path(r"F:\FPSGAMEData\ArtProduction\HedgeMaze\20261225-CursedBridge\ExcelBackups")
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

    # Locate Crimson template row (for red lamp cell styling) and existing footer row
    crimson_row = None
    orig_footer_row = ws_bak.max_row
    for r in range(4, ws_bak.max_row + 1):
        if ws_bak.cell(r, 4).value == "红" and crimson_row is None:
            crimson_row = r
        v = ws_bak.cell(r, 1).value
        if isinstance(v, str) and v.startswith("注："):
            orig_footer_row = r
    crimson_row = crimson_row or 71

    # Idempotent: find start row (either existing hedgeCursedBridge row or right after Event #17 end)
    start_row = 75
    for r in range(60, ws.max_row + 1):
        if ws.cell(r, 2).value == "hedgeCursedBridge":
            start_row = r
            break

    # Unmerge any ranges at or below start_row
    for rng_str in [str(rng) for rng in list(ws.merged_cells.ranges) if rng.min_row >= start_row]:
        ws.unmerge_cells(rng_str)
    for r in range(start_row, max(ws.max_row + 1, start_row + 6)):
        for c in range(1, 18):
            ws.cell(r, c).value = None

    # Update R02 banner (Col B is merged B2:Q2)
    old_b2 = ws.cell(2, 2).value or ""
    if "hedgeCursedBridge" not in old_b2:
        ws.cell(2, 2).value = (
            "格式对齐「02 逐事件映射」16 列标准；共收录树篱迷宫全部 18 个专属事件（#1 隐藏通道 4 阶段、#2 游荡的观者、"
            "#3 荆棘绞笼祭坛、#4 畸偶缝灯龛工作台、#5 奇怪的落叶堆、#6 荆棘苦修者石像、#7 诡异的幽光枯树、#8 幽灵蔷薇、"
            "#9 发条八音盒长椅、#10 低语鸽舍、#11 诡异石瓮、#12 咯吱作响的衣柜、#13 藤缠竖琴、#14 逆流骨灰沙漏、"
            "#15 荆棘独轮车、#16 石像鬼喷泉、#17 枯树悬灯石槽、#18 诡异的深渊断桥〔专属无水池 5×4 / 6×4 庭院、漆黑深渊、"
            "复刻矿洞断桥机制并升档至 T6/T6〕），均已完成正式选项、扩写对话、专属资产/特效与联机权威实现。"
            "5 个通用事件（冒险者遗物/神秘宝箱/古老女神像/恶魔雕像/诡异的镜子）已由 DungeonEventPoolRouter 按 30% 通用池 + 70% 专属池接入树篱迷宫生成池（详见「02 逐事件映射」）；"
            "基准按 T1~T10（Base=27/16/8/0/−7/−15/−22/−30/−37/−45）与 [10%, 99%] 曲线计算。"
        )

    # Copy base styles from Event #17 (Rows 71..74 -> 3 option rows start_row..start_row+2)
    style_src_rows = [71, 72, 74]
    for idx, src_r in enumerate(style_src_rows):
        dst_r = start_row + idx
        for c in range(1, 18):
            copy_style(ws_bak.cell(src_r, c), ws.cell(dst_r, c))
        # Apply crimson lamp styling to Col D
        copy_style(ws_bak.cell(crimson_row, 4), ws.cell(dst_r, 4))

    ws.row_dimensions[start_row + 0].height = 96
    ws.row_dimensions[start_row + 1].height = 76
    ws.row_dimensions[start_row + 2].height = 32

    # Populate merged left metadata (Cols A..E)
    ws.cell(start_row, 1).value = 18
    ws.cell(start_row, 2).value = "hedgeCursedBridge"
    ws.cell(start_row, 3).value = "诡异的深渊断桥"
    for r in range(start_row, start_row + 3):
        ws.cell(r, 4).value = "红"
    ws.cell(start_row, 5).value = (
        "【树篱迷宫专属红光事件 #18 · 诡异的深渊断桥（绑定无水池过渡房 HM_TR_BroadRect_5x4 / HM_TR_CloisterBay_6x4，每局必刷 1 处，全联机同步）】\n"
        "• 空间与场景：严格绑定无圣泉水池、仅具东西门洞（零南北岔道）的 5×4 经典长庭或 6×4 单墩双龛长庭；庭院中央 6 m 宽石板整齐截断为 24 m 漆黑深渊（0 贴图 SM6 M_HM_CB_AbyssVoid + 6 层免高度雾反蓝黑雾 M_HM_CB_AbyssDarkMist），哥特三肋拱券石板古桥（复用 M_HM_HP_CryptArchStone / M_HM_A22_Ashlar / M_HM_V8_ForgedGothicIron，4 道锻铁横杆全法兰盘与拼接套筒精密接合）在中段折断并垂落断拱碎石与锈铁锁链，东西双桥头均设交互告示牌「诡异的桥 · 切勿尝试跳跃」与双暗红信标。\n"
        "• 机制复刻与升档：完整复刻矿洞 M4 断桥「8 cm 隐形空气墙 + 尝试跳跃=强制下坠深渊即死 + 修复后合拢桥面并撤除空气墙 + 失败不消耗可无限重试」机制；双检定由矿洞 T4(Base=0, Lv20=67%) 升级至 **T6 噩梦(Base=−15, Lv20=52.0% / Lv30=81.9%)**，力量失败伏击改为树篱原生构装体（提灯畸偶 ×2 + 持烛魔偶 ×3，严格刷在玩家同侧并封锁红光铁栅门）。\n"
        "• 开场对话（UI 正式稿，143字）：暗红微光映着裂开的青石边缘，一道深不见底的漆黑深渊将整座树篱庭院硬生生劈作两半。横跨裂隙的哥特石板古桥在中段齐根崩断，碎裂的拱石桥板与锈铁锁链垂入翻涌的黑雾，桥头石墩上孤立着一块暗红告示牌——「诡异的桥 · 切勿尝试跳跃」。\n"
        "一道看不见却冰冷刺骨的诡异空气墙横亘在深渊正中，既封死了强行纵身飞跃的可能，也断绝了绕道通行的去路。若不将断桥合拢，你便无法踏向对岸——你打算如何应对？"
    )

    # Row 0: Option 0 — 修复桥梁 (Strength T6, Base=-15, Lv20=52%, Δ=-15 vs Mine T4)
    r0 = start_row
    ws.cell(r0, 6).value = "修复桥梁"
    ws.cell(r0, 7).value = "力量"
    ws.cell(r0, 8).value = 0
    ws.cell(r0, 9).value = 67
    ws.cell(r0, 10).value = "T6"
    ws.cell(r0, 11).value = 52
    ws.cell(r0, 12).value = -15
    ws.cell(r0, 13).value = "T6 力量判定（较矿洞 T4 升 2 档）/ 动静比较大，可能会引来树篱中的伏兵"
    ws.cell(r0, 14).value = (
        "伴随沉闷的巨石轰鸣，崩裂的哥特拱石、青石桥板与锻铁护栏在漆黑深渊上空重新咬合拼拢，封锁全室的无形空气墙随之崩散！"
        "你望着脚下严丝合缝的古石桥面长长叹了口气：「我恨桥。」\n"
        "【结算条】判定成功 · 断桥已合拢、空气墙已解除 · 「我恨桥。」"
    )
    ws.cell(r0, 15).value = "修复深渊断桥（显露可行走中段石板桥面 SM_HM_CB_BridgeRepairSpan）并解除 8 cm 隐形空气墙，开放东西通行（全队联机同步）"
    ws.cell(r0, 16).value = (
        "断拱石板在强拉之下猛然反震崩裂，飞溅的碎石与断铁狠狠砸伤了你！刺耳的碎石回声更惊动了树篱暗处游荡的畸偶群循声扑杀而来——击退伏兵后仍可再次尝试修复。\n"
        "【结算条】判定失败 · 10% 真伤 · 伏击：提灯畸偶 ×2 + 持烛魔偶 ×3（可再次尝试）"
    )
    ws.cell(r0, 17).value = "10% 最大生命真伤 + 玩家同侧刷出树篱原生伏击（提灯畸偶 ×2 + 持烛魔偶 ×3）并封锁红光铁栅门；清怪后可无限重试"

    # Row 1: Option 1 — 献祭灵魂 (Spirit T6, Base=-15, Lv20=52%, 1888 souls)
    r1 = start_row + 1
    ws.cell(r1, 6).value = "献祭灵魂"
    ws.cell(r1, 7).value = "精神"
    ws.cell(r1, 8).value = 0
    ws.cell(r1, 9).value = 67
    ws.cell(r1, 10).value = "T6"
    ws.cell(r1, 11).value = 52
    ws.cell(r1, 12).value = -15
    ws.cell(r1, 13).value = "T6 精神判定（较矿洞 T4 升 2 档）/ 明码标价1888灵魂，失败可无限重试"
    ws.cell(r1, 14).value = (
        "你以沉凝的精神意志压过漆黑深渊深处的诡异低语，断裂的拱石桥板与锻铁栏杆应声在半空重新拼合，封锁左右墙垣的无形空气墙彻底消散！"
        "看着终于恢复完整的哥特石桥，你忍不住嘀咕出声：「我恨桥。」\n"
        "【结算条】判定成功 · 断桥已合拢、空气墙已解除 · 「我恨桥。」"
    )
    ws.cell(r1, 15).value = "修复深渊断桥并解除无形空气墙，且不扣除灵魂（全队联机同步）"
    ws.cell(r1, 16).value = (
        "漆黑深渊间传来刺骨的贪婪回响，一缕缕灵魂被无形诡障硬生生抽离吞噬，但断桥依旧纹丝不动……你仍可再次尝试。\n"
        "【结算条】判定失败 · 损失灵魂 ×1888（可再次尝试）"
    )
    ws.cell(r1, 17).value = "需持有灵魂 ≥ 1888；失败扣除 1888 灵魂（节点不消耗，可无限重试）"

    # Row 2: Option 2 — 暂时离开
    r2 = start_row + 2
    ws.cell(r2, 6).value = "暂时离开"
    ws.cell(r2, 7).value = "无检定"
    for c in (8, 9, 10, 11, 12, 14, 16):
        ws.cell(r2, c).value = "—"
    ws.cell(r2, 13).value = "断桥与空气墙仍封锁去路"
    ws.cell(r2, 15).value = "无"
    ws.cell(r2, 17).value = "无（强行跨越/跳跃仍触深渊拉力并即死）"

    # Merge left metadata columns A..E across the 3 option rows
    for col_letter in ("A", "B", "C", "D", "E"):
        ws.merge_cells(f"{col_letter}{start_row}:{col_letter}{start_row + 2}")

    # Spacer row + Footer row
    spacer_row = start_row + 3
    footer_row = start_row + 4
    ws.row_dimensions[spacer_row].height = 12
    for c in range(1, 18):
        copy_style(ws_bak.cell(orig_footer_row, c), ws.cell(footer_row, c))
    ws.row_dimensions[footer_row].height = ws_bak.row_dimensions[orig_footer_row].height or 54

    old_footer = ws_bak.cell(orig_footer_row, 1).value or ""
    if "TeleportCursedBridge" not in old_footer:
        if "TeleportWitheredLanternTrough" in old_footer:
            new_footer = old_footer.replace(
                "TeleportWitheredLanternTrough",
                "TeleportWitheredLanternTrough / TeleportCursedBridge",
                1,
            )
        else:
            new_footer = old_footer + " / fps.HedgeMaze.TeleportCursedBridge"
    else:
        new_footer = old_footer
    ws.cell(footer_row, 1).value = new_footer
    ws.merge_cells(f"A{footer_row}:Q{footer_row}")

    try:
        wb.save(EXCEL_PATH)
        print(f"[SYNC_OK] Saved {EXCEL_PATH} ({SHEET_NAME}: Rows {start_row}..{start_row + 2} = #18 hedgeCursedBridge, Row {footer_row} = Footer)")
    except PermissionError:
        staged_dir = BACKUP_DIR.parent / "ExcelSynced"
        staged_dir.mkdir(parents=True, exist_ok=True)
        staged = staged_dir / f"{EXCEL_PATH.stem}_synced{EXCEL_PATH.suffix}"
        wb.save(staged)
        print(f"[SYNC_LOCKED] Desktop Excel open; saved synced copy to {staged}")


if __name__ == "__main__":
    main()
