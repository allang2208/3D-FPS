import json,sys,numpy as np
from pathlib import Path
root=Path(sys.argv[1]);base=root/'Master'
bind=json.loads((base/'bind.json').read_text());names=list(bind)
data=np.load(base/'Leap.npy')
a={k:np.array(bind[k][1],float) for k in names}
pose=dict(zip(names,data.transpose(1,0,2,3)))
hands=np.load(base/'hands.npz')
rest=np.load(base/'rest.npy')
mount=json.loads((base/'mount.json').read_text())
D=np.array(mount['axes']);P=np.array(mount['pivot_cm'])

from scipy.spatial.transform import Rotation as R
from scipy.interpolate import PchipInterpolator
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'Unbound'))
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
# Use the same rest-space deformation convention as the existing authoring rig.
from Drag.arms import mv,unit,norm,dot,aim,rot,spin,put,smooth,interp,position,direction
F=np.arange(307)
n=len(F)
transfer=53;release=154;grab=205;tear=235
k=np.minimum(F,transfer)
m={s:pose[s][k].copy() for s in names}
def curve(keys):
    keys=np.array(keys,float)
    return PchipInterpolator(keys[:,0],keys[:,1:],axis=0)(F.clip(keys[0,0],keys[-1,0]))
def ease(i,j):return smooth((F-i)/(j-i))
def mix(x,y,t):return x+(y-x)*t[:,None]
def loc(key):return position(m,key)
def facing(key):return direction(m,key)
def reparent(key,angles=None):
    p=bind[key][0]
    m[key]=m[p]@np.linalg.inv(pose[p][k])@pose[key][k]
    if angles is not None:m[key]=put(rot(angles)@facing(key),a[key],loc(key))
def triad(d,side):
    x=unit(d);z=unit(np.cross(x,side))
    return np.stack([x,np.cross(z,x),z],-1)
def two(start,goal,guide,hi,lo,tip):
    u0=a[lo]-a[hi];v0=a[tip]-a[lo]
    A=norm(u0);B=norm(v0)
    L=norm(goal-start).clip(abs(A-B)+2.,A+B-.9)
    d=unit(goal-start)
    t=unit(guide-d*dot(d,guide)[:,None])
    reach=start+d*L[:,None]
    along=(L*L+A*A-B*B)/(2*L)
    e=start+d*along[:,None]+t*np.sqrt(np.maximum(0.,A*A-along*along))[:,None]
    u=e-start;v=reach-e
    return e,reach,triad(u,v)@triad(u0,v0).T,triad(v,-u)@triad(v0,-u0).T
def onset(key,q,at,by):
    p=bind[key][0]
    ref=np.linalg.inv(pose[p][k])@pose[key][k]
    end=facing(p).swapaxes(1,2)@q
    m[key]=m[p]@put(interp(ref[:,:3,:3],end,ease(53,by)),a[key],np.broadcast_to(a[key],(n,3)))
# The crouch, open chest, throwing-side coil, counter-turn and pull are led by the belt.
body=curve([(53,0,0,0,0,0,0),(62,0,4,-10,5,0,-3),(79,0,12,14,-9,1,3),
    (108,-3,10,12,-8,0,3),(124,1,1,4,-3,1,-8),(140,-6,12,-4,-5,-4,-21),
    (148,0,-1,7,-6,-2,-4),(156,7,-22,-9,6,2,17),(166,5,-20,-11,8,2,19),
    (186,-2,3,-3,1,-3,-10),(204,-8,5,0,1,-4,-6),(218,-13,8,-13,4,-3,-8),
    (229,-15,10,-14,4,-2,4),(239,-16,-1,9,-5,-6,21),(250,-5,-9,-2,2,-1,16),
    (269,1,-2,-11,8,1,2),(292,0,6,0,3,0,0),(306,0,5,-2,3,0,0)])
