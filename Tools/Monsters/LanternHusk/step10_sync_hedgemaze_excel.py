"""Step 10: Sync C:/Users/allan/Desktop/矿洞怪物数值审计表_20261213.xlsx with new HedgeMaze Lv5 Normal monster
ALanternHuskMonster (提灯畸偶) in both:
  - Sheet `08 树篱迷宫怪物全量总表` (9 HedgeMaze monsters: 4N / 2E / 3L)
  - Sheet `07 全游戏怪物同档属性总览` (46 total monsters)
Idempotent: skips insert if ALanternHuskMonster already exists, updates values cleanly in-place!
"""
from __future__ import annotations

from copy import copy
from pathlib import Path
import openpyxl

XLSX_PATH = Path(r"C:\Users\allan\Desktop\矿洞怪物数值审计表_20261213.xlsx")


def clone_row_style(ws, src_row: int, dst_row: int, max_col: int):
    ws.row_dimensions[dst_row].height = ws.row_dimensions[src_row].height
    for c in range(1, max_col + 1):
        sc = ws.cell(src_row, c)
        dc = ws.cell(dst_row, c)
        if sc.has_style:
            dc.font = copy(sc.font)
            dc.fill = copy(sc.fill)
            dc.border = copy(sc.border)
            dc.alignment = copy(sc.alignment)
            dc.number_format = sc.number_format


def fix_merges_after_insert(ws, insert_row: int):
    """Unmerge & re-merge any merged cells at or below insert_row cleanly."""
    shifted = []
    for rng in list(ws.merged_cells.ranges):
        if rng.min_row >= insert_row:
            shifted.append((rng.min_row + 1, rng.min_col, rng.max_row + 1, rng.max_col))
            ws.unmerge_cells(str(rng))
    for r1, c1, r2, c2 in shifted:
        ws.merge_cells(start_row=r1, start_column=c1, end_row=r2, end_column=c2)


