# -*- coding: utf-8 -*-
"""
Update '08 树篱迷宫怪物全量总表' (20 HedgeMaze monsters including ABriarHoodShotgunMonster,
+50%~100% over MineCavern, Rank promotions & unified Base PhysATK/MagATK × Skill Coeff model),
create '09 树篱迷宫技能与系数明细表' (live formulas referencing Sheet 08 & Sheet 04),
and sync '07 全游戏怪物同档属性总览' (2026-12-30 V16.2 Balance Audit).
"""

import math
import os
import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

SRC_XLSX = r"F:\FPSGAMEData\ArtProduction\HedgeMaze\BalanceAndCoeffRefactor_20261229\Before\Docs\Monsters\矿洞与树篱迷宫怪物数值审计表_20261229.xlsx"
OUT_XLSX = r"D:\FPS3D\FPSGAME\Docs\Monsters\矿洞与树篱迷宫怪物数值审计表_20261230.xlsx"

# Palette matching Sheet 01 & Sheet 02
FILL_TITLE = PatternFill("solid", fgColor="1E293B")
FILL_SUBTITLE = PatternFill("solid", fgColor="334155")
FILL_HEADER = PatternFill("solid", fgColor="1E293B")
FILL_ZEBRA_ODD = PatternFill("solid", fgColor="FFFFFF")
FILL_ZEBRA_EVEN = PatternFill("solid", fgColor="F8FAFC")
FILL_SUMMARY = PatternFill("solid", fgColor="EFF6FF")
FILL_UPDATED = PatternFill("solid", fgColor="ECFDF5")

FILL_RANK = {
    "Normal": PatternFill("solid", fgColor="F1F5F9"),
    "Elite": PatternFill("solid", fgColor="E0F2FE"),
    "Lord": PatternFill("solid", fgColor="FEF3C7"),
    "Boss": PatternFill("solid", fgColor="FDE8E8"),
}
FONT_RANK = {
    "Normal": Font(name="Microsoft YaHei", size=10, bold=True, color="334155"),
    "Elite": Font(name="Microsoft YaHei", size=10, bold=True, color="1D4ED8"),
    "Lord": Font(name="Microsoft YaHei", size=10, bold=True, color="B45309"),
    "Boss": Font(name="Microsoft YaHei", size=10, bold=True, color="DC2626"),
}
FILL_AUDIT_OK = PatternFill("solid", fgColor="DCFCE7")
FILL_AUDIT_WARN = PatternFill("solid", fgColor="FEF3C7")
FILL_AUDIT_CRIT = PatternFill("solid", fgColor="FEE2E2")
FILL_NOTE_TITLE = PatternFill("solid", fgColor="1F3A2E")
FILL_NOTE_BODY = PatternFill("solid", fgColor="EDF4F0")
FILL_PHYS = PatternFill("solid", fgColor="FEF2F2")
FILL_MAG = PatternFill("solid", fgColor="EFF6FF")
FILL_WARN_HIGH = PatternFill("solid", fgColor="FFEDD5")

FONT_TITLE = Font(name="Microsoft YaHei", size=14, bold=True, color="FFFFFF")
FONT_SUBTITLE = Font(name="Microsoft YaHei", size=10, bold=False, color="E2E8F0")
FONT_HEADER = Font(name="Microsoft YaHei", size=10, bold=True, color="FFFFFF")
FONT_DATA = Font(name="Microsoft YaHei", size=10, bold=False, color="0F172A")
FONT_DATA_BOLD = Font(name="Microsoft YaHei", size=10, bold=True, color="0F172A")
FONT_SUMMARY = Font(name="Microsoft YaHei", size=10, bold=True, color="1E3A8A")
FONT_NOTE_TITLE = Font(name="Microsoft YaHei", size=10, bold=True, color="FFFFFF")
FONT_NOTE_BODY = Font(name="Microsoft YaHei", size=9.5, bold=False, color="1E293B")

THIN_GRAY = Side(style="thin", color="CBD5E1")
MED_DARK = Side(style="medium", color="1E293B")
BORDER_DATA = Border(left=THIN_GRAY, right=THIN_GRAY, top=THIN_GRAY, bottom=THIN_GRAY)
BORDER_HEADER = Border(left=THIN_GRAY, right=THIN_GRAY, top=MED_DARK, bottom=MED_DARK)
BORDER_SUMMARY = Border(left=THIN_GRAY, right=THIN_GRAY, top=MED_DARK, bottom=MED_DARK)

ALIGN_CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)
ALIGN_LEFT = Alignment(horizontal="left", vertical="center", wrap_text=True)
ALIGN_RIGHT = Alignment(horizontal="right", vertical="center", wrap_text=True)


def estimate_row_height(col_texts, min_height=52.0, line_pt=15.2, pad_pt=14.0):
    max_lines = 1
    for text, col_w in col_texts:
        if not text:
            continue
        eff_chars = max(8.0, (col_w - 2.2) * 0.94)
        total_lines = 0
        for para in str(text).split("\n"):
            units = sum(1.92 if ord(ch) > 127 else 1.0 for ch in para)
            total_lines += max(1, math.ceil(units / eff_chars))
        if total_lines > max_lines:
            max_lines = total_lines
    return max(min_height, round(max_lines * line_pt + pad_pt, 1))