m['pelvis']=put(rot(body[:,3:])@facing('pelvis'),a['pelvis'],loc('pelvis')+body[:,:3])
for side in ['l','r']:
    thigh,knee,ank,ball=[s+'_'+side for s in ['thigh','calf','foot','ball']]
    reparent(thigh)
    pole=np.tile([.46 if side=='l' else -.36,-1,0],(n,1))
    h=loc(thigh);e,f,U,V=two(h,loc(ank),pole,thigh,knee,ank)
    onset(thigh,U,h,65);onset(knee,V,e,65)
    m[ank]=put(facing(ank),a[ank],loc(knee)+mv(facing(knee),a[ank]-a[knee]))
    reparent(ball)
roar=ease(67,81)*(1-ease(107,120))
def tremor(phase):
    t=F/60.
    return roar*(np.sin(t*2*np.pi*5.3+phase)+.46*np.sin(t*2*np.pi*8.7+.6+phase)+.22*np.sin(t*2*np.pi*12.8))
chest=curve([(53,0,0,0),(63,6,0,-4),(78,-39,2,3),(94,-42,0,5),(110,-38,-1,4),
    (121,-22,-2,-5),(139,-27,-5,-19),(147,-22,-3,-9),(155,1,4,19),
    (166,8,4,16),(186,-8,-3,-8),(204,-9,-6,-5),(218,-4,-6,-9),(228,1,-3,1),
    (239,-23,-10,16),(249,-13,-4,12),(269,3,1,-2),(293,-11,1,0),(306,-9,0,0)])
chest+=np.c_[1.1*tremor(.4),.72*tremor(2),.5*tremor(3)]
reparent('spine',chest*.54);reparent('chest',chest*.46)
look=curve([(53,0,0,0),(63,7,0,1),(78,-25,1,-7),(112,-23,0,-7),(125,3,0,-14),
    (142,6,0,29),(157,-10,-1,-25),(178,-7,1,-7),(202,1,1,-25),(221,-1,1,-11),
    (239,-8,0,-3),(264,-1,0,-4),(306,-4,1,1)])
look+=np.c_[1.75*tremor(1.3),1.2*tremor(3.5),tremor(2.8)]
reparent('neck',look*.5);reparent('head',look*.5)
for b in ('stele','crown','apron_01','apron_02'):reparent(b)
rockR=facing('stele')@D
rockP=mv(facing('stele'),P)+m['stele'][:,:3,3]

# The right shoulder drives both implements. Solve an actual two-link FK arm:
# 3 DOF upper arm, one flexion hinge, one forearm roll and a bounded wrist.
from scipy.sparse import diags,eye as ident,kron,vstack
from scipy.optimize import least_squares
from scipy.spatial.transform import RotationSpline
from scipy.ndimage import gaussian_filter1d
def window(i,j,k,l):return ease(i,j)*(1-ease(k,l))
def angle(x,y):return np.degrees(np.arccos(dot(unit(x),unit(y)).clip(-1,1)))
def turn(v):return R.from_rotvec(np.radians(v)).as_matrix()
def transpose(M):return M.swapaxes(-1,-2)
def relative(k):return transpose(facing(mk(k)))@facing(k)
def mk(k):return bind[k][0]
def plant(k,r):m[k]=put(r,a[k],loc(mk(k))+mv(facing(mk(k)),a[k]-a[mk(k)]))
def local(k,r):plant(k,facing(mk(k))@r)
def overlay(name,absolute,blend):
    p=mk(name)
    old=transpose(pose[p][k,:3,:3])@pose[name][k,:3,:3]
    local(name,interp(old,transpose(facing(p))@absolute,blend))
def recover_old(k0,begin,end):
    parent=mk(k0)
    r0=transpose(pose[parent][begin,:3,:3])@pose[k0][begin,:3,:3]
    Q=relative(k0)
    Q[begin:end+1]=RotationSpline([begin,end],R.from_matrix([r0,Q[end]]))(np.arange(begin,end+1)).as_matrix()
    local(k0,Q)
for side,sign in [('l',1),('r',-1)]:
    c='clavicle_'+side
    lift=curve([(53,0,0,0),(64,0,1,-4),(80,-2,-8,29),(110,-3,-9,28),(131,-3,1,16),
        (140,-4,9,16),(155,0,5,-4),(180,1,-3,6),(201,-1,4,17),(229,3,6,11),
        (240,-2,16,14),(275,2,-8,18),(306,2,-9,16)])
    lift[:,1]+=1.5*tremor(sign*1.6)
    reparent(c,lift*[1,-sign,sign]);reparent('upperarm_'+side)
