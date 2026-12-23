"""Loadbearer transverse strike. Torso and humerus drive the swing. No world-space axe targets."""
from pathlib import Path
import numpy as np, json, sys
from scipy.spatial.transform import Rotation as Rot
from scipy.interpolate import CubicSpline
from scipy.optimize import least_squares
from scipy.sparse import eye,kron,vstack
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from Drag.arms import a,spec,names,fit,out,unit,norm,mv,dot,aim,spin,rot,put,position,direction,interp,ground,extent,smooth,angle,S,C,W,U,L,axe
from Axe.wield import Wield

F=np.arange(157)
n=len(F)
base=dict(zip(names,np.load(out/'Idle.npy')[0]))
m={k:np.broadcast_to(v,(n,4,4)).copy() for k,v in base.items()}
def curve(keys):
    return CubicSpline([p[0] for p in keys],[p[1:] for p in keys],bc_type='clamped')(F)
def p0(k):return base[k][:3,:3]@a[k]+base[k][:3,3]
def carry(k):
    p=spec[k][0]
    m[k]=m[p]@np.linalg.inv(base[p])@base[k]
def shift(k,angles):
    carry(k)
    m[k]=put(rot(angles)@direction(m,k),a[k],position(m,k))
def orient(yaw,elevation):
    y,e=np.radians(yaw),np.radians(elevation)
    return np.stack((np.sin(y)*np.cos(e),-np.cos(y)*np.cos(e),np.sin(e)),axis=-1)
def tr(r):return r.swapaxes(-1,-2)
def twist(axis,x,y):return np.arctan2(dot(np.cross(x,y),axis),dot(x,y))
def ik(hi,lo,hand,target,R,pole):
    carry(hi)
    origin=position(m,hi)
    d=unit(target-origin);la=norm(a[lo]-a[hi]);lb=norm(a[hand]-a[lo])
    length=np.clip(norm(target-origin),abs(la-lb)+.5,la+lb-.5)
    pole=unit(pole-d*dot(d,pole)[:,None])
    proj=(la*la+length**2-lb*lb)/(2*length)
    j=origin+proj[:,None]*d+np.sqrt(la*la-proj**2)[:,None]*pole
    h=origin+length[:,None]*d
    m[hi]=put(aim(p0(lo)-p0(hi),j-origin)@base[hi][:3,:3],a[hi],origin)
    m[lo]=put(aim(p0(hand)-p0(lo),h-j)@base[lo][:3,:3],a[lo],j)
    m[hand]=put(R,a[hand],h)

