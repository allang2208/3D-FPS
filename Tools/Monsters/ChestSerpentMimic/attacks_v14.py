"""V14: ground-braced full spin and closed coffer ground pound, cm, 60fps."""
import math
from math import sin,cos,atan2,sqrt,tau,pi,radians,degrees,asin,exp
from mathutils import Quaternion,Vector
from detail_v8_motion import orient,angles,BODY,SUB
from detail_v9 import FORK
from detail_v8_anatomy import smooth
import export_chest_serpent_ue5_fbx as e
import bpy,json

def pulse(t,left,top,release,end):
    return smooth(left,top,t)*(1-smooth(release,end,t))

def interp(t,keys):
    # Monotone cubic interpolation allows a sharp terminal accent without overshooting teeth.
    if t<=keys[0][0]:return keys[0][1]
    if t>=keys[-1][0]:return keys[-1][1]
    def slope(i):
        if i==0 or i==len(keys)-1:return 0.
        a,b,c=keys[i-1:i+2]
        x=(b[1]-a[1])/(b[0]-a[0])
        y=(c[1]-b[1])/(c[0]-b[0])
        return 0. if x*y<=0 else 2*x*y/(x+y)
    i=next(i for i in range(len(keys)-1) if t<=keys[i+1][0])
    a,b=keys[i:i+2]
    dt=b[0]-a[0]
    x=(t-a[0])/dt
    return a[1]+(b[1]-a[1])*x*x*(3-2*x)+dt*x*(1-x)*((1-x)*slope(i)-x*slope(i+1))

def follower(values,hz,damping):
    # Non-looping second-order inertia, sampled internally at 480 Hz.
    y,v=values[0],0.
    w=tau*hz
    out=[]
    for target in values:
        v+=(w*w*(target-y)-2*w*damping*v)/SUB
        y+=v/SUB
        out.append(y)
    return out

UP=Vector((0,0,1))
NECK=[f'neck_{i:02}' for i in range(1,6)]+['chest_lower']
def mouth(arm,angle,tuck):
    orient(arm,'chest_lid',Quaternion(),angles(angle,0,0))
    tongue=arm.pose.bones['tongue_01']
    tongue.scale=Vector((.57-.34*tuck,)*3)
    tongue.location=tongue.bone.matrix_local.to_quaternion().inverted() @ Vector((0,9.3-5.6*tuck,4.25-7.25*tuck))
    parent=Quaternion()
    for j in range(4):
        target=angles(j*tuck*1.24,0,0)
        orient(arm,f'tongue_{j+1:02}',parent,target)
        parent=target
    for k,name in FORK.items():orient(arm,name,parent,angles(6*tuck,0,-9.4*k))

def neck(arm,rots):
    prev=Quaternion()
    for name,q in zip(NECK,rots):
        orient(arm,name,prev,q)
        prev=q

def solve_body(a,dirs,extra):
    bones=a.data.bones
    pts=[bones[BODY[0]].head_local.copy()]
    for i,n in enumerate(BODY):
        b=bones[n]
        dz=(b.tail_local-b.head_local).z+extra[i+1]-extra[i]
        planar=sqrt(max(.001,b.length*b.length-dz*dz))
        pts.append(pts[-1]+Vector((planar*sin(dirs[i]),planar*cos(dirs[i]),dz)))
    e.solve_chain_world_targets(a,BODY,pts,[UP]*20)
    return pts

def step_dynamics(duration,impulses,hz,damping):
    samples=[sum(c*pulse(i/SUB,*p) for c,p in impulses) for i in range(round(SUB*duration)+1)]
    curve=follower(samples,hz,damping)
    return lambda t:curve[min(len(curve)-1,max(0,round(SUB*t)))]

