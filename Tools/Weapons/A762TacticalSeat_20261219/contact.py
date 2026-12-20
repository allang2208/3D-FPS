"""Solve the five mounts from actual saved LOD0 geometry. Offline barycentric contact only."""
from pathlib import Path
import sys,json,numpy as np
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
from mathutils.bvhtree import BVHTree
src,w,batch,base=map(Path,sys.argv[sys.argv.index('--')+1:][:4])
def get(p):
    d=np.load(p);return d['p'],d['f']
def bvh(v,t):return BVHTree.FromPolygons(v.tolist(),t.tolist(),all_triangles=True)
def dist(A,p):return min(A.find_nearest(q)[3] for q in p.tolist())
def compare(A,p,B,q):
    n=len(A.overlap(B))
    return [n,0 if n else round(min(dist(A,q),dist(B,p)),4)]
def join(V,F,v,f):
    return np.vstack((V,v)),np.vstack((F,f+len(V)))
def refine(v,f,H,D):
    x=v@D
    sel,rev=np.unique(f[(x[f].min(1)<x.min()+4)].ravel(),return_inverse=True)
    q=v[sel];t=rev.reshape(-1,3)
    def hits(offset):return H.overlap(bvh(q+offset*D,t))
    lo,hi=-1.5,1.
    if not hits(lo) or hits(hi):raise RuntimeError('No nearby seat')
    for _ in range(17):
        middle=(lo+hi)*.5
        if hits(middle):lo=middle
        else:hi=middle
    return hi+.00018
grips=['angled','prism','vertical','tactical_vertical','canted']
gs={k:get(w/(k+'_result.npz')) for k in grips}
G={k:(bvh(*val),val[0]) for k,val in gs.items()}
res={}
for i,label in enumerate(labels):
    V,F=raw(source(base,i,1)/'receiver.bin')
    V,F=clip(V,F,[-100,-590,-120],[100,-110,160])
    d={'grips':{},'devices':{},'dual':{}}
    if i<2:
        a,b=get(w/(label+'_rail.npz'))
        holder=bvh(V,F);cross=holder.overlap(bvh(a,b))
        d['carrier_pairs']=len(cross)
        if cross:
            m=a[b[[j for _,j in cross]]].reshape(-1,3)
            print(label,'base overlap',len(cross),m.min(0),m.max(0),flush=True)
        V,F=join(V,F,a,b)
    H=bvh(V,F);both={}
    for k,(T,v) in G.items():
        q,f=gs[k]
        n=len(H.overlap(T));land=bool(H.overlap(bvh(q+[0,0,.001],f)))
        d['grips'][k]=dict(intersections=n,contact=land)
    print(label,'grips',[(k,p) for k,p in d['grips'].items() if p['intersections'] or not p['contact']],flush=True)
    for s in ([1,2] if i<2 else [1]):
        sign=1 if s==1 else -1
        M=(np.diag([sign,1,sign]) if i<2 else np.array([[0,0,1],[0,1,0],[-1,0,0]])).astype('d')
        D=M[:,0]
        for key in types:
            k=key+str(s)
            p,f=get(w/(k+'_result.npz')) if key=='light' else get(batch/'Inputs'/(key+'_3_1.npz'))
            face=p[p[:,0]<p[:,0].min()+.01];ctr=.5*(face.max(0)+face.min(0));ctr[0]=p[:,0].min()
            seat=([.56+sign*29.,-302.,59.] if i==0 else [.56+sign*28.07,-418.4,45.6 if key=='light' else 49.] if i==1 else [.56,-425.,28.])
            x=p@M.T
            loc=seat-M@ctr
            loc=np.round(loc+D*refine(x+loc,f,H,D),6)
            v=x+loc;T=bvh(v,f);both[k]=(T,v)
            offset=loc*[1,-1,1]
            d['devices'][k]=dict(offset=offset.tolist(),intersections=len(T.overlap(H)),contact=bool(bvh(v-D*.0006,f).overlap(H)),grips={k0:compare(T,v,*unit) for k0,unit in G.items()},bounds=[v.min(0).round(4).tolist(),v.max(0).round(4).tolist()])
            np.savez(w/(label+'_'+k+'.npz'),p=v,f=f)
            m=d['devices'][k]
            print(label,k,offset,m['intersections'],m['contact'],min(x[1] for x in m['grips'].values()),flush=True)
    if i<2:
        d['dual']={a+'+'+b:compare(*both[a+'1'],*both[b+'2']) for a in types for b in types}
        print(label,'closest pair',min(y[1] for y in d['dual'].values()),flush=True)
    res[label]=d
    (batch/'fit.json').write_text(json.dumps(res,indent=2))
