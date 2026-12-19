"""R6 pose solver for the selected GMA takes, with a common registration pose."""
from pathlib import Path
import os,sys,json,hashlib
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='4'
import numpy as np
from scipy.spatial.transform import Rotation
here=Path(__file__).resolve().parent
base=here.parents[1];work=base/'Work'/here.name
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


from scipy.ndimage import gaussian_filter1d as blur
R=Rotation
target=work.parent/'DesertEagle_Game_20261217'
rig=np.load(target/'rig.npz')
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
def seated(empty):
    key='idle_empty' if empty else 'idle'
    z=np.load(target/'Single'/(key+'.npz'))['channels'][0].astype('d')
    a=bind@mat(mats(z[:,[4,5,6,3]]),z[:,:3]*100)
    for j,k in enumerate(J):
        if k>=0:a[j]=a[k]@a[j]
    return a
orig=seated(False);old=rel(orig)
def native(k):
    record=seqs[k]['records'][0]
    return Clip(*track(record['record'])[:2],record['fps'])
def eye(x):
    # R6 camera compensation is applied once. World impact feedback stays in Gunplay.
    camera=camframe(x[:,idsrc['tag_camera']])
    view=mat(np.diag([-1.,-1.,1.])@CAM)@inv(camera)
    return view[:,None]@basis(x)
src0=eye(native('idle').sample([0]))[0]
body=idsrc['tag_pistol_offset']
def twist(p,s,hand):
    fore=rot(p[:,I('lowerarm_'+s)])
    ref=rot(hand)@rot(bind[I('hand_'+s)]).T
    q=fore.swapaxes(1,2)@between(ref[:,:,0],fore[:,:,0])@ref
    angle=np.unwrap(np.arctan2(q[:,2,1],q[:,1,1]))
    for k,share in [('01',1.),('02',.5)]:
        j=I('lowerarm_twist_'+k+'_'+s)
        p[:,j,:3,:3]=fore@rx(np.degrees(angle)*share)@rot(bind[j])
def soft_rot(v,sigma=1.35):
    if len(v)<3:return v
    q=R.from_matrix(v).as_quat()
    q[1:]*=np.cumprod(np.where((q[:-1]*q[1:]).sum(-1)<0,-1.,1.))[:,None]
    return R.from_quat(blur(q,sigma,axis=0,mode='nearest')).as_matrix()
