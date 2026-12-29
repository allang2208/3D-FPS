"""Clean target rest and native MW19 FK only. No previously authored pose clips."""
import os,sys,json,gzip
os.environ['OPENBLAS_NUM_THREADS']='1'
from pathlib import Path
from functools import lru_cache
import numpy as np
from scipy.spatial.transform import Rotation as R
from scipy.ndimage import gaussian_filter1d as smooth
from scipy.interpolate import PchipInterpolator
here=Path(__file__).resolve().parent
base=here.parents[2]
job=base/'Work/PKM_ReloadClean_R9_20261229'
weaponroot=Path(os.environ.get('FPS_ART_WEAPONS','F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons'))
art=weaponroot/'PKM_MW19_GMod_20261220'
raw=art/'ReloadStudy_R1_20261228/Inputs'
study=raw/'ref'
rig=json.loads((raw/'rig.json').read_text(encoding='utf-8'))
names=rig['names']; idx=names.index; parents=rig['parents']
info=json.loads((study/'source.json').read_text(encoding='utf-8'))
joint=info['names'].index
root=idx('WPN_root')
keys=['reload','reload_empty']
times=np.arange(583)/60.
def magnitude(a):return np.linalg.norm(a,axis=-1)
def unit(a):return a/magnitude(a).clip(1.e-10)[...,None]
def carry(r,v):return (r@v[...,None])[...,0]
def T(x):return x.swapaxes(-1,-2)
def between(a,b):
 a,b=unit(a),unit(b)
 return R.from_quat(np.concatenate([np.cross(a,b),1+(a*b).sum(-1,keepdims=True)],axis=-1)).as_matrix()
def basis(x,y):
 X=unit(x);Z=unit(np.cross(X,y));return np.stack((X,np.cross(Z,X),Z),axis=-1)
def angle(a,b):return np.rad2deg(np.arccos(np.clip((unit(a)*unit(b)).sum(-1),-1.,1.)))
def ease(a,b,t=times):
 s=np.clip((t-a)/(b-a),0.,1.)
 return s*s*s*(10.-15.*s+6.*s*s)
def ramp(a,b,c,d,t=times):return ease(a,b,t)*ease(d,c,t)
def mix(x,y,k):return x+(y-x)*k[:,None]
def Q(axis,deg):return R.from_rotvec(axis*np.deg2rad(np.asarray(deg))[...,None]).as_matrix()
def trs(p,q):
 a=np.tile(np.eye(4),(*p.shape[:2],1,1))
 a[:,:,:3,3]=p
 a[:,:,:3,:3]=R.from_quat(q.reshape(-1,4)).as_matrix().reshape((*p.shape[:2],3,3))
 return a
def forward(a,hierarchy):
 for i,par in enumerate(hierarchy):
  if par>=0:a[:,i]=a[:,par]@a[:,i]
 return a
def rest():
 v=np.load(raw/'rest_live.npy')[None]
 a=trs(v[...,:3],v[...,3:7]);a[...,:3,:3]*=v[...,None,7:]
 return forward(a,parents)[0]
bind=rest()
def chain(side):return [idx(n+'_'+side) for n in ('clavicle','upperarm','upperarm_twist_01','upperarm_twist_02','lowerarm','lowerarm_twist_02','lowerarm_twist_01','hand')]
c,u,a,b,e,d,k,h=chain('l')
C=np.array([[0.,-1.,0.],[1.,0.,0.],[0.,0.,1.]])
S=np.diag([-1.,1.,1.]);P=np.diag([1.,-1.,1.])@C
@lru_cache(None)
def source(role):
 num=49 if role=='reload' else 48
 seq='reload_short' if num==49 else 'reload'
 assert info['sequences'][seq]['anim_indices']==[num] and info['anims'][num]['fps']==30
 f=np.load(study/'native'/f'anim_{num}.npz')
 p,q=f['p'].astype(float),f['q'].astype(float)
 assert len(p)==292
 # Exact half-sample on the short arc in parent space. Preserve all original keys.
 pp=np.empty((583,*p.shape[1:]));qq=np.empty((583,*q.shape[1:]))
 pp[::2]=p;qq[::2]=q
 pp[1::2]=(p[1:]+p[:-1])*.5
 qq[1::2]=unit(q[:-1]+q[1:]*np.where((q[:-1]*q[1:]).sum(2,keepdims=True)<0,-1,1))
 return forward(trs(pp,qq),info['parents'])
def native(role):
 src=source(role)
 j=joint('tag_sling')
 gun=P@src[:,j,:3,:3]@C.T@S
 points=src[:,:,:3,3]@P.T*2.54
 mid=points[:,j]+carry(gun,np.array([0.,7.6,-6.25]))
 rel=(points-mid[:,None])@gun
 return src,points,rel,gun,mid
def camera(src):
 pose=np.linalg.inv(src[:,joint('tag_camera')])
 xyz=R.from_matrix(pose[:,:3,:3]).as_euler('xyz')
 q=R.from_euler('XZY',xyz[:,[0,2,1]]*[1.,-1.,-1.]).as_matrix()
 return R.from_matrix(C@q@C.T).as_quat()
