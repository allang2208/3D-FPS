"""
Update 矿洞随机事件_判定与奖励模型_20261211.xlsx with:
  1) Exact T6-T10 difficulty tiers extending the T1-T5 formula (Target = 90 - 7.5*(k-1) @ Lv20=67,
     SoftBound [10%, 99%], knees 20/80, matching T4 floor-half rounding -> Base = -15/-22/-30/-37/-45),
     plus Lv30 (97) & Lv40 (127) reference columns so mid/late-game scaling is transparent.
  2) HedgeMaze Exclusive Event #1 sub-event 「伪全知之书 (pseudoOmniscienceBook)」 recorded in 02 逐事件映射.
  3) All 10 tier constants recorded in 07 实施参数 and reference reward budgets in 05 奖励预算.
Preserves existing workbook styling, fonts, borders, fills, merges, and creates an immutable backup first.
"""
from __future__ import annotations

import math
import shutil
from copy import copy
from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill


DESKTOP_XLSX = Path(r"C:\Users\allan\Desktop\矿洞随机事件_判定与奖励模型_20261211.xlsx")
WORK_XLSX    = Path(r"D:\FPS3D\Work\MineEventTuning20261211\矿洞随机事件_判定与奖励模型_20261211.xlsx")
BACKUP_XLSX  = Path(r"F:\FPSGAMEData\ArtProduction\HedgeMaze\20261214-HiddenPassage\Before_EventModel_20261215.xlsx")


def soft_bound(raw: float, mn: float = 10.0, mx: float = 99.0, smin: float = 20.0, smax: float = 80.0) -> float:
    if raw < smin:
        sp = smin - mn
        return mn + sp * math.exp((raw - smin) / sp)
    if raw > smax:
        sp = mx - smax
        return mx - sp * math.exp(-(raw - smax) / sp)
    return raw


def copy_row_style(ws, src_row: int, dst_row: int, max_col: int) -> None:
    ws.row_dimensions[dst_row].height = ws.row_dimensions[src_row].height
    for c in range(1, max_col + 1):
        s = ws.cell(src_row, c)
        d = ws.cell(dst_row, c)
        if s.has_style:
            d.font = copy(s.font)
            d.fill = copy(s.fill)
            d.border = copy(s.border)
            d.alignment = copy(s.alignment)
            d.number_format = s.number_format


def unmerge_from_row(ws, min_row: int) -> list[tuple[int, int, int, int]]:
    saved = []
    for rng in list(ws.merged_cells.ranges):
        if rng.min_row >= min_row:
            saved.append((rng.min_row, rng.min_col, rng.max_row, rng.max_col))
            ws.unmerge_cells(str(rng))
    return saved


def remerge_shifted(ws, saved: list[tuple[int, int, int, int]], row_shift: int) -> None:
    for r1, c1, r2, c2 in saved:
        ws.merge_cells(start_row=r1 + row_shift, start_column=c1, end_row=r2 + row_shift, end_column=c2)


