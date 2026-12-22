"""Compare the authoritative combat clock with real UE replica receipts. Requires run_wire.ps1 logs."""
import re,json,sys
from pathlib import Path
root=Path(sys.argv[1])
def read(role):
    log=(root/(role+'.log')).read_text(encoding='utf-8-sig',errors='replace')
    msgs=[]
    for row in log.splitlines():
        match=re.search(r'\bBH_(\w+) (.*)',row)
        if not match:continue
        vals=dict(re.findall(r'(\w+)=([^ ]+)',match[2]))
        when=re.search(r'\[\d+\.\d+\.\d+-(\d+)\.(\d+)\.(\d+):(\d+)\]',row)
        if when:
            h,m,s,ms=map(int,when.groups())
            vals['logged_ms']=((h*60+m)*60+s)*1000+ms
        msgs.append(dict(event=match[1],**vals))
    return msgs
host=read('host');guest=read('guest')
def find(log,event,**values):
    return [x for x in log if x['event']==event and all(x.get(k)==str(v) for k,v in values.items())]
def expect(label,condition,detail):
    checks.append(dict(check=label,passed=bool(condition),result=detail))
def values(rows,key):return [x[key] for x in rows]
checks=[]
cases={x['id']:x for x in find(host,'CASE')}
meta=json.loads((root/'host.json').read_text(encoding='utf-8-sig'))
peer=json.loads((root/'guest.json').read_text(encoding='utf-8-sig'))
expect('Peers launched under same module hash',len(meta['module'])==64 and meta['module']==peer['module'],[meta['module'],peer['module']])
for role in ('host','guest'):
    trouble=[line[:220] for line in (root/(role+'.log')).read_text(errors='ignore').splitlines() if re.search('Cycle detected|Fatal error:|Assertion failed:|Ensure condition failed:|BriarHood mesh unavailable',line,re.I)]
    expect(role+' no tick cycle or runtime assertion',not trouble,trouble[:5])
ded='-server' in meta['args']
weak='-BriarLag' in meta['args']
expect('Host F6 class and global AI',bool(find(host,'LISTEN',f6=1)) and 'MONSTER_BT_READY BriarHoodMonster' in (root/'host.log').read_text(errors='ignore'),find(host,'LISTEN'))
expect('Host completed',bool(find(host,'END',ok=1)),find(host,'END'))
expect('Client art',bool(find(guest,'READY',clips=11,sounds=18)),find(guest,'READY'))
heard=set(values(find(guest,'SFX'),'id'))
library=set('StepA StepB Lift Open Draw Slice Snip Finish Contact Chain Drive Rush Brake Grunt Fall Body Drop Breath'.split())
expect('All eighteen sound events dispatched on replica',library==heard,dict(events=sorted(heard),missing=sorted(library-heard)))
expect('Authority only damage',not find(guest,'DAMAGE'),len(find(guest,'DAMAGE')))
if weak:expect('Loss / lag enabled',all(find(log,'NET',lag=60,loss=3) for log in (host,guest)),find(host,'NET')+find(guest,'NET'))
if ded:expect('Dedicated server has no audio',not find(host,'SFX'),len(find(host,'SFX')))
def rows_for(name,log,event):
    return find(log,event,seq=cases[name]['seq'])
def in_case(row,name):
    # Peers are co-located. Match wall log stamps, never partition by a deliberately skewed client GameState.
    return cases[name]['logged_ms']<=row['logged_ms']<find(host,'DONE',id=name)[0]['logged_ms']
def data(name):
    i=host.index(cases[name]);end=next((j for j in range(i,len(host)) if host[j]['event']=='DONE'),len(host))
    return host[i:end]
