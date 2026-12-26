"""Offline rigid-link IK and measured linear skin support, no Blender dependencies."""
import numpy as np
from numba import njit
from scipy.spatial.transform import Rotation
from scipy.ndimage import gaussian_filter1d, maximum_filter1d

from choreography import Y, P, R, AY, AP, AR, PIN, LIFT, SETTLE, J, REST, S, rise
from paths import SAMPLES, FPS

geo = np.load(SAMPLES/"geometry.npz")
V, ids, weights = geo["v"], geo["ids"], geo["w"]
bind = geo["rest"].astype(float)
pos = bind[:, :3, 3]
orient = bind[:, :3, :3]
tail = geo["tails"]
length = np.linalg.norm(tail-pos, axis=1)
parent = np.array([0,0,1,2,3,4,5,6,7,8,9,10,11,9,1]+list(range(14,35)))
assert len(parent) == len(bind)
face = np.arange(2,10)
back = np.arange(14,35)
labels = ids[np.arange(len(V)),weights.argmax(1)]


def chain(yaw, pitch, bank, sign):
    """Orthonormal frame without an up-vector singularity on overhanging links."""
    y,p,r = map(np.deg2rad,(yaw,pitch,bank))
    sy,cy,sp,cp,sr,cr = [x[...,None] for x in
                          (np.sin(y),np.cos(y),np.sin(p),np.cos(p),np.sin(r),np.cos(r))]
    x = np.concatenate((cy,-sign*sy,sy*0),axis=-1)
    a = np.concatenate((sign*sy*cp,cy*cp,sign*sp),axis=-1)
    z = np.concatenate((-sy*sp,-sign*cy*sp,cp),axis=-1)
    return np.stack((sign*(cr*x-sr*z),sign*a,sr*x+cr*z),axis=-1)


def fk(v):
    n = len(v)
    delta = np.broadcast_to(np.eye(3),(n,len(bind),3,3)).copy()
    centers = np.broadcast_to(pos,(n,len(bind),3)).copy()
    centers[:,1] += v[:,:3]
    for bones, y,p,r,sg in [(face,Y,P,R,-1),(back,AY,AP,AR,1)]:
        axes = chain(v[:,y],v[:,p],v[:,r],sg)
        delta[:,bones] = axes @ orient[bones].transpose(0,2,1)
        offsets = axes[:,:-1,:,1]*length[bones[:-1],None]
        centers[:,bones[0]] = centers[:,1]
        centers[:,bones[1:]] = centers[:,1,None]+offsets.cumsum(1)
    for k in (10,11,12,13,35):
        pr = parent[k]
        centers[:,k] = centers[:,pr]+delta[:,pr]@(pos[k]-pos[pr])
        if k in (13,35):
            delta[:,k] = delta[:,pr]
        else:
            e = np.zeros((n,3))
            if k == 10:
                e[:,0] = v[:,J]
            else:
                e[:,[0,2]] = v[:,91+(k-11)*2:93+(k-11)*2]
            twist = Rotation.from_euler("XYZ",e,degrees=True).as_matrix()
            delta[:,k] = delta[:,pr] @ orient[k] @ twist @ orient[k].T
    return delta, centers


def skin_matrices(d,c):
    return np.concatenate((d,(c-np.einsum("nbij,bj->nbi", d, pos))[...,None]),axis=-1)


@njit(cache=True)
def support(m, vertices, ii, ww, group):
    low = np.full((len(m),36),1e5)
    for f in range(len(m)):
        for j in range(len(vertices)):
            x,y,z = vertices[j]
            value = 0.
            for k in range(ww.shape[1]):
                if ww[j,k] != 0.:
                    a = m[f,ii[j,k],2]
                    value += ww[j,k]*(x*a[0]+y*a[1]+z*a[2]+a[3])
            b = group[j]
            if value < low[f,b]:
                low[f,b] = value
    return low


def minima(v,part=None):
    m = skin_matrices(*fk(v))
    if part is None:
        return support(m,V,ids,weights,labels)
    return support(m,V[part],ids[part],weights[part],labels[part])


def tipxy(v):
    yaw = np.radians(v[:,AY])
    arm = length[back]*np.cos(np.radians(v[:,AP]))
    return v[:,:2]+np.stack((arm*np.sin(yaw),arm*np.cos(yaw)),axis=-1).sum(1)


