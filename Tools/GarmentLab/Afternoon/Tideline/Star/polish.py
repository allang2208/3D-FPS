"""Native 60 Hz polish of the chosen third take. No change to the R1 motion sources."""
import sys,json,os,hashlib
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation as Rot
from scipy.interpolate import CubicSpline,PchipInterpolator
from scipy.ndimage import gaussian_filter1d as gf
import phrase as book
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import direct as base
import perform as transfer
out=Path(os.environ['STAR'])
review=Path(os.environ['TIDE_REVIEW'])
old=Path(os.environ['TIDE_SRC'])/'Candidates/Tide_v03.npz'
clip=dict(np.load(old));n=clip['joint_names'].tolist();i=n.index;pr=clip['parents'];pa=np.maximum(pr,0)
count=book.LAST+1
frames=np.arange(count)
def norm(v):return np.linalg.norm(v,axis=-1,keepdims=True)
def unit(v):return v/np.maximum(norm(v),1.e-9)
def inv(a):return a.swapaxes(-1,-2)
def mv(a,b):return (a@b[...,None])[...,0]
def ease(x):
    x=np.clip(x,0.,1.)
    return x*x*x*(10.+x*(-15.+6.*x))
def between(a,b,x=frames):return ease((x-a)/(b-a))
def bell(center,sigma):return np.exp(-.5*((frames-center)/sigma)**2)
def spline(rows,lag=0.,sigma=1.85):
    q=np.asarray(rows,float)
    result=CubicSpline(q[:,0],q[:,1:],bc_type='clamped',axis=0)(np.clip(frames-lag,0,book.LAST))
    if sigma>0:result=gf(result,sigma,axis=0,mode='nearest')
    return result+(q[0,1:]-result[0])*(1-between(0,11))[:,None]+(q[-1,1:]-result[-1])*between(154,168)[:,None]
def smoothR(M,r):
    q=Rot.from_matrix(M).as_quat()
    q[1:]*=np.cumprod(np.where((q[1:]*q[:-1]).sum(1)<0,-1.,1.))[:,None]
    return Rot.from_quat(gf(q,r,axis=0,mode='nearest')).as_matrix()
def mixR(a,b,t):
    delta=b@inv(a)
    rv=Rot.from_matrix(delta).as_rotvec()
    if rv.ndim==1:rv=np.tile(rv,(count,1))
    return Rot.from_rotvec(rv*np.broadcast_to(t,(count,))[:,None]).as_matrix()@a
def addrot(v):return Rot.from_euler('xyz',v,degrees=True).as_matrix()
def xp(deg):return Rot.from_euler('x',np.asarray(deg).reshape(-1,1),degrees=True).as_matrix()
def spin(deg):return Rot.from_euler('z',np.asarray(deg).reshape(-1,1),degrees=True).as_matrix()
def aim(a,b):
    a=unit(a);b=unit(b)
    return Rot.from_quat(np.concatenate([np.cross(a,b),1.+(a*b).sum(-1,keepdims=True)],axis=-1)).as_matrix()
def bank(x):
    q=np.asarray(x)
    return addrot(np.c_[q[:,1],q[:,2],q[:,0]])
def row(name):return rest[i(name)]
def vec(x):return np.broadcast_to(np.array(x,float),(count,3)).copy()
rig=base.rig;rest=base.rest
bind=Rot.from_quat([r['tf'][3:7] for r in rig]).as_matrix()
srcPos=clip['positions'].astype(float)
P0=srcPos[0]
L0=Rot.from_quat(clip['local_rotations_xyzw'][0]).as_matrix()
G0=clip['matrices'][0,:,:,:3].astype(float)@bind
local=clip['local_positions'][0].astype(float)
# Only the pelvis translates. All limb and finger lengths remain the same throughout the clip.
p=np.tile(local,(count,1,1));L=np.tile(L0,(count,1,1,1))
G=np.zeros_like(L);P=np.zeros_like(p)
def fk(j):
    if pr[j]<0:G[:,j]=L[:,j];P[:,j]=p[:,j];return
    k=pr[j]
    G[:,j]=G[:,k]@L[:,j]
    P[:,j]=P[:,k]+mv(G[:,k],p[:,j])
