"""Compare options on their actual handguards in one coordinate system. The factory
short rails are nominal contact envelopes only. No gameplay changes or asset writes."""
from pathlib import Path
import sys,json,numpy as np
from mathutils.bvhtree import BVHTree
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.dont_write_bytecode=True
from common import *
out,w,base=map(Path,sys.argv[sys.argv.index('--')+1:][:3])
first="--initial" in sys.argv
def bvh(p,f):return BVHTree.FromPolygons(p.tolist(),f.tolist(),all_triangles=True)
def nearest(A,v):return min(A.find_nearest(x)[3] for x in v.tolist())
def compare(A,p,B,v):
    n=len(A.overlap(B))
    return [n,0. if n else round(min(nearest(B,p),nearest(A,v)),4)]
def volume(center,size):
    p=np.array([[x,y,z] for x in [-.5,.5] for y in [-.5,.5] for z in [-.5,.5]])*size+center
    f=np.array([[0,2,3],[0,1,3],[0,4,5],[0,1,5],[0,2,6],[0,4,6],[7,5,4],[7,6,4],[7,5,1],[7,3,1],[7,6,2],[7,3,2]])
    return p,f
def proxy():
    V=[];F=[]
    for h in (-1,1):
        boxes=[([.56+h*(23.1 if first else 23.1002),-302.,59.],[3. if first else 2.9996,74.,14.])]
        boxes.extend(([.56+h*25.7,-302.+10.5*k,59.],[2.6,5.,15.8 if first else 22.0]) for k in range(-3,4))
        for ctr,sz in boxes:
            p,f=volume(ctr,sz);F.append(f+len(V)*8);V.append(p)
    return np.vstack(V),np.vstack(F)
def normalized(k):
    d=np.load(w/f'{k}_3_1.npz');p=d['p'];t=d['f']
    q=p[p[:,0]<p[:,0].min()+.012];m=(q.max(0)+q.min(0))*.5
    return p-[p[:,0].min(),m[1],m[2]],t
def close(p,t,D,V,F):
    # Search the bearing only for small signed motions near the intended plane.
    P,T=clip(p,t,p.min(0)-.1,p.max(0)+.1)
    lo=p.min(0)-6.;hi=p.max(0)+6.
    v,f=clip(V,F,lo,hi)
    near=p@D < (p@D).min()+6.
    jx,inv=np.unique(t[near[t].any(1)].ravel(),return_inverse=True)
    P=p[jx];T=inv.reshape(-1,3)
    host=bvh(v,f)
    def hits(d):return host.overlap(bvh(P+D*d,T))
    a,b=-4.,4.
    if not hits(a) or hits(b):return 0.,[]
    for _ in range(16):
        c=(a+b)*.5
        if hits(c):a=c
        else:b=c
    ids=np.unique([j for j,k in hits(b-.007)])
    footprint=[]
    for tri in f[ids.astype(int)]:
        v1=v[tri]
        footprint.append(np.round(-v1[:,1].mean(),2))
    return b+.00012,sorted(set(footprint))
shifts=json.loads((out/'grip_interfaces.json').read_text())
results={}
for i,label in enumerate(labels):
    data=source(base,i,1)
    v,f=raw(data/'receiver.bin')
    v,f=clip(v,f,[-100,-560,-140],[100,-135,144])
    g={}
    if i==0:
        a,b=proxy()
        if not first:np.savez(w/'proxy.npz',p=a,f=b)
        v,f=np.vstack((v,a)),np.vstack((f,b+len(v)))
    if i==1 and not first:
        # Widened device foot on top of each micro-rail. Probe the rail separately.
        plates=[]
        for h in (1.,-1.):
            D=np.array([h,0.,0.])
            a,b=volume([.56+h*26.35,-418.4,49.],[1.3,40.,23.])
            delta,strip=close(a,b,D,v,f)
            a=a+D*delta
            results.setdefault(label,{})['pad'+str(int(h))]=dict(pairs=len(bvh(a,b).overlap(bvh(v,f))),delta=round(delta,5),contacts=strip)
            plates.append((a,b))
        a,b=np.vstack([c[0] for c in plates]),np.vstack([plates[0][1],plates[1][1]+8])
        v,f=np.vstack((v,a)),np.vstack((f,b+len(v)))
        np.savez(w/'pads.npz',p=a,f=b)
    H=bvh(v,f)
    for name,change in shifts[label].items():
        q,t=raw(data/(name+'.bin'))
        q[:,2]-=change['down_mm']+.00025
        host=len(H.overlap(bvh(q,t)))
        print(label,name,'grip host after move',host,flush=True)
        g[name]=(bvh(q,t),q)
        results.setdefault(label,{})[name]=dict(shifted_host=host,contact=bool(bvh(q+[0.,0.,.001],t).overlap(H)))
        np.savez(w/f'{label}_{name}.npz',p=q,f=t)
    parts={}
    cases=(['main','other','bottom'] if i==0 else ['main','other'] if i==1 else ['main'])
    for mode in cases:
        for k in types:
            p,t=normalized(k)
            if mode=='bottom' or i==2:
                D=np.array([0.,0.,-1.])
                yy,level=(335.,30.8) if not i else (425.,28.)
                p=np.c_[p[:,2]+.56,p[:,1]-yy,level-p[:,0]]
            else:
                sign=1. if mode=='main' else -1.
                D=np.array([sign,0.,0.])
                railx,yy,zz=(27.,302.,59.) if not i else ((25.7,418.4,51.2) if first else (27.,418.4,45.6 if k=='light' else 49.))
                p=np.c_[.56+sign*(railx+p[:,0]),p[:,1]-yy,zz+sign*p[:,2]]
            delta,contact=close(p,t,D,v,f);p=p+delta*D
            T=bvh(p,t)
            row=dict(pairs=len(T.overlap(H)),delta=round(delta,4),contact_range_y=contact,grips={n:compare(T,p,*ref) for n,ref in g.items()},bounds=[p.min(0).round(4).tolist(),p.max(0).round(4).tolist()])
            key=mode+'_'+k
            parts[key]=T,p
            results[label][key]=row
            if not first:np.savez(w/f'{label}_{key}.npz',p=p,f=t)
            print(label,key,row['pairs'],round(delta,4),len(contact),min(row['grips'].values(),key=lambda x:x[1]),'clashes',sum(bool(q[0]) for q in row['grips'].values()),flush=True)
    if i!=2:
        pairs={k+'_'+l:compare(*parts['main_'+k],*parts['other_'+l]) for k in types for l in types}
        results[label]['dual']=pairs
        print(label,min(pairs.values(),key=lambda x:x[1]),flush=True)
    (out/('initial_trials.json' if first else 'trials.json')).write_text(json.dumps(results,indent=2))
