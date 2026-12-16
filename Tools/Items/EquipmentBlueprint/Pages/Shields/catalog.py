"""Publish the wooden buckler's fixed cost and its two material selections."""
import json
import sys
from datetime import datetime
from pathlib import Path

data = Path(__file__).resolve().parents[5] / 'Content' / 'ColdSteelData'
batch = Path(sys.argv[1]) / 'EquipmentBlueprint' / '20261215-Shields'
stamp = datetime.now().strftime('%Y%m%d-%H%M%S-%f')
before = batch / ('Before-' + stamp)
before.mkdir(parents=True)
rid = 'woodwork_wooden_buckler'
pending = []
for file in ['woodworking-recipes.json', 'woodworking.json']:
    dest = data / file
    raw = dest.read_bytes()
    catalog = json.loads(raw)
    if 'recipes' in catalog:
        row = next(r for r in catalog['recipes'] if r['id'] == rid)
        if row['output']['item'] != 'ue_wooden_buckler':
            raise ValueError('Unrecognized buckler output')
        row.update(inputs=[dict(item='wood', count=8)], metal_count=4, leather_count=1,
                   leather_tiers=['leather_t1','leather_t2','leather_t3','leather_t4'], metal_share=0.7)
    else:
        row = next(r for r in catalog['patterns'] if r['craftRecipe'] == rid)
        row['description'] = '木质小圆盾使用 8 份木材、4 块同种金属锭和 1 张皮革。金属与皮革共同决定双防保底，无需木芯。'
    catalog['_comment'] = ('木工消耗固定 inputs。有 metal_count 时另选同种金属锭，无需木芯。'
                           '圆盾另选 1 张皮革，金属占材质保底的 70%，皮革占 30%。其余无 metal_count 的配方另选木芯 1 枚。'
                           '材质最高 10%，加工最高 15%。旧工件使用原有付款和品质记录。')
    text = json.dumps(catalog, ensure_ascii=False, indent=2) + '\n'
    if b'\r\n' in raw:
        text = text.replace('\n','\r\n')
    (before / file).write_bytes(raw)
    pending.append((dest,raw,text.encode('utf-8-sig' if raw.startswith(b'\xef\xbb\xbf') else 'utf-8')))
for dest, raw, updated in pending:
    if raw == updated:
        continue
    tmp = dest.with_suffix('.' + stamp + '.tmp')
    tmp.write_bytes(updated)
    if dest.read_bytes() != raw:
        raise RuntimeError('Concurrent edit preserved at ' + str(dest))
    tmp.replace(dest)
    print(dest.name)
print(before)
