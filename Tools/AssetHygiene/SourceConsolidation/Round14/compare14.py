"""Inspect the independent products outside their production process."""
from plan14 import *
from fbx14 import compare,extract
def signature(p):
    h=hashlib.sha256()
    for k,(t,v)in sorted(extract(p).items()):
        h.update(str(k).encode());h.update(t);h.update(v)
    return h.hexdigest()
def report(label):
    require(label in ('Trial1','Released'),label)
    base=HOME/label;product=base/'Artifacts'
    src=load(base/'manifest.json')
    require(src==load((PLAN/rel(CURRENT))if label=='Trial1'else CURRENT),label)
    require(sha(HERE/'produce14.py')==sha(base/'produce14.py'),'wrong worker')
    checks={};logs={};fileset={n.lower()for n in src['files']}
    for stage in ('potion','fit','reload0','reload1','support'):
        doc=load(product/(stage+'.json'));logs[stage]=doc['read'];checks[stage]=doc['result']
        require(not doc['denied']and set(doc['read'])>=fileset,stage)
        for item in doc['read']:
            require(not ('fingercontactv3/'in item or 'thumboppositionv2/'in item or 'riflemagazinegrip20260922/akm/'in item or 'riflemagazinegrip20260922/a762/'in item),item)
        text=(base/(stage+'.log')).read_text(encoding='utf8',errors='replace')
        errors=[t for t in text.splitlines()if re.search(r'error:|warning:|not found|missing (file|image|object)|failed to load|traceback',t,re.I)]
        require(not errors,errors[:4])
    for n,r in src['files'].items():require(sha(base/n)==r['hash'],n)
    old=load(HOME/'Control/old-replay.json')
    control=load(HOME/'Control/control.json')
    require(checks['potion']==old['bindings'] and len(control['entry'])==100,'potion mismatch')
    require(set(checks['fit'])=={'AKM','A762',SVD.name,REPAIR.name} and not any(max(v)for v in checks['fit'].values()),'grasp mismatch')
    require(set(checks['reload0']).isdisjoint(checks['reload1']),'overlap')
    builds=checks['reload0']|checks['reload1'];task=src['jobs']
    require(set(task)==set(builds)and len(task)==30 and len(checks['support'])==10,'incomplete batch')
    items={};original=prior()
    def track(k,ref,generated):
        require(sha(ref)==original[ref]['sha256'],ref)
        delta=compare(ref,generated)
        require(delta['channels']==909 and len(delta['per_curve'])==1,(ref,delta))
        if delta['changed']:print('DELTA',k,delta,flush=True)
        items[k]=dict(path=rel(ref),hash=signature(generated),**delta)
    for k,row in builds.items():
        info=task[k]
        require(info['frames']==row['frames']and info['fps']==row['fps']and info['rate']==row['rate']and info['scene']==row['scene'],k)
        scene=ROOT/row['scene'];sub=scene.relative_to(V4).with_suffix('.fbx')
        track('index/'+k,V4/sub,product/'IndexClearanceV4'/sub)
        track('thumb/'+k,TWIST/'v4'/sub,product/'Thumb4'/sub)
    for k,row in checks['support'].items():
        require(row['frames']==[0,515]and row['rate']==120,k)
        ref=ROOT/row['file']
        require(ref.parent.parent in (SUPPORT,CHARGE)and ref.parent.name==k.split('/')[1],ref)
        track(k,ref,base/row['file'])
    require(len(items)==len(list(base.rglob('*.fbx')))==70,'FBX set')
    counts=dict(files=len(items),channels=sum(x['channels']for x in items.values()),samples=sum(x['samples']for x in items.values()),
                changed=sum(x['changed']for x in items.values()))
    print(now(),label,counts,flush=True)
    require(counts['changed']==0,'different curves')
    result=dict(counts=counts,exported=items,actions=builds,fit=checks['fit'],potion=checks['potion'],support=checks['support'])
    if label=='Released':require(result==load(OUT/'Trial1.json'),'production differs')
    dump(OUT/(label+'.json'),result)
    dump(OUT/(label+'-reads.json'),dict(checked=now(),inputs=src['files'],native=load(base/'paths.json'),observed=logs))
    if label=='Trial1':
        dump(OUT/'control.json',dict(legacy=control,replay=old))
        dump(OUT/'historical.json',load(HOME/'historical.json'))
if __name__=='__main__':report(sys.argv[1])