def world(j,a):
    L[:,j]=inv(G[:,pr[j]])@a
    fk(j)
def recompute():
    for j in range(len(n)):fk(j)
def pt(k):return P[:,i(k)]
def Q(k):return G[:,i(k)]
def length(k):return np.linalg.norm(local[i(k)])
def skin(q):return Q(q)@bind[i(q)].T
def deform(pt0,weights):
    return sum((P[:,j]+mv(G[:,j]@bind[j].T,pt0-rest[j]))*w for j,w in weights)
clock=np.array(book.CLOCK)
phase=PchipInterpolator(*clock.T)(frames)
def donor(k):
    return CubicSpline(np.arange(144),srcPos[:,i(k)])(phase)
def traces(k,sig):
    v=donor(k)
    return gf(v-gf(v,7.5,axis=0),sig,axis=0)*(between(0,16)*(1-between(145,168)))[:,None]
start,end,dx,dy,angle,lift=book.STEP
t=np.clip((frames-start)/(end-start),0.,1.)
step=ease(t)
toe=np.sin(np.pi*t)**3
landing=bell(138,6)
drift=spline(book.WEIGHT)+traces('pelvis',3.5)*.22
hmap=bank(spline(book.HIPS,sigma=3.4))
pel=i('pelvis')
L[:,pel]=hmap@L0[pel]
shoe={}
for leg in ['l','r']:
    foot=P0[i('foot_'+leg)]
    if leg=='l':
        shoe[leg]=foot+np.outer(step,[dx,dy,0.])+np.outer(toe,[1.24,-.7,lift])
        # Level the two welt surfaces on R15, preserving the original ankle angle.
        shoe[leg][:,2]-=.342
    else:shoe[leg]=vec(foot)
    thigh='thigh_'+leg
    delta=P0[pel]+drift+mv(hmap,P0[i(thigh)]-P0[pel])-shoe[leg]
    reach=length('calf_'+leg)+length('foot_'+leg)-.27
    gap=delta[:,2]-np.sqrt(np.maximum(1.,reach**2-(delta[:,:2]**2).sum(1)))
    # A soft knee even when the centre of mass rises under the reaching hand.
    drift[:,2]-=np.logaddexp(0.,gap*4.)*.25
drift[:,2]=gf(drift[:,2],2.,mode='nearest')
drift-=drift[0]*(1.-between(0,12))[:,None]
p[:,pel]=P0[pel]+drift
recompute()
for leg in ('r','l'):
    upper,mid,tip=[k+'_'+leg for k in ('thigh','calf','foot')]
    u=pt(upper);a=length(mid);b=length(tip)
    axis=unit(shoe[leg]-u);r=norm(shoe[leg]-u)
    h=(a*a+r*r-b*b)/(2.*r)
    target=gf(donor(mid),3.6,axis=0,mode='nearest')
    target+=np.outer(toe,[1.8,1.1,0.]) if leg=='l' else 0.
    target+=np.outer(1.-between(0,21),P0[i(mid)]-target[0])
    pole=target-u;pole=unit(pole-axis*(axis*pole).sum(1,keepdims=True))
    knee=u+h*axis+np.sqrt(np.maximum(.001,a*a-h*h))*pole
    for k,d,e in [(upper,mid,knee-u),(mid,tip,shoe[leg]-knee)]:
        world(i(k),aim(unit(vec(P0[i(d)]-P0[i(k)])),unit(e))@G0[i(k)])
        for j in base.descendants(i(k))[1:]:fk(j)
    turn=spin(angle*step)@xp(-13.*np.cos(np.pi*t)*toe) if leg=='l' else np.tile(np.eye(3),(count,1,1))
    world(i(tip),turn@G0[i(tip)])