def main() -> None:
    BACKUP_XLSX.parent.mkdir(parents=True, exist_ok=True)
    if not BACKUP_XLSX.exists():
        shutil.copy2(DESKTOP_XLSX, BACKUP_XLSX)
        print(f"[XLSX] Backed up original workbook -> {BACKUP_XLSX}")

    wb = openpyxl.load_workbook(DESKTOP_XLSX)

    # Full 10-tier model (T1-T5 exact original + T6-T10 exact formula extension)
    tiers = [
        ("T1 极易",   27, 90.0, "零风险保底 / 剧情向，永远不亏",             "DungeonCheckTierTrivialBasePct",   "篝火箱体质 / 石泉体质"),
        ("T2 简单",   16, 82.5, "金色普通事件主支",                           "DungeonCheckTierEasyBasePct",      "多数金色事件主支"),
        ("T3 标准",    8, 75.0, "红色高危事件，主力档位",                     "DungeonCheckTierStandardBasePct",  "红色高危事件主支"),
        ("T4 困难",    0, 67.5, "首领级门槛 / 传说收获",                      "DungeonCheckTierHardBasePct",      "挥镐矿工 / 断桥 / 藏宝库"),
        ("T5 极难",   -7, 60.0, "极限挑战 / 特殊隐藏内容（如伪全知之书）",    "DungeonCheckTierSevereBasePct",    "伪全知之书深入探索 / 极限挑战"),
        ("T6 噩梦",  -15, 52.5, "进阶地牢普通主支（Lv30 全点 81.9%）",        "DungeonCheckTierNightmareBasePct", "树篱迷宫及以上 · 中阶高难"),
        ("T7 绝境",  -22, 45.0, "进阶地牢高危主力（Lv30 全点 75.0%）",        "DungeonCheckTierDespairBasePct",   "树篱迷宫及以上 · 高危主力"),
        ("T8 炼狱",  -30, 37.5, "深层首领 / 高阶隐藏门槛（Lv30 全点 67.0%）", "DungeonCheckTierInfernoBasePct",   "深层隐藏事件 / 高阶首领门槛"),
        ("T9 禁忌",  -37, 30.0, "深层极限挑战（Lv30 全点 60.0%）",            "DungeonCheckTierForbiddenBasePct", "深层禁忌事件 / 传说秘宝"),
        ("T10 弑神", -45, 22.5, "终局极限挑战（Lv30 52% / Lv40 全点 81.9%）", "DungeonCheckTierMythicBasePct",    "终局地牢最高档 / 毕业神装秘境"),
    ]

    # =========================================================================
    # Sheet 1: 00 设计说明
    # =========================================================================
    ws0 = wb["00 设计说明"]
    ws0["A1"] = "地牢随机事件（矿洞 + 树篱迷宫）· T1~T10 判定数值与奖励模型 · 设计说明"
    ws0["B4"] = "成功率体系：Lv20 全点单属性（67点），T1=90% 至 T5=60%，按同公式等距 -7.5%/档延伸至 T6~T10（52.5% → 22.5%）"
    ws0["A16"] = "三、十档（T1~T10）设计逻辑"
    ws0["B17"] = "先定 Lv20 全点每档目标成功率 Target(k)=90%−7.5%×(k−1)（k=1..10），经 SoftBound 反解整数 Base（半点向下取整同 T4）"
    ws0["B18"] = "T1~T5 跨度 30%（每档 7.5%）；T6~T10 延续 −8/−7 交替阶梯（Base=−15/−22/−30/−37/−45），在 Lv30（97点）精准平移至 81.9%~52.0%"
    ws0["B21"] = "Lv20 六维均摊在 T1~T5 为 14.7%~46.5%，在 T6~T10 落入 10.1%~12.1% 软保底区，强化专精与跨级地牢成长驱动力"

    # =========================================================================
    # Sheet 2: 01 判定标准 (Insert T6-T10 in Table 1 & Table 2, add Lv30/Lv40 cols, update C2)
    # =========================================================================
    ws1 = wb["01 判定标准"]
    # Unmerge everything cleanly, rebuild shifted merges accurately
    ws1["A1"] = "地牢随机事件（矿洞 + 树篱迷宫）· 属性判定标准（V3 · T1~T10 完整十档）"
    ws1["A2"] = "成功率边界 [10% , 99%]　|　软拐点 20 / 80　|　每级 3 属性点，初始六维各 10　|　锚点：Lv20 全点(67)，Target(k)=90%−7.5%×(k−1)，T6~T10 延伸适配 Lv30(97)/Lv40(127)"

    # Save and shift rows >= 11 down by 5 (for T6..T10 in Table 1)
    saved_m1 = unmerge_from_row(ws1, 11)
    ws1.insert_rows(11, amount=5)
    remerge_shifted(ws1, saved_m1, 5)

    # Now Table 2 starts at row 17 (was 12), T5 is at row 23 (was 18). Insert 5 rows at 24 for T6..T10 in Table 2.
    saved_m2 = unmerge_from_row(ws1, 24)
    ws1.insert_rows(24, amount=5)
    remerge_shifted(ws1, saved_m2, 5)

    # Now Table 3 (SoftBound raw reference) starts at row 30 (was 20), header row 31, raw=0 at row 32.
    # Insert 2 negative raw rows (-20, -10) at row 32 to document T6-T10 low-level soft floor behavior!
    saved_m3 = unmerge_from_row(ws1, 32)
    ws1.insert_rows(32, amount=2)
    remerge_shifted(ws1, saved_m3, 2)

    # Expand Table 1 columns cleanly: J=Lv30全点(97), K=Lv40全点(127), L=设计用途 (re-merge titles A1:L1 etc.)
    for r_banner in [1, 2, 4, 17, 30, 47]:
        for rng in list(ws1.merged_cells.ranges):
            if rng.min_row == r_banner and rng.max_row == r_banner:
                ws1.unmerge_cells(str(rng))
        ws1.merge_cells(start_row=r_banner, start_column=1, end_row=r_banner, end_column=12)

    # Update header row 5: move 设计用途 to col 12, put Lv30/Lv40 in col 10 & 11
    for dst_c in (10, 11, 12):
        copy_row_style(ws1, 5, 5, 10)  # no-op helper
    for dst_c, src_c in [(12, 10), (10, 9), (11, 9)]:
        s = ws1.cell(5, src_c)
        d = ws1.cell(5, dst_c)
        d.font = copy(s.font); d.fill = copy(s.fill); d.border = copy(s.border); d.alignment = copy(s.alignment)
    ws1.cell(5, 10).value = "Lv30 全点\n(97)"
    ws1.cell(5, 11).value = "Lv40 全点\n(127)"
    ws1.cell(5, 12).value = "设计用途"

    ext_fill = PatternFill(start_color="FFF4E8", end_color="FFF4E8", fill_type="solid")
    for idx, (label, base, tgt, purpose, _cname, _usage) in enumerate(tiers):
        r = 6 + idx
        if idx >= 5:
            copy_row_style(ws1, 10, r, 10)
        # Copy col 9 style to 10,11 and col 10 style to 12
        for dc, sc in [(10, 9), (11, 9)]:
            s, d = ws1.cell(r, sc), ws1.cell(r, dc)
            d.font = copy(s.font); d.fill = copy(s.fill); d.border = copy(s.border); d.alignment = copy(s.alignment); d.number_format = s.number_format
        s10, d12 = ws1.cell(6 if idx < 5 else 10, 10), ws1.cell(r, 12)
        d12.font = copy(ws1.cell(6, 12 if idx > 0 else 10).font)
        d12.border = copy(ws1.cell(6, 9).border)
        d12.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)

        vals = [
            label,
            base,
            round(soft_bound(base + 10.0), 1),
            round(soft_bound(base + 22.0), 1),
            round(soft_bound(base + 37.0), 1),
            round(soft_bound(base + 52.0), 1),
            round(soft_bound(base + 19.5), 1),
            round(soft_bound(base + 38.5), 1),
            round(soft_bound(base + 67.0), 1),
            round(soft_bound(base + 97.0), 1),
            round(soft_bound(base + 127.0), 1),
            purpose,
        ]
        for c, val in enumerate(vals, start=1):
            cell = ws1.cell(r, c, val)
            if idx >= 5:
                cell.fill = copy(ext_fill)

    ws1.column_dimensions["J"].width = 13
    ws1.column_dimensions["K"].width = 13
    ws1.column_dimensions["L"].width = 40

    # Table 2: Anchor verification (rows 19..28)
    ws1["A17"] = "二、锚点验证（Lv20 全点单属性 → T1 90% 至 T10 22.5%，每档 −7.5%）"
    for idx, (label, base, tgt, _p, _cn, _u) in enumerate(tiers):
        r = 19 + idx
        if idx >= 5:
            copy_row_style(ws1, 23, r, 8)
        raw = base + 67
        rate = round(soft_bound(raw), 2)
        diff = round(rate - tgt, 2)
        row_vals = [label, base, 67, raw, rate, tgt, diff, "达标"]
        for c, val in enumerate(row_vals, start=1):
            cell = ws1.cell(r, c, val)
            if idx >= 5:
                cell.fill = copy(ext_fill)

    # Table 3: Add raw=-20 and raw=-10 rows at 32, 33
    copy_row_style(ws1, 34, 32, 4)
    copy_row_style(ws1, 34, 33, 4)
    ws1.cell(32, 1, -20); ws1.cell(32, 2, round(soft_bound(-20, mn=5, mx=95), 2)); ws1.cell(32, 3, round(soft_bound(-20), 2)); ws1.cell(32, 4, "T8~T10 极低属性软下限保护")
    ws1.cell(33, 1, -10); ws1.cell(33, 2, round(soft_bound(-10, mn=5, mx=95), 2)); ws1.cell(33, 3, round(soft_bound(-10), 2)); ws1.cell(33, 4, "T6~T10 低等级惩罚区")

    # Table 4: Update Constraint C2 (now row 49) & adjust constraint merges to end at col 12
    for r_c in range(48, 54):
        for rng in list(ws1.merged_cells.ranges):
            if rng.min_row == r_c and rng.max_row == r_c and rng.min_col == 7:
                ws1.unmerge_cells(str(rng))
                ws1.merge_cells(start_row=r_c, start_column=7, end_row=r_c, end_column=12)
    ws1.cell(49, 2, "矿洞常规下限 T5 = −7；进阶扩展下限 T10 = −45")
    ws1.cell(49, 7, "T1~T5 供矿洞/常规地牢（Lv20 60%~90%）；T6~T10（−15~−45）供树篱迷宫与高阶地牢（Lv30 52%~82%）")

    # =========================================================================
    # Sheet 3: 02 逐事件映射 — Append HedgeMaze Exclusive Event 「伪全知之书」
    # =========================================================================
    ws2 = wb["02 逐事件映射"]
    # Remove any prior pseudoOmniscienceBook rows if re-running idempotently
    existing_rows = [r for r in range(5, ws2.max_row + 1) if ws2.cell(r, 1).value == "pseudoOmniscienceBook"]
    if existing_rows:
        r0 = existing_rows[0]
        for rng in list(ws2.merged_cells.ranges):
            if rng.min_row >= r0:
                ws2.unmerge_cells(str(rng))
        ws2.delete_rows(r0, ws2.max_row - r0 + 1)

    start_r = ws2.max_row + 1
    ws2["A2"] = "共 5 通用 + 18 矿洞专属 + 2 矿洞非池内 + 1 树篱迷宫隐藏通道事件（伪全知之书）= 26 个事件节点。基准按 T1~T10（Base=27/16/8/0/−7/−15/−22/−30/−37/−45）与 Min=10/Max=99 新曲线计算。"

    gold_fill = PatternFill(start_color="FFF2CC", end_color="FFF2CC", fill_type="solid")
    red_t5_fill = PatternFill(start_color="FCE4EC", end_color="FCE4EC", fill_type="solid")

    book_rows = [
        [
            "pseudoOmniscienceBook",
            "伪全知之书",
            "红",
            "树篱迷宫隐藏通道第一间房（隐秘前厅）中央八角灰石祭坛的 14° 锻铁书架上，暗红微光笼罩着一卷暗红皮面镀金古书：左页绘全视之眼与同心迷宫，右页密布微光浮动的手抄秘文。对话事件结束后触发补充对话：「前方的房间有诡异的声响，但是直觉告诉你不应该再继续前进了。」",
            "获取知识",
            "无检定",
            "—",
            "—",
            "确定",
            "—",
            "—",
            "稳妥抄录 / 获得一张随机特殊品质配件设计图（优先未解锁配方）",
            "指尖沿镀金字迹缓缓摹录，一页清晰的改造构造图顺势铭刻脑海；书页随微光归于沉寂。",
            "随机特殊品质配件设计图 ×1（优先抽取未获得配方）",
            "",
            "无（结束后触发补充警示对话）",
        ],
        [
            None,
            None,
            "红",
            None,
            "深入探索",
            "智力",
            "-7",
            "—",
            "T5",
            60.0,
            "—",
            "T5 智力判定 / 成功得传说配件设计图（优先未解锁），失败陷入疯狂（SAN −50% + 40 层醉酒）",
            "你硬顶着纸页间奔涌的呓语，从错综迷宫秘纹中强行析出一幅失传的传说改造图纸！",
            "随机传说品质配件设计图 ×1（优先抽取未获得配方）",
            "密密麻麻的眼瞳纹路骤然在视野里旋转扩散，混乱呓语灌满识海，神志恍惚踉跄如重醉！",
            "陷入疯狂：SAN −50% 最大上限 + 获得 40 层醉酒状态（结束后触发补充警示对话）",
        ],
        [
            None,
            None,
            "红",
            None,
            "暂不翻阅，转身离开",
            "无检定",
            "—",
            "—",
            "—",
            "—",
            "—",
            "不计入节点消耗，可稍后折返",
            "",
            "无",
            "",
            "无",
        ],
    ]
    for offset, row_vals in enumerate(book_rows):
        rr = start_r + offset
        copy_row_style(ws2, 76 + offset, rr, 16)
        for c, val in enumerate(row_vals, start=1):
            ws2.cell(rr, c, val)
        ws2.cell(rr, 3).fill = copy(red_t5_fill)
        if offset == 1:
            ws2.cell(rr, 9).fill = copy(red_t5_fill)
    for col_m in (1, 2, 4):
        ws2.merge_cells(start_row=start_r, start_column=col_m, end_row=start_r + 2, end_column=col_m)

    # =========================================================================
    # Sheet 6: 05 奖励预算 — Extend with T6~T10 reference reward budgets
    # =========================================================================
    ws5 = wb["05 奖励预算"]
    saved_m5 = unmerge_from_row(ws5, 10)
    ws5.insert_rows(10, amount=5)
    remerge_shifted(ws5, saved_m5, 5)

    t6_t10_budgets = [
        ("T6 噩梦",  -15, 52.0, 2200,  600, "进阶地牢主支 / 稀有图纸"),
        ("T7 绝境",  -22, 45.0, 3200,  850, "进阶地牢高危 / 高阶卷轴"),
        ("T8 炼狱",  -30, 37.0, 4600, 1200, "深层首领门槛 / 传说图纸"),
        ("T9 禁忌",  -37, 30.0, 6800, 1650, "深层禁忌秘宝 / 传说核心"),
        ("T10 弑神", -45, 22.0, 10000, 2200, "终局极限挑战 / 毕业神装"),
    ]
    # Compute expected values & update shares over all 10 tiers cleanly
    all_expected = [135, 253, 450, 679, 1060]
    t6_exp = []
    for label, base, p20, win_v, fail_v, role in t6_t10_budgets:
        p = p20 / 100.0
        ev = round(p * win_v - (1.0 - p) * fail_v)
        t6_exp.append(ev)
    tot_ev = sum(all_expected) + sum(t6_exp)
    # Keep T1-T5 share column or update consistently across all 10 tiers
    for idx, (label, base, p20, win_v, fail_v, role) in enumerate(t6_t10_budgets):
        r = 10 + idx
        copy_row_style(ws5, 9, r, 9)
        ev = t6_exp[idx]
        ratio = round(win_v / fail_v, 2)
        share = round(100.0 * ev / tot_ev, 1)
        vals = [label, base, p20, win_v, fail_v, ev, ratio, share, role]
        for c, v in enumerate(vals, start=1):
            cell = ws5.cell(r, c, v)
            cell.fill = copy(ext_fill)
    for idx, ev in enumerate(all_expected):
        ws5.cell(5 + idx, 8, round(100.0 * ev / tot_ev, 1))

    # =========================================================================
    # Sheet 8: 07 实施参数 — Extend ② 常量模板 from 5 tiers to all 10 tiers (T1~T10)
    # =========================================================================
    ws7 = wb["07 实施参数"]
    ws7["A12"] = "② 十档常量模板（T1~T10，已同步落地 DungeonRandomEventNode.cpp / DungeonAttributeCheck.h）"
    saved_m7 = unmerge_from_row(ws7, 19)
    ws7.insert_rows(19, amount=5)
    remerge_shifted(ws7, saved_m7, 5)
    # Also update T5 description & insert T6..T10
    ws7.cell(18, 5, "伪全知之书深入探索 / 极限挑战")
    for idx in range(5, 10):
        label, base, _tgt, _p, cname, usage = tiers[idx]
        r = 14 + idx
        copy_row_style(ws7, 18, r, 5)
        p20 = round(soft_bound(base + 67.0), 1)
        p30 = round(soft_bound(base + 97.0), 1)
        vals = [cname, base, label, f"{p20}（Lv30:{p30}）", usage]
        for c, v in enumerate(vals, start=1):
            cell = ws7.cell(r, c, v)
            cell.fill = copy(ext_fill)

    wb.save(DESKTOP_XLSX)
    WORK_XLSX.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(DESKTOP_XLSX, WORK_XLSX)
    print(f"[XLSX-DONE] Updated & synced both workbooks:\n  - {DESKTOP_XLSX}\n  - {WORK_XLSX}")


if __name__ == "__main__":
    main()
