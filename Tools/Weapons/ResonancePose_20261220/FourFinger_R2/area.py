from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.dont_write_bytecode=True
from inspect3 import *
def run(n,key):
    d=work/n;g,f=raw(d/'grip.bin');sol=np.load(w/f'{n}_{key}.npz')
    v=np.load(w/f"grip_{n}_{int(sol['sc'])}.npz")['p']
    T=tree(v,f);B=tree(*trim(*raw(d/'body.bin'),g.min(0)-80,g.max(0)+80))
    current=set(T.overlap(B));prev=set(tree(g,f).overlap(B))
    dmax=max(np.linalg.norm(v[f[j]]-g[f[j]],axis=1).max() for j,k in current) if current else 0
    print(n,key,'grip delta',np.max(np.linalg.norm(v-g,axis=1)),'new pairs',len(current-prev),'old pairs',len(prev),'seat shift',dmax)
    result={'addedSeatPairs':len(current-prev),'originalSeatPairs':len(prev),'seatDelta':float(dmax)}
    for part in ['gloves','skin']:
        h=Hand(n,part)
        C=sol[part];hOrig=h.skin(h.T)
        def folds(V):
            z=tree(V,h.f)
            return set(tuple(i) for i in filtered(V,h.f,V,h.f,[(a,b) for a,b in z.overlap(z) if a<b]))
        old=folds(hOrig);now=folds(C)
        print(part,'same',len(now&old),'removed',len(old-now),'other',len(now-old))
        dist=np.array([T.find_nearest(x)[3] for x in C.tolist()])
        near={}
        for i,k in enumerate(digits):
            sel=np.isin(h.group,chains[i]);near[k]=round(float(np.min(dist[sel])),3)
        print(part,'digits',near)
        result[part]=dict(touch=near,earlier=len(old),overlap=len(now),same=len(now&old))
    (w/f'{n}_{key}_areas.json').write_text(json.dumps(result,indent=2))
for n in NAMES:
    for key in ('R2',):run(n,key)