# 20 HedgeMaze units (sorted strictly by Rank Normal -> Lord -> Boss, then Lv)
# 2026-12-31 V16.4 HedgeMaze damage anti-inversion overhaul + 5 C++ DamageType bug fixes
# Every single skill is strictly Base(PhysATK / MagATK) * Coeff (zero MonsterDamageBalance::Limit compression!)
HEDGEMAZE_20 = [
    # ── Normal (4) ──
    dict(
        name="感染者（原胖子僵尸）", cpp="AFatZombie", group="普通杂兵/重装",
        lv=8, rank="Normal", hp=680, shield=0, pdef=48, mdef=18, crit=22,
        patk=72, matk=54, speed="78", aggro="1600 / 2400", exp=380,
        tclass="Heavy", tmax=0, tstat="已注册(JSON)",
        mech="高物防(48)/低魔防(18)重装杂兵；3套60fps锁相笨重移动+双足斜坡IK；①近战挥击=物攻×1.00(72)；②死亡遗留腐蚀脓池=魔攻×0.40/跳(22×6跳=130)；受圣光特攻；多人联机普通怪×[1+0.25(N-1)]",
        spawn="【树篱迷宫·类人试作品】过渡事件伏击小队(CustomSquadKind=4 ×5)、回廊前排重型实验体",
        audit="✅ [V16.4防倒挂调伤] 针对真实中期物防(Def 160–256)抬升：物攻46→72(+57%)、魔攻38→54(+42%)，苍穹+5普攻16血(3.9% HP)，消除不如矿洞精英的倒挂",
        traits="僵尸、类人", promoted=False,
        skills=[
            ("近战挥击", "普攻", "物理", 1.00, 1, "155(+62)", "单体", "1.0恢复", "击退", "ANurseZombie::AttackDamage=72×1.00=72"),
            ("死亡腐蚀脓池", "亡语", "魔法", 0.40, 6, "尸体周边", "脓池贴地", "死亡触发", "持续腐蚀魔法", "AFatZombie::MagicAttack(54)×DeathPusDamageMultiplier(0.40)=21.6/跳（6跳=130）"),
        ],
    ),
    dict(
        name="提灯畸偶", cpp="ALanternHuskMonster", group="普通构装守卫",
        lv=8, rank="Normal", hp=620, shield=0, pdef=42, mdef=52, crit=22,
        patk=70, matk=62, speed="135 / 340", aggro="1900 / 3600", exp=380,
        tclass="Caster", tmax=0, tstat="已注册(JSON)",
        mech="树篱迷宫原创魔导构装体（脱手物理武器+冰墙/防线破障，移除Limit截断）：①左手战斧重劈=物攻×1.25(88)；②右手修剪钩横劈=物攻×0.90(63)；③头部冷蓝能量球=魔攻×1.00(62+5s减速40%)；多人联机普通怪×[1+0.25(N-1)]",
        spawn="【树篱迷宫·主力魔导构装】红标事件 briarGallowsAltar(×1)、金光事件 lanternHuskWorkbench(失败×1) 与 strangeLeafPile 伏击×1 + F6",
        audit="✅ [V16.4防倒挂调伤] 物攻44→70(+59%)、魔攻46→62(+35%)；苍穹+5重劈19血/能量球26血(4.6%–6.3% HP)，与持烛魔偶对齐",
        traits="构造、类人", promoted=False,
        skills=[
            ("左手战斧重劈", "普攻重击", "物理", 1.25, 1, "270 / 命中285", "±72°弧", "3.4", "击退360", "PhysicalAttack(70)×LeftAxeDamageMultiplier(1.25)=88"),
            ("右手修剪钩横劈", "普攻轻击", "物理", 0.90, 1, "240 / 命中245", "±58°弧", "2.2", "击退220", "PhysicalAttack(70)×RightHookDamageMultiplier(0.90)=63"),
            ("头部冷蓝能量球", "远程技能", "魔法", 1.00, 1, "300~1500", "弹道1150cm/s", "5.2", "5s减速-40%", "MagicAttack(62)×OrbDamageMultiplier(1.00)=62"),
        ],
    ),
    dict(
        name="持烛魔偶", cpp="ACandleHuskMonster", group="普通构装守卫",
        lv=8, rank="Normal", hp=640, shield=0, pdef=44, mdef=54, crit=22,
        patk=70, matk=62, speed="135 / 340 (冲刺510)", aggro="1900 / 3600", exp=400,
        tclass="Caster", tmax=0, tstat="已注册(JSON)",
        mech="长柄五烛构装体（180cm锻铁长柄烛台+冰墙/防线破障，移除Limit截断）：①冲刺5连直刺=物攻×(4×0.35+0.60=2.00)(140)；②急速深突二连=物攻×(0.80+1.20=2.00)(140)；③163°横扫=物攻×1.15(81)；④冷蓝能量球=魔攻×1.00(62)；多人联机普通怪×[1+0.25(N-1)]",
        spawn="【树篱迷宫·长柄突刺构装】金光事件 lanternHuskWorkbench(失败×1) 与 strangeLeafPile 伏击×1 + F6",
        audit="✅ [V16.4防倒挂调伤] 物攻44→70(+59%)、魔攻46→62(+35%)；苍穹+5横扫17血/深突2连31血/能量球26血，与提灯畸偶完全对齐",
        traits="构造、类人", promoted=False,
        skills=[
            ("冲刺5连直刺·前4刺", "突进连招", "物理", 0.35, 4, "300~980", "走廊宽144", "6.8", "每刺击退270", "PhysicalAttack(70)×0.35×4=98（接第5终结刺共140）"),
            ("冲刺5连直刺·终结刺", "突进终结", "物理", 0.60, 1, "300~980", "走廊宽144", "6.8", "终结击退560", "PhysicalAttack(70)×0.60=42（与前4刺合集2.00×=140）"),
            ("急速深突·第1刺", "连招起手", "物理", 0.80, 1, "≤275", "走廊宽156", "4.2", "击退260", "PhysicalAttack(70)×0.80=56（接第2刺共140）"),
            ("急速深突·第2终结刺", "连招终结", "物理", 1.20, 1, "≤275", "走廊宽168", "4.2", "击退520", "PhysicalAttack(70)×1.20=84（二连总2.00×=140）"),
            ("163°长柄横扫", "普攻横扫", "物理", 1.15, 1, "≤275", "±78°弧", "2.6", "击退400", "PhysicalAttack(70)×RightHookDamageMultiplier(1.15)=81"),
            ("头部冷蓝能量球", "远程技能", "魔法", 1.00, 1, "360~1500", "弹道1150cm/s", "5.6", "5s减速-40%", "MagicAttack(62)×OrbDamageMultiplier(1.00)=62"),
        ],
    ),
    dict(
        name="召唤魔眼", cpp="ARootseerSummonedEye", group="首领召唤物",
        lv=12, rank="Normal", hp=900, shield=0, pdef=36, mdef=48, crit=16,
        patk=0, matk=60, speed="浮空伴飞(插值5.5)", aggro="随本体索敌 / 射程2200", exp=0,
        tclass="Caster", tmax=0, tstat="召唤物默认(无韧性)",
        mech="魔眼菌丝树精技能3实时召唤的独立浮空魔眼（P1上限2只/P2上限4只，本体死亡同步销毁）：次级虚空紫激光=魔攻(60)×0.30/跳(18×6跳=108魔伤，纯魔伤不吃格挡)；0经验0灵魂",
        spawn="【树篱迷宫·隐藏通道首领召唤物】仅由 HM_HiddenPassage_Boss「魔眼菌丝树精」技能3召唤，不可独立刷新",
        audit="✅ [V16.4防倒挂调伤] 魔攻48→60(+25%)，单跳18(苍穹+5=7血)、6跳满吃108(苍穹+5=42血)，兼顾压迫与P2四眼容错",
        traits="", promoted=False,
        skills=[
            ("次级虚空紫激光", "持续射线", "魔法", 0.30, 6, "2200", "光束R24", "7.0", "纯魔伤不吃格挡", "MagicAttack(60)×0.30=18/跳（1.5s内6跳满吃=108）"),
        ],
    ),

    # ── Lord (14) ──
    dict(
        name="枯枝兜帽（剪刀怪）", cpp="ABriarHoodMonster", group="T7主题房领主",
        lv=10, rank="Lord", hp=4800, shield=0, pdef=54, mdef=44, crit=26,
        patk=126, matk=0, speed="100 / 330 (突刺528cm)", aggro="1850 / 3400", exp=520,
        tclass="Light", tmax=400, tstat="已注册(JSON)",
        mech="★已按策划调表升格Lord（T7 断翼鸦庭「1剪刀+1霰弹枪」双领主同刷，双怪合计HP 9,300；每击附5s独立流血，零Limit）：①短步单剪 Clip=物攻×1.00(126)；②远距突刺 Rush=物攻×1.35(170)；③狂剪五连 Flurry=物攻×(4×0.35+0.80=2.20)(277+5层流血)；多人联机领主×[1+0.60(N-1)]",
        spawn="【树篱迷宫·T7断翼鸦庭】HM_Theme_BrokenWingCourt(T7 南侧鸦像底座+北侧断翼残石，与「枯枝兜帽（霰弹枪）」双领主同刷，各×1，全清开闸) + 随机事件伏击(CustomSquadKind=1 ×1) + F6",
        audit="✅ [V16.4防倒挂调伤] 物攻78→126(+62%)：苍穹+5单剪28血/突刺37血/5连61血(6.8%–14.9% HP)，彻底摆脱刮痧",
        traits="类人", promoted=True,
        skills=[
            ("短步单剪 Clip", "普攻", "物理", 1.00, 1, "近身", "±60°前扇", "1.65", "+1层5s独立流血", "AttackDamage(126)×ClipDamageMultiplier(1.00)=126"),
            ("远距突刺重剪 Rush", "突进技能", "物理", 1.35, 1, "345~680", "528cm前冲宽92", "7.6", "+1层5s独立流血", "AttackDamage(126)×RushDamageMultiplier(1.35)=170"),
            ("狂剪五连·前4剪", "多段连招", "物理", 0.35, 4, "近身", "宽108前扇", "5.6", "每剪+1层5s流血", "AttackDamage(126)×0.35×4=176（接终结剪共277）"),
            ("狂剪五连·第5终结剪", "连招终结", "物理", 0.80, 1, "近身", "宽108前扇", "5.6", "+1层5s独立流血", "AttackDamage(126)×0.80=101（五连合计2.20×=277）"),
        ],
    ),
    dict(
        name="枯枝兜帽（霰弹枪）", cpp="ABriarHoodShotgunMonster", group="T7主题房领主",
        lv=10, rank="Lord", hp=4500, shield=0, pdef=54, mdef=44, crit=26,
        patk=122, matk=0, speed="105 / 205(螃蟹步) / 325", aggro="2400 / 3800", exp=520,
        tclass="Light", tmax=400, tstat="已注册(JSON)",
        mech="独立远程725双管霰弹领主（12颗弹丸4内核+8外环分层散布且近距增伤≤3.5m 1.25×→6.5m 1.00×→13m 0.55×→22m 0.20×；V16.4同步收紧弹丸系数防止贴脸穿甲秒杀）：①单发12丸贴脸=物×0.16×1.25×12(293)；②双管24丸贴脸=物×0.125×1.25×24(458+命中≥5颗2.4m击退)；③双手枪身横推=物×1.05(128+6.0m精确击退)；多人联机领主×[1+0.60(N-1)]",
        spawn="【树篱迷宫·T7断翼鸦庭】HM_Theme_BrokenWingCourt(T7 南侧鸦像底座+北侧断翼残石，与「枯枝兜帽（剪刀怪）」双领主同刷，各×1，全清开闸) + Encounter:HedgeMaze 预载 + F6",
        audit="✅ [V16.4防倒挂调伤] 物攻76→122(+61%)并回调弹丸系数0.22/0.175→0.16/0.125(封顶2.5×/3.8×)：近推28血、6.5m单发39血、贴脸双管101血(24.6% HP)高危不秒人",
        traits="类人", promoted=False,
        skills=[
            ("725 单发·贴脸全吃(≤3.5m)", "远程主力", "物理", 0.20, 12, "0~1850(≤350全吃)", "12弹丸4.2°分层散布", "1.95~2.55", "每颗0.16×1.25=0.20×；≤3.5m 12/12全吃=293（上限2.50×=305）", "AttackDamage(122)×SinglePellet(0.16)×Proximity(1.25)×12=293"),
            ("725 单发·基准中距(6.5m)", "远程参照", "物理", 0.16, 9, "650(中近距)", "12弹丸约9/12命中", "1.95~2.55", "每颗0.16×1.00=0.16×；13m衰减0.55×、22m 0.20×", "AttackDamage(122)×SinglePellet(0.16)×Proximity(1.00)×9≈176（中距典型承伤）"),
            ("725 双管齐发·贴脸满吃(≤3.5m)", "远程爆发", "物理", 0.15625, 24, "255~1080(≤350满吃)", "2×12弹丸4.6°/5.7°+1.1°上跳", "6.8(打空3.6s装弹)", "0.52s重瞄预警；每颗0.125×1.25=0.15625×；命中≥5颗击退2.4m（上限3.80×=464）", "AttackDamage(122)×DoublePellet(0.125)×Proximity(1.25)×24=458"),
            ("725 双管齐发·基准中距(6.5m)", "爆发参照", "物理", 0.125, 16, "650(中近距)", "24弹丸约16/24命中", "6.8(打空3.6s装弹)", "每颗0.125×1.00=0.125×；命中≥5颗击退2.4m；打空优先退掩体装弹", "AttackDamage(122)×DoublePellet(0.125)×Proximity(1.00)×16≈244（中距典型承伤）"),
            ("双手枪身横推 MeleeBash", "近战自保", "物理", 1.05, 1, "≤250 / 命中295+包络", "3P无穿模横推(f24)", "3.2", "精确解析击退6.0m(600cm)+防贴墙穿模+破冰墙", "AttackDamage(122)×BashDamageMultiplier(1.05)=128"),
        ],
    ),
    dict(
        name="赤角飞蛾（绯角毒蛾）", cpp="ACrimsonAntlerMoth", group="T8主题房领主",
        lv=10, rank="Lord", hp=5000, shield=0, pdef=54, mdef=68, crit=28,
        patk=130, matk=108, speed="285 / 540 (俯冲1450)", aggro="2800 / 5200 (T8: 3600 / 5400)", exp=560,
        tclass="Caster", tmax=600, tstat="已注册(JSON)",
        mech="★已按策划调表升格Lord（R8 3×巨体型，T8×2同场总HP 10,000；V16.4修复绯尘翼风与催眠礼赞误走UEnemyRangedDamage物理防的Bug→真魔法UStatusMagicDamage！）：①赤角重撞=物×1.25(163)；②翼爪二连=物×(0.85+1.15)(111+150=260)；③低空掠袭=物×1.40(182)；④绯尘翼风=魔×(1.15+0.65)(124+70=194)+眠雾魔×0.20/跳(22×4=86)；⑤琥珀催眠=魔×1.35(146+1.8s晕)；多人联机领主×[1+0.60(N-1)]",
        spawn="【树篱迷宫·T8沉眠之庭】HM_Theme_CanopyRest(T8 ×2 巨蛾领主，错峰>=520cm，全清开闸) + Encounter:HedgeMaze 预载 + F6",
        audit="✅ [V16.4修Bug+调伤] 修复CrimsonAntlerMoth.cpp:1299翼风/催眠误走物防Bug；物攻80→130(+63%)、魔攻82→108(+32%)，苍穹+5吃翼风20→52血/催眠24→62血",
        traits="猛兽", promoted=True,
        skills=[
            ("赤角重撞 AntlerRam", "近战突进", "物理", 1.25, 1, "≤360", "±50°弧", "3.2", "击退480", "PhysicalAttack(130)×AntlerRamDamageMultiplier(1.25)=163"),
            ("翼爪二连·第1扫", "近战连招", "物理", 0.85, 1, "≤445", "±84°弧", "4.0", "+1层流血", "PhysicalAttack(130)×0.85=111（接第2扫共260）"),
            ("翼爪二连·第2重扫", "近战连招", "物理", 1.15, 1, "≤445", "±84°弧", "4.0", "+1层流血", "PhysicalAttack(130)×1.15=150（二连总2.00×=260）"),
            ("低空掠袭爪斩 Dive", "中距突进", "物理", 1.40, 1, "440~780", "±60°俯冲", "5.2", "1450cm/s掠袭", "PhysicalAttack(130)×DiveDamageMultiplier(1.40)=182"),
            ("绯尘翼风·主风刃", "中距技能", "魔法", 1.15, 1, "520~1180", "1320cm ±46°", "9.5", "4s减速35%+击退(V16.4修复走真魔伤)", "MagicAttack(108)×WingGustPrimary(1.15)=124（UStatusMagicDamage）"),
            ("绯尘翼风·回流余波", "中距追击", "魔法", 0.65, 1, "520~1180", "1320cm ±46°", "9.5", "4s减速35%(V16.4修复走真魔伤)", "MagicAttack(108)×WingGustFollowup(0.65)=70（双波合194）"),
            ("滞留绯尘眠雾", "区域持续", "魔法", 0.20, 4, "落点R420", "持续2.8s", "随翼风", "1.8s减速30%+易伤", "MagicAttack(108)×WingGustMistTick(0.20)=22/跳（4跳=86）"),
            ("琥珀催眠礼赞 Lullaby", "远程控场", "魔法", 1.35, 1, "760~1950", "2160cm ±38°", "14.5", "1.8s晕+5s减速+2易伤(V16.4修复走真魔伤)", "MagicAttack(108)×LullabyDamageMultiplier(1.35)=146；胸核240弱点伤击落"),
        ],
    ),
    dict(
        name="宝箱蛇", cpp="AChestSerpentElite", group="伪装事件领主",
        lv=11, rank="Lord", hp=7400, shield=0, pdef=68, mdef=54, crit=28,
        patk=140, matk=0, speed="260 (动画230)", aggro="2100 / 4000", exp=880,
        tclass="Heavy", tmax=600, tstat="已注册(JSON)",
        mech="闭箱伪装拟态领主（免击倒；全4招原生100% 基础物攻×系数，零Limit）：①甩尾 TailSweep=物×1.10(154，破冰墙)；②近咬 JawBite=物×1.20(168)；③突咬 LungeBite=物×1.45(203+0.85s晕)；④闭箱砸地 GroundSlam=物×1.65(231+1.5s晕+击退)；多人联机领主×[1+0.60(N-1)]",
        spawn="【树篱迷宫·伪装宝箱领主】HM过渡房 mysteriousChest 30%生成伪装宝箱蛇（与70%真宝箱闭盖金光一致）+ F6",
        audit="✅ [V16.4防倒挂调伤] 物攻84→140(+67%)：苍穹+5近咬37血/砸地51血(9.0%–12.4% HP)，与Lv11无眼观者完全对齐",
        traits="", promoted=False,
        skills=[
            ("甩尾横扫 TailSweep", "范围普攻", "物理", 1.10, 1, "≤305", "宽弧扫", "7.5", "破冰墙", "AttackDamage(140)×TailSweepDamageMultiplier(1.10)=154"),
            ("近距啃咬 JawBite", "普攻", "物理", 1.20, 1, "275 / 命中315", "前方单体", "0.68恢复", "无", "AttackDamage(140)×JawBiteDamageMultiplier(1.20)=168"),
            ("突进扑咬 LungeBite", "突进控制", "物理", 1.45, 1, "275~520", "前扑抓咬", "6.5", "0.85s眩晕", "AttackDamage(140)×LungeBiteDamageMultiplier(1.45)=203"),
            ("闭箱砸地 GroundSlam", "重击控制", "物理", 1.65, 1, "前180", "R265 AoE", "8.0", "1.5s眩晕+击退", "AttackDamage(140)×SlamDamageMultiplier(1.65)=231"),
        ],
    ),
    dict(
        name="碑影圣母（狂化女祭师）", cpp="AShadowWidowLord", group="中庭剧情领主",
        lv=11, rank="Lord", hp=7800, shield=0, pdef=54, mdef=76, crit=28,
        patk=130, matk=114, speed="175 (浮空)", aggro="1900(中庭3600) / 3600(协战5800)", exp=920,
        tclass="Light", tmax=600, tstat="已注册(JSON)",
        mech="HM_HubConv三路汇聚中庭强制剧情领主（净化和平后于真结局State C化作HP 10,400/双攻175友方协战）：胸前铁板反弹50%子弹/火球，全5招均为真魔伤UStatusMagicDamage：①灰烬火球=魔×0.90(103)；②悬丝夺影=魔×1.05(120+牵引240cm)；③铁板5挡爆燃=魔×1.20(137)；④逆晷裁影=魔×1.15(131)；⑤双炬织幕(<60%)=魔×1.35(154)；多人联机敌对态×[1+0.60(N-1)]（友方协战不缩放）",
        spawn="【树篱迷宫·HM_HubConv中庭强制领主】HedgeMazeProgressionSubsystem 三路汇聚中庭（击杀开东闸 / 熏香油净化进真结局）+ F6",
        audit="✅ [V16.4防倒挂调伤] 敌对态物攻78→130/魔攻84→114(+36%)，苍穹+5火球43血/双炬65血(10.5%–15.9% HP)；真结局协战态同步上调至双攻175",
        traits="类人", promoted=False,
        skills=[
            ("灰烬火球 CinderOrb", "远程普攻", "魔法", 0.90, 1, "≤1650", "R145爆炸", "2.4", "边缘50%衰减", "MagicAttack(114)×CinderDamageMultiplier(0.90)=103"),
            ("悬丝夺影 SuturePull", "控场技能", "魔法", 1.05, 1, "225~1500", "单点标记", "9.0", "牵引240cm(侧射可断)", "MagicAttack(114)×SutureDamageMultiplier(1.05)=120"),
            ("铁板5挡爆燃 PlateBurst", "被动反制", "魔法", 1.20, 1, "自身中心", "R600 AoE", "累计5挡", "反制子弹/火球", "MagicAttack(114)×PlateBurstDamageMultiplier(1.20)=137"),
            ("逆晷裁影 SundialSweep", "范围扫射", "魔法", 1.15, 1, "中庭全环", "90°扇扫", "4.15", "围绕方尖碑扫射", "MagicAttack(114)×SundialDamageMultiplier(1.15)=131"),
            ("双炬织幕 VeilCurtain", "血线大招", "魔法", 1.35, 1, "HP≤60%中庭", "全幅火幕", "18.0", "留掩体/通道逃生", "MagicAttack(114)×VeilDamageMultiplier(1.35)=154"),
        ],
    ),
    dict(
        name="无眼观者", cpp="AEyelessWatcherMonster", group="事件变体领主",
        lv=11, rank="Lord", hp=7600, shield=0, pdef=72, mdef=64, crit=30,
        patk=140, matk=0, speed="125 / 300", aggro="2100 / 3800", exp=900,
        tclass="Colossal", tmax=1200, tstat="已注册(JSON·继承)",
        mech="提灯观者无眼变体（禁激光、无巨眼弱点、不掉恐怖眼球，零Limit）：①甩灯笼横甩=物攻×1.10(154+5s减速40%+620击退)；②双手裂地砸击=内圈物×1.45(203) / 外圈物×0.95(133)+2s眩晕；多人联机领主×[1+0.60(N-1)]",
        spawn="【树篱迷宫·红标事件领主】红标随机事件 wanderingWatcher(游荡的观者常规态×1) + F6",
        audit="✅ [V16.4防倒挂调伤] 物攻84→140(+67%)：苍穹+5甩灯笼34血/裂地内圈45血(8.3%–11.0% HP)，与Lv11宝箱蛇完全对齐",
        traits="构造、类人、大体积", promoted=False,
        skills=[
            ("甩灯笼横甩 LanternWhip", "普攻范围", "物理", 1.10, 1, "325 / 命中365", "±78°弧", "2.6", "5s减速40%+击退620", "PhysicalAttack(140)×LanternWhipDamageMultiplier(1.10)=154"),
            ("裂地砸击·内圈", "重击控制", "物理", 1.45, 1, "≤380", "R260内圈", "6.8", "2.0s眩晕+击飞", "PhysicalAttack(140)×GroundSlamInner(1.45)=203"),
            ("裂地砸击·外圈", "范围控制", "物理", 0.95, 1, "≤380", "R460外圈", "6.8", "2.0s眩晕+击退", "PhysicalAttack(140)×GroundSlamOuter(0.95)=133"),
        ],
    ),
    dict(
        name="提灯观者", cpp="AChainWatcherMonster", group="T1主题房领主",
        lv=12, rank="Lord", hp=9000, shield=0, pdef=74, mdef=68, crit=30,
        patk=150, matk=122, speed="125 / 300", aggro="2100 / 3800 (T1: 3200 / 4800)", exp=980,
        tclass="Colossal", tmax=1200, tstat="已注册(JSON)",
        mech="T1钥匙守护领主（巨眼头颅必暴弱点，100%掉「恐怖的眼球」；发狂态HP×1.25[11,250]/物魔攻×1.15[173/140]/暴击+15%自动同步全部技能，零Limit）：①甩灯笼横甩=物×1.10(165+减速)；②裂地砸击=内物×1.45(218)/外物×0.95(143)+2s晕；③巨眼虚空激光=魔×0.25/跳(30.5×10跳=305可暴击)；多人联机领主×[1+0.60(N-1)]",
        spawn="【树篱迷宫·T1月光骸骨庭院+红标事件】HM_Theme_Ossuary(T1 ×1) + 红标事件 briarGallowsAltar / wanderingWatcher(发狂态×1) + F6",
        audit="✅ [V16.4防倒挂调伤] 物攻90→150(+67%)、魔攻90→122(+36%)：苍穹+5甩灯笼36血/裂地内圈48血/激光单跳12血(10跳满吃120血)",
        traits="构造、类人、大体积", promoted=False,
        skills=[
            ("甩灯笼横甩 LanternWhip", "普攻范围", "物理", 1.10, 1, "325 / 命中365", "±78°弧", "2.6", "5s减速40%+击退620", "PhysicalAttack(150)×LanternWhipDamageMultiplier(1.10)=165"),
            ("裂地砸击·内圈", "重击控制", "物理", 1.45, 1, "≤380", "R260内圈", "6.8", "2.0s眩晕+击飞", "PhysicalAttack(150)×GroundSlamInner(1.45)=218"),
            ("裂地砸击·外圈", "范围控制", "物理", 0.95, 1, "≤380", "R460外圈", "6.8", "2.0s眩晕+击退", "PhysicalAttack(150)×GroundSlamOuter(0.95)=143"),
            ("巨眼虚空激光 EyeLaser", "持续射线", "魔法", 0.25, 10, "1950", "光束R34", "9.5", "可暴击(发狂+15%暴)", "MagicAttack(122)×EyeLaserDamageMultiplier(0.25)=30.5/跳（2.4s 10跳=305）"),
        ],
    ),
    dict(
        name="溺亡修女（溺水修女）", cpp="ADrownedNunLord", group="T3主题房领主",
        lv=12, rank="Lord", hp=8400, shield=1350, pdef=62, mdef=88, crit=30,
        patk=144, matk=122, speed="84", aggro="2350 / 3600", exp=1000,
        tclass="Caster", tmax=600, tstat="已注册(JSON)",
        mech="T3沉陷圣泉迷苑水系领主（被连射1.6s自动张开1,350耐久DNWaterWard水盾；V16.4修复全部4招水魔法误走UEnemyRangedDamage物理防的重大Bug→真魔伤UStatusMagicDamage！）：①圣杯冲推=物×1.20(173)；②弯月水弧=魔×1.05(128)；③九站涌泉=魔×1.25(153)；④三连水矢=魔×(0.50+0.50+0.65)(61+61+79=201)；⑤水盾碎裂冲击=魔×1.10(134)；多人联机领主×[1+0.60(N-1)]",
        spawn="【树篱迷宫·T3沉陷圣泉迷苑】HedgeMazeProgressionSubsystem::PollSunkenFountain(T3 ×1，离门>=155cm落闸) + F6",
        audit="✅ [V16.4修Bug+调伤] 修复DrownedNunAttacks.cpp:144全4招水魔法误走物防的致命倒挂；物攻88→144、魔攻92→122，苍穹+5吃九站涌泉25→65血(+160%)",
        traits="类人", promoted=False,
        skills=[
            ("圣杯冲推 Drive", "近战普攻", "物理", 1.20, 1, "近身", "前方冲击", "常规", "强击退115", "PhysicalAttack(144)×DriveDamageMultiplier(1.20)=173"),
            ("弯月水弧 Crescent", "中距技能", "魔法", 1.05, 1, "382", "弧形水幕", "6.0", "击退88(V16.4修复走真魔伤)", "MagicAttack(122)×CrescentDamageMultiplier(1.05)=128（UStatusMagicDamage）"),
            ("九站涌泉 Votive", "远程技能", "魔法", 1.25, 1, "1000", "多段泉柱", "9.0", "击退100(V16.4修复走真魔伤)", "MagicAttack(122)×VotiveDamageMultiplier(1.25)=153（UStatusMagicDamage）"),
            ("圣泉水矢·前2矢", "远程连射", "魔法", 0.50, 2, "1240", "高速弹道", "常规", "击退45(V16.4修复走真魔伤)", "MagicAttack(122)×LanceDamageMultiplier(0.50)×2=122"),
            ("圣泉水矢·第3终结矢", "远程终结", "魔法", 0.65, 1, "1240", "强化弹道", "常规", "击退68(V16.4修复走真魔伤)", "MagicAttack(122)×LanceFinisher(0.65)=79（三连共201）"),
            ("水盾碎裂冲击 WardBurst", "护盾反制", "魔法", 1.10, 1, "破盾触发", "周身水爆", "破盾", "击退90(V16.4修复走真魔伤)", "MagicAttack(122)×WardBurstDamageMultiplier(1.10)=134"),
        ],
    ),
    dict(
        name="钟尾棘蟒（蛇）", cpp="ABelltailSerpentLord", group="T4主题房领主",
        lv=12, rank="Lord", hp=9200, shield=0, pdef=80, mdef=66, crit=32,
        patk=152, matk=118, speed="205 / 420–565 (冲钟390)", aggro="2400 / 4200", exp=1040,
        tclass="Colossal", tmax=1200, tstat="已注册(JSON)",
        mech="T4棘钟石碑广场巨蟒领主（尾锤连续三拍击钟可打断并暴露弱点6秒；V16.4修复共鸣咆哮误走UEnemyRangedDamage物理防Bug→真魔伤UStatusMagicDamage）：①毒牙啃咬=物×1.00(152)；②蛇尾锤横扫=物×1.20(182)+锤落×0.65(99+0.45s晕)；③盘身扑咬=物×1.35(205)+尾落×0.55(84+0.4s晕)；④巨尾砸地=物×1.60(243+0.75s晕)+二连追咬×0.85×2(258)；⑤共鸣咆哮=魔×1.05(124)；⑥十拍尾鼓=魔×0.90/拍(106+1s晕)；多人联机领主×[1+0.60(N-1)]",
        spawn="【树篱迷宫·T4棘钟石碑广场】AHedgeThornBell::PollEncounter(T4 ×1，离门>=155cm落闸) + Encounter:HedgeMaze 预载 + F6",
        audit="✅ [V16.4修Bug+调伤] 修复BelltailAttacks.cpp:820共鸣咆哮误走物防Bug；物攻92→152(+65%)、魔攻88→118(+34%)，苍穹+5巨尾砸地54血/共鸣咆哮20→52血",
        traits="猛兽、大体积", promoted=False,
        skills=[
            ("毒牙啃咬 FangBite", "普攻", "物理", 1.00, 1, "323", "双牙前咬", "常规", "无", "PhysicalAttack(152)×1.00=152"),
            ("蛇尾锤横扫 Sweep", "近战扫击", "物理", 1.20, 1, "350", "宽弧扫", "常规", "击退", "PhysicalAttack(152)×1.20=182（接锤落99共281）"),
            ("蛇尾锤落点 SweepDrop", "重砸追击", "物理", 0.65, 1, "前293", "R155落点", "随横扫", "0.45s眩晕", "PhysicalAttack(152)×0.65=99"),
            ("盘身扑咬 CoilLunge", "突进重咬", "物理", 1.35, 1, "390", "突进双牙", "中距", "击退", "PhysicalAttack(152)×1.35=205（接后尾落84共289）"),
            ("扑咬后尾落点 RearDrop", "尾部余震", "物理", 0.55, 1, "后375", "R125落点", "随扑咬", "0.40s眩晕", "PhysicalAttack(152)×0.55=84"),
            ("巨尾砸地 TailGroundSlam", "重击控制", "物理", 1.60, 1, "前286", "R205震波", "大招", "0.75s眩晕", "PhysicalAttack(152)×1.60=243（接二连追咬共501）"),
            ("砸地二连追咬", "连招追击", "物理", 0.85, 2, "285", "左右双咬", "随砸地", "每段85%物攻", "PhysicalAttack(152)×0.85×2=258"),
            ("共鸣咆哮 SonicShriek", "远程技能", "魔法", 1.05, 1, "最远9.6米", "四道72°弧形波", "9.0", "V16.4修复走真魔伤+击退与视野折射", "MagicAttack(118)×1.05=124（UStatusMagicDamage）"),
            ("十拍尾鼓震荡 TailDrum", "机制大招", "魔法", 0.90, 1, "全场扩张环", "可跳跃/撞钟断", "45.0", "1.0s眩晕(单拍)", "MagicAttack(118)×DrumDamageMultiplier(0.90)=106/拍（撞场地棘钟反制）"),
        ],
    ),
    dict(
        name="千唇聆渊者", cpp="ASteleCantorLord", group="T5主题房领主",
        lv=12, rank="Lord", hp=9200, shield=0, pdef=68, mdef=84, crit=32,
        patk=148, matk=124, speed="165 / 435", aggro="2400 / 4000 (T5: 3200 / 4800)", exp=1040,
        tclass="Colossal", tmax=1200, tstat="已注册(JSON)",
        mech="T5低语界碑花园3.4m石像领主（常态闭面，施法裂颅暴露弱点；零Limit，喷射全接真魔伤）：①青铜环横扫=物×1.00(148)+巨爪二连=物×1.30(192，合计340)；②单左爪斜扫=物×1.10(163)；③126°渊潮横扫=魔×0.40/跳(50×7跳≈347+56SAN，界碑可挡)；④飞扑按压裂颅喷射=魔×0.65/段(81×3=242+33SAN)；多人联机领主×[1+0.60(N-1)]",
        spawn="【树篱迷宫·T5低语界碑花园+红标事件】PollWhisperGarden(T5 ×1，四象限界碑联动) + 红标事件 phantomTeaParty(午夜无人茶会×1) + F6",
        audit="✅ [V16.4防倒挂调伤] 物攻90→148(+64%)、魔攻94→124(+32%)：苍穹+5青铜环32血/巨爪42血/飞扑3段102血(24.9% HP)",
        traits="类人、大体积", promoted=False,
        skills=[
            ("青铜环横扫 Hit1", "普攻起手", "物理", 1.00, 1, "275 / 命中295", "前宽弧", "2.35", "击退115", "PhysicalAttack(148)×MeleeHit1Multiplier(1.00)=148"),
            ("巨爪二连终结 Hit2", "普攻终结", "物理", 1.30, 1, "命中330", "前宽弧", "2.35", "强击退210", "PhysicalAttack(148)×MeleeHit2Multiplier(1.30)=192（二连合340）"),
            ("单左爪斜扫 WideSweepL", "近战扫击", "物理", 1.10, 1, "命中307", "205°斜扫", "常规", "击退165", "PhysicalAttack(148)×1.10=163"),
            ("126°渊潮横扫 WideSpray", "范围持续", "魔法", 0.40, 7, "220~820", "126°扇扫", "8.0", "每跳+8 SAN(界碑可挡)", "MagicAttack(124)×WideSprayTick(0.40)=50/跳（满吃7跳=347）"),
            ("飞扑按压裂颅喷射 Pounce", "突进压制", "魔法", 0.65, 3, "360~1350", "R165扑抓", "20.0", "按压3.6s+33 SAN后跃", "MagicAttack(124)×PounceSprayBurst(0.65)=81/段×3=242"),
        ],
    ),
    dict(
        name="魔眼菌丝树精", cpp="ARootseerLordMonster", group="隐藏通道关底",
        lv=12, rank="Lord", hp=9000, shield=0, pdef=72, mdef=88, crit=32,
        patk=144, matk=124, speed="200 / 420 (P2扎根=0)", aggro="2600 / 4600 (殿堂4400 / 6500)", exp=1080,
        tclass="Caster", tmax=1200, tstat="已注册(JSON)",
        mech="隐藏通道2号房5技能法系关底（≤50%永久扎根P2，前20s回血30%≈+2,700HP，实际血池≥11,700）：①虚空紫光=魔×0.24/跳(30×12跳=357 / P2 16跳=476)；②30m孢子领域=魔×0.20/s(25/s+2%SAN/s+醉酒)；③召唤2[P2=4]只900HP浮空魔眼；④P2根须禁锢=物×0.50/s(72×3=216+3s禁锢)；多人联机领主×[1+0.60(N-1)]",
        spawn="【树篱迷宫·隐藏通道关底首领】HM_HiddenPassage_Boss（持「恐怖的眼球」开启隐藏通道石门后迎战）+ F6",
        audit="✅ [V16.4防倒挂调伤] 物攻88→144(+64%)、魔攻94→124(+32%)：苍穹+5根须16血/s、紫光12血/跳、孢子10血/s，压迫清晰且掩体可规避",
        traits="大体积", promoted=False,
        skills=[
            ("虚空紫光 VoidLaser", "持续射线", "魔法", 0.24, 12, "2200", "光束R38", "10.0", "44°/s缓转可绕掩体(P2 16跳=476)", "MagicAttack(124)×LaserDamageMultiplier(0.24)=30/跳（P1 12跳=357 / P2 16跳=476）"),
            ("30m孢子领域 SporeDomain", "全场领域", "魔法", 0.20, 10, "2750", "R3000领域", "40.0", "-2%SAN/s+醉酒(P2 15s=372)", "MagicAttack(124)×SporeDomainMagic(0.20)=25/s（10s=248 / P2 15s=372）"),
            ("P2根须禁锢 RootEntangle", "控场持续", "物理", 0.50, 3, "2600", "R260紫圈", "14.0", "1.5s预警→3s禁锢", "PhysicalAttack(144)×RootEntanglePhysical(0.50)=72/s×3=216"),
            ("召唤浮空魔眼 SummonEyes", "召唤技能", "魔法", 0.00, 0, "2600", "P1=2/P2=4只", "28.0", "每只900HP(0经验)", "召唤 ARootseerSummonedEye（900HP，魔攻60×0.30=18/跳）"),
        ],
    ),
    dict(
        name="烬角圣鹿", cpp="AAshenHornbearerLord", group="T2主题房领主",
        lv=12, rank="Lord", hp=9400, shield=0, pdef=76, mdef=78, crit=32,
        patk=152, matk=120, speed="190 / 480 (冲刺860)", aggro="2400 / 4200 (T2: 3600 / 5400)", exp=1060,
        tclass="Colossal", tmax=1200, tstat="已注册(JSON)",
        mech="T2四足火焰鹿首领主（3珠包络+双火碗，火球与火带全走真火焰魔伤UFireMagicDamage）：①前蹄双蹬=物×(0.90+1.25)(137+190=327+0.5s晕)；②鹿角冲刺挑飞=物×1.65(251+1.15s晕)+沿途火带魔×0.25/跳(30+1灼烧)；③摇头双火碗火球=魔×1.05×2(126×2=252+2灼烧/球)；④旋身后蹄飞踢=物×1.45(220+击倒+1.5s晕+5m击退)；多人联机领主×[1+0.60(N-1)]",
        spawn="【树篱迷宫·T2哭泣荆棘回廊】HM_Theme_BriarCloister(T2 ×1，避让中心水池与10根石柱) + Encounter:HedgeMaze 预载 + F6",
        audit="✅ [V16.4防倒挂调伤] 物攻92→152(+65%)、魔攻90→120(+33%)：苍穹+5前蹄H2 42血/鹿角冲刺55血/火球单发53血+灼烧",
        traits="猛兽、大体积", promoted=False,
        skills=[
            ("前蹄双蹬·第1蹬", "近战起手", "物理", 0.90, 1, "325 / 命中370", "前方蹬踏", "2.35", "无", "PhysicalAttack(152)×MeleeHit1(0.90)=137"),
            ("前蹄双蹬·第2重蹬", "近战终结", "物理", 1.25, 1, "命中370", "前方重蹬", "2.35", "0.5s眩晕", "PhysicalAttack(152)×MeleeHit2(1.25)=190（二连共327）"),
            ("鹿角冲刺挑飞 Charge", "突进重击", "物理", 1.65, 1, "460~1450", "860cm/s R385", "20.0", "1.15s眩晕+击退260", "PhysicalAttack(152)×ChargeDamageMultiplier(1.65)=251"),
            ("冲刺铝热火带 FireTrail", "路径持续", "魔法", 0.25, 4, "冲刺沿途", "R195×6.5s", "随冲刺", "+1层5s灼烧", "MagicAttack(120)×FireTrailContact(0.25)=30/跳（每0.5s）"),
            ("摇头双火碗火球 BrazierFire", "远程双发", "魔法", 1.05, 2, "420~2200", "R260爆炸", "10.0", "每球+2层灼烧", "MagicAttack(120)×BrazierFireMagic(1.05)=126/发（双发252）"),
            ("旋身后蹄飞踢 SpinHindKick", "反身重控", "物理", 1.45, 1, "345 / 命中400", "180°后踢", "4.2", "强制击倒+1.5s晕+5m击退", "PhysicalAttack(152)×SpinHindKick(1.45)=220"),
        ],
    ),
    dict(
        name="祭师守卫", cpp="APriestessGuardLord", group="叶穴密室领主",
        lv=12, rank="Lord", hp=9400, shield=0, pdef=86, mdef=68, crit=32,
        patk=156, matk=0, speed="161 / 845 (奔跑)", aggro="2400 / 4200 (密室3600 / 4800)", exp=1060,
        tclass="Heavy", tmax=600, tstat="已注册(JSON)",
        mech="叶穴幽闭石室重装长戟守卫（头盔精确弱点；死亡掉物理长戟与「女祭师之子遗骸」）：①横扫 Sweep=物×1.00(156)；②直刺 Thrust=物×1.15(179)；③重劈 Chop=物×1.45(226)；④冲刺突刺 ChargeThrust=物×1.65(257+强击退)；⑤双圈大旋风斩 Whirlwind=物×0.90×2(140×2=281+强制击倒)；多人联机领主×[1+0.60(N-1)]",
        spawn="【树篱迷宫·HM_LeafVortex_Vault叶穴幽闭石室】奇怪的落叶堆「直接往下跳」封闭石室×1（真结局必经节点）+ F6",
        audit="✅ [V16.4防倒挂调伤] 物攻94→156(+66%)：苍穹+5横扫34血/重劈50血/冲刺57血/旋风单圈31血，重装武士压迫力到位",
        traits="类人", promoted=False,
        skills=[
            ("长戟横扫 Sweep", "普攻横扫", "物理", 1.00, 1, "近身", "前宽扫", "2.4", "无", "PhysicalAttack(156)×SweepDamageMultiplier(1.00)=156"),
            ("长戟直刺 Thrust", "普攻突刺", "物理", 1.15, 1, "近中距", "长戟直刺", "3.2", "穿透逼退", "PhysicalAttack(156)×ThrustDamageMultiplier(1.15)=179"),
            ("长戟重劈 Chop", "重击", "物理", 1.45, 1, "近身", "下劈重刃", "3.0", "重击震屏", "PhysicalAttack(156)×ChopDamageMultiplier(1.45)=226"),
            ("冲刺突刺 ChargeThrust", "突进重击", "物理", 1.65, 1, "中距冲刺", "长戟冲刺", "10.0", "强击退115", "PhysicalAttack(156)×ChargeThrust(1.65)=257"),
            ("双圈大旋风斩 Whirlwind", "范围大招", "物理", 0.90, 2, "近中距", "双圈360°", "20.0", "强制击倒+击飞540", "PhysicalAttack(156)×WhirlwindHit(0.90)=140/圈×2=281"),
        ],
    ),
    dict(
        name="手脑", cpp="AHandBrainMonster", group="T6主题房领主",
        lv=13, rank="Lord", hp=10800, shield=0, pdef=82, mdef=78, crit=34,
        patk=166, matk=132, speed="125 (100×1.25)", aggro="1400 / 2600 (T6: 3200 / 4800)", exp=1150,
        tclass="Colossal", tmax=1200, tstat="已注册(JSON)",
        mech="全迷宫最高阶主题房领主（仅3s吼叫张口期暴露口部弱点；须走BP_HandBrain_C生成；大体积韧性1,200）：①左右横扫 Sweep=物×0.95(158)；②重拍地面 Slam=物×1.50(249)；③掌印禁锢 Seal=魔×1.40(185+禁锢)；④恐惧嚎叫 Howl=魔×0.50/跳(66×6跳=396+恐惧)；多人联机领主×[1+0.60(N-1)]",
        spawn="【树篱迷宫·T6黑曜日晷中庭】HM_Theme_ObsidianSundial(T6 ×1，严格加载 BP_HandBrain_C，Aggro>=3200/Leash>=4800) + 随机事件伏击(CustomSquadKind=2 ×1) + F6",
        audit="✅ [V16.4防倒挂调伤] 物攻100→166(+66%)、魔攻100→132(+32%)（同步更新HandBrainAudit.cpp）；苍穹+5重拍55血/掌印78血/嚎叫28血/跳",
        traits="僵尸、大体积", promoted=False,
        skills=[
            ("左右横扫 Sweep", "近战普攻", "物理", 0.95, 1, "≤200", "140°横扫", "常规", "击退125+震屏", "PhysicalAttack(166)×SweepDamageMultiplier(0.95)=158"),
            ("重拍地面 Slam", "重击AoE", "物理", 1.50, 1, "≤300", "R300砸地", "6.0", "破冰墙", "PhysicalAttack(166)×SlamDamageMultiplier(1.50)=249"),
            ("掌印禁锢 Seal", "远程控场", "魔法", 1.40, 1, "400~1400", "地上掌印", "特技", "禁锢定身", "MagicAttack(132)×SealDamageMultiplier(1.40)=185"),
            ("恐惧嚎叫 Howl", "范围持续", "魔法", 0.50, 6, "≤900", "R900声波", "30.0", "每0.5s跳1次+恐惧+暴露口弱点", "MagicAttack(132)×HowlTick(0.50)=66/跳（3s 6跳满吃=396）"),
        ],
    ),

    # ── Boss (2) ──
    dict(
        name="负碑刑徒", cpp="ALoadbearerLord", group="王庭默认关底",
        lv=13, rank="Boss", hp=28000, shield=0, pdef=84, mdef=76, crit=36,
        patk=184, matk=138, speed="220 (PursuitSpeed)", aggro="3600 / 5800", exp=560,
        tclass="Colossal", tmax=2000, tstat="已注册(JSON)",
        mech="★已按策划调表升格Boss（HM_Boss荆棘圣泉王庭默认关底；石碑格挡期减伤50%；V16.4在CombatFormulaRuntime::IsMagic注册ULoadbearerPulseDamage修复共鸣冲击波误走物防Bug！）：①P1巨斧斩击=物×1.15(212)；②≤60%解缚掷斧=物×1.45(267)；③P2链碑横扫/直砸=物×1.65(304)；④P2链碑落地冲击波=物×1.25(230+强制击倒)；⑤石碑共鸣冲击波=魔×1.25(173+扣5SAN)；多人联机Boss×[1+0.60(N-1)]",
        spawn="【树篱迷宫·HM_Boss荆棘圣泉王庭】默认常规关底Boss（态A/态B触发；含团灭保东闸与3600/5800脱战防重置）+ F6",
        audit="✅ [V16.4修Bug+调伤] 修复ULoadbearerPulseDamage误走物防Bug；物攻112→184(+64%)、魔攻104→138(+33%)，苍穹+5 P2链碑砸67血/共鸣波28→73血，超越矿洞三巨头",
        traits="类人、大体积", promoted=True,
        skills=[
            ("P1 巨斧斩击/重劈/跳劈", "普攻(P1)", "物理", 1.15, 1, "近中距", "巨斧轨迹", "常规", "石碑护体期减伤50%", "PhysicalAttack(184)×AxeSlash(1.15)=212"),
            ("P1 解缚掷斧 AxeThrow", "转阶段技", "物理", 1.45, 1, "HP≤60%中距", "飞斧弹道", "一次性", "击退+解缚进P2", "PhysicalAttack(184)×AxeThrow(1.45)=267"),
            ("P2 链碑横扫/直砸 StoneSweep", "主力攻击(P2)", "物理", 1.65, 1, "中远链程", "2m巨碑扫砸", "常规", "命中顿帧", "PhysicalAttack(184)×StoneSweep(1.65)=304"),
            ("P2 链碑落地冲击波", "范围控制(P2)", "物理", 1.25, 1, "砸地点", "冲击波AoE", "随直砸", "强制击倒", "PhysicalAttack(184)×StoneShockwave(1.25)=230"),
            ("石碑共鸣冲击波 Resonance", "范围魔法", "魔法", 1.25, 1, "共鸣柱", "扩张光环", "特技", "V16.4修复IsMagic走真魔伤+每环扣5 SAN", "MagicAttack(138)×ResonancePulse(1.25)=173（ULoadbearerPulseDamage真魔伤）"),
        ],
    ),
    dict(
        name="黑暗大祭司", cpp="ADarkHighPriestBoss", group="王庭隐藏关底",
        lv=14, rank="Boss", hp=37000, shield=5920, pdef=72, mdef=84, crit=36,
        patk=172, matk=152, speed="164 (浮空)", aggro="3800 / 5800", exp=800,
        tclass="Caster", tmax=1000, tstat="已注册(JSON)",
        mech="★已按策划调表升格Boss（HM_Boss真结局隐藏终极Boss，由HP 10,400/双攻175圣洁女祭师协战；V16.4修复近爪/重劈传裸UDamageType→UEnemyMeleeDamage以恢复格挡与闪避训练）：①近爪=物×1.00(172)；②重劈=物×1.35(232)；③魔矢=魔×0.95(144)；④圣咏波=魔×1.15(175)；⑤三连荆刺=魔×0.80×3(122×3=365)；⑥三穿透光束=魔×1.25(190)；⑦日蚀终结=魔×0.90×3(137×3=410)；⑧秘法玻璃盾=16%HP(基础5,920盾，不限时，玩家或协战女祭师均可击碎，破盾后冷却28秒)；多人联机Boss×[1+0.60(N-1)]",
        spawn="【树篱迷宫·HM_Boss荆棘圣泉王庭(真结局)】隐藏最终Boss（态C：安抚中庭女祭师+T1安葬幼子触发，强化版圣洁女祭师协战）+ F6",
        audit="✅ [V16.4修Bug+调伤] 修复ChoirContact.cpp近战走UEnemyMeleeDamage；物攻104→172(+65%)、魔攻116→152(+31%)，苍穹+5三光束80血/日蚀3段174血，稳居全游终极压迫",
        traits="类人", promoted=True,
        skills=[
            ("近爪横抓 Rake", "近战普攻", "物理", 1.00, 1, "近身", "右手弧扫", "2.5", "V16.4修复UEnemyMeleeDamage支持格挡/闪避训练", "AttackDamage(172)×1.00=172"),
            ("重劈 Sunder", "近战重击", "物理", 1.35, 1, "近身", "左手重扫", "3.3", "高伤逼退(UEnemyMeleeDamage)", "AttackDamage(172)×1.35=232"),
            ("魔矢 Needle", "远程普攻", "魔法", 0.95, 1, "2220", "1730cm/s弹道", "3.2", "掩体可挡", "MagicAttack(152)×0.95=144"),
            ("圣咏扩散波 Chorus", "范围技能", "魔法", 1.15, 1, "≤1250", "R1250扩散环", "13.0", "贴地扩散可跃/掩体", "MagicAttack(152)×1.15=175"),
            ("三连荆刺 Thorns", "远程连击", "魔法", 0.80, 3, "≤1670", "R128×3柱", "15.0", "三连追点爆刺", "MagicAttack(152)×0.80=122/发（3发满吃=365）"),
            ("三穿透光束 Threads", "远程射线", "魔法", 1.25, 1, "≤1470", "1610cm×3束", "18.0", "扇形三线贯通", "MagicAttack(152)×1.25=190"),
            ("日蚀终结 Eclipse", "终极技能", "魔法", 0.90, 3, "HP≤52% R1380", "2轮8向光束+波", "38.0", "3段独立判定(每段137)", "MagicAttack(152)×0.90=137/段（3段满吃=410）"),
            ("秘法玻璃盾 Ward", "防御护盾", "魔法", 0.00, 0, "HP≤78%", "16%MaxHP护盾", "28.0", "不限时，玩家和协战女祭师均可击碎，破盾后冷却28秒", "生成 0.16×37,000=5,920 秘法玻璃护盾"),
        ],
    ),
]