expected={'single':1,'five':5,'rush':1,'cover':0,'invulnerable':0,'range':0,'interrupted':2,'clear_rush':0,'mixed_bleed':1,'ai':1,'stop_rush':0,'late':5}
for name,count in expected.items():
    if name not in cases:
        expect(name+' started',False,'not observed');continue
    rows=data(name)
    hits=[x for x in find(rows,'DAMAGE',remote=1) if float(x['applied'])>0]
    expect(name+' accepted hits',cases[name]['start']=='1' and len(hits)==count and len(set(values(hits,'beat')))==count,values(hits,'applied'))
    if name=='five' and not ded:
        local=[x for x in find(rows,'DAMAGE',remote=0) if float(x['applied'])>0]
        expect('Host player hit once per cut',len(local)==5 and len(set(values(local,'beat')))==5,values(local,'applied'))
    if name in ('ai','late'):continue
    sounds=rows_for(name,guest,'SFX')
    contacts=find(sounds,'SFX',id='Contact')
    expect(name+' confirmed impact cues',len(contacts)==count,values(contacts,'pose'))
    if name in ['single','five','rush','interrupted','stop_rush','clear_rush']:
        clip='A_BriarHood_Attack'+('Clip' if name=='single' else 'Flurry' if name in ('five','interrupted') else 'Rush')
        expect(name+' guest animation',bool(rows_for(name,guest,'POSE')) and all(x['clip']==clip for x in rows_for(name,guest,'POSE')+sounds),values(rows_for(name,guest,'POSE'),'clip'))
        phases=[x for x in sounds if x['id'] in ('Finish','Snip','Rush')]
        frames={'single':[24],'five':[22,34,52,64,89],'interrupted':[22,34]}.get(name,[32])
        errors=[round(float(x['pose'])-f/60,4) for x,f in zip(phases,frames)]
        expect(name+' guest phase audio',len(phases)==len(frames) and all(-.002<=v<.16 for v in errors),errors)
        if name in ('single','five','interrupted'):
            delta=[round(float(x['at'])-f/60,4) for x,f in zip(hits,frames)]
            expect(name+' server contact phase',len(delta)==len(frames) and all(-.002<=v<.16 for v in delta),delta)
        if not ded:
            originals=rows_for(name,host,'SFX')
            expect(name+' same impact & blade count',all(len(find(originals,'SFX',id=s))==len(find(sounds,'SFX',id=s)) for s in ('Contact','Finish','Snip','Rush')),dict(host=values(originals,'id'),guest=values(sounds,'id')))
for name,count in [('single',1),('five',5),('rush',1)]:
    if name not in cases:continue
    stack=find(host,'STACK',id=name)
    expected_stack=[*range(1,count+1),*range(count-1,-1,-1)]
    observed=[int(x['stacks']) for x in stack]
    if observed and observed[0]==0:observed=observed[1:];stack=stack[1:]
    expect(name+' authority stack order',observed==expected_stack,observed)
    duration=[round(float(b['t'])-float(a['t']),3) for a,b in zip(stack[:count],stack[count:])]
    # A long authority frame may delay first HUD observation. Compare the published
    # remaining time at each change with the next removal, including the first wound.
    deadlines=[float(x['t'])+float(x['left']) for x in stack[count-1:-1]]
    ui_delta=[round(float(x['t'])-when,4) for x,when in zip(stack[count:],deadlines)]
    expect(name+' UI expiry vs published countdown',len(ui_delta)==count and all(-.003<=x<=.16 for x in ui_delta),ui_delta)
    # The status bar first sees a new stack one actor tick after the strike.
    # Calculate the actual deadline from the server damage event, not that later sample.
    accepted=[hit for hit in find(data(name),'DAMAGE',remote=1) if float(hit['applied'])>0]
    lifetimes=[round(float(drop['t'])-float(hit['at']),4) for hit,drop in zip(accepted,stack[count:])]
    expect(name+' server hit to expiry seconds',len(lifetimes)==count and all(4.999<=x<=5.16 for x in lifetimes),lifetimes)
    start=float(cases[name]['clock']);end=float(find(host,'DONE',id=name)[0]['clock'])
    local=[int(x['display']) for x in find(guest,'LOCAL') if in_case(x,name)]
    expect(name+' client stack order',local==expected_stack,local)
