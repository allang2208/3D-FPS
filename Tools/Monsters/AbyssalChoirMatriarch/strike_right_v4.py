"""Mirror the V4 sweep onto the native right chain, keeping the crystal on the left."""
from pathlib import Path
import sys
from math import pi,sin
from mathutils import Matrix as M, Vector as V
sys.path.insert(0,str(Path(__file__).resolve().parent))
from strike_v2 import T,R,at,pt,two,hold,rush,P,bake_pair
from strike_v4 import rake,timing as left_timing

timing={'RakeRight':dict(left_timing['Rake'])}
reflection=M.Diagonal(V((-1,1,1,1)))
def mirror_turn(m):
    # Reflect both axes of a rotation so the result remains a proper rotation.
    return reflection@m.to_3x3().to_4x4()@reflection

def right_rake(tag,f):
    src,lag=rake('Rake',f)
    D={}
    pelvis=pt['Pelvis']
    travel=src['Pelvis']@pelvis-pelvis
    D['Pelvis']=T(reflection@travel)@at('Pelvis',mirror_turn(src['Pelvis']))
    # Keep the original off-centre bone pivots, including the jaw hinge.
    parent='Pelvis'
    for key in ('Spine01','Spine02','Chest','Neck01','Neck02','Head','Jaw'):
        D[key]=D[parent]@at(key,mirror_turn(src[parent].inverted()@src[key]))
        parent=key

    # Transfer displacement from each bind point rather than negating a
    # complete world transform. The two wrist bases differ by nearly 8 cm.
    drive=P(f,10,25,2.25,34,61)
    lift=hold(f,1,16,34,64)
    follow=hold(f,25,33,34,45)
    catch=hold(f,31,38,39,51)
    brace=hold(f,16,25,35,49)
    arc=sin(pi*rush(f,14,31,2.62))**1.5
    stroke=src['Wrist_L']@pt['Wrist_L']-pt['Wrist_L']
    # The unarmoured palm is narrower. Seat its inner claw on the centre
    # line during contact, then clear the thicker crystal-bearing wrist.
    correct=V((-9*arc-3*lift+1.5*follow,-2.5*arc+follow,3*lift))
    grip=mirror_turn(src['Wrist_L'])@R(2*arc,2*follow,-3*follow)
    goal=T(reflection@stroke+correct)@at('Wrist_R',grip)
    two(D,['Shoulder_R','Elbow_R','Wrist_R'],D['Chest'],goal,(-5-28*lift,34*lift,51*lift+14*follow))
    two(D,['Shoulder_L','Elbow_L','Wrist_L'],D['Chest'],M.Identity(4),(5+19*brace,2,45*brace+17*follow+6*catch))

    for side in ('L','R'):
        D['Forewing_'+side]=D['Elbow_'+side]
        foot='Foot_'+side
        rock=(23 if side=='R' else 9)*drive
        toe=V((0,104.57,0))
        toe_roll=T(toe)@R((.93 if side=='R' else .45)*drive)@T(-toe)
        two(D,['Hip_'+side,'Knee_'+side,'Hock_'+side],D['Pelvis'],toe_roll@at(foot,R(rock)),(0,-4,0))
        D[foot]=toe_roll
        for i in range(1,5):
            key='WingClaw%d_1_'%i
            turn=mirror_turn(src['Wrist_L'].inverted()@src[key+'L']) if side=='R' else M.Identity(4)
            D[key+side]=D['Wrist_'+side]@at(key+side,turn)
    return D,V((lag.x,-lag.y,-lag.z))

if __name__=='__main__':
    bake_pair(timing,right_rake,'V4')
