"""Restore the web volume under load, with the nail and contact pad masked off."""
from pose12 import *
from relax6 import band,spread_mask
import solve12
base_pose=solve12.shape
G=W[idx][:,idx];weights1=np.asarray(G.sum(1))[:,0]
# Joint rings, not adjacent fingers or the nail.
zone0=smooth(-2.5,-.55,t)*smooth(.14,.76,w)*smooth(4.45,3.05,t)
zone0*=smooth(-1.25,-2.1,qGrip[:,0])+np.minimum(1.,smooth(.1,.8,wts[idx,J2]+wts[idx,J3]))
zone0=np.minimum(1,zone0)
zone0*=smooth(.65,.99,weights1)
primary=(wts[idx,J2]+wts[idx,J3])
def refine(i,iters=6):
    skin,pose=base_pose(i,iters)
    f=active[i]
    if f==0:return skin,pose
    start=skin.copy()
    k=zone0[:,None]*smooth(.05,.78,f)
    for j in range(26):
        dx=G@skin-skin*weights1[:,None]
        skin+=.53*k*dx
    # Keep a continuous silhouette through the metacarpal and the proximal bone.
    y=unit(pose[2,:3,3]-pose[1,:3,3])
    origin=pose[1,:3,3]
    x=unit(np.cross(y,pose[2,:3,2]));z=np.cross(x,y)
    ax=(skin-origin)@np.stack([x,y,z],axis=1)
    wt=smooth(.18,.60,w)*smooth(-2.45,.04,t)*smooth(3.60,1.2,t)
    wt*=smooth(-1.6,-2.35,skin[:,0])
    taper=wt*f
    # Recover transverse pad mass lost to relaxation without stretching the tip.
    normal=np.outer(ax[:,0]*.158,x)+np.outer(ax[:,2]*.20,z)
    skin+=normal*taper[:,None]
    return skin,pose
solve12.shape=refine
if __name__=='__main__':run(sys.argv[1])