for name in ('down','death'):
    if name in cases:expect(name+' played',bool(rows_for(name,guest,'POSE')),values(rows_for(name,guest,'POSE'),'clip'))
# The shared editor was opened after the gameplay build. The isolated controller
# adds three warm-up actions, retaining the exact same gameplay object files.
base_controller='--base-controller' in sys.argv
skipped=('Walk','Run','Hit') if base_controller else ()
for clip in ('Idle','Walk','Run','Hit','Stun','Knockdown','GetUp','Death'):
    if clip in skipped:continue
    expect('Replica '+clip,bool(find(guest,'POSE',clip='A_BriarHood_'+clip)),len(find(guest,'POSE',clip='A_BriarHood_'+clip)))
for clip,stages in {'Idle':['Breath'],'Walk':['StepA','StepB'],'Run':['StepA','StepB'],'Hit':['Grunt'],'Stun':['Breath'],
                    'Knockdown':['Grunt','Body','Drop'],'GetUp':['Chain','Grunt','Lift'],'Death':['Fall','Drop','Body']}.items():
    if clip in skipped:continue
    sounds=values(find(guest,'SFX',clip='A_BriarHood_'+clip),'id')
    expect('Guest sound events '+clip,all(s in sounds for s in stages),sounds)
if 'clear_rush' in cases:
    move=float(find(host,'DONE',id='clear_rush')[0]['x'])-float(cases['clear_rush']['x'])
    expect('Unblocked physical displacement cm',abs(move-528)<2,round(move,2))
if 'late' in cases:
    poses=rows_for('late',guest,'POSE')
    age=max(0,float(poses[0]['sample'])) if poses else 0.
    clock=float(poses[0]['age']) if poses else 0.
    expect('Re-enter during flurry',poses and age>.8 and abs(clock-age)<.16,poses)
    phase=[float(x['pose']) for x in rows_for('late',guest,'SFX') if x['id'] in ('Snip','Finish')]
    expect('No historic snips after relevancy',len(phase)==sum(f/60>age for f in [22,34,52,64,89]),phase)
    replay=[float(x['pose']) for x in rows_for('late',guest,'SFX') if x['id']=='Contact']
    expect('No stale contact on re-entry',len(replay)==len(phase) and all(-.005<=y-x<.28 for x,y in zip(phase,replay)),replay)
if 'out_of_view' in cases:
    pulses=find(data('out_of_view'),'PULSE')
    live=list(map(int,values(pulses,'live')))
    expect('Late component resumed after second wound',pulses and int(pulses[0]['stacks'])==2 and float(pulses[0]['now'])-float(pulses[0]['at'])>.2,pulses[:1])
    expect('No retroactive bleed damage after stall',live==[1,2,2,2,2,1],live)
    expect('Both delayed wounds expired',find(host,'DONE',id='out_of_view')[0]['stacks']=='0',find(host,'DONE',id='out_of_view'))
    expect('No client bleed ticks',not find(guest,'PULSE'),len(find(guest,'PULSE')))
    for name in ('single','five','rush'):
        by_target={}
        for pulse in find(data(name),'PULSE'):
            by_target.setdefault(pulse['pawn'],[]).append(int(pulse['live']))
        expected=[4,5,5,5,5,1] if name=='five' else [1]*5
        targets=2 if name=='five' and not ded else 1
        expect(name+' accrued bleed pulses',len(by_target)==targets and all(v==expected for v in by_target.values()),by_target)
    for name in ('cover','range','invulnerable'):
        expect(name+' no wound',not find(data(name),'PULSE') and find(host,'DONE',id=name)[0]['stacks']=='0',find(host,'DONE',id=name))
if 'mixed_bleed' in cases:
    observed=[int(x['stacks']) for x in find(host,'STACK',id='mixed_bleed')]
    expect('Five-second wound leaves old wound intact',observed[-1:]==[1] and 2 in observed and not 0 in observed,observed)
