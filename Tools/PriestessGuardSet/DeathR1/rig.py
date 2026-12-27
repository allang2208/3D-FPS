"""Jason component-space kinematics in centimetres. Input/output are Stage4 Anim60 local transforms."""
import gzip, json, os
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation

project=Path(__file__).resolve().parents[3]
production=Path(os.getenv('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'))
source=production/'SourceAssets/Characters/PriestessGuardSet20261222/Stage4AttacksR9'
batch=production/'PriestessGuardSet20261222/Stage5Lord/DeathR1_20261227'
work=project/'Work/PriestessGuardDeathR1'
review=production.parent/'ArtReviews/Monsters/PriestessGuard_DeathR1_20261227'
def read(p):
    with gzip.open(p,'rt',encoding='utf8') as fh:return json.load(fh)
def loadmesh(level=2):
    return read(source/('Authored/Guard'+('_LOD'+str(level) if level else '')+'.json.gz'))
def loadanim(key):
    return read(source/('Anim60/'+key+'.json.gz'))
def Q(a):return Rotation.from_quat(a).as_matrix()
def euler(x=0,y=0,z=0):return Rotation.from_euler('xyz',[x,y,z],degrees=True).as_matrix()
def ident():return np.eye(4)
def m4(r=None,t=None):
    a=ident()
    if r is not None:a[:3,:3]=r
    if t is not None:a[:3,3]=t
    return a
def unit(a):return np.asarray(a)/max(1e-9,np.linalg.norm(a))
def orient(a,b):
    a,b=unit(a),unit(b)
    axis=np.cross(a,b)
    if np.linalg.norm(axis)<1.e-8:return np.eye(3)
    return Rotation.from_rotvec(unit(axis)*np.arctan2(np.linalg.norm(axis),np.dot(a,b))).as_matrix()
shape=loadmesh()
skeleton=shape['bones']
names=[b['name'] for b in skeleton]
idb={b:i for i,b in enumerate(names)}
parents=[b['parent'] for b in skeleton]
bind=np.array([m4(np.transpose(b['axes']),b['position']) for b in skeleton])
ibind=np.linalg.inv(bind)
rest=ibind[parents]@bind
rest[0]=bind[0]
def tracks(anim):
    n=anim['frames']+1
    L=np.tile(rest,(n,1,1,1))
    for name,rows in anim['tracks'].items():
        i=idb[name];d=np.array(rows);L[:,i,:3,:3]=Q(d[:,3:7]);L[:,i,:3,3]=d[:,:3]
    return L
def fk(L):
    W=L.copy()
    for i,p in enumerate(parents):
        if p>=0:W[...,i,:,:]=W[...,p,:,:]@L[...,i,:,:]
    return W
def loc(W,n):return W[...,idb[n],:3,3]
def meshdata(shape):
    v=np.array(shape['positions'],np.float32)
    j=np.zeros((len(v),max(map(len,shape['weights']))),np.int32)
    wt=np.zeros_like(j,dtype=np.float32)
    for i,rows in enumerate(shape['weights']):
        for k,(joint,w) in enumerate(rows):j[i,k]=joint;wt[i,k]=w
    wt/=np.maximum(1e-7,wt.sum(axis=1,keepdims=True))
    return v,j,wt
v,joints,weights=meshdata(shape)
def skin(W,pts=v,js=joints,ws=weights):
    M=W@ibind
    out=np.zeros_like(pts)
    for k in range(js.shape[1]):
        mask=ws[:,k]>0.
        a=M[js[mask,k],:3,:]
        out[mask]+=(np.einsum('nij,nj->ni',a[:,:,:3],pts[mask])+a[:,:,3])*ws[mask,k,None]
    return out
pg=json.loads((source/'Halberd/hand_r.json').read_bytes())
weaponRest=m4(np.transpose(pg['world_rest_axes']),pg['world_rest_grip'])@m4(t=[0,0,-pg['grip_cm']])
inHand=ibind[idb['hand_r']]@weaponRest
def halberd(W):return W[...,idb['hand_r'],:,:]@inHand
def transform(T,P):return np.asarray(P)@T[:3,:3].T+T[:3,3]
def base(x):return round(float(x),2)
