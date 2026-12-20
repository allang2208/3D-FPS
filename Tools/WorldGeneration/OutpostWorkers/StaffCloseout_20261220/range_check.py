from pathlib import Path
import sys,re,json,numpy as np
root=Path(sys.argv[1])
def report(name):
    lines=(root/(name+'.log')).read_text(encoding='utf-8',errors='replace').splitlines()
    assert any('WFNET end stage=3' in l for l in lines)
    def extract(tag):
        return [{k:float(v) for k,v in re.findall(r'(\w+)=([-.\d]+)',l)} for l in lines if tag in l]
    taps=extract('MASONTAP clock=')
    rows=extract('MASONNET mode=')
    if rows[0]['mode']==1:
        return dict(visual_bindings=sum(r[k] for r in rows for k in ['body','grip','clip','tools','chips','pool']),taps=len(taps))
    t0=next(r['clock'] for r in rows if r['grip'] and r['tools']==2)
    rest=[r for r in rows if r['clock']>t0 and not r['body']]
    idle=[r for r in rows if r['clock']>rest[-1]['clock'] and r['body'] and not r['tools']]
    periods=[]
    for r in rows:
        t=r['clock']
        if not r['grip'] or r['tools']!=2 or not r['body'] or r['view']<0:continue
        tag='far' if r['view']>2450 else 'mid' if r['view']>1650 else 'near'
        if not periods or tag!=periods[-1][0] or abs(t-periods[-1][1][-1]['clock'])>.5:
            periods.append((tag,[]))
        periods[-1][1].append(r)
    windows=[]
    for k,(tag,rs) in enumerate(periods):
        left=rs[0]['clock']+.35;right=rs[-1]['clock']-.08
        if right-left<.6: continue
        active=[r for r in rs if left<r['clock']<right]
        hits=[r for r in taps if left<r['clock']<right]
        first=[r['clock'] for prev,r in zip(rs,rs[1:]) if not prev['chips'] and r['chips'] and left-.16<r['clock']<right+.16]
        crosses=[r['clock'] for prev,r in zip(rs,rs[1:]) if prev['phase']<22/48<=r['phase'] and r['phase']-prev['phase']<.5 and left<r['clock']<right]
        lag=lambda ts,t:min((abs(x-t) for x in ts),default=10.)
        windows.append(dict(tag=tag,view_cm=active[len(active)//2]['view'],samples=len(active),start=left,end=right,boost=left>rest[-1]['clock'],
            crossings=len(crosses),ready_taps=sum(int(e['ready']) for e in hits),calls=len(hits),matched_bursts=len(set(min(first,key=lambda t:abs(t-e['clock'])) for e in hits if lag(first,e['clock'])<=.125)),
            orphan_bursts=sum(lag([e['clock'] for e in taps],f)>.125 for f in first if left<f<right),pool=min(r['pool'] for r in active),max_chips=max(r['chips'] for r in active),
            tip_max_cm=max(r['tip'] for r in active),min_face_cm=min(r['contact'] for r in active),unmatched_taps=sum(lag(first,r['clock'])>.125 for r in hits) if tag=='near' else 0,
            absent_clip=sum(not r['clip'] for r in active),late_phase=max([r['phase']-22/48 for r in hits],default=0)))
    return dict(windows=windows,rest=len(rest),idle=len(idle),rest_effects=sum(r['tools']+r['chips'] for r in rest)+sum(rest[0]['clock']<r['clock']<idle[-1]['clock'] for r in taps))
d={n:report(n) for n in ('Server','Client')}
(root/'ranges.json').write_text(json.dumps(d,indent=2))
print(d)
for case,v in d.items():
    if 'visual_bindings' in v:assert not any(v.values());continue
    assert v['rest'] and v['idle'] and not v['rest_effects']
    windows=v['windows']
    if case=='Client':assert {'far','mid','near'}<=set(x['tag'] for x in windows)
    assert all(any(w['tag']=='near' and w['boost']==b and w['calls']>=3 for w in windows) for b in [True,False])
    for w in windows:
        assert w['tip_max_cm']<.10 and not w['absent_clip'] and w['pool']==5
        assert w['calls']==w['ready_taps'] and w['late_phase']<.21
        if w['tag']=='far':assert not w['calls']
        else:assert abs(w['crossings']-w['calls'])<=1
        if w['tag']=='near':assert w['max_chips']==5 and w['unmatched_taps']==0 and w['matched_bursts']==w['calls'] and not w['orphan_bursts']
        else:assert not w['max_chips']
