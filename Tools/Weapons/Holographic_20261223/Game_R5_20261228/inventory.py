import json
from pathlib import Path
root=Path(__file__).resolve().parents[4]
work=root/'Work/HX10_Stepped_20261228'
weapons=json.loads((root/'Content/ColdSteelData/gunsmith.json').read_text(encoding='utf-8-sig'))['weapons']
cases={}
for gun in weapons:
    d=gun['id']
    if not any(o['id']=='holographic' for o in gun['options'].get('optic',[])):continue
    rows=[(b['id'],'false') for b in gun['options'].get('body',[])] or [('false','false')]
    if d=='ue_725':
        rows=[(b,s) for s in ('false','725_stockless') for b in ('false','725_short_barrel')]
    for i,(body,stock) in enumerate(rows):
        token=d[3:]+'__'+str(i)
        cases[token]=dict(id=d,name=gun['name'],body=body,stock=stock)
for batch in ['Input','Final']:
    p=work/batch;p.mkdir(exist_ok=True,parents=True)
    (p/'sources.txt').write_text(''.join('|'.join((v['id'],v['body'],k,v['stock']))+'\n' for k,v in cases.items()),encoding='ascii')
(work/'cases.json').write_text(json.dumps(cases,ensure_ascii=False,indent=2),encoding='utf8')
print('HX10:',len(set(v['id'] for v in cases.values())),'weapons,',len(cases),'assembly cases')
