from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).parent))
from fitcheck import *
from mathutils import Vector
def smooth(a,b,x):
    u=np.clip((x-a)/(b-a),0.,1.)
    return u*u*(3-2*u)
def radius(x,center,s):return np.exp(-np.sum(((x-center)/s)**2,axis=-1))
def safe(l,h,ob):
    return not any(l.overlap(t) for t in ob+[h]) and not selfhits(l,left,lgn)
def converge(y,mod,h,ob):
    test=lambda amount:safe(mk(y+amount*mod,left),h,ob)
    if test(1.):return y+mod
    lo,hi=0.,1.
    for it in range(6):
        mid=(lo+hi)*.5
        if test(mid):lo=mid
        else:hi=mid
    return y+lo*.98*mod
# Correct the bent little finger in the pose's local frame across the entire take.
for i,x in enumerate(p):
    body=m[i,0];q=transform(x,np.linalg.inv(body))
    wgt=weights[:,46:49].sum(1)
    a=smooth(.02,.82,wgt)*smooth(34.9,37.25,q[:,1])
    u=np.zeros_like(x)
    u[:,0]=a*.31*smooth(1,-1.9,q[:,0])
    u[:,1]=a*(-.58+.201*smooth(1,-1.9,q[:,0]))
    u[:,2]=a*(-.16)
    if i==0:
        B=tree('Display',m[0,0]);S=tree('Shell',m[0,3])
        for amount in np.arange(1.,0.,-.045):
            test=x+amount*u
            rh=mk(test,right)
            if not rh.overlap(B) and not rh.overlap(S) and not selfhits(rh,right,rgn):break
        amount=max(0.,amount-.04)
        print('pressure',amount)
    v=x+amount*u@body[:3,:3].T
    if i<8 or i>93:
        u1=m[i,0,:3,:3]@np.array([-.04,.12,-.47])
        alpha=max(smooth(6,0,i),smooth(95,102,i))
        v+=u1*alpha*smooth(.01,.68,weights[:,20:23].sum(1))[:,None]
    p[i]=v
# Stabilize the contact patch while the shape passes from one silhouette to the next.
for i in range(65,78):
    v=p[i];hand=mk(v,right);obj=tree('Shell',m[i,4])
    obs=[tree('Display',m[i,0]),obj]
    support=smooth(78.,73.,i)
    for group,diam in [([23,24,25],4.15),([9,10],2.65),([13,14],2.65)]:
        d,idx,shift=gap(v,group,obj)
        if d>.73 or d<.024 or (i>70 and group[0]>9 and group[0]!=23):continue
        effect=radius(v,v[idx],diam)*smooth(.01,.55,weights[:,group].sum(1))
        v[:]=converge(v,effect[:,None]*(shift*support*(1.-.024/d)),hand,obs)
    print('Follow',i,round(gap(v,[2,9,10,13,14,18,21,22,23,24,25],obj)[0],4),flush=True)
np.savez(out/'hero.npz',p=p,m=m)
rows=audit(p,m,range(len(p)))
(out/'hero_hits.json').write_text(json.dumps(rows))