class Sweep:
    duration=1.25
    tag='TailSweep'
    events={'coil':.248,'release':.302,'whip_sound':.44,'hit':.50,'follow_through':.669,'recover':.985}
    def __init__(self,a):
        self.wave=step_dynamics(self.duration,[(1,(.219,.321,.382,.52)),(-.9,(.512,.595,.66,.79))],5.4,.79)
        self.snap=step_dynamics(self.duration,[(1,(.443,.493,.52,.596))],8.4,.52)
        self.rest=[atan2((a.data.bones[n].tail_local-a.data.bones[n].head_local).x,
                         (a.data.bones[n].tail_local-a.data.bones[n].head_local).y) for n in BODY]
    def pose(self,a,u):
        e.reset_pose(a)
        t=u*self.duration
        wind=pulse(t,.012,.232,.262,.427)
        drive=pulse(t,.266,.443,.57,.78)
        recoil=pulse(t,.537,.698,.72,1.08)
        tension=pulse(t,.165,.379,.646,1.02)
        settle=1-smooth(.94,1.25,t)
        # Author the outgoing tail bearing, not the actor's collision rotation.
        # At 0.5 s its XY projection crosses actor forward (-Y), at full reach.
        bearing=interp(t,[(0,0),(.125,-12),(.238,-38),(.286,-32),(.36,18),(.445,102),
                          (.50,180),(.554,253),(.641,326),(.739,367),(.836,378),
                          (1.04,351),(1.16,363),(1.25,360)])
        lead=interp(t,[(0,0),(.19,-16),(.31,32),(.422,46),(.5,34),(.60,12),(.706,-13),
                       (.83,-18),(1.03,4),(1.25,0)])
        yaw=radians(bearing+lead)
        root=a.pose.bones['root']
        bind=root.bone.matrix_local.to_quaternion()
        # A continuous 360-degree root spin. Keep the quaternion sign across pi.
        root.rotation_quaternion=bind.inverted()@Quaternion(UP,-yaw)@bind
        e.set_root_world_offset(a,Vector((-9*wind+7*recoil,9*wind-12*drive,0)))
        q=[(i+.5)/20 for i in range(20)]
        dirs=[];z=[0.]
        for i,s in enumerate(q):
            wave=self.wave(t-.147*s)
            snap=self.snap(t-.119*s)
            shape=self.rest[i]*(1-tension)
            shape+=wind*(1.23*cos(tau*s-.68)+.21*sin(2*tau*s-.35))
            shape+=drive*(.70-1.42*s)+.42*wave*sin(tau*s)
            shape+=recoil*(-.94*sin(tau*s+.47))
            shape+=settle*s**2*(.37*snap-.63*wave)
            dirs.append(shape)
            r=(i+1)/20
            rootlift=smooth(.12,.92,r)
            lift=interp(t-.093*r,[(0,0),(.166,4),(.25,12),(.34,21),(.416,55),(.493,56),(.601,30),(.706,1.2),(.79,7.5),(1.08,0)])
            z.append(lift*rootlift+10.8*drive*sin(pi*r)**2+3.2*wind*sin(pi*r)**2)
        # Resolve residual angular bias from the uneven bone lengths.
        lengths=[sqrt(max(0.01,a.data.bones[n].length**2-((a.data.bones[n].tail_local-a.data.bones[n].head_local).z+z[i+1]-z[i])**2)) for i,n in enumerate(BODY)]
        bias=atan2(sum(l*sin(d) for l,d in zip(lengths,dirs)),sum(l*cos(d) for l,d in zip(lengths,dirs)))
        correction=tension*(bias+radians(lead))
        solve_body(a,[d-correction for d in dirs],z)
        # Hips lead, the upper neck stays compressed until the release, the head checks the spin.
        rots=[]
        for i in range(6):
            h=i/5
            pitch=[6,-23,-21,18,8,11][i]*wind+[2,11,14,6,-8,-11][i]*drive
            pitch+=recoil*[0,7,3,-4,6,8][i]+self.snap(t-.012*i)*h*5.1*settle
            bank=(-13*wind+10*drive-11*recoil)*(.43+.57*h)
            twist=(1-h)*lead*.62+h*(17*wind-21*drive+21*recoil)
            rots.append(angles(pitch,bank,twist))
        neck(a,rots)
        tuck=pulse(t,0,.20,.77,1.105)
        lid=interp(t,[(0,-2.2),(.087,-8),(.229,15),(.342,25),(.492,29),(.557,24),(.70,26),(.865,-8),(1.02,2),(1.25,-2.2)])
        mouth(a,lid,tuck)

