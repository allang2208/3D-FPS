"""Regrip before solving the two limb segments. All distances in cm, 60 Hz."""
import sys,json,math
import numpy as np
from pathlib import Path
from scipy.ndimage import gaussian_filter1d
from scipy.sparse import eye,diags,kron,vstack
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation as Rot
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import SweepV6.drive as drive
from Drag.arms import extent
from SweepV6.drive import (m,base,curve,a,spec,names,mv,tr,norm,unit,aim,angle,dot,spin,smooth,rot,put,
                        position,direction,p0,carry,shift,ik,orient,basis,attachBasis,twist,out,fit,interp,
                        u0,v0,N0,L,U,W,S,palm,axe)
F=drive.F=np.arange(193);n=drive.n=len(F)
m.update({name:np.repeat(t[None],n,axis=0) for name,t in base.items()})
# All grasp poses refer to the hand's own local landmark frame.
swap=np.load(out/'turn.npz')
heavy=len(swap['centers'])==35
if heavy:
    import power
    exchange=np.minimum(np.clip(F-6,0,34),np.clip(181-F,0,34))
else:
    exchange=np.minimum(np.clip(F-10,0,24),np.clip(173-F,0,24))
offset=swap['centers'][exchange]
tool=swap['matrices'][exchange]
flex=swap['digits'][exchange]
b0=attachBasis(S,v0)
def pulse(i,j,k,l):return smooth((F-i)/(j-i))*smooth((l-F)/(l-k))
def setup(tracks=None):
    style=tracks if tracks is not None else (power if heavy else None)
    hip=curve([(0,0,0,0,0,0,0),(10,2,0,-5,1,1,-3),(24,4,5,-1,-1,1,-7),
        (39,-1,6,-8,2,-2,-10),(60,-8,9,2,-4,-4,-9),(76,-7,11,5,-5,-4,-5),
        (83,-4,3,3,-3,-1,3),(91,1,-7,-6,1,1,15),(98,9,-13,-15,3,1,24),
        (104,9,-13,-16,4,1,24),(120,1,-9,-11,3,1,16),(132,-4,-4,-10,2,-1,4),
        (150,-6,6,-3,0,-3,-9),(167,1,3,-1,-1,0,-6),(181,2,1,-6,1,1,-2),(192,0,0,0,0,0,0)])
    if style:hip=style.hip
    m['pelvis']=put(rot(hip[:,3:])@base['pelvis'][:3,:3],a['pelvis'],p0('pelvis')+hip[:,:3])
    trunk=curve([(0,0,0,0),(15,2,1,-4),(30,-2,-2,-7),(40,-1,-3,-11),(57,-14,4,-10),
        (73,-21,7,1),(82,-20,6,3),(88,-12,4,4),(94,-4,0,7),(99,2,-1,10),
        (104,3,-1,9),(122,2,-2,7),(137,-1,1,-6),(150,-6,-2,-14),(175,1,-2,-4),(192,0,0,0)])
    if style:trunk=style.torso
    shift('spine',trunk*.51);shift('chest',trunk*.49)
    carry('stele');carry('crown')
    head=curve([(0,0,0,0),(18,2,0,-11),(39,-5,1,10),(71,14,-6,12),(85,9,-2,3),
        (100,-7,1,-14),(116,-10,2,-12),(147,-1,1,11),(166,2,2,-6),(192,0,0,0)])
    if style:head=style.head
    shift('neck',head*.47);shift('head',head*.53)
    scapula=curve([(0,0,0,0),(22,2,7,-4),(38,2,8,-3),(56,-4,26,3),(76,-7,41,12),
        (85,-6,39,14),(92,-4,24,17),(98,0,13,14),(109,0,11,13),(125,1,7,9),
        (143,4,13,-2),(157,1,10,-6),(175,0,3,-2),(192,0,0,0)])
    if style:scapula=style.shoulder
    shift('clavicle_r',scapula);shift('clavicle_l',scapula*[0.,.12,.25])
    carry('upperarm_r')
    for side in ['r','l']:
        high,low,foot,toe=[s+'_'+side for s in ('thigh','calf','foot','ball')]
        leg=curve([(0,0,0,0),(75,0,0,0),(93,9,0,9),(101,13,0,13),(128,0,0,0),(192,0,0,0)]) if side=='l' else np.zeros((n,3))
        if style and side=='l':leg=style.heel
        if tracks and side=='r':leg=tracks.lead_foot
        R=rot(leg)
        ankle=p0(toe)+mv(R,p0(foot)-p0(toe))
        ankle[:,2]+=leg[:,0]*.078
        if tracks and side=='r':ankle+=tracks.step
        ik(high,low,foot,ankle,R@base[foot][:3,:3],mv(rot(hip[:,3:]*[0,.14,.5]),p0(low)-p0(high)))
        carry(toe)
    # The chain arm braces during the change of grip, peels away on the lift, then catches the fall.
    reach=curve([(0,0,0,0),(17,2,5,1),(35,1,9,0),(49,12,19,24),(70,62,63,68),
        (83,75,71,59),(91,65,49,32),(98,42,-3,4),(102,39,-9,0),(116,38,-8,0),
        (131,19,6,14),(148,5,11,4),(165,0,7,0),(192,0,0,0)])
    if style:reach=style.brace
    ik('upperarm_l','lowerarm_l','hand_l',p0('hand_l')+reach,
       np.broadcast_to(base['hand_l'][:3,:3],(n,3,3)),np.array([.9,.65,.06]))
    low=unit(position(m,'hand_l')-position(m,'lowerarm_l'))
    up=unit(position(m,'lowerarm_l')-position(m,'upperarm_l'))
    limb=direction(m,'upperarm_l')
    normal=unit(np.cross(a['lowerarm_l']-a['upperarm_l'],a['hand_l']-a['lowerarm_l']))
    turn=twist(up,mv(limb,normal),unit(np.cross(up,low)))
    m['upperarm_l']=put(spin(up,.82*turn)@limb,a['upperarm_l'],position(m,'upperarm_l'))
    hand=direction(m,'hand_l')
    free=smooth(reach[:,2]/32)
    m['hand_l']=put(interp(hand,aim(mv(hand,a['middle_01_l']-a['hand_l']),low)@hand,.8*free),
                    a['hand_l'],position(m,'hand_l'))
    for k in names:
        if k.endswith('_l') and k.startswith(('thumb','index','middle','ring','pinky','grip')):
            shift(k,free[:,None]*([0.,0,0] if k.startswith('grip') else [11.,0.,0.]))
    return hip

