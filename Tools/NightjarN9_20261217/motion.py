"""R6 pose solver for the selected GMA takes, with a common registration pose."""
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

sdata=json.load(open(work/'source.json'));seqs=sdata['sequences']
names=sdata['names'];idsrc={n:i for i,n in enumerate(names)}
from functools import lru_cache
@lru_cache(maxsize=14)
def track(i):
    x=np.load(work/'native'/f'{i}.npz')
    return x['p'].astype('d'),x['q'].astype('d'),x['weight'].astype('d')
def mats(q):return Rotation.from_quat(q.reshape(-1,4)).as_matrix().reshape(q.shape[:-1]+(3,3))
def quat(r):return Rotation.from_matrix(r.reshape(-1,3,3)).as_quat().reshape(r.shape[:-2]+(4,))
class Clip:
    def __init__(self,p,q,fps=30):
        self.names=names;self.par=np.array(sdata['parents']);self.p=p;self.q=q;self.playback=fps
        self.count=len(p);self.duration=(self.count-1)/fps
        depths=np.zeros(len(self.par),int)
        for j,k in enumerate(self.par):
            if k>=0:depths[j]=depths[k]+1
        self.levels=[np.where(depths==i)[0] for i in range(1,depths.max()+1)]
    def world(self,p,q):
        shape=p.shape[:2]
        m=np.zeros((*shape,4,4));m[:,:,:3,3]=p;m[:,:,3,3]=1
        m[:,:,:3,:3]=Rotation.from_quat(q.reshape(-1,4)).as_matrix().reshape((*shape,3,3))
        for k in self.levels:m[:,k]=m[:,self.par[k]]@m[:,k]
        return m
    def sample(self,t):
        f=np.clip(np.atleast_1d(t)*self.playback,0,self.count-1);i=np.floor(f).astype(int);j=np.minimum(i+1,self.count-1)
        v=(f-i)[:,None,None]
        a=self.q[i];b=self.q[j]
        dot=(a*b).sum(2,keepdims=True)
        b=b*np.where(dot<0.,-1.,1.)
        alpha=np.maximum(np.arccos(abs(dot).clip(0,1)),1e-7)
        q=(np.sin((1-v)*alpha)*a+np.sin(v*alpha)*b)/np.sin(alpha)
        return self.world(self.p[i]*(1.-v)+self.p[j]*v,q)

idle=Clip(*track(67)[:2])
basepose=idle.sample([0.])
def native(i):return Clip(*track(i)[:2])
refbody=np.array(meta['body_actor_local']['Display'])
v9bind=inv(refbody)@bind

# Role/record separation. Non-moving records are meaningful offsets, not little idle clips.
def local(i):
    p,q,w=track(i);return p,mats(q),w
def weighted(dr,f):
    rv=Rotation.from_matrix(dr.reshape(-1,3,3)).as_rotvec().reshape(dr.shape[:-1])
    return Rotation.from_rotvec((rv*f[...,None]).reshape(-1,3)).as_matrix().reshape(dr.shape)
def apply(p,r,i,frac=1.,indexer=None):
    dp,dr,weight=local(i)
    if indexer is not None:dp=dp[indexer];dr=dr[indexer]
    count=max(len(p),len(dp));s=np.asarray(frac).reshape(-1,1)*weight[None,:]
    if len(dp)==1 and count!=1:dp=np.repeat(dp,count,0);dr=np.repeat(dr,count,0)
    return p+dp*s[...,None],r@weighted(dr,s)
def principal(name,slot=0):
    return seqs[name]['records'][slot]['record']
