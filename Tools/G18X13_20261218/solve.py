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

source_dir=work/os.environ.get('X13_BRANCH','')
sdata=json.load(open(source_dir/'source.json'));seqs=sdata['sequences']
names=sdata['names'];idsrc={n:i for i,n in enumerate(names)}
from functools import lru_cache
@lru_cache(maxsize=14)
def track(i):
    x=np.load(source_dir/'native'/f'{i}.npz')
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

# All times in seconds. X13 additive records use local rotation deltas.
C=C.T
def clip(key,ads=False,dry=False):
    slot=int(ads)
    rec=principal(key,slot);speed=seqs[key]['records'][slot]['fps']
    rate=next((a['rate'] for a in sdata['actions'] if key in a['targets'] and a['rate']),None)
    p0,r0,_=local(0);p=p0[:1];r=r0[:1]
    layers=[]
    def add(i,f=1.,fixed=False):
        nonlocal p,r
        layers.append(i);p,r=apply(p,r,i,f,[0] if fixed else None)
    if key=='idle':
        add(principal('a_idle_active'));speed=30
    elif key.startswith('grip_'):
        add(principal(key,1));speed=30
    elif key=='aim_offset':
        p,r=p0,r0;add(61,fixed=True);p=p[[0]*31];r=r[[0]*31];speed=30
    elif key.endswith('_loop'):
        rec=principal(key,1);speed=seqs[key]['records'][1]['fps']
        if key=='super_sprint_loop':
            add(principal('a_walk_to_super_sprint'));p=p[-1:];r=r[-1:]
        if key in ('sprint_loop','jog_loop'):add(principal(key.split('_')[0]+'_offset',1),fixed=True)
        add(rec)
    elif key.startswith(('jog_','sprint_','super_sprint_','jump')):
        layer=next(l['sequence'] for l in seqs[key]['layers'] if l['sequence'].startswith('a_'))
        p,r,_=local(rec);p=p[:1];r=r[:1];add(principal(layer));speed=seqs[layer]['records'][0]['fps']
    else:
        p,r,_=local(rec)
        if ads:add(61,fixed=True)
    if key=='fire_last':add(110,smooth(0.,2.,np.arange(len(p))),True)
    if dry or key.startswith('inspect_empty'):add(110,fixed=True)
    c=Clip(p,quat(r),rate or speed)
    c.meta=dict(key=key,slot=slot,record=rec,overlays=layers,rate=c.playback,seconds=c.duration,cues=seqs[key]['cues'])
    return c

def rig(s):return dict(np.load(work/f'rig_{s}.npz'))
raw=rig('single');ns=raw['names'].tolist();I=ns.index
wp=I('WPN_root');mag=I('WPN_SOCKET_Magazine');sl=I('WPN_Slide')
parents=raw['parents'].tolist()+['WPN_root'];ns.append('X13_MagazineB')
J=np.array([I(n) if n else -1 for n in parents])
def extend(a):return np.concatenate((a,a[...,mag:mag+1,:,:]),axis=-3).astype('d')
rest=extend(raw['rest']);orig=extend(raw['idle'][0]);grip=inv(orig[wp])@orig
def rel(x):
    a=inv(x[...,J,:,:])@x;a[...,0,:,:]=x[...,0,:,:];return a
bind=rel(rest);old=rel(orig);M=mat(np.diag([-1.,1.,1.]))
ref=Clip(*track(0)[:2]).sample([0.])
def project(x):
    # Factor out the authored view only once. Gameplay recoil stays outside this layer.
    camera=x[:,idsrc['tag_camera']]@inv(ref[0,idsrc['tag_camera']])
    b=basis(inv(camera)[:,None]@x)
    g=b[:,idsrc['tag_pistol_offset']]@mat(C.T)@mat(p=[0,-1.04,.92])
    return b,g
