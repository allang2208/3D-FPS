"""Direct per-sample transfer of the attached standard P0 take. No authored motion keys."""
from pathlib import Path
import os,sys,json,hashlib
os.environ['OPENBLAS_NUM_THREADS']='2'
os.environ['OMP_NUM_THREADS']='4'
import numpy as np
from scipy.spatial.transform import Rotation
here=Path(__file__).resolve().parent
base=here.parents[1];work=base/'Work'/here.name
old=work.parent/'DE50XHero_R52_20261217'
prior=work.parent/'DE50XReview_R51_20261217'
assets=Path(os.environ.get('FPS_DE50X_ART_ROOT','F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216'))
target=assets/'V9_Retarget_Base_A'
sys.path.insert(0,str(here.parent/'DE50XCompare_R52_20261217'))
import reference
reference.work=work
from extract_member import read
meta=json.loads((target/'Target.json').read_text(encoding='utf8'))
V=np.load(target/'Recipe'/'surface.npz')
ref=V['P'].astype('d');wts=V['weights'].astype('d')
bones=meta['bones'];index={n:i for i,n in enumerate(bones)}
bind=np.array([meta['controls'][n]['rest'] for n in bones])
right=wts[:,[i for i,n in enumerate(bones) if n.endswith('_r')]].sum(1)>.5
F=np.load(prior/'V9.npz')
faces=F['vi'][F['tri']]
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
# One uniform scene-space similarity for the attached clip, not a scale curve.
C=np.array([[0.,-1.,0.],[1.,0.,0.],[0.,0.,1.]])
CAM=np.array([[1.,0.,0.],[0.,0.,-1.],[0.,1.,0.]])
S=2.685
FREQ=180
TIME=np.arange(391)/FREQ
def basis(x):
    y=x.copy()
    y[...,:3,:3]=C@x[...,:3,:3]
    y[...,:3,3]=mv(C,x[...,:3,3])*S
    return y
def camframe(src):
    m=inv(src)
    angles=Rotation.from_matrix(m[:,:3,:3]).as_euler('xyz')
    r=Rotation.from_euler('XZY',angles[:,[0,2,1]]*[1,-1,-1]).as_matrix()
    return mat(C@r@C.T@CAM,mv(C,-mv(r,m[:,:3,3]))*S)
def lookup(n):
    side='le' if n.endswith('_l') else 'ri'
    n=n[:-2]
    basic={'clavicle':'clavicle','upperarm':'shoulder','lowerarm':'elbow','hand':'wrist'}
    if n in basic:return 'j_'+basic[n]+'_'+side
    if 'twist' in n:return 'j_'+('shouldertwist' if n.startswith('upper') else 'wristfronttwist1')+'_'+side
    key,j=n.split('_')
    if key=='middle':key='mid'
    if j=='metacarpal':return 'j_meta'+key+'_'+side+'_1'
    return 'j_'+key+'_'+side+'_'+str(int(j))
