"""Emit assembly source jobs from the live gunsmith catalog. The mesh extractor does not start gameplay."""
from pathlib import Path
import json,sys
project=Path(__file__).resolve().parents[4]
out=Path(sys.argv[1])/'Rails'
out.mkdir(exist_ok=True,parents=True)
jobs=[];table={}
for w in json.loads((project/'Content/ColdSteelData/gunsmith.json').read_text(encoding='utf-8-sig'))['weapons']:
    name=w['id'];slots=w.get('options',{})
    if 'laser' not in [x['id'] for x in slots.get('tactical',[])]:continue
    grips=[x['id'] for x in slots.get('underbarrel',[]) if x['id']!='false']
    if name in ('ue_pkm_lowpoly','ue_lmg201') and 'lmg_stability_foregrip' not in grips:grips.append('lmg_stability_foregrip')
    bodies=[x['id'] for x in slots.get('body',[])] or ['false']
    for idx,body in enumerate(bodies):
        if name=='ue_akm' and body!='black_falcon_chassis':continue
        if name=='ue_hk416' and body!='false':continue
        tag=name+'__'+str(idx)
        table[tag]=dict(definition=name,body=body,grips=grips)
        jobs.append('|'.join([name,body,tag,','.join(grips)]))
(out/'jobs.json').write_text(json.dumps(table,indent=2))
(out/'sources.txt').write_text('\n'.join(jobs)+'\n')
print(len(jobs),'gun configurations')