def rebuild_sheet_09_and_08(wb):
    # 1) Create / rebuild Sheet 09 ('09 树篱迷宫技能与系数明细表') FIRST so we know exact row ranges for Sheet 08 MAX formulas!
    s9_name = "09 树篱迷宫技能与系数明细表"
    if s9_name in wb.sheetnames:
        del wb[s9_name]
    ws9 = wb.create_sheet(title=s9_name)

    ws9.merge_cells("A1:P1")
    ws9["A1"] = "09 树篱迷宫 20 怪全量技能「基础物/魔攻 × 系数」结算与 Lv12 玩家承伤明细表"
    ws9["A1"].font = FONT_TITLE
    ws9["A1"].fill = FILL_TITLE
    ws9["A1"].alignment = ALIGN_LEFT
    ws9.row_dimensions[1].height = 28.0

    ws9.merge_cells("A2:P2")
    ws9["A2"] = (
        "★2026-12-31 V16.4 树篱迷宫防倒挂调伤与 5 处 DamageType 修复（20 怪 97 招 C++ 同步落地，零 Limit 压缩）：所有技能原始伤害严格等于 基础物攻/魔攻 × 招式系数！"
        "修改《08 树篱迷宫怪物全量总表》Q列(基础物攻)/AF列(基础魔攻) 或本表 I列(招式系数) 即可全表实时重算；Lv12 玩家承伤联动《04 玩家与公式基线参考》实装苍穹+5基线（MaxHP=410，总物防210/物减77.8%，总魔防81/魔减57.4%）"
    )
    ws9["A2"].font = FONT_SUBTITLE
    ws9["A2"].fill = FILL_SUBTITLE
    ws9["A2"].alignment = ALIGN_LEFT
    ws9.row_dimensions[2].height = 34.0
    ws9.row_dimensions[3].height = 10.0

    headers9 = [
        "序号", "怪物名称", "C++ 类名", "阶级", "招式 / 技能名称", "技能类型", "伤害属性",
        "对应基础攻击\n(联动08表)", "招式系数\n(Coeff)", "单次原始伤害\n(=基础×系数)", "满吃段/跳数",
        "满吃总原始伤害\n(=单次×段数)", "触发距离 / 冷却\n(cm / s)", "附带控制 / 机制与代码公式",
        "对Lv12玩家实伤\n(满吃结算)", "满吃占Lv12玩家\nHP比例(410)",
    ]
    for ci, text in enumerate(headers9, start=1):
        c = ws9.cell(row=4, column=ci, value=text)
        c.font = FONT_HEADER
        c.fill = FILL_HEADER
        c.alignment = ALIGN_CENTER
        c.border = BORDER_HEADER
    ws9.row_dimensions[4].height = 32.0

    # Map each monster's Sheet 08 row (5..24) -> its Sheet 09 skill row range [first, last]
    skill_ranges = {}
    s9_row = 5
    skill_idx = 0
    for m_idx, m in enumerate(HEDGEMAZE_20):
        m_s8_row = 5 + m_idx
        first_r = s9_row
        for sk in m["skills"]:
            skill_idx += 1
            sk_name, sk_type, sk_elem, coeff, hits, rng, rad, cd, ctrl, formula_note = sk
            zebra = FILL_ZEBRA_ODD if (skill_idx % 2 == 1) else FILL_ZEBRA_EVEN
            is_phys = (sk_elem == "物理")
            base_ref = f"='08 树篱迷宫怪物全量总表'!Q{m_s8_row}" if is_phys else f"='08 树篱迷宫怪物全量总表'!AF{m_s8_row}"
            dr_ref = "'04 玩家与公式基线参考'!$G$22" if is_phys else "'04 玩家与公式基线参考'!$J$22"

            vals9 = {
                1: skill_idx,
                2: m["name"],
                3: m["cpp"],
                4: m["rank"],
                5: sk_name,
                6: sk_type,
                7: sk_elem,
                8: base_ref,
                9: coeff,
                10: f"=ROUND(H{s9_row}*I{s9_row},0)",
                11: hits,
                12: f"=ROUND(H{s9_row}*I{s9_row}*K{s9_row},0)",
                13: f"{rng}｜{rad}｜CD {cd}",
                14: f"{ctrl}；{formula_note}",
                15: f"=ROUND(L{s9_row}*(1-{dr_ref}),0)",
                16: f"=O{s9_row}/'04 玩家与公式基线参考'!$D$22",
            }
            for ci, val in vals9.items():
                c = ws9.cell(row=s9_row, column=ci, value=val)
                c.font = FONT_DATA_BOLD if ci in (2, 5, 9, 10, 12) else FONT_DATA
                c.fill = zebra
                c.border = BORDER_DATA
                if ci in (2, 3, 5, 13, 14):
                    c.alignment = ALIGN_LEFT
                elif ci in (8, 9, 10, 11, 12, 15, 16):
                    c.alignment = ALIGN_RIGHT
                else:
                    c.alignment = ALIGN_CENTER
                if ci in (8, 10, 11, 12, 15):
                    c.number_format = "#,##0"
                elif ci == 9:
                    c.number_format = '0.00"×"'
                elif ci == 16:
                    c.number_format = "0.0%"

            # Semantic fills
            rc = ws9.cell(row=s9_row, column=4)
            rc.fill = FILL_RANK.get(m["rank"], zebra)
            rc.font = FONT_RANK.get(m["rank"], FONT_DATA_BOLD)
            ws9.cell(row=s9_row, column=7).fill = FILL_PHYS if is_phys else FILL_MAG
            ws9.cell(row=s9_row, column=9).fill = FILL_UPDATED

            # Highlight very high full-eat burst (>45% Lv12 HP under real ArcaneTemplar+5 armor)
            est_full = (m["patk"] if is_phys else m["matk"]) * coeff * hits
            est_mit = est_full * (1.0 - (0.778 if is_phys else 0.574))
            if est_mit / 410.0 >= 0.45:
                ws9.cell(row=s9_row, column=15).fill = FILL_WARN_HIGH
                ws9.cell(row=s9_row, column=16).fill = FILL_WARN_HIGH

            ws9.row_dimensions[s9_row].height = estimate_row_height([
                (vals9[13], 24.0),
                (vals9[14], 46.0),
            ], min_height=28.0, line_pt=14.8, pad_pt=10.0)
            s9_row += 1
        skill_ranges[m["cpp"]] = (first_r, s9_row - 1)

    widths9 = {
        "A": 6.0, "B": 21.0, "C": 25.0, "D": 10.0, "E": 24.0, "F": 12.0, "G": 9.0,
        "H": 13.0, "I": 11.0, "J": 13.0, "K": 10.0, "L": 14.0, "M": 26.0, "N": 48.0,
        "O": 14.0, "P": 14.0,
    }
    for col, w in widths9.items():
        ws9.column_dimensions[col].width = w
    ws9.freeze_panes = "E5"
    ws9.auto_filter.ref = f"A4:P{s9_row - 1}"

    # 2) Rebuild Sheet 08 ('08 树篱迷宫怪物全量总表') matching Sheet 01 A..AE + AF(基础魔攻)
    ws = wb["08 树篱迷宫怪物全量总表"]
    for rng in list(ws.merged_cells.ranges):
        ws.unmerge_cells(str(rng))
    if ws.max_row >= 5:
        ws.delete_rows(5, ws.max_row - 4)

    ws.merge_cells("A1:AF1")
    ws["A1"] = "08 树篱迷宫（HedgeMaze 异位面）全部怪物数值全量总表（+50%~100% 矿洞梯度 · 基础攻×系数版）"
    ws["A1"].font = FONT_TITLE
    ws["A1"].fill = FILL_TITLE
    ws["A1"].alignment = ALIGN_LEFT
    ws.row_dimensions[1].height = 28.0

    ws.merge_cells("A2:AF2")
    ws["A2"] = (
        "★2026-12-31 V16.4 树篱迷宫防倒挂调伤与 5 处 DamageType Bug 修复落地 C++（20 单位：4 Normal + 14 Lord + 2 Boss）：① 修复溺亡修女(4招水魔法)/赤角飞蛾(翼风+催眠)/钟尾棘蟒(共鸣咆哮)/负碑刑徒(石碑共鸣波)误走物理防的重大倒挂及黑暗大祭司近战未挂UEnemyMeleeDamage；② 针对真实中期防具(苍穹+5 Def 210/Mdef 81、骑士+5 Def 256)将物理基攻上调+57%~+67%、魔法基攻上调+25%~+36%（枯枝霰弹同步回调弹丸系数防贴脸秒人），全梯度严格超越矿洞！全怪联机按活跃人数权威缩放：单机 1.0×，多人领主/Boss 1+0.60×(N-1)，普通/精英 1+0.25×(N-1)。"
    )
    ws["A2"].font = FONT_SUBTITLE
    ws["A2"].fill = FILL_SUBTITLE
    ws["A2"].alignment = ALIGN_LEFT
    ws.row_dimensions[2].height = 34.0
    ws.row_dimensions[3].height = 12.0

    headers8 = [
        "序号", "中文名称", "C++ 类名", "定位分组", "等级\n(Lv)", "阶级\n(Rank)",
        "最大生命\n(HP)", "护盾/水盾\n耐久", "物理防御\n(Def)", "魔法防御\n(Mdef)", "暴击抗性\n(CritRes)",
        "物理减伤\n率", "魔法减伤\n率", "物理等效HP\n(Phys EHP)", "魔法等效HP\n(Magic EHP)", "含盾物理\nEHP",
        "基础物攻\n(PhysATK)", "满吃最高\n爆发(联动09)", "移速\n(走/跑 cm/s)", "仇恨/脱战\n半径(cm)",
        "基础经验\n(BaseExp)", "阶级经验\n乘区", "实得经验\n(全局1/5)", "韧性类别", "运行时\n韧性条上限",
        "韧性表\n注册状态", "特殊防御 / 弱点 / 机制与系数摘要",
        "树篱迷宫刷新定位与配置", "V16 重构落地审计标注", "实得灵魂\n(经验÷2)", "词条标签",
        "基础魔攻\n(MagATK)",
    ]
    for ci, text in enumerate(headers8, start=1):
        c = ws.cell(row=4, column=ci, value=text)
        c.font = FONT_HEADER
        c.fill = FILL_HEADER
        c.alignment = ALIGN_CENTER
        c.border = BORDER_HEADER
    ws.row_dimensions[4].height = 32.0

    start_row = 5
    for idx, d in enumerate(HEDGEMAZE_20):
        r = start_row + idx
        zebra = FILL_ZEBRA_ODD if (idx % 2 == 0) else FILL_ZEBRA_EVEN
        s9_a, s9_b = skill_ranges[d["cpp"]]

        vals = {
            1: idx + 1,
            2: d["name"],
            3: d["cpp"],
            4: d["group"],
            5: d["lv"],
            6: d["rank"],
            7: d["hp"],
            8: d["shield"],
            9: d["pdef"],
            10: d["mdef"],
            11: d["crit"],
            12: f"=I{r}/(I{r}+60)",
            13: f"=J{r}/(J{r}+60)",
            14: f"=ROUND(G{r}/(1-L{r}),0)",
            15: f"=ROUND(G{r}/(1-M{r}),0)",
            16: f"=ROUND((G{r}+H{r})/(1-L{r}),0)",
            17: d["patk"],
            18: f"=MAX('{s9_name}'!L{s9_a}:L{s9_b})",
            19: d["speed"],
            20: d["aggro"],
            21: d["exp"],
            22: f'=IF(F{r}="Boss",20,IF(F{r}="Lord",4,IF(F{r}="Elite",2,1)))',
            23: f"=IF(U{r}<=0,0,MAX(1,INT(U{r}*V{r}/5)))",
            24: d["tclass"],
            25: d["tmax"],
            26: d["tstat"],
            27: d["mech"],
            28: d["spawn"],
            29: d["audit"],
            30: f"=INT(W{r}/2)",
            31: d["traits"],
            32: d["matk"],
        }

        for ci, val in vals.items():
            c = ws.cell(row=r, column=ci, value=val)
            c.font = FONT_DATA_BOLD if ci in (2, 6, 7, 17, 32) else FONT_DATA
            c.fill = zebra
            c.border = BORDER_DATA
            if ci in (2, 3, 27, 28, 29, 31):
                c.alignment = ALIGN_LEFT
            elif ci in (7, 8, 9, 10, 11, 14, 15, 16, 17, 18, 21, 23, 25, 30, 32):
                c.alignment = ALIGN_RIGHT
            else:
                c.alignment = ALIGN_CENTER
            if ci in (7, 8, 9, 10, 11, 14, 15, 16, 17, 18, 21, 22, 23, 25, 30, 32):
                c.number_format = "#,##0"
            elif ci in (12, 13):
                c.number_format = "0.0%"

        # Highlight updated core tuning columns & promoted ranks cleanly (matching Sheet 01)
        rc = ws.cell(row=r, column=6)
        rc.fill = FILL_RANK.get(d["rank"], zebra)
        rc.font = FONT_RANK.get(d["rank"], FONT_DATA_BOLD)
        for ci in (7, 9, 10, 17, 21, 32):
            ws.cell(row=r, column=ci).fill = FILL_UPDATED
        if d["promoted"]:
            ws.cell(row=r, column=2).fill = FILL_AUDIT_WARN
        ws.cell(row=r, column=29).fill = FILL_AUDIT_OK

        ws.row_dimensions[r].height = estimate_row_height([
            (d["mech"], 54.0),
            (d["spawn"], 36.0),
            (d["audit"], 44.0),
            (d["speed"], 18.0),
            (d["aggro"], 18.0),
        ], min_height=54.0, line_pt=15.2, pad_pt=14.0)

    end_row = start_row + len(HEDGEMAZE_20) - 1  # Row 24
    sum_row = end_row + 1  # Row 25

    sum_vals = {
        1: "汇总",
        2: f'=COUNTA(B{start_row}:B{end_row})&" 个单位"',
        3: "树篱迷宫 20 怪均值/极值",
        4: "全表均值→",
        5: f"=AVERAGE(E{start_row}:E{end_row})",
        6: f'=COUNTIF(F{start_row}:F{end_row},"Normal")&"N/"&COUNTIF(F{start_row}:F{end_row},"Elite")&"E/"&COUNTIF(F{start_row}:F{end_row},"Lord")&"L/"&COUNTIF(F{start_row}:F{end_row},"Boss")&"B"',
        7: f"=AVERAGE(G{start_row}:G{end_row})",
        8: f"=MAX(H{start_row}:H{end_row})",
        9: f"=AVERAGE(I{start_row}:I{end_row})",
        10: f"=AVERAGE(J{start_row}:J{end_row})",
        11: f"=AVERAGE(K{start_row}:K{end_row})",
        12: f"=AVERAGE(L{start_row}:L{end_row})",
        13: f"=AVERAGE(M{start_row}:M{end_row})",
        14: f"=MAX(N{start_row}:N{end_row})",
        15: f"=MAX(O{start_row}:O{end_row})",
        16: f"=MAX(P{start_row}:P{end_row})",
        17: f"=MAX(Q{start_row}:Q{end_row})",
        18: f"=MAX(R{start_row}:R{end_row})",
        19: "",
        20: "",
        21: f"=AVERAGE(U{start_row}:U{end_row})",
        22: "",
        23: f"=MAX(W{start_row}:W{end_row})",
        24: "",
        25: "",
        26: f'=COUNTIF(Z{start_row}:Z{end_row},"*缺失*")&" 个缺失"',
        27: "注：N/O/P/Q/R/W/AD/AF 为全表最大值（V16.3 全覆盖平衡定稿：20 单位 = 4N / 0E / 14L / 2B；黄底名称 = 升格阶级怪物；绿底数值 = 已写 C++ 单人基线，多人按领主/Boss +60%/人、普通/精英 +25%/人缩放；各技能明细与系数见 Sheet 09）",
        30: f"=MAX(AD{start_row}:AD{end_row})",
        31: f'=COUNTA(AE{start_row}:AE{end_row})&" 有词条"',
        32: f"=MAX(AF{start_row}:AF{end_row})",
    }
    ws.merge_cells(start_row=sum_row, start_column=27, end_row=sum_row, end_column=29)
    for ci in range(1, 33):
        c = ws.cell(row=sum_row, column=ci)
        if ci in sum_vals:
            c.value = sum_vals[ci]
        c.font = FONT_SUMMARY
        c.fill = FILL_SUMMARY
        c.border = BORDER_SUMMARY
        if ci in (3, 27):
            c.alignment = ALIGN_LEFT
        elif ci in (7, 8, 9, 10, 11, 14, 15, 16, 17, 18, 21, 23, 30, 32):
            c.alignment = ALIGN_RIGHT
        else:
            c.alignment = ALIGN_CENTER
        if ci == 5:
            c.number_format = "0.0"
        elif ci in (12, 13):
            c.number_format = "0.0%"
        elif ci in (7, 8, 9, 10, 11, 14, 15, 16, 17, 18, 21, 23, 30, 32):
            c.number_format = "#,##0"
    ws.row_dimensions[sum_row].height = 40.0

    note_rows = [
        (
            sum_row + 2, FILL_NOTE_TITLE, FONT_NOTE_TITLE, 46.0,
            "【V16.4 树篱迷宫防倒挂伤害与同档梯度（2026-12-31）】① Normal Lv8(3)：HP 620–680 / 物攻70–72 / 魔攻54–62；召唤魔眼 Lv12 HP 900 / 魔攻60；② 双领主房 Lv10(T7 剪刀+霰弹 / T8×2 飞蛾)：物攻122–130 / 魔攻108（霰弹弹丸系数0.16/0.125封顶2.5×/3.8×防贴脸秒杀）；③ 单挑 Lord Lv11(3)：物攻130–140 / 魔攻114（圣母真结局协战同步双攻175）；④ 单挑 Lord Lv12(7)：物攻144–156 / 魔攻118–124；⑤ T6手脑 Lv13：物攻166 / 魔攻132；⑥ 关底 Boss：负碑刑徒 28,000 HP 物184/魔138、黑暗大祭司 37,000(+5,920盾) 物172/魔152。同步修复 4 怪 8 招法术误走物防 Bug（溺亡修女/赤角飞蛾/钟尾棘蟒/负碑刑徒）及黑暗大祭司近战 DamageType。",
        ),
        (
            sum_row + 3, FILL_NOTE_BODY, FONT_NOTE_BODY, 46.0,
            f"【攻击伤害架构重构说明（零 MonsterDamageBalance::Limit 压缩）】已将 20 只树篱迷宫怪物的全部 {skill_idx} 项攻击分段（普攻、连击、725 12/24颗弹丸散布、突进、射线、弹道、范围冲击、护盾反爆、亡语脓池、持续领域）统一重构为「PhysicalAttack × 物理招式系数」或「MagicAttack × 魔法招式系数」；后续在 C++ / 蓝图只需调基础物攻/魔攻或单招系数即可精确可控地调参（详见《09 树篱迷宫技能与系数明细表》）。同步根治历史缺陷：① 黑暗大祭司在 MonsterTraits.cpp 独立注册为纯「类人」，不再误吃圣光；② 手脑补齐「大体积」词条（韧性 600→1,200）；③ 碑影圣母补齐 Lord 级双防（14/6→54/76）；④ 溺亡修女/钟尾棘蟒/千唇聆渊者经验回归 800–832 区间。",
        ),
    ]
    for r, fl, fn, ht, text in note_rows:
        ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=32)
        c = ws.cell(row=r, column=1, value=text)
        c.fill = fl
        c.font = fn
        c.alignment = ALIGN_LEFT
        ws.row_dimensions[r].height = ht

    widths8 = {
        "A": 6.0, "B": 22.0, "C": 26.0, "D": 14.0, "E": 7.0, "F": 11.0,
        "G": 10.5, "H": 11.5, "I": 9.5, "J": 10.5, "K": 10.0,
        "L": 10.0, "M": 10.0, "N": 12.0, "O": 12.5, "P": 12.0,
        "Q": 11.0, "R": 12.0, "S": 18.0, "T": 18.0,
        "U": 10.0, "V": 9.0, "W": 12.0, "X": 10.0, "Y": 11.0,
        "Z": 17.0, "AA": 54.0, "AB": 36.0, "AC": 44.0, "AD": 12.0, "AE": 18.0,
        "AF": 11.0,
    }
    for col, w in widths8.items():
        ws.column_dimensions[col].width = w
    ws.freeze_panes = "E5"
    ws.auto_filter.ref = f"A4:AF{sum_row}"


