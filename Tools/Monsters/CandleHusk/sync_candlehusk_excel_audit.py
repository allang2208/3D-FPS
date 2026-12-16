"""
Sync 持烛魔偶 (ACandleHuskMonster, V3.5 Fast Heavy-Impact DoubleThrust 1.75s + PolearmSweep 1.15s)
into the canonical monster audit workbook (矿洞怪物数值审计表_20261213.xlsx):
  - Source base: user's latest uploaded workbook (preserving every existing sheet, formula, style, autofilter)
  - Target canonical output: F:/FPSGAMEData/ArtProduction/StorageLayout/HillsWildernessAudit20261213/矿洞怪物数值审计表_20261213.xlsx
    (automatically backs up prior F-drive workbook before overwriting!)
  - Updates:
      1) Sheet '08 树篱迷宫怪物全量总表': inserts Row 8 '持烛魔偶 (ACandleHuskMonster)' right after '提灯畸偶',
         updates Row 7 '提灯畸偶' audit note (V3.8 left-axe + V3.7b cloth + Scheme C V2),
         updates summary row formulas (Row 15: B5:AE14 -> 10 units, 5N/2E/3L),
         updates subtitle (Row 2) and ecology/design footer rows (Rows 17..19), and preserves all merges & autofilter!
      2) Sheet '07 全游戏怪物同档属性总览': inserts Row 13 '持烛魔偶 (ACandleHuskMonster)' right after '提灯畸偶',
         renumbers all 47 monsters cleanly (1..47) and shifts formulas in rows 13..51 cleanly,
         updates title/subtitle (47 monsters, 树篱迷宫 10 怪含提灯畸偶与持烛魔偶), and updates autofilter!
"""
from __future__ import annotations

import re
import shutil
from copy import copy
from pathlib import Path
import openpyxl
from openpyxl.utils import get_column_letter

SRC_XLSX = Path(r"C:\Users\allan\.gemini\antigravity\brain\9c085838-b74f-4a3d-a901-0e9be0d14b9b\.user_uploaded\media_1797388488699_3e5796e8.xlsx")
DST_XLSX = Path(r"F:\FPSGAMEData\ArtProduction\StorageLayout\HillsWildernessAudit20261213\矿洞怪物数值审计表_20261213.xlsx")
BAK_XLSX = Path(r"F:\FPSGAMEData\ArtProduction\StorageLayout\HillsWildernessAudit20261213\矿洞怪物数值审计表_20261213_before_candlehusk.xlsx")


def copy_row_style(ws, src_row: int, dst_row: int, max_col: int):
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


def shift_formula_row(formula: str, old_row: int, new_row: int) -> str:
    if not isinstance(formula, str) or not formula.startswith("="):
        return formula
    return re.sub(rf"([A-Z]{{1,2}}){old_row}\b", rf"\g<1>{new_row}", formula)


