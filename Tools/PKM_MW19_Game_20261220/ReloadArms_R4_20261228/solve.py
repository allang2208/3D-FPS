"""PKM R4. Rebuild only the loaded elbow and shoulder clearance tracks from R3."""
from pathlib import Path
import json, os
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np
from scipy.spatial.transform import Rotation as Rot
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter1d

base=Path(__file__).resolve().parents[3]
work=base/'Work/PKM_ReloadArms_R4_20261228'
work.mkdir(exist_ok=True,parents=True)
source=Path(os.environ.get('FPS_ART_WEAPONS','F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons'))/'PKM_MW19_GMod_20261220'
raw=source/'ReloadStudy_R1_20261228/Inputs'
r3=source/'ReloadGame_R3_20261228'
rig=json.loads((raw/'rig.json').read_text())
names=rig['names']; parents=rig['parents']; idx=names.index
roles=('reload','reload_empty')
def read(role):
    v=np.fromfile(raw/(role+'.bin'),'<f4').reshape(-1,len(names),10).astype(float)
    v[:,idx('VM_Root')]=json.loads((r3/(role+'.json')).read_text())
    return v

def fk(v):
    g=np.tile(np.eye(4),(*v.shape[:2],1,1))
    g[...,:3,3]=v[...,:3]
    g[...,:3,:3]=Rot.from_quat(v[...,3:7].reshape(-1,4)).as_matrix().reshape(*v.shape[:2],3,3)*v[...,None,7:10]
    for i,p in enumerate(parents):
        if p>=0:g[:,i]=g[:,p]@g[:,i]
    return g
bind=fk(np.load(raw/'rest_live.npy')[None])[0]
def unit(d):return d/np.maximum(1e-10,np.linalg.norm(d,axis=-1,keepdims=True))
def ease(a,b,t):
    w=np.clip((t-a)/(b-a),0.,1.)
    return w*w*w*(10.+w*(-15.+6.*w))
def rot(x):return Rot.from_rotvec(x).as_matrix()
def transpose(a):return a.swapaxes(-1,-2)
def carry(r,v):return (r@v[...,None])[...,0]
def between(a,b):
    a,b=unit(a),unit(b)
    return Rot.from_quat(np.concatenate([np.cross(a,b),1.+(a*b).sum(-1,keepdims=True)],axis=-1)).as_matrix()
def axis(f,n):
    x=unit(f);z=unit(n)
    return np.stack([x,np.cross(z,x),z],axis=-1)
def mix(old,new,w):
    return rot(Rot.from_matrix(new@transpose(old)).as_rotvec()*w[:,None])@old
def arm(side):
    return [idx(b+'_'+side) for b in ('clavicle','upperarm','lowerarm','hand','upperarm_twist_01',
        'upperarm_twist_02','lowerarm_twist_02','lowerarm_twist_01')]

def support(g,t):
    # The hybrid pins the palm against the receiver. Bring the elbow below it
    # with two constant-length segments, then reconstruct a shared hinge frame.
    c,u,e,h,a,b,d,k=arm('l')
    key=(t>=196)&(t<=426)
    w=ease(196,226,t)*ease(426,406,t)
    pose=g[key].copy()
    amount=w[key]
    pos=pose[:,:,:3,3]
    S,E,H=pos[:,u].copy(),pos[:,e].copy(),pos[:,h].copy()
    U=E-S; F=H-E
    U0=bind[e,:3,3]-bind[u,:3,3];F0=bind[h,:3,3]-bind[e,:3,3]
    # Match the elbow approach to the weight transfer. Fade the positional
    # change ahead of the native return, which already drops the elbow.
    drive=ease(196,226,t)*ease(417,394,t)
    a0=drive[key,None]
    E1=H+unit(E-H+a0*[6.5,9.5,-13.5])*np.linalg.norm(F,axis=1,keepdims=True)
    S1=E1+unit(S+a0*[-4.,2.,-4.]-E1)*np.linalg.norm(U,axis=1,keepdims=True)
    U1=E1-S1; F1=H-E1
    du=between(U,U1);df=between(F,F1)
    def skin(bone):
        return (pose[:,bone]@np.linalg.inv(bind[bone]))[:,:3,:3]
    # Resolve signed roll in the flexion plane. A continuous branch across
    # the old splice prevents the auxiliary bones from flipping by 180 degrees.
    elbow=axis(F1,np.cross(U1,F1))@axis(F0,np.cross(U0,F0)).T
    upper=between(carry(elbow,U0),U1)@elbow
    q=Rot.from_matrix(skin(h)@transpose(elbow)).as_quat()
    twist=np.unwrap(2*np.arctan2((q[:,:3]*unit(F1)).sum(1),q[:,3]))
    twist-=2*np.pi*np.rint((np.median(twist)-np.pi*.6)/(2*np.pi))
    twist=gaussian_filter1d(twist,2.,mode='nearest')
    # Keep the helper nearest the elbow close to the hinge on both sides.
    # Put the remainder in the shoulder and across the distal forearm.
    def roll(v,frac,m):return rot(unit(v)*(twist*frac)[:,None])@m
    def write(bone,origin,delta,dest):
        g[key,bone,:3,3]=origin+carry(dest,bind[bone,:3,3]-bind[delta,:3,3])
        g[key,bone,:3,:3]=dest@bind[bone,:3,:3]
    for bone,share in ((u,.43),(a,.43),(b,.43)):
        write(bone,S1,u,mix(du@skin(bone),roll(U1,share,upper),amount))
    for bone,share in ((e,.48),(d,.51),(k,.70)):
        write(bone,E1,e,mix(df@skin(bone),roll(F1,share,elbow),amount))
    # Translate the collar with the solved shoulder. Preserve its orientation.
    g[key,c,:3,3]+=S1-S
    return key

