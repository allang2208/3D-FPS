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
from dynamics import tether
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
# Use the same rest-space deformation convention as the existing authoring rig.
from Drag.arms import mv,unit,norm,dot,aim,rot,spin,put,smooth,interp,position,direction
F=np.arange(307)
n=len(F)
transfer=53;release=158;grab=205;tear=235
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
    (108,-3,10,12,-8,0,3),(124,1,1,4,-3,1,10),(140,6,12,-4,-5,4,22),
    (151,1,2,6,-4,2,5),(160,-8,-21,-8,6,-2,-18),(169,-5,-21,-12,9,-3,-24),
    (186,-2,3,-3,1,-3,-10),(204,-8,5,0,1,-4,-14),(218,-13,8,-13,4,-3,-8),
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
    (121,-22,2,7),(140,-24,6,23),(149,-19,2,13),(159,0,-4,-21),
    (168,9,-4,-24),(186,-8,-3,-8),(204,-9,-6,-10),(218,-4,-6,-9),(228,1,-3,1),
    (239,-23,-10,16),(249,-13,-4,12),(269,3,1,-2),(293,-11,1,0),(306,-9,0,0)])
chest+=np.c_[1.1*tremor(.4),.72*tremor(2),.5*tremor(3)]
reparent('spine',chest*.54);reparent('chest',chest*.46)
look=curve([(53,0,0,0),(63,7,0,1),(78,-25,1,-7),(112,-23,0,-7),(125,3,0,-14),
    (142,6,0,-31),(160,-10,1,25),(178,-7,1,18),(202,1,1,-25),(221,-1,1,-11),
    (239,-8,0,-3),(264,-1,0,-4),(306,-4,1,1)])
look+=np.c_[1.75*tremor(1.3),1.2*tremor(3.5),tremor(2.8)]
reparent('neck',look*.5);reparent('head',look*.5)
for b in ('stele','crown','apron_01','apron_02'):reparent(b)
rockR=facing('stele')@D
rockP=mv(facing('stele'),P)+m['stele'][:,:3,3]
stowed=np.array(mount['stowed_local_cm'])
grip0=rockP+mv(rockR,stowed[-1]-[0,0,40])
grip=curve([(205,-143,-65,206),(215,-178,-87,210),(224,-199,-91,244),(230,-209,-99,278),
 (235,-226,-95,314),(241,-246,-75,349),(250,-234,-43,329),(264,-198,-79,238),
 (279,-196,-103,162),(292,-178,-89,166),(306,-182,-88,166)])
grip=mix(grip0,grip,ease(205,215))
shaft=unit(mix(rockR[:,:,2],curve([(205,-.1,0,1),(221,.28,.58,.7),(232,.03,.20,.9),
    (241,-.36,.12,.84),(251,-.45,.4,.35),(268,-.47,.62,-.43),(285,-.38,.35,-.82),(306,-.38,.32,-.82)]),ease(205,217)))
