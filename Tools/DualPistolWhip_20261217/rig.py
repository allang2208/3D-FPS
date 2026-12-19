"""Dual pistol R3. cm, +Y forward, X screen-right. Shared Manny source and V9 contact binds."""
from pathlib import Path
import sys,os,json
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
import numpy as np
from scipy.spatial.transform import Rotation as Rot
from scipy.spatial import cKDTree
from scipy.interpolate import CubicHermiteSpline,PchipInterpolator
from functools import lru_cache
tool=Path(__file__).resolve().parent
project=tool.parents[1];job=project/'Work'/tool.name
art=Path(os.environ.get('FPS_WEAPON_ART_ROOT','F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons'))
previous=tool.parent/'DualPistolFit_20261217'
sys.path.extend([str(tool.parent/'DualPistolSpin_20261217'),str(previous)])
studio=job/'Master';review=job/'Review'
for d in (studio,review):d.mkdir(exist_ok=True,parents=True)
root={'N':job.parent/'Nightjar_Game_20261217','D':job.parent/'DesertEagle_Game_20261217'}
media={'N':art/'NightjarN9_20261217/Game_R1/Export','D':art/'DesertEagleArt20261216/Game_R1/Export'}
cam0=np.array([[1.,0,0],[0,0,-1],[0,1,0]])
I=np.eye(4);D=np.diag([-1.,-1.,1.,1.]);M=np.diag([-1.,1.,1.,1.])
fps=60
def inv(a):
    r=a[...,:3,:3].swapaxes(-2,-1)
    return mat(r,-mv(r,a[...,:3,3]))
def mv(a,b):return np.einsum('...ij,...j->...i',a,b)
def xform(v,m):return v@m[...,:3,:3].swapaxes(-1,-2)+m[...,None,:3,3]
def norm(x):return np.linalg.norm(x,axis=-1)
def unit(x):return x/np.maximum(norm(x)[...,None],1.e-10)
def mat(r=np.eye(3),p=np.zeros(3)):
    v=np.broadcast_to(I,np.broadcast_shapes(np.shape(r)[:-2],np.shape(p)[:-1])+(4,4)).copy()
    v[...,:3,:3]=r;v[...,:3,3]=p
    return v
def pos(x=0,y=0,z=0):return mat(p=np.stack(np.broadcast_arrays(x,y,z),axis=-1))
def rot(x=0,y=0,z=0):
    v=np.stack(np.broadcast_arrays(x,y,z),axis=-1)
    return mat(Rot.from_euler('xyz',v.reshape(-1,3),degrees=True).as_matrix().reshape(v.shape[:-1]+(3,3)))
def smooth(a,b,t):
    w=np.clip((t-a)/(b-a),0,1);return w*w*(3-2*w)
def window(t,a,b,c,d):return smooth(a,b,t)*(1-smooth(c,d,t))
def ease(t,points):return PchipInterpolator(*np.array(points).T)(np.clip(t,points[0][0],points[-1][0]))
def mix(a,b,w):
    v=b@inv(a);u=np.broadcast_to(w,np.broadcast_shapes(np.shape(w),v.shape[:-2]))[...,None]
    av=Rot.from_matrix(v[...,:3,:3].reshape(-1,3,3)).as_rotvec().reshape(v.shape[:-2]+(3,))
    r=Rot.from_rotvec((av*u).reshape(-1,3)).as_matrix().reshape(u.shape[:-1]+(3,3))
    return mat(r@a[...,:3,:3],a[...,:3,3]+u*(b[...,:3,3]-a[...,:3,3]))
def at(curve,frames):
    t=np.clip(frames,0,len(curve)-1);lo=t.astype(int);hi=np.minimum(lo+1,len(curve)-1)
    return mix(curve[lo],curve[hi],(t-lo).reshape(t.shape+(1,)*(curve.ndim-3)))
def aim(a,b):
    x=unit(a);y=unit(b);v=np.cross(x,y)
    return mat(Rot.from_rotvec((unit(v)*np.arctan2(norm(v),(x*y).sum(-1))[...,None]).reshape(-1,3)).as_matrix().reshape(v.shape[:-1]+(3,3)))
def decode(values,R,parents):
    loc=values[:,:,:3]*100
    q=values[:,:,[4,5,6,3]]
    seq=mat(Rot.from_quat(q.reshape(-1,4)).as_matrix().reshape(q.shape[:2]+(3,3)),loc)
    done=set()
    def visit(j):
        if j in done:return
        par=parents[j]
        if par<0:seq[:,j]=R[j]@seq[:,j]
        else:
            visit(par)
            seq[:,j]=seq[:,par]@inv(R[par])@R[j]@seq[:,j]
        done.add(j)
    for j in range(len(parents)):visit(j)
    return seq
