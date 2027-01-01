"""Join new native receipts by case ID and phase. Never change a previous approval."""
from pathlib import Path
from collections import Counter,defaultdict
import json,hashlib,sys,math
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'Tools/AssetHygiene/CloseoutBoard'))
import manage
doc=ROOT/'Docs/Production/PistolChecks-R2-20270101'
work=ROOT/'Work/PistolChecks-R2-20270101'
fixture=manage.load(doc/'fixture.json')
delta=manage.load(doc/'delta.json')
ids=fixture['definitions'];back={v:k for k,v in ids.items()}
pending={z[0]:z for z in delta['pending']}
def load(name):return manage.load(doc/(name+'.json'))
def save(name,data):
    f=doc/(name+'.json')
    if f.is_file()and manage.load(f)!=data:raise RuntimeError('immutable '+name)
    if not f.exists():manage.write(f,data)
def verify(cond,msg):
    if not cond:raise ValueError(msg)
def native(name):
    r=load(name)
    verify(len(r['checks']) and sum(not item['passed']for item in r['checks'])==r['failures'],name)
    return r
def dual_results():
    d=native('DualR2')
    rows=defaultdict(list);meta={}
    def label(case):
        a,b=case.split('+')
        return back[a]+'-'+back[b]
    for i,t in enumerate(d['checks']):
        key=t['case']
        if '+' not in key:meta[key]=t['passed'];continue
        pair,v,condition=key.split('/',2)
        rows[label(pair)+'/'+v].append((i,t))
    names={k for k,v in fixture['pairAudit'].items() if v['task']=='PI-DUAL'}
    verify({k.split('/')[0]for k in rows if k.endswith('/base')}==names and len(names)==36,'incomplete ordered pairs')
    targets=sorted(t for t in names if 'HG04'in t.split('-'))
    verify(len(targets)==11 and all(meta['DualPistol.Upper.'+k+' asset loaded']for k in ['Idle','Walk','Sprint']),'scope')
    out={}
    for k,v in rows.items():
        points=[t for _,t in v]
        failures=[t for t in points if not t['passed']]
        def maximum(tail):
            scores=[(t['value'],t['case'])for t in points if t['case'].endswith('/'+tail)]
            return max(scores)if scores else None
        actionTypes={x['case'].split('/')[2] for x in points if len(x['case'].split('/'))>3}
        verify({'fire_both','fire_left','fire_right','sprint','equip_3','reload_3','empty_3','reload_interrupt_return'}<=actionTypes,(k,actionTypes))
        out[k]=dict(first=v[0][0],last=v[-1][0],actions=sorted(actionTypes),assertions=len(v),failed=len(failures),
            failureTypes=dict(Counter(t['case'].split('/')[-1]for t in failures)),
            maximum={x:maximum(x) for x in ['depth 0','depth 1','depth 2','depth 3','native bent arms','gun attachment cm','gun attachment degrees','wrist bend degrees']},
            problems=failures)
    return dict(common=meta,base=sorted(names),eagle=targets,cases=out,failures=d['failures'],assertions=len(d['checks']))
def summary():
    a=native('AmmoR2');s=native('DropsR2');b=dual_results()
    verify(not a['failures']and not s['failures'],'fixture failed')
    counts=[int(x['value']) for x in s['checks']if x['case'].endswith('/one release per hand')]
    drops=[x for x in s['observations']if x['case'].endswith('/ground')]
    verify(sum(counts)==len(drops)and len(counts)==14,'drop totals')
    aggregate=dict(ammo=len(a['checks']),drops=len(s['checks']),dropCases=len(counts),physicalDrops=len(drops),worstFloorErrorCM=max(abs(x['bottom_cm']-400.)for x in drops),dual=b)
    save('R2-summary',aggregate)
    print('ammo',aggregate['ammo'],'drops',aggregate['drops'],len(drops),'dual',b['assertions'],b['failures'],len(b['base']),len(b['eagle']))
    print('issues',Counter(x['case'].split('/')[-1]for v in b['cases'].values()for x in v['problems']).most_common(12))
    print('peak',[(name,max(z['maximum'][name] for z in b['cases'].values()))for name in ['depth 0','depth 1','depth 2','depth 3','gun attachment degrees','gun attachment cm','native bent arms']])
if __name__=='__main__':summary()
