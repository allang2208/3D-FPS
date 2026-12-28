"""Report actual switch timing, mounted receivers, observer identities and movement warnings."""
from manifest import *
from collect import rows
import re,numpy as np
from collections import Counter,defaultdict
def pt(v):
    if not v:return None
    return [float(round(x,3))for x in np.percentile(v,[50,95,100])]
def examine(folder):
    d=Path(folder)
    m=load(d/'metrics.json')
    res=dict(job=d.name,module=m['hash'],cases=len(m['cases']),authority=m.get('authority'),roles={},issues=m['issues'],stats=m['totals'],geometry=m['surface'])
    for f in d.glob('*.log'):
        role=f.stem
        if role not in ('dedicated','host','guest','rejoin'):continue
        s=f.read_text('utf8',errors='replace')
        z=list(rows(f.with_suffix('.csv')))if f.with_suffix('.csv').exists()else []
        ready=[dict(kind=k,key=item,wait=float(wait),bind=float(bind))for k,item,wait,bind in re.findall(r'SWITCH_READY kind=(\w+) item=(\S+) waitMs=([\d.]+) bindMs=([\d.]+)',s)]
        commits=[dict(index=int(i),gun=gun,ms=float(ms),pending=int(p))for i,gun,ms,p in re.findall(r'SWITCH_COMMIT \w+ slot=(\d+) gun=(\S+) ms=([.\d]+) pending=(\d+)',s)]
        mounts=[dict(id=i,gun=g,path=p)for i,g,p in re.findall(r'SWITCH_WORLD instance=(\S*) gun=(\S+) mesh=(\S+) registered=1',s)]
        touched=[x for x in m['cases']if x['role']==role]
        times=[]
        for case in touched:
            frames=[r for r in z if r['index']==case['slot'] and r['phase']not in ('done','warmup')]
            gap=[(a['time']-b['time'])*1000 for a,b in zip(frames[1:],frames)]
            requests=[r for r in ready if r['key'].split('|')[0]==case['instance']]
            streaming=[x for x in frames if x['phase'] in ('weapon_streaming','loadout','glove_streaming','streaming','await_use')]
            times.append(dict(tag=case['tag'],slot=case['slot'],instance=case['instance'],frames=len(frames),gaps_ms=pt(gap),stalled=sum(x>=100 for x in gap),remote=case['remote'],world=any(a['id']==case['instance'] for a in mounts),
                pending_frames=len(streaming),invisible_pending=sum(r['visible']==0 for r in streaming),weapon_ready=requests))
        deltas=[(b['time']-a['time'])*1000 for a,b in zip(z,z[1:]) if a['phase']not in ('done','warmup')]
        waits=re.findall(r'Waiting for skinned assets to be ready [^\n]*?\(([^\)]+)\)',s)
        relevant=[x for x in waits if any(w in x for w in ['HK416_Manny','HK416_Heavy','HK416_Silent','PKM_Manny','M249_V7','SVD_ModularStock','M24_Motion','LMG201_Cover10','Super90_MW19','SK_M870_MW19','SK_A762_Manny','SK_ASH12_'])]
        queues=s.count('Hit limit of 96 saved moves')
        simulation=s.count('MPTEST sim frozen')
        expires=s.count('ServerMove: TimeStamp expired')
        rec=dict(overflows=queues,stale=expires,stops=simulation,network_failures=s.count('Network Failure:'),blocked_receivers=relevant,
            bind=pt([r['bind']for r in ready if r['kind']=='view']),latency=pt([r['wait']for r in ready if r['kind']=='view']),
            ready=ready,commit=pt([r['ms']for r in commits]),commits=commits,world=mounts,cases=times,gaps_ms=pt(deltas),
            over100=sum(x>100 for x in deltas),over500=sum(x>500 for x in deltas),active=len(deltas),cycles=re.findall(r'SWITCH_SLOT_APPLIED (.+)',s),
            errors=[ln[:220]for ln in s.splitlines()if 'SWITCH_TIMEOUT'in ln or 'ARM_EQUIP_REFUSED'in ln or 'SWITCH_SLOT_TIMEOUT'in ln or 'Ensure condition failed:' in ln])
        queue_samples=[x for x in z if x.get('savedMoves',-1)>=0]
        rec.update(queue_samples=len(queue_samples),queue=pt([x['savedMoves']for x in queue_samples]),limit=sorted({x['moveLimit']for x in queue_samples}),
            ack_age_ms=pt([1000*x['ackAge']for x in queue_samples if x['ackAge']>=0]),peaks=[{k:x[k]for k in ('time','index','phase','savedMoves','ackAge')}for x in sorted(queue_samples,key=lambda x:-x['savedMoves'])[:4]])
        res['roles'][role]=rec
    return res
def describe(run):
    m=examine((D/'Closeout7/Peers'/run[3:])if run.startswith('r7-')else V/'Peers'/run)
    print(run,'cases',m['cases'],'issues',str(m['issues'])[:140])
    for role,r in m['roles'].items():
        print(' ',role,'overflow',r['overflows'],'moves',r['queue'],'stale',r['stale'],'sync',len(r['blocked_receivers']),'commit',r['commit'],'bind',r['bind'],'gaps',r['gaps_ms'],'world',len(r['world']))
    return m
if __name__=='__main__':
    for run in sys.argv[1:]:
        result=describe(run)
        if __import__('os').environ.get('SWITCH_RECORD')=='1':
            save(V/(run+'-stats.json'),result)
