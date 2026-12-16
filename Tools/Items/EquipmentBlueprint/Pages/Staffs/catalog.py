"""Change the apprentice staff's fixed cost and its workbench caption only."""
from datetime import datetime
import json
from pathlib import Path
import sys

data = Path(__file__).resolve().parents[5] / 'Content' / 'ColdSteelData'
stamp = datetime.now().strftime('%Y%m%d-%H%M%S-%f')
before = Path(sys.argv[1]) / 'EquipmentBlueprint' / '20261215-Staffs' / ('Before-' + stamp)
before.mkdir(parents=True)
pending = []
for name in ('woodworking-recipes.json', 'woodworking.json'):
    dest = data / name
    raw = dest.read_bytes()
    catalog = json.loads(raw)
    if 'recipes' in catalog:
        row = next(r for r in catalog['recipes'] if r['id'] == 'woodwork_staff')
        if row['output']['item'] != 'ue_apprentice_staff' or row.get('metal_count') or row.get('leather_count'):
            raise ValueError('Staff recipe has changed')
        # The woodworker adds one chosen core to these fixed inputs at quote time.
        if [entry['item'] for entry in row['inputs']] != ['wood']:
            raise ValueError('Unexpected staff materials')
        row['inputs'][0]['count'] = 16
    else:
        row = next(r for r in catalog['patterns'] if r['craftRecipe'] == 'woodwork_staff')
        row['description'] = '木材 ×16，另选木芯 ×1。木芯与加工品质只提高长杖的魔法攻击。保留杖身与端部连接，加工达标后领取成品。'
    text = json.dumps(catalog, ensure_ascii=False, indent=2) + '\n'
    if b'\r\n' in raw:
        text = text.replace('\n', '\r\n')
    (before / name).write_bytes(raw)
    pending.append((dest, raw, text.encode('utf-8-sig' if raw.startswith(b'\xef\xbb\xbf') else 'utf-8')))
for dest, raw, updated in pending:
    if updated == raw:
        continue
    temp = dest.with_suffix('.' + stamp + '.tmp')
    temp.write_bytes(updated)
    if dest.read_bytes() != raw:
        raise RuntimeError('Table modified while publishing ' + str(dest))
    temp.replace(dest)
    print(dest.name)
print(before)