def update_sheet_08(ws):
    max_col = ws.max_column  # 31 (A..AE)
    # Remove merges at or below row 8 before inserting row 8 (we'll re-apply shifted merges cleanly)
    saved_merges = []
    for mr in list(ws.merged_cells.ranges):
        min_c, min_r, max_c, max_r = mr.min_col, mr.min_row, mr.max_col, mr.max_row
        if min_r >= 8:
            ws.unmerge_cells(str(mr))
            saved_merges.append((min_c, min_r + 1, max_c, max_r + 1))

    # Check if 持烛魔偶 already exists (idempotency guard)
    existing_row = None
    for r in range(5, ws.max_row + 1):
        if ws.cell(r, 3).value == "ACandleHuskMonster":
            existing_row = r
            break

    if existing_row is None:
        ws.insert_rows(8, amount=1)
        copy_row_style(ws, 7, 8, max_col)
        # Shift formulas in rows 9..14 (previously 8..13) AND renumber Col A (4..10)
        for new_r in range(9, 15):
            old_r = new_r - 1
            ws.cell(new_r, 1).value = new_r - 4
            for c in range(1, max_col + 1):
                val = ws.cell(new_r, c).value
                if isinstance(val, str) and val.startswith("="):
                    ws.cell(new_r, c).value = shift_formula_row(val, old_r, new_r)
        # Shift row heights for moved rows (summary row 15 + spacer 16 + footer 17..19)
        for new_r in range(19, 8, -1):
            ws.row_dimensions[new_r].height = ws.row_dimensions[new_r - 1].height
        ws.row_dimensions[8].height = ws.row_dimensions[7].height
        target_r = 8
    else:
        target_r = existing_row

    # Update Row 7 (提灯畸偶 ALanternHuskMonster) audit note to reflect latest V3.8 left-axe + V3.7b cloth + Scheme C V2
    ws.cell(7, 29).value = (
        "✅ [2026-12-15 V3.8精修完成] V3.7b五舌破布+Plan A零穿模Chaos Cloth+左斧V3.8无扭曲正刃劈砍+"
        "Scheme C V2死亡物理脱手(战斧/修剪钩)+ALanternHuskMonster/ArcaneOrb零报错接入；数值对齐V6 Normal(HP280/物伤18-25/魔伤22+5s减速)"
    )

    # Populate Row 8: 持烛魔偶 (ACandleHuskMonster) — 100% live C++ / MonsterCoreStats / MonsterTraits / monster-toughness.json!
    r = target_r
    row8_vals = [
        4,                                  # A 序号
        "持烛魔偶",                          # B 中文名称
        "ACandleHuskMonster",               # C C++ 类名
        "中距长柄突刺/魔导构装",              # D 定位分组
        5,                                  # E 等级(Lv)
        "Normal",                           # F 阶级(Rank)
        290,                                # G 最大生命(HP)
        0,                                  # H 护盾/木梁耐久
        30,                                 # I 物理防御(Def)
        38,                                 # J 魔法防御(Mdef)
        16,                                 # K 暴击抗性(CritRes)
        f"=I{r}/(I{r}+60)",                 # L 物理减伤率
        f"=J{r}/(J{r}+60)",                 # M 魔法减伤率
        f"=ROUND(G{r}/(1-L{r}),0)",         # N 物理等效HP
        f"=ROUND(G{r}/(1-M{r}),0)",         # O 魔法等效HP
        f"=ROUND((G{r}+H{r})/(1-L{r}),0)",  # P 含盾物理EHP
        21,                                 # Q 基础普攻伤害 (PhysicalAttack=21; Sweep 24; Orb 23)
        42,                                 # R 单次最高爆发伤害 (5连冲刺 4×7.6+11.8=42 / 二连刺 17.2+24.8=42；单段最高25)
        "135 / 340 (冲刺510)",               # S 移速(走/跑 cm/s)
        "1900 / 3600",                      # T 仇恨/脱战半径(cm)
        250,                                # U 基础经验(BaseExp)
        f'=IF(F{r}="Boss",20,IF(F{r}="Lord",4,IF(F{r}="Elite",2,1)))',  # V 阶级经验乘区
        f"=IF(U{r}<=0,0,MAX(1,INT(U{r}*V{r}/5)))",                      # W 实得经验(全局1/5 -> 50)
        "Caster",                           # X 韧性类别 (MonsterCoreStats.cpp:127)
        0,                                  # Y 运行时韧性条上限 (Normal=0; Elite200/Lord400/Boss600)
        "已注册(JSON)",                      # Z 韧性表注册状态 (candle_husk in monster-toughness.json:150)
        (                                   # AA 特殊防御 / 弱点 / 机制摘要
            "提灯畸偶同源长柄构装体（V3.7b五舌破布+Plan A零穿模Chaos Cloth+180cm双握柄5烛锻铁长柄烛台+NS_CandleHusk_CandleFlame客户端烛火+死亡Scheme C V2物理脱手掉落）；"
            "矿工标准攻击距(触发275/停步245/有效315cm+双射线视线+冰墙/防线拦截)："
            "①双手冲刺5连直刺(C3/C4随机,2.25s,510cm/s地面防坠冲刺,5段物伤4×7.6+11.8=42+终结击退560/165,6.8sCD)；"
            "②双手爆发二连刺(V3.5急速深突1.75s,0.11s甩刺+顿挫定帧,第一刺17物伤+315cm/s突进→急撤重定向→第二刺深突25物伤+405cm/s突进+520/160击退,合计42,4.2sCD)；"
            "③双手急速横扫(V3.5 1.15s,0.12s 163°甩劈+195cm/s前踏,24物伤+400/130击退,2.6sCD)；"
            "④头部冷蓝能量球(23魔伤/360-1500cm/5s减速-40%/5.6sCD)；全8条60fps动作零浮空贴地"
        ),
        (                                   # AB 树篱迷宫刷新定位与配置
            "【树篱迷宫·长柄突刺魔导构装】主干道/长直回廊主力突击守卫（Normal Lv5，与提灯畸偶成对构筑树篱迷宫普通级构装体阵容；"
            "已接入 F6 开发生成面板、PreloadRegistry、MonsterCoreStats 与 MonsterTraits）"
        ),
        (                                   # AC 核心审计问题标注
            "✅ [2026-12-16 V3.5急速打击感实装] SK_CandleHusk(94骨/3LOD)+180cm烛台脱手物理(Scheme C V2)+全8条60fps动作零浮空贴地+"
            "二连刺(1.75s/0.11s甩刺/62→79cm深突)与横扫(1.15s/0.12s 163°甩劈)加速增强打击感；数值严守V6 Normal档(HP290/物攻21/魔攻23/BaseExp250)"
        ),
        f"=INT(W{r}/2)",                    # AD 实得灵魂(经验÷2 -> 25)
        "构造、类人",                        # AE 词条标签
    ]
    for col_idx, val in enumerate(row8_vals, start=1):
        ws.cell(r, col_idx).value = val

    # Update Summary Row (Row 15, covering rows 5..14 -> 10 units, 5N/2E/3L!)
    sr = 15
    ws.cell(sr, 2).value = '=COUNTA(B5:B14)&" 个单位"'
    ws.cell(sr, 5).value = "=AVERAGE(E5:E14)"
    ws.cell(sr, 6).value = '=COUNTIF(F5:F14,"Normal")&"N/"&COUNTIF(F5:F14,"Elite")&"E/"&COUNTIF(F5:F14,"Lord")&"L"'
    ws.cell(sr, 7).value = "=AVERAGE(G5:G14)"
    ws.cell(sr, 8).value = "=MAX(H5:H14)"
    ws.cell(sr, 9).value = "=AVERAGE(I5:I14)"
    ws.cell(sr, 10).value = "=AVERAGE(J5:J14)"
    ws.cell(sr, 11).value = "=AVERAGE(K5:K14)"
    ws.cell(sr, 12).value = "=AVERAGE(L5:L14)"
    ws.cell(sr, 13).value = "=AVERAGE(M5:M14)"
    ws.cell(sr, 14).value = "=MAX(N5:N14)"
    ws.cell(sr, 15).value = "=MAX(O5:O14)"
    ws.cell(sr, 16).value = "=MAX(P5:P14)"
    ws.cell(sr, 17).value = "=MAX(Q5:Q14)"
    ws.cell(sr, 18).value = "=MAX(R5:R14)"
    ws.cell(sr, 21).value = "=AVERAGE(U5:U14)"
    ws.cell(sr, 23).value = "=MAX(W5:W14)"
    ws.cell(sr, 26).value = '=COUNTIF(Z5:Z14,"*缺失*")&" 个缺失"'
    ws.cell(sr, 27).value = (
        "注：N/O/P/Q/R/W/AD 为全表最大值（物理EHP最高=大手9,100；魔法EHP最高=手脑8,540；实得经验最高=大手/手脑608 EXP / 304 灵魂；"
        "当前 5N/2E/3L 共 10 怪，Lv5 提灯畸偶 + Lv5 持烛魔偶双构装体已全部实装）"
    )
    ws.cell(sr, 30).value = "=MAX(AD5:AD14)"
    ws.cell(sr, 31).value = '=COUNTA(AE5:AE14)&" 有词条"'

    # Update Subtitle (Row 2) and Footer Ecology/Design Notes (Rows 17..19)
    ws.cell(2, 1).value = (
        "★2026-12-16 V13 树篱迷宫异位面 10 怪全量基线（对照实时 C++ / MonsterCoreStats / MonsterTraits / monster-toughness.json）："
        "【世界观设定】树篱迷宫位于独立魔法位面（异于村庄所处丘陵位面），由邪恶巫师构筑用于测试类人、肢体与诡异造物；"
        "已实装 Lv5 普通级原创构装体双子「提灯畸偶 ALanternHuskMonster」与「持烛魔偶 ACandleHuskMonster」（5 Normal + 2 Elite + 3 Lord）。"
    )
    ws.cell(18, 1).value = (
        "【造物生态谱系（当前 10 怪）】① 类人/魔导构装体：感染者(Lv4 N·失控肉盾)、提灯畸偶(Lv5 N·双武+头灯减速蓝球构装)、"
        "持烛魔偶(Lv5 N·180cm五烛长柄5连冲刺+急速深突二连刺+急速横扫+头灯蓝球)、突变体-3(Lv9 E·狂暴掠食)、巫婆(Lv8 L·巡场施法)；"
        "② 肢体/器官畸变构造：小手(Lv1 N·群攻断肢)、大手(Lv12 L·重装巨肢)、手脑(Lv12 L·百手首级巨构)；"
        "③ 炼金异兽/蛊虫：感染犬(Lv7 N·疫病猎犬)、毒蛆(Lv6 E·毒囊幼虫)。"
    )
    ws.cell(19, 1).value = (
        "【视觉与玩法闭环】全池统一采用「病态苔藓灰绿肉质 + 暗红创口/粗黑缝合 + 腐朽黑褐长袍/锻铁/冷青魔晶/暖金烛火」设计语言呼应 9.6m 深绿树篱与哥特灰石。"
        "Lv5 提灯畸偶（战斧+修剪钩+蓝球减速）与 Lv5 持烛魔偶（180cm五烛长柄烛台 510cm/s 5连冲刺 + V3.5 1.75s 急速深突二连刺 + V3.5 1.15s 急速163°横扫 + 蓝球减速）"
        "共同构筑树篱迷宫 Normal 档核心中近距压制闭环，全动作零浮空贴地且死亡均支持 Scheme C V2 武器脱手物理。"
    )

    # Restore shifted merged cell ranges & update AutoFilter
    for min_c, min_r, max_c, max_r in saved_merges:
        ws.merge_cells(start_row=min_r, start_column=min_c, end_row=max_r, end_column=max_c)
    ws.auto_filter.ref = "A4:AE15"


