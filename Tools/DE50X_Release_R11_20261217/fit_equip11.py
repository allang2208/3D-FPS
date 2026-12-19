"""Pad clearance for the pre-existing equip clip. The action, duration and camera are unchanged."""
from common11 import *
d=np.load(w9/'equip.npz');p=d['p'];m=d['m'];b=d['bones']
w=spread(wts[:,51]+wts[:,50]*.44,4)
for f in range(1,88):
    fac=.79*smooth(1,8,f)*smooth(24,16,f)+.46*smooth(63,69,f)*smooth(80,73,f)
    if fac<=0:continue
    p[f]+=np.outer(w,m[f,0,:3,:3]@[-fac,.0,-.15*fac])
np.savez(root11/'equip.npz',p=p,m=m,bones=b,contact=d['contact'])
