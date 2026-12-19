from common11 import *
from relax6 import band,spread_mask
from scipy.ndimage import gaussian_filter1d,maximum_filter1d
def solve():
    a=np.load(root11/'bridge.npz');p=a['p'];m=a['m'];b=a['bones']
    tests=np.load(root11/'bridge_pairs.npz');mask=tests['mask']
    fold=band(spread_mask((mask&2)>0,12,9.),5,1.5)
    for i in np.where(fold.max(1)>.001)[0]:
        w=fold[i,:,None]
        for _ in range(42):p[i]+=.59*w*(W@p[i]-p[i])
    # Place only the pad just outside the moving top. A rolling envelope avoids hard pops at entry and exit.
    lift=np.load(root11/'press_delta.npy')
    amount=np.maximum(lift,gaussian_filter1d(maximum_filter1d(lift,9),1.85))
    thumb=wts[:,THUMB].sum(1)
    for i in np.flatnonzero(amount>.0001):
        q=xform(p[i],inv(m[i,0]))
        d=smooth(33.25,35.26,q[:,1])*smooth(.01,.46,thumb)
        dy=m[i,0,:3,2]*(amount[i]+.012)
        p[i]+=np.outer(d,dy)
        b[i,THUMB[2],:3,3]+=dy
        b[i,THUMB[1],:3,3]+=dy*.31
    for start in (139,246):
        s=slice(start,start+107)
        temp=p[s].copy()
        project(temp,m[s],.042,(0,1,2,0,1),6)
        envelope(temp,m[s],(0,1,2),.062)
        p[s]=temp
    np.savez(root11/'solved.npz',p=p,m=m,bones=b,contact=a['contact'])
if __name__=='__main__':solve()
