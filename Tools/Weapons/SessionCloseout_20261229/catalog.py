"""Inventory live delivered paths against the recipe/catalog; no asset writes."""
from pathlib import Path
import re,csv,json
root=Path(__file__).resolve().parents[3]
w=root/'Work/WeaponSessionCloseout_20261229'
art=(root/'Content').resolve().parent
def read(p):return json.loads(p.read_text('utf-8-sig'))
catalog=read(root/'Content/ColdSteelData/gunsmith.json')
guns={a['id']:a for a in catalog['weapons']}
plan=read(root/'Content/ColdSteelData/items.json')['mod_plan_shared_tactical_secondary_shield']
supports=(root/'Source/FPSGAME/Weapons/SecondaryShield.h').read_text()
ids=set(re.findall(r'Weapon==TEXT\("(ue_[a-zA-Z0-9_]+)"\)',supports))
shield=next(i for i in catalog['common_options']['tactical'] if i['id']=='secondary_shield')
model=read(art/'ArtProduction/SourceAssets/Weapons/SecondaryShield_20261227/Model_R2/SD01_manifest.json')
hx=list(csv.DictReader((art/'ArtReviews/Weapons/Holographic_20261223/Game_R5_20261228/HX10_fit.csv').open(encoding='utf-8-sig')))
config=(root/'Config/DefaultGame.ini').read_text('utf-8-sig')
cook=re.findall(r'^\+DirectoriesToAlwaysCook=\(Path="([^"]+)"\)',config,re.M)
data=read(w/'all_saved.json')
checks={}
def check(key,condition):checks[key]=bool(condition)
check('SD01 special recipe + 17 supported rifles',len(ids)==17 and ids==set(plan['mod_weapons'])==set(model['weapons'])|{'ue_m249','ue_725'} and plan['modification_tier']=='special')
check('SD01 passive values',shield['stats']==dict(ads_percent=.10,hip_spread_mult=1.15))
check('SD01 source mesh list',set('SM_SD01_'+i for i in model['variants'])=={p.split('/')[-1] for p,r in data['meshes'].items() if r['scope']=='SD01'})
check('M249 one slot',set(guns['ue_m249']['allowed'])&{'tactical','tactical_secondary'}=={'tactical'})
check('HX10 catalog and 44 fit records',len(hx)==44 and {r['定义'] for r in hx}=={k for k,v in guns.items() if any(o['id']=='holographic' for o in v['options'].get('optic',[]))})
check('HX10 24 mounted meshes',{'SM_HX10_'+r['UE 镜体'] for r in hx}=={p.split('/')[-1] for p,r in data['meshes'].items() if r['scope']=='HX10'})
check('Super90 native rate',all(abs(guns['ue_super90']['base'][k]-v)<1e-6 for k,v in [('reload_time',114/60),('empty_reload_time',380/60)]))
check('PKM base clock',all(guns['ue_pkm_lowpoly']['base'][k]==9.4 for k in ('reload_time','empty_reload_time')))
check('paired source clips',len(data['sequences'])==13 and all(v['skeleton'] and v['length']>0 for v in data['sequences'].values()))
check('725 single-slot mounted SD01',len([v for v in data['meshes'].values() if v['scope']=='SD725' and v['lods']==4 and len(v['sockets'])==2])==1 and 'tactical_secondary' not in guns['ue_725']['allowed'])
uncooked=[p for p in list(data['meshes'])+list(data['sequences']) if not any(p.startswith(c+'/') for c in cook)]
rows=[]
for k,g in guns.items():
    rows.append((k,k in ids,'tactical' in g['allowed'],'tactical_secondary' in g['allowed'],sum(r['定义']==k for r in hx)))
with (w/'catalog.csv').open('w',encoding='utf-8-sig',newline='') as f:
    writer=csv.writer(f);writer.writerow(('枪械','SD01','主槽','副槽','HX10 安装记录数'));writer.writerows(rows)
print('checks',checks,'uncovered by directory cook rule',uncooked)
(w/'catalog.json').write_text(json.dumps(dict(checks=checks,uncooked=uncooked,ids=sorted(ids),hx=len(hx),high=model['high_body_triangles'],body=model['body_triangles']),indent=2),'utf8')
