from pathlib import Path
import sys,numpy as np
from mathutils.bvhtree import BVHTree
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.dont_write_bytecode=True
from common import *
out,w,base=map(Path,sys.argv[sys.argv.index('--')+1:][:3])
def bvh(p,f):return BVHTree.FromPolygons(p.tolist(),f.tolist(),all_triangles=True)
def nearest(A,v):return min(A.find_nearest(x)[3] for x in v.tolist())
def compare(A,p,B,v):
    count=len(A.overlap(B))
    return [count,round(min(nearest(B,p),nearest(A,v)),4) if count==0 else 0.]
def seat(a,b,H):
    # A signed normal translation along the outer surface. Distinct from penetration depth.
    def touch(d):return bool(bvh(a+[d,0.,0.],b).overlap(H))
    touches=touch(0.)
    low,high=(-2.,20.) if touches else (-12.,0.)
    if not touch(low) and touches:low=0.
    while high<64. and touch(high):high+=4.
    if not touch(low) or touch(high):return None
    for _ in range(18):
        mid=(low+high)/2.
        if touch(mid):low=mid
        else:high=mid
    return round(high,5)
all_results={}
for i,label in enumerate(labels):
    result={};pairs={};cache={};states={}
    for s in (1,2):
        data=source(base,i,s);q,g=raw(data/'receiver.bin')
        v,f=clip(q,g,[-70,-595,-84],[90,-90,222]);H=bvh(v,f)
        grips={}
        for path in data.glob('*.bin'):
            if path.stem=='receiver':continue
            p,t=raw(path);grips[path.stem]=[bvh(p,t),p]
        for kind in types:
            name=kind+str(s);p,t=device(w,i,s,kind)
            T=bvh(p,t);hits=T.overlap(H)
            x=p[:,0];attach=p[x<x.min()+.6]
            a,b=clip(p,t,[-18,-595,-84],[v[:,0].max()+38,-90,222])
            dx=seat(a,b,H)
            ob={'mount':s,'device':kind,'host_pairs':len(hits),'normal_delta':dx,'envelope':[(q*[1,-1,1]).round(2).tolist() for q in (attach.min(0),attach.max(0))]}
            if hits:
                contact=p[t[np.unique([j for j,k in hits])]].reshape(-1,3)
                ob['intersection_bounds']=[contact.min(0).round(3).tolist(),contact.max(0).round(3).tolist()]
            ob['grips']={k:compare(T,p,L,m) for k,(L,m) in grips.items()}
            pose=common(p,s);cache[name]=bvh(pose,t),pose
            if dx is not None:
                adjusted=p+[dx+.00025,0.,0.]
                Z=bvh(adjusted,t)
                ob['reseated_body']=len(Z.overlap(H))
                ob['reseated_grips']={k:len(Z.overlap(L)) for k,(L,m) in grips.items()}
                ob['reseated_min_vertex_to_grip']=round(min(nearest(L,adjusted) for L,m in grips.values()),4)
                z=common(adjusted,s);states[name]=bvh(z,t),z
            result[name]=ob
            print(label,name,len(hits),dx,min(ob['grips'].values(),key=lambda a:a[1]),ob.get('reseated_body'),flush=True)
    for a in types:
        for b in types:
            x=a+'1';y=b+'2';p={'live':compare(*cache[x],*cache[y])}
            if x in states and y in states:p['reseated_intersections']=len(states[x][0].overlap(states[y][0]))
            pairs[x+'-'+y]=p
    print(label,'pairs',min([p['live'] for p in pairs.values()],key=lambda a:a[1]),flush=True)
    all_results[label]={'geometry':result,'devices':pairs}
    (out/'fit.json').write_text(json.dumps(all_results,indent=2))