def loading(g,t):
    # One continuous rotation about the palm gives the upper sleeve clearance
    # without moving the box, palm, finger curl or belt contact. Fit the two
    # variants in the shared post-ejection time domain.
    c,u,e,h,a,b,d,k=arm('r')
    key=(t>331)&(t<416)
    curve=PchipInterpolator([331,344,355,364,375,382,391,400,409,416],
                            [0.,.08,.31,.64,1.,.96,.64,.36,.08,0.])
    weight=gaussian_filter1d(np.nan_to_num(curve(t,extrapolate=False)),1.65)[key]
    turn=Rot.from_euler('xzy',[20.,-34.,2.],degrees=True).as_rotvec()
    rotm=rot(weight[:,None]*turn)
    pivot=g[key,h,:3,3]
    for j in (c,u,e,a,b,d,k):
        g[key,j,:3,3]=pivot+carry(rotm,g[key,j,:3,3]-pivot)
        g[key,j,:3,:3]=rotm@g[key,j,:3,:3]
    # Smooth the original belt-to-lid flip in component space. Reconstruct
    # from the stationary wrist backwards so both bone lengths stay exact.
    t1=t[key]
    blend=ease(351,367,t1)*ease(414,400,t1)
    before=g[key].copy()
    for anchor,tip,members in ((h,e,(e,d,k)),(e,u,(u,a,b,c))):
        q=Rot.from_matrix(g[key,tip,:3,:3]/100.).as_quat()
        q[1:]*=np.cumprod(np.where((q[1:]*q[:-1]).sum(1)<0.,-1.,1.))[:,None]
        smoothed=Rot.from_quat(gaussian_filter1d(q,1.5,axis=0,mode='nearest'))
        turn=rot((smoothed*Rot.from_quat(q).inv()).as_rotvec()*blend[:,None])
        pivot=g[key,anchor,:3,3]
        for j in members:
            g[key,j,:3,3]=pivot+carry(turn,g[key,j,:3,3]-before[:,anchor,:3,3])
            g[key,j,:3,:3]=turn@g[key,j,:3,:3]
    return key

def build(role):
    v=read(role); g=fk(v); t=np.arange(len(g))+(54 if role=='reload_empty' else 0)
    out=v.copy()
    for side,solve in [('l',support),('r',loading)]:
        take=solve(g,t)
        for j in arm(side):
            local=np.linalg.inv(g[take,parents[j]])@g[take,j]
            out[take,j,:3]=local[:,:3,3]
            out[take,j,3:7]=Rot.from_matrix(local[:,:3,:3]/v[take,j,None,7:10]).as_quat()
    # Blend the independent right sleeve roll helpers across the second splice.
    for j in arm('r')[4:]:
        q=out[:,j,3:7].copy()
        q[1:]*=np.cumprod(np.where((q[1:]*q[:-1]).sum(1)<0.,-1.,1.))[:,None]
        fade=ease(355,369,t)*ease(415,406,t)
        out[:,j,3:7]=unit(q+fade[:,None]*(gaussian_filter1d(q,2.,axis=0)-q))
    return v,out
if __name__=='__main__':
    for role in roles:
        v,out=build(role)
        tracks={}
        for j in arm('l')+arm('r'):
            q=out[:,j,3:7]
            q[1:]*=np.cumprod(np.where((q[1:]*q[:-1]).sum(1)<0,-1.,1.))[:,None]
            if (np.max(np.abs(out[:,j,:3]-v[:,j,:3]))>1.e-7 or
                np.max((Rot.from_quat(q)*Rot.from_quat(v[:,j,3:7]).inv()).magnitude())>1.e-6):
                tracks[names[j]]=out[:,j].round(10).tolist()
        (work/(role+'.json')).write_text(json.dumps(tracks,separators=(',',':')))
        print(role,len(v),list(tracks))
