"""Join ordered pairs by both instance roles. Read UE results only. Never run a build or write Excel."""
import sys
from pathlib import Path
from collections import Counter, defaultdict
from itertools import product
root=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(root/'Tools/AssetHygiene/CloseoutBoard'))
import manage
doc=root/'Docs/Production/PistolDual-R3-20270101'
work=root/'Work/PistolDual-R3-20270101'
prior=root/'Docs/Production/PistolChecks-R2-20270101'
backup=Path('F:/FPSGAMEData/RetiredSources/待转存NAS/武器/手枪/PI-DUAL-R3/20270101-1305')
load,sha,write=manage.load,manage.sha,manage.write
def require(cond,message):
    if not cond:raise ValueError(message)
def save(name,x):
    p=doc/(name+'.json')
    if p.is_file():require(load(p)==x,('different receipt',name))
    else:write(p,x)
base=load(doc/'prior.json')
pairs={r[0]:r for r in base['pairs']}
ref=load(prior/'PI-DUAL.json')
ids={v:k for k,v in load(prior/'fixture.json')['definitions'].items()if k.startswith('HG')}
require(len(ids)==6 and set(pairs)=={a+'-'+b for a,b in product(ids.values(),repeat=2)}==set(ref['blocked']),'unresolved R2 set')
def pair(case):
    a,b=case.split('+')
    return ids[a]+'-'+ids[b]
def queue(name):
    request=load(doc/'requests.json')[name]
    src=root/'Saved/BuildEditor/QueueV2/Results'/(request+'.json')
    x=load(src)
    require(x['Kind']=='Review' and x.get('RuntimeBatch'),('missing runtime proof',name))
    return dict(batch=request,sha=sha(src),**{k:x.get(k) for k in ('State','RuntimeBatch','ExitCode','StartedUtc','EndedUtc')})
def switches(ver):
    inputs=load(doc/'baseline.json')
    check=load(backup/'readback.json')
    require(inputs==check and len(inputs)==103,'backup')
    for k,m in inputs.items():
        p=backup/k
        require(sha(p)==m['sha'] and p.stat().st_size==m['bytes'],k)
    paths=load(doc/('source-v'+str(ver)+'.json'))
    require(set(paths)=={k for op in base['plan']for k in op['writes']},'owned source set')
    for k,v in paths.items():
        require(v!=inputs[k]['sha'] and sha(root/k)==v and sha(root/'Work/V4/Dev'/k)==v,k)
        text=(root/k).read_text(encoding='utf-8-sig')
        require('RetiredSources'not in text and 'Y:/'not in text and 'PistolChecks-R2-20270101'not in text,k)
    for plan in base['plan']:
        for k in plan['reads']:require(sha(root/k)==inputs[k]['sha'],k)
    build=load(work/('build'+str(ver)+'.json'))
    require(build['State']=='Succeeded' and build['ProofStatus']in ('Ready','Revalidated') and build['DevLane']and build['Isolated'],'build is not ready')
    require(build['InputMismatches']==build['LayoutMismatches']==0 and not build['SourcesChanged'],'build drift')
    fields=['Batch','State','Publication','ProofStatus','DevLane','Isolated','LinkedModule','LinkActual','Reused','ChangedPaths','CheckedObjects','CheckedTypes','InputMismatches','LayoutMismatches','StartedUtc','EndedUtc','Log']
    record={k:build.get(k)for k in fields}
    record.update(digests=paths,archive=backup.as_posix(),archiveHash=sha(backup/'readback.json'),receipt=sha(work/('build'+str(ver)+'.json')))
    save('build-v'+str(ver),record)
    print('published',record['Batch'],len(paths),'build files',len(inputs),'backups')
