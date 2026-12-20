"""Final static triangle contacts. Distances in local model mm, not sight or damage parameters."""
import sys,json,numpy as np
from pathlib import Path
from mathutils.bvhtree import BVHTree
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
src,w,batch,base=map(lambda s:Path(s).resolve(),sys.argv[sys.argv.index('--')+1:][:4])
old=batch/'Inputs'
gripNames=['angled_foregrip1','prism_handstop0','vertical_foregrip3','tactical_vertical_foregrip3','canted_foregrip2']
def bvh(p,f):return BVHTree.FromPolygons(p.tolist(),f.tolist(),all_triangles=True)
def sep(A,v):return min(A.find_nearest(q)[3] for q in v.tolist())
def join(v,t,d):return np.vstack((v,d['p'])),np.vstack((t,d['f']+len(v)))
def snap(a,b,axis,v,f):
    bound=1.3 if axis[2]==0 else 16.
    lo,hi=a.min(0),a.max(0)
    pad=np.abs(axis)*bound+1.3
    pv,pf=clip(v,f,lo-pad,hi+pad)
    obstacle=bvh(pv,pf)
    # March outwards from the overlapping side to the first nonintersecting boundary, then converge.
    q,t=clip(a,b,pv.min(0)-pad,pv.max(0)+pad)
    def hits(d):return bool(obstacle.overlap(bvh(q+d*axis,t)))
    lo=-.22;hi=.22
    if hits(hi):
        while hi<21. and hits(hi):lo=hi;hi+=.5
    elif not hits(lo):
        while lo>-12. and not hits(lo):hi=lo;lo-=.25
    if not hits(lo) or hits(hi):raise RuntimeError(('open bracket',lo,hi))
    for _ in range(16):
        mid=(lo+hi)/2.
        if hits(mid):lo=mid
        else:hi=mid
    return hi+.00009
def clear(device,p,other,q):
    hits=device.overlap(other)
    return [len(hits),0 if hits else round(min(sep(device,q),sep(other,p)),4)]

for i in [0,1]:
    directory=source(base,i,1);p,f=raw(directory/'receiver.bin')
    if i:p,f=join(p,f,np.load(w/f'rail{i}.npz'))
    v,t=raw(directory/'angled_foregrip1.bin')
    for amt in ([-7.,-7.5,-8.,-8.5,-9.,-10.,-11.,0.] if i==0 else [6.,6.5,7.,7.5,8.,8.5,9.,0.]):
        a=v-[0,amt,0]
        d=snap(a,t,np.array([0.,0.,-1.]),p,f);a[:,2]-=d
        T=bvh(a,t);H=bvh(p,f)
        q=a[a[:,2]>a[:,2].max()-1.7]
        near=np.asarray([H.find_nearest(pt)[3] for pt in q.tolist()])
        use=q[near<.35]
        print(i,amt,round(d,6),'cross',len(T.overlap(H)),'near',len(use),'range',(-use[:,1].max(),-use[:,1].min()) if len(use) else None,flush=True)