src0,G0=project(ref);G0=G0[0];src0=src0[0];neutral=G0@grip
def rot(a):return a[...,:3,:3]
def pos(a):return a[...,:3,3]
arms={s:[i for i,k in enumerate(ns) if 11<=i<65 and k.endswith('_'+s)] for s in 'lr'}
gun=[j for j,n in enumerate(ns) if n.startswith(('WPN_','X13_'))]
digits=('index','thumb','pinky','middle','ring')
def solve_arm(dst,b,g,s,planted):
    sign=1 if s=='l' else -1
    def idx(n):return I(n+'_'+s)
    def tr(j):return b[:,idsrc[lookup(ns[j])]]
    def rawrot(j):return rot(tr(j))@rot(src0[idsrc[lookup(ns[j])]]).T@rot(neutral[j])
    h=idx('hand');sw=tr(h);lock=g@grip[h];wr=rawrot(h)
    delta=inv(g)@sw;initial=inv(G0)@src0[idsrc[lookup(ns[h])]]
    dist=norm(pos(delta)-pos(initial))+3.6*Rotation.from_matrix(rot(delta)@rot(initial).T).magnitude()
    free=smooth(.45,5.,dist) if s=='l' and not planted else np.zeros(len(b))
    wrist=pos(lock)+(pos(sw)-pos(lock))*free[:,None]
    dst[:,h]=mat(turn(rot(lock),wr,free),wrist)
    up=idx('upperarm');lo=idx('lowerarm');cl=idx('clavicle')
    # Fixed-length two-link solve with source elbow as pole. Slide the hidden shoulder at reach.
    a=norm(pos(bind[lo]));d=norm(pos(bind[h]))
    shoulder=pos(tr(up));ray=unit(wrist-shoulder);length=np.clip(norm(wrist-shoulder),abs(a-d)+.25,a+d-.3)
    start=wrist-ray*length[:,None]
    pole=pos(tr(lo))-start
    pole=unit(pole-ray*(pole*ray).sum(1)[:,None])
    along=(a*a-d*d+length*length)/(2*length)
    elbow=start+ray*along[:,None]+np.sqrt(np.maximum(0,a*a-along**2))[:,None]*pole
    dst[:,cl]=mat(rawrot(cl),start-mv(rawrot(cl),pos(bind[up])))
    for k,j,kid,x,y in [('upperarm',up,lo,start,elbow),('lowerarm',lo,h,elbow,wrist)]:
        r=rawrot(j);r=between(mv(r,pos(bind[kid])),y-x)@r
        dst[:,j]=mat(r,x)
        for num in ['01','02']:
            t=idx(k+'_twist_'+num)
            frac=norm(pos(rest[t])-pos(rest[j]))/norm(pos(bind[kid]))
            q=r@rot(rest[j]).T@rot(rest[t]);u=rawrot(t)
            dst[:,t]=mat(turn(q,between(u[:,:,0],q[:,:,0])@u,frac if k=='lowerarm' else 1-frac),x+(y-x)*frac)
    for j in arms[s]:
        n=ns[j]
        if not n.startswith(digits):continue
        parent=dst[:,J[j]];x=pos(parent)+mv(rot(parent),pos(bind[j]))
        q=rot(parent)@rot(old[j]);r=rawrot(j)
        # Match the rendered V9 axis (-X on the right, +X on the left).
        if 'metacarpal' not in n:r=between(sign*r[:,:,0],tr(j)[:,:3,0])@r
        native=tr(j);relr=rot(sw).swapaxes(1,2)@rot(native)
        refrel=rot(src0[idsrc[lookup(ns[h])]]).T@rot(src0[idsrc[lookup(n)]])
        drift=relr@refrel.T
        excursion=Rotation.from_matrix(drift).magnitude()
        influence=.93 if n.startswith(('index','thumb')) else .32
        follow=rot(lock)@drift@rot(grip[h]).T@rot(grip[j])
        flex=turn(q,follow,influence*smooth(.035,.38,excursion))
        dst[:,j]=mat(turn(flex,r,free),x)
    dst[:,idx('ik_hand')]=dst[:,h]
def solve(c):
    key=c.meta['key'];t=np.linspace(0,c.duration,1+round(c.duration*60))
    x=c.sample(t);b,g=project(x)
    dst=np.broadcast_to(orig,(len(g),len(ns),4,4)).copy()
    for s in 'rl':solve_arm(dst,b,g,s,key.startswith(('fire','ads','aim','idle','walk','jog','jump','freefall')))
    dst[:,I('ik_hand_gun')]=g
    dst[:,gun]=g[:,None]@grip[gun]
    scales=np.ones(dst.shape[:2],'f')
    def part(n):
        return inv(g)@b[:,idsrc[n]]@inv(src0[idsrc[n]])@G0
    slide=np.clip(part('j_slide')[:,1,3]*(2.70/(1.40*S)),0,2.79)
    dst[:,sl,:3,3]+=g[:,:3,1]*slide[:,None]
    for n,source in [('Trigger','j_trigger'),('MagRelease','j_magrelease'),('SlideRelease','j_slidestoplever'),('Barrel','j_barrel'),('Hammer','j_hammer')]:
        if source not in idsrc:continue
        j=I('WPN_'+n);off=part(source)
        dst[:,j,:3,:3]=rot(g)@rot(off)@rot(grip[j])
        if n=='Barrel':dst[:,j,:3,3]+=g[:,:3,1]*np.minimum(.47,slide*.33)[:,None]
        if n=='MagRelease':dst[:,j,:3,3]+=mv(rot(g),np.clip(pos(off),-.19,.19))
    a=b[:,idsrc['j_mag1']]@inv(src0[idsrc['j_mag1']])@neutral[mag]
    spare=b[:,idsrc['j_mag2']]@inv(src0[idsrc['j_mag1']])@neutral[mag]
    dst[:,mag]=a
    scales[:,-1]=.0001
    if key.startswith('reload') and '_drum' not in key:
        # Keep distinct physical identities through the overlap. A is the outgoing mag.
        # Return A to the installed socket when the source parks both at the same point.
        seat=g@grip[mag]
        near=norm(pos(a)-pos(seat))<.35;new=norm(pos(spare)-pos(seat))<.35
        cut=np.flatnonzero(near & new & (t>c.duration*.45))
        end=cut[0] if len(cut) else len(g)-1
        dst[:end,-1]=spare[:end];scales[:end,-1]=1
        dst[end:,mag]=spare[end:]
        # Source parks the discarded prop off camera. Keep the single-frame reset hidden.
        gone=np.flatnonzero(new & (norm(pos(a)-pos(seat))>60)&(t>c.duration*.38))
        if len(gone):scales[gone[0]:end,mag]=.0001
    for j in gun:
        if J[j] in (mag,sl):dst[:,j]=dst[:,J[j]]@old[j]
    if 'empty' in key or key=='fire_last':scales[:,I('WPN_Bullet')]=.0001
    return dst,scales
def mirror(p):
    out=p.copy()
    for s,other in [('l','r'),('r','l')]:
        ids=arms[s]+[I('ik_hand_'+s)];opp=[I(ns[j][:-1]+other) for j in ids]
        out[:,ids]=M@p[:,opp]@inv(rest[opp])@M@rest[ids]
    g=p[:,wp];left=M@g@M;out[:,I('ik_hand_gun')]=left
    for j in gun:
        local=inv(g)@p[:,j]
        if j in (mag,len(ns)-1) or J[j]==mag:local=M@local@inv(grip[j])@M@grip[j]
        out[:,j]=left@local
    return out