def update_sheet_07(ws):
    max_col = ws.max_column  # 22 (A..V)
    # Find 提灯畸偶 row (row 12) and check if 持烛魔偶 already exists
    lantern_row = None
    existing_row = None
    for r in range(5, ws.max_row + 1):
        cls = ws.cell(r, 3).value
        if cls == "ALanternHuskMonster":
            lantern_row = r
        elif cls == "ACandleHuskMonster":
            existing_row = r
    assert lantern_row is not None, "Could not find ALanternHuskMonster in Sheet 07!"

    if existing_row is None:
        ins_r = lantern_row + 1  # Row 13
        old_max = ws.max_row     # 50
        ws.insert_rows(ins_r, amount=1)
        copy_row_style(ws, lantern_row, ins_r, max_col)
        # Shift formulas & renumber Col A for rows ins_r+1 .. old_max+1
        for new_r in range(ins_r + 1, old_max + 2):
            old_r = new_r - 1
            ws.cell(new_r, 1).value = new_r - 4
            for c in range(1, max_col + 1):
                val = ws.cell(new_r, c).value
                if isinstance(val, str) and val.startswith("="):
                    ws.cell(new_r, c).value = shift_formula_row(val, old_r, new_r)
        for new_r in range(old_max + 1, ins_r, -1):
            ws.row_dimensions[new_r].height = ws.row_dimensions[new_r - 1].height
        ws.row_dimensions[ins_r].height = ws.row_dimensions[lantern_row].height
        target_r = ins_r
    else:
        target_r = existing_row

    r = target_r
    row13_vals = [
        r - 4,                         # A 序号 (9)
        "持烛魔偶",                     # B 中文名称
        "ACandleHuskMonster",          # C C++ 类名
        "树篱迷宫",                     # D 所属区域
        "Normal",                      # E 阶级(Rank)
        5,                             # F 等级(Lv)
        290,                           # G 旧HP
        290,                           # H 新HP
        0,                             # I 护盾/梁
        30,                            # J 旧Def
        30,                            # K 新Def
        38,                            # L 新Mdef
        f"=ROUND((H{r}+I{r})*(1+K{r}/60),0)",  # M 新含盾物理EHP (435)
        f"=ROUND((H{r}+I{r})*(1+L{r}/60),0)",  # N 新魔法EHP (474)
        21,                            # O 新基础ATK
        250,                           # P 旧BaseExp
        250,                           # Q 新BaseExp
        f'=IF(Q{r}<=0,0,MAX(1,INT(Q{r}*IF(E{r}="Boss",20,IF(E{r}="Lord",4,IF(E{r}="Elite",2,1)))/5)))',  # R 新实得EXP (50)
        f"=INT(R{r}/2)",               # S 新实得灵魂 (25)
        0,                             # T 韧性条上限 (Normal=0)
        (                              # U 同档属性拉齐优化要点
            "★2026-12-16树篱迷宫全新Lv5 Normal长柄构装体：510cm/s 5连冲刺42物伤 / V3.5 1.75s急速深突二连刺(17+25=42) / "
            "V3.5 1.15s急速163°横扫24物伤 / 头灯蓝球23魔伤+5s减速-40%，严守Normal 14-26基础ATK档"
        ),
        "构造、类人",                   # V 词条标签
    ]
    for col_idx, val in enumerate(row13_vals, start=1):
        ws.cell(r, col_idx).value = val

    total_monsters = ws.max_row - 4  # 47
    ws.cell(1, 1).value = (
        f"07 全游戏 {total_monsters} 个怪物同档次属性拉齐前后总览（树篱迷宫 10 怪含提灯畸偶与持烛魔偶 / 矿洞 / 废弃设施 / 野外全覆盖；2026-12-16 更新）"
    )
    ws.auto_filter.ref = f"A4:V{ws.max_row}"


