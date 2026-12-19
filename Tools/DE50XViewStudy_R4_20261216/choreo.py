"""R4 display choreography. No source animation buffers. The V9 skin is always evaluated with its own skeleton."""
from v9 import *
from scipy.interpolate import PchipInterpolator, CubicSpline
from scipy.spatial.transform import Rotation,Slerp
from scipy.sparse import coo_matrix,diags
from field import Surface
import math
prev=out.parent/'DE50XViewStudy_R3_20261216'
src=np.load(prev/'motion.npz')
old=src['pos'];oldRot=src['rot'];oldOff=src['off'];oldCam=src['cam']
bind=np.load(out/'bind.npz',allow_pickle=True)
P=bind['positions'];F=bind['faces'];W=bind['weights'].tolist();shapes=bind['keys'].item()
driver=Driver(source['bones'],list(shapes))
rig=Rig(P,F,W,bind['reg'],source['bones'],1.)
rid=np.where(src['sideR'])[0];lid=np.where(~src['sideR'])[0]
A=rig.Lop[lid,:][:,lid]
sf=Surface()
reflect=np.diag([-1.,1.,1.])
I=np.eye(3)
def unit(x):return x/max(1e-9,np.linalg.norm(x))
def rot(x,y,z):return Rotation.from_euler('xyz',[x,y,z],degrees=True).as_matrix()
def ease(a,b,t):
    v=np.clip((t-a)/(b-a),0,1)
    return v*v*(3-2*v)
def smooth(p,n=6,m=.58):
    for _ in range(n):p=p+m*(A@p-p)
    return p
def between(a,b):
    a=unit(a);b=unit(b);x=np.cross(a,b)
    return Rotation.from_rotvec(unit(x)*math.atan2(np.linalg.norm(x),a@b)).as_matrix()
def blend(A,B,f):return Rotation.from_rotvec(f*Rotation.from_matrix(B@A.T).as_rotvec()).as_matrix()@A
def capture(name,i):
    return {k:(reflect@v,reflect@Rotation.from_quat(r).as_matrix()@reflect) for k,(v,r) in frame_pose(clips[name],names,i).items()}
neutral=capture('idle',0)
loose=capture('reload',12)
digits=['index','middle','ring','pinky','thumb']
def guide(src,wrist,delta,lines):
    # Rotate full phalanges about joint centres, maintaining the source segment lengths.
    hand={'hand_l':(np.array(wrist),delta@src['hand_l'][1])}
    for name in digits:
        meta=name+'_metacarpal_l'
        if meta in src:hand[meta]=(wrist+delta@(src[meta][0]-src['hand_l'][0]),delta@src[meta][1])
        org=name+'_01_l'
        pt=wrist+delta@(src[org][0]-src['hand_l'][0])
        q=delta
        for j in range(3):
            key=name+'_0'+str(j+1)+'_l'
            if j<2:vec=src[name+'_0'+str(j+2)+'_l'][0]-src[key][0]
            if name in lines:
                direction=np.array(lines[name][j])
                q=between(q@vec,direction)@q
            hand[key]=(pt,q@src[key][1])
            if j<2:pt=pt+q@vec
    return hand
def transform(h,m,p):return {k:(m@v+p,m@r) for k,(v,r) in h.items()}
def tween(h1,h2,t):
    if t<.00001:return h1
    if t>.99999:return h2
    res={}
    for k,(p,r) in h1.items():
        q,s=h2[k]
        res[k]=(p*(1-t)+q*t,blend(r,s,t))
    return res
