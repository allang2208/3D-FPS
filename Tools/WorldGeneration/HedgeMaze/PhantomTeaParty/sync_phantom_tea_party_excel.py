"""Sync HedgeMaze Exclusive Crimson Event #19 「午夜无人茶会 (phantomTeaParty)」
into C:\\Users\\allan\\Desktop\\矿洞随机事件_判定与奖励模型_20261211.xlsx (sheet: 08 树篱迷宫),
with mandatory pre-edit backup to F:\\FPSGAMEData\\ArtProduction\\HedgeMaze\\20261226-PhantomTeaParty-V5\\ExcelBackups\\.
"""
import copy
import datetime
import os
import shutil
import openpyxl

EXCEL_PATH = r"C:\Users\allan\Desktop\矿洞随机事件_判定与奖励模型_20261211.xlsx"
BACKUP_DIR = r"F:\FPSGAMEData\ArtProduction\HedgeMaze\20261226-PhantomTeaParty-V5\ExcelBackups"
SHEET_NAME = "08 树篱迷宫"


def copy_style(src, dst):
    if src.has_style:
        dst.font = copy.copy(src.font)
        dst.fill = copy.copy(src.fill)
        dst.border = copy.copy(src.border)
        dst.alignment = copy.copy(src.alignment)
        dst.number_format = src.number_format