# The rib cage extends ahead of the wrist and relaxes after the left foot settles.
chest=spline(book.CHEST,sigma=2.55)
chest[:,1]+=.68*bell(72,10)-.57*bell(121,8)
chest[:,2]+=.33*bell(62,11)-.41*bell(125,11)
for num,ratio in enumerate([.065,.245,.493,.77,1.],1):
    shift=1.4-2.7*ratio
    cue=CubicSpline(frames,chest)(np.clip(frames+shift,0.,book.LAST))
    q=mixR(hmap,bank(cue),ratio)
    j=i('spine_0'+str(num));world(j,q@G0[j])
look=spline(book.GAZE,sigma=2.8)
for name,weight,shift in [('neck_01',.35,-.6),('neck_02',.70,.20),('head',1.,1.1)]:
    gaze=CubicSpline(frames,look)(np.clip(frames+shift,0.,book.LAST))
    world(i(name),mixR(bank(chest),bank(gaze),weight)@G0[i(name)])
for side in ('r','l'):
    key='clavicle_'+side;orig=Q('spine_05')@L0[i(key)]
    keys=([[0,0,0,0],[19,-1,2,-2],[37,-2.25,4,-6],[48,-2,3.2,-5],[65,-4.2,8.8,-6.1],[85,-5.8,16.4,-2.5],[94,-4.,17.3,.6],[112,-6,11,-5.9],[129,-2.4,6.18,-4.5],[148,.22,2.,.82],[168,.0,2.7,-1.13]]
        if side=='r' else [[0,0,0,0],[23,-1,-.9,1.4],[47,-1.8,-2.6,3.71],[82,1.2,-1.9,2.8],[106,-.1,-2.,.9],[125,-1.1,-4.55,3.08],[144,.32,-5.23,2.9],[168,.1,-3.46,1.12]])
    world(i(key),addrot(spline(keys,sigma=2.7))@orig)
recompute()
brooch=deform(*base.pin)
# Finger articulation uses measured open/relaxed hand shapes, offset by joint and finger.
for sgn,side in [(-1,'r'),(1,'l')]:
    for finger,name in enumerate(['index','middle','ring','pinky','thumb']):
        delay=[0,1.7,3.5,5.5,2.2][finger]
        for seg in [1,2,3]:
            k=i('%s_%02d_%s'%(name,seg,side))
            dly=delay+.87*(seg-1)
            if side=='r':
                c=spline([[0,0.],[19,.15],[33,.49],[47,.97 if finger==0 else .82-.12*min(finger,3)],[58,.58],[75,.85],[93,1.],[108,.94],[121,.69],[137,.94],[155,.6],[168,.56]],lag=dly,sigma=2.45)[:,0]
                openR=Rot.from_quat(clip['local_rotations_xyzw'][42,k]).as_matrix()
                L[:,k]=mixR(L0[k],openR,c)
                if seg==1 and finger<4:
                    fan=(1.38-finger)*(1.48*bell(89+dly,14.)+1.05*bell(136+dly,9.))
                    L[:,k]=L[:,k]@addrot(np.c_[fan*0,fan,fan*0])
            else:
                flex=spline([[0,0],[23,4],[46,-2.5],[64,-4],[103,-1],[125,10],[146,15],[168,8]],lag=dly,sigma=3.1)[:,0]
                if finger<4:L[:,k]=L0[k]@spin(flex*[1.,.65,.37][seg-1])
recompute()
def hinge(upper,lower,sign):
    a=unit(upper);b=unit(lower);z=unit(np.cross(a,b))
    def tx(x):
        X=sign*x;return np.stack([X,np.cross(z,X),z],axis=2)
    return tx(a),tx(b)
def smooth0(a,width):return gf(a,width,axis=0,mode='nearest')
def fade(A,old):return A+(old-A[0])*(1.-between(0,18))[:,None]
def caress(A):
    # Local change of tempo around the touch. The ribcage keeps breathing under it.
    d=frames-book.TOUCH
    return CubicSpline(frames,A)(frames-.74*d*bell(book.TOUCH,5.9))
