"""FPSGAME 全游戏改造件与附魔统一规范与术语标准门禁校验器 (2026-12-23).

用法:
    python Tools/UI/validate_modification_copy_standard.py

校验范围:
  1. Content/ColdSteelData/ 下全部 19 份改造目录 JSON
  2. Content/ColdSteelData/enhancement.json 全部附魔卷轴规范描述
退出码: 0 = 全部通过; 1 = 存在违规项。
规范依据: Docs/UI/modification-part-copy-standard-20261223.md
"""
import os
import sys
import json
import re

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, '..', '..'))
DATA_ROOT = os.path.join(PROJECT_ROOT, 'Content', 'ColdSteelData')

FILES = [
    'gunsmith.json', 'bow-gunsmith.json', 'melee-gunsmith.json',
    'warhammer-gunsmith.json', 'runebound-warhammer-gunsmith.json', 'thunder-god-hammer-gunsmith.json',
    'common-hammer-grips.json', 'common-hammer-heads.json', 'common-hammer-pommels.json', 'common-hammer-seats.json',
    'kukri-gunsmith.json', 'tactical-hatchet-gunsmith.json', 'crystal-dagger-gunsmith.json',
    'shared-axe-blade-options.json', 'shared-knife-blade-options.json', 'shared-knife-component-options.json',
    'shield-gunsmith.json', 'tool-gunsmith.json', 'staff-gunsmith.json',
]

BANNED_GLOBAL = {
    '挥击速度', '削韧倍率', '枪械稳定度', '弹容量', '换弹时间', '近战暴伤', '盾牌防御力',
    '盾牌魔法防御', '物理穿透', '护甲穿透', '子弹初速', '蓄力速度', '重击体耗', '普攻体耗',
    '格挡体力', '奔跑体力', '闪避体力', '魔耗', '魔法冷却', '技能冷却', '快近击退', '快近削韧',
    '重击削韧', '快速近战倍率', '弹反窗口', '硬直时间', '击退效果', '击杀回体力', '武技范围',
    '额外产出概率', '防御时体力消耗', '非飞盾盾系武技伤害', '防御远程攻击时体力消耗', '防御魔法攻击时体力消耗',
}

ENCHANT_BANNED_PATTERNS = [
    (r'\d+\s*米', 'USE_M_NOT_MI'),
    (r'\d+\s*秒(?!造)', 'USE_S_NOT_MIAO'),
    (r'不耗蓝|不消耗法力|额外消耗法力', 'USE_MANA_NOT_LAN_OR_FALI'),
    (r'武器稳定性', 'USE_FIREARM_STABILITY'),
    (r'−', 'USE_ASCII_MINUS'),
]


def walk_opts(obj):
    if isinstance(obj, list):
        for it in obj:
            if isinstance(it, dict) and 'id' in it and 'name' in it and 'options' not in it and 'slots' not in it and 'categories' not in it:
                yield it
            else:
                yield from walk_opts(it)
    elif isinstance(obj, dict):
        for v in obj.values():
            if isinstance(v, (dict, list)):
                yield from walk_opts(v)


def main():
    violations = []
    bad_spacing = []
    nopipe = []
    missing_bow = 0
    total_opts = 0

    for bn in FILES:
        path = os.path.join(DATA_ROOT, bn)
        if not os.path.exists(path):
            violations.append((bn, '<FILE>', 'MISSING_FILE'))
            continue
        with open(path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        for o in walk_opts(data):
            total_opts += 1
            oid = o.get('id', '?')
            eff = o.get('effects') if isinstance(o.get('effects'), list) else []
            if bn == 'bow-gunsmith.json' and o.get('stats') and not eff:
                missing_bow += 1
            for e in eff:
                t = e.get('text', '')
                pref = t.split(' ')[0] if ' ' in t else t
                if pref in BANNED_GLOBAL:
                    violations.append((bn, oid, f'BANNED_TERM:{t}'))
                if pref == '稳定性' and bn == 'gunsmith.json':
                    violations.append((bn, oid, f'FIREARM_STABILITY_DRIFT:{t}'))
                if pref == '有效射程' and bn not in ('gunsmith.json', 'bow-gunsmith.json'):
                    violations.append((bn, oid, f'MELEE_RANGE_DRIFT:{t}'))
                if '（' in t or '）' in t:
                    violations.append((bn, oid, f'PAREN_IN_EFFECT:{t}'))
                if ' ' not in t:
                    bad_spacing.append((bn, oid, t))
            for sp in (o.get('special_effects') or []):
                if '｜' not in sp:
                    nopipe.append((bn, oid, sp))

    # Validate enhancement.json scrolls
    enh_path = os.path.join(DATA_ROOT, 'enhancement.json')
    enh_violations = []
    enh_count = 0
    if os.path.exists(enh_path):
        with open(enh_path, 'r', encoding='utf-8') as f:
            enh = json.load(f)
        for s in enh.get('scrolls', []):
            enh_count += 1
            sid = s.get('id', '?')
            desc = s.get('description', '')
            if '｜' not in desc:
                enh_violations.append((sid, 'MISSING_PIPE_CLAUSE'))
            for pat, code in ENCHANT_BANNED_PATTERNS:
                if re.search(pat, desc):
                    enh_violations.append((sid, code))
    else:
        enh_violations.append(('enhancement.json', 'MISSING_FILE'))

    print(f'Audited {len(FILES)} modification catalogs ({total_opts} options) + enhancement.json ({enh_count} scrolls)')
    print(f'  violations={len(violations)} bad_spacing={len(bad_spacing)} nopipe={len(nopipe)} missing_bow={missing_bow} enchant_violations={len(enh_violations)}')
    for row in violations[:20]:
        print('  VIOLATION:', row)
    for row in bad_spacing[:20]:
        print('  NOSPACE:', row)
    for row in nopipe[:20]:
        print('  NOPIPE:', row)
    for row in enh_violations[:20]:
        print('  ENCHANT:', row)
    return 1 if (violations or bad_spacing or nopipe or missing_bow or enh_violations) else 0


if __name__ == '__main__':
    sys.exit(main())
