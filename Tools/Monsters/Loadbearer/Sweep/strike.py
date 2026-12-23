"""A pressure step, trunk-led outstroke, heavy braking and a dragging return at 60 Hz."""
from pathlib import Path
import json,sys
import numpy as np
from scipy.interpolate import CubicSpline
from scipy.spatial.transform import Rotation as Rot
from scipy.ndimage import gaussian_filter1d
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from Drag.arms import a,spec,names,fit,out,unit,norm,mv,dot,aim,spin,rot,put,position,direction,interp,ground,extent,right,smooth,angle
from Axe.wield import Wield
from Drag.arms import S

n=157
f=np.arange(n);t=f/60.
idle=np.load(out/'Idle.npy')[0]
base={k:idle[i] for i,k in enumerate(names)}
m={k:np.repeat(v[None],n,axis=0) for k,v in base.items()}
def curve(keys):
    return CubicSpline([p[0] for p in keys],[p[1:] for p in keys],bc_type='clamped')(f)
def shift(k,angles):
    p=spec[k][0]
    parent=m[p]@np.linalg.inv(base[p])
    q=parent@base[k]
    m[k]=put(rot(angles)@q[:,:3,:3],a[k],mv(q[:,:3,:3],a[k])+q[:,:3,3])
def carry(k):
    p=spec[k][0];m[k]=m[p]@np.linalg.inv(base[p])@base[k]
def ik(upper,lower,end,target,orientation,pole):
    start=position(m,upper);u=a[lower]-a[upper];v=a[end]-a[lower]
    d=unit(target-start)
    leg=norm(u)+norm(v)
    dist=np.minimum(norm(target-start),leg-.35)
    polevec=unit(pole-d*dot(d,pole)[:,None])
    x=(norm(u)**2+dist**2-norm(v)**2)/(2*dist)
    joint=start+x[:,None]*d+np.sqrt(np.maximum(.001,norm(u)**2-x*x))[:,None]*polevec
    actual=start+d*dist[:,None]
    m[upper]=put(aim(base[upper][:3,:3]@u,joint-start)@base[upper][:3,:3],a[upper],start)
    m[lower]=put(aim(base[lower][:3,:3]@v,actual-joint)@base[lower][:3,:3],a[lower],joint)
    m[end]=put(orientation,a[end],actual)
def p0(k):return base[k][:3,:3]@a[k]+base[k][:3,3]
def pole0(high,mid,end):
    d=unit(p0(end)-p0(high));p=p0(mid)-p0(high)
    return unit(p-d*dot(p,d))
# X points toward the free arm. Negative Y is forward. Feet stay planted while the hips load.
pel=curve([(0,0,0,0,0,0,0),(11,-4,4,-6,1,-1,-6),(26,-13,10,-18,3,-4,-17),
    (37,-14,8,-22,4,-5,-20),(45,-9,3,-19,3,-3,-16),
    (54,1,-9,-12,0,1,4),(63,13,-16,-15,2,5,23),(72,17,-18,-23,5,7,32),
    (82,15,-14,-27,7,6,30),(97,8,-8,-18,4,3,19),(113,0,0,-11,2,-1,4),
    (132,-6,3,-6,0,-2,-5),(146,-2,1,-3,1,-1,-2),(156,0,0,0,0,0,0)])
m['pelvis']=put(rot(pel[:,3:])@base['pelvis'][:3,:3],a['pelvis'],p0('pelvis')+pel[:,:3])
# Waist reverses first. Shoulder line trails it, then overtakes through the strike.
trunk=curve([(0,0,0,0),(15,1,-1,-4),(34,-3,-5,-18),(44,-5,-5,-22),
    (52,-4,-4,-19),(60,-2,-1,-4),(68,1,3,15),(76,4,4,28),(85,5,4,32),
    (96,4,1,23),(111,-2,-1,6),(129,-1,0,-3),(142,1,1,-2),(156,0,0,0)])
shift('spine',trunk*.56);shift('chest',trunk*.44)
head=curve([(0,0,0,0),(17,-7,3,10),(39,-9,5,31),(49,-10,5,28),(60,-7,0,-4),
    (73,-6,-4,-34),(86,1,-4,-39),(104,0,-3,-23),(124,-5,1,0),(142,2,0,2),(156,0,0,0)])
