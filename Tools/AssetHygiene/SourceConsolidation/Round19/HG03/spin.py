# G18DualSpinR3 / reuse.py with the minimal X13 solve, Hands R2 data and pole solver.
# All motion inputs are relative to the isolated author directory.
from pathlib import Path
import sys,json,os
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np
from scipy.spatial.transform import Rotation
job=Path(sys.argv[1]).resolve()
output=Path(sys.argv[2]).resolve()
output.mkdir(parents=True,exist_ok=False)
donor=job/'donor'
previous=job/'pair'
raw=dict(np.load(job/'rig_single.npz'))
def unit(x):return x/np.maximum(np.linalg.norm(x,axis=-1,keepdims=True),1e-10)
def mv(r,x):return np.einsum('...ij,...j->...i',r,x)
def norm(x):return np.linalg.norm(x,axis=-1)
def inv(x):return np.linalg.inv(x)
def xform(v,m):return v@m[...,:3,:3].swapaxes(-1,-2)+m[...,None,:3,3]
def turn(a,b,u):
    rot=Rotation.from_matrix(b@a.swapaxes(-1,-2)).as_rotvec()
    return Rotation.from_rotvec(rot*np.asarray(u)[...,None]).as_matrix()@a
def mat(r=np.eye(3),p=np.zeros(3)):
    b=np.broadcast_shapes(np.shape(r)[:-2],np.shape(p)[:-1])
    a=np.broadcast_to(np.eye(4),b+(4,4)).copy();a[...,:3,:3]=r;a[...,:3,3]=p
    return a
def between(x,y):
    x=unit(x);y=unit(y);z=np.cross(x,y)
    theta=np.arctan2(norm(z),np.sum(x*y,axis=-1))
    return Rotation.from_rotvec(unit(z)*theta[...,None]).as_matrix()
def smooth(a,b,t):
    z=np.clip((t-a)/(b-a),0,1);return z*z*(3-2*z)
def mats(q):return Rotation.from_quat(q.reshape(-1,4)).as_matrix().reshape(q.shape[:-1]+(3,3))
def quat(r):return Rotation.from_matrix(r.reshape(-1,3,3)).as_quat().reshape(r.shape[:-2]+(4,))
ns=raw['names'].tolist();I=ns.index
wp=I('WPN_root');mag=I('WPN_SOCKET_Magazine');sl=I('WPN_Slide')
parents=raw['parents'].tolist()+['WPN_root'];ns.append('X13_MagazineB')
J=np.array([I(n) if n else -1 for n in parents])
def extend(a):return np.concatenate((a,a[...,mag:mag+1,:,:]),axis=-3).astype('d')
rest=extend(raw['rest']);orig=extend(raw['idle'][0]);grip=inv(orig[wp])@orig
def rel(x):
    a=inv(x[...,J,:,:])@x;a[...,0,:,:]=x[...,0,:,:];return a
bind=rel(rest);old=rel(orig);M=mat(np.diag([-1.,1.,1.]))
def rot(a):return a[...,:3,:3]
def pos(a):return a[...,:3,3]
arms={s:[i for i,k in enumerate(ns) if 11<=i<65 and k.endswith('_'+s)] for s in 'lr'}
gun=[j for j,n in enumerate(ns) if n.startswith(('WPN_','X13_'))]
digits=('index','thumb','pinky','middle','ring')
from scipy.spatial.transform import Rotation as R
from scipy.ndimage import gaussian_filter1d as blur
from scipy.spatial import cKDTree
def load_pose(fn):
    with np.load(fn) as d:ch=d['channels'].astype('d');sc=d['scales'].astype('d')
    y=bind@mat(mats(ch[:,:,[4,5,6,3]]),ch[:,:,:3]*100)
    for j,k in enumerate(J):
        if k>=0:y[:,j]=y[:,k]@y[:,j]
    return y,sc
def orient(r,v,t):return between(mv(r,v),t)@r
def chain(p,j,q):
    r=p[:,J[j]]
    p[:,j]=r@mat(q,pos(bind[j]))
def pole_reach(p,s,wrist,hand_axis=None):
    ids=[I(q+'_'+s) for q in ('clavicle','upperarm','lowerarm','hand')]
    cl,up,lo,h=ids
    start=pos(p[:,up]);elbow=pos(p[:,lo])
    a=norm(pos(bind[lo]));d=norm(pos(bind[h]));ray=unit(wrist-start)
    span=np.clip(norm(wrist-start),abs(a-d)+.1,a+d-.12)
    start=wrist-ray*span[:,None]
    pole=elbow-start
    pole=unit(pole-ray*(pole*ray).sum(1)[:,None])
    along=(a*a-d*d+span*span)/(2*span)
    mid=start+along[:,None]*ray+np.sqrt(np.maximum(0.,a*a-along*along))[:,None]*pole
    if hand_axis is not None:
        # Keep the same hand path and absorb excess wrist deviation at the elbow.
        fore=unit(wrist-mid)
        deviation=np.degrees(np.arccos((fore*hand_axis).sum(1).clip(-1,1)))
        gain=blur(smooth(17,48,deviation)*.50,2.6,axis=0)
        better=unit(fore+(hand_axis-fore)*gain[:,None])
        adjusted=wrist-better*d
        start=adjusted+unit(start-adjusted)*a
        mid=adjusted
    p[:,cl,:3,3]=start-mv(rot(p[:,cl]),pos(bind[up]))
    for name,i,j,x,y in [('upperarm',up,lo,start,mid),('lowerarm',lo,h,mid,wrist)]:
        r=rot(p[:,i]);u=orient(r,pos(bind[j]),y-x)
        shift=u@r.swapaxes(1,2)
        p[:,i]=mat(u,x)
        for k in ('01','02'):
            t=I(name+'_twist_'+k+'_'+s)
            frac=norm(pos(rest[t])-pos(rest[i]))/norm(pos(bind[j]))
            p[:,t]=mat(shift@rot(p[:,t]),x+frac*(y-x))
