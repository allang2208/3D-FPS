"""Publish just the bow rows. Keep a copy of each table before changing it."""
import json
import sys
from datetime import datetime
from pathlib import Path

data = Path(__file__).resolve().parents[5] / 'Content' / 'ColdSteelData'
batch = Path(sys.argv[1]) / 'EquipmentBlueprint' / '20261215-Bows'
stamp = datetime.now().strftime('%Y%m%d-%H%M%S-%f')
backup = batch / ('Before-' + stamp)
backup.mkdir(parents=True)
recipes = {
    'woodwork_bow': ('bow_dark', 6, '猎手长弓的材质保底取决于所选木芯。'),
    'woodwork_bow_woodsteel': ('bow_woodsteel', 12, '高地长弓的材质保底取决于所选木芯。'),
    'woodwork_bow_frontier_compound': ('bow_frontier_compound', 0, '边境复合弓的材质保底取决于所选金属锭，无需木芯。'),
}
prepared = []
for filename, field in [('woodworking-recipes.json', 'recipes'), ('woodworking.json', 'patterns')]:
    file = data / filename
    raw = file.read_bytes()
    doc = json.loads(raw)
    rows = {row['id' if field == 'recipes' else 'craftRecipe']: row for row in doc[field]}
    for rid, (output, wood, note) in recipes.items():
        row = rows[rid]
        if field == 'patterns':
            row['description'] = note + '加工达标后返回木工台领取成品。'
            continue
        if row['output']['item'] != output:
            raise ValueError(rid)
        if wood:
            row.pop('metal_count', None)
            row['inputs'] = [dict(item='wood', count=wood), dict(item='search_resin_adhesive', count=1),
                             dict(item='search_laminated_strip', count=1)]
        else:
            row['inputs'] = [dict(item='search_resin_adhesive', count=2)]
            row['metal_count'] = 12
    doc['_comment'] = ('木工按配方投入固定材料。有 metal_count 时另选同一种金属锭并按数量扣除，其他工件另选木芯 1 枚。'
                       '选材保底 0～10%，加工评分另计 0～15%，总上限 25%。弓修正物理伤害，法杖修正魔攻，盾牌修正双防。旧工件按实付记录结算。')
    (backup / filename).write_bytes(raw)
    result = (json.dumps(doc, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    if b'\r\n' in raw:
        result = result.replace(b'\n', b'\r\n')
    prepared.append((file, raw, result))
for file, raw, result in prepared:
    if file.read_bytes() != raw:
        raise RuntimeError('Table changed since read: ' + str(file))
    temporary = file.with_suffix('.' + stamp + '.tmp')
    temporary.write_bytes(result)
    temporary.replace(file)
print(backup)