def rz(v):return R.from_rotvec(np.asarray(v)[...,None]*[0.,0.,1.],degrees=True).as_matrix()
def rx(v):return R.from_rotvec(np.asarray(v)[...,None]*[1.,0.,0.],degrees=True).as_matrix()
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
def pose_fit(p,b,s):
    def idx(n):return I(n+'_'+s)
    def bone(i):return b[:,idsrc[lookup(ns[i])]]
    sig=1 if s=='l' else -1
    ax=np.diag([sig,sig,1])
    h=idx('hand')
    def src(q):return bone(idx(q))
    # Estimate V9 palm orientation with the five metacarpal bases and wrist.
    gh=[idx(k+'_01') for k in ['index','middle','ring','pinky','thumb']]+[h]
    a=pos(inv(orig[h])@orig[gh])
    target=np.stack([pos(bone(i)) for i in gh],axis=1)
    weights=np.array([1.1,1.1,1.,.98,.4,1.7]);weights/=weights.sum()
    ca=weights@a;cb=weights@target
    u,_,vt=np.linalg.svd(((target-cb[:,None])*weights[None,:,None]).transpose(0,2,1)@(a-ca))
    u[:,:,2]*=np.sign(np.linalg.det(u@vt))[:,None]
    wr=u@vt
    wp0=cb-mv(wr,ca)
    hand=mat(wr,wp0)

    # The supporting hand follows the MDL wrist and phalanges in free space.
    # Seat it on the accepted DE50 grip using the source's release, not fixed key times.
    raw=bone(h)
    local=inv(b[:,body])@raw
    neutral=inv(src0[body])@src0[idsrc[lookup(ns[h])]]
    distance=norm(pos(local)-pos(neutral))+3.6*R.from_matrix(rot(local)@rot(neutral).T).magnitude()
    free=smooth(.2,5.4,distance)
    lock=p[:,h]
    hand=mat(turn(rot(lock),rot(hand),free),pos(lock)+(pos(hand)-pos(lock))*free[:,None])
    pole_reach(p,s,pos(hand),rot(hand)[:,:,0]*sig)
    twist(p,s,hand)
    p[:,h]=hand
    p[:,idx('ik_hand')]=hand
    for d in ['index','middle','ring','pinky','thumb']:
        ids=[idx(d+'_0'+str(i))for i in (1,2,3)]
        a1,a2,a3=ids;pa=J[a1]
        if d!='thumb':
            chain(p,pa,rot(old[pa]))
        srcq=[rot(bone(i))@ax for i in ids]
        ref1=rot(p[:,pa])
        if d=='thumb':
            # Thumb opposition is owned by the base. Keep its two smaller joints aligned.
            base=srcq[0]@rx(-50 if s=='l' else -36)
            q0=rot(bind[a1]);err=R.from_matrix(q0.T@ref1.swapaxes(1,2)@base).as_rotvec(degrees=True)
            err=blur(err,1.,axis=0)
            q=q0@R.from_rotvec(err.clip([-44,-54,-60],[42,48,61]),degrees=True).as_matrix()
            chain(p,a1,q)
            for i,j in enumerate([a2,a3],1):
                parent=rot(p[:,J[j]]);q0=rot(bind[j])
                q=orient(parent@q0,np.array([sig,0.,0.]),srcq[i][:,:,0]*sig)
                delta=R.from_matrix(q0.T@parent.swapaxes(1,2)@q).as_rotvec(degrees=True)
                lim=np.array([5,28,38]) if i==1 else np.array([3,18,50])
                delta=blur(delta,1.15,axis=0).clip(-lim,lim)
                delta[:,2]=np.maximum(-22,delta[:,2])
                chain(p,j,q0@R.from_rotvec(delta,degrees=True).as_matrix())

            continue
        # Transfer the proximal swing and bend plane, never the source's axial roll at PIP/DIP.
        q0=rot(bind[a1]);loc=ref1.swapaxes(1,2)@srcq[0]
        drift=R.from_matrix(q0.T@loc).as_rotvec(degrees=True)
        drift=blur(drift,1.13,axis=0).clip([-26,-31,-48],[26,31,69])
        r0=q0@R.from_rotvec(drift,degrees=True).as_matrix()
        angles=[]
        for i in [1,2]:
            r=srcq[i-1].swapaxes(1,2)@srcq[i]
            angles.append(blur(np.degrees(np.arctan2(r[:,1,0],r[:,0,0])),1.18))
        pip,dip=angles
        bend=pip.clip(1.,99.)
        tip=dip.clip(0.,73.)
        tip=(.76*tip+.24*(.6*bend)).clip(0,70.)

        chain(p,a1,r0)
        chain(p,a2,rz(bend))
        chain(p,a3,rz(np.minimum(tip,.70*bend+9.)))
    local=rel(p)
    for j in arms[s]:
        if ns[j].startswith(digits):
            ref=np.broadcast_to(rot(old[j]),(len(p),3,3))
            r=turn(ref,soft_rot(rot(local[:,j]),1.55),free)
            t0=pos(old[j]);t1=pos(bind[j])
            p[:,j]=p[:,J[j]]@mat(r,t0+(t1-t0)*free[:,None])
