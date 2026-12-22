"""Read only events emitted by the isolated Entry server and remote controller."""
import json,sys,re
from pathlib import Path
root=Path(sys.argv[1])
checks=[]
def check(what,ok,observed):
    checks.append(dict(check=what,passed=bool(ok),result=observed))
def read(role):
    log=(root/(role+'.log')).read_text(encoding='utf8',errors='replace')
    problem=[s[:200] for s in log.splitlines() if re.search('Ensure condition failed|Assertion failed|Fatal error:|Cycle detected|DrownedNun: missing|failed to compile Material|missing usage flag',s,re.I)]
    check(role+' engine diagnostics',not problem,problem[:6])
    return [(k,dict(re.findall(r'(\w+)=([^ ]+)',row))) for k,row in re.findall(r'\b(?:DN|BH)_(\w+) (.*)',log)]
def find(log,tag,**kw):
    return [m for k,m in log if k==tag and all(m.get(name)==str(v) for name,v in kw.items())]
def vals(log,tag,key,**kw):return [e[key] for e in find(log,tag,**kw)]
host=read('host');guest=read('guest')
meta=json.loads((root/'host.json').read_text(encoding='utf-8-sig'))
client=json.loads((root/'guest.json').read_text(encoding='utf-8-sig'))
ds='-server' in meta['args']
weak='-BriarLag' in meta['args']
check('pinned peers',meta['module']==client['module'] and len(meta['module'])==64,meta['module'])
check('F6 and server completion',find(host,'LISTEN',nun=1,f6=1) and find(host,'END',ok=1),find(host,'LISTEN'))
if weak:check('packet simulation active on both peers',all(find(x,'NET',lag=60,loss=3) for x in [host,guest]),find(guest,'NET'))
check('client assets',find(guest,'READY',clips=10,sounds=25,data=1,shield=1),find(guest,'READY'))
check('damage issued by authority only',not find(guest,'DAMAGE'),find(guest,'DAMAGE'))
cases={int(r['stage']):r for r in find(host,'CASE')}
done={int(r['stage']):r for r in find(host,'DONE')}
accepted={};current=-1
for k,row in host:
    if k=='CASE':current=int(row['stage'])
    if k=='TAKEN':accepted.setdefault(current,[]).append(row)
check('all scenarios',len(cases)==13 and len(done)==13,len(done))
if ds:check('no flow cache or audio cues on dedicated',not find(host,'SOUND') and all(c['data']==c['sounds']=='0' for c in cases.values()),find(host,'READY'))
for idx,(tag,aid,n) in enumerate([('Drive',6,1),('Drive',6,1),('Crescent',7,1),('Votive',8,1),('Volley',9,3),('Volley',9,3),('Crescent',7,0)]):
    case=cases.get(idx,{})
    seq=case.get('serial','-1')
    check(str(idx)+' '+tag+' selected',case.get('action')==str(aid) and case.get('start')=='1',case)
    poses=find(guest,'POSE',serial=seq)
    check(str(idx)+' '+tag+' on replica',len(poses)==1 and poses[0]['clip']=='A_DN_'+tag,poses)
    hits=find(host,'DAMAGE',stage=idx)
    check(str(idx)+' positive server receipts',len(accepted.get(idx,[]))==n and all(float(h['accepted'])>0. for h in accepted.get(idx,[])),accepted.get(idx,[]))
    check(str(idx)+' accepted damage count',len(hits)==n,hits)
    if n:
        prev=int(done.get(idx-1,{}).get('push','0'));cur=int(done.get(idx,{}).get('push','0'))
        check(str(idx)+' knockback count',cur-prev==n,cur-prev)
    if idx in (4,5):
        marks=[x for x in vals(guest,'SOUND','id',serial=seq) if x in ['Lance','LanceHeavy']]
        check(str(idx)+' three launch cues',marks==['Lance','Lance','LanceHeavy'],marks)
    if idx==3:
        times=[float(v) for v in vals(guest,'SOUND','time',serial=seq) if float(v)>1.8]
        check('all nine successive wells',len([s for s in find(guest,'SOUND',serial=seq) if s['id'] in ('Font','FontDeep')])==9,times)
        check('900 cm well reach and accelerated time',len(hits)==1 and 2.38<=float(hits[0]['t'])<=2.84,hits)
flight=[int(x) for x in vals(guest,'BOLT','mask')]
check('all three flying rounds on remote',all(any(v&bit for v in flight) for bit in [1,2,4]),flight)
for idx,wanted in ((7,[0,0,300]),(8,[0,0,0]),(10,[0,0,300])):
    v=[float(x) for x in vals(host,'PRESSURE','hp',stage=idx)]
    check('distinct rounds and cooldown '+str(idx),v==wanted,v)
blocks=find(host,'BLOCK')
check('live and rewind, shield consumed without body spill',len(blocks)==2 and all(b['live']==b['rewind']=='1' and float(b['body'])==0 for b in blocks) and [float(b['ward']) for b in blocks]==[180.,0.],blocks)
check('one received wave damage event',len(accepted.get(7,[]))==1 and float(accepted[7][0]['push'])==90.,accepted.get(7,[]))
check('one damaging ring',len(find(host,'DAMAGE',stage=7))==1 and len(find(guest,'RING',sectors=48))==1,find(guest,'RING'))
check('no accepted damage on cooldown or expiry',not any(accepted.get(i,[]) for i in (8,9,10)),[accepted.get(i,[]) for i in (8,9,10)])
check('timed ward no second ring',done.get(10,{}).get('ring')==done.get(7,{}).get('ring') and done.get(10,{}).get('ward')=='0.0' and not find(host,'DAMAGE',stage=10),done.get(10))
hud=find(guest,'HUD')
check('client shield meter', [float(e['value']) for e in hud]==[0,300,180,0,300,0] and all(int(e['visible'])==(float(e['value'])>0) for e in hud),hud)
for idx,tag in [(11,'Push'),(12,'Death')]:
    poses=find(guest,'POSE',serial=cases.get(idx,{}).get('serial','-1'))
    check(tag+' replica',any(row['clip']=='A_DN_'+tag for row in poses),poses)
summary=dict(mode='dedicated' if ds else 'listen',weak=weak,module=meta['module'],passed=sum(q['passed'] for q in checks),total=len(checks),checks=checks)
(root/'results.json').write_text(json.dumps(summary,indent=2),encoding='utf8')
print(root.name,summary['passed'],len(checks))
for q in checks:
    if not q['passed']:print(q)
