"""Scope-limited catalogue and compatibility checks for the new pairs, without starting gameplay."""
from spec import *
from collections import Counter
from PIL import Image

inventory=read(data/'items.json')
guns={r['id']:r['base'].get('ammo_item_id') for r in read(data/'gunsmith.json')['weapons']}
assembly={r['output'] for r in read(data/'gun-assembly.json')['recipes']}
published=read(here/'published.json')
rows=read(data/'ammo_types.json')['types']
types={r['id']:r for r in rows if r.get('enabled',True)}
recipes=read(data/'ammo-crafting-recipes.json')['recipes']
formulas={r['output']['item']:r for r in recipes}
expected={
    'ammo_9':{'ue_pit_viper2011','ue_g18'}, 'ammo_50ae':{'ue_desert_eagle'},
    'ammo_127':{'ue_ash12','ue_rsh12'}, 'ammo_pkm_762x54r':{'ue_pkm_lowpoly','ue_svch','ue_svd'},
    'ammo_m24_762x51':{'ue_m24'}}
new={r['id'] for r,_,_ in plans()}
assert len(new)==10 and new==set(published)
assert len({r['id'] for r in rows})==len(rows)
assert len(recipes)==len(formulas)==len({r['id'] for r in recipes})
assert set(formulas)=={k for k in types if k.startswith('ammo_')} | {'g18_pulse_marker','astral_orrery_core'}
assert len(formulas)==35
for name in ('ammo_types.json','items.json','ammo-crafting-recipes.json'):
    old=read(batch/'Before/Content/ColdSteelData'/name)
    if name=='ammo-crafting-recipes.json':
        for r in old['recipes']:assert formulas[r['output']['item']]==r
    if name=='ammo_types.json':
        for r in old['types']:
            for key,default in [('group',''),('damage_multiplier',1),('physical_armor_penetration',0),('allow_infinite_reserve',False)]:
                assert types[r['id']].get(key,default)==r.get(key,default)
    if name=='items.json':
        for uid in old:
            if uid.startswith(('ammo_','arrow_')):assert inventory[uid]==old[uid]
summary={'guns':{},'compatibility':{},'recipes':{},'scope':'definition cross-check; no gameplay or live network session'}
levels=Counter()
for uid,rec in formulas.items():
    if uid in types:
        level={'红阶':4,'蓝阶':3}.get(types[uid].get('tier_name'),1)
    else:level=(1,3,4)[rec['steam_tier']]
    levels[level]+=1
    assert all(i['item'] in inventory and i['count']>0 for i in rec['inputs'])
    assert (data/inventory[uid]['ue_icon']).is_file()
for group,ids in expected.items():
    assert {gun for gun,k in guns.items() if k==group}==ids
    choices=sorted((t for t in types.values() if t['group']==group),key=lambda t:t['order'])
    assert [t['tier_name'] for t in choices]==['绿阶','蓝阶','红阶']
    assert [t['physical_armor_penetration'] for t in choices]==[0,.1,.2]
    assert [t['damage_multiplier'] for t in choices]==[1.,1.,1.05]
    for gun in ids:
        assert gun in assembly and gun in inventory
        allowed={uid:types[uid]['group']==guns[gun] for uid in sorted(new)}
        assert sum(allowed.values())==2
        summary['compatibility'][gun]=allowed
        summary['guns'][gun]={'name':inventory[gun]['name'],'group':group,'choices':[t['id'] for t in choices]}
for row,recipe,label in plans():
    uid=row['id']
    live=types[uid]
    assert live==row and not live['allow_infinite_reserve']
    assert formulas[uid]==recipe
    expected_items={'copperIngot','leadIngot','sulfurCake','tungstenIngot' if uid.endswith('_ap') else 'ironIngot'}
    assert {i['item'] for i in recipe['inputs']}==expected_items and all(i['count']==1 for i in recipe['inputs'])
    entry=inventory[uid]
    assert (entry['category'],entry['grid_w'],entry['grid_h'],entry['stack_max'],entry['maxStack'])==('ammo',2,1,999,999)
    assert entry['world_mesh']==published[uid] and entry['ue_icon']==live['icon']
    with Image.open(data/live['icon']) as img:
        assert img.size==(512,384) and img.mode=='RGBA' and img.getchannel('A').getbbox()
    summary['recipes'][uid]=dict(batch=recipe['output']['count'],materials=sorted(expected_items),
        penetration=live['physical_armor_penetration'],damage=live['damage_multiplier'],mesh=entry['world_mesh'])
summary['workshop_unlocks']=dict(levels)
summary['compatible_pairs']=sum(sum(t.values()) for t in summary['compatibility'].values())
summary['incompatible_pairs']=len(summary['guns'])*len(new)-summary['compatible_pairs']
batch.mkdir(parents=True, exist_ok=True)
(batch/'coverage.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False),encoding='utf8')
print(len(summary['guns']),summary['compatible_pairs'],summary['incompatible_pairs'],levels)
