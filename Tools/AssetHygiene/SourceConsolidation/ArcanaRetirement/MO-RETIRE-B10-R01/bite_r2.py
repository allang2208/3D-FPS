"""Bake the coffer slam and spring strike from the retained Bite R2 rig and mesh, in native centimetres.
World distance, damage and replicated attack starts remain owned by ChestSerpentElite.cpp.
"""
import json,sys
from pathlib import Path
from math import atan2,sin,cos,sqrt,pi,tau,exp
import bpy
from mathutils import Vector,Quaternion
sys.path.insert(0,str(Path(__file__).parent))
import export_chest_serpent_ue5_fbx as f
from detail_v8_motion import BODY,angles,orient,SUB
from detail_v9 import FORK
from detail_v8_anatomy import smooth

directory=f.SRC_ROOT/'Bite_R2_20261219'
f.EXP_ANIM_DIR=directory/'Exports/Animations'
master=directory/'BlenderMaster'
for folder in (f.EXP_ANIM_DIR,master):
    folder.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=str(f.SRC_ROOT/'Bite_R2_20261219/BlenderMaster/ChestSerpent_Bite_R2_cm.blend'))
arm=bpy.data.objects['SK_ChestSerpentMimic_Armature']
arm.animation_data_clear()
for n in ['A_ChestSerpent_JawBite','A_ChestSerpent_LungeBite']:
    bpy.data.actions.remove(bpy.data.actions[n],do_unlink=True)
arm.data.pose_position='POSE'
scene=bpy.context.scene
scene.timeline_markers.clear()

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