pose_arm=pole_reach
rig=np.load(donor/'rig.npz')
nn=rig['names'].tolist();par=np.array([nn.index(k) if k else -1 for k in rig['parents']]);nr=rig['rest'].astype('d')
def readR3(side,key):
    d=np.load(donor/side/(key+'.npz'))
    a=d['channels'].astype(float)
    p=mat(mats(a[:,:,[4,5,6,3]]),a[:,:,:3]*100)
    for i,j in enumerate(par):
        p[:,i]=p[:,j]@inv(nr[j])@nr[i]@p[:,i] if j>=0 else nr[i]@p[:,i]
    return p
def save(side,key,p,src):
    dst=output/side;dst.mkdir(exist_ok=True)
    l=inv(bind)@rel(p)
    q=quat(rot(l));q[1:]*=np.cumprod(np.where((q[:-1]*q[1:]).sum(2)<0,-1.,1.),axis=0)[:,:,None]
    ch=np.concatenate([pos(l)*.01,q[:,:,[3,0,1,2]]],2)
    ids=arms[side]+gun+[I('ik_hand_'+side),I('ik_hand_gun')]
    src['channels'][:,ids]=ch[:,ids];np.savez(dst/(key+'.npz'),**src)
def interpolate(a,b,t):
    return mat(turn(rot(a),rot(b),t),pos(a)+(pos(b)-pos(a))*np.asarray(t)[...,None])
import hashlib

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def run(side,key):
    source=previous/side/(key+'.npz')
    dry=key.endswith('_empty')
    p,_=load_pose(source);src=dict(np.load(source))
    idle,_=load_pose(job/side/('idle_empty.npz' if dry else 'idle.npz'))
    held=inv(idle[0,wp])@idle[0]
    r=readR3(side,key)
    n=nn.index('WPN_root');h=I('hand_'+side);rh=nn.index(ns[h])
    start=inv(r[0,n])@r[0,rh]
    # Factor the gun's native spin away from the wrist, including the R3
    # canted axes used with optics and long muzzle attachments.
    driver=r[:,rh]@inv(start)
    orbit=inv(driver)@r[:,n]
    t=np.arange(len(p))/float(src['fps'])
    # The approved 1911 pivot is on the X=0 plane. Solve R*q+t=q there.
    active=(t>=.435)&(t<=.675)
    l=(np.eye(3)-rot(orbit[active]))[:,:,1:].reshape(-1,2)
    pin_r3=np.r_[0.,np.linalg.lstsq(l,pos(orbit[active]).ravel(),rcond=None)[0]]
    pin=pos(held[I('index_03_'+side)]).copy();pin[0]=0.
    def ease(x):
        x=x.clip(0,1)
        return x**3*(10+x*(-15+6*x))
    gain=ease((t-.32)/.105)*ease((.8-t)/.094)
    # At full weight WPN_root is the original R3 motion registered to the
    # G18 guard. There is no additive roll on top of the old action.
    incoming=p[:,h]@inv(held[h])
    carrier=interpolate(incoming,driver@mat(p=pin_r3-pin),gain)
    swing=mat(p=pin)@mat(rot(orbit))@mat(p=-pin)
    w=carrier@swing
    hand=carrier@held[h]
    alt=p.copy()
    for i in arms[side]:
        name=ns[i]
        if name.startswith(digits) or i==h:continue
        alt[:,i]=interpolate(p[:,i],r[:,nn.index(name)],gain)
    pose_arm(alt,side,pos(hand))
    alt[:,h]=hand;alt[:,I('ik_hand_'+side)]=hand
    alt[:,I('ik_hand_gun')]=w
    alt[:,gun]=w[:,None]@held[gun]
    for j in arms[side]:
        name=ns[j]
        if not name.startswith(digits):continue
        parent=J[j];di=nn.index(name)
        if name.startswith('index'):
            # Pivot stays in the original trigger guard through release and catch.
            alt[:,j]=carrier@held[j]
            continue
        donor_local=inv(r[:,par[di]])@r[:,di]
        base=inv(held[parent])@held[j]
        target=rot(base)@rot(donor_local[0]).T@rot(donor_local)
        q=turn(rot(inv(p[:,parent])@p[:,j]),target,gain)
        alt[:,j]=alt[:,parent]@mat(q,pos(bind[j]))
    alt[gain==0.]=p[gain==0.]
    save(side,key,alt,src)
    return dict(side=side,key=key,source=str(source),r3=str(donor/side/(key+'.npz')),
        sha256=sha(source),donor_sha256=sha(donor/side/(key+'.npz')),target_contact_cm=pin.tolist(),
        source_contact_cm=pin_r3.tolist(),frames=len(p),fps=int(src['fps']))
if __name__=='__main__':
    rows=[]
    for side in 'rl':
        for suffix in ('','_fitted','_long'):
            for e in ('','_empty'):
                rows.append(run(side,'quickcombat'+('_left' if side=='l' else '')+suffix+e))
    (output/'motion.json').write_text(json.dumps(rows,indent=2))
    print('G18 dual R3 finish',len(rows))
