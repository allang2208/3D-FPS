from pathlib import Path
import sys,re,json,math,numpy as np
root=Path(sys.argv[1])
def parse(case):
    lines=(root/(case+'.log')).read_text(encoding='utf8',errors='replace').splitlines()
    assert any('WFNET end stage=3' in l for l in lines)
    hits=[];r={i:[] for i in [0,1,2,3,5]};clock=-1
    for l in lines:
        if 'SITENET mode=' in l:
            e={k:float(v) for k,v in re.findall(r'(\w+)=([-.\d]+)',l)}
            clock=e['clock'];r[int(e['id'])].append(e)
        if 'SITEHIT job=' in l:
            e={k:float(v) for k,v in re.findall(r'(\w+)=([-.\d]+)',l)}
            e['job']=re.search(r'job=(\w+)',l).group(1);e['clock']=clock;hits.append(e)
    if r[0][0]['mode']==1:
        ds=sum(e['tick']+e['pool']+e['bound']+e['prop']+e['billet'] for a in r.values() for e in a)
        assert not ds and not hits
        return dict(samples=len(r[0]),bindings=ds,events=len(hits))
    spells={}
    for job in ('Axe','Split','Pick','Pull','Push'):
        events=[e for e in hits if e['job']==job]
        assert events,job
        assert all(e['sound']==(e['cm']<2400) and e['chips']==(e['cm']<1600) for e in events),job
        cyc=[(e['phase']-e['mark'])%1 for e in events]
        spells[job]=dict(samples=len(events),both=sum(e['chips'] for e in events),audioOnly=sum(e['sound']-e['chips'] for e in events),far=sum(1-e['sound'] for e in events),p95_phase_delta=round(float(np.percentile(cyc,95)),4),max_delta=round(max(cyc),4))
        assert spells[job]['both']>0 and max(cyc)<.16
    out={}
    for idx,rows in r.items():
        on=[e for e in rows if e['bound'] and e['prop']==1 and e['tick']==1]
        a=on[0]['clock'];b=on[-1]['clock']
        idle=[e for e in rows if a<e['clock']<b and not e['tick']]
        first=idle[0]['clock'];last=idle[-1]['clock']
        sleep=sum(e['pool']+e['prop']+e['billet'] for e in idle)
        assert not sleep and last-first>1.0
        assert not any(first+.15<e['clock']<last-.15 for e in hits)
        work=[e for e in rows if a+.35<e['clock']<first-.16];recover=[e for e in rows if last+.3<e['clock']<last+2.]
        boost=[e for e in rows if min(v['clock'] for v in on if v['clock']>last)+.35<e['clock']<b-.05]
        assert len(work)>15 and len(boost)>10 and recover and all(e['tick'] and e['prop']==0 for e in recover)
        assert all(e['prop']==1 and e['tick'] and e['bound'] for e in work+boost)
        if idx in [0,1,3]:assert max(e['pool'] for e in work+boost)==5
        else:assert not any(e['pool'] for e in rows)
        if idx==0:
            assert all(e['billet']==0 for e in work)
            assert {0,2}==set(e['billet'] for e in boost)
        out[idx]=dict(samples=len(rows),work=len(work),boost=len(boost),rest=len(idle),wake=len(recover),sleep_props=sleep)
    return dict(roles=out,events=spells)
sv=parse('Server');cl=parse('Client')
result=dict(server=sv,client=cl)
(root/'site.json').write_text(json.dumps(result,indent=2))
print(cl['events'])
print('PASS',len(cl['roles']),[x['rest'] for x in cl['roles'].values()])