def sync_sheet_08(wb):
    ws = wb["08 树篱迷宫怪物全量总表"]
    existing_row = None
    for r in range(5, ws.max_row + 1):
        if ws.cell(r, 3).value == "ALanternHuskMonster":
            existing_row = r
            break

    if existing_row is None:
        # Insert cleanly at row 7 (between Lv4 感染者 @ r6 and Lv7 感染犬 @ r7!)
        ins = 7
        fix_merges_after_insert(ws, ins)
        ws.insert_rows(ins, amount=1)
        clone_row_style(ws, 6, ins, 31)
        row_lh = ins
    else:
        row_lh = existing_row

    # Write ALanternHuskMonster row (exact C++ V6 Normal Lv5 defaults!)
    r = row_lh
    vals = {
        1: 3,
        2: "提灯畸偶",
        3: "ALanternHuskMonster",
        4: "中距魔导/双武近战",
        5: 5,
        6: "Normal",
        7: 280,
        8: 0,
        9: 28,
        10: 36,
        11: 16,
        12: f"=I{r}/(I{r}+60)",
        13: f"=J{r}/(J{r}+60)",
        14: f"=ROUND(G{r}/(1-L{r}),0)",
        15: f"=ROUND(G{r}/(1-M{r}),0)",
        16: f"=ROUND((G{r}+H{r})/(1-L{r}),0)",
        17: 20,
        18: 25,
        19: "135 / 340",
        20: "1900 / 3600",
        21: 240,
        22: f'=IF(F{r}="Boss",20,IF(F{r}="Lord",4,IF(F{r}="Elite",2,1)))',
        23: f"=IF(U{r}<=0,0,MAX(1,INT(U{r}*V{r}/5)))",
        24: "Caster",
        25: 0,
        26: "已注册(JSON)",
        27: "树篱迷宫原创魔导构装体（复用巫婆黑化长袍+哥特铁笼断手7晶簇头模+缝合苍绿前臂黑铁腕箍）；①左手碳钢战斧大范围重劈(25物伤/285cm/±72°/3.4sCD)；②右手焦黑修剪钩横向劈砍(18物伤/245cm/±58°/2.2sCD)；③头部发射冷蓝能量球(22魔伤/300-1500cm/命中5s减速-40%/5.2sCD)；驼背张臂待机+8条60fps动作+IMonsterAIContract",
        28: "【树篱迷宫·主力魔导构装体】回廊/岔口主力中近距巡逻守卫（Normal Lv5，补齐 Lv4→Lv7 断档与普通级远程压制位；已接入 F6 开发生成面板与 PreloadRegistry）",
        29: "✅ [2026-12-14全新实装] 模型V2.2(94骨/3LOD/PA_LanternHusk 16体含放大灯笼爆头盒)+Colab 8状态60fps实模验收+ALanternHuskMonster/ALanternHuskArcaneOrb零报错编译接入；数值对齐V6 Normal(HP280/物伤18-25/魔伤22+5s减速)",
        30: f"=INT(W{r}/2)",
        31: "构造、类人",
    }
    for col, val in vals.items():
        ws.cell(r, col).value = val

    # Re-number rows 5..13 and fix per-row formula row numbers on shifted rows 8..13!
    last_data_row = 13
    for idx, rr in enumerate(range(5, last_data_row + 1), start=1):
        ws.cell(rr, 1).value = idx
        ws.cell(rr, 12).value = f"=I{rr}/(I{rr}+60)"
        ws.cell(rr, 13).value = f"=J{rr}/(J{rr}+60)"
        ws.cell(rr, 14).value = f"=ROUND(G{rr}/(1-L{rr}),0)"
        ws.cell(rr, 15).value = f"=ROUND(G{rr}/(1-M{rr}),0)"
        ws.cell(rr, 16).value = f"=ROUND((G{rr}+H{rr})/(1-L{rr}),0)"
        ws.cell(rr, 22).value = f'=IF(F{rr}="Boss",20,IF(F{rr}="Lord",4,IF(F{rr}="Elite",2,1)))'
        ws.cell(rr, 23).value = f"=IF(U{rr}<=0,0,MAX(1,INT(U{rr}*V{rr}/5)))"
        ws.cell(rr, 30).value = f"=INT(W{rr}/2)"

    # Update Summary Row (row 14!)
    sr = 14
    summary_formulas = {
        2: f'=COUNTA(B5:B{last_data_row})&" 个单位"',
        5: f"=AVERAGE(E5:E{last_data_row})",
        6: f'=COUNTIF(F5:F{last_data_row},"Normal")&"N/"&COUNTIF(F5:F{last_data_row},"Elite")&"E/"&COUNTIF(F5:F{last_data_row},"Lord")&"L"',
        7: f"=AVERAGE(G5:G{last_data_row})",
        8: f"=MAX(H5:H{last_data_row})",
        9: f"=AVERAGE(I5:I{last_data_row})",
        10: f"=AVERAGE(J5:J{last_data_row})",
        11: f"=AVERAGE(K5:K{last_data_row})",
        12: f"=AVERAGE(L5:L{last_data_row})",
        13: f"=AVERAGE(M5:M{last_data_row})",
        14: f"=MAX(N5:N{last_data_row})",
        15: f"=MAX(O5:O{last_data_row})",
        16: f"=MAX(P5:P{last_data_row})",
        17: f"=MAX(Q5:Q{last_data_row})",
        18: f"=MAX(R5:R{last_data_row})",
        21: f"=AVERAGE(U5:U{last_data_row})",
        23: f"=MAX(W5:W{last_data_row})",
        26: f'=COUNTIF(Z5:Z{last_data_row},"*缺失*")&" 个缺失"',
        27: "注：N/O/P/Q/R/W/AD 为全表最大值（物理EHP最高=大手9,100；魔法EHP最高=手脑8,540；实得经验最高=大手/手脑608 EXP / 304 灵魂；当前 4N/2E/3L 共 9 怪，Lv5 提灯畸偶已实装补齐中距魔导构造物空位）",
        30: f"=MAX(AD5:AD{last_data_row})",
        31: f'=COUNTA(AE5:AE{last_data_row})&" 有词条"',
    }
    for col, val in summary_formulas.items():
        ws.cell(sr, col).value = val

    # Update header subtitle & lore notes (rows 2, 17, 18)
    ws.cell(2, 1).value = (
        "★2026-12-14 V12 树篱迷宫异位面 9 怪全量基线（对照实时 C++ / MonsterCoreStats / MonsterTraits / monster-toughness.json）："
        "【世界观设定】树篱迷宫位于独立魔法位面（异于村庄所处丘陵位面），由邪恶巫师构筑用于测试类人、肢体与诡异造物；"
        "已全新实装 Lv5 普通级原创构装体「提灯畸偶 ALanternHuskMonster」（4 Normal + 2 Elite + 3 Lord）。"
    )
    ws.cell(17, 1).value = (
        "【造物生态谱系（当前 9 怪）】① 类人/魔导构装体：感染者(Lv4 N·失控肉盾)、提灯畸偶(Lv5 N·双武+头灯减速蓝球构装)、突变体-3(Lv9 E·狂暴掠食)、巫婆(Lv8 L·巡场施法)；"
        "② 肢体/器官畸变构造：小手(Lv1 N·群攻断肢)、大手(Lv12 L·重装巨肢)、手脑(Lv12 L·百手首级巨构)；③ 炼金异兽/蛊虫：感染犬(Lv7 N·疫病猎犬)、毒蛆(Lv6 E·毒囊幼虫)。"
    )
    ws.cell(18, 1).value = (
        "【视觉与玩法闭环】全池统一采用「病态苔藓灰绿肉质 + 暗红创口/粗黑缝合 + 腐朽黑褐长袍/锻铁/冷青魔晶」设计语言呼应 9.6m 深绿树篱与哥特灰石。"
        "新增 Lv5 提灯畸偶（左手碳钢战斧大范围劈砍 + 右手铁枝修剪钩横向斩 + 头部冷蓝能量球 5s 减速）已补齐 Normal 档 Lv4→Lv7 断档与普通级中距法系压制位。"
    )