@lru_cache(None)
def donor(side,k):
    data=np.load(root['D']/(side+'.npz'));a=data[k].copy();a[:,:,:3,3]*=100
    return a
class Weapon:
    def __init__(self,key):
        self.key=key;src=root[key];self.folder=src
        rig=np.load(src/'rig.npz');self.names=rig['names'].tolist();self.id=self.names.index
        self.parents=np.array([self.id(k) if k else -1 for k in rig['parents']])
        self.rest=rig['rest'];self.wp=self.id('WPN_root')
        m=np.load(src/'Mesh.npz')
        self.v=m['co'];self.n=int(m['arm_count']);self.t=m['faces'];self.uv=m['uv'].reshape(-1,3,2)
        self.slot=m['material'];self.w=m['weight'][:self.n].astype('d')
        self.raw=m['raw'];self.right=m['right'];self.owner=m['weight'].argmax(1)
        self.rigid_patch={}
        if key=='N':
            # Bind the original axis insert at the cocking pivot. R1 put the insert on the moving slide.
            parts=job.parent/'NightjarN9_20261217'
            table=json.loads((parts/'mesh.json').read_text())
            block=next(i for i,(name,_,_) in enumerate(table) if name=='N9 / Backplate')
            vertices=np.load(parts/'body.npz')[str(block)][:,:3]*[-1.,-1.,1.]
            idx=np.flatnonzero(self.owner==self.id('WPN_Slide'))
            axis=idx[cKDTree(vertices).query(self.v[idx])[0]<1e-4]
            self.rigid_patch['WPN_Hammer']=axis
            self.owner[axis]=self.id('WPN_Hammer')
        self.shapes=np.load(src/'Basis.npz')['shapes'];idle=self.clip('idle')[0]
        self.idle=idle;self.grip=inv(idle[self.wp])@idle
        rv=np.where(self.right)[0];lv=np.where(~self.right)[0]
        hr=self.v[:self.n].copy()
        idlew=np.load(src/'Single/idle.npz')['weights'][0]
        hr+=np.einsum('i,ijk->jk',idlew,self.shapes)
        _,match=cKDTree(self.raw[rv]).query(self.raw[lv]*[-1,1,1])
        hr[lv]=self.raw[lv]+(hr[rv[match]]-self.raw[rv[match]])*[-1,1,1]
        self.bind=hr
        self.fingers={};self.sides={}
        for side in 'rl':
            self.sides[side]=[i for i,n in enumerate(self.names) if i<self.wp and n.endswith('_'+side) and not n.startswith(('thigh','foot','calf','ball','ik_'))]
            self.fingers[side]=[i for i in self.sides[side] if self.names[i].split('_')[0] in ['pinky','middle','ring','thumb','index','hand']]
        self.gun=np.array([i for i,n in enumerate(self.names) if n.startswith(('WPN_','N9_','DE_'))])
        self.gunfaces=(self.slot>=3)&(self.slot<(7 if key=='N' else 6))
    @lru_cache(None)
    def clip(self,k):
        data=np.load(self.folder/'Single'/(k+'.npz'))
        return decode(data['channels'],self.rest,self.parents)
    def contact(self,side,idx,source):
        if side=='r':return source[...,idx,:,:]
        ri=np.array([self.id(self.names[k][:-1]+'r') for k in idx])
        return M@source[...,ri,:,:]@inv(self.rest[ri])@M@self.rest[idx]
    def local(self,clip):
        b=self.clip(clip)
        return inv(b[:,self.wp,None])@b
    def skeleton(self,side):
        return self.contact(side,self.sides[side],self.grip)
@lru_cache(None)
def weapon(key):
    if key not in 'RL':return Weapon(key)
    # The left image uses the original M1911 meshes and keyed V5 arm tracks.
    # Replace the legacy glove shell with the project V9 bind in the same Manny rest space.
    side=key.lower()
    src=np.load(job/(side+'_v5.npz'));gun=np.load(job/(side+'_gun.npz'))
    w=Weapon('N')
    w.key=key;w.names=src['names'].tolist();w.id=w.names.index;w.wp=w.id('WPN_root')
    mapping=np.array([w.id(nm) if nm in w.names else 0 for nm in np.load(w.folder/'rig.npz')['names']])
    w.w=w.w[:,np.argsort(mapping[:108])]
    mask=w.slot<3
    w.t=np.concatenate([w.t[mask],gun['t']+w.n])
    w.uv=np.concatenate([w.uv[mask],gun['uv']])
    w.slot=np.r_[w.slot[mask],gun['slot']]
    w.mats=list(gun['mats']);w.v=np.vstack([w.raw,gun['v']])
    w.gunfaces=w.slot>=3;w.owner=np.r_[w.w.argmax(1),gun['owner']]
    w.rest=src['rest'];w.bind=w.raw.copy()
    return w