def retarget(b,t,empty):
    anchor=seated(empty)
    p=np.broadcast_to(anchor,(len(b),len(ns),4,4)).copy()
    g=b[:,body]@inv(src0[body])
    # Fixed right grip; the recorded right wrist stays seated throughout all six strikes.
    ids=[i for i,name in enumerate(ns) if name.startswith('WPN_') or name in ['DE_MagazineB','ik_hand_gun']]
    p[:,ids]=g[:,None]@anchor[ids]
    for s in 'rl':
        h=I('hand_'+s)
        for j in arms[s]:
            name=ns[j]
            if name.startswith(digits+('hand',)):p[:,j]=g@anchor[j];continue
            i=idsrc[lookup(name)]
            p[:,j]=mat(rot(b[:,i])@rot(src0[i]).T@rot(anchor[j]),pos(b[:,i]))
        if s=='l':pose_fit(p,b,s)
        else:
            hand=p[:,h].copy()
            pole_reach(p,s,pos(hand),-rot(hand)[:,:,0])
            twist(p,s,hand)
            p[:,I('ik_hand_'+s)]=hand
    # Match the current idle on both ends, keeping the gun and palm in one transform.
    amount=smooth(0.,.055,t)*smooth(1.3,1.18,t)
    for i in range(len(p)):
        if amount[i]>=1.:continue
        k=amount[i]
        p[i]=mat(turn(rot(anchor),rot(p[i]),k),pos(anchor)+(pos(p[i])-pos(anchor))*k)
        right=arms['r'];attached=ids+[j for j in right if ns[j].startswith(digits+('hand',))]
        p[i,attached]=p[i,wp]@inv(anchor[wp])@anchor[attached]
    p[0]=p[-1]=anchor
    return p
def save(key,p):
    local=inv(bind)@rel(p);q=quat(rot(local))
    q[1:]*=np.cumprod(np.where((q[1:]*q[:-1]).sum(2)<0,-1.,1.),axis=0)[:,:,None]
    ch=np.concatenate([pos(local)*.01,q[:,:,[3,0,1,2]]],2)
    np.savez(work/'Single'/(key+'.npz'),channels=ch.astype('f'),fps=120,weights=np.zeros((len(p),0),'f'))
def main():
    (work/'Single').mkdir(exist_ok=True)
    report={}
    for take in range(1,4):
        miss=f'melee_miss_{take:02d}';hit=f'melee_hit_{take:02d}'
        src=native(miss);other=native(hit)
        # Source samples at 30 Hz, direct parent-space interpolation, solve at 180 Hz.
        t=np.arange(235)/180.
        x=eye(src.sample(t));y=eye(other.sample(t))
        # Both branches own exactly the same approach up to the actual strike.
        # Join world wrist and gun paths over two original frames on a confirmed hit.
        f=smooth(8.,10.,t*30)
        joint=mat(turn(rot(x).reshape(-1,3,3),rot(y).reshape(-1,3,3),np.repeat(f,len(names))).reshape(*x.shape[:2],3,3),pos(x)+(pos(y)-pos(x))*f[:,None,None])
        for dry in (False,True):
            a=retarget(x,t,dry);b=retarget(joint,t,dry)
            b[:49]=a[:49]
            for label,data in [(miss,a),(hit,b)]:
                # 120 Hz export retains every authored key and the shared 8/30 contact.
                key=label+('_empty' if dry else '')
                v=rel(data)
                quats=quat(rot(v))
                samples=np.arange(157)*1.5
                ii=samples.astype(int);jj=np.minimum(ii+1,len(data)-1);u=(samples-ii)[:,None,None]
                qa=quats[ii];qb=quats[jj]*np.where((quats[ii]*quats[jj]).sum(-1,keepdims=True)<0,-1.,1.)
                out=mat(mats(qa+(qb-qa)*u),pos(v)[ii]+(pos(v)[jj]-pos(v)[ii])*u)
                for j,k in enumerate(J):
                    if k>=0:out[:,j]=out[:,k]@out[:,j]
                save(key,out)
                report[key]=dict(source=label,record=seqs[label]['records'][0],events=seqs[label]['events'],fps=120,frames=len(out),contact_frame=32,dry=dry)
                print(key,len(out),flush=True)
    (work/'motion.json').write_text(json.dumps(dict(clips=report,source=sdata['source'],sha256=sdata['sha256']),indent=2))
if __name__=='__main__':main()
