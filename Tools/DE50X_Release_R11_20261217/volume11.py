"""Restore volume in the base of the right thumb after contact correction."""
from common11 import *
from scipy.interpolate import PchipInterpolator
from relax6 import band,spread_mask
from scipy.ndimage import gaussian_filter1d
def polish():
    a=np.load(root11/'solved.npz');p=a['p'];m=a['m'];b=a['bones']
    flags=np.load(root11/'solved_pairs.npz')['mask']
    surf=band(spread_mask((flags&2)>0,14,11.),4,1.75)
    for i in np.flatnonzero(surf.max(1)>.001):
        v=surf[i,:,None]
        for _ in range(48):p[i]+=.63*v*(W@p[i]-p[i])
    for f in range(147,246):
        alpha=smooth(147,176,f)*smooth(246,221,f)
        q=xform(p[f],inv(m[f,0]));x,y,z=q.T
        u=.82*(y-32)+.572*(z+10.16);d=-.572*(y-32)+.82*(z+10.16)
        # Correct tangent and radial thickness on concentric sections, not by camera scaling.
        c=np.interp(u,[-4.,-3.,-2.,-1.5,-.9,-.3,.4,.9,1.6,2.5,3.3,5.],[-1.,-.82,-.49,-.28,-.13,.0,.055,.096,.32,.73,1.,1.05])
        u0=[-5,-3.5,-2.8,-2.1,-1.4,-.85,-.25,.35,.8,1.2,1.6,2.1,2.65,3.25,4.5,6.]
        add=PchipInterpolator(u0,[0,.02,.20,.4,.66,.84,1.,1.,.90,.77,.67,.50,.31,.2,0,0])(np.clip(u,-5,6))
        w=alpha*smooth(-1.16,-2.19,x)*smooth(.085,.55,wts[:,THUMB].sum(1))*smooth(3.3,1.45,abs(d-c))
        delta=add*(.96*np.tanh((d-c)*3.05)-.06)
        off=np.stack([add*(.14*(x+3.1)-.16),-.572*delta,.82*delta],axis=1)*w[:,None]
        for _ in range(4):off+=.42*(W@off-off)
        p[f]+=off@m[f,0,:3,:3].T
    np.savez(root11/'volume.npz',p=p,m=m,bones=b,contact=a['contact'])
if __name__=='__main__':polish()
