from pathlib import Path
import sys,numpy as np,json
from mathutils.bvhtree import BVHTree
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.dont_write_bytecode=True
from common import *
out,w,base=map(Path,sys.argv[sys.argv.index('--')+1:][:3])
def bvh(p,f):return BVHTree.FromPolygons(p.tolist(),f.tolist(),all_triangles=True)
parts=[]
for j in range(7):
    d=np.load(w/f'plate{j}.npz')
    parts.append((d['p'],d['f']))
tools={}
for side in (1,2):
    for k in types:
        p,f=device(w,2,side,k);tools[k+str(side)]=bvh(common(p,side),f)
for t in source(base,2,1).glob('*.bin'):
    if t.stem!='receiver':tools[t.stem]=bvh(*raw(t))
for case in ('argent_lower','argent_side'):
    for tag in types:
        a=np.load(w/f'{case}_{tag}.npz');tools[case+'_'+tag]=bvh(a['p'],a['f'])
results={}
for stacks in (1,2,3,4,5):
    for aim in (0,1):
        name=f'{stacks}_ADS{aim}'
        boost=(stacks-1)*.25
        delta=np.array([0,-2.05-.74*boost,3.45+2.9*boost])*(1-.23*aim)
        phases=np.arange(57)*1.61/56
        hits={key:[] for key in tools}
        for t in phases:
            counts={key:0 for key in tools}
            active={key:[] for key in tools}
            for i,(p,f) in enumerate(parts):
                off=np.sin(np.pi*np.clip((t-i*.115)/.92,0,1))**2
                m=bvh(p+delta*off,f)
                for tag,V in tools.items():
                    z=len(V.overlap(m))
                    if z:active[tag].append(i+1)
                    counts[tag]+=z
            for tag in tools:hits[tag].append(active[tag])
        results[name]={'phase':phases.round(5).tolist(),'travel':delta.tolist(),'overlap':hits}
        print(name,{k:sum(bool(v) for v in l) for k,l in hits.items()},flush=True)
(out/'motion.json').write_text(json.dumps(results,indent=1))
