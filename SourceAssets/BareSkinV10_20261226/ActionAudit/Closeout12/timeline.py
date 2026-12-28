"""Separate a game-thread pause from the latency of asynchronous presentation."""
from measure import *
import datetime
def stamp(s):
    return datetime.datetime.strptime(s[:19],'%Y.%m.%d-%H.%M.%S').timestamp()+int(s[20:23])/1000
def markers(f):
    for line in f.read_text('utf8',errors='replace').splitlines():
        if 'SWITCH_' in line or 'ARM_LIVE_EQUIP' in line or 'Hit limit' in line:
            m=re.match(r'\[([\d.:-]+)\]\[\s*(\d+)\].*?(SWITCH_\w+|ARM_LIVE_EQUIP|Hit limit) (.+)',line)
            if m:yield stamp(m[1]),int(m[2]),m[3],m[4]
def cases(d):
    m=load(d/'metrics.json')
    logs={p.stem:list(markers(p)) for p in d.glob('*.log')}
    frames={p.stem:list(rows(p))for p in d.glob('*.csv')}
    for case in m['cases']:
        role=case['role'];slot=case['slot'];instance=case['instance']
        zs=frames[role]
        source=[(t,f,l)for t,f,k,l in logs[role]if k=='ARM_LIVE_EQUIP'and l.startswith(f'{role} {slot} ')]
        if not source:continue
        t,f,line=source[0]
        start=next((n for n,x in enumerate(zs)if x['index']==slot),None)
        if start is None:continue
        phase=[x for x in zs[start:]if x['index']==slot]
        gaps=[round((b['time']-a['time'])*1000,2) for a,b in zip(zs[max(0,start-1):],zs[start:])][:len(phase)]
        own=[x for x in phase if x['asset'] and x['phase']not in ('loadout','weapon_streaming','glove_streaming','streaming','warmup','done')and x['visible']]
        stable=[r for r in own if r['phase']!='equip']
        meshes=Counter(r.get('leader',r['asset']) for r in stable)
        commands=[(t0,l)for t0,f0,k,l in logs[role] if k=='SWITCH_COMMIT'and l.startswith(f'{role} slot={slot} ')]
        commit=float(re.search(r'ms=([\d.]+)',commands[0][1])[1])if commands else None
        deadline=next((t0 for t0,_,k,l in logs[role]if k=='ARM_LIVE_EQUIP'and l.startswith(f'{role} {slot+1} ')),float('inf'))
        other='host' if role!='host'else 'guest'
        bindings=[(round((s-t)*1000),l.split('mesh=')[-1].split()[0].split('.')[-1])for s,_,k,l in logs.get(other,[]) if k=='SWITCH_WORLD'and 'registered=1'in l and f'instance={instance} ' in l and instance and s>=t-.05 and s<deadline]
        applies=[round((s-t)*1000)for s,_,k,l in logs[role]if k=='SWITCH_SLOT_APPLIED'and f'index={slot} 'in l]
        readies=[(round((s-t)*1000),float(l.split('bindMs=')[1]))for s,_,k,l in logs[role] if k=='SWITCH_READY'and instance and 'item='+instance+'|'in l and s>=t-.01 and s<deadline]
        yield dict(role=role,index=slot,tag=case['tag'],instance=instance,frame_agrees=zs[start]['engineFrame']%1000==f,commit_ms=commit,first_frame_ms=gaps[0]if gaps else None,peak_ms=max(gaps,default=None),ready=readies,cycle_ms=applies,observed_bindings=bindings,active_meshes=dict(meshes),remote_frames=case['remote'],hidden=case['metrics']['missing'])
def show(d):
    for x in cases(d):
        print(x['role'],x['index'],x['tag'],x['commit_ms'],x['first_frame_ms'],x['peak_ms'],x['ready'][:1],x['cycle_ms'],x['observed_bindings'][:1],list(x['active_meshes'])[:2])
if __name__=='__main__':
    for s in sys.argv[1:]:show((D/'Closeout7/Peers'/s[3:])if s.startswith('r7-')else V/'Peers'/s)
