"""Update only the three one-handed recipes and register missing learnable scrolls."""
from datetime import datetime
from pathlib import Path
import json
import sys

here = Path(__file__).resolve().parent
data = here.parents[4] / 'Content' / 'ColdSteelData'
batch = Path(sys.argv[1]) / 'EquipmentBlueprint' / '20261215-OneHanded'
stamp = datetime.now().strftime('%Y%m%d-%H%M%S-%f')
backup = batch / ('Before-' + stamp)
backup.mkdir(parents=True)
pages = json.loads((here / 'pages.json').read_text(encoding='utf-8'))
forge_path, item_path = data / 'forging-recipes.json', data / 'items.json'
raw = {p: p.read_bytes() for p in (forge_path, item_path)}
forge, items = (json.loads(raw[p]) for p in (forge_path, item_path))
rows = forge['recipes']
by_id = {r['id']: r for r in rows}
original = by_id['forge_kukri']
base = items['craft_plan_forge_kukri']
new_cards = {}
group = []
for page in pages:
    product, rid, number = page['id'], page['recipe'], page['plate']
    entry = items[product]
    if entry['category'] != 'weapon_melee' or entry['isTwoHanded']:
        raise ValueError(product)
    if any(r['output'] == product and r['id'] != rid for r in rows):
        raise ValueError('Another forge recipe owns ' + product)
    row = by_id.get(rid, dict(id=rid, output=product, blank=original['blank'], mold=entry['ue_icon']))
    if row['output'] != product or row.get('blank') != 'single_handed' or 'fixed_metal' in row:
        raise ValueError('Unexpected single-handed row ' + rid)
    # Legacy inputs remain the refund fallback for previously paid jobs only.
    row.update(inputs=[dict(item='search_forging_alloy_blank', count=1)], metal_count=page['metal'])
    group.append(row)
    card_id = 'craft_plan_' + rid
    if card_id in items:
        card = items[card_id]
        if (card['craft_output'], card['craft_recipe'], card['craft_plate']) != (product, rid, number):
            raise ValueError('Scroll binding already in use ' + card_id)
        continue
    if any(v.get('craft_plate') == number for v in items.values()):
        raise ValueError('Scroll number already taken ' + str(number))
    name = entry['name']
    new_cards[card_id] = dict(base, id=card_id, name='制作图纸·' + name, craft_recipe=rid, craft_output=product,
                              craft_icon=entry['ue_icon'], craft_plate=number,
                              desc=f'灰白绳封装的{name}制作图纸。在背包中右键使用，消耗一卷，将{name}记入图册并解锁锻造工作台的对应配方。已学会的图纸可在任意商店出售。')

order = {page['recipe'] for page in pages}
ordered = []
for row in rows:
    if row['id'] == 'forge_kukri':
        ordered.extend(group)
    elif row['id'] not in order:
        ordered.append(row)
forge['recipes'] = ordered
catalog = raw[item_path].decode('utf-8-sig')
if new_cards:
    marker = '  "equipment_blueprint_book": {'
    if catalog.count(marker) != 1:
        raise ValueError('No unique folio anchor')
    body = json.dumps(new_cards, ensure_ascii=False, indent=2)[2:-2]
    catalog = catalog.replace(marker, body + ',\n' + marker, 1)

out = {forge_path: json.dumps(forge, ensure_ascii=False, indent=2) + '\n', item_path: catalog}
for path, original_data in raw.items():
    (backup / path.name).write_bytes(original_data)
for path, text in out.items():
    if b'\r\n' in raw[path]:
        text = text.replace('\r\n', '\n').replace('\n', '\r\n')
    encoded = text.encode('utf-8-sig' if raw[path].startswith(b'\xef\xbb\xbf') else 'utf-8')
    if encoded == raw[path]:
        continue
    temp = path.with_suffix('.' + stamp + '.tmp')
    temp.write_bytes(encoded)
    if path.read_bytes() != raw[path]:
        raise RuntimeError('Concurrent change preserved at ' + str(path))
    temp.replace(path)
    print(path.name)
print(backup)
