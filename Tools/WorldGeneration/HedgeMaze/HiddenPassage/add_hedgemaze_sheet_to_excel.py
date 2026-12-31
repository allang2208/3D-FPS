"""Adds dedicated '08 树篱迷宫' worksheet to Desktop Excel workbook
(矿洞随机事件_判定与奖励模型_20261211.xlsx) matching the exact 16-column format,
styling, borders, fonts, column widths, and color coding of '02 逐事件映射'.
"""
from __future__ import annotations

import os
import shutil
from datetime import datetime
from pathlib import Path
import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

DESKTOP_XLSX = Path(os.path.expandvars(r"%USERPROFILE%\Desktop\矿洞随机事件_判定与奖励模型_20261211.xlsx"))
BACKUP_DIR   = Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261214-HiddenPassage/ExcelBackups")
SHEET_NAME   = "08 树篱迷宫"


def main():
    if not DESKTOP_XLSX.exists():
        raise FileNotFoundError(f"Missing Desktop Excel workbook: {DESKTOP_XLSX}")

    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    bak_path = BACKUP_DIR / f"矿洞随机事件_判定与奖励模型_20261211_before_hedgemaze_{ts}.xlsx"
    shutil.copy2(DESKTOP_XLSX, bak_path)
    print(f"[EXCEL-BAK] Backed up -> {bak_path}")

    wb = openpyxl.load_workbook(DESKTOP_XLSX)
    ref_ws = wb["02 逐事件映射"]

    if SHEET_NAME in wb.sheetnames:
        del wb[SHEET_NAME]
    ws = wb.create_sheet(title=SHEET_NAME)

    # Copy exact 16 column widths from '02 逐事件映射'
    for col_idx in range(1, 17):
        col_letter = get_column_letter(col_idx)
        w = ref_ws.column_dimensions[col_letter].width
        ws.column_dimensions[col_letter].width = w if w else 16.0

    # Shared styles matching '02 逐事件映射' 1:1
    font_title    = Font(name="宋体", size=14, bold=True, color="FF1F3864")
    font_subtitle = Font(name="宋体", size=9, bold=False, color="FF595959")
    font_header   = Font(name="宋体", size=10, bold=True, color="FFFFFFFF")
    font_body     = Font(name="宋体", size=11, bold=False, color="FF000000")
    font_body_b   = Font(name="宋体", size=11, bold=True, color="FF000000")
    font_delta    = Font(name="宋体", size=11, bold=True, color="FFC00000")
    font_note     = Font(name="宋体", size=9, italic=True, color="FF595959")

    fill_header   = PatternFill(fill_type="solid", fgColor="FF1F3864")
    fill_gold     = PatternFill(fill_type="solid", fgColor="FFFFF2CC")
    fill_red      = PatternFill(fill_type="solid", fgColor="FFFCE4EC")
    fill_t12      = PatternFill(fill_type="solid", fgColor="FFE2EFDA")
    fill_det      = PatternFill(fill_type="solid", fgColor="FFFFF2CC")
    fill_t5       = PatternFill(fill_type="solid", fgColor="FFFCE4EC")

    thin_grey = Side(style="thin", color="FFBFBFBF")
    thin_hdr  = Side(style="thin", color="FF1F3864")
    border_data = Border(left=thin_grey, right=thin_grey, top=thin_grey, bottom=thin_grey)
    border_hdr  = Border(left=thin_hdr, right=thin_hdr, top=thin_hdr, bottom=thin_hdr)

    align_hdr    = Alignment(horizontal="center", vertical="center", wrap_text=True)
    align_left   = Alignment(horizontal="left",   vertical="top",    wrap_text=True)
    align_center = Alignment(horizontal="center", vertical="center", wrap_text=True)

    # Row 1: Title
    ws.merge_cells("A1:P1")
    ws["A1"] = "树篱迷宫随机事件 · 专属事件池与隐藏通道全链路映射（T1~T10 判定标准）"
    ws["A1"].font = font_title
    ws["A1"].alignment = Alignment(horizontal="left", vertical="center")
    ws.row_dimensions[1].height = 24.0

    # Row 2: Subtitle
    ws.merge_cells("A2:P2")
    ws["A2"] = (
        "格式对齐「02 逐事件映射」16 列标准；共收录树篱迷宫专属事件 #1「隐藏通道（hiddenPassage）」全 4 阶段节点"
        "（外围守卫石门 → 1 号前厅《伪全知之书》→ 2 号隐藏首领殿堂『魔眼菌丝树精』→ 3 号秘宝库宝箱）。"
        "5 个通用事件（冒险者遗物/神秘宝箱/古老女神像/恶魔雕像/诡异的镜子）与矿洞共用，详见「02 逐事件映射」；"
        "基准按 T1~T10（Base=27/16/8/0/−7/−15/−22/−30/−37/−45）与 [10%, 99%] 曲线计算。"
    )
    ws["A2"].font = font_subtitle
    ws["A2"].alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
    ws.row_dimensions[2].height = 26.0
    ws.row_dimensions[3].height = 8.0

    # Row 4: Exact 16-column headers from '02 逐事件映射'
    headers = [ref_ws.cell(4, c).value for c in range(1, 17)]
    ws.row_dimensions[4].height = 34.0
    for c_idx, h_val in enumerate(headers, start=1):
        cell = ws.cell(4, c_idx, h_val)
        cell.font = font_header
        cell.fill = fill_header
        cell.alignment = align_hdr
        cell.border = border_hdr

    # Event definitions: (event_id, event_name, lamp, summary, rows_of_options)
    # Option tuple: (opt_label, check_attr, cur_base, cur_lv20, tier, new_lv20, delta, opt_hint, succ_dialog, succ_reward, fail_dialog, fail_cost)
    events = [
        (
            "hiddenPassage",
            "隐藏通道\n（守卫石门）",
            "金",
            "【树篱迷宫专属池 #1 · 外围主路随机过渡房垂直延申】外围高耸浓密的树篱深处嵌入一座哥特尖拱守卫石门，厚实双扇巨石门板紧闭，拱顶中央石刻眼窝空洞冰冷。需携带关键道具「恐怖的眼球（horrific_eyeball，F6 可生成，离牢掉落地面而非销毁）」方能开启通往地下三室的隐藏通道。",
            [
                (
                    "嵌入「恐怖的眼球」",
                    "无检定",
                    "—",
                    "—",
                    "确定",
                    "—",
                    "—",
                    "消耗随身背包「恐怖的眼球」×1，开启通往隐秘前厅、首领殿堂与秘宝库的地下通道",
                    "你将冰冷粘湿的诡异眼球缓缓按入尖拱中央的石刻眼窝。竖瞳骤然睁开泛起微光，两扇厚重石门剧烈震颤着向内洞开，露出隐入地底深处的石砌下行阶梯。",
                    "消耗：恐怖的眼球 ×1；永久开启本局隐藏通道入口（双扇石门向内旋转 96° 打开）",
                    "—",
                    "缺少随身「恐怖的眼球」时选项置灰不可开启",
                ),
                (
                    "暂且离开",
                    "无检定",
                    "—",
                    "—",
                    "—",
                    "—",
                    "—",
                    "记下此处位置，稍后再来",
                    "—",
                    "无",
                    "—",
                    "无",
                ),
            ],
        ),
        (
            "pseudoOmniscienceBook",
            "伪全知之书",
            "红",
            "【隐藏通道 1 号房 · 隐秘前厅 · 红色高危事件（暗红光效）】隐秘前厅中央八角灰石祭坛的 14° 锻铁书架上，暗红微光笼罩着一卷暗红皮面镀金古书：左页绘全视之眼与同心迷宫，右页手抄秘文微微游动。对话事件结束后固定触发红标补充对话：「前方的房间有诡异的声响，但是直觉告诉你不应该再继续前进了。」玩家可在此领取基础奖励后直接折返，或继续深入挑战隐藏首领。",
            [
                (
                    "获取知识",
                    "无检定",
                    "—",
                    "—",
                    "确定",
                    "—",
                    "—",
                    "稳妥抄录表层注解，获得一张随机特殊品质配件设计图（优先未解锁配方）",
                    "你收敛心神，只循着书页边缘清晰工整的镀金注解细细摹录，刻意避开那只仿佛在注视自己的全视之眼。待最后一笔落定，一幅精妙的武器改造构造图已清晰铭刻于脑海，书页间的微光也随之缓缓黯淡。",
                    "随机特殊品质配件设计图 ×1（优先抽取未获得配方；全解锁保底灵魂 ×800）",
                    "—",
                    "无（结算后触发红标补充警示对话）",
                ),
                (
                    "深入探索",
                    "智力",
                    -7,
                    60.0,
                    "T5",
                    60.0,
                    0,
                    "T5 智力判定 / 窥探禁忌真意，胜得随机传说配件设计图（优先未解锁），败则陷入疯狂",
                    "你强忍太阳穴针刺般的剧痛，以绝对冷静的理性直视纸页中央旋转的全视之眼与层叠迷宫秘纹！混乱狂躁的呓语在清明识海前轰然退散，一幅深藏于禁忌夹页中的传说级改造设计图被你完整析出、牢牢记住。",
                    "随机传说品质配件设计图 ×1（优先抽取未获得配方；全解锁保底灵魂 ×1500）",
                    "视线刚沉入那只诡异全视之眼的瞳孔深处，整页密密麻麻的字迹骤然扭曲蠕动，化作无数癫狂杂乱的呓语直灌脑海！你的理智瞬间崩裂，眼前石厅天旋地转、脚步虚浮踉跄，仿佛被灌下整桶致幻烈酒般陷入疯狂与重度眩晕！",
                    "陷入疯狂：SAN −50% 最大上限 + 获得 40 层醉酒状态（结算后触发红标补充警示对话）",
                ),
                (
                    "暂不翻阅，转身离开",
                    "无检定",
                    "—",
                    "—",
                    "—",
                    "—",
                    "—",
                    "不计入节点消耗，可稍后折返",
                    "—",
                    "无",
                    "—",
                    "无",
                ),
            ],
        ),
        (
            "hiddenPassageBoss",
            "隐藏首领战\n（魔眼菌丝树精）",
            "红",
            "【隐藏通道 2 号房 · 隐藏首领殿堂（40.8×38.4 m）】穿过 2 号拱廊步入殿堂后按矿洞地牢遭遇战标准流程触发：前后铁栅门自动落锁，伴随黑烟与刷怪音效在殿堂中央生成 LORD 级首领「魔眼菌丝树精（ARootseerLordMonster）」。首领具备 5 大技能（提前量 3s 紫激光 CD10s / 30m 孢子 SAN 醉酒领域 CD40s / 召唤可击毁次级激光眼球 2→4 枚 / ≤50% HP 永久扎根不可位移回血二阶段 / 1.5s 紫法阵根系缠绕 3s 禁锢）。",
            [
                (
                    "步入殿堂触发首领战",
                    "战斗",
                    "—",
                    "—",
                    "首领",
                    "—",
                    "—",
                    "高危隐藏首领遭遇战；前置 1 号房可选择不挑战直接折返，击败后解除前后铁栅门",
                    "魔眼菌丝树精轰然崩解坠地，散落枯枝与菌丝残骸；殿堂前后两道重型铁栅门随之轰鸣升起，通往东侧秘宝库的通路彻底打开。",
                    "解除双侧铁栅门封锁，解锁 3 号房「隐藏秘宝库宝箱」及首领击杀常规掉落",
                    "—",
                    "高强度首领战：全技能带提前量预判、30m 持续降 SAN/醉酒领域、3s 根系禁锢与二阶段持续回血",
                ),
            ],
        ),
        (
            "hiddenPassageVaultChest",
            "隐藏秘宝库宝箱\n（HedgeMazeHiddenBoss）",
            "金",
            "【隐藏通道 3 号房 · 隐藏秘宝库（16.8×14.4 m）】紧邻 Boss 殿堂东侧铁栅门后方的阶梯宝座台上，放置矿洞地牢认可宝箱（AMineCavernRewardChest，复用原生宝箱交互与开盖动画）。仅在击败「魔眼菌丝树精」打开门禁后方可进入开启。",
            [
                (
                    "开启秘宝库宝箱",
                    "无检定",
                    "—",
                    "—",
                    "首领赏",
                    "—",
                    "—",
                    "击败隐藏首领后的丰厚终局奖励宝箱（矿洞认可宝箱与开盖动画）",
                    "厚重铁箍宝箱随清脆锁舌声轰然掀开，幽蓝与暖金微光交织映出深藏于迷宫地底的珍稀建材与图纸。",
                    "强化石 ×5、魔法粉尘 ×200、乌檀木芯 ×2、金锭 ×5、附魔卷轴 ×1（普通 10%、精良 25%、稀有 40%、史诗 20%、神话 5%）。另有 50% 概率获得「A762·魔力紫水晶能量系统」改造设计图 ×1。",
                    "—",
                    "无",
                ),
            ],
        ),
    ]

    cur_row = 5
    for ev_id, ev_name, lamp, summary, opts in events:
        start_row = cur_row
        for idx, opt in enumerate(opts):
            (opt_label, check_attr, cur_base, cur_lv20, tier, new_lv20, delta,
             opt_hint, succ_dlg, succ_rew, fail_dlg, fail_cost) = opt

            row_vals = [
                ev_id if idx == 0 else None,
                ev_name if idx == 0 else None,
                lamp,
                summary if idx == 0 else None,
                opt_label,
                check_attr,
                cur_base,
                cur_lv20,
                tier,
                new_lv20,
                delta,
                opt_hint,
                succ_dlg,
                succ_rew,
                fail_dlg,
                fail_cost,
            ]
            for c_idx, val in enumerate(row_vals, start=1):
                cell = ws.cell(cur_row, c_idx, val)
                cell.border = border_data
                cell.font = font_body

                if c_idx in (1, 2):
                    cell.alignment = align_left
                    if c_idx == 2:
                        cell.font = font_body_b
                elif c_idx == 3:
                    cell.alignment = align_center
                    cell.fill = fill_red if lamp == "红" else fill_gold
                elif c_idx in (6, 7, 8, 9, 10, 11):
                    cell.alignment = align_center
                    if c_idx == 9:
                        if tier in ("T1", "T2"):
                            cell.fill = fill_t12
                        elif tier in ("T4", "T5", "首领"):
                            cell.fill = fill_t5
                        elif tier in ("确定", "首领赏", "T3"):
                            cell.fill = fill_det
                    if c_idx == 11 and isinstance(val, (int, float)) and val != 0:
                        cell.font = font_delta
                else:
                    cell.alignment = align_left

            # Dynamic readable row height based on longest text column
            max_lines = max(
                1,
                len(str(opt_hint or "")) // 22 + 1,
                len(str(succ_dlg or "")) // 18 + 1,
                len(str(succ_rew or "")) // 24 + 1,
                len(str(fail_dlg or "")) // 18 + 1,
                len(str(fail_cost or "")) // 20 + 1,
            )
            ws.row_dimensions[cur_row].height = 124 if ev_id == "hiddenPassageVaultChest" else max(28.0, min(96.0, max_lines * 16.5))
            cur_row += 1

        end_row = cur_row - 1
        if end_row > start_row:
            ws.merge_cells(start_row=start_row, start_column=1, end_row=end_row, end_column=1)
            ws.merge_cells(start_row=start_row, start_column=2, end_row=end_row, end_column=2)
            ws.merge_cells(start_row=start_row, start_column=4, end_row=end_row, end_column=4)
            # Re-apply border to merged area cleanly
            for mr in range(start_row, end_row + 1):
                for mc in (1, 2, 4):
                    ws.cell(mr, mc).border = border_data

    # Blank separator + footer note for future HedgeMaze event additions
    note_row = cur_row + 1
    ws.merge_cells(start_row=note_row, start_column=1, end_row=note_row, end_column=16)
    ws.cell(note_row, 1, (
        "注：后续新增树篱迷宫随机事件直接在本表末行续写（保持 16 列格式与灯色着色）；"
        "标准开发流程、UI 尺寸与文案规格见技能「ue5-dungeon-random-event-workflow」。"
        "快捷调试指令：fps.HedgeMaze.TeleportHiddenPassage / GiveHorrificEyeball / TeleportRoom HPBook|HPBoss|HPVault。"
    )).font = font_note
    ws.row_dimensions[note_row].height = 22.0

    ws.freeze_panes = "A5"
    ws.views.sheetView[0].showGridLines = True

    wb.save(DESKTOP_XLSX)

    # Verify reload & zero formula errors
    wb2 = openpyxl.load_workbook(DESKTOP_XLSX, data_only=False)
    ws2 = wb2[SHEET_NAME]
    bad = []
    for sname in wb2.sheetnames:
        s = wb2[sname]
        for r in range(1, s.max_row + 1):
            for c in range(1, s.max_column + 1):
                v = s.cell(r, c).value
                if isinstance(v, str) and any(err in v for err in ("#REF!", "#NAME?", "#VALUE!", "#DIV/0!")):
                    bad.append((sname, f"{get_column_letter(c)}{r}", v))
    print(f"[EXCEL-OK] Saved '{SHEET_NAME}' ({ws2.max_row} rows x {ws2.max_column} cols, merges={len(ws2.merged_cells.ranges)}) -> {DESKTOP_XLSX}")
    print(f"[EXCEL-SHEETS] {wb2.sheetnames}")
    print(f"[EXCEL-FORMULA-ERRORS] {len(bad)} {bad}")
    if bad:
        raise RuntimeError(f"Excel formula errors detected: {bad}")


if __name__ == "__main__":
    main()