def sync_sheet_07(wb):
    ws = wb["07 全游戏怪物同档属性总览"]
    existing_row = None
    for r in range(5, ws.max_row + 1):
        if ws.cell(r, 3).value == "ALanternHuskMonster":
            existing_row = r
            break

    if existing_row is None:
        # Insert right after 鼓囊 M-09 (Normal Lv5 @ row 11) -> row 12!
        ins = 12
        ws.insert_rows(ins, amount=1)
        clone_row_style(ws, 11, ins, 22)
        row_lh = ins
    else:
        row_lh = existing_row

    r = row_lh
    vals = {
        1: 8,
        2: "提灯畸偶",
        3: "ALanternHuskMonster",
        4: "树篱迷宫",
        5: "Normal",
        6: 5,
        7: 280,
        8: 280,
        9: 0,
        10: 28,
        11: 28,
        12: 36,
        13: f"=ROUND((H{r}+I{r})*(1+K{r}/60),0)",
        14: f"=ROUND((H{r}+I{r})*(1+L{r}/60),0)",
        15: 22,
        16: 240,
        17: 240,
        18: f'=IF(Q{r}<=0,0,MAX(1,INT(Q{r}*IF(E{r}="Boss",20,IF(E{r}="Lord",4,IF(E{r}="Elite",2,1)))/5)))',
        19: f"=INT(R{r}/2)",
        20: 0,
        21: "★2026-12-14树篱迷宫全新Lv5 Normal构装体：左斧重劈25物伤/右钩横斩18物伤/头灯蓝球22魔伤+5s减速-40%，严守Normal 14-26档",
        22: "构造、类人",
    }
    for col, val in vals.items():
        ws.cell(r, col).value = val

    # Renumber and refresh row-based formulas for all data rows in Sheet 07 (rows 5..max_row)
    count = 0
    for rr in range(5, ws.max_row + 1):
        if ws.cell(rr, 2).value:
            count += 1
            ws.cell(rr, 1).value = count
            ws.cell(rr, 13).value = f"=ROUND((H{rr}+I{rr})*(1+K{rr}/60),0)"
            ws.cell(rr, 14).value = f"=ROUND((H{rr}+I{rr})*(1+L{rr}/60),0)"
            ws.cell(rr, 18).value = f'=IF(Q{rr}<=0,0,MAX(1,INT(Q{rr}*IF(E{rr}="Boss",20,IF(E{rr}="Lord",4,IF(E{rr}="Elite",2,1)))/5)))'
            ws.cell(rr, 19).value = f"=INT(R{rr}/2)"

    ws.cell(1, 1).value = f"07 全游戏 {count} 个怪物同档次属性拉齐前后总览（树篱迷宫 9 怪含提灯畸偶 / 矿洞 / 废弃设施 / 野外全覆盖；2026-12-14 更新）"
    return count


def main():
    wb = openpyxl.load_workbook(str(XLSX_PATH))
    sync_sheet_08(wb)
    total_07 = sync_sheet_07(wb)
    wb.save(str(XLSX_PATH))
    print(f"STEP10_EXCEL_SYNC=PASS (sheet08=9 HedgeMaze monsters, sheet07={total_07} total -> {XLSX_PATH})")


if __name__ == "__main__":
    main()