class Slam:
    tag='GroundSlam'
    duration=1.65
    events={'seal':.22,'apex':.6167,'drop':.65,'contact':.8,'bounce':.90,'rise':1.1,'release':1.24}
    def __init__(self,a):
        self.shock=step_dynamics(self.duration,[(1,(.76,.80,.822,.884))],6.5,.42)
        # Plant the actual lowest rigid coffer foot on the contact frame.
        m=bpy.data.objects['SK_ChestSerpentMimic']
        idx=m.vertex_groups['chest_lower'].index
        base=min(v.co.z for v in m.data.vertices if v.co.y< -37 and any(g.group==idx and g.weight>.9 for g in v.groups))
        self.foot=a.data.bones['chest_lower'].head_local.z-base+.18
        self.strike=[31,82,69,62,0,0]
        z=a.data.bones['neck_01'].head_local.z
        for n,p in zip(NECK[:4],self.strike):
            b=a.data.bones[n]
            z+=(angles(p,0,0)@(b.tail_local-b.head_local)).z
        last=a.data.bones['neck_05']
        d=last.tail_local-last.head_local
        self.strike[4]=degrees(atan2(d.z,-d.y)-asin((self.foot-z)/math.hypot(d.y,d.z)))
    def pose(self,a,u):
        e.reset_pose(a)
        t=u*self.duration
        lift=interp(t,[(0,0),(.153,0),(.264,.11),(.46,.80),(.60,1),(.648,.974),(.717,.68),(.766,.24),(.80,0),(1.65,0)])
        crouch=pulse(t,0,.14,.18,.39)
        hit=interp(t,[(0,0),(.62,0),(.676,.092),(.732,.402),(.78,.815),(.8,1),(.843,1),
                      (.903,.928),(.988,1),(1.05,.99),(1.268,.45),(1.438,-.055),(1.65,0)])
        recovery=pulse(t,1.06,1.225,1.28,1.57)
        z=[100*lift]
        dirs=[]; arc=0
        for i,name in enumerate(BODY):
            bone=a.data.bones[name]
            d=bone.tail_local-bone.head_local
            arc+=bone.length
            s=arc/360
            wave=self.shock(t-.295*s)
            z.append(100*lift*(1-smooth(0,199,arc))+max(0,wave)*9.2*sin(pi*s)**2)
            dirs.append(atan2(d.x,d.y)*(1-.45*lift-.55*hit)+
                (.265*lift+.18*recovery)*sin(2*tau*s)+(.31*crouch+.18*wave)*cos(tau*s))
        pts=solve_body(a,dirs,z)
        shift=a.data.bones[BODY[-1]].tail_local-pts[-1]
        # During the rise the posterior contact is held in place. Chest then leads the drop.
        e.set_root_world_offset(a,Vector((shift.x*lift,shift.y*lift-32*hit-8*recovery,100*lift)))
        rots=[]
        for i in range(6):
            pitch=self.strike[i]*hit+[-18,-6,-4,-14,-32,-13][i]*lift
            pitch+=crouch*[8,-29,3,17,11,6][i]+recovery*[-4,6,5,-3,-9,-6][i]
            pitch+=pulse(t,.633,.727,.73,.8)*[3,9,8,9,12,15][i]
            rots.append(angles(pitch,(-4.8*lift+4*recovery-5*crouch)*(1-i*.12),
                               (-6*crouch+3.1*lift-5.6*recovery)*i/5))
        neck(a,rots)
        lid=interp(t,[(0,-2.2),(.085,-11),(.17,1),(.22,30.05),(.25,27.6),(.29,29.9),(.79,29.9),
                      (.81,30.2),(.853,28.4),(.931,29.9),(1.18,29.5),(1.36,-13),(1.51,.9),(1.65,-2.2)])
        mouth(a,lid,pulse(t,.008,.129,1.275,1.537))

def bake(arm,out,export):
    export.EXP_ANIM_DIR=out/'Exports/Animations'
    export.EXP_ANIM_DIR.mkdir(parents=True,exist_ok=True)
    records=[]
    for cls in [Slam,Sweep]:
        motion=cls(arm)
        record=export.bake_and_export_clip(arm,'A_ChestSerpent_'+motion.tag,motion.duration,motion.pose,False)
        act=arm.animation_data.action
        act.use_fake_user=True
        record['events']=motion.events
        for key,sec in motion.events.items():act.pose_markers.new(key).frame=round(sec*60)
        records.append(record)
    bpy.context.scene.frame_set(0)
    return records
