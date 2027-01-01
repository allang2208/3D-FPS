"""Merge only the ten new variants, their physical items and bench recipes after UE publication."""
from spec import *
import re, shutil
from collections import defaultdict

published=read(here/'published.json')
original={}
def get(name):
    p=data/(name+'.json')
    original[p]=p.read_bytes()
    return original[p].decode('utf8').replace('\r\n','\n')
types=get('ammo_types')
items=get('items')
recipes=get('ammo-crafting-recipes')
previous=json.loads(items)
old_types={row['id']:row for row in json.loads(types)['types']}
old_recipes={row['id']:row for row in json.loads(recipes)['recipes']}
decoder=json.JSONDecoder()
def fmt(row,spaces=4):
    return json.dumps(row,ensure_ascii=False,indent=2).replace('\n','\n'+' '*spaces)
def span(s,uid):
    m=re.search(r'(?m)^    \{\n      "id": "'+re.escape(uid)+'",',s)
    if not m:raise RuntimeError('Cannot find record '+uid)
    start=m.start()+4
    row,end=decoder.raw_decode(s,start)
    return start,end,row

tiers=defaultdict(list)
craft=defaultdict(list)
entries=defaultdict(list)
icons=[]
for row,recipe,label in plans():
    uid=row['id']
    group=row['group']
    if group=='ammo_127':row['group_name']='12.7×55 mm'
    if uid in previous or uid in old_types or recipe['id'] in old_recipes:
        raise RuntimeError('Existing registration '+uid)
    mesh=published[uid]
    if not mesh.endswith('/SM_'+uid+'.SM_'+uid):raise RuntimeError(mesh)
    for prefix in ('SM_','MI_','T_'):
        asset=project/'Content/Items/AmmoCartons_20261231'/(prefix+uid+'.uasset')
        if not asset.is_file():raise RuntimeError(asset)
    icon=row['icon']
    icons.append((source/(uid+'_icon.png'),data/icon))
    entry=dict(id=uid,name=label,type='弹药',category='ammo',grid_w=2,grid_h=1,
        rarity='rare' if row['tier_name']=='蓝阶' else 'legendary',maxStack=999,stack_max=999,
        ue_icon=icon,icon=icon,world_mesh=mesh,
        desc=row['description']+'背包横放占 2 格，同种最多堆叠 999 发。')
    tiers[group].append(row)
    craft[group].append(recipe)
    entries[group].append(entry)
for group,rows in tiers.items():
    start,end,base=span(types,group)
    base.setdefault('tier_name','绿阶')
    base.setdefault('tier_color','#4CAA70')
    base.setdefault('description','标准弹种，适合日常补给。')
    base.setdefault('physical_armor_penetration',0.0)
    if group=='ammo_127':base['group_name']='12.7×55 mm'
    if group=='ammo_pkm_762x54r':base['description']='PKM、SVD 和 SVCh 共用的标准弹种。'
    types=types[:start]+',\n    '.join(fmt(v) for v in [base,*rows])+types[end:]
    _,end,_=span(recipes,'craft_'+group)
    recipes=recipes[:end]+''.join(',\n    '+fmt(v) for v in craft[group])+recipes[end:]
    start=items.index('  "'+group+'": {')+len('  "'+group+'": ')
    _,end=decoder.raw_decode(items,start)
    items=items[:end]+''.join(',\n  "'+v['id']+'": '+fmt(v,2) for v in entries[group])+items[end:]

before=batch/'Before/Content/ColdSteelData'
before.mkdir(parents=True,exist_ok=True)
payload={}
for p,s in zip(original,(types,items,recipes)):
    json.loads(s)
    if b'\r\n' in original[p]:s=s.replace('\n','\r\n')
    payload[p]=s.encode('utf8')
    dest=before/p.name
    if not dest.exists():dest.write_bytes(original[p])
for src,dest in icons:
    if not src.is_file() or (dest.exists() and dest.read_bytes()!=src.read_bytes()):raise RuntimeError(dest)
for src,dest in icons:shutil.copyfile(src,dest)
# Install dependencies before the crafting rows. Never roll back unrelated edits.
for p in [data/'items.json',data/'ammo_types.json',data/'ammo-crafting-recipes.json']:
    if p.read_bytes()!=original[p]:raise RuntimeError('Changed while preparing: '+str(p))
    temp=p.with_suffix('.tier-expansion.tmp')
    with temp.open('xb') as f:f.write(payload[p])
    if p.read_bytes()!=original[p]:raise RuntimeError('Concurrent edit: '+str(p))
    temp.replace(p)
    print('Saved',p)