def foundation():
    # Shift pressure toward the trail foot, push through it, transfer forward, catch with the lead leg.
    hip=curve([(0,0,0,0,0,0,0),(11,-1,2,-3,1,-.6,-4),(26,-8,9,-14,3,-2,-16),
        (36,-12,12,-20,4,-3,-22),(43,-13,8,-18,3,-3,-18),
        (50,-10,6,-8,0,-1,0),(59,0,4,-4,1,2,18),(69,11,-10,-10,2,3,29),
        (80,15,-19,-18,5,4,34),(91,13,-15,-22,5,4,31),(106,7,-8,-13,2,1,14),
        (124,-4,-1,-7,-1,-1,0),(140,-4,1,-6,1,-1,-3),(156,0,0,0,0,0,0)])
    m['pelvis']=put(rot(hip[:,3:])@base['pelvis'][:3,:3],a['pelvis'],p0('pelvis')+hip[:,:3])
    # Thoracic rotation lags the belt as the weapon is lifted; release the stored torsion into contact.
    body=curve([(0,0,0,0),(18,0,-1,-5),(36,-1,-2,-14),(44,-2,-3,-20),
        (49,-4,-3,-18),(58,-4,-2,-2),(68,-3,0,12),(78,0,2,22),(87,2,3,24),
        (101,1,2,19),(115,-1,-1,6),(130,0,0,-5),(143,1,0,-2),(156,0,0,0)])
    shift('spine',body*.52);shift('chest',body*.48)
    gaze=curve([(0,0,0,0),(23,-6,0,14),(41,-10,3,30),(52,-10,4,23),(65,-8,-1,-10),
        (80,-4,-2,-14),(88,-3,-3,-18),(102,-1,-2,-19),(130,-3,1,2),(156,0,0,0)])
    shift('neck',gaze*.44);shift('head',gaze*.56)
    carry('stele');carry('crown')
    shoulder=curve([(0,0,0,0),(29,1,9,-4),(42,0,14,-5),(50,0,14,-7),
        (57,1,12,-4),(65,2,9,4),(75,2,4,10),(85,1,0,9),(102,0,3,6),(125,0,7,0),(145,0,2,-2),(156,0,0,0)])
    shift('clavicle_r',shoulder);shift('clavicle_l',shoulder*[-.45,.45,.8])
    carry('upperarm_r')
    for s in ['r','l']:
        hi,lo,end,toe=[k+'_'+s for k in ('thigh','calf','foot','ball')]
        piv=curve([(0,0,0,0),(36,0,0,0),(50,5,0,5),(64,13,0,14),(79,10,0,18),(101,2,0,6),(114,0,0,0),(156,0,0,0)]) if s=='l' else np.zeros((n,3))
        footR=rot(piv)
        target=p0(toe)+mv(footR,p0(end)-p0(toe))
        target[:,2]+=piv[:,0]*.072
        ik(hi,lo,end,target,footR@base[end][:3,:3],mv(rot(hip[:,3:]*[0,.1,.48]),p0(lo)-p0(hi)))
        carry(toe)
    # Two planted intervals joined to an explicit airborne counter-swing.
    # Project the idle elbow normal, not the elbow position, onto the bend plane.
    start=position(m,'clavicle_l')+mv(direction(m,'clavicle_l'),a['upperarm_l']-a['clavicle_l'])
    load=smooth((F-12)/19)*smooth((150-F)/28)
    h,l,b='upperarm_l','lowerarm_l','hand_l'
    dp=unit(p0(b)-p0(h))
    pole=p0(l)-p0(h)
    anchored=unit(pole-dp*dot(dp,pole))
    guide=curve([(0,103,-47,-14,-54),(15,85,-42,6,-49),(31,62,-27,29,-41),
        (44,66,-21,35,-43),(55,93,-19,44,-46),(65,123,-21,59,-48),
        (75,145,-25,72,-51),(88,155,-29,80,-43),(104,143,-25,62,-46),
        (118,125,-32,32,-48),(133,115,-39,3,-49),(146,106,-45,-9,-53),(156,103,-47,-14,-54)])
    reach=orient(guide[:,0],guide[:,1]);fore=orient(guide[:,2],guide[:,3])
    # The arm tracks the ribcage, with a clear gap from the nose and the path of the handle.
    target=start+norm(a[l]-a[h])*reach+norm(a[b]-a[l])*fore
    target[:,2]=np.maximum(target[:,2],63.)
    target=p0(b)+load[:,None]*(target-p0(b))
    orientArm=aim(p0(b)-p0(l),fore)@base[b][:3,:3]
    leftrot=interp(np.broadcast_to(base[b][:3,:3],orientArm.shape),orientArm,load)
    pole=unit(anchored*(1-load[:,None])+reach*load[:,None])
    ik(h,l,b,target,leftrot,pole)
    # Keep the humerus aligned with the actual elbow hinge. FK alignment leaves both the wrist
    # target and arm lengths unchanged. Preserve the exact grounded V4 orientation at the two ends.
    up=unit(position(m,l)-position(m,h))
    lower=unit(position(m,b)-position(m,l))
    axis=unit(np.cross(up,lower))
    bindNormal=unit(np.cross(a[l]-a[h],a[b]-a[l]))
    upper=direction(m,h)
    correction=twist(up,mv(upper,bindNormal),axis)*.94
    m[h]=put(spin(up,correction)@upper,a[h],position(m,h))
    for k in names:
        if k.endswith('_l') and k.split('_')[0] in ('thumb','index','middle','ring','pinky','grip'):
            flex=np.array([11.,5.,0]) if k.startswith('thumb') else np.array([14.,0,0])
            shift(k,load[:,None]*flex if not k.startswith('grip') else np.zeros((n,3)))
    return hip

