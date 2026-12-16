"""Publish the ten two-handed forge rows and the new scroll, preserving legacy payments."""
from datetime import datetime
from pathlib import Path
import json
import sys

here = Path(__file__).resolve().parent
data = here.parents[4] / 'Content' / 'ColdSteelData'
batch = Path(sys.argv[1]) / 'EquipmentBlueprint' / '20261215-TwoHanded'
stamp = datetime.now().strftime('%Y%m%d-%H%M%S-%f')
before = batch / ('Before-' + stamp)
before.mkdir(parents=True)
paths = [data / 'forging-recipes.json', data / 'items.json']
raw = {p: p.read_bytes() for p in paths}
forge, items = (json.loads(raw[p]) for p in paths)
pages = json.loads((here / 'pages.json').read_text(encoding='utf8'))
hammer = 'ue_thunder_god_hammer'
crystal = 'ue_frost_crystal_sword'
plan_id = 'craft_plan_forge_thunder_god_hammer'
recipe_id = 'forge_thunder_god_hammer'
by_output = {r['output']: r for r in forge['recipes']}
if hammer not in by_output:
    row = dict(id=recipe_id, output=hammer, blank='warhammer', inputs=[],
               mold=items[hammer]['ue_icon'], metal_count=20)
    forge['recipes'].append(row)
    by_output[hammer] = row
for page in pages:
    key = page['id']
    if items[key]['category'] != 'weapon_melee' or not items[key]['isTwoHanded']:
        raise ValueError(key)
    row = by_output[key]
    row['inputs'] = [{'item': 'search_forging_alloy_blank', 'count': 2}]
    if key == hammer:
        row['metal_count'] = 20
    elif key == crystal:
        row.update(fixed_metal='magicCrystalIngot', metal_count=8, metal_step=2)
forge['_comment'] = ('锻造消耗 inputs 和同种金属锭。指定 fixed_metal 时仅用该物品，从 metal_count 起，'
                     '每增加 metal_step 个提升一档，保底取 metals 的六档加成。其他配方按种类选材。'
                     '全局金属目录仍由枪械装配与木工共用。legacy_inputs 只供旧工件返料。')
scroll = dict(items['craft_plan_forge_runebound_warhammer'])
scroll.update(id=plan_id, name='制作图纸·雷神之锤', craft_recipe=recipe_id, craft_output=hammer,
              craft_icon=items[hammer]['ue_icon'], craft_plate=120,
              desc='灰白绳封装的雷神之锤制作图纸。在背包中右键使用，消耗一卷，将雷神之锤记入图册并解锁锻造工作台的对应配方。已学会的图纸可在任意商店出售。')
if any(v.get('craft_plate') == 120 and k != plan_id for k, v in items.items()):
    raise RuntimeError('Scroll number already taken')
if plan_id in items and items[plan_id] != scroll:
    raise RuntimeError('Preserved existing scroll with different tuning')

def encode(path, text):
    if b'\r\n' in raw[path]:
        text = text.replace('\r\n', '\n').replace('\n', '\r\n')
    return text.encode('utf-8-sig' if raw[path].startswith(b'\xef\xbb\xbf') else 'utf-8')

catalog = raw[paths[1]].decode('utf-8-sig')
if plan_id not in items:
    marker = '  "equipment_blueprint_book": {'
    if catalog.count(marker) != 1:
        raise RuntimeError('Missing equipment catalog insertion point')
    body = json.dumps(scroll, ensure_ascii=False, indent=2).replace('\n', '\n  ')
    catalog = catalog.replace(marker, '  "' + plan_id + '": ' + body + ',\n' + marker, 1)
updated = [encode(paths[0], json.dumps(forge, ensure_ascii=False, indent=2) + '\n'), encode(paths[1], catalog)]
for path in paths:
    (before / path.name).write_bytes(raw[path])
for path, content in zip(paths, updated):
    if raw[path] == content:
        continue
    temp = path.with_suffix('.' + stamp + '.tmp')
    temp.write_bytes(content)
    if path.read_bytes() != raw[path]:
        raise RuntimeError('Concurrent edit preserved at ' + str(path))
    temp.replace(path)
    print(path.name)
print(before)