def ik(hand,view=None):
    pose=neutral.copy();pose.update(hand)
    def p(n):return neutral[n+'_l'][0]
    a,b,c=p('upperarm'),p('lowerarm'),p('hand')
    w=hand['hand_l'][0]
    if view is not None:
        q0,v0=view
        a=q0.T@(np.array([-25.4,-5.,-18.3])-v0)
    rest_a=p('upperarm')
    L0=np.linalg.norm(b-rest_a);L1=np.linalg.norm(c-b)
    aim=unit(w-a);dist=np.linalg.norm(w-a)
    if dist>L0+L1-.5:a=a+aim*(dist-L0-L1+.5);dist=L0+L1-.5
    x=(L0**2-L1**2+dist**2)/(2*dist)
    pole=np.array([-10.,-.8,-24.])
    if view is not None:pole=q0.T@np.array([-16.,4.,-29.])
    elbow=a+x*aim+unit(pole-(aim@pole)*aim)*math.sqrt(max(.01,L0**2-x**2))
    if view is None:
        elbow=w-L1*unit(np.array([.315,.851,.421]))
        a=elbow+L0*unit(rest_a-elbow)
    upper=between(b-rest_a,elbow-a)
    base=between(c-b,w-elbow)
    hdiff=hand['hand_l'][1]@neutral['hand_l'][1].T
    delta=Rotation.from_matrix(hdiff@base.T).as_quat()
    axis=unit(w-elbow)
    twist=2*math.atan2(delta[:3]@axis,delta[3])
    twist=(twist+math.pi)%(2*math.pi)-math.pi
    pose['clavicle_l']=(a+p('clavicle')-rest_a,neutral['clavicle_l'][1])
    for key in ['upperarm_l','upperarm_twist_01_l','upperarm_twist_02_l']:
        pt,q=neutral[key];pose[key]=(a+upper@(pt-rest_a),upper@q)
    for key,f in [('lowerarm_l',.14),('lowerarm_twist_02_l',.5),('lowerarm_twist_01_l',1.)]:
        pt,q=neutral[key];z=Rotation.from_rotvec(axis*twist*f).as_matrix()@base
        pose[key]=(elbow+base@(pt-b),z@q)
    return pose
def skin(h,view=None):
    pose=ik(h,view)
    data={k:(reflect@v,Rotation.from_matrix(reflect@r@reflect).as_quat()) for k,(v,r) in pose.items()}
    ws=driver.weights(data);corr=np.zeros_like(P)
    for key,w in ws.items():
        if w>1e-5 and key in shapes:corr+=shapes[key]*w
    rm,tv=rig.pose_matrices(data)
    x,_=rig.lbs(P+corr,rm,tv)
    return x[lid]@reflect
def finger_weight(*prefixes):
    return np.array([sum(v for k,v in W[i].items() if k.startswith(prefixes)) for i in lid])[:,None]
near=smooth(finger_weight('hand','lowerarm_twist_01','index','middle','pinky','ring','thumb'),10)
finger=smooth(finger_weight('hand','index','middle','pinky','ring','thumb'),8)
def correct(p,field,steps=5):
    ans=p.copy()
    for k in range(steps):
        d=field.sample(ans,False);idx=d<.057
        if not idx.any():break
        gap,n=field.sample(ans[idx]);adj=np.zeros_like(p)
        adj[idx]=(.057-gap)[:,None]*n
        if k!=steps-1:adj=.36*adj+.84*smooth(adj,5)
        ans+=adj
    return ans
# Two independent hand layers. The right hand and V2.2 silhouette are locked to R3.
support=guide(neutral,np.array([-6.72,31.05,-16.55]),rot(-6,17,-7),{
 'thumb':[(.05,1,.46),(.37,1,.05),(.51,1,-.32)],
 'index':[(1,.35,-.19),(.93,-.48,-.13),(.38,-.93,-.13)],
 'middle':[(1,.27,-.22),(.91,-.63,-.25),(.32,-1,-.15)],
 'ring':[(1,.16,-.21),(.84,-.74,-.12),(.1,-1,-.1)],
 'pinky':[(1,.28,-.12),(.78,-.73,0),(.04,-1,.08)]})
