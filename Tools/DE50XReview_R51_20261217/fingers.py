from solve import *
from touch import *
from scipy.ndimage import maximum_filter1d
begin=time.time()
# Weight the distal joint chain only. The same directional contact pad is used in all clips.
pads=[]
for i in (8,12,16,20):
    pads.append(spread(.31*weights[:,i]+.84*weights[:,i+1]+weights[:,i+2]+.11*weights[:,i-1],7))
pads=np.array(pads,'f')
P=skin['base'];indexFinger=np.argmax(pads[:,idsL],axis=0)
mask=pads[:,idsL].max(0)
p=np.lib.format.open_memmap(w/'final.npy',mode='w+',dtype='f',shape=xyz.shape)
p[:]=np.load(w/'clean.npy','r');mx=np.load(w/'mx.npy')
contacts=np.load(w/'new_hands.npy')
g=list(fields(mx))
print('start',time.time()-begin,flush=True)
def move_fingers(boost,axis,amount,clip=1.):
    for e in cuts:
        ids=getframes(e)
        signal=boost[ids]
        if not signal.any():continue
        amp=gaussian_filter1d(maximum_filter1d(signal,3,axis=0),1,axis=0)
        amp=np.maximum(signal,amp*.88)
        for a,i in enumerate(ids):
            if amp[a].max()<1.e-5:continue
            lift=amp[a]@pads
            p[i]+=lift[:,None]*(mx[i,0,:3,:3]@axis*amount)
def test(ids):
    contacts[ids]=crosscheck(p[ids],triR,idsL)
def stats():
    h=contacts.sum(1)
    print('overlap',np.sum(h>0),int(h.max()),int(h.argmax())+1,round(time.time()-begin,2),flush=True)
def projection(ids):
    if not len(ids):return
    q=p[ids]
    for i in [3,4,0]:
        t,grid,o,h=g[i];correct(q,side,t[ids],grid,o,h,G.indptr,G.indices,.03,6)
    p[ids]=q
@njit(cache=True,parallel=True)
def surface(p,hits,ids,L,R,ptr,nbr,smooth_steps):
    for j in prange(len(ids)):
        f=ids[j];a=p[f];n=len(a)
        dp=np.zeros((n,3),np.float32)
        prev=np.zeros((n,3),np.float32)
        flag=np.zeros(n,np.uint8);work=np.empty(n,np.int32);seen=0
        for s in range(len(L)):
            if not hits[f,s]:continue
            ix=L[s];x,y,z=a[ix];best=9.;dx=0.;dy=0.;dz=0.
            for t in range(len(R)):
                i,k,l=R[t]
                ax=a[i,0]-x;ay=a[i,1]-y;az=a[i,2]-z
                if abs(ax)>2.8 or abs(ay)>2.8 or abs(az)>2.8:continue
                bx=a[k,0]-x;by=a[k,1]-y;bz=a[k,2]-z
                cx=a[l,0]-x;cy=a[l,1]-y;cz=a[l,2]-z
                ex=bx-ax;ey=by-ay;ez=bz-az
                fx=cx-ax;fy=cy-ay;fz=cz-az
                ee=ex*ex+ey*ey+ez*ez;ff=fx*fx+fy*fy+fz*fz;ef=ex*fx+ey*fy+ez*fz
                ae=-ax*ex-ay*ey-az*ez;af=-ax*fx-ay*fy-az*fz
                det=ee*ff-ef*ef
                if det>1.e-14:
                    u=(ae*ff-af*ef)/det;v=(af*ee-ae*ef)/det
                    if u>=0. and v>=0. and u+v<=1.:
                        rx=ax+u*ex+v*fx;ry=ay+u*ey+v*fy;rz=az+u*ez+v*fz
                        d=rx*rx+ry*ry+rz*rz
                        if d<best:best=d;dx=rx;dy=ry;dz=rz
                        continue
                for edge in range(3):
                    u=min(1.,max(0.,-(ax*ex+ay*ey+az*ez)/(ex*ex+ey*ey+ez*ez+1.e-15)))
                    rx=ax+u*ex;ry=ay+u*ey;rz=az+u*ez
                    d=rx*rx+ry*ry+rz*rz
                    if d<best:best=d;dx=rx;dy=ry;dz=rz
                    ax,ay,az,bx,by,bz,cx,cy,cz=bx,by,bz,cx,cy,cz,ax,ay,az
                    ex=bx-ax;ey=by-ay;ez=bz-az
            r=np.sqrt(best)
            amp=min(.44,r+(.041 if smooth_steps else .018))/max(.000001,r)
            dp[ix,0]=dx*amp;dp[ix,1]=dy*amp;dp[ix,2]=dz*amp
            work[seen]=ix;flag[ix]=1;seen+=1
        count=seen
        for it in range(smooth_steps):
            old=count
            for v in range(old):
                ix=work[v]
                for e in range(ptr[ix],ptr[ix+1]):
                    k=nbr[e]
                    if not flag[k]:
                        work[count]=k;count+=1;flag[k]=1
            for v in range(count):
                ix=work[v]
                for k in range(3):
                    t=0.
                    for e in range(ptr[ix],ptr[ix+1]):t+=dp[nbr[e],k]
                    t/=max(1,ptr[ix+1]-ptr[ix])
                    prev[ix,k]=t*.55+dp[ix,k]*.45 if v<seen else t*.9+dp[ix,k]*.1
            for v in range(count):
                ix=work[v]
                for k in range(3):dp[ix,k]=prev[ix,k]
        for v in range(count):
            ix=work[v]
            for k in range(3):a[ix,k]+=dp[ix,k]*1.12
stats()
# Broader knuckle response at high-overlap poses, local fitting for small fingertip gaps.
f,v=np.nonzero(contacts)
amp=np.zeros((N,4),'f')
np.add.at(amp,(f,indexFinger[v]),1.)
sig=smooth((amp-15)/110)
move_fingers(sig,np.array([-.24,1.,-.015]),.53)
ids=np.unique(np.r_[np.where(maximum_filter1d(amp.max(1),13)>0)[0],np.where(np.load(w/'newcontacts.npy')[:,:,:,0].min((1,2))<.01)[0]])
projection(ids)
for sl in np.array_split(ids,max(1,len(ids)//260)):test(sl)
stats()
for step in range(22):
    ids=np.flatnonzero(contacts.sum(1))
    if not len(ids):break
    surface(p,contacts,ids,idsL,triR,G.indptr,G.indices,5 if step<6 else (2 if step<9 else 0))
    for sl in np.array_split(ids,max(1,len(ids)//260)):
        projection(sl);test(sl)
    stats()
print('Residual', [(int(i)+1,int(contacts[i].sum()),str(skin['names'][weights[idsL[contacts[i]>0]].sum(0).argmax()])) for i in np.flatnonzero(contacts.sum(1))[:16]],flush=True)
np.save(w/'final_hands.npy',contacts);p.flush()
assess(p,'fixed',mx)