def guides():
    if heavy:return power.guide
    # Upper and forearm azimuth/elevation, positive grip azimuth/pitch and palm roll.
    return curve([
        (0,-161,8,-69,-51,8,12,18),(9,-153,5,-72,-52,6,12,18),
        (17,-135,4,-74,-38,-3,12,18),(27,-121,0,-65,-31,-2,18,16),
        (36,-115,-11,-53,-33,-7,24,16),(45,-111,-22,-41,-24,-7,39,16),
        (56,-98,-23,-26,9,0,70,16),(67,-75,1,-11,43,0,112,16),
        (76,-64,17,11,54,4,138,17),(82,-64,17,20,52,4,142,18),
        (88,-64,7,17,28,8,116,17),(93,-56,-15,15,-17,13,57,19),
        (98,-50,-27,17,-41,15,8,19),(101,-55,-26,18,-42,15,8,19),
        (108,-64,-21,17,-42,15,10,19),(119,-81,-18,13,-40,4,21,21),
        (130,-96,-20,-9,-25,-11,38,19),(143,-107,-12,-46,-23,-12,33,16),
        (152,-121,-4,-66,-30,-3,17,17),(161,-131,4,-73,-35,-1,13,18),
        (174,-151,3,-72,-47,5,13,18),(184,-160,6,-70,-53,9,12,18),(192,-161,8,-69,-51,8,12,18)])
def model(q):
    u=orient(q[:,0],q[:,1]);v=orient(q[:,2],q[:,3]);s=orient(q[:,4],q[:,5])
    shoulder=position(m,'upperarm_r')
    el=shoulder+norm(L-U)*u
    wr=el+norm(W-L)*v
    hand=spin(s,np.radians(q[:,6]))@attachBasis(s,v)@b0.T
    grip=wr+mv(hand,offset-W)
    R=hand@tool
    axis=R@S
    N=unit(np.cross(u,v))
    return u,v,s,el,wr,hand,grip,R,axis,N
def report(q):
    u,v,s,e,w,h,g,R,axis,N=model(q)
    cl=direction(m,'clavicle_r')
    tip=g+axis*109
    roll=np.degrees(twist(u,mv(aim(mv(cl,u0),u)@cl,N0),N))
    bend=angle(v,mv(h,palm))
    axisN=mv(aim(mv(h,v0),v)@h,N0)
    twistF=np.degrees(twist(v,N,axisN))
    floor=g[:,2]-extent(R)
    print('f shoulder xyz / grip / hub / upper twist, fore twist, elbow, bend, floor')
    select=[0,9,15,19,23,27,32,40,50,60,69,74,78,81,84,86,87,88,89,90,91,93,98,110,127,147,164,178] if heavy else [0,10,16,22,28,34,43,54,63,71,80,85,89,92,94,96,98,102,108,120,134,148,161,175]
    for i in select:
        print(i,*(np.r_[position(m,'upperarm_r')[i],g[i],tip[i],roll[i],twistF[i],angle(u[i],v[i]),bend[i],floor[i]].round().astype(int)))
if __name__=='__main__':
    setup()
    report(guides())