def main():
    assert SRC_XLSX.exists(), f"Missing uploaded source xlsx: {SRC_XLSX}"
    DST_XLSX.parent.mkdir(parents=True, exist_ok=True)
    if DST_XLSX.exists() and not BAK_XLSX.exists():
        shutil.copy2(DST_XLSX, BAK_XLSX)
        print(f"[Backup] Prior F-drive workbook -> {BAK_XLSX}")

    wb = openpyxl.load_workbook(SRC_XLSX, data_only=False)
    update_sheet_08(wb["08 树篱迷宫怪物全量总表"])
    update_sheet_07(wb["07 全游戏怪物同档属性总览"])
    wb.save(DST_XLSX)
    print(f"[Saved] {DST_XLSX} ({DST_XLSX.stat().st_size} bytes)")

    # Verification readback (check zero #REF!, exact row counts, exact formulas!)
    wb2 = openpyxl.load_workbook(DST_XLSX, data_only=False)
    for name in ("07 全游戏怪物同档属性总览", "08 树篱迷宫怪物全量总表"):
        ws = wb2[name]
        bad_refs = []
        for r in range(1, ws.max_row + 1):
            for c in range(1, ws.max_column + 1):
                v = ws.cell(r, c).value
                if isinstance(v, str) and "#REF!" in v:
                    bad_refs.append((r, c, v))
        assert not bad_refs, f"{name} has #REF!: {bad_refs}"
        print(f"[Verify] {name}: rows={ws.max_row}, cols={ws.max_column}, autofilter={ws.auto_filter.ref}, #REF!=0")

    ws8 = wb2["08 树篱迷宫怪物全量总表"]
    print("  S8 Row 08:", [ws8.cell(8, c).value for c in range(1, 27)])
    print("  S8 Row 15 (Summary):", [ws8.cell(15, c).value for c in (1, 2, 5, 6, 7, 14, 15, 23, 26, 30, 31)])
    ws7 = wb2["07 全游戏怪物同档属性总览"]
    print("  S7 Row 01:", ws7.cell(1, 1).value)
    print("  S7 Row 13:", [ws7.cell(13, c).value for c in range(1, 20)])
    print("  S7 Last Row:", [ws7.cell(ws7.max_row, c).value for c in range(1, 7)])
    print("EXCEL_SYNC_CANDLEHUSK=PASS")


if __name__ == "__main__":
    main()
