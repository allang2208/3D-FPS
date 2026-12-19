from pads9 import *
from relax6 import band,spread_mask
a=np.load(work/'emptyC.npz')
p,m,b=a['p'],a['m'],a['bones']
r=np.load(work/'emptyC_pairs.npz')
c=band(spread_mask((r['mask']&2)>0,12,9.),3,1.36)
for i in range(0,24):
    v=c[i,:,None]
    for _ in range(25):p[i]+=.68*v*(W@p[i]-p[i])
# Keep the web separation, fade the corrective in just after the moving crown has cleared the fingertip.
d=np.load(work/'emptyB.npz')['p']
for i in range(221,244):
    x,y,z=xform(d[i],inv(m[i,1])).T
    v=smooth(244.,239.,i)*smooth(221.,233.,i)*smooth(4.8,2.3,np.hypot(y-38.,z+7.))*(~right)
    p[i]+=v[:,None]*(d[i]-p[i])
np.savez(work/'empty.npz',p=p,m=m,bones=b,contact=a['contact'])
