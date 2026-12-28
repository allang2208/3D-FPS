"""Read the existing catalog, icon resolution and cold asset evidence for the 725."""
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[4]
DATA=ROOT/'Content/ColdSteelData'
OUT=ROOT/'Work/AutumnPheasant_20261227/Closeout_R1'
OUT.mkdir(exist_ok=True,parents=True)
def load(file): return json.loads(file.read_text('utf-8-sig'))
def table(name): return load(DATA/(name+'.json'))
def save(name,obj): (OUT/name).write_text(json.dumps(obj,indent=2,ensure_ascii=False),'utf8')
weapon='ue_725'
items=table('items')
g=next(i for i in table('gunsmith')['weapons'] if i['id']==weapon)
icons=DATA/'AttachmentIcons20260913'
result={'missing':[], 'options':{}, 'workbench':{}, 'base':g['base']}
for slot in g['allowed']:
    for v in g['options'][slot]:
        key=slot+'_'+v['id']
        candidates=[p/(a+'.png') for p in [icons,icons/'FramedFirearms'] for a in [weapon+'_'+key,key]]
        # Both card paths in M4GunsmithLayout load PNG bytes directly from the UFS directory.
        available=[f for f in candidates if f.is_file() and f.stat().st_size>0]
        if not available: result['missing'].append(key)
        result['options'][key]=[q.relative_to(icons).as_posix() for q in available]
for k in ['ue_725','ue_m870','ue_super90','ue_saiga12k']:
    row=next((r for r in table('gun-assembly')['recipes'] if r['output']==k),None)
    if row: result['workbench'][k]=[row.get('metal_count'),row['inputs']]
formula=table('combat-weapon-formulas')
def factors(w):
    f=formula[w]
    return [f['base'],f['enhanceFlat']]+[v[key] for v in f['attrs'] for key in ['base','perEnhance']]
result['growth_ratio']=[round(a/12/(b/8),5) for a,b in zip(factors(weapon),factors('ue_m870'),strict=True)]
result['plan_ids']=[k for k in items if '725' in k and k.startswith(('mod_plan_','craft_plan_'))]
result['standalone_shared']=[k for k,v in result['options'].items() if v and all('/' in p for p in v)]
result['factory_icon']=(DATA/'Icons/ue_725.png').exists()
result['cook']='(Path="/Game/Weapons/OverUnder725")' in (ROOT/'Config/DefaultGame.ini').read_text('utf-8-sig')
result['png_staged']='DirectoriesToAlwaysStageAsUFS=(Path="ColdSteelData/AttachmentIcons20260913")' in (ROOT/'Config/DefaultGame.ini').read_text('utf-8-sig')
save('catalog.json',result)
print(len(result['options']),result['missing'],result['standalone_shared'],result['workbench'],result['growth_ratio'],result['plan_ids'])
assert weapon in items and result['cook'] and result['png_staged'] and result['factory_icon'] and not result['missing']
assert len(result['options'])==30 and result['growth_ratio']==[2]*6
if (OUT/'assets.json').exists():
    a=load(OUT/'assets.json')
    print({k:len(v) for k,v in a.items()})
    entries=[]
    for p,m in a['mesh'].items():
        short=p.rsplit('/',1)[1]
        entries.append([short,m.get('nanite'),m['tri'],m['verts'],m['screen'],len(m['slots']),m.get('simple'),m.get('convex'),m.get('rt'),m.get('df')])
    save('lod.json',entries)
    if a['errors']:print(next(iter(a['errors'].values())))
    for x in entries:print(*x)
