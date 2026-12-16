"""Publish one collection of tailoring plans: catalog.py <art root> [Magic|Heavy|Marksman|Work]."""
import json, os, sys
from datetime import datetime
from pathlib import Path

here=Path(__file__).resolve().parent
data=here.parents[4]/'Content/ColdSteelData'
edition=sys.argv[2] if len(sys.argv)>2 else 'Magic'
if edition not in ('Magic','Heavy','Marksman','Work'):raise ValueError(edition)
spec=here.parent/edition/(edition.lower()+'-designs.json')
out=Path(sys.argv[1])/'EquipmentBlueprint'/('20261216-'+edition)
stamp=datetime.now().strftime('%Y%m%d-%H%M%S-%f')
backup=out/('Before-'+stamp)
backup.mkdir(parents=True)
def read(name):return json.loads((data/(name+'.json')).read_bytes())
rules=json.loads(spec.read_bytes())
leathers=set(read('tactical-designs')['leather_tiers'])
metals={m['item'] for m in read('forging-recipes')['metals']}
fabrics={f['item'] for f in read('tailoring-fabrics')['fabrics']}
names=[spec.name,'tailoring-recipes.json','items.json']
def content(path):return path.read_bytes() if path.exists() else None
old={name:content(data/name) for name in names}
items=json.loads(old[names[2]])
tailor=json.loads(old[names[1]])
recipes={r['output']:r for r in tailor.get('deferred_recipes',[])+tailor['recipes']}
aliases={}
materials={}
def convert(k):
    row=recipes[k]
    if row['id']!='tailor_'+k or row['slot']!=items[k]['equipSlot']:
        raise ValueError(k)
    fixed=[]
    # Collapse mixed metal and hide costs. The tailoring system adds one fabric separately.
    quantities={}
    for part in row['inputs']:
        if edition in ('Marksman','Work') and (part['item']=='wood' or part['item'] in fabrics):continue
        kind='metal_count' if part['item'] in metals else 'leather_count' if part['item'] in leathers else None
        if kind:quantities[kind]=quantities.get(kind,0)+part['count']
        else:fixed.append(part)
    row.update(quantities)
    row.setdefault('metal_count',0)
    if row['leather_count']<1 or (edition=='Heavy' and row['metal_count']<1):raise ValueError(k)
    if edition=='Work' and row['metal_count']!=0:raise ValueError('Unexpected ingots in '+k)
    row['inputs']=fixed
    materials[k]={a:row[a] for a in ['metal_count','leather_count','inputs']}
for group in rules['sets']:
    pieces=group['pieces']
    recipe='tailor_set_'+group['id']
    plan='craft_plan_'+recipe
    body=pieces[1]
    template=items.get('craft_plan_tailor_'+body) or items[plan]
    name=group['name']
    for k in pieces:
        convert(k)
        recipes[k].update(armorSet=group['id'],setName=name)
        items[k]['armorSet']=group['id']
        prior='craft_plan_tailor_'+k
        aliases[prior]=plan
        items.pop(prior,None)
    items[plan]=dict(template,id=plan,name=name+'设计图',craft_recipe=recipe,craft_output=body,
        craft_icon=items[body]['ue_icon'],craft_outputs=pieces,
        desc='灰白绳封装的'+name+'设计图。右键使用一卷，学会五个部位的裁制配方，并将套装总览和五张分件图稿收进图册。重复图纸可在任意商店出售。')
belt=rules.get('belt')
if belt:
    convert(belt)
    if 'craft_plan_tailor_'+belt not in items:raise KeyError(belt)
deferred=rules.get('deferred',[])
if deferred:
    # Keep compatibility items and cutting patterns for a later release, outside the active list.
    for k in deferred:
        convert(k)
        scroll=items['craft_plan_tailor_'+k]
        scroll['craft_deferred']=True
        scroll['desc']=items[k]['name']+'的旧图纸。套装尚未开放制作，可留存或出售给商店。'
    tailor['recipes']=[r for r in tailor['recipes'] if r['output'] not in deferred]
    existing=[r for r in tailor.get('deferred_recipes',[]) if r['output'] not in deferred]
    tailor['deferred_recipes']=existing+[recipes[k] for k in deferred]
def encode(obj,raw):
    text=json.dumps(obj,ensure_ascii=False,indent=2)+'\n'
    if b'\r\n' in raw:text=text.replace('\n','\r\n')
    return text.encode('utf-8-sig' if raw.startswith(b'\xef\xbb\xbf') else 'utf8')
payload=[spec.read_bytes(),encode(tailor,old[names[1]]),encode(items,old[names[2]])]
for name in names:
    if old[name] is not None:(backup/name).write_bytes(old[name])
    if content(data/name)!=old[name]:raise RuntimeError('Concurrent edit '+name)
written=[]
try:
    for name,raw in zip(names,payload):
        if old[name]==raw:continue
        tmp=data/(name+'.'+stamp+'.tmp')
        tmp.write_bytes(raw)
        if content(data/name)!=old[name]:raise RuntimeError('Concurrent edit '+name)
        os.replace(tmp,data/name)
        written.append((name,raw))
except Exception:
    for name,raw in reversed(written):
        if old[name] is not None and content(data/name)==raw:
            tmp=data/(name+'.rollback.'+stamp+'.tmp')
            tmp.write_bytes(old[name])
            os.replace(tmp,data/name)
    raise
receipt=dict(before=backup.name,aliases=aliases,materials=materials,standalone=belt,deferred=deferred)
(out/('catalog-'+stamp+'.json')).write_text(json.dumps(receipt,indent=2),encoding='utf8')
print(edition,'armor catalog',len(materials),len(aliases),'merged pieces',backup)