# Clear the other hand away from the shaft before it can cross the chest.
left=curve([(31,51,-36,-138),(47,95,-62,-102),(61,118,-60,-77),
    (78,159,-26,36),(95,161,-18,52),(113,150,-27,46),(131,78,-129,26),
    (143,39,-149,31),(156,130,-33,-14),(167,151,16,-35),(183,118,-42,-60),
    (204,90,-102,-54),(230,113,-68,5),(245,126,-18,-24),(267,89,-101,-56),(299,78,-82,-82)])
left[:,2]+=2*tremor(1.2)
S=loc('upperarm_l')
E,W,U,V=two(S,S+left,curve([(33,1,.5,0),(72,.65,.7,-1),(110,.65,.7,-1),(140,1,.5,-.4),
        (168,.7,.4,-1),(210,1,.6,-.4),(250,.6,.6,-.95),(286,1,.6,-.45)]),'upperarm_l','lowerarm_l','hand_l')
H=triad(W-E,np.tile([-.4,0.,1.],(n,1)))@triad(a['middle_01_l']-a['hand_l'],hands['left'][:,1]).T
V=interp(V,aim(mv(H,a['hand_l']-a['lowerarm_l']),W-E)@H,np.full(n,.82))
for name,Q in zip(['upperarm_l','lowerarm_l','hand_l'],[U,V,H]):
    overlay(name,Q,ease(29,51));recover_old(name,29,51)
for i,key in enumerate(hands['keys'].tolist()):
    r=hands['left_digits'][i]
    if i%3:r=np.linalg.inv(hands['left_digits'][i-1])@r
    old=transpose(pose[mk(key)][k,:3,:3])@pose[key][k,:3,:3]
    relaxed=interp(np.broadcast_to(np.eye(3),old.shape),np.broadcast_to(r[:3,:3],old.shape),
        ease(40,55)*(.23-.16*window(64,77,103,123)+.08*window(160,176,220,248)))
    local(key,interp(old,relaxed,ease(28,38)))
hi,lo,hand='upperarm_r','lowerarm_r','hand_r'
S=loc(hi)
handspace=hands['right']
hold=hands['right_center']-a[hand]
upper=a[lo]-a[hi];fore=a[hand]-a[lo];palm=a['middle_01_r']-a[hand]
hinge=unit(np.cross(upper,fore));bind_bend=angle(upper,fore)
ref=pose[hi][44,:3,:3]
def solve_fk(x):
    U=turn(x[:,:3])@ref
    F0=U@turn(hinge*(x[:,3]-bind_bend)[:,None])
    V=F0@turn(unit(fore)*x[:,4,None])
    H=V@turn(x[:,5:8])
    E=S+U@upper
    W=E+V@fore
    pin=W+H@hold
    return U,V,H,E,W,pin,H@handspace[:,1]
# Direct forehand cast, shoulder windup followed by a short accelerating release.
target=curve([(44,-109,-157,110),(56,-128,-154,123),(65,-166,-129,132),
 (78,-224,-50,267),(93,-230,-41,286),(111,-215,-51,263),
 (128,-170,-6,286),(139,-106,23,359),(144,-92,10,379),(148,-80,-63,396),
 (151,-66,-153,342),(154,-44,-234,244),(158,-18,-230,149),(165,31,-186,104),
 (175,-52,-149,109),(186,-161,-100,120),(196,-209,-65,169),(205,-203,-63,214),
 (211,-172,-76,207),(220,-178,-101,214),(229,-179,-116,244),
 (235,-188,-111,277),(242,-211,-88,320),(251,-222,-65,289),(266,-183,-116,205),
 (283,-176,-103,165),(300,-169,-98,165),(306,-169,-98,165)])
