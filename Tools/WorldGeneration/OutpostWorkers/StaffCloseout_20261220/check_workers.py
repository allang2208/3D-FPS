from pathlib import Path
import json,re,sys,statistics
from datetime import datetime
root=Path(sys.argv[1])
def rows(case):
    log=(root/(case+".log")).read_text(encoding='utf-8',errors='replace')
    assert 'WFNET end stage=3' in log,case
    out=[]
    for line in log.splitlines():
        if 'WFNET mode=' not in line:continue
        event={k:float(v) for k,v in re.findall(r'(\w+)=([-.\d]+)',line)}
        event['t']=datetime.strptime(line[1:24],"%Y.%m.%d-%H.%M.%S:%f").timestamp()
        out.append(event)
    return out
sv,cl=rows("Server"),rows("Client")
def inspect(q):
    assert q and all(r['alive']==6 and not r['far'] for r in q)
    if q[0]['mode']==1:
        assert not any(r[k] for r in q for k in ('body','head','models','wear','props'))
        return {'server_samples':len(q),'visual_bindings':0}
    stable=[e for e in q if e['models']==6 and e['wear']==6]
    chop=[e for e in stable if e['action']==2 and e['props']==7 and e['body']==6]
    split=[e for e in stable if e['action']==3 and e['props']==7 and e['body']==6]
    sleep=[e for e in q if e['body']==e['head']==e['props']==0]
    assert chop and split and sleep and any(chop[-1]['t']<e['t']<split[0]['t'] for e in sleep), 'sleep, wake or tools'
    assert min(len(chop),len(split))>=7 and any(e['props']==0 and e['action']==0 and e['body']==6 for e in stable)
    return dict(samples=len(q),chopping=len(chop),splitting=len(split),sleep=len(sleep))
result=dict(server=inspect(sv),client=inspect(cl))
if sv[0]['mode']==2:
    # Compare phases in the same time domain by interpolating the server trace between samples.
    import numpy as np
    for name in ['phase','mine']:
        errors=[]
        for action in (2,3):
            hs=[r for r in sv if r['action']==action and r['props']==7]
            cs=[r for r in cl if r['action']==action and r['props']==7 and hs[0]['t']+.7<r['t']<hs[-1]['t']-.15]
            assert cs
            ph=np.unwrap([r[name]*2*np.pi for r in hs])/(2*np.pi)
            predicted=np.interp([r['t'] for r in cs],[r['t'] for r in hs],ph)
            errors+=list(abs((predicted-np.array([r[name] for r in cs])+.5)%1.-.5))
        result[name]={'samples':len(errors),'median_cycle':round(float(np.median(errors)),4),'p95_cycle':round(float(np.percentile(errors,95)),4)}
print(result)
(root/"result.json").write_text(json.dumps(result,indent=2))
