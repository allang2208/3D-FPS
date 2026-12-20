"""Parametric receiver stations, donor shells, grip crown containment. Dimensions in root mm."""
from core import *
from station import geom,mounted
from scipy.spatial.transform import Rotation
def ref(k,g):
    return mounted(k,g) if g in tags else geom(g)
def cuts(k,g):
    v,t=ref(k,g)
    a=island(v,t);l=np.full((a.max()+1,3),np.inf);h=-l
    np.minimum.at(l,a,v[t].min(1));np.maximum.at(h,a,v[t].max(1))
    if g in tags:
        # Remove whole clamp islands, not just the visible faces. Leave the instrument shell and glass untouched.
        sel=(l[:,2]>h[:,2].max()-[15,13,12][tags.index(g)])&(l[:,1]>412)&(h[:,1]<476)
        start=l[sel,2].min()
        mid=np.array([(v[:,0].max()+v[:,0].min())*.5,{'RL':444.92,'BL':440.86,'FL':442.7 if k else 439.7}[g],start])
        # torch side switch is asymmetric, so use the rear joint itself for centering.
        if g=='FL':
            j=np.where(sel)[0][l[sel,2].argmin()];mid[0]=(l[j,0]+h[j,0])*.5
        return v,t,sel[a],mid
    # The three legacy flat clamp islands shared by every M16 grip.
    sel=(l[:,2]>=52.4)&(h[:,2]<59.1)&(np.bincount(a)==188)
    if g=='tactical_vertical':sel|=l[:,2]>48.36
    if np.count_nonzero(sel)<3:raise ValueError(g)
    useful=np.unique(t[~sel[a]])
    high=v[useful,2].max()
    # Keep all finger, heel and palm contact vertices unchanged. Constrain only the top casting.
    low,cap={'angled':(39.0,51.7),'prism':(39.,51.4),'vertical':(44.,51.45),
             'canted':(44.,51.45),'tactical_vertical':(46.,48.3)}[g]
    if g=='angled' and k==2:
        # Draw back the rear lip above the hand away from the core opening.
        v[:,1]+=np.clip((226.-v[:,1])/31.,0,1)*np.clip((v[:,2]-28.)/18.,0,1)*9.0
    if high>cap:v[:,2]-=(high-cap)*np.clip((v[:,2]-low)/(high-low),0,1)
    return v,t,sel[a],np.array([-.038,305.,min(high,cap)])
def lower(p,t):
    v=p.copy();a=island(v,t)
    parts=[]
    for i in np.unique(a):
        ids=np.unique(t[a==i]);q=p[ids];lo=q.min(0);hi=q.max(0)
        if lo[2]<57 and hi[2]<96 and 360<hi[1]<374 and lo[1]<210 and lo[1]>40:
            parts.append(ids)
    if len(parts)!=7:raise RuntimeError('Unexpected lower frame '+str(len(parts)))
    # In root space, give the lower diamond a rising rear bevel and a level bottom near the seat.
    # The barrel, pivot seats, receiver, magazine and the three moving rings remain independent.
    for ids in parts:
        q=p[ids];y=q[:,1]
        spine=np.ptp(q[:,0])>32.
        if spine:
            z0=np.interp(y,[201.8,261.8,364.8],[43.27,50.27,57.93])
            z1=np.interp(y,[201.8,261.8,364.8],[56.82,56.82,57.93])
            r=np.interp(y,[201.8,261.8,364.8],[.712,.746,1.])
        else:
            yy=[98.,179.8,245.8,314.8,371.8]
            z0=np.interp(y,yy,[55.,38.3,46.78,54.26,57.52])
            z1=np.interp(y,yy,[55.,54.75,55.91,55.91,57.52])
            r=np.interp(y,yy,[1.,.664,.708,.847,1.])
        v[ids,2]=z1+(q[:,2]-z0)*r
        if not spine and q[:,1].min()<70. and q[:,2].min()<42.3:
            # Sink and splay the inner returns near the gyroscope, tapering out before the seat.
            w=np.interp(y,[101.,179.8,244.],[0.,1.,0.])
            v[ids,2]-=w*np.clip((q[:,2]-46.)*.3,0.,3.05)
            v[ids,0]+=np.sign(q[:,0])*w*np.clip((29.-abs(q[:,0]))/12.,0.,1.)*3.15
        if not spine:
            # Clear the detached core as the hand crosses the inner return on frames 24-27 and 84-85.
            v[ids,2]-=np.interp(y,[58.,100.,179.8,245.8],[0.,1.95,4.65,0.])
    return v,t
def prepare():
    r,t=lower(*body(2));np.savez(tmp/'astral.npz',v=r,f=t)
    labels={}
    for k in range(3):
        for g in tags+grips:
            key=f'{k}_{g}'
            v,t,sel,mid=cuts(k,g)
            np.savez(tmp/(key+'_open.npz'),v=v,f=t[~sel],mid=mid)
            labels[key]=dict(total=len(t),removed=int(sel.sum()),mid=mid.tolist())
            np.flatnonzero(sel).astype('i').tofile(src/(key+'.drop'))
            if g not in tags:(v*.1).astype('f').tofile(src/(key+'.xyz'))
    save(src/'parts.json',labels)
if __name__=='__main__':prepare()