def make_clip(key):
    aim=key.endswith('_ads')
    label=key.removesuffix('_ads').removesuffix('_quick')
    dry=label.endswith('_empty') or label.startswith('inspect_') and label.endswith('_empty')
    if label=='idle_empty':label='idle'
    if label=='aim_idle':label='aim_offset'
    row=seqs[label]
    num=principal(label,int(aim))
    speed=row['records'][int(aim)]['fps']
    links=[]
    def overlay(p,r,idx,amt=1.,fixed=False):
        links.append(idx)
        return apply(p,r,idx,amt,[0] if fixed else None)
    neutral=local(67)
    if label=='idle':
        p,r=overlay(neutral[0][:1],neutral[1][:1],49);speed=30;num=67
    elif label=='aim_offset':
        p,r=overlay(neutral[0][:1],neutral[1][:1],25);speed=30
        p=np.repeat(p[:1],46,0);r=np.repeat(r[:1],46,0)
    elif label.endswith('_loop'):
        num=principal(label,1);speed=row['records'][1]['fps']
        p,r=neutral[0][:1],neutral[1][:1]
        off={'jog_loop':55,'sprint_loop':37,'super_sprint_loop':52}.get(label)
        if label=='super_sprint_loop':
            # This weapon uses a partially blended offset. The transition's final local pose is the anchor.
            p,r=overlay(p,r,137,fixed=False);p=p[-1:];r=r[-1:]
        elif off:p,r=overlay(p,r,off,fixed=True)
        p,r=overlay(p,r,num)
    elif label in ['jump','jump_land','sprint_in','sprint_out','super_sprint_in','super_sprint_out','jog_in','jog_out']:
        layer=next(l['sequence'] for l in row['layers'] if l['sequence'].startswith('a_'))
        idx=principal(layer)
        p0,r0,_=local(num)
        p,r=overlay(p0[:1],r0[:1],idx)
        speed=seqs[layer]['records'][0]['fps']
        # Apply the script FPS to the backing delta. Do not squeeze the motion into the two-sample shell.
        rate=next((a['rate']for a in sdata['actions'] if label in a['targets']),None)
        if rate:speed=rate
    else:
        p,r,_=local(num)
        speed=next((a['rate']for a in sdata['actions'] if label in a['targets'] and a['key'].lower().endswith('_quick')==key.endswith('_quick') and a['rate']),speed)
        if aim:p,r=overlay(p,r,25,fixed=True)
    if dry and label in ['draw_empty','holster_empty','idle','inspect_empty','inspect_xmag_empty','inspect_xmaglrg_empty']:
        p,r=overlay(p,r,65,fixed=True)
    if label=='fire_last':
        # Ramp on the source shot's first movement, using the actual locked endpoint.
        p,r=overlay(p,r,65,smooth(0.,2.,np.arange(len(p))),True)
    c=Clip(p,quat(r),speed)
    c.key=key;c.label=label;c.num=num;c.layers=links
    return c