class Strike:
    def __init__(self,long):
        self.long=long
        self.name='A_ChestSerpent_'+('LungeBite' if long else 'JawBite')
        self.duration=1.30 if long else 1.15
        self.start=.36 if long else .30
        self.contact=.53 if long else .44
        self.audio=.50 if long else .41
        self.sign=-1 if long else 1
        seconds=[i/SUB for i in range(round(self.duration*SUB)+1)]
        self.load=follower([pulse(t,.015,self.start-.074,self.start-.05,self.contact-.053) for t in seconds],6.5,.87)
        self.tear=follower([pulse(t,self.contact+.047,self.contact+.182,self.contact+.197,self.contact+.39) for t in seconds],6.9,.68)
        self.brace=follower([pulse(t,.015,self.start-.075,self.start-.046,self.contact+.11) for t in seconds],4.8,.83)
        self.kick=follower([pulse(t,self.contact-.042,self.contact,self.contact+.01,self.contact+.083) for t in seconds],10.8,.49)
        self.lid=follower([pulse(t,self.contact+.246,self.contact+.392,self.contact+.414,self.duration-.057) for t in seconds],6.4,.58)

    def sample(self,curve,t):
        return curve[min(len(curve)-1,max(0,round(t*SUB)))]

    def jaw(self,a,t):
        h=self.contact
        start=self.start
        # Keep gape until the last few frames, then close through the attack cue.
        # Half-frame plateau covers both the floor and ceil sample of server contact.
        gape=-41.5 if self.long else -37.5
        hinge=interp(t,[(0,-2.2),(.060,1.2),(start-.123,-17.5),(start-.012,gape),
            (h-.102,gape+1.5),(h-.069,-31.),(h-.044,-12.),(h-.023,15.5),
            (h-.008,30.05),(h+.010,30.05),(h+.041,27.3),(h+.078,29.65),
            (h+.189,29.1),(h+.242,26.2),(h+.293,8.),(h+.388,-7.2),
            (self.duration-.125,-.2),(self.duration,-2.2)])
        hinge-=5.6*self.sample(self.lid,t)*(1-smooth(self.duration-.135,self.duration,t))
        orient(a,'chest_lid',Quaternion((1.,0.,0.,0.)),angles(hinge,0,0))
        # Slide down into the bed before propulsion. Keep both tips clear through the wrench.
        tuck=pulse(t,.014,start-.10,h+.326,self.duration-.052)
        tongue=a.pose.bones['tongue_01']
        scale=.57-.34*tuck
        tongue.scale=Vector((scale,)*3)
        delta=Vector((0,9.3-5.6*tuck,4.25-7.25*tuck))
        tongue.location=tongue.bone.matrix_local.to_quaternion().inverted() @ delta
        parent=Quaternion((1.,0.,0.,0.))
        settle=pulse(t,h+.33,self.duration-.16,self.duration-.155,self.duration)
        for i in range(4):
            rot=angles(i*(tuck*1.24+1.6*settle),0,i*self.sign*settle*.74)
            orient(a,f'tongue_{i+1:02}',parent,rot)
            parent=rot
        for side,name in FORK.items():
            orient(a,name,parent,angles(6*tuck+side*2*settle,0,-9.4*side))

    def spine(self,a,t):
        h=self.contact
        wind=self.sample(self.load,t)
        release=self.sample(self.tear,t)
        shock=self.sample(self.kick,t)
        # Fold backwards into a loaded S, strike, recoil then pull the clenched jaws aside.
        throw=interp(t,[(0,0),(self.start-.039,0),(self.start+.016,.079),
                  (h-.054,.70),(h-.008,1),(h+.017,1),(h+.074,.88),
                  (h+.146,.71),(h+.247,.24),(h+.32,-.071),
                  (self.duration-.108,.036),(self.duration,0)])
        forward=(32 if self.long else 43)*throw-(26 if self.long else 19)*wind
        # Short rig compression only: never bake the controller's 70..185 cm swept lunge.
        f.set_root_world_offset(a,Vector((self.sign*(5.5*release-3*wind),-forward,0)))
        parent=Quaternion((1.,0.,0.,0.))
        load_pitch=([9,-31,-36,16,6,5] if self.long else [-6,-27,-18,6,-9,-12])
        impact_pitch=([2,28,29,20,8,7] if self.long else [1,22,23,15,7,6])
        wrench_pitch=([-2,0,-4,-6,-15,-20] if self.long else [2,3,0,-2,-7,-10])
        for i,name in enumerate(['neck_01','neck_02','neck_03','neck_04','neck_05','chest_lower']):
            u=i/5
            drag=(1-u)*.027
            tear=self.sample(self.tear,t-drag)
            power=self.sample(self.load,t+.023*(1-u))*(1-smooth(self.start,h-.014,t))
            follow=pulse(t,h+.26,h+.399,h+.407,self.duration-.03)
            kick=self.sample(self.kick,t-.007*(5-i))
            pitch=load_pitch[i]*power+impact_pitch[i]*throw+wrench_pitch[i]*tear
            pitch+=kick*(1.2+3.3*u)+follow*2.4*u
            roll=self.sign*((-4-7*u)*power+(4.3+9.8*u)*tear-4.6*u*follow)
            yaw=self.sign*((-4.-5.3*u)*power+(3.+(15 if self.long else 21)*u)*tear-6.6*u*follow)
            rest=1-smooth(self.duration-.065,self.duration,t)
            world=angles(pitch*rest,roll*rest,yaw*rest)
            orient(a,name,parent,world)
            parent=world
        # Fixed-length shoulder-to-tip solution. The tail remains grounded and counters
        # the head turn, with the shock reaching progressively more distant links later.
        bones=a.data.bones
        pts=[bones[BODY[0]].head_local.copy()]
        for i,name in enumerate(BODY):
            b=bones[name]
            d=b.tail_local-b.head_local
            planar=sqrt(d.x*d.x+d.y*d.y)
            q=(i+.5)/len(BODY)
            brace=self.sample(self.brace,t-q*.095)
            wave=self.sample(self.kick,t-.204*q)
            counter=self.sample(self.tear,t-.137*q)
            yaw0=atan2(d.x,d.y)
            angle=yaw0*(1+.39*brace-.72*throw)
            fade=1-smooth(self.duration-.138,self.duration,t)
            angle+=fade*((.36*brace-.17*wave)*cos(tau*q-.23)+self.sign*.34*counter*sin(tau*q+.91))
            angle+=fade*(.13*wave-.17*counter)*q*q
            pts.append(pts[-1]+Vector((planar*sin(angle),planar*cos(angle),d.z)))
        f.solve_chain_world_targets(a,BODY,pts,[Vector((0,0,1))]*len(BODY))

    def pose(self,a,u):
        f.reset_pose(a)
        t=u*self.duration
        self.spine(a,t)
        self.jaw(a,t)

clips=[]
for long in (True,False):
    s=Strike(long)
    record=f.bake_and_export_clip(arm,s.name,s.duration,s.pose,False)
    act=arm.animation_data.action
    act.use_fake_user=True
    # Retain a separate action-local timing sheet for each clip.
    record['events']={'aim_lock':s.start,'audio':s.audio,'contact':s.contact,'tear':s.contact+.19,'release':s.contact+.285}
    for label,ts in record['events'].items():
        act.pose_markers.new(label).frame=round(ts*60)
    clips.append(record)
scene.frame_set(0)
bpy.ops.wm.save_as_mainfile(filepath=str(master/'ChestSerpent_Bite_R2_cm.blend'),relative_remap=True)
(directory/'clips.json').write_text(json.dumps(clips,indent=2),encoding='utf8')
