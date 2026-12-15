"""Only the release of WingVolley changes. Load the V2 skin and action master."""
from pathlib import Path
import sys,bpy,json
from mathutils import Vector as V
sys.path.insert(0,str(Path(__file__).parent))
from strike_v2 import s,hold,P,R,T,pt,at,two,author,src,batch,scene,rig
from wing_and_fall import flap,ears

spec=dict(total=94,lock=30,contact=37,flight=30,fps=60)
def clock(f):
    # Continuous velocity at both ends; V2 frame 44 still defines the release pose.
    gain=7./s(37,25,41)
    return f+gain*s(f,25,41)-(gain-6.)*s(f,41,56)

def flick(f,side,j):
    p,r=ears(clock(f),side,j)
    return p+3.1*hold(f-j*.58,36,41,42,50),r

def volley(tag,f):
    t=clock(f)
    D,lag=flap(tag,t)
    coil=hold(f,23,29,30,36)
    shove=P(f,29,38,2.35,39,45)
    give=hold(f,38,44,45,53)
    # Drive the ribcage into the stroke, then arrest the mass before recovery.
    forward=-8*coil+20*shove-10*give
    drop=2*coil-9*shove+5*give
    pitch=-1.8*coil+3.2*shove-2.2*give
    center=D['Chest']@pt['Chest']
    impulse=T((0,-forward,drop))@T(center)@R(pitch)@T(-center)
    for k in D:
        if not k.startswith(('Hip_','Knee_','Hock_','Foot_')):
            D[k]=impulse@D[k]
    # Articulate the hind legs rather than dragging the planted toes.
    for side,sign in [('L',1),('R',-1)]:
        foot='Foot_'+side
        hock='Hock_'+side
        ankle=D[foot]@at(foot,R(17*P(t,26,45,2.3,49,80)+12*shove))
        two(D,['Hip_'+side,'Knee_'+side,hock],D['Pelvis'],ankle,(0,-4,0))
        # Follow through by a few degrees past the instant of separation.
        swing=3*coil-4.5*hold(f-.45*sign,33,40,41,51)
        shoulder='Shoulder_'+side
        pivot=D[shoulder]@pt[shoulder]
        throw=T(pivot)@R(0,0,sign*swing)@T(-pivot)
        for key in [shoulder,'Elbow_'+side,'Forewing_'+side,'Wrist_'+side]+['WingClaw%d_1_'%j+side for j in range(1,5)]:
            D[key]=throw@D[key]
    return D,lag+V((pitch,0,0))

name,_=author('WingVolley',spec,volley,'V3',flick)
spec['asset']=name
anchors={}
for f in [spec['lock'],spec['contact'],41]:
    scene.frame_set(f)
    anchors[f]={}
    for side in 'LR':
        for k in ('Elbow','Wrist'):
            n=k+'_'+side
            p=rig.pose.bones[n].head
            anchors[f][n]=[round(-p.y,2),round(-p.x,2),round(p.z-225,2)]
spec['wing_anchors_cm']=anchors
scene.frame_set(0)
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(src/'Blender'/'Choir_WingStorm_V3.blend'))
(batch/'volley.json').write_text(json.dumps(spec,indent=2),encoding='utf8')
print('CHOIR_STORM_SAVED',name,anchors[37],flush=True)
