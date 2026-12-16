"""Consolidate tactical tailoring scrolls, retaining the existing belt and all other recipes."""
from pathlib import Path
from datetime import datetime
import json, sys

here=Path(__file__).resolve().parent
data=here.parents[4]/'Content'/'ColdSteelData'
batch=Path(sys.argv[1])/'EquipmentBlueprint'/'20261216-Tactical'
stamp=datetime.now().strftime('%Y%m%d-%H%M%S-%f')
before=batch/('Before-'+stamp)
before.mkdir(parents=True)
source=(here/'tactical-designs.json').read_bytes()
rules=json.loads(source)
paths=[data/n for n in ('items.json','tailoring-recipes.json','tactical-designs.json')]
old={p:p.read_bytes() if p.is_file() else None for p in paths}
items=json.loads(old[paths[0]])
tailor=json.loads(old[paths[1]])
recipes={r['output']:r for r in tailor['recipes']}
metals={m['item'] for m in json.loads((data/'forging-recipes.json').read_bytes())['metals']}
leathers=set(rules['leather_tiers'])
legacy={}
def update_piece(key):
    row=recipes[key]
    if row['id']!='tailor_'+key or row['slot']!=items[key]['equipSlot']:
        raise ValueError('Unexpected tailoring row '+key)
    fixed=[]
    for material in row['inputs']:
        mid=material['item']
        if mid in metals:
            row['metal_count']=material['count']
        elif mid in leathers:
            row['leather_count']=material['count']
        elif mid!='search_laminated_strip':
            fixed.append(material)
    if not (row.get('metal_count',0)>0 and row.get('leather_count',0)>0):
        raise ValueError('Incomplete choice quantities '+key)
    row['inputs']=fixed

for group in rules['sets']:
    pieces=group['pieces']
    name=group['name']
    recipe='tailor_set_'+group['id']
    plan='craft_plan_'+recipe
    for key in pieces:
        update_piece(key)
        recipes[key]['setName']=name
        recipes[key]['armorSet']=group['id']
        items[key]['armorSet']=group['id']
        legacy['craft_plan_tailor_'+key]=plan
    # The torso thumbnail remains in the existing, stable 120-cell atlas.
    chest=pieces[1]
    template=items.get('craft_plan_tailor_'+chest) or items[plan]
    card=dict(template,id=plan,name=name+'设计图',craft_recipe=recipe,
              craft_output=chest,craft_icon=items[chest]['ue_icon'],craft_outputs=pieces,
              desc='灰白绳封装的'+name+'设计图。右键使用一卷，解锁全套五件的裁制配方并收录套装总览与各部位图页。重复图纸可在任意商店出售。')
    for key in pieces:
        items.pop('craft_plan_tailor_'+key,None)
    items[plan]=card
update_piece(rules['belt'])
if 'craft_plan_tailor_'+rules['belt'] not in items:
    raise RuntimeError('Missing independent belt plan')

def encoded(p,obj):
    raw=old[p]
    text=json.dumps(obj,indent=2,ensure_ascii=False)+'\n'
    if b'\r\n' in raw:text=text.replace('\n','\r\n')
    return text.encode('utf-8-sig' if raw.startswith(b'\xef\xbb\xbf') else 'utf-8')

staged={paths[0]:encoded(paths[0],items),paths[1]:encoded(paths[1],tailor),paths[2]:source}
for p,raw in old.items():
    if raw is not None:(before/p.name).write_bytes(raw)
    if (p.read_bytes() if p.is_file() else None)!=raw:
        raise RuntimeError('Concurrent edit preserved at '+str(p))
for p in reversed(paths):
    if staged[p]==old[p]:continue
    tmp=p.with_suffix('.'+stamp+'.tmp')
    tmp.write_bytes(staged[p])
    if (p.read_bytes() if p.is_file() else None)!=old[p]:
        raise RuntimeError('Concurrent edit preserved at '+str(p))
    tmp.replace(p)
    print(p.name)
(batch/('catalog-'+stamp+'.json')).write_text(json.dumps(dict(before=before.name,aliases=legacy,belt=rules['belt']),indent=2),encoding='utf8')
print(before)
