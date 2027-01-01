"""Prepare only unresolved rows, keeping physical slot order and both hands on duplicate hosts."""
from pathlib import Path
import json
root=Path(__file__).resolve().parents[3]
doc=root/'Docs/Production/PistolChecks-R2-20270101'
d=json.loads((doc/'fixture.json').read_bytes())
pending={v[0]:v for v in json.loads((doc/'delta.json').read_bytes())['pending']}
ids=d['definitions']
trials=[];authority=[]
def add(key,pair,slot='',part='',holder='',body=''):
    a,b=pair.split('-')
    if holder and holder not in (a,b):raise ValueError((key,pair))
    for which in ([side for side,h in zip((0,1),(a,b)) if h==holder] if holder else [-1]):
        item=dict(case_id=key,group=pending[key][1],pair=pair,main=ids[a],off=ids[b],slot=slot,part=part,side=which,body=body)
        trials.append(item)
        if key==pair:authority.append(item)
for p,v in d['pairAudit'].items():add(p,p)
for k,x in d['options'].items():
    g,z,q=k.split('/')
    if g.startswith('HG'):
        branches=[v for v in d['handContracts'][g+'_main']['variants']]
        for b in (['false'] if z=='body'else branches):
            # Same-host pairs use two discrete item instances. The opposite stays at factory.
            for pair in (g+'-'+g,g+'-KUK','STF-'+g,'NONE-'+g):
                add(k,pair,z,q,g,b)
    else:
        for pair in x['orderedCases']:add(k,pair,z,q,g)
for code in ('TOR','BOOK'):
    for p,x in d['pairAudit'].items():
        if x['handContracts']and code in p.split('-'):add(code+'/BASE',p)
assert set(pending)=={t['case_id']for t in trials}and len(pending)==331
assert len({tuple(t.values())for t in trials})==len(trials)
for name,arr in (('Trials',trials),('Authority',authority)):
    (doc/(name+'.json')).write_text(json.dumps({'cases':sorted(arr,key=lambda x:(x['pair'],x['case_id'],x['side'],x['body']))},ensure_ascii=False),encoding='utf-8')
    print(name,len(arr),len({x['case_id'] for x in arr}))