eye=rockP+mv(rockR,mount['eye'])
pull=grip+40.*shaft-eye
maximum=sum(mount['pitch_cm'])-.12
grip[:236]-=unit(pull[:236])*np.maximum(0.,norm(pull[:236])-maximum)[:,None]
u=-unit(np.cross(shaft,np.tile([.03,-1,.15],(n,1))))
# Align the captured V18 grip axis to the rod. A fixed roll seats the palm on the outside.
gripR=np.stack([u,np.cross(shaft,u),shaft],axis=2)
handR=gripR[:,:,[0,2,1]]*np.array([1,1,-1])
handR=handR@hands['right'].T
gripW=grip+mv(handR,a['hand_r']-hands['right_center'])
for side,sign in [('l',1),('r',-1)]:
    clav,hi,lo,hand=[p+'_'+side for p in ('clavicle','upperarm','lowerarm','hand')]
    clavicle=curve([(53,0,0,0),(64,0,1,-4),(80,-2,-8,29),(110,-3,-9,28),(131,-3,1,16),
        (144,-4,9,14),(161,0,2,-1),(180,1,-3,6),(201,-1,4,17),(229,3,6,11),
        (240,-2,16,14),(275,2,-8,18),(306,2,-9,16)])
    clavicle[:,1]+=1.5*tremor(sign*1.6)
    reparent(clav,clavicle*[1,-sign,sign]);reparent(hi)
    S=loc(hi)
    if side=='l':
        rel=curve([(53,-18,-148,-8),(63,62,-137,-33),(77,152,-28,42),(93,163,-17,47),
            (112,158,-22,39),(125,150,4,32),(142,94,34,111),(150,73,-19,147),
            (155,47,-117,119),(158,25,-156,65),(162,-29,-158,0),(170,-72,-97,-63),
            (184,35,-99,-90),(205,93,-106,-47),(231,118,-72,11),(244,112,-19,-28),
            (262,75,-117,-34),(286,68,-92,-81),(306,71,-94,-77)])
        target=S+rel
        hint=curve([(53,1,0,-.25),(78,0,.72,-1),(117,0,.72,-1),(139,1,-.18,-.3),
            (158,1,0,-.37),(171,1,-.2,-.1),(205,1,0,-.4),(306,1,.3,-.35)])
        shaftHint=curve([(53,.1,-.3,1),(82,0,-.1,1),(116,0,.04,1),(140,.1,.93,.35),(149,.06,1,0),
             (154,0,.36,1),(159,-.2,-.32,1),(168,0,-.36,1),(184,-.6,0,.7),(306,-.7,0,.7)])
    else:
        rel=curve([(53,16,-146,-40),(63,-50,-133,-56),(78,-153,-35,40),(93,-166,-19,53),
           (110,-163,-20,37),(128,-84,-134,16),(143,-43,-153,32),(158,-132,-56,-9),
           (172,-139,5,-16),(185,-114,-48,23),(196,-91,-76,42),(205,-76,-60,65)])
        target=mix(S+rel,gripW,ease(187,205))
        hint=curve([(53,-1,0,-.2),(77,0,.7,-1),(116,0,.8,-1),(145,-1,.2,-.5),
            (174,-.6,.5,-.7),(202,-.6,.37,-1.),(226,-.4,.8,-.9),(243,-.4,.7,-1.),(272,-1,.5,-.34),(306,-1,.52,-.26)])
        shaftHint=curve([(53,0,-.3,1),(78,0,0,1),(118,.1,-.2,1),(148,.35,.2,1),(184,0,.12,1),(204,0,.15,1)])
    target[:,2]+=2.7*tremor(sign*.91)
    elbow,w,U,V=two(S,target,hint,hi,lo,hand)
    palm=a['middle_01_'+side]-a[hand]
    key='right' if sign<0 else 'left'
    H=triad(w-elbow,shaftHint)@triad(palm,hands[key][:,1]).T
    if side=='r':H=interp(H,handR,ease(188,205))
    # Align forearm skin with its wrist; retain the elbow's bend plane.
    V=interp(V,aim(mv(H,a[hand]-a[lo]),w-elbow)@H,np.full(n,.83))
    onset(hi,U,S,69);onset(lo,V,elbow,69);onset(hand,H,w,69)
    if side=='r':grip=mix(grip0,loc(hand)+mv(facing(hand),hands['right_center']-a[hand]),ease(204,205))
    for i,key_l in enumerate(hands['keys'].tolist()):
        name=key_l[:-1]+side
        parent=bind[name][0]
        phase=i%3*.36+i//3*.12
        amount=(((1.-ease(53+phase,61+phase))+.26*ease(113,133)*(1-ease(145,158))+
                 ease(196+phase,204+phase)) if side=='r' else (1.-ease(155+phase,160+phase)+.27*ease(178,197)))
        r0=(np.linalg.inv(pose[parent][k])@pose[name][k])[:,:3,:3]
        op=np.tile(np.eye(3),(n,1,1))
        m[name]=m[parent]@put(interp(op,r0,amount),a[name],np.broadcast_to(a[name],(n,3)))
for b in ['grip_l','grip_r']+[f'chain_0{i}' for i in range(1,6)]:reparent(b)
for b in names:m[b][:54]=pose[b][:54]
# Match the original rigid haft at transfer. Once released the prop branches
# from this world pose, with one turn in flight and a fixed example target.
axe=m['grip_r'].copy()
axe[53:]=m['hand_l'][53:]@np.linalg.inv(m['hand_l'][53])@axe[53]
center=mv(axe[:,:3,:3],a['grip_r'])+axe[:,:3,3]
rr=axe[:,:3,:3]
flight=np.clip((F-release)/60.,0.,.47)
aimPoint=np.array([0.,-750.,115.])
T=.47
endRot=np.array([[0.,0.,-1.],[0.,-1.,0.],[-1.,0.,0.]])@rest.T
delta=R.from_matrix(endRot@rr[release].T).as_rotvec()
rr[release:]=R.from_rotvec(np.outer(flight[release:]/T,delta)).as_matrix()@R.from_rotvec(np.outer(flight[release:]/T,[2*np.pi,0,0])).as_matrix()@rr[release]
target=aimPoint-endRot@rest@np.array([61.,108.,0.])
center[release:]=mix(np.broadcast_to(center[release].copy(),(n,3)),np.broadcast_to(target,(n,3)),flight/T)[release:]
center[:,2]+=490.*flight*(T-flight)
stoneP,stoneR,links=tether(rockP,rockR,grip,gripR,mount,tear,grab)
from bonds import swing
frames=np.stack([m[b] for b in names],1)
swing(frames,bind)
np.savez_compressed(base/'Change.npz',poses=frames,stoneP=stoneP,stoneR=stoneR,
  gripP=grip,gripR=gripR,axeP=center,axeR=rr,links=links)
print('Authored transition, frames',n,'grab',grab,'tear',tear)
