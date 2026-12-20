from paths715 import *
import numpy as np
from scipy.spatial.transform import Rotation
def unit(x):return x/np.maximum(np.linalg.norm(x,axis=-1,keepdims=True),1e-10)
def mv(r,x):return np.einsum('...ij,...j->...i',r,x)
def norm(x):return np.linalg.norm(x,axis=-1)
def inv(x):return np.linalg.inv(x)
def xform(v,m):return v@m[...,:3,:3].swapaxes(-1,-2)+m[...,None,:3,3]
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
rig=np.load(previous/'Calibration'/'target.npz')
ns=rig['names'].tolist();I=ns.index
J=np.array([I(n) if n else -1 for n in rig['parents']])
rest=rig['rest'].astype('d')
wp=I('WPN_root');digits=('thumb','index','middle','ring','pinky')
arms={s:[j for j,n in enumerate(ns) if n.endswith('_'+s) and n.startswith(digits+('hand','lowerarm','upperarm','clavicle'))] for s in 'lr'}
def rel(x):
    local=inv(x[...,J,:,:])@x;local[...,0,:,:]=x[...,0,:,:];return local
def pos(x):return x[...,:3,3]
def rot(x):return x[...,:3,:3]
bind=rel(rest)
def seated(key):
    v=rig[key][0].astype(float)
    # Scale of the parked loader is restored in the local export channel.
    v[:,:3,:3]=Rotation.from_matrix(v[:,:3,:3]/np.linalg.norm(v[:,:3,:3],axis=1,keepdims=True)).as_matrix()
    return v
orig=seated('idle');old=rel(orig)