def desired():
    # Upper arm azimuth, elevation; forearm azimuth, elevation; blade azimuth, pitch and bank.
    return curve([
        (0,-161,8,-69,-51,-172,-11,61),(12,-167,3,-79,-46,-175,-9,56),
        (27,-173,-5,-96,-30,-173,-3,39),(40,-168,-9,-95,-19,-165,1,22),
        (48,-155,-12,-85,-18,-151,3,10),(53,-133,-15,-66,-21,-134,4,4),
        (58,-96,-19,-38,-23,-108,4,1),(63,-54,-23,4,-22,-65,3,0),
        (67,-27,-24,47,-23,-23,2,-1),(71,-7,-25,85,-22,22,1,0),
        (76,15,-24,114,-20,54,0,3),(83,32,-24,125,-22,74,1,6),
        (91,39,-26,124,-24,78,1,9),(102,23,-28,105,-25,51,4,13),
        (117,-38,-25,41,-30,-24,8,20),(132,-114,-15,-27,-33,-107,4,32),
        (145,-150,-2,-62,-45,-158,-7,54),(156,-161,8,-69,-51,-172,-11,61)])

u0=unit(L-U);v0=unit(W-L);N0=unit(np.cross(u0,v0));h0=unit(C-W)
palm=unit(a['middle_01_r']-W)
def basis(vec,N):
    return np.stack((vec,np.cross(N,vec),N),axis=-1)
s0=-S
def attachBasis(shaft,fore):
    cross=unit(np.cross(shaft,fore))
    return np.stack([shaft,np.cross(cross,shaft),cross],axis=-1)
gripBasis=attachBasis(s0,v0)
def pose(q):
    u=orient(q[:,0],q[:,1])
    v=orient(q[:,2],q[:,3])
    shaft=orient(q[:,4],q[:,5])
    shoulder=position(m,'upperarm_r')
    elbow=shoulder+u*norm(L-U)
    wrist=elbow+v*norm(W-L)
    hand=spin(shaft,np.radians(q[:,6]))@attachBasis(shaft,v)@gripBasis.T
    center=wrist+mv(hand,C-W)
    tip=center+shaft*109
    N=unit(np.cross(u,v))
    upper=basis(u,N)@basis(u0,N0).T
    lower=basis(v,N)@basis(v0,N0).T
    return u,v,shaft,elbow,wrist,hand,center,tip,N,upper,lower

def report(q):
    u,v,s,e,w,h,g,t,N,R,T=pose(q)
    cl=direction(m,'clavicle_r')
    upperrot=np.degrees(Rot.from_matrix(R@tr(cl)).magnitude())
    upperroll=np.degrees(twist(u,mv(aim(mv(cl,u0),u)@cl,N0),N))
    pronation=np.degrees(twist(v,N,mv(aim(mv(h,v0),v)@h,N0)))
    print('t  grip_xyz  tip_xyz  upperrot upperroll pronation elbow_flex dev wrist_bend')
    for j in range(0,n,6):
        print(j,*(np.r_[g[j],t[j],upperrot[j],upperroll[j],pronation[j],angle(u[j],v[j]),angle(v[j],s[j])-90,angle(v[j],h[j]@palm)].round().astype(int)))
if __name__=='__main__':
    foundation()
    report(np.c_[desired()[:,:6],np.full(n,18.)])
