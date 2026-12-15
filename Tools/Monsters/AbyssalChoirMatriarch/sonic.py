"""60 Hz original three-pulse call for the four-legged Choir rig."""
import bpy,sys,json
from pathlib import Path
from math import pi,sin,cos
from mathutils import Matrix as M, Vector as V
sys.path.insert(0,str(Path(__file__).parent))
from strike_v2 import T,R,pt,at,hold,s,P,clamp,two,author,rig,scene,batch,src
from measure_strikes import mesh,geometry,probes
spec=dict(total=180,lock=50,emit=[66,88,110],travel=36)
def pulses(f,offset,attack,hold_frames,out):
    return sum(hold(f,t+offset-attack,t+offset,t+offset+hold_frames,t+offset+out) for t in spec['emit'])
def ears(f,sign,j):
    dt=f-(j-1)*.75-(1 if sign<0 else 0)
    alert=hold(dt,0,14,17,38)
    listen=hold(dt,13,47,51,64)
    throw=pulses(dt,2,6,1,11)
    relax=hold(dt,64,71,114,142)
    return (4*listen-5*throw-2*relax,sign*(7*alert-4*listen+6*throw+5*relax))

def pose(tag,f):
    D={}
    crouch=hold(f,0,15,17,40)
    fill=hold(f,14,47,52,66)
    opening=hold(f,19,48,53,69)
    surge=P(f,48,66,2.9,119,151)
    body=hold(f,53,67,116,149)
    bark=pulses(f,0,9,1,13)
    snap=pulses(f,2,7,1,10)
    backlash=pulses(f,8,6,1,12)
    settle=hold(f,117,134,135,166)
    breath=hold(f,143,160,161,179)
    tremor=sin((f-66)*pi*.53)*body
    advance=-16*crouch-23*fill+44*surge+25*bark-6*backlash+9*settle-4*breath
    height=-28*crouch+17*fill-35*surge-14*bark+7*backlash-18*settle+3*breath
    shift=8*crouch-5*fill+4*body*sin((f-62)*pi/24)+5*settle
    pitch=8*crouch-10*fill+6*body+4*bark+5*settle
    roll=2.7*crouch-1.3*fill+2.4*body*sin((f-73)*pi/26)-2.1*settle
    yaw=3*crouch-2*fill+1.2*body*sin((f-70)*pi/24)
    D['Pelvis']=T((shift,-advance,height))@at('Pelvis',R(.17*pitch,.24*roll,.15*yaw))
    for k,p,w in [('Spine01','Pelvis',.23),('Spine02','Spine01',.31),('Chest','Spine02',.46)]:
        D[k]=D[p]@at(k,R(pitch*w,roll*w,yaw*w))
    tilt=11*crouch-28*opening+1*body+4*snap-7*backlash+8*settle-4*breath+.45*tremor
    glance=-6*crouch+3*fill-1.4*body*sin((f-70)*pi/24)+5*settle
    for k,p,w in [('Neck01','Chest',.28),('Neck02','Neck01',.36),('Head','Neck02',.36)]:
        D[k]=D[p]@at(k,R(tilt*w,-.56*w*roll,glance*w))
    # The GLB jaw also weights the upper lip. Counterrotate around its pivot.
    jaw=-12-7*crouch+10*opening+17*body+13*bark-4*backlash+2*tremor-6*settle
    D['Head']=D['Head']@at('Jaw',R(-.28*(jaw+12)))
    D['Jaw']=D['Head']@T((0.,0.,-6*bark))@at('Jaw',R(jaw))
    for side,sign in [('L',1),('R',-1)]:
        # Plant wider before the inhale; the wrists stay planted throughout
        # all three pulses. The feet return one at a time after the exhale.
        begin=2 if sign<0 else 9
        end=begin+15
        back=139 if sign>0 else 151
        step=hold(f,begin,end,back,back+18)
        lift=sin(pi*clamp((f-begin)/15))**2+sin(pi*clamp((f-back)/18))**2
        palm=T((sign*40*step,48*step,28*lift))@at('Wrist_'+side,R(-12*lift,0,sign*9*step))
        brace=hold(f,42,65,120,150)
        two(D,['Shoulder_'+side,'Elbow_'+side,'Wrist_'+side],D['Chest'],palm,
            (sign*(6+13*step),-14*fill,12*crouch+24*brace+26*fill+14*settle+7*snap))
        D['Forewing_'+side]=D['Elbow_'+side]
        foot='Foot_'+side
        two(D,['Hip_'+side,'Knee_'+side,'Hock_'+side],D['Pelvis'],M.Identity(4),(0,-4,0))
        D[foot]=M.Identity(4)
    return D,V((pitch+tilt,roll,yaw+glance))

name,_=author('Sonic',dict(total=spec['total'],contact=spec['emit'][0]),pose,'V1',ears)
spec['asset']=name
spec['fps']=60
# Follow the skinned lip aperture, not the armature origin. Measured per
# sample for preview and to set the three runtime emitter positions.
ix=probes()
lip=[]
for i in range(spec['total']+1):
    scene.frame_set(i)
    p=geometry(mesh.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    top=p[ix['fang']].mean(0)
    bottom=p[ix['chin']].mean(0)
    aperture=top*.55+bottom*.45
    lip.append([round(float(x),3) for x in aperture])
    if i in spec['emit'] or i in (0,15,48,120,160):
        print('CHOIR_ORIGIN',i,lip[-1],float(p[:,2].min()),flush=True)
spec['lip']=lip
(batch/'sonic.json').write_text(json.dumps(spec,indent=2),encoding='utf8')
scene.frame_set(0)
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(src/'Blender'/'Choir_Sonic_V1.blend'))
print('CHOIR_SONIC_AUTHORED',flush=True)
