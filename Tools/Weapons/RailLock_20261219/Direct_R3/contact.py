"""Resolve original rail references or the complete saved in-game static assembly in a common receiver-local frame."""
from pathlib import Path
import sys,json,numpy as np
sys.dont_write_bytecode=True;sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
from mathutils.bvhtree import BVHTree
def tree(p,t):return BVHTree.FromPolygons(p.tolist(),t.tolist(),all_triangles=True)
def distance(tree,x):return min(tree.find_nearest(p)[3] for p in x.tolist())
def clearance(U,P,G,V):
    n=len(U.overlap(G))
    return [n,0.0 if n else round(min(distance(U,V),distance(G,P)),4)]
mode=sys.argv[-1] if sys.argv[-1] in ('game','saved') else 'design'
plan=json.loads((batch/'Inputs/plan.json').read_text())
data=json.loads((batch/'placements.json').read_text());results={}
def seq(fold):
    return ['M4','QBZ191','A762','HK416'].index(name(fold).split('_')[0])
for folder in sorted(body_files(),key=seq):
    st=name(folder);sg=sense(st)
    if mode=='game':
        import time
        folder=batch/'Game'/folder.name
        start=time.monotonic()
        while not (folder/'sources.txt').is_file():
            if time.monotonic()-start>210:raise RuntimeError('No assembled input for '+st)
            time.sleep(2.)
    def geom(k):
        if mode=='game':return raw(folder/(k+'.bin'))
        return part(folder,k)
    v,f=geom('receiver');H=tree(v,f)
    grips={}
    for h in folder.glob('*.bin'):
        if 'foregrip' in h.stem or 'handstop' in h.stem:
            q,g=geom(h.stem);grips[h.stem]=tree(q,g),q
    for k,tag in tags.items():
        label=st+'_'+tag;spec=data[label];ref=plan[label]['ref'];origin=np.array(spec['datum'])
        if mode=='game':
            p,t=geom(k);axis=np.array([1.,0.,0.])
        else:
            if mode=='design':
                a,b=get(w/(tag+'_bare.npz'))
                x,y=get(w/(label+'_shell.npz'))
                p=np.vstack([a,x+origin+[spec['dx'],0,0]]);t=np.vstack([b,y+len(a)])
            else:p,t,i=fixture(batch/'SavedLOD0'/(label+'.bin'))
            p=(p-origin)*sg+ref;axis=np.array([1.,0.,0.])
        A=tree(p,t)
        n=len(A.overlap(H));touch=bool(tree(p-axis*.001,t).overlap(H))
        row=dict(intersections=n,contact=touch,grips={g:clearance(A,p,*x) for g,x in grips.items()})
        if n or not touch or any(x[0] for x in row['grips'].values()) or len(grips)!=5:print('ATTEND',label,row,flush=True)
        results[label]=row
    print(st,len(results),min(min(q[1] for q in results[st+'_'+k]['grips'].values()) for k in tags.values()),flush=True)
    (batch/(mode+'_fit.json')).write_text(json.dumps(results,indent=2))