if 'five' in cases:
    for name in ['single','five','rush']:
        start=float(cases[name]['clock']);end=float(find(host,'DONE',id=name)[0]['clock'])
        def stackcurves(log,event):
            seen={}
            for m in find(log,event):
                if in_case(m,name):
                    seen.setdefault(m['pawn'],[]).append(int(m['count']))
            return list(seen.values())
        tx=stackcurves(host,'TX');rx=stackcurves(guest,'RX')
        exp=[1,2,3,4,5,4,3,2,1,0] if name=='five' else [1,0]
        expect(name+' sent and received counts',exp in tx and exp in rx,dict(tx=tx,rx=rx))
        if name=='five':
            for peer,log,tag in [('guest',guest,'LOCAL'),('host',host,'LOCAL')]:
                if peer=='host' and ded:continue
                states=[int(m['display']) for m in find(log,tag) if in_case(m,name)]
                expect(peer+' five wounds visible',states==exp,states)
if 'stop_rush' in cases:
    move=float(find(host,'DONE',id='stop_rush')[0]['x'])-float(cases['stop_rush']['x'])
    expect('Stun halted rush before reaching player',0<move<200,round(move,2))
if 'ai' in cases:
    rows=data('ai')
    hits=[x for x in find(rows,'DAMAGE',remote=1) if float(x['applied'])>0]
    if hits:
        pose=find(guest,'POSE',seq=hits[0]['seq'])
        expect('AI attack reached replica',any('AttackClip' in m['clip'] for m in pose),pose)
if 'down' in cases:
    expect('Cleanse removed mixed bleed',find(host,'DONE',id='down')[0]['stacks']=='0',find(host,'DONE',id='down')[0]['stacks'])
if find(guest,'RIG'):
    for role,events in ([('guest',guest)] if ded else [('host',host),('guest',guest)]):
        rig=find(events,'RIG')
        expect(role+' collision and skeleton',bool(rig and int(rig[0]['shear'])>=0 and int(rig[0]['pelvis'])>=0 and rig[0]['bones']=='79' and rig[0]['bodies']=='20' and rig[0]['joints']=='18'),rig)
        for name,times in [('single',[24]),('five',[22,34,52,64,89]),('interrupted',[22,34])]:
            frames=rows_for(name,events,'BONES')
            snips=[];closed=False
            for frame in frames:
                gap=float(frame['gap']); t=float(frame['t'])
                if t<.12:continue  # Exclude the outgoing idle snapshot from the 95 ms blend, before the wind-up.
                if 0<gap<25 and not closed:
                    snips.append(t);closed=True
                if gap>32:closed=False
            err=[round(1000*(x-frame/60),1) for x,frame in zip(snips,times)]
            expect(role+' '+name+' physical grip closures',len(snips)==len(times) and all(abs(x)<115 for x in err),dict(count=len(snips),poses=snips,error_ms=err))
            hits=rows_for(name,events,'SFX')
            if len(snips)==len(times):
                audio=[float(x['pose']) for x in hits if x['id'] in ['Snip','Finish']]
                error=[round(1000*(x-y),1) for x,y in zip(audio,snips)]
                expect(role+' '+name+' shear sound vs closure',len(error)==len(times) and max(map(abs,error))<120,error)
        for name in ['rush','clear_rush','stop_rush']:
            frames=rows_for(name,events,'BONES')
            r=max([float(x['root']) for x in frames]+[0.])
            expect(role+' '+name+' no second root travel',len(frames)>5 and r<1.,r)
        for name in ['single','five','rush','interrupted']:
            contacts=[float(x['pose']) for x in rows_for(name,events,'SFX') if x['id']=='Contact']
            dmg=[float(x['at']) for x in find(data(name),'DAMAGE',remote=1) if float(x['applied'])>0]
            error=[round(1000*(x-y),1) for x,y in zip(contacts,dmg)]
            expect(role+' '+name+' confirmation offset in clip ms',len(error)==len(dmg) and all(-120<=e<=280 for e in error),error)
if find(guest,'RIG'):
    remaining=[float(x['left']) for x in find(guest,'LOCAL') if x['display']!='0' and any(in_case(x,key) for key in ['single','five','rush'])]
    expect('Five-second UI duration bounded',bool(remaining) and max(remaining)<5.10, max(remaining,default=0))
