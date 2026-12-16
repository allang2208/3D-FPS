"""Publish only bow passives, their workshop labels and skill descriptions."""
from datetime import datetime
from pathlib import Path
import json
import sys

data = Path(__file__).resolve().parents[5] / 'Content' / 'ColdSteelData'
batch = Path(sys.argv[1]) / 'EquipmentBlueprint' / '20261215-BowCrit'
stamp = datetime.now().strftime('%Y%m%d-%H%M%S-%f')
before = batch / ('Before-' + stamp)
before.mkdir(parents=True)
keys = [p['id'] for p in json.loads(Path(__file__).with_name('pages.json').read_text(encoding='utf-8'))]
staged = []

def rewrite(name, edit):
    path = data / (name + '.json')
    raw = path.read_bytes()
    text = raw.decode('utf-8-sig')
    catalog = json.loads(text)
    for entry, depth, mutate in edit(catalog):
        def block():
            value = json.dumps(entry, indent=2, ensure_ascii=False)
            return value.replace('\n', '\n' + '  ' * depth)
        old = block()
        mutate(entry)
        new = block()
        if old == new:
            continue
        eol = '\r\n' if '\r\n' in text else '\n'
        old = old.replace('\n', eol)
        if text.count(old) != 1:
            raise RuntimeError('Could not isolate the requested row in ' + name)
        text = text.replace(old, new.replace('\n', eol), 1)
    updated = text.encode('utf-8-sig' if raw.startswith(b'\xef\xbb\xbf') else 'utf-8')
    if raw != updated:
        (before / path.name).write_bytes(raw)
        staged.append((path, raw, updated))

def passive(row):
    row['critDamageBonus'] = 1.0
    row['bow_traits_revision'] = max(row.get('bow_traits_revision', 0), 5)
    row.pop('critical_chance', None)
    row.pop('innate_weakpoint_percent', None)

def traits(rows):
    for row in rows:
        if row['text'].startswith('暴击伤害+'):
            row['text'] = '暴击伤害+100%'
        if row['text'].startswith('要害伤害+'):
            row['text'] = '箭矢直击仅命中弱点时暴击'

def skill(row):
    row.update(description='提高暴击伤害，幸运加成常驻。枪械和弓箭直击仅命中弱点时暴击，技能、固有和改造加成相加后结算一次。',
               criticalPolicy='direct-firearm-or-bow-weakpoint-only-otherwise-random-or-weakpoint-once',
               sourceCriticalRule='枪械和弓箭直击仅弱点暴击。弹射与弦影沿用原命中结果。暴击倍率等于 1 加各项暴击伤害加成之和。')

def mastery(row):
    row.update(description='提高弓的伤害和敏捷。箭矢直击仅在命中弱点时暴击。',
               criticalPolicy='direct-bow-weakpoint-only',
               sourceCriticalRule='所有弓固有暴击伤害+100%，与暴击技能和改造的暴击伤害相加，直击只结算一次。')

rewrite('bows', lambda d: [(d[k], 1, passive) for k in keys])
rewrite('bow-gunsmith', lambda d: [(next(w for w in d['weapons'] if w['id'] == k)['traits'], 3, traits) for k in keys])
rewrite('skills', lambda d: [(d['criticalStrike'], 1, skill), (d['bowMastery'], 1, mastery)])
for path, raw, updated in staged:
    tmp = path.with_suffix('.' + stamp + '.tmp')
    tmp.write_bytes(updated)
    if path.read_bytes() != raw:
        raise RuntimeError('Concurrent change preserved at ' + str(path))
    tmp.replace(path)
    print(path.name)
print(before)