def main():
    os.makedirs(BACKUP_DIR, exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = os.path.join(BACKUP_DIR, f"矿洞随机事件_判定与奖励模型_20261211_before_ptp_{ts}.xlsx")
    shutil.copy2(EXCEL_PATH, backup_path)
    print(f"Backed up Excel to: {backup_path}")

    wb = openpyxl.load_workbook(EXCEL_PATH)
    ws = wb[SHEET_NAME]

    # Check if phantomTeaParty already exists (idempotent update)
    existing_start = None
    existing_end = None
    for r in range(5, ws.max_row + 1):
        if ws.cell(r, 2).value == "phantomTeaParty":
            existing_start = r
            break
    if existing_start is not None:
        # Find its merged span or consecutive blank col-2 rows until next event / note
        existing_end = existing_start
        for m in list(ws.merged_cells.ranges):
            if m.min_col == 2 and m.min_row == existing_start:
                existing_end = max(existing_end, m.max_row)
                break
        # Unmerge existing phantomTeaParty ranges & delete rows cleanly
        for m in list(ws.merged_cells.ranges):
            if m.min_row >= existing_start and m.max_row <= existing_end:
                ws.unmerge_cells(str(m))
        ws.delete_rows(existing_start, existing_end - existing_start + 1)

    # Find footer note row (starts with "注：")
    note_row = None
    for r in range(ws.max_row, 4, -1):
        val = ws.cell(r, 1).value
        if isinstance(val, str) and val.startswith("注："):
            note_row = r
            break
    if note_row is None:
        note_row = ws.max_row + 1

    # Save footer note text & style, then unmerge footer note row
    note_text = ws.cell(note_row, 1).value or ""
    if "TeleportPhantomTeaParty" not in note_text:
        note_text = note_text.replace(
            "TeleportCursedBridge",
            "TeleportCursedBridge / TeleportPhantomTeaParty",
        )
    for m in list(ws.merged_cells.ranges):
        if m.min_row == note_row:
            ws.unmerge_cells(str(m))

    # Determine insert start row (immediately after last event row, leaving 1 blank row before note)
    insert_row = note_row
    if insert_row > 5 and all(ws.cell(insert_row - 1, c).value is None for c in range(1, 18)):
        insert_row = insert_row - 1

    summary_desc = (
        "【树篱迷宫专属红光事件 #19 · 午夜无人茶会（三轮递增博弈 · 首次入座禁离 · 全红色高危事件未完成前统一封锁出口铁闸）】\n"
        "• 场景与材质（V4.3 定版）：锻铁蔷薇圆亭 + 蕾丝桌布红丝绒桌旗石桌与四椅（正东空席拉开）+ 3 尊独立可转头 Meshy 瓷偶"
        "（面纱女主人/蕾丝淑女/燕尾男爵，随巡次 0°→45°侧目→死盯→欠身/翻桌隐没）+ 零拉伸雕花茶具与 ClearwaterV2Rain 琥珀红茶水体"
        " + 哑光古锡三层点心架 + 2K 高度图法式茶点 + 黄铜摇铃与停在 00:00 的古金怀表 + 6 支悬空蜂蜡烛。\n"
        "• 核心红光锁门与禁离规则：进入庭院前出口铁闸已由 CrimsonEventLock 暗红封锁（入口/跨路保持开放防软锁）；"
        "首次入座（Stage 0）严禁自由 ESC / 顶栏关闭退出（PreventsFreeEscape），须先完成第一巡选择后方可摇铃安全离席或按 ESC 暂退；"
        "首次入座强行推椅离席，以及全事件所有选项判定失败触发战斗，均熄烛翻桌并直接迎战「千唇聆渊者（ASteleCantorLord ×1）」且全门封锁至击杀解锁。\n"
        "• 开场对话（Stage 0 正式稿，165字）：暗红微光透过缠满枯藤与苍白夜蔷薇的锻铁圆亭洒下，六支悬空蜂蜡烛在石桌上方静静摇曳。"
        "三层哑光古锡点心架与雕花银壶环绕着绯红茶盏，北、西、南三席端坐着面戴裂纹白瓷面具的庄园人偶，正东那把高背铁椅已被悄然拉开，面前搁着黄铜摇铃与停在十二点整的古金怀表。\n"
        "暗红高危结界已封锁前方出口，席间诡谲的礼数不容未动一箸便抽身离去——你打算如何开启这场午夜茶会？"
    )

    rows_data = [
        # (opt, check, base, lv20, tier, new_lv20, delta, hint, succ_dlg, succ, fail_dlg, fail)
        (
            "【首巡】品一口午夜红茶", "体质", -7, 60.0, "T5", 60.0, 0,
            "饮下半盏绯红热茶，成可回复气血魔力并进次巡（首巡禁自由离席）",
            "端起骨瓷杯轻啜半盏，温热茶汤化作精纯灵流；三尊瓷偶齐齐侧首 45°，黄铜摇铃亮起。\n【结算条】判定成功 · 回血 25% · 回蓝 40% · 灵魂 ×300 · 已可摇铃离席或进入次巡",
            "回血 25% 最大生命 + 回蓝 40% 最大魔力 + 灵魂 ×300；进入次巡（解锁摇铃离席）",
            "红茶烈性灼痛脏腑并引发微醺眩晕；三尊瓷偶齐齐侧首 45°，首巡礼数算作完成。\n【结算条】判定失败 · 受到 12% 最大生命真实伤害 · 醉酒 +15 层 · 已可摇铃离席",
            "12% 最大生命真伤 + 醉酒 +15 层；进入次巡（解锁摇铃离席）",
        ),
        (
            "【首巡】细查停滞的怀表", "智力", -7, 60.0, "T5", 60.0, 0,
            "借烛光审视零点表盘，成获魂光与下次判定洞察",
            "识破怀表内侧暗刻的庄园节拍，明晰直觉沉淀心底；三尊瓷偶齐齐侧首 45°。\n【结算条】判定成功 · 灵魂 ×350 · 午夜洞察（下次判定+10%）· 已可摇铃离席或进入次巡",
            "灵魂 ×350 + 午夜洞察（后续 1 次事件判定 +10%）；进入次巡（解锁摇铃离席）",
            "指针仿佛在烛影里逆跳，齿轮低鸣直钻耳膜；三尊瓷偶齐齐侧首 45°。\n【结算条】判定失败 · 心神受扰 · SAN -18 · 已可摇铃离席或进入次巡",
            "SAN -18；进入次巡（解锁摇铃离席）",
        ),
        (
            "【首巡】顺走银器与糕点", "敏捷", -15, 52.0, "T6", 52.0, 0,
            "趁宾客垂首窃宝离席，失手将召来千唇聆渊者",
            "极轻极快扫走银器晶石与补给后无声退席，宾客未起疑，出口封锁解开。\n【结算条】判定成功 · 顺手牵羊 · 获得强化石 ×2、灵魂 ×500、中级生命药水 ×1",
            "强化石 ×2 + 灵魂 ×500 + 中级生命药水 ×1；结束茶会并解锁出口",
            "银碟脆响惊怒三尊人偶！六烛齐灭、茶席翻覆消失，四门铁闸落锁。\n【结算条】判定失败 · 惊怒主客 · 遭遇强敌：千唇聆渊者 ×1（封锁全门）",
            "熄烛翻桌（Stage 3）+ 封锁全门遭遇「千唇聆渊者 ×1」（击杀解锁全门）",
        ),
        (
            "【首巡】强行推椅离席", "无检定", "—", "—", "—", "—", "—",
            "未毕首巡便翻脸退席，直接惊动千唇聆渊者封门（首巡唯一强离通道）",
            "—",
            "无（直接进入战斗）",
            "未动一箸便推椅离席撕裂圆亭死寂！六烛熄灭、三偶隐没、四门落锁。\n【结算条】强行离席 · 触怒茶会 · 遭遇强敌：千唇聆渊者 ×1（封锁全门）",
            "直接触发熄烛翻桌（Stage 3）+ 封锁全门强制战斗「千唇聆渊者 ×1」（击杀解锁全门）",
        ),
        (
            "【次巡】共食绯红莓果挞", "精神", -15, 52.0, "T6", 52.0, 0,
            "取点心共进次巡，成得随机特殊改造图纸并赴终巡",
            "以澄明心神压下甜腻暗香，三偶转正死盯席位，盘底露出折好的改造图纸。\n【结算条】判定成功 · 获得随机特殊改造设计图 ×1 · 回血/回SAN 25% · 进入终局第三巡",
            "随机特殊改造件设计图 ×1（全解锁保底灵魂 ×800）+ 回血 25% + 回 SAN 25%；进入终巡",
            "莓果挞化作腥甜暗雾直灌识海，三尊瓷偶趁眩晕彻底锁死咽喉。\n【结算条】判定失败 · SAN -28 · 醉酒 +20 层 · 三偶死盯，进入终局第三巡",
            "SAN -28 + 醉酒 +20 层；进入终巡（三偶死盯）",
        ),
        (
            "【次巡】向面纱女主人举杯", "幸运", -15, 52.0, "T6", 52.0, 0,
            "以庄园古礼敬茶，成获赐福与强化石并赴终巡",
            "以古庄园礼节执杯致意，黑纱后传来满意轻叹，礼赞微光与晶石落于手边。\n【结算条】判定成功 · 灵魂 ×650、强化石 ×2 · 夜宴礼赞（物/魔攻+15%，10 分钟）· 进入终巡",
            "灵魂 ×650 + 强化石 ×2 + Buff「夜宴礼赞」（物/魔攻 +15%，10 分钟）；进入终巡",
            "举杯弧度生硬，杯沿迸出刺骨冷刺直贯胸口；三偶六目彻底锁死你。\n【结算条】判定失败 · 冷刺反噬 · 受到 18% 最大生命真实伤害 · 进入终局第三巡",
            "18% 最大生命真伤；进入终巡（三偶死盯）",
        ),
        (
            "【次巡】摇响铜铃依礼告辞", "无检定", "—", "—", "—", "—", "—",
            "首巡礼毕可体面退席，保住所得并解除出口封锁",
            "轻叩黄铜召仆铃，三尊白瓷人偶缓缓颔首致意，从容携战利品离席解封。\n【结算条】依礼散席 · 保留已得战利品 · 出口高危封锁已解除",
            "安全散席（Stage 4），保留首巡全部所得并解除出口红光封锁",
            "—",
            "无",
        ),
        (
            "【终巡】拨动零点怀表指针", "智力", -22, 45.0, "T7", 45.0, 0,
            "打破僵局搏传说图纸与赐福，败则直面千唇聆渊者",
            "拨动表冠令零点指针清脆越过午夜，三偶齐齐行礼，表盖夹层浮现传说图纸与贵客赐福。\n【结算条】判定成功 · 获得传说改造设计图 ×1、强化石 ×3 · 午夜贵客（物/魔攻+20%、体/魔恢复+25%）",
            "随机传说改造件设计图 ×1（全解锁保底灵魂 ×1500）+ 强化石 ×3 + Buff「午夜贵客」（物/魔攻 +20%、体/魔恢复 +25%，10 分钟）；散席解封",
            "表针崩断！六烛熄灭、茶席与三偶隐没，四门落锁迎战强敌。\n【结算条】判定失败 · 熄烛翻桌 · 遭遇强敌：千唇聆渊者 ×1（封锁全门）",
            "熄烛翻桌（Stage 3）+ 封锁全门遭遇「千唇聆渊者 ×1」（击杀解锁全门）",
        ),
        (
            "【终巡】饮尽杯底残茶", "精神", -22, 45.0, "T7", 45.0, 0,
            "承接注视搏满额恢复与重赏，败则直面千唇聆渊者",
            "在六目死盯下仰首饮尽残茶，以坚定意志驯服深渊灵韵，周身焕然一新。\n【结算条】判定成功 · 满额回血/回蓝/回SAN · 强化石 ×4、灵魂 ×1200 · 午夜洞察（2次+10%）",
            "满额回血/回蓝/回 SAN + 强化石 ×4 + 灵魂 ×1200 + 午夜洞察（后续 2 次事件判定 +10%）；散席解封",
            "未能抗住深渊重压！六烛熄灭、三偶消失，四门铁闸轰然落锁。\n【结算条】判定失败 · 熄烛翻桌 · 遭遇强敌：千唇聆渊者 ×1（封锁全门）",
            "熄烛翻桌（Stage 3）+ 封锁全门遭遇「千唇聆渊者 ×1」（击杀解锁全门）",
        ),
        (
            "【终巡】趁钟未鸣摇铃退席", "无检定", "—", "—", "—", "—", "—",
            "见好就收依礼告别，保留前两巡全部战利品并解封",
            "在指针颤抖欲落前轻敲铜铃，三尊人偶循古礼低首目送，全身而退并解除出口封锁。\n【结算条】见好就收 · 保留全部战利品 · 出口高危封锁已解除",
            "安全散席（Stage 4），保留前两巡全部所得并解除出口红光封锁",
            "—",
            "无",
        ),
    ]

    # Copy template styles from Event #18 (row 75/76/77)
    tpl_main_row = 75
    tpl_sub_row = 76
    tpl_leave_row = 77

    # Make room for len(rows_data) rows (reusing existing blank separator + shifted footer note row cleanly)
    had_blank_sep = (insert_row < note_row)
    need_rows = len(rows_data) if had_blank_sep else (len(rows_data) + 1)
    ws.insert_rows(insert_row, need_rows)
    new_note_row = insert_row + len(rows_data) + 1

    start_r = insert_row
    end_r = start_r + len(rows_data) - 1

    for idx, rdata in enumerate(rows_data):
        r = start_r + idx
        tpl_r = tpl_main_row if idx == 0 else (tpl_leave_row if rdata[1] == "无检定" else tpl_sub_row)
        for c in range(1, 18):
            copy_style(ws.cell(tpl_r, c), ws.cell(r, c))

        if idx == 0:
            ws.cell(r, 1, 19)
            ws.cell(r, 2, "phantomTeaParty")
            ws.cell(r, 3, "午夜无人茶会")
            ws.cell(r, 4, "红")
            ws.cell(r, 5, summary_desc)
        for c_off, val in enumerate(rdata):
            ws.cell(r, 6 + c_off, val)
        ws.row_dimensions[r].height = 46 if idx > 0 else 58

    # Merge columns A..E across all 10 option rows of Event #19
    for col_letter in ("A", "B", "C", "D", "E"):
        ws.merge_cells(f"{col_letter}{start_r}:{col_letter}{end_r}")

    # Update row 2 summary note to include #19 + Crimson Exit-Lock rule
    r2_val = ws.cell(2, 2).value or ""
    if isinstance(r2_val, str) and "全部 18 个专属事件" in r2_val:
        r2_val = r2_val.replace(
            "全部 18 个专属事件",
            "全部 19 个专属事件",
        ).replace(
            "并升档至 T6/T6〕）",
            "并升档至 T6/T6〕、#19 午夜无人茶会〔红光三轮递增博弈、首次入座禁离、强离及全战斗路径刷出千唇聆渊者〕）；全 10 个树篱迷宫过渡房红色高危事件均已对齐矿洞规则，在事件未完成前由 CrimsonEventLock 暗红封锁出口铁闸",
        )
        ws.cell(2, 2, r2_val)

    # Restore footer note on new_note_row
    ws.cell(new_note_row, 1, note_text)
    ws.merge_cells(f"A{new_note_row}:Q{new_note_row}")

    wb.save(EXCEL_PATH)
    print(f"Synced phantomTeaParty (#19, rows {start_r}..{end_r}) to {EXCEL_PATH}")


if __name__ == "__main__":
    main()
