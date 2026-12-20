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
    if not touch(low) or touch(high):return None
    for _ in range(18):
        mid=(low+high)/2.
        if touch(mid):low=mid
        else:high=mid
    return round(high,5)

allresults={}
for body,s,mode in [(0,1,'factory_rail1'),(0,2,'factory_rail2'),(1,1,'obsidian_upper1'),(1,2,'obsidian_upper2'),(1,1,'obsidian_bottom'),(2,1,'argent_lower'),(2,1,'argent_side')]:
    frame=source(base,body,s)
    v,f=raw(frame/'receiver.bin')
    v,f=clip(v,f,[-90,-540,-42],[90,-165,152])
    grips={}
    for q in frame.glob('*.bin'):
        if q.stem=='receiver':continue
        g,h=raw(q);grips[q.stem]=[bvh(g,h),g]
    row={}
    for k in types:
        p,t=device(w,body,s,k)
        # Longitudinal datum from each bearing, not the offset emitter.
        foot=p[p[:,0]<p[:,0].min()+.58]
        ctr=(foot.max(0)+foot.min(0))*.5
        if body==0:
            p[:,1]-=340.45+ctr[1]
            p[:,2]+=(63.10 if s==1 else 139.99612-63.10)-ctr[2]
            vf,ff=clip(v,f,[9.,-432,24],[80,-259,120]);H=bvh(vf,ff)
            a,b=clip(p,t,[-10.,-452.,-20.],[45.,-240.,142.])
            dx=seat(a,b,H)
            p[:,0]+=(dx+.00025)
        elif mode.startswith('obsidian_upper'):
            p[:,1]-=340.5+ctr[1]
            p[:,2]+=(78.92 if s==1 else 139.99612-78.92)-ctr[2]
            p[:,0]+=(26.3 if s==1 else 26.62)-p[:,0].min()
        elif mode=='argent_side':
            p[:,1]-=293.+ctr[1];p[:,0]+=28.65-p[:,0].min()
        else:
            centre=449. if body==2 else 348.
            level=28.4 if body==2 else 31.
            p=np.c_[p[:,2]-ctr[2]+.688,p[:,1]-ctr[1]-centre,level+p[:,0].min()-p[:,0]]
        # Hypothetical short trim is not counted as part of the original gun.
        H=bvh(v,f);T=bvh(p,t)
        obs={'mount':s,'gun_pairs':len(T.overlap(H)),'grips':{key:compare(T,p,tree,g) for key,(tree,g) in grips.items()},'bounds':[p.min(0).round(3).tolist(),p.max(0).round(3).tolist()]}
        if body==0:obs['normal_shift_mm']=dx
        row[k]=obs;np.savez(w/f'{mode}_{k}.npz',p=common(p,s),f=t)
        print(mode,k,obs['gun_pairs'],min(obs['grips'].values(),key=lambda q:q[1]),obs.get('normal_shift_mm'),flush=True)
    allresults[mode]=row
    (out/'trials.json').write_text(json.dumps(allresults,indent=2))
for name in ('factory_rail','obsidian_upper'):
    frames={}
    for side in (1,2):
        for tag in types:
            d=np.load(w/f'{name}{side}_{tag}.npz')
            frames[tag+str(side)]=bvh(d['p'],d['f']),d['p']
    pairs={a+'1-'+b+'2':compare(*frames[a+'1'],*frames[b+'2']) for a in types for b in types}
    allresults[name+'_pairs']=pairs
    print(name,min(pairs.values(),key=lambda p:p[1]),flush=True)
(out/'trials.json').write_text(json.dumps(allresults,indent=2))
