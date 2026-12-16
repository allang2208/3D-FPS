"""Publish a unique grey-white scroll for every supported equipment recipe.
The target item, bench and recipe come from the project's catalogs, not from UI text.
"""
import json, os, sys, uuid
from pathlib import Path
from collections import Counter
art=Path(sys.argv[1])
batch=art/'EquipmentBlueprint/20261212-Learning'
source=art/'SourceAssets/Items/EquipmentBlueprint/20261212-Learning'
batch.mkdir(parents=True,exist_ok=True)
project=Path(__file__).resolve().parents[4]
data=project/'Content/ColdSteelData'
def read(key):
    return json.loads((data/(key+'.json')).read_text(encoding='utf-8-sig'))
file=data/'items.json'
old=file.read_bytes()
text=old.decode('utf-8-sig')
existing=json.loads(text)
lookup=existing.copy()
for key in ('production_tools','bows','staffs'):
    lookup.update(read(key))
bench={
    'forging-recipes':'锻造工作台','woodworking-recipes':'木工工作台',
    'tailoring-recipes':'裁缝工作台','gun-assembly':'枪械装配台','crafting-recipes':'普通工作台'
}
rows={}
# Preserve the shipped locations when a workbench gains a new entry before later families.
plate_slots={key:v['craft_plate'] for key,v in existing.items() if key.startswith('craft_plan_') and 'craft_plate' in v}
open_slots=iter(n for n in range(120) if n not in set(plate_slots.values()))
for family,station in bench.items():
    for recipe in read(family)['recipes']:
        raw=recipe['output']
        output=raw if isinstance(raw,str) else raw['item']
        target=lookup[output]
        if family=='crafting-recipes' and target.get('category')=='material':
            continue
        key='craft_plan_'+recipe['id'].lower()
        title=target['name']
        if key in rows: raise ValueError('Duplicate recipe key '+key)
        label='制作图纸·'+title
        icon=target.get('ue_icon') or ('Icons/'+output+'.png')
        if not (data/icon).is_file(): icon='Icons/'+output+'.png'
        rows[key]=dict(id=key,name=label,type='装备制作图纸',category='blueprint',
            rarity='common',grade='common',grid_w=1,grid_h=2,stack=1,stack_max=9,maxStack=9,
            inventory_unit='卷',price=200,sell_souls=100,
            icon='Icons/equipment_craft_plan.png',ue_icon='Icons/equipment_craft_plan.png',
            icon_fallback='图纸',world_mesh='/Game/Items/MagicScroll/Woven/SM_WovenScroll.SM_WovenScroll',
            world_material='/Game/Items/MagicScroll/Woven/MI_CraftIvory.MI_CraftIvory',
            craft_recipe=recipe['id'],craft_station=station,craft_output=output,
            craft_icon=icon,craft_plate=plate_slots[key] if key in plate_slots else next(open_slots),
            desc=f'灰白绳封装的{title}制作图纸。在背包中右键使用，消耗一卷，将{title}记入图册并解锁{station}的对应配方。已学会的图纸可在任意商店出售。')
def write_json(fp,obj):
    fp.write_text(json.dumps(obj,indent=2,ensure_ascii=False),encoding='utf8')
write_json(source/'plans.json',rows)
counts=Counter(x['craft_station'] for x in rows.values())
print('Production sheets',len(rows),dict(counts),flush=True)
if '--publish' in sys.argv:
    material=json.loads((batch/'material.json').read_text(encoding='utf8'))
    if material['saved']!=next(iter(rows.values()))['world_material']:
        raise RuntimeError('Missing shared dye asset')
    if any(key in existing and existing[key]!=row for key,row in rows.items()):
        raise RuntimeError('Conflicting plan data in items.json')
    dest=data/'Icons/equipment_craft_plan.png'
    png=(source/'Icons'/dest.name).read_bytes()
    if dest.exists():
        if dest.read_bytes()!=png:raise RuntimeError('Other icon exists')
    else:
        with dest.open('xb') as f:f.write(png)
    additions={k:r for k,r in rows.items() if k not in existing}
    if additions:
        at=text.index('  "equipment_blueprint_book": {')
        eol='\r\n' if '\r\n' in text else '\n'
        fragment=json.dumps(additions,indent=2,ensure_ascii=False)[2:-2].replace('\n',eol)
        out=text[:at]+fragment+','+eol+text[at:]
        temp=data/('plans-'+uuid.uuid4().hex+'.tmp')
        temp.write_bytes(out.encode('utf-8-sig' if old.startswith(b'\xef\xbb\xbf') else 'utf8'))
        if file.read_bytes()!=old:raise RuntimeError('Catalog has concurrent updates, retry the scoped insert.')
        os.replace(temp,file)
    write_json(batch/'plans.json',{'added':list(additions),'counts':counts,'icon':dest.name,'tested':False})
    print('Published',len(additions))
