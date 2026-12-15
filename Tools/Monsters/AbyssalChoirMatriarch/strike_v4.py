"""Rake only. Start in the V3 master and preserve the approved bite verbatim."""
import sys
from math import pi,sin
from pathlib import Path
from mathutils import Matrix as M, Vector as V
sys.path.insert(0,str(Path(__file__).resolve().parent))
from strike_v2 import at,T,R,P,hold,rush,s,two,bake_pair

timing={'Rake':dict(total=70,contact=25,launch=14)}

def rake(tag,f):
    # Positive X is the striking side. Wind shoulders over that hip instead
    # of cancelling their motion by leaning over the support wrist too soon.
    D={}
    pelvis_load=hold(f,0,11,12,24)
    chest_load=hold(f,1,14,15,26)
    wing_load=hold(f,2,15,16,28)
    hips=P(f,10,25,2.25,34,61)
    ribs=P(f,12,28,2.42,35,62)
    arm=P(f,14,31,2.52,36,63)
    follow=hold(f,25,33,34,45)
    catch=hold(f,31,38,39,51)
    settle=hold(f,50,59,60,69)
    dx=14*pelvis_load-35*hips-11*follow+7*catch+3*settle
    advance=-28*pelvis_load+78*hips+9*ribs-17*follow-9*settle
    dz=-29*pelvis_load-47*hips-11*follow+6*catch-6*settle
    hip_yaw=13*pelvis_load-18*hips-3*follow+3*catch
    hip_roll=-3*pelvis_load+4*hips+2*follow
    D['Pelvis']=T((dx,-advance,dz))@at('Pelvis',R(-2*pelvis_load+3*hips,hip_roll,hip_yaw))

    # Successively delayed rotations carry the dorsal crystal mass around
    # the braced palm. Preserve the rest lengths of all three spine links.
    lumbar=8*pelvis_load-10*hips+2*catch
    ribs_yaw=10*chest_load-9*ribs-2*follow
    shoulder_yaw=10*wing_load-10*arm-2*follow+2*settle
    pitch=-6*chest_load+7*ribs+4*follow-3*catch
    roll=-13*chest_load+14*arm+4*follow-4*catch
    for key,parent,w,yaw in [('Spine01','Pelvis',.22,lumbar),('Spine02','Spine01',.34,ribs_yaw),('Chest','Spine02',.44,shoulder_yaw)]:
        D[key]=D[parent]@at(key,R(w*pitch,w*roll,yaw))

    # The head keeps sight until commitment, then follows the shoulder,
    # with a short secondary recovery rather than a second attack.
    tilt=9*chest_load+4*ribs+2*follow-4*catch
    counter=-25*chest_load+35*ribs+12*follow-6*catch
    for key,parent,w in [('Neck01','Chest',.31),('Neck02','Neck01',.36),('Head','Neck02',.33)]:
        D[key]=D[parent]@at(key,R(w*tilt,-.72*w*roll,w*counter))
    D['Jaw']=D['Head']@at('Jaw',R(-12+19*hold(f,3,16,23,28)-5*follow))

    # The palm passes the centre at frame 25, then brakes just above the
    # opposite claws. Keep the return lower, slower and closer to the belly.
    ready=hold(f,1,15,34,65)
    lift=hold(f,1,16,34,64)
    t=rush(f,14,31,2.62)
    cut=t*(1-s(f,35,63))
    bow=sin(pi*t)**1.5
    brake=hold(f,26,32,35,47)
    fold=hold(f,36,45,46,60)
    x=109*ready-467*cut+36*bow+17*fold
    y=65*ready-126*cut-160*bow-7*brake-30*fold
    z=185*lift-132*cut-18*follow+6*brake+14*fold
    wrist=T((x,y,z))@at('Wrist_L',R(-29*ready+38*cut,-22*ready+33*cut,23*ready-59*cut+29*brake))
    pole=(26*lift+5,34*lift,49*lift+14*follow)
    two(D,['Shoulder_L','Elbow_L','Wrist_L'],D['Chest'],wrist,pole)
    # The supporting wing has a long trailing spur. Lift its hinge ahead
    # of the weight transfer while keeping the palm fixed in world space.
    brace=hold(f,16,25,35,49)
    two(D,['Shoulder_R','Elbow_R','Wrist_R'],D['Chest'],M.Identity(4),(-5-19*brace,2,43*brace+17*follow+6*catch))
    for side in ['L','R']:
        D['Forewing_'+side]=D['Elbow_'+side]
        foot='Foot_'+side
        # Roll the far hock over a planted foot as the pelvis travels.
        rock=(23 if side=='L' else 9)*hips
        toe=V((0,104.57,0))
        roll_foot=T(toe)@R((.93 if side=='L' else .45)*hips)@T(-toe)
        two(D,['Hip_'+side,'Knee_'+side,'Hock_'+side],D['Pelvis'],roll_foot@at(foot,R(rock)),(0,-4,0))
        D[foot]=roll_foot
    flex=18*ready-28*arm+12*follow
    for i in range(1,5):
        key='WingClaw%d_1_L'%i
        D[key]=D['Wrist_L']@at(key,R(flex*.55,flex*.22,flex*(i-2.5)*.21))
    return D,V((pitch+tilt,roll,hip_yaw+lumbar+ribs_yaw+shoulder_yaw+counter))

if __name__=='__main__':
    bake_pair(timing,rake,'V4')