# The visual marker is closed; the hand holds the same part of the silhouette throughout the carry.
grasp=guide(loose,np.array([-2.46,-3.84,-7.31]),rot(0,0,0),{
 'thumb':[(.04,.23,1),(-.25,1,.16),(.09,1,-.28)],
 'index':[(1,.24,.42),(.98,-.52,.15),(.57,-1,-.02)],
 'middle':[(1,-.14,.35),(.77,-.78,.27),(.09,-1,.05)],
 'ring':[(1,-.27,.35),(.83,-.82,.18),(-.09,-1,.10)],
 'pinky':[(.9,-.45,.23),(.56,-1,-.12),(-.32,-1,.08)]})
# The cosmetic end surface is a child of the same rigid transform, moved as a single opaque visual.
axis=rot(-13.7,0,0)
cap=np.array([-.11,34.425,-20.5])
home=cap+axis[:,2]*4.20
def handworld(h,q,o):return transform(h,q,o)
def get_world(f):
    return oldRot[f],oldOff[f]
def make_idle():
    h=skin(support)
    for i in range(3):
        h=correct(h,sf,7)
        h=correct(h,shadow,8)
    return h
def candidates():
    posed=make_idle()
    f=76
    a=old[f].copy()
    a[lid]=posed@oldRot[f].T+oldOff[f]
    print('V9 idle wrist, centre',support['hand_l'][0],support['middle_01_l'][0])
    for k in ('thumb','index','middle','ring','pinky'):
        print(k,*[support[k+'_0'+str(j)+'_l'][0].round(1) for j in [1,2,3]])
    print('V9 carry')
    for k in ('thumb','index','middle','ring','pinky'):
        print(k,*[grasp[k+'_0'+str(j)+'_l'][0].round(1) for j in [1,2,3]])
if __name__=='__main__' and 'summary' in sys.argv:candidates()# Phase clock in animation frames. Timing references are events, not tracking data.
def spline(points,hermite=True):
    a=np.array(points,dtype=float)
    curve=PchipInterpolator(a[:,0],a[:,1:],axis=0) if hermite else CubicSpline(a[:,0],a[:,1:],bc_type='clamped')
    return lambda t:curve(np.clip(t,a[0,0],a[-1,0]))
def window(f,a,b,c,d):return ease(a,b,f)*ease(d,c,f)
def linear(src,f):
    i=int(f);p=f-i;return (1-p)*src[i]+p*src[min(i+1,len(src)-1)]
# New broad swing and settle; retain the project's right hand and the impression of weight.
body_time=spline([(0,390),(9,393),(16,399),(23,404),(31,411),(45,420),(52,440),(60,451),(67,458),(72,463),(77,470),(83,475),(87,480),(92,487),(99,495),(106,505),(114,512),(126,523),(162,551)])
target=np.stack([(old[j]-oldOff[j])@oldRot[j] for j in range(390,552)])
cycle=spline([(0,0,0,0,0,0,0),(10,0,0,-.12,0,0,0),(20,0,.55,-1.4,-3,2,2),
(28,0,1,-.7,-2,-1,2),(37,.3,.5,.09,-.5,-2,0),(51,.5,.35,-.2,-1,1,0),
(64,0,0,-.62,-2,.1,0),(69,0,.34,.5,-1,1.3,.5),(75,.33,.3,-.65,-1,1,0),
(85,0,-.36,-.23,-1,-1,0),(93,.2,0,-1.6,0,0,0),(106,0,0,0,0,0,0),(126,0,0,0,0,0,0)],False)
# Other rigid motion is authored around a single visual pivot on the illustrated trim.
arc=spline([(38,-12,-15,-14,18,-15,18),(42,-8.3,-7,-12,10,-8,15),(46,-5.0,-1.9,-9,5,-7,10),(50,-2.7,.27,-7.4,2,-4,4),(54,-.65,.16,-6.2,.32,-1.3,1.2),(57,0,0,-5.83,0,0,0),(60,0,0,-5.62,0,0,0),(63,0,0,-4.78,0,0,0),(66,0,0,-2.87,0,0,0),(70,0,0,0,0,0,0)])
def choreography(t):
    if 24<=t<41:
        u=(t-24)/16.
        r=axis@rot(32*u*u,-33*u*u,29*u*u)
        center=home+axis@np.array([-.5*u*u,0,-(6.8*u+16.4*u*u)])
        return r,center
    if 41<=t<=70:
        a=arc(t)
        return axis@rot(*a[3:]),home+axis@np.array([a[0],a[1],a[2]*1.87])
    return axis,home
