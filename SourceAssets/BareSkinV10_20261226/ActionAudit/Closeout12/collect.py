"""Checks official binaries, frame telemetry, positional controls and actual peer identities."""
from pathlib import Path
import collections,csv,hashlib,json,re,sys
S=Path(__file__).resolve().parent
P=S.parents[3]
D=P/'Work/BareSkinV10_20261226/ActionAudit/Live/Official/Closeout12'
def sha(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def load(p):return json.loads(p.read_text('utf-8-sig'))
def rows(p):
    string={'gun','phase','asset','clip','bodyId','body','expected','remoteId','remote','bodyType','leader'}
    for r in csv.DictReader(p.open(encoding='utf-8-sig')):
        if None in r or None in r.values():continue
        yield {k:(v if k in string else float(v) if '.'in v else int(v))for k,v in r.items()}
def metrics(rs):
    out={k:sum(r[k]for r in rs)for k in ('bad','hidden','checked','mismatch','stock','worldBanks','bodyBad','remoteBad','consuming','throwing')}
    out['frames']=len(rs)
    out['maxWeightDiff']=max((r['peakWeightError']for r in rs),default=0)
    out['peakArmDeviationCM']=max((r['armDeviationCM']for r in rs),default=0)
    out['missing']=sum(r['visible']==0 and r['own']and r['phase']not in ('warmup','done')for r in rs)
    out['noJC']=sum(r['visible']>r['jc'] for r in rs)
    out['residualOtherPlayer']=sum(bool(r['remoteActive']and r['own']) for r in rs)
    out['mismatchedBank']=sum(r['active']!=r['tracked']for r in rs)
    out['foldsActive']=sum(r['active']>0 for r in rs)
    out['followerFrames']=sum(bool(r['followers'])for r in rs)
    out['femaleFrames']=sum(r['bodyType']=='kaitlin'for r in rs)
    out['transferFrames']=sum(r['transfer']>0 for r in rs)
    out['gestureFrames']=sum(r['gesture']>0 for r in rs)
    out['sprintFrames']=sum(bool(r['bodySprint']or r['sprint']>0)for r in rs)
    out['motionFrames']=sum(r['speed']>10 for r in rs)
    out['blendFrames']=sum(any(.0001<r[k]<.9999 for k in ('aim','action','sprint','transit','handoff','transfer'))for r in rs)
    if rs and 'armMicros'in rs[0]:
        import numpy as np
        for k in ('gloveViews','gloveControls','gloveStale','gloveActive'):out[k]=sum(r[k]for r in rs)
        active=[r['armMicros'] for r in rs if r['own']and r['visible'] and r['armMicros']>0 and r['phase'] not in ('warmup','done')]
        out['measured']=len(active)
        if active:out['cpu_us_p50_p95_p99']=np.percentile(active,[50,95,99]).round(2).tolist()
    return out
def geometry(d):
    import numpy as np
    data=[]
    for peer in d.glob('*.csv'):
        file=peer.with_suffix('.geometry')
        if '-NullRHI' in load(d/(peer.stem+'-launch.json'))['args']:
            continue
        assert file.is_file(),file
        rows=[]
        for r in csv.reader(file.open(encoding='utf-8-sig')):
            assert len(r)==13,r
            indices=[int(i)for i in r[12].split('|') if i]
            assert int(r[4])==len(indices)
            x=dict(role=file.stem,frame=int(r[0]),mesh=r[1],mask=int(r[2]),before=int(r[3]),after=int(r[4]),w0=int(r[5]),w1=int(r[6]),peak=float(r[7]),face=int(r[8]),travel=float(r[9]),us=float(r[10]),steps=int(r[11]),indices=indices)
            rows.append(x)
        assert rows,file
        data.extend(rows)
    def fold(rs):
        r={k:sum(x[k]for x in rs)for k in ['before','after','w0','w1']}
        return dict(**r,poses=len(rs),bad_poses=sum(bool(x['after'])for x in rs),max_projection_mm=max(x['peak']for x in rs),max_travel_mm=max(x['travel']for x in rs),
                    time_us_p50_p95_p99=np.percentile([x['us']for x in rs],[50,95,99]).round(2).tolist(),worse=sum(x['before']<x['after']for x in rs))
    out=dict(total=fold(data),roles={p:fold([x for x in data if x['role']==p])for p in sorted(set(x['role']for x in data))},
        assets={m:fold([x for x in data if x['mesh']==m])for m in sorted(set(x['mesh']for x in data))},residual=[x for x in data if x['after']])
    (d/'geometry.json').write_text(json.dumps(out,indent=1))
    print('geometry',d.name,out['total'],len(out['assets']))
    return out
def analyze(name,partial=False):
    d=D/name;meta=load(d/'build-proof.json')
    assert meta['module']==(d/'module.txt').read_text().strip().lower()==sha(d/'Runtime/Binaries/Win64/UnrealEditor-FPSGAME.dll')
    dedicated=(d/'dedicated.log').exists()
    allrows={p.stem:list(rows(p)) for p in d.glob('*.csv')}
    checks={};cases=[]
    for role,rs in sorted(allrows.items()):
        args=load(d/(role+'-launch.json'))['args']
        recipe=next(a.split('=')[1]for a in args if a.startswith('-ArmList=')).split('+')
        log=(d/(role+'.log')).read_text(errors='replace')
        expected=(d/'Runtime/Binaries/Win64/UnrealEditor-FPSGAME.dll').as_posix()
        lag=80 if '-LagTest'in args else 0
        loadok=any("InternalLoadLibrary: 'FPSGAME'"in l and expected in l.replace(chr(92),'/')for l in log.splitlines())
        status=dict(loaded=loadok,complete='ARM_LIVE_COMPLETE' in log,lag=lag,loss=2 if lag else 0,udp=log.count('LogNet: Join succeeded:'),
            configured=f"ARM_LIVE_NET lag={lag} loss={2 if lag else 0}"in log,netFailures=log.count('Network Failure:'),
            ensure=log.count('Ensure condition failed'),rejected=log.count('MPTEST rejected'),movementBase=log.count('ClientAdjustPosition_Implementation could not resolve'),
            actorFrames=metrics(rs),order=[r['frame']for r in rs]==list(range(len(rs))),
            starts=len(re.findall(r'ARM_LIVE_EQUIP .+ commit=1 ',log)),grant=len(re.findall(r'ARM_WATER_AUTHORITY [0-9A-F]+ 1',log)))
        checks[role]=status
        others=[r for key,other in allrows.items() if (key=='host')!=(role=='host') for r in other]
        for i,tag in enumerate(recipe):
            frames=[r for r in rs if r['index']==i and r['phase']not in ('done','warmup')]
            if not frames:
                if partial:continue
                raise RuntimeError((role,i,tag))
            instance=frames[0]['expected']
            seen=[o for o in others if instance and o['remoteId']==instance]
            summary=metrics(frames)
            cases.append(dict(role=role,slot=i,tag=tag,instance=instance,scenario=frames[0]['gun'],metrics=summary,remote=len(seen),
                remote_actions=sorted(set(r['remoteAction']for r in seen)),local_actions=sorted(set(r['bodyAction']for r in frames)),
                remote_defs=sorted(set(r['remote']for r in seen)),assets=dict(collections.Counter(r['asset']for r in frames)),
                phases=dict(collections.Counter(r['phase'] for r in frames)),clips=sorted(set(r['clip']for r in frames if r['clip']and r['clip']!='None'))))
        if not partial:
            assert loadok and status['configured'] and status['complete'] and status['order'] and status['starts']==len(recipe),(role,status)
    result=dict(run=name,hash=meta['module'],peers=checks,cases=cases,totals=metrics([r for rs in allrows.values()for r in rs]))
    issues={k:v for k,v in result['totals'].items()if k in ('bad','hidden','mismatch','worldBanks','bodyBad','remoteBad','missing','noJC','residualOtherPlayer','mismatchedBank')and v}
    for peer,obs in checks.items():
        for n in ['netFailures','ensure','rejected','movementBase']:
            if obs[n]:issues[peer+'_'+n]=obs[n]
    absent=[c['role']+' '+c['tag']for c in cases if not c['remote'] and c['tag']!='unarmed']
    if absent and not dedicated:issues['unmatched']=absent
    if dedicated:
        log=(d/'dedicated.log').read_text(errors='replace')
        sync=re.findall(r'ARM_SERVER_EQUIP (\S+) (\w+)',log)
        fin=re.findall(r'ARM_SERVER_FINAL frames=(\d+) invalid=(\d+) synced=(\d+)',log)
        if not partial:
            assert len(fin)>=1 and int(fin[-1][0])>0 and int(fin[-1][1])==0 and int(fin[-1][2])>0,fin
            result['authority']=dict(frames=int(fin[-1][0]),invalid=int(fin[-1][1]),synced=int(fin[-1][2]),weapons=sync)
            for case in cases:
                case['server_match']=case['instance'] in [s[1] for s in sync]
                if not case['server_match']:issues[case['tag']]='not received by dedicated server'
            for marker in ('Ensure condition failed','Network Failure:','MPTEST rejected'):
                if marker in log:issues['server '+marker]=log.count(marker)
    if result['totals'].get('gloveStale',0):issues['gloveStale']=result['totals']['gloveStale']
    if not partial and any(c['tag']=='svd' for c in cases) and any('-AuditBlueSvd'in load(d/(r+'-launch.json'))['args']for r in allrows):
        if not result['totals'].get('gloveActive')or not result['totals'].get('gloveControls'):issues['blue']='missing active SVD glove'
    if not partial and 'armMicros'in next(iter(allrows.values()))[0] and not result['totals']['measured']:issues['timing']='no visible samples'
    for case in cases:
        if case['tag'] in ('drink','eat') and not case['metrics']['consuming']:
            issues[case['role']+'_'+case['tag']]='no active use frames'
    result['issues']=issues
    if not partial:
        exits=load(d/'exits.json')
        assert len(exits)==len(checks)+int(dedicated)>=2 and all(x['exit']==0 for x in exits)
        if not dedicated:assert checks['host']['udp']>=len(checks)-1
        result['exits']=exits
        # A headless peer has no rendered surface. Its copy of the CPU pose,
        # queue and replication telemetry remains usable independently.
        null=all('-NullRHI' in load(d/(r+'-launch.json'))['args'] for r in allrows)
        if null:
            result['surface']=None
        else:
            shapes=geometry(d)
            result['surface']=shapes['total']
            if shapes['total']['after']:result['issues']['folds']=shapes['total']['after']
        (d/'metrics.json').write_text(json.dumps(result,indent=1))
    print(name,len(cases),'rows',result['totals'],'issues',issues,flush=True)
    return result
if __name__=='__main__':
    for n in sys.argv[1:]:
        if n!='--partial':analyze(n,'--partial'in sys.argv)
