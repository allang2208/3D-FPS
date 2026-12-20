"""GroundSlam: support-relative centreline with one common pitch across the neck junction."""
from pathlib import Path
import sys,json,math,shutil,bpy
from math import sin,cos,pi,tau,sqrt,radians,degrees,atan2
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).parent))
from attacks_v14 import BODY,NECK,angles,neck,mouth,pulse,interp,smooth,step_dynamics,Slam
import export_chest_serpent_ue5_fbx as e
out=e.SRC_ROOT/'V15_20261219'
previous=e.SRC_ROOT/'V14_20261219'
e.EXP_ANIM_DIR=out/'Exports/Animations'
for d in (e.EXP_ANIM_DIR,out/'BlenderMaster'):d.mkdir(parents=True,exist_ok=True)
shutil.copy2(previous/'links.json',out/'links.json')
bpy.ops.wm.open_mainfile(filepath=str(previous/'BlenderMaster/ChestSerpent_V14_cm.blend'))
scene=bpy.context.scene
arm=bpy.data.objects['SK_ChestSerpentMimic_Armature']
arm.animation_data_clear()
old=bpy.data.actions['A_ChestSerpent_GroundSlam']
old.name='GroundSlam_V14_reference'
old.use_fake_user=True

class Lift(Slam):
    events={'seal':.22,'apex':37/60,'drop':.65,'contact':.8,'bounce':.90,'rise':1.065,'release':1.24}
    def __init__(self,a):
        super().__init__(a)
        self.ref=[]
        arc=0
        for name in BODY:
            b=a.data.bones[name]
            d=b.tail_local-b.head_local
            self.ref.append((b.length,arc+.5*b.length,atan2(d.x,d.y),math.asin(-d.z/b.length)))
            arc+=b.length
        self.origin=a.data.bones[BODY[0]].head_local.copy()
        self.rear=a.data.bones[BODY[-1]].tail_local.copy()
        self.nrest=[]
        for name in NECK[:5]:
            b=a.data.bones[name]
            v=b.tail_local-b.head_local
            self.nrest.append((v,degrees(atan2(v.z,-v.y))))
        self.ring=step_dynamics(self.duration,[(1,(.791,.808,.828,.907))],5.2,.63)

    def pose(self,a,u):
        t=u*self.duration
        e.reset_pose(a)
        # Compress while the lid shuts. The lift angles form a ramp, not an eased height field.
        tuck=pulse(t,0,.133,.165,.40)
        rise=interp(t,[(0,0),(.158,0),(.225,.052),(.35,.40),(.477,.817),(.558,.978),
                       (37/60,1),(.648,.986),(.71,.76),(.759,.366),(.790,.081),(.8,0),(1.65,0)])
        fire=interp(t,[(0,0),(.595,0),(.653,.058),(.721,.33),(.765,.709),(.791,.929),
                       (.800,1),(.84,1),(.90,.934),(.992,.997),(1.045,.984),
                       (1.168,.735),(1.327,.18),(1.445,-.024),(1.65,0)])
        extend=1-(1-smooth(.17,.485,t))*(1-smooth(.50,.66,t))
        extend*=1-smooth(.598,.8,t)
        recover=pulse(t,1.038,1.216,1.25,1.535)
        # Feed the load into the posterior body without translating the tail across the floor.
        shoulder=pulse(t,.163,.302,.336,.522)
        euler=[];horizontal=[];dzs=[]
        def ripple(distance):
            q=distance/360
            return 7.4*max(0,self.ring(t-.00088*distance))*sin(pi*min(1,q))**2
        arc=0
        for i,(L,s,yaw,baseline) in enumerate(self.ref):
            q=s/360
            liftzone=1-smooth(77,180,s)
            align=1-smooth(65,203,s)
            theta=radians(63.5)*liftzone*rise+baseline*(1-liftzone*rise)
            wave=self.ring(t-.00084*s)
            theta+=radians(10.5)*shoulder*(1-smooth(0,87,s))
            dz=-L*sin(theta)+ripple(arc+L)-ripple(arc)
            arc+=L
            horizontal.append(sqrt(max(0.,L*L-dz*dz)))
            dzs.append(dz)
            straighten=align*extend
            direction=yaw*(1-.78*fire)*(1-straighten)+.056*straighten
            direction+=(.16*tuck+.104*recover)*sin(tau*q)
            direction+=.059*wave*sin(2*tau*q)*(1-smooth(1.17,1.42,t))
            euler.append(direction)
        # Distribute lateral correction over the support instead of yawing the foot of the neck.
        tip_drag=3.8*self.ring(t-.282)
        lateral=self.rear.x-self.origin.x+3.6*tuck-2.1*rise+tip_drag
        for _ in range(3):
            residual=lateral-sum(r*sin(d) for r,d in zip(horizontal,euler))
            profile=[.16+.84*smooth(60,181,s) for _,s,_,_ in self.ref]
            correction=residual/sum(r*cos(d)*w for r,d,w in zip(horizontal,euler,profile))
            euler=[d+correction*w for d,w in zip(euler,profile)]
        pts=[self.origin.copy()]
        for d,r,z in zip(euler,horizontal,dzs):
            pts.append(pts[-1]+Vector((sin(d)*r,cos(d)*r,z)))
        e.solve_chain_world_targets(a,BODY,pts,[Vector((0,0,1))]*len(BODY))
        root_shift=self.rear-pts[-1]
        root_shift.x-=tip_drag
        e.set_root_world_offset(a,root_shift)
        # Solve absolute neck directions, accounting for the very different rest angles.
        rots=[]
        for i,(vec,rest) in enumerate(self.nrest):
            target=[63.5,64,65,61,25][i]
            pitch=(rest-target)*extend+self.strike[i]*fire
            pitch+=tuck*[4,-7,-3,11,6][i]+recover*[-2,2,3,-1,-4][i]
            pitch+=shoulder*[1.9,18,5,-3,-3][i]
            # Interpolate in direction space through the drop; a second envelope here
            # would reintroduce a horizontal shelf between the two skeletal chains.
            on_drop=smooth(.578,.637,t)*(1-smooth(.8,.84,t))
            pitch+=(rise*(rest-target)+(1-rise)*self.strike[i]-pitch)*on_drop
            # A small lag at the collar keeps the coffer's mass perceptible.
            pitch+=pulse(t,.629,.724,.728,.795)*[0,1.1,2.5,4,7.5][i]
            rot=angles(pitch,0,0)
            projected=rot@vec
            planar=math.hypot(projected.x,projected.y)
            heading=-euler[0] if i<4 else -.055
            aligned=Vector((planar*sin(heading),-planar*cos(heading),projected.z))
            swing=projected.rotation_difference(aligned)
            rot=angles(0,-tuck*2.8+recover*1.55,-tuck*1.2)@swing.slerp(angles(0,0,0),1-extend)@rot
            rots.append(rot)
        pitch=interp(t,[(0,0),(.155,9),(.36,-2),(.59,-9),(.634,-8),(.732,9),
                        (.783,2.55),(.8,0),(.84,0),(.908,-2),(.99,0),(1.244,-4),(1.428,1.7),(1.65,0)])
        rots.append(angles(pitch,-2.2*tuck+1.75*rise+1.65*recover,-3*tuck-1.4*rise+2.2*recover))
        neck(a,rots)
        lid=interp(t,[(0,-2.2),(.081,-9),(.17,.5),(.22,30.05),(.255,27.9),(.31,29.9),
                      (.79,29.9),(.805,30.2),(.85,28.6),(.946,29.9),(1.18,29.5),(1.355,-10),(1.49,.9),(1.65,-2.2)])
        mouth(a,lid,pulse(t,.008,.129,1.275,1.537))

motion=Lift(arm)
record=e.bake_and_export_clip(arm,'A_ChestSerpent_GroundSlam',motion.duration,motion.pose,False)
new=arm.animation_data.action
new.use_fake_user=True
record['events']=motion.events
for key,sec in motion.events.items():new.pose_markers.new(key).frame=round(sec*60)
scene.frame_set(0)
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(out/'BlenderMaster/ChestSerpent_V15_cm.blend'),relative_remap=True)
(out/'export.json').write_text(json.dumps(record,indent=2))