def tr(t):
    f=float(body_time(t)[0])
    if t>=119:
        i=int(f);b=f-i
        q=blend(oldRot[i],oldRot[min(i+1,551)],b)
        return q,linear(oldOff,f),linear(oldCam,f),linear(target,f-390)
    i=int(f);b=f-i
    q=blend(oldRot[i],oldRot[min(i+1,551)],b);v=linear(oldOff,f)
    a=cycle(t)
    pivot=np.array([1.,30.,-14.5]);world=q@pivot+v
    # Maintain an unbroken, readable arc while the near hand is in view.
    hold=window(t,20,38,80,101)
    align=rot(18,46,38)
    q=blend(q,align,hold*.93)
    pos=world*(1-hold)+np.array([1.7,34.8,-10.4])*hold
    q=rot(*a[3:])@q
    return q,pos+a[:3]-q@pivot,linear(oldCam,f),linear(target,f-390)
def act_hand(t):
    return choreography(t)
def assemble(f):
    t=f-390
    if t<0:
        q,v,ca=oldRot[f],oldOff[f],oldCam[f]
        x=(old[f]-v)@q
    else:q,v,ca,x=tr(t)
    j,p=act_hand(t)
    w=window(f,4,27,96,105)+ease(342,363,f)
    if 0<f<116 or f>=342:x[lid]+=w*(standby-x[lid])
    if 399<=f<=499:
        active=carry_pose(t,j,p)
        factor=window(t,9,16,95,109)
        x[lid]=x[lid]*(1-factor)+active*factor
    if 4<=f<=115 or f>=335:
        x[lid]=smooth(x[lid],4,.45)
        x[lid]=correct(x[lid],sf,5)
    if 405<=f<=491:
        x[lid]+=ease(405,413,f)*ease(491,486,f)*(.72*(smooth(x[lid],5)-x[lid]))*(1-finger*.85)
    if 430<=f<=470:
        # Skin relaxation precedes surface contact, never after it.
        s=(x[lid]-p)@j
        relax=window(t,63,69,75,81)
        s[:,2]-=relax*(1.78*indexpad+.43*middlepad)
        s[:,0]-=relax*.28*thumbpad
        for _ in range(2):
            s=(correct(s@j.T+p,sf,5)-p)@j
            s=correct(s,marker,9)
        x[lid]=s@j.T+p
    if 3<=f<=113 or f>=335:
        x[lid]=correct(x[lid],shadow,7)
        x[lid]=correct(x[lid],sf,6)
        if not 410<=f<=434:
            x[lid]=correct((x[lid]-p)@j,marker,7)@j.T+p
    return (x@q.T+v).astype('f'),q,v,ca,j,p
def box3(p,half,rad):
    q=abs(p)-(np.array(half)-rad)
    active=q.clip(min=0)
    lens=np.linalg.norm(active,axis=1)
    idx=np.arange(len(p));channel=q.argmax(axis=1)
    signed=lens+np.minimum(0.,q[idx,channel])-rad
    near=lens<1.e-6;active[idx[near],channel[near]]=1
    active*=np.sign(p)
    active/=np.maximum(np.linalg.norm(active,axis=1)[:,None],1e-6)
    return signed,active
class Marker:
    def sample(self,p,gradient=True):
        d,n=box3(p,[1.44,2.19,4.22],.15)
        q,r=box3((p+[0,0,4.2])@axis.T,[1.404,2.86,.25],.21)
        use=q<d
        d[use]=q[use];n[use]=(r@axis)[use]
        return (d,n) if gradient else d