shift('neck',head*.48);shift('head',head*.52)
carry('stele');carry('crown')
shoulder=curve([(0,0,0,0),(23,1,6,-6),(42,0,12,-8),(51,0,14,-11),
    (60,0,9,-2),(70,1,-4,12),(80,2,-8,14),(96,1,-2,11),(117,0,6,3),(135,0,3,-4),(156,0,0,0)])
shift('clavicle_r',shoulder);shift('clavicle_l',shoulder*[-.7,1,.5])
for s in ['l','r']:
    hi,low,foot,ball=[k+'_'+s for k in ('thigh','calf','foot','ball')]
    # Toe pivot on the trailing foot eases hip rotation without sliding either foot.
    carry(hi)
    roll=curve([(0,0,0,0),(39,0,0,0),(55,3,0,4),(72,10,0,13),(83,7,0,12),(111,0,0,0),(156,0,0,0)]) if s=='l' else np.zeros((n,3))
    R=rot(roll)
    target=p0(ball)+mv(R,p0(foot)-p0(ball))
    target[:,2]+=roll[:,0]*.071
    knee=mv(rot(pel[:,3:]*[0,.16,.45]),pole0(hi,low,foot))
    ik(hi,low,foot,target,R@base[foot][:3,:3],knee)
    carry(ball)
# The bracing palm loads the floor, pulls out of the blade lane and plants during braking.
brace=curve([(0,0,0,0),(20,0,0,0),(34,3,6,13),(43,21,23,32),(57,59,60,56),
    (70,67,88,67),(81,55,89,55),(94,37,53,44),(109,21,41,26),
    (123,13,37,15),(132,8,34,4),(139,4,19,0),(151,0,0,0),(156,0,0,0)])
left=curve([(0,0,0,0),(25,0,0,0),(42,-13,8,4),(66,-16,13,-20),(83,-16,5,-26),(98,-11,8,-13),(114,0,0,0),(156,0,0,0)])
carry('upperarm_l')
pole=pole0('upperarm_l','lowerarm_l','hand_l')
ik('upperarm_l','lowerarm_l','hand_l',p0('hand_l')+brace,rot(left)@base['hand_l'][:3,:3],
   mv(rot(trunk*[0,0,.6]),pole))
# Unload the left wrist while lifted; preserve all three planted contacts before lift and after landing.
active=smooth((brace[:,2]-5.)/24.)
leftR=direction(m,'hand_l')
neutral=aim(mv(leftR,a['middle_01_l']-a['hand_l']),position(m,'hand_l')-position(m,'lowerarm_l'))@leftR
m['hand_l']=put(interp(leftR,neutral,.75*active),a['hand_l'],position(m,'hand_l'))
for k in names:
    if k.endswith('_l') and k.split('_')[0] in ['thumb','index','middle','ring','pinky','grip']:
        flex=np.array([.17,.08,0]) if k.startswith('thumb') else np.array([.22,0,0])
        shift(k,brace[:,2,None]*flex if not k.startswith('grip') else np.zeros((n,3)))
# One 300-degree unwrapped shaft journey, fast through the middle and slow into the catch.
# The weapon starts on the actual V4 idle hold and returns to the same point.
g0=p0('grip_r')
G=curve([(0,*g0),(10,*(g0+[-6,7,0])),(23,-196,80,86),(36,-218,86,129),(46,-232,55,161),
    (53,-203,-7,144),(58,-180,-66,133),(63,-126,-124,108),(67,-64,-155,92),
    (72,28,-176,85),(78,93,-166,70),(86,111,-151,69),(95,77,-155,74),
    (108,-23,-162,83),(119,-137,-124,98),(131,-207,-31,104),
    (141,-186,24,82),(149,*(g0+[-6,2,0])),(156,*g0)])
angles=curve([(0,-172,12,61),(10,-175,13,63),(24,-160,2,54),(36,-140,-13,31),
    (47,-120,-26,16),(53,-105,-24,11),(59,-65,-18,9),(64,-6,-12,7),
    (68,42,-8,6),(73,80,-3,0),(80,100,2,-6),(86,104,4,-7),
    (96,94,0,-12),(106,48,-3,-8),(119,-37,-15,7),(132,-120,-9,34),
    (144,-163,8,58),(150,-171,12,62),(156,-172,12,61)])