def arm(side,hand_goal=None):
    sgn=-1 if side=='r' else 1
    u,e,w=['%s_%s'%(a,side)for a in ('upperarm','lowerarm','hand')]
    elbow=spline(book.ELBOW_R if side=='r' else book.ELBOW_L,sigma=3.25)
    elbow+=traces(e,3.)*(.23 if side=='r' else .28)
    wrist=spline(book.RIGHT if side=='r' else book.LEFT,sigma=2.12)
    # Retain the selected MotionBricks performance between the authored contact beats.
    wrist+=traces(w,3.)*(.22 if side=='r' else .29)
    if side=='l':
        # Thumb side of the left hand comes to rest on the upper lip of the satchel.
        settle=between(12,44)*(1-between(91,120))
        ring=pt('pelvis')+mv(skin('pelvis'),np.array([20.51,13.39,94.74])-row('pelvis'))
        anchor=ring+mv(spin(spline(book.HIPS)[:,0]),np.array([4.85,7.03,8.65]))
        wrist+=(anchor-wrist)*settle[:,None]*.72
    else:
        wrist=caress(wrist)
        elbow=caress(elbow)
        wrist+=hand_goal if hand_goal is not None else 0.
    wrist=fade(wrist,P0[i(w)]);elbow=fade(elbow,P0[i(e)])
    shoulder=pt(u);a=length(e);b=length(w)
    line=wrist-shoulder;dist=norm(line);axis=unit(line)
    # Soft reach limit prevents the elbow from locking at the apex.
    limit=a+b-.95
    dist=dist-np.logaddexp(0.,(dist-limit)*2.3)/2.3
    along=(dist**2+a*a-b*b)/(2.*dist)
    offset=elbow-shoulder
    pole=unit(offset-axis*(axis*offset).sum(1,keepdims=True))
    pole=fade(smooth0(pole,3.7),pole[0])
    pole=unit(pole-axis*(pole*axis).sum(1,keepdims=True))
    E=shoulder+along*axis+np.sqrt(np.maximum(0.,a*a-along*along))*pole
    A,B=hinge(E-shoulder,shoulder+axis*dist-E,sgn)
    def neutral(frame,name):
        # Match the captured rest offset around each bone's longitudinal axis.
        return frame@mixR(frame[0].T@G0[i(name)],np.eye(3),between(0,25))
    A=neutral(A,u);B=neutral(B,e)
    angles=spline(book.PALM_R if side=='r' else book.PALM_L,sigma=2.7)
    if side=='r':angles=caress(angles)
    # Forearm roll propagates through both native twist helpers. Wrist only takes
    # the final fraction. The elbow flexion plane remains defined by the IK solution.
    twist=angles[:,0]-angles[0,0]
    share=.81*twist
    H=B@addrot(angles)
    H=H@mixR(H[0].T@G0[i(w)],np.eye(3),between(0,20))
    # Keep the humeral head centred under the mantle. Retain flexion-plane control
    # at the elbow and absorb less of its axial rotation in the rotator cuff.
    local_a=inv(L0[i(u)])@inv(Q('clavicle_'+side))@A
    qa=Rot.from_matrix(local_a).as_quat()
    raw_roll=np.unwrap(np.arctan2(qa[:,0],qa[:,3]),period=np.pi)*360./np.pi
    raw_roll-=raw_roll[0]
    reduction=raw_roll*(.27+.31*bell(91,18) if side=='r' else .22)
    A=A@xp(-reduction)
    world(i(u),A);world(i(e),B@xp(share));world(i(w),H)
    for k,ratio in [('lowerarm_twist_02_',.33),('lowerarm_twist_01_',.68),('lowerarm_correctiveRoot_',.04)]:
        j=i(k+side)
        L[:,j]=xp(twist*ratio-share)@L0[j]
    # The upper layers of the mantle inherit shoulder roll only gradually.
    # Reuse the continuous physical angle. Converting back through q or -q
    # on the way to each helper would introduce a full revolution at the apex.
    roll=gf(raw_roll-reduction,2.8,mode='nearest')
    roll-=roll[0]*(1.-between(0,16))
    for k,ratio in [('upperarm_twist_01_',.65),('upperarm_twist_02_',.14),('upperarm_correctiveRoot_',.85)]:
        j=i(k+side)
        L[:,j]=xp(-ratio*roll)@L0[j]
    for j in base.descendants(i(u))[1:]:fk(j)