if weak and not base_controller:
    disabled=rows_for('single',guest,'DROP_RPC')
    expect('Single impact recovered with RPC filtered',len(disabled)==1 and len(find(rows_for('single',guest,'SFX'),'SFX',id='Contact'))==1,disabled)
    reopening=find(host,'REOPEN_HITCH')
    expect('Authority stalled between cuts three and four',reopening and 52/60<float(reopening[0]['t'])<64/60 and int(reopening[0]['requested_ms'])==170,reopening)
if find(guest,'HITCH'):
    if find(host,'SERVER_HITCH'):
        hitch=find(host,'SERVER_HITCH')[0]
        expect('Rush struck during server long frame',float(hitch['t'])<=float(find(data('rush'),'DAMAGE')[0]['at']) and int(hitch['requested_ms'])==140,hitch)
    injection=find(guest,'HITCH')[0]
    expect('Client stall before fourth cut',float(injection['before'])<64/60 and int(injection['requested_ms'])==145,injection)
elif weak and find(guest,'RIG'):
    expect('Client stall before fourth cut',False,'not injected')
alignment={}
for name in ['single','five','rush','interrupted']:
    if name not in cases:continue
    impacts=[x for x in find(data(name),'DAMAGE',remote=1) if float(x['applied'])>0]
    sounds=rows_for(name,guest,'SFX')
    hits=find(sounds,'SFX',id='Contact')
    stops=[x for x in sounds if x['id'] in ['Snip','Finish']]
    if stops:
        offsets=[round(float(y['pose'])-float(x['pose']),4) for x,y in zip(stops,hits)]
        expect(name+' contact not earlier than metal',len(hits)==len(stops) and all(v>=0 for v in offsets),offsets)
    def msdiff(a,b):return [x['logged_ms']-y['logged_ms'] for x,y in zip(a,b) if 'logged_ms' in x and 'logged_ms' in y]
    alignment[name]=dict(server_contact_seconds=values(impacts,'at'),guest_sfx_clip_seconds=values(hits,'pose'),
        guest_impact_vs_server_hit_log_ms=msdiff(hits,impacts),guest_mechanical_vs_server_hit_log_ms=msdiff(stops,impacts))
# Include non-fatal timestamps, without treating sound dispatch as an audible waveform check.
if find(guest,'RIG'):
    expect('No client attack double-start',all(len(rows_for(n,guest,'POSE'))==1 for n in ['single','five','rush','interrupted','clear_rush']),[len(rows_for(n,guest,'POSE')) for n in ['single','five','rush','interrupted','clear_rush']])
    animations=[x['clip'] for x in find(guest,'POSE')]
    expect('Rise follows fall',any(animations[i:i+2]==['A_BriarHood_Knockdown','A_BriarHood_GetUp'] for i in range(len(animations)-1)),True if 'A_BriarHood_GetUp' in animations else False)
    for name in ('single','five','rush','interrupted','clear_rush','stop_rush'):
        keys=rows_for(name,guest,'SFX')
        if name in ('single','five','rush'):
            wanted=['Lift','Finish','Contact'] if name!='rush' else ['Lift','Drive','Rush','Brake','Contact']
            expect(name+' distinct phase sounds',all(k in values(keys,'id') for k in wanted),values(keys,'id'))
        else:
            expect(name+' no tail attacks',not any(k['id']=='Contact' and float(k['pose'])>1.02 for k in keys),[k['pose'] for k in keys if k['id']=='Contact'])
summary=dict(warmup_actions_not_exercised=skipped,alignment=alignment,module=meta['module'],mode='dedicated' if ded else 'listen',weak=weak,
    passed=sum(x['passed'] for x in checks),total=len(checks),checks=checks)
(root/'results.json').write_text(json.dumps(summary,indent=2),encoding='utf8')
print(root.name,summary['passed'],len(checks))
for x in checks:
    if not x['passed']:print(x)