R=ground(*angles.T)
R=interp(R,np.broadcast_to(base['grip_r'][:3,:3],R.shape),np.maximum(smooth((9-f)/9),smooth((f-147)/9)))
G[:,2]=np.maximum(G[:,2],extent(R)-.28+3.*smooth((f-10)/10)*smooth((148-f)/10))
carry('upperarm_r')
# Protect the wrist by limiting extension along the haft; the transverse component supplies reach.
axis=mv(R,S)
proj=dot(axis,G-position(m,'upperarm_r'))
limit=np.logaddexp(0.,(proj-90.)/2.5)*2.5
G-=axis*limit[:,None]
G[:,2]=np.maximum(G[:,2],extent(R)-.28)
reach=right(m,G,R,False,wide=True)
for k in fit['keys']:carry(k)
m['grip_r']=put(R,a['grip_r'],G)
# Cloth drive and hanging links respond after the ribcage. Physical lower hems use their own proxy.
hem=curve([(0,0,0,0),(26,-3,-3,9),(49,-8,-6,6),(67,-13,-10,-25),(79,-11,-7,-33),
    (96,-8,7,5),(115,-3,6,21),(131,-2,-3,1),(146,-1,-1,-4),(156,0,0,0)])
# As knees close, fold the bottom out from the shins. The two bones are the animated cloth rest shape.
low=hem*.54;high=hem*.46
high[:,0]-=np.clip(-pel[:,2],0,30)*.62
low[:,0]-=np.clip(-pel[:,2],0,30)*1.15+12.*np.exp(-((f-112)/14.)**2)
shift('apron_01',high);shift('apron_02',low)
for j in range(1,6):
    k='chain_0'+str(j)
    parent=spec[k][0];src=position(m,parent)
    start=src+mv(direction(m,parent),a[k]-a[parent])
    angles=curve([(0,0,0,0),(24,0,0,0),(48,-8,9,3),(62,-18,14,6),(77,-25,-9,14),
        (94,15,-13,10),(111,24,3,-8),(126,-9,3,-3),(142,4,1,0),(156,0,0,0)])
    q=rot(angles*(.52+.11*j))@base[k][:3,:3]
    end=mv(q,np.array(spec[k][2])-a[k])
    direction2=end.copy()
    direction2[:,2]=np.maximum(direction2[:,2],(6 if j==5 else 10)-start[:,2])
    magnitude=np.sqrt(np.maximum(0,norm(end)**2-direction2[:,2]**2))
    direction2[:,:2]=unit(direction2[:,:2])*magnitude[:,None]
    m[k]=put(aim(end,direction2)@q,a[k],start)
# Interpolate only local rotations at the seam. All translations are inherited from the bind skeleton.
fade=np.maximum(smooth((14-f)/14),smooth((f-138)/18))
raw={k:v.copy() for k,v in m.items()}
done=set()
def join(k):
    if k in done:return
    parent=spec[k][0]
    if parent:
        join(parent)
        local=np.linalg.inv(raw[parent])@raw[k]
        goal=np.linalg.inv(base[parent])@base[k]
        R=interp(local[:,:3,:3],np.broadcast_to(goal[:3,:3],(n,3,3)),fade)
        p=(mv(local[:,:3,:3],a[k])+local[:,:3,3])*(1-fade[:,None])+(goal[:3,:3]@a[k]+goal[:3,3])*fade[:,None]
        m[k]=m[parent]@put(R,a[k],p)
    done.add(k)
for k in names:join(k)
poses=np.stack([m[k] for k in names],1)
print('upper reach delta',reach,'wrists',angle(position(m,'hand_r')-position(m,'lowerarm_r'),position(m,'middle_01_r')-position(m,'hand_r')).max())
np.save(out/'Slash.npy',poses)
axe=Wield(out,spec,a)
axe.trajectory(poses,first=52,last=76)
(out.parent/'Receipts/motion.json').write_text(json.dumps({'Slash':dict(frames=n,seconds=t[-1],first=52,last=76)},indent=2))
