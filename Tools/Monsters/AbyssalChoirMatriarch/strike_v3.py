"""Bake only the V3 pair in the V2 master. Centimetres, 60 Hz, creature faces -Y."""
from pathlib import Path
import sys
from math import sin, pi
from mathutils import Matrix as M, Vector as V
sys.path.insert(0,str(Path(__file__).resolve().parent))
from strike_v2 import T,R,at,hold,P,s,rush,clamp,two,bake_pair

timing={'Bite':dict(total=62,contact=20,launch=12),
        'Rake':dict(total=84,contact=35,launch=22)}

def leap(f,side):
    # Two staggered catches in front of the chest, then walk the forefeet
    # back one at a time. Each palm stays fixed between landing and lift-off.
    left=side=='L'
    off,down,back,end=(11,22,34,47) if left else (13,24,45,58)
    step=hold(f,off,down,back,end)
    swing=clamp((f-off)/(down-off))
    fetch=clamp((f-back)/(end-back))
    lift=sin(pi*swing)**2
    recovery=sin(pi*fetch)**2
    xyz=((16 if left else -10)*step,-(88 if left else 71)*step,38*lift+26*recovery)
    return T(xyz)@at('Wrist_'+side,R(-18*lift+12*recovery,0,(9 if left else -7)*step))

def pose(tag,f):
    D={}
    bite=tag=='Bite'
    tip=0.
    wing=M.Identity(4)
    pole=(5,2,0)
    if bite:
        # Load, hind push, chest projection and jaw closure are offset.
        # The forward pass continues through contact for three frames.
        load=hold(f,0,11,13,21)
        drive=P(f,10,23,2.7,28,54)
        dive=P(f,12,23,3,27,49)
        surge=P(f,14,24,3.3,26,38)
        close=hold(f,18,22,26,33)
        shock=hold(f,24,29,29,36)
        tug=hold(f,27,35,36,48)
        settle=hold(f,41,49,49,61)
        forward=-52*load+99*drive+30*surge-12*shock-25*tug-5*settle
        drift=-8*load+5*drive-14*tug
        height=-40*load-59*drive-13*surge+18*shock+6*settle
        pitch=-8*load+17*dive-4*shock+3*tug
        roll=4*load-4*dive+6*tug
        yaw=-7*load+3*drive-9*tug
        tilt=3*load+7*dive+3*surge-12*shock+4*tug
        look=6*load-3*dive+4*tug
        jaw=-12+31*hold(f,1,13,18,22)-25*close+5*shock-7*tug
        tip=42*P(f,10,22,2.4,29,55)
        extend=11*surge
    else:
        # Lead with the chest. Sweep the extended wrist on a convex arc
        # through the front, brake above the braced hand and fold back low.
        load=hold(f,0,20,22,37)
        drive=P(f,14,38,2.2,45,76)
        twist=P(f,17,41,2.65,46,74)
        whip=P(f,20,43,2.7,45,72)
        follow=hold(f,36,45,47,59)
        plant=hold(f,57,69,70,82)
        forward=-19*load+56*drive+14*whip-12*follow-7*plant
        drift=-25*load-23*drive-20*follow+3*plant
        height=-25*load-48*drive-8*follow-7*plant
        pitch=-5*load+6*twist+5*follow+2*plant
        roll=-11*load+14*whip+6*follow
        yaw=30*load-38*twist-7*follow
        tilt=6*load+10*twist+3*follow
        look=-19*load+19*twist+6*follow
        jaw=-12+17*hold(f,6,21,33,39)-5*follow
        extend=0
        ready=hold(f,3,21,46,76)
        carry=hold(f,2,22,45,75)
        travel=rush(f,20,44,2.62)
        cut=travel*(1-s(f,46,74))
        arc=sin(pi*travel)**1.5
        retrieve=hold(f,46,55,56,71)
        turn=hold(f,37,45,46,61)
        dx=80*ready-438*cut+35*arc+18*retrieve
        dy=56*ready-117*cut-151*arc-38*retrieve-7*turn
        dz=169*carry-116*cut-18*follow+6*turn+16*retrieve
        wing=T((dx,dy,dz))@at('Wrist_L',R(-28*ready+37*cut,-20*ready+31*cut,20*ready-56*cut+29*turn))
        pole=(26*carry+5,34*carry,45*carry+12*follow)
        claw=17*ready-26*whip+13*follow
    D['Pelvis']=T((drift,-forward,height))@at('Pelvis',R(.16*pitch,.16*roll,.18*yaw))
    for k,p,w in [('Spine01','Pelvis',.22),('Spine02','Spine01',.32),('Chest','Spine02',.46)]:
        D[k]=T((0,-w*extend,0))@D[p]@at(k,R(w*pitch,w*roll,.82*w*yaw))
    for k,p,w in [('Neck01','Chest',.30),('Neck02','Neck01',.36),('Head','Neck02',.34)]:
        D[k]=D[p]@at(k,R(w*tilt,-.66*w*roll,w*look))
    if bite:D['Head']=D['Head']@at('Jaw',R(5*close))
    D['Jaw']=D['Head']@T((0,0,9*close if bite else 0.))@at('Jaw',R(jaw))
    for side,sign in [('L',1),('R',-1)]:
        reaching=not bite and side=='L'
        fore=['Shoulder_'+side,'Elbow_'+side,'Wrist_'+side]
        goal=leap(f,side) if bite else wing if reaching else M.Identity(4)
        # Unfold the elbows while the planted hands brake the lunge.
        # The lower membrane follows the forewing, not the wrist alone.
        brace=hold(f,26,34,37,46) if bite else 0.
        lift=24 if side=='R' else 16
        two(D,fore,D['Chest'],goal,pole if reaching else (sign*5,2,lift*brace))
        D['Forewing_'+side]=D[fore[1]]
        # Roll the hock about the planted foot so a longer thrust can use
        # the whole rear chain without scaling the bones or towing the toes.
        foot='Foot_'+side
        toe=V((0,104.57,0))
        toe_roll=T(toe)@R(1.14*tip/42.+.24*sin(pi*tip/42.))@T(-toe)
        two(D,['Hip_'+side,'Knee_'+side,'Hock_'+side],D['Pelvis'],toe_roll@at(foot,R(tip)),(0,-4,0))
        D[foot]=toe_roll
        for i in range(1,5):
            key='WingClaw%d_1_'%i+side
            amount=claw if reaching else 0.
            D[key]=D[fore[2]]@at(key,R(amount*.55,amount*.22,amount*(i-2.5)*.21))
    return D,V((pitch+tilt,roll,yaw+look))

if __name__=='__main__':
    bake_pair(timing,pose,'V3')
