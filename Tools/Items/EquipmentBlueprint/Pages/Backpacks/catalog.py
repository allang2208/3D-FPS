"""Convert only the independent backpack patterns. Run with the configured art root."""
from datetime import datetime
from pathlib import Path
import json, os, sys
here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[1]))
from armor_patterns import trace

data = here.parents[4] / 'Content/ColdSteelData'
path = data / 'tailoring-recipes.json'
raw = path.read_bytes()
table = json.loads(raw)
def read(name):
    return json.loads((data/(name+'.json')).read_bytes())

items = read('items')
bags = json.loads((here/'copy.json').read_bytes())
metals = {m['item'] for m in read('forging-recipes')['metals']}
fabric = {f['item'] for f in read('tailoring-fabrics')['fabrics']}
hides = set(read('tactical-designs')['leather_tiers'])
receipt = {}
for r in table['recipes']:
    k = r['output']
    if k not in bags:
        continue
    plan = items['craft_plan_'+r['id']]
    if r['slot'] != 'backpack' or items[k]['equipSlot'] != r['slot'] or plan['craft_output'] != k or plan['craft_recipe'] != r['id']:
        raise ValueError(k)
    fixed = []
    for p in r['inputs']:
        key = p['item']
        if key in ('wood', 'search_laminated_strip') or key in fabric:
            continue
        qty = 'metal_count' if key in metals else 'leather_count' if key in hides else None
        if qty:
            r[qty] = r.get(qty, 0) + p['count']
        else:
            fixed.append(p)
    r['inputs'] = fixed
    r.setdefault('metal_count', 0)
    if r.get('leather_count', 0) < 1 or k in receipt:
        raise ValueError(k)
    # Leave the source image untouched. Match the active single-loop chalk pattern to it.
    r['outline'], r['iconBox'], _ = trace(data / items[k]['ue_icon'])
    r['difficulty'] = {1:'入门 · 基础直弧', 2:'进阶 · 复合廓形', 3:'精通 · 远征背具', 4:'大师 · 重载背具'}[r['tier']]
    receipt[k] = dict(plan=plan['id'], leather=r['leather_count'], metal=r['metal_count'], fabric=1, fixed=fixed)
if receipt.keys() != bags.keys():
    raise ValueError('Incomplete backpack volume')
stamp = datetime.now().strftime('%Y%m%d-%H%M%S-%f')
batch = Path(sys.argv[1])/'EquipmentBlueprint'/'20261216-Backpacks'
backup = batch/('Before-'+stamp)
text = json.dumps(table, ensure_ascii=False, indent=2)+'\n'
if b'\r\n' in raw:
    text = text.replace('\n','\r\n')
new = text.encode('utf-8-sig' if raw.startswith(b'\xef\xbb\xbf') else 'utf8')
if new != raw:
    backup.mkdir(parents=True)
    (backup/path.name).write_bytes(raw)
    tmp = path.with_suffix('.'+stamp+'.tmp')
    tmp.write_bytes(new)
    if path.read_bytes() != raw:
        raise RuntimeError('Concurrent changes to recipe catalog')
    os.replace(tmp,path)
    (batch/('catalog-'+stamp+'.json')).write_text(json.dumps(dict(before=backup.name,bags=receipt),indent=2),encoding='utf8')
    print('Backpacks',len(receipt),backup)
else:
    print('Backpacks already current')
