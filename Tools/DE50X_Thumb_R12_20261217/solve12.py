from path12 import *
from scipy.sparse import csr_matrix
from scipy.linalg import orthogonal_procrustes
a=np.load(root12/'angles.npy')
# The web can settle against the palm, while the nail, tip and skin above it are one rigid patch.
zone=(TH>.035)&(station>-5)
idx=np.where(zone)[0];lookup=np.full(len(TH),-1,dtype='i');lookup[idx]=np.arange(len(idx))
w=TH[idx];t=station[idx]
qGrip=xform(P[125,idx],h[125])
web=smooth(-1.49,-2.64,qGrip[:,0])*smooth(.225,.79,w)
wrist_fixed=smooth(.36,.80,w)*smooth(-1.6,-2.28,qGrip[:,0])
outer=smooth(.2,.84,wts[idx,J2]+wts[idx,J3])
wrist_fixed=np.maximum(outer,wrist_fixed)
web=np.maximum(outer,web)
active=smooth(32.,86.,np.arange(len(P)))*smooth(316.,267.,np.arange(len(P)))
def shift(u,amount):
    return Rotation.from_rotvec(np.outer(amount,[0.,1.,0.])).apply(u)
roll=1.89*(1.-smooth(-1.34,2.78,t))
prox=shift(U[idx]*[.915,.986,.903],roll)
tip=shift(TIP[idx],roll)
# Broad, continuous anchor in the web. The tip is never blended from two different shapes.
hard=smooth(1.24,3.74,t)*smooth(.16,.9,w)
dom=web*smooth(-2.65,.96,t)
def rigid(i):return tune_pose(i,a[i])
def frame(i):
    points,r=rigid(i);j1,j2,j3=points
    v1=prox@r[1].T+j2;v2=tip@r[2].T+j3
    end=smooth(-.61,.25,END_LOCAL[idx,1])
    target=v1+(v2-v1)*end[:,None]
    # Aim the pose from the solved palm frame with fixed local phalanx lengths.
    return target,points,r
# As-rigid-as-possible correction at the actual V9 topology.
verts,edges=W.nonzero()
use=zone[verts]&zone[edges]
left=lookup[verts[use]];rightEdge=lookup[edges[use]]
raw=RAW[idx]
diff=raw[left]-raw[rightEdge]
dw=np.clip(1./np.maximum(norm(diff),.04),.7,10.)
dw/=np.median(dw)
N=len(idx)
def add3(A):
    return np.column_stack([np.bincount(left,weights=A[:,j],minlength=N) for j in range(A.shape[1])])
A=coo_matrix((dw,(left,rightEdge)),shape=(N,N)).tocsr()
D=np.array(A.sum(1)).ravel()
# Retain the R11 wrist contact. Solve only the thumb and thenar transition.
pin=.035+.23*dom+30*hard+55*(1.-smooth(.05,.5,web)*smooth(-4.,-1.,t))
lap=diags(D+pin)-A
linear=factorized(lap.tocsc())
def arap(goal,count=8):
    s=goal.copy()
    ref=diff*dw[:,None]
    for k in range(count):
        mats=add3(((s[left]-s[rightEdge])[:,:,None]*ref[:,None,:]).reshape(-1,9)).reshape(-1,3,3)
        U0,_,V0=np.linalg.svd(mats)
        U0[:,:,2]*=np.sign(np.linalg.det(U0@V0))[:,None]
        R=U0@V0
        rhs=add3(mv(.5*(R[left]+R[rightEdge]),ref))
        s=linear(rhs+goal*pin[:,None])
    return s
stable=np.array([xform(P[k,idx],h[k]) for k in [125,258]])
def skinpose(i,iters=6):
    target,points,r=frame(i)
    base=xform(P[i,idx],h[i])
    blend=smooth(123,134,i)*smooth(262,248,i)
    anchor=base+(stable[0]+(stable[1]-stable[0])*smooth(204.,258.,i)-base)*blend*smooth(.025,.44,w)[:,None]
    root=anchor+(target-anchor)*dom[:,None]
    skin=arap(root,iters)
    keep=wrist_fixed*smooth(-4.,-1.83,t)
    skin=anchor+(skin-anchor)*keep[:,None]
    skin+=(target-skin)*hard[:,None]
    return skin,points,r
def shape(i,iters=6):
    base=xform(P[i,idx],h[i]);pose=local[i,THUMB].copy()
    fac=active[i]
    if fac==0:return base,pose
    fit,points,frames=skinpose(i,iters)
    if fac<1.:
        rest=base.copy()
        # Orient before interpolating rest/target to avoid losing cross sectional area.
        sub=(wts[idx,J3]>.61)
        origin=rest[sub].mean(0);end=fit[sub].mean(0)
        rot,_=orthogonal_procrustes(rest[sub]-origin,fit[sub]-end)
        axis=Rotation.from_matrix(rot.T).as_rotvec()
        align=Rotation.from_rotvec(axis*fac).as_matrix()
        ref=(rest-origin)@align.T
        dest=(fit-end)@rot.T@align.T
        arc=ref+(dest-ref)*fac+origin+(end-origin)*fac
        lerp=base+(fit-base)*fac
        k=smooth(-.32,3.01,t)*smooth(.23,.84,w)
        fit=lerp+k[:,None]*(arc-lerp)
    roots=pose[:,:3,3]
    pose[:,:3,3]=roots+(points-roots)*fac
    pose[:,:3,:3]=turn(pose[:,:3,:3],frames,fac)
    return fit,pose
def run(mode):
    trial=mode=='mini'
    pick=[41,62,82,111,131,144,156,169,177,184,193,197,202,207,214,222,228,235,242,252,261,271,284,295] if trial else np.flatnonzero(active>0)
    q=P.copy();bones0=B.copy()
    for i in pick:
        y,r=shape(i);q[i,idx]=xform(y,M[i,0]);bones0[i,THUMB]=M[i,0]@r
    np.savez(root12/(mode+'.npz'),p=q,bones=bones0,m=M,contact=BASE['contact'])
if __name__=='__main__':run(sys.argv[1])