def sync_sheet_07(wb):
    ws = wb["07 全游戏怪物同档属性总览"]
    existing = []
    for r in range(5, ws.max_row + 1):
        name = ws.cell(row=r, column=2).value
        cpp = ws.cell(row=r, column=3).value
        if not name or not cpp:
            continue
        existing.append(dict(
            name=name, cpp=cpp,
            area=ws.cell(row=r, column=4).value or "",
            rank=ws.cell(row=r, column=5).value or "Normal",
            lv=ws.cell(row=r, column=6).value or 1,
            old_hp=ws.cell(row=r, column=7).value or 0,
            new_hp=ws.cell(row=r, column=8).value or 0,
            shield=ws.cell(row=r, column=9).value or 0,
            old_def=ws.cell(row=r, column=10).value or 0,
            new_def=ws.cell(row=r, column=11).value or 0,
            new_mdef=ws.cell(row=r, column=12).value or 0,
            new_atk=ws.cell(row=r, column=15).value or 0,
            old_exp=ws.cell(row=r, column=16).value or 0,
            new_exp=ws.cell(row=r, column=17).value or 0,
            tmax=ws.cell(row=r, column=20).value or 0,
            note=ws.cell(row=r, column=21).value or "",
            traits=ws.cell(row=r, column=22).value or "",
        ))

    by_cpp = {row["cpp"]: row for row in existing}

    # Relabel the 6 monsters removed from HedgeMaze back to Hills/Legacy
    removed_relabel = {
        "AFleshHandMinion": "野外/丘陵",
        "AInfectedDogMonster": "野外/据点",
        "APoisonMaggotMonster": "野外/丘陵",
        "AMutant3": "野外/设施",
        "AWitchRebuiltMonster": "野外/丘陵",
        "AFleshHandMonster": "野外/丘陵",
    }
    for cpp, area in removed_relabel.items():
        if cpp in by_cpp:
            by_cpp[cpp]["area"] = area

    area_map = {
        "AFatZombie": "树篱迷宫",
        "ALanternHuskMonster": "树篱迷宫",
        "ACandleHuskMonster": "树篱迷宫",
        "ARootseerSummonedEye": "树篱迷宫召唤",
        "ABriarHoodMonster": "树篱迷宫T7",
        "ABriarHoodShotgunMonster": "树篱迷宫T7",
        "ACrimsonAntlerMoth": "树篱迷宫T8",
        "AChestSerpentElite": "树篱迷宫",
        "AShadowWidowLord": "树篱迷宫中庭",
        "AEyelessWatcherMonster": "树篱迷宫事件",
        "AChainWatcherMonster": "树篱迷宫T1",
        "ADrownedNunLord": "树篱迷宫T3",
        "ABelltailSerpentLord": "树篱迷宫T4",
        "ASteleCantorLord": "树篱迷宫T5",
        "ARootseerLordMonster": "树篱迷宫隐藏",
        "AAshenHornbearerLord": "树篱迷宫T2",
        "APriestessGuardLord": "树篱迷宫密室",
        "AHandBrainMonster": "树篱迷宫T6",
        "ALoadbearerLord": "树篱迷宫关底",
        "ADarkHighPriestBoss": "树篱迷宫隐藏",
    }

    for m in HEDGEMAZE_20:
        cpp = m["cpp"]
        if cpp not in by_cpp:
            new_row = dict(
                name=m["name"], cpp=cpp,
                area=area_map.get(cpp, "树篱迷宫"),
                rank=m["rank"], lv=m["lv"],
                old_hp=0, new_hp=m["hp"], shield=m["shield"],
                old_def=0, new_def=m["pdef"], new_mdef=m["mdef"],
                new_atk=max(m["patk"], m["matk"]),
                old_exp=0, new_exp=m["exp"], tmax=m["tmax"],
                note="", traits=m["traits"],
            )
            existing.append(new_row)
            by_cpp[cpp] = new_row
        row = by_cpp[cpp]
        row["name"] = m["name"]
        row["area"] = area_map.get(cpp, "树篱迷宫")
        row["rank"] = m["rank"]
        row["lv"] = m["lv"]
        row["new_hp"] = m["hp"]
        row["shield"] = m["shield"]
        row["new_def"] = m["pdef"]
        row["new_mdef"] = m["mdef"]
        row["new_atk"] = max(m["patk"], m["matk"])
        row["new_exp"] = m["exp"]
        row["tmax"] = m["tmax"]
        row["traits"] = m["traits"]
        row["note"] = f"★V16.4(树篱防倒挂调伤+5处DamageType修复)：物攻{m['patk']}/魔攻{m['matk']}，联机+60%/+25%每人，详参Sheet 08/09"

    rank_order = {"Normal": 0, "Elite": 1, "Lord": 2, "Boss": 3}
    existing.sort(key=lambda x: (rank_order.get(x["rank"], 9), x["lv"], x["new_hp"], x["name"]))

    ws["A1"] = f"07 全游戏 {len(existing)} 个怪物同档次属性拉齐前后总览（树篱迷宫 20 怪 V16.4 防倒挂调伤 / 矿洞 / 废弃设施 / 野外全覆盖；2026-12-31）"
    ws["A2"] = (
        f"★2026-12-31 V16.4 全游戏 {len(existing)} 怪同档总览：树篱迷宫全 20 怪已完成防倒挂伤害重标定（物攻+57%~67%、魔攻+25%~36%）并修复 4 怪 8 招法术误走物防 Bug，"
        "全线与 Sheet 08/09 及 C++ 源码 100% 同步；多人联机全怪按领主/Boss +60%/人、普通/精英 +25%/人缩放！"
    )
    if ws.max_row >= 5:
        ws.delete_rows(5, ws.max_row - 4)

    hm_set = {m["cpp"] for m in HEDGEMAZE_20}
    for idx, d in enumerate(existing):
        r = 5 + idx
        zebra = FILL_ZEBRA_ODD if (idx % 2 == 0) else FILL_ZEBRA_EVEN
        vals = {
            1: idx + 1, 2: d["name"], 3: d["cpp"], 4: d["area"], 5: d["rank"], 6: d["lv"],
            7: d["old_hp"], 8: d["new_hp"], 9: d["shield"], 10: d["old_def"], 11: d["new_def"], 12: d["new_mdef"],
            13: f"=ROUND((H{r}+I{r})*(1+K{r}/60),0)",
            14: f"=ROUND((H{r}+I{r})*(1+L{r}/60),0)",
            15: d["new_atk"], 16: d["old_exp"], 17: d["new_exp"],
            18: f'=IF(Q{r}<=0,0,MAX(1,INT(Q{r}*IF(E{r}="Boss",20,IF(E{r}="Lord",4,IF(E{r}="Elite",2,1)))/5)))',
            19: f"=INT(R{r}/2)",
            20: d["tmax"], 21: d["note"], 22: d["traits"],
        }
        for ci, val in vals.items():
            c = ws.cell(row=r, column=ci, value=val)
            c.font = FONT_DATA_BOLD if ci in (2, 5) else FONT_DATA
            c.fill = zebra
            c.border = BORDER_DATA
            if ci in (2, 3, 21, 22):
                c.alignment = ALIGN_LEFT
            elif ci in (7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20):
                c.alignment = ALIGN_RIGHT
            else:
                c.alignment = ALIGN_CENTER
            if ci in (7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20):
                c.number_format = "#,##0"
        rc = ws.cell(row=r, column=5)
        rc.fill = FILL_RANK.get(d["rank"], zebra)
        rc.font = FONT_RANK.get(d["rank"], FONT_DATA_BOLD)
        if d["cpp"] in hm_set:
            for ci in (8, 11, 12, 15, 17, 21):
                ws.cell(row=r, column=ci).fill = FILL_UPDATED
        ws.row_dimensions[r].height = estimate_row_height([(d["note"], 52.0)], min_height=28.0, line_pt=15.0, pad_pt=10.0)

    ws.auto_filter.ref = f"A4:V{4 + len(existing)}"


