"""Read R4 receipts. No UE startup, asset update or spreadsheet writes."""
from collections import Counter,defaultdict
from pathlib import Path
import sys, re
root=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(root/'Tools/AssetHygiene/CloseoutBoard'))
from manage import load,write,sha
doc=root/'Docs/Production/PistolFinal-R4-20270101'
work=root/'Work/PistolFinal-R4-20270101'
old=root/'Docs/Production/PistolChecks-R2-20270101'
def must(ok,msg):
    if not ok:raise ValueError(msg)
def save(name,data):
    p=doc/(name+'.json')
    if p.exists():must(data==load(p),name)
    else:write(p,data)
def build(n):
    j=load(work/('build'+n+'.json'))
    must(j['State']=='Succeeded'and j['ProofStatus']in ('Ready','Revalidated')and j['Isolated']and j['DevLane'],j.get('State'))
    must(not j['InputMismatches']and not j['LayoutMismatches']and not j['SourcesChanged'],'source changed')
    sources=load(doc/('source-v'+n+'.json'))
    for k,v in sources.items():
        must(sha(root/k)==sha(root/'Work/V4/Dev'/k)==v['after'],k)
        text=(root/k).read_text('utf8')
        must('RetiredSources'not in text and 'Y:/'not in text,k)
    reduced={k:j.get(k)for k in ('Batch','State','Publication','ProofStatus','LinkedModule','LinkActual','Isolated','DevLane','Reused','ChangedPaths','Log','EndedUtc','InputMismatches','LayoutMismatches')}
    save('build-v'+n,dict(build=reduced,sources=sources,receipt=sha(work/('build'+n+'.json'))))
    print('build',reduced['Batch'],len(sources),reduced['Publication'])
def ticket(name):
    q=load(doc/'tickets.json')[name]
    p=root/'Saved/BuildEditor/QueueV2/Results'/(q+'.json')
    data=load(p)
    return dict(batch=q,sha=sha(p),**{k:data.get(k)for k in ('Kind','State','ExitCode','RuntimeBatch','StartedUtc','EndedUtc')})
def source(name):
    data=load(doc/(name+'.json'))
    errors=[r['case']for r in data['checks']if not r['passed']]
    must(data['failures']==len(errors),'count')
    print(name,'assertions',len(data['checks']),'failures',len(errors),Counter(q.split('/')[-1]for q in errors).most_common(6),errors[:3])
    return data
def books(name):
    data=source(name);cases=defaultdict(list)
    for stmt in data['checks']:cases[stmt['case'].split('/')[0]].append(stmt)
    must(set(cases)=={x[0]for x in load(doc/'prior.json')['rows']if x[1]=='PI-EDGE'},'wrong pairs')
    proof={}
    for k,group in cases.items():
        for slot in ['6','9']:
            checks=[r['case'].split('/',2)[2]for r in group if r['case'].split('/')[1]==slot]
            needed=[direction+'/'+op for direction in ['gun-first','book-first'] for op in
                    ['bag rollback','drag','quick target','authority rollback','warehouse','compartment','other loadout']]
            needed+=['swap rollback','gun plus offhand book','torch still allowed','reverse valid','legacy recovery','invalid profile rejected']
            must(all(any(x.startswith(op)for x in checks)for op in needed),[k,slot,checks])
        proof[k]=dict(passed=all(z['passed']for z in group),count=len(group),failed=[z for z in group if not z['passed']])
    save(name+'-result',dict(queue=ticket(name),cases=proof,sha=sha(doc/(name+'.json'))))
def drum(name):
    data=source(name)
    grouped=defaultdict(list);points=defaultdict(list)
    for x in data['checks']:
        if '+' not in x['case']:must(x['passed'],x);continue
        grouped[x['case'].split('/sprint/')[0].rstrip('/').split('/')[0]].append(x)
    for x in data['observations']:
        if 'fraction'in x:points[x['case'].split('/')[0]].append(x)
    out={}
    for index,samples in points.items():
        key=samples[0]['case']
        _,pair,skin,mask,_=key.split('/')
        a,b=pair.split('+')
        must((not(int(mask)&1)or a=='ue_g18')and(not(int(mask)&2)or b=='ue_g18'),key)
        must(set(q['fraction']for q in samples)=={i/64 for i in range(65)},key)
        checks=grouped[index]
        must(any(x['case'].endswith('/seated drum hands and body')for x in checks),key)
        fail=[s for s in checks if not s['passed']]
        worst={k:max(s[k] for s in samples)for k in ('left_part_depth','right_part_depth','left_arm_depth','right_arm_depth','left_gun_depth','right_gun_depth')}
        out[index]=dict(case=key,skin=skin,hands=int(mask),samples=len(samples),maximum=worst,failures=fail,passed=not fail)
    print('drum cases',len(out),'frames',sum(q['samples']for q in out.values()),'bad',[k for k,q in out.items()if not q['passed']])
    must(out and set(grouped)==set(points),'incomplete cases')
    save(name+'-result',dict(queue=ticket(name),cases=out,sha=sha(doc/(name+'.json'))))
def laser(name):
    folder=doc/name;record=load(folder/'receipt.json');q=ticket(name)
    must(record['ticket']==q['batch'],'wrong process group')
    host,peer,rejoin=[load(folder/(x+'.json'))['cases'] for x in ('host','client','rejoin')]
    print('laser',len(host),len(peer),len(rejoin),record['passed'])
    must(len(host)==12 and len(peer)==len(rejoin)==6,'incomplete exchange')
    runs=[]
    for i,(h,c)in enumerate(zip(host,peer+rejoin)):
        must(h['phase']==c['phase']==i%6 and h['client_observer']==c,i)
        good=True
        for view in (h,c):
            good &= view['passed']and all(view.get('laser_remote_'+s)and view.get('body_matches_'+s)and view.get('device_matches_'+s)and view.get('rig_'+s+'_matches')for s in ('0','1'))
            if good:must(view['instance_0']!=view['instance_1']and view['device_'+str(int(i%6<3))]=='SM_BL01_PIT_VIPER2011_1',i)
        runs.append(dict(phase=i%6,join=i>=6,passed=good,body=h.get('body_0'),blessedHand=int(i%6<3)))
    print('failed',[(x['phase'],x['join'])for x in runs if not x['passed']])
    save(name+'-result',dict(queue=q,receipt=record,tests=runs,hashes={n:sha(folder/(n+'.json'))for n in ('host','client','rejoin','receipt')}))
if __name__=='__main__':
    {'build':build,'book':books,'drum':drum,'laser':laser}[sys.argv[1]](sys.argv[2])