orientation=mat(np.diag([-1.,-1.,1.]))
model_scale=1.075
body_origin=np.array([-.11,38.48,-9.92])
def get_clip(clip,times):
    p=np.concatenate((basepose,clip.sample(times)))
    TIME=np.r_[0.,times]
    cam=camframe(p[:,idsrc['tag_camera']]);b=basis(p)
    jid=idsrc;grip=[];desc={n:lookup(n) for n in bones}
    root=b[:,jid['tag_pistol_offset']]@mat(C.T)
    body=root@mat(p=[0,-3.12,1.88])
    if clip.label in ('sprint_loop','jog_loop','jump','jump_land','freefall_loop'):
        # These additive locomotion layers offset each FK branch independently.
        # Use the shared rigid contact frame for planted fingers, keeping wrist twist.
        for side in ('ri','le'):
            wi=jid['j_wrist_'+side]
            hand=b[:,wi]
            anchor=body@inv(body[0])@hand[0]
            shift=anchor@inv(hand)
            for j,n in enumerate(names):
                if (side in n.split('_') and n.startswith(('j_wrist','j_thumb','j_index','j_mid','j_meta','j_ring','j_pinky'))) or n.startswith('valvebiped.bip01_'+side[0]+'_finger'):
                    b[:,j]=shift@b[:,j]
    neutral=body[0]@mat(p=-body_origin)@v9bind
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
        grip.append(support.copy())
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
        wristpos=wrist[:,:3,3]+cal*support[:,None]*.56
        dst[:,j,:3,3]=wristpos
        if side=='r':
            # Retain measured wrist roll and translation relative to the body.
            dst[:,j,:3,3]=wristpos
        if side=='r':
            support=.34-.26*smooth(.14,1.8,error+3.5*diff)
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
                if side=='r' and typeid in ('index','thumb'):
                    direct=unit(.86*s[:,:3,0]+.14*u[:,:3,0])
                    t=.20;free=s[:,:3,3]*(1-t)+u[:,:3,3]*t
                if int(num)<3:
                    child=jid[desc[typeid+'_0'+str(int(num)+1)+'_'+side]]
                    direct=unit(.22*direct+.78*unit(b[:,child,:3,3]-s[:,:3,3]))
                dst[:,j,:3,:3]=turn(between(q[:,:,1],direct)@q,q,support*(.05 if side=='r' and typeid in ('thumb','index') else .34))
                desc[k+'__CHands']=valve
            weight=support[:,None]*.45
            if 'metacarpal' not in k and num!='01':
                # Preserve a steady segment length and transfer the anatomical bend.
                a=dst[:,pr,:3,3]
                l=norm(bind[j,:3,3]-bind[pr,:3,3])
                direction=unit(free-a)
                dst[:,j,:3,3]=a+direction*l
                dst[:,pr,:3,:3]=between(dst[:,pr,:3,1],direction)@dst[:,pr,:3,:3]
            else:dst[:,j,:3,3]=free*(1-weight)+pos*weight

    for n,k in index.items():
        if n.endswith('_l'):
            strength=1.0 if n.startswith(('lowerarm_twist_01','hand','lowerarm_twist_02')) else .66 if n.startswith('lowerarm') else .22 if n.startswith('upperarm') else .40 if n.startswith('thumb') else .74
            dst[:,k,:3,3]+=mv(body[:,:3,:3],np.array([.48,-.18,.17]))*grip[0][:,None]*strength
    # Seat the pads around the narrower wood stock. Off-hand gestures remain on the native excursion.
    for typ in ['middle','ring','pinky','thumb']:
        for seg in ('01','02','03'):
            j=index[typ+'_'+seg+'_r'];p=inv(body)@dst[:,j]
            v=norm(p[:,:3,3]-p[0,:3,3])
            gain=1.-smooth(2.,4.2,v)
            amount={'middle':.23,'ring':.14,'pinky':.45,'thumb':.32}[typ]
            p[:,0,3]+=gain*amount*{'01':.15,'02':.65,'03':1.}[seg]
            if typ=='pinky':p[:,1,3]-=.46*gain
            dst[:,j]=body@p
    def prop(j,basej=None):
        m=b[:,jid[j]]
        return m@inv(b[0,jid[basej or j]])@body[0]
    # Transfer pivotal movements at their new target pivots.
    def rotate(j,pivot):
        local=inv(body)@prop(j)
        pivot=np.array(pivot)*model_scale
        local[:,:3,3]=pivot-mv(local[:,:3,:3],pivot)
        return body@local
    slide=prop('j_slide');barrel=prop('j_barrel')
    hammer=rotate('j_hammer',[0,-4.754,.965])
    mag=prop('j_mag1');mag2=prop('j_mag2','j_mag1')
    brass=b[:,jid['j_ammo_01']]@inv(b[0,jid['j_ammo_01']])@root[0]@mat(p=[0.,3.33,2.86])@orientation@mat(p=[0,-1.69*model_scale,-1.354*model_scale])@orientation
    # The upper surface stays on the current slide and does not inherit any hand motion.
    for side0 in ('l','r'):
        for typ in ['index','middle','ring','pinky','thumb']:
            j=index[typ+'_03_'+side0]
            loc=inv(body)@dst[:,j]
            if side0=='r':
                # Clear the guards while the finger extends and preserve the source trigger curl.
                if typ=='index':
                    blend=smooth(.18,.88,loc[:,1,1])
                    delta=np.maximum(0,2.22-loc[:,0,3])*blend
                    loc[:,0,3]+=delta
                    dest=unit(loc[:,:3,1]+np.stack([.1*blend,np.zeros_like(blend),-.055*blend],1))
                    loc[:,:3,:3]=between(loc[:,:3,1],dest)@loc[:,:3,:3]
                if typ in ('thumb','ring','middle','pinky'):
                    contact=1.-smooth(2.3,5.,-loc[:,0,3])
                    loc[:,0,3]+=np.clip(-2.22-loc[:,0,3],-.54,.53)*contact
                dst[:,j]=body@loc
            elif typ!='pinky':
                for item in (mag,mag2):
                    relative=inv(item)@dst[:,j]
                    x,y,z=relative[:,:3,3].T;off=y-.244*z+2.1
                    inhand=1.-smooth(1.85,4.65,np.sqrt(x*x+off*off*.49))
                    outside=smooth(3.,8.,norm(item[:,:3,3]-body[:,:3,3]))
                    reach=inhand*outside*smooth(-12.,-9.,z)*(1-smooth(-2.,1.,z))
                    relative[:,0,3]+=np.clip((-1.74 if typ=='thumb' else 1.64)-x,-.58,.58)*reach
                    dst[:,j]=item@relative
    actors=[body,slide,barrel,hammer,rotate('j_trigger',[0,1.2,-1.53]),rotate('j_safety',[.66,-4.93,.30]),
        rotate('bone_fe0c4e40',[0,-5.37,.27]),rotate('bone_60f0ddf2',[.66,3.56,.78]),prop('j_magrelease'),mag,mag2,brass,cam]
    return dst[1:],np.stack(actors,1)[1:],desc,np.stack(grip,1)[1:]
part_names=['WPN_root','WPN_Slide','WPN_Barrel','WPN_Hammer','WPN_Trigger','WPN_Safety','N9_GripSafety','WPN_SlideRelease','WPN_MagRelease','WPN_SOCKET_Magazine','N9_MagazineB','N9_DisplayRound','Camera']
# Calibrate finger pad volumes once in rest space, not by changing bone scale per frame.
for j,key in enumerate(bones):
    if '_03_' in key:
        c=bind[j,:3,3];axis=bind[j,:3,1]
        longitudinal=(ref-c)@axis
        factor=.33 if key.startswith('index') else .24 if key.startswith(('middle','thumb','ring')) else .12
        ref-=np.maximum(0.,longitudinal-.46)[:,None]*axis*(wts[:,j,None]**.8)*factor
def deform(dst):
    y=np.empty((len(dst),len(ref),3),'f')
    skin=dst@inv(bind)
    for f,a in enumerate(skin):
        mix=(wts@a[:,:3].reshape(-1,12)).reshape(-1,3,4)
        y[f]=mv(mix[:,:,:3],ref)+mix[:,:,3]
    return y
