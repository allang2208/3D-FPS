"""Match each trigger to physical terminal, presentation, pool acquisition and last submitted mesh tip."""
from pathlib import Path
import math, statistics as st, csv, sys, collections, json
base=Path('F:/FPSGAMEData/ArtReviews/BallisticTracerCapsule/TurretFlightStress-20261228')
def pct(v,q=.95):
    return sorted(v)[math.ceil(len(v)*q)-1] if v else 0
def mean(v):
    return st.fmean(v) if v else 0
def analyze(run):
    def read(name):
        with (run/(name+'.csv')).open() as f:
            return [{k:(v if k=='event' else float(v)) for k,v in row.items()} for row in csv.DictReader(f)]
    info=json.loads((run/'run.json').read_text())['options']
    cpus=read('cpu') if (run/'cpu.csv').exists() else []
    probes=info.get('probes','').split(',')
    stages=read('stages')
    server=read('host-events')
    shots=[x for x in server if x['event']=='S']
    network=any(x['event']=='N' for x in server)
    print(run.name,info['mode'],info['weapon'],'moving' if info['moving'] else 'fixed')
    rows=[];problems=[]
    for role in ['host','client']:
        if not (run/(role+'-events.csv')).exists():continue
        events=read(role+'-events')
        frames=read(role+'-frames')
        grouped=collections.defaultdict(list)
        for x in events+[e for e in server if e['event'] in 'HN' and role!='host']:
            grouped[x['tower'],x['phase'],x['event']].append(x)
        render='-nullrhi' not in json.loads((run/(role+'-argv.json')).read_text())
        print(role,'D3D' if render else 'null',' N fps p95ms game draw gpu peak | S H C budget planned O D seen dup err>5 p95cm maxcm towersDisplayed latencyP95ms | probe world_ms cpuMs/s KB/s lost I R stale p95age')
        for stage in stages:
            b,e,n=stage['begin'],stage['end'],int(stage['towers'])
            f=[x for x in frames if b<=x['t']<e]
            if not f:continue
            v=lambda key:[x[key] for x in f]
            perf=[1000/mean(v('wall_ms')),pct(v('wall_ms')),mean(v('game_ms')),mean(v('draw_ms')),mean(v('gpu_ms')),max(v('live'))]
            S=H=C=B=P=O=D=V=dup=bad=orphan=zero=0
            I=R=N=stale=deferred=resumed=0;ages=[];tend=[];first=[];counts=collections.Counter()
            err=[];lag=[];seen=set();towers=set()
            for s in shots:
                t=s['t']
                if not b<=t<e-.45:continue
                S+=1;towers.add(s['tower'])
                def match(kind):
                    return [a for a in grouped[s['tower'],s['phase'],kind] if -.002<=a['t']-t<=1.0]
                h,c,o,d=map(match,'HCOD')
                incoming,confirmed=map(match,'IR')
                sent=len(match('N')) if network else 1
                N+=sent
                if match('Q'):
                    deferred+=1
                    resumed+=bool(o)
                I+=len(incoming);R+=len(confirmed)
                ages.extend(i['mask'] for i in incoming)
                stale+=sum(i['mask']>220 for i in incoming)
                if o:first.append((o[0]['t']-t)*1000)
                if confirmed and h:tend.append((confirmed[0]['t']-h[0]['t'])*1000)
                H+=len(h);C+=len(c);O+=len(o);D+=len(d)
                B+=sum(1 for a in c if a['mask']>=0 and not int(a['mask'])&1)
                planned=any(a['mask']>0 and int(a['mask'])&1 for a in c)
                P+=planned;dup+=max(0,len(o)-1)
                orphan+=bool(o and not planned)
                if c:lag.append((c[0]['t']-t)*1000)
                if o:seen.add(s['tower']);counts[int(s['tower'])]+=1
                V+=sum(a['a']>0 for a in d)
                zero+=sum(a['mask']<1 for a in d)
                delta=None
                if h and d:
                    delta=math.dist([h[0][k] for k in 'xyz'],[d[0][k] for k in 'xyz'])
                    err.append(delta)
                    bad+=delta>5
                if (len(h)!=1 or (role=='client' and len(c)!=sent) or len(o)!=int(planned) or len(d)!=len(o)
                    or (delta or 0)>5 or (render and any(a['a']==0 for a in d))):
                    problems.append([role,n,t,int(s['tower']),int(s['phase']),len(h),len(c),int(planned),len(o),len(d),delta,d[0]['a'] if d else None])
            metrics=[S,H,C,B,P,O,D,V if render else None,dup,bad,pct(err),max(err,default=0),len(seen),pct(lag)]
            cpu=[r for r in cpus if b<=r['t']<e]
            work=(cpu[-1][role]-cpu[0][role])/(cpu[-1]['t']-cpu[0]['t']) if len(cpu)>1 else 0
            kb=(f[-1].get('out_bytes',0)-f[0].get('out_bytes',0))/max(.01,(f[-1]['t']-f[0]['t']))/1000
            lost=f[-1].get('out_lost',0)-f[0].get('out_lost',0)
            probe=int(probes[int(stage['stage'])]) if probes[0] else int(info.get('no_path',0))
            vals=[n]+perf+metrics+[probe,mean([x.get('world_ms',0) for x in f]),work,kb,lost,I,R,stale,pct(ages)]
            print(' '.join(str(round(a,2)) if isinstance(a,float) else str(a) for a in vals))
            rows.append(dict(zip('towers fps p95_ms game_ms render_ms gpu_ms max_live triggers impacts cues budgeted_out planned opened closed screen_stamp duplicate over5cm p95cm maxcm towers_with_path p95_cue_ms probe world_ms cpu_ms_per_s kB_s lost received confirmations stale p95_age_ms'.split(),vals),
                role=role,render=render,active=len(towers),no_samples=zero,unplanned=orphan,frames=len(f),p99_ms=pct(v('wall_ms'),.99),sent=N,net_skipped=S-N,
                p95_open_ms=pct(first),p95_confirm_ms=pct(tend),min_paths=min([counts[i] for i in towers],default=0),max_paths=max(counts.values(),default=0),deferred=deferred,resumed=resumed))
    with (run/'summary.csv').open('w',newline='') as out:
        writer=csv.DictWriter(out,fieldnames=rows[0]);writer.writeheader();writer.writerows(rows)
    with (run/'exceptions.csv').open('w',newline='') as out:
        w=csv.writer(out);w.writerow('role towers time tower phase hits cues scheduled opened closed error_cm stamp'.split());w.writerows(problems)
for name in sys.argv[1:]:
    analyze(max(base.glob(name+'*'),key=lambda a:a.name))