target[:,2]+=2.8*tremor(-.8)
shaft=unit(curve([(44,.1,-.27,1),(64,0,-.1,1),(83,-.12,.08,1),(112,-.13,.18,1),(128,0,.62,.86),
 (139,0,.98,.25),(144,0,1,.09),(148,0,.81,.52),(151,0,.35,.91),(154,0,-.59,.81),
 (159,0,-1,-.12),(168,0,-.7,-.47),(180,0,-1,.2),(196,0,.1,.96),(205,-.13,.1,1),
 (219,.12,.31,.92),(232,-.28,.18,.89),(242,-.39,.19,.68),(254,-.6,.45,.29),
 (268,-.8,.32,-.05),(281,-.6,.39,-.51),(298,-.48,.42,-.66)]))
eye=rockP+mv(rockR,mount['eye'])
def energy(x):
    U,V,H,E,W,pin,d=solve_fk(x)
    bad=lambda v:np.maximum(v,0.)
    dist=norm(pin+40*d-eye)
    cl=facing('clavicle_r')
    shoulder_roll=mv(aim(mv(cl,upper),E-S)@cl,hinge)
    lean=angle(shoulder_roll,U@hinge)
    b=angle(W-E,H@palm)
    face=loc('head')+mv(facing('head'),[-2,-10,-7])
    return np.column_stack([(W-target)/[16.,15.,14.],
      (d-shaft)*(3.+window(45,60,154,165)*4.+window(145,152,154,157)*18.+window(197,203,209,222)*6.)[:,None],
      bad(x[:,3]-118.)/1.5,bad(22.-x[:,3])/1.3,bad(abs(x[:,4])-86.)/1.2,
      bad(lean-54.)/1.4,lean/76.,x[:,4]/92.,x[:,5:]/[27.,23.,25.],
      bad(norm(x[:,5:])-29.)/.95,bad(b-21.)/.95,b/26.,
      bad(65.-norm(E-face))/2.,bad(68.-norm(pin-face))/1.4,
      bad(54.-norm(W-face)),bad(58.-norm(E-loc('chest'))),
      (dist-168.)*window(223,232,235,240)/1.4,
      bad(dist-168.)*window(195,204,235,236),
      (dist-120.)*window(198,204,207,211)/11.,
      (pin-(rockP+rockR@np.array([-93.,-94.,-55.])))*window(192,203,207,216)[:,None]/3.4,
      bad(6.-(pin[:,2]-np.abs(d[:,2])*66))*window(45,51,145,154)])
def optimize():
    # An anatomical start taken from the final single-handed grip before the roar.
    d=pose[lo][44,:3,:3]
    flex=angle(ref@upper,d@fore)
    rest_lower=ref@turn(hinge*(flex-bind_bend))
    roll=R.from_matrix(rest_lower.T@d).as_rotvec()@unit(fore)
    local_w=R.from_matrix(d.T@pose[hand][44,:3,:3]).as_rotvec()
    start=np.r_[np.zeros(3),flex,np.degrees(roll),np.degrees(local_w)]
    seed=np.tile(start,(n,1))
    for i in range(45,n):
        source=target[i]-S[i]
        A=aim(unit(ref@upper+d@fore),unit(source))
        seed[i,:3]=np.degrees(R.from_matrix(A).as_rotvec())
        seed[i,3]=np.degrees(np.arccos(np.clip((source@source-upper@upper-fore@fore)/(2*norm(upper)*norm(fore)),-.84,.86)))
    seed[45:,:3]=np.degrees(R.from_matrix(turn(seed[45:,:3])).as_rotvec())
    N=seed.size;use=slice(45*8,N)
    mats=[diags(c,np.arange(len(c))*8,shape=(N-8*(len(c)-1),N)) for c in ([-1.,1.],[1.,-2.,1.],[-1.,3.,-3.,1.])]
    J=vstack([kron(ident(n),np.ones((energy(seed).shape[1],8))),*(abs(x) for x in mats)],format='csr')[:,use]
    def loss(z):
        v=seed.ravel().copy();v[use]=z
        return np.r_[energy(v.reshape(n,8)).ravel(),.084*(mats[0]@v),.39*(mats[1]@v),.41*(mats[2]@v)]
    startfit=np.load(base/'limb.npy') if '--refine' in sys.argv else seed
    result=least_squares(loss,startfit.ravel()[use],jac_sparsity=J,diff_step=1.e-5,max_nfev=72,ftol=1.e-5)
    seed.ravel()[use]=result.x
    return seed
