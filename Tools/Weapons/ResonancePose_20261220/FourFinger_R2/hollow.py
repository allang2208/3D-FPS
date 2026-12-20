from core import *
from scipy.interpolate import PchipInterpolator
from restore import field
def ease(a):
    a=np.clip(a,0.,1.)
    return a*a*(3.-2.*a)
def body(n):
    g,t=raw(work/n/'grip.bin');p,_=raw(work/'ash12_0'/'grip.bin')
    # Difference of exported model origins; the upper clamp is variant-specific.
    delta=(g.max(0)+g.min(0)-p.max(0)-p.min(0))*.5
    delta[0]=g.max(0)[0]-p.max(0)[0]
    delta[2]=g.min(0)[2]-p.min(0)[2]
    return g,t,delta
def fit(xyz,k=1):
    if not k:return xyz.copy()
    v=xyz.copy()
    x,y,h=xyz.T
    z=-h
    # Lower the inside of the bridge only at the toe of the triangular opening.
    mid=199.5
    effect=ease((y-162)/31)*ease((232-y)/23)
    disp=PchipInterpolator([0,26,45,60,68,82,94,110,115],[0,0,3,9.5,11.5,8.4,3.,0.,0.])(z.clip(0,115))*effect
    Z=z+disp
    # Cross-sections between the back of the sloping beam and the front outer edge.
    z0=[0,10,16,20,26,32,40,50,60,66,70,82,92,107,112]
    L=[134,134,136,138,142,142,142,146,151,154,156,162,166,177,178]
    R=[250,250,250,250,250,250,246.6,239.5,235,232.5,230.6,225.4,220.8,212.6,210.]
    InnerA=[171,177,172,171,172,175,180.2,186.2,192.1,195.1,196.7,194,190,191,190]
    InnerB=[230,228,230,230,230,226,219.4,213.3,208.1,205.2,203.,202.,199,198,198]
    dA=[0,2.7,7.9,9.5,11.6,12.6,14,13.8,12.8,11.8,10.2,6.2,1.8,0.,0.]
    dB=[0,0,0,.1,.6,2.2,5.1,7.3,9.1,9.6,9.7,5.7,1.5,0.,0.]
    def ip(row):return PchipInterpolator(z0,row)(z.clip(0,112))
    l,r,a,b,da,db=map(ip,[L,R,InnerA,InnerB,dA,dB])
    # Width and thickness remain unchanged outside the hand-contact region.
    dy=np.where(y<a,-da*np.clip((y-l)/(a-l),0,1),
       np.where(y>b,db*np.clip((r-y)/(r-b),0,1),-da+(db+da)*(y-a)/(b-a)))
    dy*=ease((z-6)/10)
    v[:,1]+=dy*k
    v[:,2]-=disp*k
    return v
def make(n,k):
    g,f,delta=body(n)
    p=fit(g-delta,k)+delta
    name=n+'_'+str(int(round(k*100)))
    d,lo,step=field(p,f,.44)
    np.savez(w/f'grip_{name}.npz',p=p,f=f,d=d,lo=lo,step=step)
    print(n,k,delta,flush=True)
if __name__=='__main__':
    for n in NAMES:
        for k in [1.,.7,0.]:
            make(n,k)
