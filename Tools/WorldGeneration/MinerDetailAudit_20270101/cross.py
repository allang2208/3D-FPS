"""Report only steady-state intervals with all three LOD0 outfits and held tools confirmed."""
from summary import WORK,rows,parse
import json,csv,sys,numpy as np
def sample(name):
    d=WORK/name
    r=json.loads((d/'summary.json').read_bytes());assert r['host'] and r['client']
    lines=list(rows(d/(r['render']+'.log')))
    frames=[parse(t) for t in lines if t.startswith('crossing ')]
    controls=[parse(t) for t in lines if t.startswith('control ') and float(parse(t)['t'])>2.9]
    def result(f):
        t=[float(s['ms']) for s in f]
        v={'frames':len(f),'fps':round(1000/np.mean(t),3),'p50ms':round(float(np.median(t)),3),'p95ms':round(float(np.percentile(t,95)),3)}
        for k in ['gpu','rt','gt']:v[k]=round(float(np.median([float(s[k]) for s in f])),3)
        return v
    out={'blocks':[],'controls':len(controls)}
    for i in range(8):
        a=[s for s in frames if int(s['block'])==i]
        c=[s for s in controls if int(s['segment'])==i]
        assert len(a)>100 and len(c)>=8 and all(s['correct']=='3' for s in c),(i,len(a),len(c),[s for s in c if s['correct']!='3'])
        out['blocks'].append(dict(number=i,reduced=a[0]['low']=='1',**result(a)))
    for i,k in enumerate(('original','optimized')):
        out[k]=result([s for s in frames if int(s['low'])==i])
    out['diff_pct']=round(100*(out['optimized']['fps']/out['original']['fps']-1),2)
    (d/'cross.json').write_text(json.dumps(out,indent=2),encoding='utf8')
    print(name,out['controls'],out['original'],out['optimized'],out['diff_pct'],[q['fps'] for q in out['blocks']])
for arg in sys.argv[1:]:sample(arg)