X=np.load(base/'limb.npy') if '--reuse' in sys.argv else optimize()
np.save(base/'limb.npy',X)
U,V,H,E,W,pin,d=solve_fk(X)
for j in (45,55,80,92,122,140,148,151,154,165,184,196,205,215,230,235,242,250,264,286,306):
    print(j,*np.r_[W[j],pin[j],d[j]*100,X[j,3:5],norm(X[j,5:]),angle(W[j]-E[j],H[j]@palm),norm(pin[j]+40*d[j]-eye[j])].round().astype(int))

# Keep the left free. The rear hand never opens before release or hands off to the left.
for bone,q in [(hi,U),(lo,V),(hand,H)]:
    overlay(bone,q,ease(44,52))
for i,leftkey in enumerate(hands['keys'].tolist()):
    name=leftkey[:-1]+'r'
    parent=mk(name)
    hold_r=hands['right_digits'][i].copy()
    if i%3:hold_r=np.linalg.inv(hands['right_digits'][i-1])@hold_r
    old=transpose(pose[parent][k,:3,:3])@pose[name][k,:3,:3]
    lag=[.18,.35,.56,.73,.87][i//3]+.17*(i%3)
    amount=1.-ease(153+lag,157+lag)+ease(196+lag,205+lag)
    r=interp(np.broadcast_to(np.eye(3),old.shape),np.broadcast_to(hold_r[:3,:3],old.shape),amount)
    local(name,interp(old,r,ease(44,47)))
for b in ['grip_l','grip_r']+[f'chain_0{i}' for i in range(1,6)]:reparent(b)
for b in names:m[b][:29]=pose[b][:29]
H=facing(hand)
pin=loc(hand)+H@hold
shaft=H@handspace[:,1]
# Centreline locks the shaft, bank settles to the actual cutting plane well
# before the release. The rotation axis is perpendicular to the double blade.
B=unit(np.cross(shaft,np.tile([-1.,0.,0.],(n,1))))
Rshaft=np.stack([B,shaft,np.cross(B,shaft)],-1)
baseR=pose['grip_r'][k,:3,:3]
rotA=interp(baseR,Rshaft@rest.T,ease(44,61))
posA=mix(position({'grip_r':pose['grip_r'][k]},'grip_r'),pin+9*shaft,ease(44,49))
# Reorient only the final degree of yaw along the committed target bearing.
def edge_frame(pitch):
    c,s=np.cos(pitch),np.sin(pitch)
    return np.stack([np.c_[0*c,-s,-c],np.c_[0*c,-c,s],np.c_[c*0-1,c*0,c*0]],2)
elevation=np.arctan2(shaft[:,2],-shaft[:,1])
rotA=interp(rotA,edge_frame(elevation)@rest.T,ease(151,154))
m['grip_r']=put(rotA,a['grip_r'],posA)
g0=posA[release]+rotA[release]@rest[:,1]*66
# The blade is planted on its actual lowest point with the pommel clear.
pitch0=elevation[release];pitch1=np.deg2rad(-39.)
endframe=edge_frame(np.array([pitch1]))[0]
raw=np.load(base/'axe.npz')['v']
final=raw@endframe.T
to_impact=final[final[:,2].argmin()]-endframe[:,1]*66
g1=np.array([0.,-750.,.5])-to_impact
duration=np.clip(np.linalg.norm(g1-g0)/1920.,.265,.54)
phase=((F-release)/60./duration).clip(0.,1.)
Q=edge_frame(pitch0+(pitch1-pitch0-2*np.pi)*phase)
rr=rotA.copy();center=posA.copy()
g=g0+(g1-g0)*phase[:,None]
g[:,2]+=4.*56.*phase*(1.-phase)
rr[release:]=Q[release:]@rest.T
center[release:]=g[release:]-66*Q[release:,:,1]
gripR=H@handspace@np.array([[1.,0.,0.],[0.,0.,1.],[0.,-1.,0.]])
localGrip=rockR[grab].T@(pin[grab]-rockP[grab])
localRot=rockR[grab].T@gripR[grab]
grip=pin.copy()
grip[:grab]=rockP[:grab]+rockR[:grab]@localGrip
gripR[:grab]=rockR[:grab]@localRot
# The grip is held by the shoulder catch, not a floating hand target.
# A short ease removes the last relative velocity at the transfer.
grip=mix(rockP+rockR@localGrip,grip,ease(grab-5,grab))
gripR=interp(rockR@localRot,gripR,ease(grab-5,grab))
start=np.array(mount['eye']);finish=localGrip+localRot[:,2]*40
guide=[start+(finish-start)*i/9+np.array([-35.,-12.,-41.])*np.sin(np.pi*i/9) for i in range(10)]
mount['stowed_local_cm']=np.array(guide).tolist()
mount.update(grip_center_local=localGrip.tolist(),grip_axes_local=localRot.tolist())
(base/'mount.json').write_text(json.dumps(mount,indent=2))
from carry import tether
stoneP,stoneR,links=tether(rockP,rockR,grip,gripR,mount,tear,grab)
stone=np.load(base/'SM_LB_OathStone.npz')['V']
minima=(stoneR[:,2,:]@stone.T).min(1)+stoneP[:,2]
stoneP[tear+1:,2]+=np.maximum(.2-minima[tear+1:],0.)
from bonds import swing
frames=np.stack([m[b] for b in names],1)
swing(frames,bind)
np.savez_compressed(base/'Change.npz',poses=frames,stoneP=stoneP,stoneR=stoneR,gripP=grip,gripR=gripR,
   axeP=center,axeR=rr,links=links)
np.save(base/'Cast.npy',frames)
# Runtime samples in local actor coordinates for the detached stone, with
# explicit basis conversion for FBX handedness and the character mesh yaw.
C=np.array([[0.,-1.,0.],[-1.,0.,0.],[0.,0.,1.]])
flip=np.diag([1.,-1.,1.])
def vec(x):return 'FVector(%.6f,%.6f,%.6f)'%tuple(x)
def quat(x):return 'FQuat(%.9f,%.9f,%.9f,%.9f)'%tuple(R.from_matrix(x).as_quat())
def body_local(p):return C@p-[0,0,124.15]
def rig_fr(p,rot):return (flip@p,flip@rot@flip)
def tf(p,r):return 'FTransform('+quat(r)+','+vec(p)+')'
def array(name,xyz,rot):
    return ['static const FTransform '+name+'[]={']+['    '+tf(body_local(p),C@r@flip)+',' for p,r in zip(xyz,rot)]+['};']
drop=np.array([0.,-750.,.5])-g1
lines=['// V20 Offline weapon tracks in actor cm. Blended joints stay on the shared skeleton.',
 'static const FVector StartCenter='+vec(body_local(g0))+';',
 'static const FVector CenterInMesh='+vec(flip@rest[:,1]*66.)+';',
 'static const FVector ContactArm='+vec(C@drop)+';',
 'static const FQuat Level='+quat(C@edge_frame(np.array([0.]))[0]@rest.T@flip)+';',
 'constexpr double StartPitch=%.6f;'%np.degrees(pitch0),
 'constexpr double FinalPitch=-39.;',
 'static const FTransform Back='+tf(*rig_fr(P,D))+';',
 'static const FTransform Keeper='+tf(*rig_fr(P+D@localGrip,D@localRot))+';',
 'static const FTransform InHand='+tf(*rig_fr(hands['right_center'],H[grab].T@gripR[grab]))+';']
lines+=array('TearTrack',stoneP[tear:],stoneR[tear:])
np.savez(base/'layout.npz',handBasis=H[grab].T@gripR[grab],endP=stoneP[-1],endR=stoneR[-1])
(base/'tether.inl').write_text('\n'.join(lines)+'\n')
(root/'Receipts/motion.json').write_text(json.dumps(dict(Cast=dict(frames=n,release=release,tear=tear,
    grab=grab,seconds=306/60.,distance_cm=750.,duration=float(duration),pitch=float(np.degrees(pitch0)),
    elbow_min=float(X[188:,3].min()),pronation_peak=float(abs(X[188:,4]).max()),
    wrist_peak=float(angle(W-E,H@palm)[188:].max()))),indent=2))
print('RELEASE',duration,'start pitch',np.degrees(pitch0),'stowed',localGrip,'ground',stoneP[-1])
