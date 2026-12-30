"""Cross-check the independent unlock, source identifiers and real disk assets."""
import os,sys,json,re
from pathlib import Path
here=Path(__file__).resolve().parent
project=here.parents[3]
dest=Path(os.getenv('FPS_ART_DATA','F:/FPSGAMEData'))/'ArtProduction/SourceAssets/Weapons'/here.parent.name/here.name
cold=project/'Content/ColdSteelData'
def data(k):return json.loads((cold/(k+'.json')).read_text('utf-8-sig'))
items=data('items')
smith=data('gunsmith')
by={v['id']:v for v in smith['weapons']}
handguns=set(re.findall('TEXT\\("(ue_[a-z0-9_]+)"\\)',(project/'Source/FPSGAME/Weapons/SmartMarkerLauncher.h').read_text('utf-8-sig')))
expected={'ue_g18','ue_m1911','ue_pit_viper2011','ue_desert_eagle','ue_dan_wesson715','ue_rsh12'}
def option(options,k):
    o,=[a for a in options if a['id']==k]
    return o
ammo=items['g18_pulse_marker']
plan=items['mod_plan_shared_tactical_smart_marker_launcher']
pulse=items['mod_plan_ue_g18_body_g18_pulse18']
launcher=option(smith['common_options']['tactical'],'smart_marker_launcher')
receiver=option(by['ue_g18']['options']['body'],'g18_pulse18')
optic=option(by['ue_g18']['options']['optic'],'g18_p18_reflex')
recipe=option(data('ammo-crafting-recipes')['recipes'],'craft_g18_pulse_marker')
def exists(p):return p.startswith('/Game/') and (project/'Content'/(p[6:].split('.')[0]+'.uasset')).is_file()
checks={'hosts':expected==handguns==set(plan['mod_weapons']),
        'open_tactical_default_empty':all('tactical' in by[k]['allowed'] and by[k]['options']['tactical'][0]['id']=='false' for k in expected),
        'independent_blueprints':plan['mod_slot']=='tactical' and plan['mod_option']==launcher['id'] and plan['rarity']=='legendary' and pulse['mod_option']==receiver['id'],
        'live_meshes':all(map(exists,[receiver['mesh'],optic['mesh'],ammo['world_mesh'],'/Game/Weapons/G18/Pulse18_20261229/MarkerLauncher/SM_P18_MarkerLauncher'])),
        'icons':all((cold/o['icon']).exists() and (cold/o['icon']).with_suffix('.uasset').exists() for o in (ammo,plan,pulse)),
        'craft':recipe['output']==dict(item=ammo['id'],count=3) and all(i['item']in items for i in recipe['inputs']),
        'stats':receiver['stats']==dict(reload_mult=1/.85,empty_reload_mult=1/.85,physical_damage_mult=1.2,range_mult=1.15),
        'ammo_backpack':ammo['category']=='material' and ammo['maxStack']==100 and ammo['grid_w']==ammo['grid_h']==1}
out=dict(passed=all(checks.values()),checks=checks,hosts=sorted(handguns),ids=[o['id'] for o in (plan,pulse,launcher,receiver,optic,ammo)],recipe=recipe)
(dest/'catalog.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),'utf8')
print(checks)
sys.exit(0 if out['passed'] else 1)