def sync_sheet_04_real_armor(wb):
    """Calibrate Sheet 04 Lv12/15/20 player armor rows to actual items.json mid/late armor sets
    (keeping Lv8 row 20 untouched for Mine Dungeon Sheet 02!) so Sheet 09 displays realistic mitigation."""
    ws4 = wb["04 玩家与公式基线参考"]
    ws4["E22"] = 181  # Lv12 苍穹秘典套+5 护甲物防 (总物防 29+181=210, 减伤77.8%)
    ws4["H22"] = 53   # Lv12 苍穹秘典套+5 护甲魔防 (总魔防 28+53=81, 减伤57.4%)
    ws4["E23"] = 283  # Lv15 苍穹秘典套+10 护甲物防 (总物防 35+283=318, 减伤84.1%)
    ws4["H23"] = 92   # Lv15 苍穹秘典套+10 护甲魔防 (总魔防 33+92=125, 减伤67.6%)
    ws4["E24"] = 316  # Lv20 密陵守卫套+10 护甲物防
    ws4["H24"] = 65   # Lv20 密陵守卫套+10 护甲魔防
    ws4["A25"] = (
        "★ Lv8 行（MaxHP=330，总物防47/魔防38）作为《02 矿洞技能》早期参考；"
        "Lv12 行已按 items.json 实装防具校准为「苍穹秘典套+5」（MaxHP=410，总物防210/减伤77.8%，总魔防81/减伤57.4%）供《09 树篱迷宫技能》实时联动！"
    )


def main():
    wb = openpyxl.load_workbook(SRC_XLSX)
    sync_sheet_04_real_armor(wb)
    rebuild_sheet_09_and_08(wb)
    sync_sheet_07(wb)
    wb.calculation.calcMode = "auto"
    wb.calculation.fullCalcOnLoad = True
    wb.save(OUT_XLSX)
    print(f"SAVED_OK: {OUT_XLSX}")
    print(
        f"Sheets={len(wb.sheetnames)} | "
        f"08 rows={wb['08 树篱迷宫怪物全量总表'].max_row} | "
        f"09 rows={wb['09 树篱迷宫技能与系数明细表'].max_row} | "
        f"07 rows={wb['07 全游戏怪物同档属性总览'].max_row}"
    )


if __name__ == "__main__":
    main()
