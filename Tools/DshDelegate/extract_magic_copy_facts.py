#!/usr/bin/env python3
"""Read-only ground-truth fact extractor for DSH Magic Skill Copy Standardization (magic_copy_standardize_r1).

Extracts:
  1. All 17 magic skills from Content/ColdSteelData/skills.json (params + current description)
  2. All 121 magic specialization nodes from Content/ColdSteelData/skill-tree.json (effect + text + exclusive partner)
  3. All magic-related status effects from Content/ColdSteelData/status_effects.json
  4. All 17 magic skills' current 3-paragraph Note(...) strings + exact printf specifier signatures
     from Source/FPSGAME/UI/ColdSteelSkillPageLayout.cpp
  5. Verified C++ Phase 1 + Phase 2 runtime ground-truth mechanics, guardrails, caps, ICDs, and formulas
     so DeepSeek never guesses C++ behavior.

Outputs:
  <out_dir>/magic_copy_facts.json
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

PROJECT = Path("D:/FPS3D/FPSGAME")
CONTENT = PROJECT / "Content/ColdSteelData"
LAYOUT_CPP = PROJECT / "Source/FPSGAME/UI/ColdSteelSkillPageLayout.cpp"

MAGIC_SKILLS = [
    "fireball", "fireTornado", "meteor", "flameArmor", "dragonBreath",
    "iceSpike", "iceWall", "iceArmor", "blizzard", "absoluteZero",
    "lightningStrike", "stormDomain", "thunderLance", "lightningHaste", "thunderJudgment",
    "holyLight", "sanctuaryDomain",
]

MAGIC_STATUS_TYPES = [
    "burn",
    "chill",
    "frozen",
    "electrified",
    "flameArmor",
    "iceArmor",
    "iceWallCover",
    "frostBastion",
    "thunderJudgmentWard",
    "thunderJudgmentResonance",
    "holyRenewal",
    "holyWard",
    "holyAegis",
    "sanctuaryDomain",
    "fireVulnerability",
]

PRINTF_RE = re.compile(r"%(?:%|[+\-#0 ]*\d*(?:\.\d+)?[dfsux])")


def extract_printf_specifiers(text: str) -> list[str]:
    """Return ordered non-escaped printf specifiers (ignoring literal %%)."""
    return [m.group(0) for m in PRINTF_RE.finditer(text) if m.group(0) != "%%"]


def extract_cpp_layout_notes(cpp_text: str) -> dict[str, list[dict[str, Any]]]:
    """Extract Note(...) string literals and exact printf specifiers per magic skill in ColdSteelSkillPageLayout.cpp."""
    lines = cpp_text.splitlines()

    # Map skill block line ranges by scanning if/else if anchors in ColdSteelSkillPageLayout.cpp
    anchors: list[tuple[int, str]] = []
    for idx, line in enumerate(lines, start=1):
        s = line.strip()
        if s.startswith("if(SelectedSkill==TEXT(\"fireball\"))"):
            anchors.append((idx, "fireball"))
        elif s.startswith("else if(SelectedSkill==TEXT(\"fireTornado\"))"):
            anchors.append((idx, "fireTornado"))
        elif s.startswith("else if(SelectedSkill==TEXT(\"blizzard\"))"):
            anchors.append((idx, "blizzard"))
        elif s.startswith("else if(SelectedSkill==TEXT(\"absoluteZero\"))"):
            anchors.append((idx, "absoluteZero"))
        elif s.startswith("else if(SelectedSkill==TEXT(\"thunderJudgment\"))"):
            anchors.append((idx, "thunderJudgment"))
        elif s.startswith("else if(SelectedSkill==TEXT(\"iceWall\"))"):
            anchors.append((idx, "iceWall"))
        elif s.startswith("else if(SelectedSkill==TEXT(\"iceSpike\"))"):
            anchors.append((idx, "iceSpike"))
        elif s.startswith("else if(SelectedSkill==TEXT(\"lightningHaste\"))"):
            anchors.append((idx, "lightningHaste"))
        elif s.startswith("else if(SelectedSkill==TEXT(\"iceArmor\"))"):
            anchors.append((idx, "iceArmor"))
        elif s.startswith("else if(SelectedSkill==TEXT(\"dragonBreath\"))"):
            anchors.append((idx, "dragonBreath"))
        elif s.startswith("else if(FireMagic::IsSkill(SelectedSkill))"):
            anchors.append((idx, "fireMagic_meteor_flameArmor"))
        elif s.startswith("else if(SelectedSkill==TEXT(\"sanctuaryDomain\"))"):
            anchors.append((idx, "sanctuaryDomain"))
        elif s.startswith("else if(SelectedSkill==TEXT(\"holyLight\"))"):
            anchors.append((idx, "holyLight"))
        elif s.startswith("else if(ElectricMagic::IsSkill(SelectedSkill))"):
            anchors.append((idx, "electricMagic_stormDomain_thunderLance"))
        elif s.startswith("else if(SelectedSkill==TEXT(\"lightningStrike\"))"):
            anchors.append((idx, "lightningStrike"))
        elif s.startswith("else if(SelectedSkill==TEXT(\"criticalStrike\"))"):
            anchors.append((idx, "__END__"))

    text_lit_re = re.compile(r'TEXT\("((?:[^"\\]|\\.)*)"\)')
    result: dict[str, list[dict[str, Any]]] = {}
    for i in range(len(anchors) - 1):
        start_ln, key = anchors[i]
        end_ln, _ = anchors[i + 1]
        if key == "__END__":
            continue
        block_notes: list[dict[str, Any]] = []
        block = "\n".join(lines[start_ln - 1 : end_ln - 1])
        # Find each Note(...) statement block
        pos = 0
        note_idx = 0
        while True:
            m = block.find("Note(", pos)
            if m < 0:
                break
            # Find end of statement (];)
            end_stmt = block.find("];", m)
            if end_stmt < 0:
                break
            stmt = block[m : end_stmt]
            lits = [lit.replace('\\"', '"') for lit in text_lit_re.findall(stmt)]
            is_printf = "FString::Printf(" in stmt
            # For ternary blocks (meteor/flameArmor, stormDomain/thunderLance), 2 literals appear inside one Note()
            if key == "fireMagic_meteor_flameArmor":
                if len(lits) == 2 and not is_printf:
                    result.setdefault("meteor", []).append({
                        "note_index": len(result.get("meteor", [])),
                        "line_hint": start_ln + block[:m].count("\n"),
                        "is_printf": False,
                        "printf_specifiers": [],
                        "current_text": lits[0],
                    })
                    result.setdefault("flameArmor", []).append({
                        "note_index": len(result.get("flameArmor", [])),
                        "line_hint": start_ln + block[:m].count("\n"),
                        "is_printf": False,
                        "printf_specifiers": [],
                        "current_text": lits[1],
                    })
                elif len(lits) == 1 and is_printf:
                    result.setdefault("meteor", []).append({
                        "note_index": len(result.get("meteor", [])),
                        "line_hint": start_ln + block[:m].count("\n"),
                        "is_printf": True,
                        "printf_specifiers": extract_printf_specifiers(lits[0]),
                        "current_text": lits[0],
                    })
            elif key == "electricMagic_stormDomain_thunderLance":
                if len(lits) == 2 and not is_printf:
                    result.setdefault("stormDomain", []).append({
                        "note_index": len(result.get("stormDomain", [])),
                        "line_hint": start_ln + block[:m].count("\n"),
                        "is_printf": False,
                        "printf_specifiers": [],
                        "current_text": lits[0],
                    })
                    result.setdefault("thunderLance", []).append({
                        "note_index": len(result.get("thunderLance", [])),
                        "line_hint": start_ln + block[:m].count("\n"),
                        "is_printf": False,
                        "printf_specifiers": [],
                        "current_text": lits[1],
                    })
                elif len(lits) == 1 and is_printf:
                    for shared_sid in ("stormDomain", "thunderLance"):
                        result.setdefault(shared_sid, []).append({
                            "note_index": len(result.get(shared_sid, [])),
                            "line_hint": start_ln + block[:m].count("\n"),
                            "is_printf": True,
                            "shared_printf_group": "electricMagic_formula",
                            "printf_specifiers": extract_printf_specifiers(lits[0]),
                            "current_text": lits[0],
                        })
            else:
                if lits:
                    block_notes.append({
                        "note_index": note_idx,
                        "line_hint": start_ln + block[:m].count("\n"),
                        "is_printf": is_printf,
                        "printf_specifiers": extract_printf_specifiers(lits[0]) if is_printf else [],
                        "current_text": lits[0],
                    })
                    note_idx += 1
            pos = end_stmt + 2
        if block_notes:
            result[key] = block_notes
    return result


CPP_GROUND_TRUTH: dict[str, dict[str, Any]] = {
    "GLOBAL_RULES": {
        "cooldown_floor": "全部魔法基础冷却经法杖、套装与符文叠减后，统一不低于基础冷却的 20%（ColdSteelSpellCrafting::ApplyCooldownMultipliers）。",
        "mana_floor": "专精蓝耗减免统一不低于对应等级基础蓝耗的 20%（ColdSteelSpellCrafting::ApplySpecManaDiscount）。",
        "aura_uptime_cap": "全部光环/领域/增益魔法（flameArmor、iceArmor、lightningHaste、stormDomain、sanctuaryDomain）强制冷却 >= 持续时间 / 0.85（占空比上限 85%）。",
        "status_caps": {
            "burn": "玩家施加的灼伤最多叠加 12 层（满层替换剩余时间最短的层），每 0.5 s 结算一次。",
            "chill": "所有来源共用寒冷层数，每层移速-5%，最长持续时间上限 15 s；满 20 层冻结并消耗 10 层。",
            "electrified": "感电最长持续时间上限 15 s；满 5 层触发过载（1.2 s 眩晕 + 225 cm 范围电弧爆发并清层）。",
        },
        "toughness_fix": "全部魔法专精附加削韧均走叠加参数（arg4），在基础韧性伤害上额外叠加。",
    },
    "fireball": {
        "requires_staff": False,
        "key_facts": [
            "徒手与持杖均可施放；凝聚悬浮最长 30 s，二次按键发射，冷却在火球命中/消散结束后启动。",
            "直击要害必暴，直击无距离衰减；爆炸伤害从中心 100% 衰减至边缘 50%，掩体阻挡。",
            "冷却受全魔法统一 20% 下限约束（不再是旧文案所写“常规减冷却最低 8.0 秒”）。",
        ],
    },
    "fireTornado": {
        "requires_staff": True,
        "key_facts": [
            "仅装备法杖可施放；凝聚悬浮最长 30 s，长按快捷键或持杖左键预览当前水平面直线推进走廊，松手发射。",
            "持续时间已解耦为随等级线性成长 3.0～6.0 s（不受法杖射程或推进速度拉长），每 0.4 s 造成火焰魔法伤害。",
            "不受断崖与高低落差中断；遇到实墙、己方冰墙等实体障碍时在接触位置原地旋转燃烧直至完整时长结束（冰墙碎裂后可继续推进）。",
            "未发射前切走法杖、取消或到期全额退还魔法并清除冷却；场上最多同时存在 3 道。",
        ],
    },
    "meteor": {
        "requires_staff": True,
        "key_facts": [
            "仅装备法杖可施放；长按快捷键或左键预览地面落点，陨星自 13.2 m 高空斜切坠落，穿过屋顶与掩体，撞击后留存熔火每 0.5 s 灼烧一次。",
            "爆炸伤害从中心 100% 衰减至边缘 50%，施加眩晕与灼烧；专精可解锁破韧火焰易伤、熔岩泥沼减速叠灼、急坠回涌与核心「星陨连雨」。",
        ],
    },
    "flameArmor": {
        "requires_staff": False,
        "key_facts": [
            "无需法杖；开启后为非魔法武器攻击（近战/枪械等）附加火焰魔法伤害，脚边光环每 0.5 s 灼烧附近敌人；不增加防御值。",
            "武器火焰附伤设有单目标 0.55 s 内置冷却（防止多弹片霰弹单发重复触发）；法术与附伤不递归触发。",
            "基础冷却受 85% 最大占空比护栏约束（Cooldown >= Duration / 0.85）；专精「炽焰刃锋」灼烧倍率为 0.35× / 0.40× / 0.45× 魔攻。",
        ],
    },
    "dragonBreath": {
        "requires_staff": True,
        "key_facts": [
            "仅装备法杖可施放；向前方 90° 扇形持续喷吐烈焰，每 0.5 s 结算一次伤害，持续期间可转向；实墙与完整楼板阻挡。",
            "基础半径随等级由 10 m 增长至 30 m，并继承法杖射程词条与全局魔法射程倍率（最终上限 45 m）。",
            "起手预扣魔力，开始喷吐后启动冷却；未喷出取消退蓝清冷却，喷出后中断不返还。",
        ],
    },
    "iceSpike": {
        "requires_staff": False,
        "key_facts": [
            "徒手与持杖均可施放；凝聚悬浮最长 30 s，二次按键齐射，每 5 级增加 1 枚（Lv1 2 枚→Lv20 5 枚），击杀目标后其余冰锥继续飞向后方。",
            "持法杖施放时直接继承法杖的魔法伤害与冰系伤害词条（无需冰系专精门槛）。",
            "核心「极冰贯星枪」：长按蓄力 1.2 s 融合全排冰锥为 45 m/s 无下坠无限穿透冰枪，总伤为全排 100% 集中爆发（已从旧版 125% 回调）+ 320 削韧 + 8 层寒冷，爆头直接冻结 1.8 s。",
        ],
    },
    "iceWall": {
        "requires_staff": True,
        "key_facts": [
            "仅装备法杖可施放；凝聚后指向地面预览，点按 R 键切换高墙（2.6 m，阻挡移动与投射物）与矮墙（1.0 m，可供机枪脚架支撑）。",
            "砸落伤害公式已加入魔攻与法杖/冰伤加成：向下取整〔base + perLvl×K + 魔攻×(0.65 + 0.05×K) + 智力×(intelBase + intelPerLvl×K) + 精神×(wisBase + wisPerLvl×K)〕再乘链式与法杖/冰伤加成，按目标物防结算。",
            "专精「冰堡回息」：基础冷却 -8% / -15%；贴近己方冰墙 2.5 m 内的玩家与友军获 12% / 20% 减伤（离墙余韵 1.5 s），玩家每秒回复 3 / 5 MP（多面冰墙不叠加回蓝）。",
        ],
    },
    "iceArmor": {
        "requires_staff": False,
        "key_facts": [
            "无需法杖；提高物理与魔法防御，近战受伤向攻击者施加寒冷，每 2.0 s 脉冲对周围未被墙阻挡敌人施加 1 层寒冷。",
            "持法杖施放时同步继承法杖的魔法伤害、冰系伤害、暴击率、法术穿透与链式/施法急速词条。",
            "冷却受 85% 最大占空比护栏约束（Cooldown >= Duration / 0.85），回涌冷却保底 4.0 s。",
            "核心「碎盾霜爆」仅在冰霜护盾被击碎或冰甲自然到期时触发 5.5 m 寒冰新星；主动重新施放刷新冰甲不再免费触发新星。",
        ],
    },
    "blizzard": {
        "requires_staff": True,
        "key_facts": [
            "仅装备法杖可施放；凝聚后长按快捷键预览圆形落点，召唤旋转暴风雪每 0.5 s 造成冰伤并叠加寒冷；墙体与楼层阻挡。",
            "1 级持续 5.0 s（10 跳），20 级持续 10.0 s（20 跳）；冷却受统一 20% 底线约束，回涌冷却保底 4.0 s。",
        ],
    },
    "absoluteZero": {
        "requires_staff": True,
        "key_facts": [
            "仅装备法杖可施放；蓄寒 1.5 s 获 35% 减伤（激活坚冰铠甲时缩至 1.1 s、减伤 50%），以自身为中心 360° 爆发极寒环浪，按目标已有寒冷每层 +3.5%（封顶 +70%）；冻结或 ≥10 层寒冷触发「绝对脆裂」物理爆破。",
            "可引爆范围内最多 2 面己方冰墙向扇面轰射物理碎冰弹幕（引爆冰墙受视线遮挡校验）；核心「冰崩双震」1.22 s 拉聚 1.8 m、1.5 s 引爆 100% 主浪伤害二次坍缩并重判脆裂；回涌冷却保底 5.0 s。",
        ],
    },
    "lightningStrike": {
        "requires_staff": False,
        "key_facts": [
            "徒手与持杖均可施放；锁定准星附近可见敌人瞬间落雷并连锁传导，每 5 级增加 1 个目标，每跳衰减 10%，命中眩晕并叠加感电。",
            "专精「远雷传导」基础冷却 -4% / -8% / -12%；专精「静电回涌」每次过载或击杀退还 0.6 / 1.0 s 冷却（冷却保底 2.0 s）与 4 / 6 MP（单次上限 4 次）。",
        ],
    },
    "stormDomain": {
        "requires_staff": True,
        "key_facts": [
            "仅装备法杖可施放；头顶雷云随身移动，立即落雷并此后每 0.9 s 锁定最近可见敌人连锁传导（每跳保留 70% 伤害），持续 10～13 s，基础冷却 30 s（受 85% 占空比护栏约束）。",
            "核心二选一：「雷鸣共鸣（与风暴灯塔互斥）」仅对领域范围内的雷系命中触发 115% 共鸣落雷（0.5 s 内置冷却）并全雷系暴击率+20%；「风暴灯塔（与雷鸣共鸣互斥）」将雷云锚固于施法位置并追加目标与范围。",
            "专精「风暴之眼」基础冷却 -10% / -18%（占空比上限 85%），过载/击杀退还 0.9 / 1.4 s 冷却（冷却保底 4.0 s）与 7 / 12 MP（单次上限 5 次）。",
        ],
    },
    "thunderLance": {
        "requires_staff": True,
        "key_facts": [
            "仅装备法杖可施放；长按蓄力 0.5～2.5 s 发射贯穿雷枪，遇墙停止，每层感电基础增伤 +10%（专精「高压叠感」最高 16%/层，上限 10 层）。",
            "核心「走位过充」：蓄力期 65% 移速走位并获 30% 减伤，满蓄后可过充 1.0 s（蓄力×过充总倍率上限 1.45×），穿墙 2.0 m 并眩晕幸存目标 1.2 s。",
            "专精「电弧回涌」基础冷却 -8% / -15%，爆头/过载/击杀退还 1.2 / 2.0 s 冷却（冷却保底 3.0 s）与 10 / 16 MP（单次上限 4 次）。",
        ],
    },
    "lightningHaste": {
        "requires_staff": False,
        "key_facts": [
            "无需法杖，换武器继续生效；提升移动速度与全部动作速度，冷却受 85% 占空比护栏约束（Cooldown >= Duration / 0.85），回涌冷却保底 4.0 s。",
            "核心「瞬闪雷弧」：闪避中点爆发 3.8 m 雷弧（+2 层感电、0.6 s 眩晕，1.2 s 内置冷却，叠满 5 层正常结算 1.2 s 过载眩晕与范围电爆）；击杀延长持续 1.0 s（上限 +4.5 s）并向 5.5 m 追击电弧。",
        ],
    },
    "thunderJudgment": {
        "requires_staff": True,
        "key_facts": [
            "装备法杖或雷神之锤均可施放；长按锁定 30 m 内地面范围，降下六柱封魔雷狱 → 5 波弹射万雷 → 终末裁决神雷并引爆全阵感电（每层 +12%，上限 +120%；≥3 层强制过载）。",
            "支持雷电迅捷、雷暴领域及雷神之锤（贯雷锤座 / 疾雷锤座）联动；核心「永劫磁核」在终末后完整结算 5 跳磁核脉冲；回涌冷却保底 5.0 s。",
        ],
    },
    "holyLight": {
        "requires_staff": False,
        "key_facts": [
            "徒手与持杖均可施放（教堂修女于角色 Lv15 传授，位于圣光系 Col 0 初级）；锁敌造成神圣伤害（全亡灵/丧尸类享 2.0× 净化伤害，覆盖全部普通/精英/领主/首领目标），锁友或 Alt+快捷键对自身治疗。",
            "伤害与治疗采用独立曲线：敌伤按 skills.json 魔攻/智/精系数计算；友疗采用独立治疗公式 向下取整〔15 + 4×等级 + 魔攻×(0.15+0.04×等级) + 智力×(0.35+0.12×等级) + 智慧×(0.55+0.18×等级)〕，治疗不继承暴击与链式增伤。",
            "专精「圣辉远照」冷却 -4% / -8% / -12%；专精「恩典涌流」蓝耗 -12% / -24%（保底 20%）、危急急救或击杀退还 1.2 / 2.0 s 冷却（冷却保底 1.5 s）与 6 / 10 MP；核心「光盾圣耀」将 60% 溢疗转为 8.0 s 金光护盾（上限最大生命 35%）。",
        ],
    },
    "sanctuaryDomain": {
        "requires_staff": True,
        "key_facts": [
            "仅装备法杖可施放的中级光系魔法（位于圣光系 Col 1，前置圣光 Lv4；徒步与骑乘均可释放）。",
            "以施法者为中心展开 8～12 s、半径 3.6～6.45 m 随身圣域：每 0.5 s 灼伤无遮挡敌方（亡灵/丧尸 2.5× 伤害）并治疗自身与友方；每 2.0 s 自动净化领域内所有友方 1 项可驱散负面状态。",
            "冷却 26→22 s，受 85% 占空比护栏与统一 20% 冷却/蓝耗底线约束；专精「恩典回涌」冷却保底 5.0 s，单次上限 4 次。",
            "核心二选一：「圣城庇护（与炽阳圣域互斥）」移动扩域 +25%、治疗 +25%、溢疗 50% 转 6.0 s 光盾（上限 25% 最大生命，无核爆且不覆盖更高阶光盾）、友方移速 +15%、光伤 -15%；「炽阳圣域（与圣城庇护互斥）」定点锚固施法点、光伤 +45%、亡灵 3.2×、魔穿 +25%、自然结束引爆 320% 终局圣爆（280 削韧 + 1.2 s 眩晕，主动重施不触发）。",
        ],
    },
}


def main() -> int:
    parser = argparse.ArgumentParser(description="Extract ground-truth facts for magic copy standardization")
    parser.add_argument("--out-dir", required=True)
    args = parser.parse_args()

    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    skills = json.loads((CONTENT / "skills.json").read_text(encoding="utf-8"))
    tree = json.loads((CONTENT / "skill-tree.json").read_text(encoding="utf-8"))
    status_all = json.loads((CONTENT / "status_effects.json").read_text(encoding="utf-8"))
    cpp_notes = extract_cpp_layout_notes(LAYOUT_CPP.read_text(encoding="utf-8"))

    # Verify all 17 magic skills extracted cleanly
    missing_notes = [sid for sid in MAGIC_SKILLS if sid not in cpp_notes]
    if missing_notes:
        raise RuntimeError(f"Failed to extract ColdSteelSkillPageLayout.cpp notes for: {missing_notes}")

    skill_pack: dict[str, Any] = {}
    total_spec_nodes = 0
    for sid in MAGIC_SKILLS:
        sk = skills[sid]
        t_node = tree["skills"][sid]
        spec = tree["specializations"].get(sid, {})
        nodes = spec.get("nodes", [])
        total_spec_nodes += len(nodes)

        # Map exclusive groups so validator & DSH know exact partner names
        by_group: dict[str, list[dict[str, Any]]] = {}
        for n in nodes:
            eg = n.get("exclusiveGroup")
            if eg:
                by_group.setdefault(eg, []).append(n)

        node_entries = []
        for n in nodes:
            eg = n.get("exclusiveGroup")
            partners = [p["name"] for p in by_group.get(eg, []) if p["id"] != n["id"]] if eg else []
            node_entries.append({
                "id": n["id"],
                "name": n["name"],
                "row": n["row"],
                "column": n["column"],
                "maxRank": n["maxRank"],
                "cost": n["cost"],
                "is_core": n.get("column") == 2 or n.get("glyph") == "core",
                "exclusiveGroup": eg,
                "exclusive_partner_names": partners,
                "effect": n.get("effect", {}),
                "current_text": n["text"],
            })

        params = {k: v for k, v in sk.items() if k not in ("name", "description", "icon", "upgradeSound", "source", "conversion", "balanceRevision")}
        skill_pack[sid] = {
            "id": sid,
            "name": sk["name"],
            "branch": t_node["branch"],
            "column": t_node["column"],
            "requires": t_node.get("requires", []),
            "current_description": sk.get("description", ""),
            "params": params,
            "cpp_ground_truth": CPP_GROUND_TRUTH[sid],
            "specialization_nodes": node_entries,
            "current_cpp_page_notes": cpp_notes[sid],
        }

    status_pack = [
        {
            "type": e["type"],
            "name": e["name"],
            "kind": e.get("kind", ""),
            "group": e.get("group", ""),
            "current_description": e["description"],
        }
        for e in status_all["effects"]
        if e["type"] in MAGIC_STATUS_TYPES
    ]

    payload = {
        "schema_version": "magic_copy_facts_v1",
        "standard_doc": "Docs/Skills/skill-copy-standard-20261205.md",
        "global_rules": CPP_GROUND_TRUTH["GLOBAL_RULES"],
        "magic_skill_ids": MAGIC_SKILLS,
        "magic_status_types": MAGIC_STATUS_TYPES,
        "counts": {
            "magic_skills": len(MAGIC_SKILLS),
            "specialization_nodes": total_spec_nodes,
            "magic_status_effects": len(status_pack),
            "cpp_page_note_blocks": sum(len(v) for v in cpp_notes.values()),
        },
        "skills": skill_pack,
        "status_effects": status_pack,
    }

    out_path = out_dir / "magic_copy_facts.json"
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"MAGIC_COPY_FACTS_OK: skills={len(MAGIC_SKILLS)}, spec_nodes={total_spec_nodes}, "
        f"status_effects={len(status_pack)}, cpp_notes={payload['counts']['cpp_page_note_blocks']} -> {out_path}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