def get_clip():
    provided=read()
    digest=hashlib.sha256(provided).hexdigest()
    if digest!='f07ef3c935fe5bcba6f8108e391812e821b78adba6d33844c091570ba4236be7':raise ValueError('The selected archive has changed')
    at,names,_=reference.source()
    p=np.array([at(t) for t in TIME])
    names=list(names)
    cam=camframe(p[:,names.index('tag_camera')])
    b=basis(p)
    jid={n:j for j,n in enumerate(names)}
    desc={n:lookup(n) for n in bones}
    desc.update(Display='tag_pistol_offset',Crown='j_slide',Accent='j_hammer',Magazine_A='j_mag1',Magazine_B='j_mag2',Camera_Delta='tag_camera')
    # A fixed registration places each target mesh around the source pivot.
    # Preserve independent translation AND rotation for the two simultaneously visible objects.
    bodybind=mat(p=[5.47,-.095,-.42])
    root=b[:,jid['tag_pistol_offset']]
    body=root@inv(root[0])@bodybind
    def offset(n,anchor=bodybind):
        a=b[:,jid[n]]
        return a@inv(a[0])@anchor
    A=b[:,jid['j_mag1']];B=b[:,jid['j_mag2']]
    shell=mat(Rotation.from_euler('x',-13.7,degrees=True).as_matrix(),[-.11,34.425,-20.5])
    magA=A@inv(A[0])@bodybind@shell
    magB=B@inv(B[-1])@body[-1]@shell
    props=np.stack([body,offset('j_slide'),offset('j_hammer'),magA,magB,cam],axis=1)
    # The source parks inactive actors far below the camera. Keep the transforms.
    coord=np.array(meta['body_actor_local']['Display'])
    root0=bodybind@inv(coord)
    neutral=root0@bind
    dst=mat(np.broadcast_to(np.eye(3),(len(TIME),len(bones),3,3)))
    for side in ('l','r'):
        names_side=[k for k in bones if k[-1]==side]
        def src(k):return b[:,jid[desc[k+'_'+side]]]
        def idx(k):return index[k+'_'+side]
        wrist=src('hand')
        local=inv(body)@wrist
        error=norm(local[:,:3,3]-local[0,:3,3])
        diff=Rotation.from_matrix(local[:,:3,:3]@local[0,:3,:3].T).magnitude()
        # Reference-surface correction is a function of distance to the contact, not an authored clock.
        support=1.-smooth(.16,4.9,error+3.6*diff)
        if side=='r':support=np.ones_like(error)
        def rotation(k):
            j=index[k];s=b[:,jid[desc[k]]]
            return s[:,:3,:3]@s[0,:3,:3].T@neutral[j,:3,:3]
        for k in names_side:
            j=index[k];s=b[:,jid[desc[k]]]
            dst[:,j,:3,:3]=rotation(k)
            dst[:,j,:3,3]=s[:,:3,3]
        # Transfer the arm chain and roll about the actual upper/forearm axes.
        for k,child in [('clavicle','upperarm'),('upperarm','lowerarm'),('lowerarm','hand')]:
            j=idx(k)
            direct=src(child)[:,:3,3]-src(k)[:,:3,3]
            oldq=dst[:,j,:3,:3]
            dst[:,j,:3,:3]=between(oldq[:,:,1],direct)@oldq
        for k,child in [('upperarm','lowerarm'),('lowerarm','hand')]:
            parent=idx(k)
            for t in ['01','02']:
                j=idx(k+'_twist_'+t)
                ratio=norm(bind[j,:3,3]-bind[parent,:3,3])/norm(bind[idx(child),:3,3]-bind[parent,:3,3])
                dst[:,j,:3,3]=src(k)[:,:3,3]+ratio*(src(child)[:,:3,3]-src(k)[:,:3,3])
                delta=dst[:,parent,:3,:3]@bind[parent,:3,:3].T@bind[j,:3,:3]
                raw=dst[:,j,:3,:3]
                aligned=between(raw[:,:,1],delta[:,:,1])@raw
                dst[:,j,:3,:3]=turn(delta,aligned,ratio if k=='lowerarm' else 1-ratio)
        j=idx('hand')
        delta=wrist[:,:3,:3]@wrist[0,:3,:3].T
        cal=mv(delta,neutral[j,:3,3]-wrist[0,:3,3])
        wristpos=wrist[:,:3,3]+cal*support[:,None]
        dst[:,j,:3,3]=wristpos
        if side=='r':
            # Retain measured wrist roll and translation relative to the body.
            dst[:,j,:3,3]=wristpos
        if side=='r':
            support=1.-.66*smooth(.14,1.8,error+3.5*diff)
        # Use the actual metacarpal, phalanx and fingertip tracks, with rest-axis compensation.
        for k in names_side:
            if not k.startswith(('thumb','index','middle','ring','pinky')):continue
            j=index[k];s=b[:,jid[desc[k]]];pr=index[meta['parents'][j]]
            q=dst[:,j,:3,:3].copy()
            anatomical=between(q[:,:,1],s[:,:3,0])@q
            dst[:,j,:3,:3]=turn(anatomical,q,support)
            # FK in the bind length near a planted pose; follow original joint centers in free space.
            pos=dst[:,pr,:3,3]+mv(dst[:,pr,:3,:3]@bind[pr,:3,:3].T,bind[j,:3,3]-bind[pr,:3,3])
            free=s[:,:3,3].copy()
            if 'metacarpal' not in k:
                typeid,num,_=k.split('_')
                digit=['thumb','index','middle','ring','pinky'].index(typeid)
                valve='valvebiped.bip01_'+side+'_finger'+str(digit)+('' if num=='01' else str(int(num)-1))
                u=b[:,jid[valve]]
                t=.32 if side=='l' else (.55 if digit==4 else .68 if digit==0 else .46)
                free=free*(1-t)+u[:,:3,3]*t
                # The authored ValveBiped helpers actually drive the original rendered glove.
                direct=unit((1-t)*s[:,:3,0]+t*u[:,:3,0])
                dst[:,j,:3,:3]=turn(between(anatomical[:,:,1],direct)@anatomical,q,support)
                desc[k+'__CHands']=valve
            dst[:,j,:3,3]=free*(1-support[:,None])+pos*support[:,None]
            if side=='r' and k.startswith(('ring','middle','pinky')):
                # Match the receiver-side contact arc of the target instead of the glove's thickness.
                correction=inv(body)@dst[:,j]
                gap=norm((inv(body)@wrist)[:,:3,3]-local[0,:3,3])
                amount=smooth(.04,.79,gap)
                d=(1 if k.startswith('middle') else .5 if k.startswith('ring') else -.17)
                correction[:,2,3]+=amount*d*.32
                dst[:,j]=body@correction
    return dst,props,desc,digest
def deform(dst):
    y=np.empty((len(dst),len(ref),3),'f')
    skin=dst@inv(bind)
    for f,a in enumerate(skin):
        mix=(wts@a[:,:3].reshape(-1,12)).reshape(-1,3,4)
        y[f]=mv(mix[:,:,:3],ref)+mix[:,:,3]
    return y
if __name__=='__main__':
    dst,props,desc,h=get_clip()
    x=deform(dst)
    np.savez(work/'FK.npz',p=x,m=props,bones=dst)
    data={'asset':'mg_iw9_decho','sequence':'reload','variant':'P0','record':79,'source_sha256':h,
          'native_samples':66,'sample_rate':30,'playback_fps':FREQ,'playback_samples':len(TIME),'scale':S,
          'time_warp':False,'channels':desc,'source_coordinates_to_project':C.tolist(),
          'target':'V9_DE50X_Target_A','camera':'tag_camera in base attachment coordinates, no additive shake'}
    (work/'Project'/'Take.json').write_text(json.dumps(data,indent=2))
    print('sampled',len(TIME),'source-driven transforms',len(desc),'surface',x.shape)