def finger():return pt('index_03_r')+mv(skin('index_03_r'),base.tip-row('index_03_r'))
arm('l');arm('r')
# Register the moving index pad at the actual brass fitting. Apply the adjustment over
# several frames with zero acceleration at each end so it cannot pop into the contact.
correction=np.zeros((count,3))
for _ in range(7):
    err=brooch+mv(bank(chest),np.array([0.,.73,.0]))-finger()
    correction+=bell(book.TOUCH,6.4)[:,None]*np.clip(err[book.TOUCH],-1.5,1.5)*.62
    arm('r',correction)
for _ in range(4):
    err=brooch+mv(bank(chest),np.array([0.,.73,.0]))-finger()
    # The pin is proud of the fabric. Lift out of the contact before travelling up.
    err[:,0]*=bell(book.TOUCH,3.)
    err[:,1]=np.maximum(err[:,1],np.minimum(0.,err[:,1])*bell(book.TOUCH,2.15))
    err[:,2]*=bell(book.TOUCH,2.55)
    correction+=smooth0(err*bell(book.TOUCH,5.2)[:,None],2.25)*.43
    arm('r',correction)
recompute()
def matrices():
    return transfer.applied(G@inv(bind)[None],P)
def floor():
    d=json.loads((Path(os.environ['DN_WORK'])/'Game/Traveler.json').read_bytes())
    cur=0;indices=[]
    for name,m in d['sections']:
        if name in ('Welt_l','Welt_r','Boot_l','Boot_r'):
            indices.extend(np.unique(d['triangles'][cur:cur+m]).tolist())
        cur+=m
    t=matrices();w=d['weights']
    hv=np.c_[np.array(d['positions'])[indices],np.ones(len(indices))]
    z=np.zeros((count,len(hv)))
    for k,id0 in enumerate(indices):
        for j,amt in w[id0]:z[:,k]+=(t[:,j,2]@hv[k])*amt
    return z[:,hv[:,0]>0].min(1),z[:,hv[:,0]<0].min(1)
soleL,soleR=floor()
# Carry the same contact elevation throughout. Do not flatten a lifting foot.
correctionZ=-float(np.minimum(soleL[0],soleR[0]))+.025
p[:,pel,2]+=correctionZ;brooch[:,2]+=correctionZ
recompute()
T=matrices()
sling,samples=transfer.inertia(T)
gates=np.array(json.loads((Path(os.environ['DN_WORK'])/'Author/Carry.json').read_bytes())['rings'])
rings=np.einsum('tij,kj->tki',T[:,pel],np.c_[gates,np.ones(2)])
rings+=np.einsum('tij,tkj->tki',sling[:,:,:3],rings)+sling[:,None,:,3]
marker=np.concatenate([P[:,transfer.joints],brooch[:,None],finger()[:,None],rings],1)
quats=Rot.from_matrix(L.reshape(-1,3,3)).as_quat().reshape(count,len(n),4)
for k in range(1,count):
    sign=(quats[k]*quats[k-1]).sum(1)<0
    quats[k,sign]*=-1.
np.savez_compressed(out/'Tracks/Star.npz',matrices=T.astype('f'),positions=P.astype('f'),carry=sling.astype('f'),
      carry_params=samples.astype('f'),marker=marker.astype('f'),local_rotations_xyzw=quats.astype('f'),local_positions=p.astype('f'),
      joint_names=n,parents=pr,fps=60,native_cm=True,source_clock=phase,sole_l=soleL+correctionZ,sole_r=soleR+correctionZ)
print('Toe planes',soleL[[0,45,135,168]]+correctionZ,soleR.min()+correctionZ,soleR.max()+correctionZ)
print('Pin arrival',norm(finger()-brooch)[47:51].ravel(),'offset',correction[48])
print('Motion',count,'samples,',len(n),'joints')