def pin(v, anchor):
    # Hold the cast end at one world point while the middle coils take up
    # slack. A damped inverse Jacobian shares motion along the trunk.
    xy = tipxy(v)
    goal = xy+v[:,PIN,None]*(anchor-xy)
    flex = .025+np.sin(np.pi*S)**2
    for _ in range(7):
        a = np.radians(v[:,AY])
        j = np.stack((np.cos(a),-np.sin(a)),axis=1)*length[back]*np.cos(np.radians(v[:,None,AP]))
        jt = j.transpose(0,2,1)*flex[None,:,None]
        correction = jt @ np.linalg.solve(j@jt+np.eye(2)*25,(goal-tipxy(v))[...,None])
        v[:,AY] += np.clip(np.degrees(correction[...,0]),-3.,3.)


def floor(v):
    # Derive clearance from skinned vertices including the hammer spikes,
    # not the pivot. Raise at the flexible rings; the casting stays rigid.
    lower = (V[:,1]>453)
    upper = (V[:,1]<-166)
    hshape = np.r_[np.zeros(9),np.sin(np.linspace(0,np.pi,12))]
    reach = np.sum(length[back]*hshape)*np.pi/180
    target = np.maximum(.42,v[:,LIFT])
    flat = np.clip(1-abs(v[:,AP][:,12:18]-REST[AP][12:18]).max(1)/2.5,0,1)
    for _ in range(3):
        hammer = minima(v,lower)[:,34]
        delta = target-hammer
        # Always plant a resting tip. Airborne beats only get a lower bound.
        change = np.maximum(delta,0)+np.minimum(delta,0)*flat
        v[:,AP] += change[:,None]*hshape/reach
    # Prop up the neck instead of rotating the mandible shut. Allow the skull
    # to settle onto its side only in the terminal collapse.
    for _ in range(6):
        chin = minima(v,upper)[:,8:13].min(1)
        correction = .65-chin
        correction = np.maximum(correction,0)+np.minimum(correction,0)*v[:,SETTLE]
        v[:,P] += correction[:,None]*np.array([0,.03,.06,.10,.11,.10,.09,0])
    return v


def inertia(v, cyclic):
    # Substep an overdamped response driven by the lift of the tail base.
    # Only small torsion reaches the rigid tip. Leave markers and bearing intact.
    signal = v[:,AP][:,8:15].mean(1)
    drive = np.tile(signal[:-1],3) if cyclic else signal
    x, velocity, lag = drive[0], 0., []
    dt = 1/(FPS*8)
    for value in drive:
        for _ in range(8):
            velocity += (1050*(value-x)-67*velocity)*dt
            x += velocity*dt
        lag.append(x-value)
    lag = np.asarray(lag)
    if cyclic:
        lag = lag[len(signal)-1:2*len(signal)-1]
    else:
        lag *= rise(np.arange(len(v)),0,5)*rise(np.arange(len(v))[::-1],0,9)
    v[:,AR] += (4.6*np.tanh(lag/23))[:,None]*rise(S,.37,.92)


def body_support(v):
    low = minima(v,(V[:,1]>-158)&(V[:,1]<360)).min(1)
    add = np.maximum(0,.26-low)
    add = np.maximum(add,gaussian_filter1d(maximum_filter1d(add,3),1.15))
    v[:,2] += add
    return v


def solve(raw, start=None, end=None, cyclic=False):
    v = raw.copy()
    inertia(v,cyclic)
    # Set the belly first. This includes the extra clearance of rolled plates
    # so a grounded jaw or hammer is not lifted off the floor afterwards.
    v = floor(body_support(v))
    ref = floor(body_support(REST[None].copy()))
    pin(v,tipxy(ref)[0])
    for i,target in ((0,start),(-1,end)):
        if target is None:
            continue
        diff = target-v[i]
        window = 1-rise(np.arange(len(v)),0,6)
        v += (window if i==0 else window[::-1])[:,None]*diff
    low = minima(v).min(1)
    v[:,2] += np.maximum(0,.20-low)
    low = np.maximum(.20,low)
    d,c = fk(v)
    local = orient.transpose(0,2,1) @ d[:,parent].transpose(0,1,3,2) @ d @ orient
    q = Rotation.from_matrix(local.reshape(-1,3,3)).as_quat(scalar_first=True).reshape(len(v),-1,4)
    signs = np.where((q[1:]*q[:-1]).sum(2)<0,-1.,1.).cumprod(axis=0)
    q[1:] *= signs[...,None]
    assert np.isfinite(q).all()
    return dict(q=q, loc=v[:,:3]@orient[1], centers=c, mat=skin_matrices(d,c),
                floor=low, angles=v)
