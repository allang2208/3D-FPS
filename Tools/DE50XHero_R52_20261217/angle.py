from base import *
from scipy.spatial import cKDTree
def ramp(a,b,x):
 t=np.clip((x-a)/(b-a),0,1);return t*t*(3-2*t)
def rest_adjust(p,m,xscale,spin):
    # Local adjustment on heel of palm plus a small change of the presentation angle.
    u=transform(p[LI],invert(m[0]))
    x,y,z=u.T
    wt=ramp(34.1,28.25,y)*ramp(-22.,-9.,x)*ramp(-2.5,-6.95,x)
    wt*=.69+.31*ramp(-10,-16,z)
    dev=np.stack([xscale*wt,-.57*xscale*wt,-.26*wt*xscale],axis=1)
    p[LI]=transform(u+dev,m[0])
    c=np.array([.8,32,-13.])
    q=r('z',spin);roll=M(q,c-q@c)
    p[:]=transform(p,roll)
    m[:5]=roll@m[:5]
if __name__=='__main__':
    H=np.load(out/'hero.npz');p=H['p'];m=H['m']
    configs=[(0,0),(1.8,0),(2.85,0),(1.5,5),(2.2,5),(2.5,8),(1.9,-5),(2.5,-8),(3.5,-6)]
    y=np.tile(p[0],(len(configs),1,1));t=np.tile(m[0],(len(configs),1,1,1))
    for i,(xscale,spin) in enumerate(configs):rest_adjust(y[i],t[i],xscale,spin)
    np.savez(out/'angle.npz',p=y,m=t)
    from preview import sheets
    sheets('angle',range(len(y)),'candidates',496,3)