marker=Marker()
indexpad=smooth(finger_weight('index_01','index_02','index_03'),6).ravel()
middlepad=smooth(finger_weight('middle_02','middle_03'),6).ravel()
thumbpad=smooth(finger_weight('thumb_02','thumb_03'),6).ravel()
def transition(start,finish,t,arc):
    if t<1.e-5:return start
    if t>.99999:return finish
    # Blend local orientations and walk the parent chain, retaining phalanx lengths.
    hand={}
    for name in start:
        if name=='hand_l':
            a,b=start[name];c,d=finish[name]
            hand[name]=(a*(1-t)+c*t+arc*math.sin(math.pi*t),blend(b,d,t))
            continue
        prefix,number,side=name.split('_')
        if number=='metacarpal' or prefix=='thumb' and number=='01':parent='hand_l'
        elif number=='01':parent=prefix+'_metacarpal_l'
        else:parent=prefix+'_0'+str(int(number)-1)+'_l'
        pa,pb=start[parent];pc,pd=finish[parent];p,q=hand[parent]
        a,b=start[name];c,d=finish[name]
        hand[name]=(p+q@(pb.T@(a-pa)),q@blend(pb.T@b,pd.T@d,t))
    return hand
unfold=guide(loose,np.array([-2.46,-3.84,-7.31]),rot(0,0,0),{
 'thumb':[(.10,-.04,1),(.12,1,.62),(.03,1,.09)],
 'index':[(1,.01,.66),(.9,-.34,.27),(.67,-.71,.18)],
 'middle':[(1,.1,.45),(.84,-.52,.27),(.42,-.8,.1)],
 'ring':[(1,.03,.37),(.82,-.54,.13),(.33,-.97,.08)],
 'pinky':[(1,-.13,.23),(.67,-.69,-.12),(.21,-1,-.1)]})
def carry_pose(t,j,p):
    if t<41:
        rec=arc(41)
        j=axis@rot(*rec[3:])
        p=home+axis@(np.array([rec[0],rec[1],rec[2]*1.87])+(1-ease(29,41,t))*np.array([-6.,-5.,-3.4]))
    q0,v0=tr(t)[:2]
    roll=rot(0,0,-29.)
    local=transform(grasp,j@roll,p)
    if t<41:
        return skin(transition(support,local,ease(12,27,t),np.array([-6.,0.,-1.])),(q0,v0))
    if t>=60:
        opening=ease(63,70,t)
        relief=axis@np.array([-.87*opening,-.32*opening,-7.1*opening])
        retreat=axis@np.array([-1.6,.35,-2.3])*ease(72,82,t)
        ajar=transition(grasp,unfold,ease(65,77,t),np.zeros(3))
        place=transform(ajar,j@roll,p+relief+retreat)
        local=transition(place,support,ease(73,98,t),np.array([-3.35,2.8,-3.7]))
    desired=skin(local,(q0,v0))
    if t<=65:desired=correct((desired-p)@j,marker,7)@j.T+p
    return desired
shadow=Surface('IdleShadow')
standby=make_idle()
def write(all_frames):
    n=552
    X=old.copy();m=oldRot.copy();p=oldOff.copy();C=oldCam.copy()
    aux=np.tile(home,(n,1));turn=np.tile(axis,(n,1,1))
    for f in all_frames:
        X[f],m[f],p[f],C[f],turn[f],aux[f]=assemble(f)
    np.savez(out/'motion.npz',pos=X,rot=m,off=p,cam=C,faces=F,uv=src['uv'],sideR=src['sideR'],carried=aux,turn=turn)
    print('R4 surface cache complete',len(all_frames))
if __name__=='__main__' and 'summary' not in sys.argv:
    write([int(x) for x in sys.argv[1:]] if len(sys.argv)>1 else range(552))