def body(name):
    raw=load(doc/(name+'.json'))
    log=queue(name)
    checks=raw['checks']
    require(raw['failures']==sum(not z['passed']for z in checks),'native failures')
    groups=defaultdict(list)
    for i,x in enumerate(checks):
        key=x['case'].split('/',2)
        if '+'not in key[0]:
            require(x['passed'],x)
            continue
        require(key[1]=='base',key)
        groups[pair(key[0])].append((i,key[2],x))
    evidence={}
    for k,arr in groups.items():
        failed=[z for _,_,z in arr if not z['passed']]
        priorBody=ref['observations'][k]['observations']['body']
        expected=set(priorBody['actions'])
        def values(stat):return [z['value']for _,label,z in arr if label.endswith('/'+stat)]
        fields=['native bent arms','native bone lengths cm','gun attachment cm','gun attachment degrees','wrist bend degrees','depth 0','depth 1','depth 2','depth 3']
        for stat in fields:
            require({label.split('/')[0] for _,label,z in arr if label.endswith('/'+stat)}==expected,(k,stat))
        require(len(expected)==26 and len(arr)==priorBody['assertions']+len(expected),(k,len(arr),priorBody['assertions']))
        maximum={stat:max(values(stat))for stat in fields}
        evidence[k]=dict(count=len(arr),indices=[arr[0][0],arr[-1][0]],actions=len(expected),maximum=maximum,failed=failed)
    print(name,len(groups),'pairs',len(checks),'checks',raw['failures'],'failed',Counter(q['case'].split('/')[-1]for z in evidence.values()for q in z['failed']))
    print({field:round(max(x['maximum'][field]for x in evidence.values()),6)for field in fields})
    require(set(groups)==set(pairs),'missing ordered pairs')
    save(name+'-result',dict(queue=log,hash=sha(doc/(name+'.json')),checks=len(checks),failed=raw['failures'],pairs=evidence))
def wire(name):
    folder=doc/name
    receipt=load(folder/'receipt.json')
    report=queue(name)
    require(receipt['ticket']==report['batch'],'wrong group')
    host,client,join=[load(folder/(s+'.json'))['cases']for s in ('host','client','rejoin')]
    require(len(host)==40 and len(client)==36 and len(join)==4,'incomplete observation')
    require({pair(z['case'])for z in host[:36]}==set(pairs),'pair mismatch')
    out=defaultdict(list)
    for i,(server,observer)in enumerate(zip(host,client+join)):
        k=pair(server['case'])
        require(observer['case']==server['case']and server['phase']==observer['phase']==(i if i<36 else i-4),(i,k))
        require(observer==server['client_observer']and server['client_observer_passed']==observer['passed'],('peer mismatch',k))
        healthy=True;age=[];err=[]
        for endpoint in (server,observer):
            good=all(endpoint.get(key)for key in ['passed','hand_clocks','ordered_hand_0','ordered_hand_1','reload_props','rig_0_matches','rig_1_matches'])
            if good:
                right,left=endpoint['right_instance'],endpoint['left_instance']
                require(right.endswith('_R') and left==right[:-2]+'_L' and left!=right,k)
                for side,model in zip(('right_','left_'),k.split('-')):
                    age.append(endpoint[side+'age'])
                    err.append(abs(endpoint[side+'source_sec']-.9))
                    revolver=model in ('HG05','HG06')
                    require(endpoint[side+'reloading'] and endpoint[side+'source_length']>0 and endpoint[side+'loader']==endpoint[side+'revolver']==revolver,k)
                require(min(age)>2.5 and max(err)<.06,'clock drift')
            healthy &= good
        out[k].append(dict(index=i,rejoin=i>=36,passed=healthy,age=age,sourceError=err))
    print(name,len(host),'exchanges',sum(z['passed']for q in out.values()for z in q),'passed')
    save(name+'-result',dict(queue=report,receipt=receipt,files={k:sha(folder/(k+'.json')) for k in ['host','client','rejoin','receipt']},pairs=dict(out)))
if __name__=='__main__':
    mode,name=sys.argv[1:]
    if mode=='build':switches(int(name))
    elif mode=='body':body(name)
    elif mode=='wire':wire(name)
    else:raise ValueError(mode)
