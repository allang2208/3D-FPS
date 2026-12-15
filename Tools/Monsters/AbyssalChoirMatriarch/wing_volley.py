"""60 Hz, grounded twin-wing release on the Sonic V1 master. Do not rebake the other actions."""
from pathlib import Path
import json,sys,math,bpy
from mathutils import Vector as V
from math import pi,sin
sys.path.insert(0,str(Path(__file__).parent))
from strike_v2 import T,R,at,pt,hold,P,s,rush,clamp,two,author,scene,rig,batch,src
spec=dict(total=100,lock=32,contact=44,flight=30,fps=60)

def ears(f,sign,level):
    t=f-.7*(level-1)-.55*sign
    return (-3*hold(t,10,32,34,47),sign*(4.5*hold(t,3,14,20,36)+6*hold(t,36,45,48,66)))

def pose(tag,f):
    D={}
    # Hind legs load first. Sweep both carpal joints around the rib cage
    # with the thin membrane leading the heavier crystallized wing slightly.
    load=hold(f,0,12,14,30)
    rise=hold(f,11,30,33,46)
    project=P(f,29,46,2.6,53,81)
    snap=P(f,33,48,2.85,50,67)
    stop=hold(f,46,54,55,68)
    reset=hold(f,66,80,80,99)
    sway=5*load-9*rise+7*project-4*stop
    advance=-17*load-32*rise+70*project+10*snap-8*stop-5*reset
    height=-40*load+19*rise-41*project-11*snap+9*stop-9*reset
    pitch=6*load-15*rise+9*project+4*snap-3*stop
    yaw=2*load-5*rise+4*project-4*stop
    roll=3*load-4*rise+5*snap-3*stop
    D['Pelvis']=T((sway,-advance,height))@at('Pelvis',R(.16*pitch,.2*roll,.24*yaw))
    for k,p,w in [('Spine01','Pelvis',.23),('Spine02','Spine01',.31),('Chest','Spine02',.46)]:
        D[k]=D[p]@at(k,R(pitch*w,roll*w,yaw*w))
    nod=8*load+5*rise+7*snap-9*stop+4*reset
    look=-3*load+5*rise-3*project
    for k,p,w in [('Neck01','Chest',.3),('Neck02','Neck01',.36),('Head','Neck02',.34)]:
        D[k]=D[p]@at(k,R(w*nod,-.65*w*roll,w*look))
    D['Jaw']=D['Head']@at('Jaw',R(-12-7*load+22*hold(f,21,40,45,57)-3*stop))
    for side,sign in [('L',1),('R',-1)]:
        t=f-sign*.65
        raised=hold(t,10,31,51,79)
        wind=hold(t,9,32,49,78)
        drive=rush(t,32,49,2.45)
        slam=drive*(1-s(t,51,77))
        arc=sin(pi*drive)**1.75
        return_arc=hold(t,52,63,64,78)
        # A high, wide backswing and a short pitched downstroke: the
        # crystal blades clear the face and never cross each other.
        offset=(sign*(157*wind-271*slam+43*arc+24*return_arc),
                214*wind-350*slam-77*arc+7*return_arc,
                248*raised-205*slam+19*return_arc)
        wrist='Wrist_'+side
        goal=T(offset)@at(wrist,R(-24*wind+35*slam,sign*(-31*wind+48*slam),sign*(32*wind-65*slam)))
        pole=(sign*(5+32*raised),8+14*wind,18*load+76*raised+18*reset)
        two(D,['Shoulder_'+side,'Elbow_'+side,wrist],D['Chest'],goal,pole)
        D['Forewing_'+side]=D['Elbow_'+side]
        for i in range(1,5):
            k='WingClaw%d_1_'%i+side
            D[k]=D[wrist]@at(k,R(8*wind-16*slam,sign*5*wind,sign*(i-2.5)*(6*wind-10*slam)))
        foot='Foot_'+side
        toe=V((0,104.57,0))
        tilt=T(toe)@R((1.0 if side=='L' else .6)*project)@T(-toe)
        two(D,['Hip_'+side,'Knee_'+side,'Hock_'+side],D['Pelvis'],tilt@at(foot,R(21*project)),(0,-4,0))
        D[foot]=tilt
    return D,V((pitch+nod,roll,yaw+look))

name,_=author('WingVolley',spec,pose,'V1',ears)
spec['asset']=name
# The baked launch strip also supplies the instanced shards' release points
# on dedicated servers and remote clients without bone evaluation order races.
scene.frame_set(spec['contact'])
anchors={}
for side in ('L','R'):
    for k in ('Shoulder','Elbow','Forewing','Wrist'):
        n=k+'_'+side
        p=rig.pose.bones[n].head
        anchors[n]=[round(-p.y,2),round(-p.x,2),round(p.z-225,2)]
spec['anchors_actor_cm']=anchors
print('CHOIR_WING',anchors,flush=True)
scene.frame_set(0)
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(src/'Blender'/'Choir_WingVolley_V1.blend'))
(batch/'volley.json').write_text(json.dumps(spec,indent=2),encoding='utf8')
print('CHOIR_WING_SAVED',flush=True)
