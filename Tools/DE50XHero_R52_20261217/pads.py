from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).parent))
from pairs import *
from mathutils import Vector
fit=np.load(out/'fit.npz')
P=fit['p'].astype('d');M=fit['m'].astype('d')
def norm(p):return np.linalg.norm(p,axis=-1)
def smooth(x):
    for i in range(7):
        x=.50*x+.50*np.bincount(edges[:,0],weights=x[edges[:,1]],minlength=len(x))/degree
    return x
edges=np.vstack([left[:,[0,1]],left[:,[1,2]],left[:,[2,0]]]);degree=np.maximum(1,np.bincount(edges[:,0],minlength=len(P[0])))
def pull(j):
    v=P[j];mat=M[j]
    other=mk(v,right)
    fixed=[]
    for i,n in enumerate(['Display','Crown','Accent','Shell','Shell']):
        if np.linalg.norm(mat[i,:3,0])<.1:continue
        pts,T=part(n);fixed.append(mk(transform(pts,mat[i]),T))
    target=fixed[-1]
    end=other if j==0 else target
    def gap(data,group,bvh):
        sel=np.where(weights[:,group].sum(1)>.45)[0]
        Q=[bvh.find_nearest(Vector(pt)) for pt in data[sel]]
        d=np.array([x[-1] for x in Q]);k=d.argmin()
        return d[k],sel[k],np.array(Q[k][0])-data[sel[k]]
    def solve(group,obj,limit,coef):
        d,ix,dir=gap(v,group,obj)
        if d<.025:return
        factor=smooth(weights[:,group].sum(1))
        factor=factor/np.maximum(1.e-6,factor[ix])
        factor=np.clip(factor,0,1)
        factor*=np.exp(-(norm(v-v[ix])/coef)**2)
        push=dir/d*min(limit,d-.023)*factor[:,None]
        def valid(check):
            lt=mk(check,left)
            return not (lt.overlap(other) or any(lt.overlap(ob) for ob in fixed) or selfhits(lt,left,lgn))
        lo,hi=0.,1.
        if valid(v+push):lo=1.
        else:
            for n in range(7):
                t=(lo+hi)/2.
                if valid(v+push*t):lo=t
                else:hi=t
            lo*=.91
        v[:]+=push*lo
        print(j,group,'distance',round(d,3),'->',round(gap(v,group,obj)[0],3),flush=True)
    if j==0:
        solve([2,7,11,15,19,23],other,.39,4.0)
        solve([23,24,25],other,.60,3.4)
        solve([24,25],fixed[0],.52,3.1)
    for k in [10,14,18,22,25]:
        if j==0 and k==25:continue
        solve([k-1,k],end,.74 if k!=22 else .52,3.4)
    if j==1:solve([2,7,11,15,19],end,.28,3.8)
pull(0);pull(1)
np.savez(out/'pads.npz',p=P.astype('f'),m=M.astype('f'))
