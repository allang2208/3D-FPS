"""Fit role-specific arms and legs to original performance timing. Preserve UE bind lengths."""
from pathlib import Path
import bpy,numpy as np,math,json,sys
from mathutils import Matrix
sys.path.insert(0,str(Path(__file__).resolve().parent))
import polish_scientist_research_motions as lib
from inspect_fit_r6 import targets,M,R
from skin_r6 import apply,OUT
lib.MASTERS_DIR=OUT
flip=np.diag([1.,-1.,1.,1.])
X=np.array([1.,0.,0.])
def smooth(a,b,t):
    t=np.clip((t-a)/(b-a),0,1)
    return t*t*(3-2*t)
def frame(axis,cross):
    z=lib.unit(axis); y=lib.unit(np.cross(z,cross))
    return np.column_stack((np.cross(y,z),y,z))
def eul(x=0,y=0,z=0):return lib.euler_xyz_to_rotmat(*np.radians([x,y,z]))
def point(p,k):return p[ids[k],:3,3]
def rotation(p,k):return p[ids[k],:3,:3]
def setmat(p,k,v,A):
    p[ids[k],:3,:3]=A
    p[ids[k],:3,3]=v
def offset(a,b):return point(bind,b)-point(bind,a)
def follow(p,parent,child):
    return point(p,parent)+rotation(p,parent)@offset(parent,child)
def chain(p,a,b,target,hinge):
    # Align the long axis and explicit hinge normal; no shortest-arc roll at high flexion.
    rot=frame(target,hinge)@frame(offset(a,b),X).T
    p[ids[a],:3,:3]=rot
    p[ids[b],:3,3]=follow(p,a,b)
def leg(p,side,d,goal,shoe,yaw):
    hip,knee,ankle,toe=[key+'_'+side for key in ('thigh','calf','foot','ball')]
    A=follow(p,'pelvis',hip);p[ids[hip],:3,3]=A
    u=np.linalg.norm(offset(hip,knee));l=np.linalg.norm(offset(knee,ankle))
    v=goal-A;length=np.clip(np.linalg.norm(v),abs(u-l)+.01,u+l-.06)
    axis=lib.unit(v)
    # Keep each knee in line with its own boot. Solve in the local flexion plane.
    sideaxis=np.array([math.cos(yaw),math.sin(yaw),0.])
    forward=np.array([-math.sin(yaw),math.cos(yaw),0.])
    pole=forward+.065*d*sideaxis
    pole=lib.unit(pole-axis*(axis@pole))
    along=(u*u-l*l+length*length)/(2*length)
    middle=A+axis*along+pole*math.sqrt(max(0.,u*u-along*along))
    hinge=lib.unit(np.cross(axis,pole))
    chain(p,hip,knee,middle-A,hinge)
    chain(p,knee,ankle,axis*length+A-middle,hinge)
    p[ids[ankle],:3,:3]=shoe
    setmat(p,toe,follow(p,ankle,toe),shoe)
    return float(np.linalg.norm(point(p,ankle)-goal))
def chairplan(f):
    # The capsule covers 75 cm. Six compact side steps keep the feet underneath
    # the hips as the leading leg rounds the front corner of the chair.
    x=75*f
    down=smooth(.66,1,f)
    goals=[]
    for i in [0,1]:
        d=1 if i else -1
        a=smooth(.008+.13*i,.144+.13*i,f)
        u=smooth(.268+.13*i,.408+.13*i,f)
        v=smooth(.53+.13*i,.67+.13*i,f)
        travel=16*a+30*u+29*v
        forward=28*a+11*u+4*v
        lift=4.8*sum(math.sin(math.pi*q)**1.4 for q in (a,u,v))
        goals.append(np.array([d*14.4+x-travel,forward-2.8,10.8+lift]))
    pelvis=np.array([x-8*smooth(.065,.22,f)-30*smooth(.285,.535,f)-37*smooth(.54,.80,f), (22*smooth(.035,.27,f)+13*smooth(.28,.51,f))*(1-down),95.8-36.8*down])
    # Respect rig reach, never scale a shin to reach a ground goal.
    for i,g in enumerate(goals):
        D=g[:2]-pelvis[:2]-np.array([10.6 if i else -10.6,.2])
        pelvis[2]=min(pelvis[2],4+g[2]+math.sqrt(max(0,80.6**2-D@D)))
    return pelvis,goals
def arms(p,name,f):
    doc='_' not in name
    male=name.startswith('Male')
    sky=name.endswith('ObserveSky')
    think=name.endswith(('PonderChin','PonderStudy'))
    book=name.endswith(('SurveyNotes','ReadLedger'))
    # Each joint has a distinct onset, hold and release, while head/torso come from the selected take.
    for side,d in [('l',1),('r',-1)]:
        dominant=d<0
        engage=dominant and (sky or think) or book
        def env(delay):
            return smooth(.045+delay,.30+delay,f)*smooth(.96+delay,.71+delay,f) if engage else 0.
        t=f*math.tau
        a=env(0);b=env(.027);c=env(.04)
        breath=math.sin(2*t+.4*d);free=math.sin(t+.6*d)
        cl,arm,fore,hand=[k+'_'+side for k in ('clavicle','upperarm','lowerarm','hand')]
        chest=rotation(p,'spine_05')
        # Re-seat the scapula before lifting the elbow, with a light shrug on inhale.
        shrug=a*(6.5 if think else 8. if sky else 3.)+.75*breath
        setmat(p,cl,follow(p,'spine_05',cl),chest@eul(0,-d*(2+shrug),d*(2+a*11)))
        p[ids[arm],:3,3]=follow(p,cl,arm)
        alpha0=4. if doc else 10. if male else 7.
        beta0=11. if doc else 23. if male else 20.
        alpha1=31 if think else 39 if sky and doc else 64 if sky else 28
        beta1=156 if think else 115 if sky and doc else 135 if sky else 103 if male and dominant else 90
        if male and d>0:
            alpha0=25.
            beta0=41.
        if male and sky:alpha1=44.
        if doc and sky:
            alpha1=53.
            beta1=139.
        alpha=alpha0+(alpha1-alpha0)*a+1.7*free+a*3.5*math.sin(2*t+.85)
        beta=beta0+(beta1-beta0)*b+2*math.sin(t+.12)+b*(4*math.sin(2*t-.4)+ (3*math.sin(7*t) if book and dominant else 0))
        lateral=(.37 if doc else .55 if male else .49)*(1-.31*a)+.025*breath
        if not doc:
            lateral+=.19 if male else .09
            if male and d>0:lateral+=.18*(1-a)
        if male and dominant and book:lateral+=.11*a
        if male and dominant and sky:lateral+=.08*a
        if doc and sky and dominant:lateral+=.19*a
        inward=.65 if think else .22 if sky else .62
        sweep=(.14 if doc else .30 if male else .23)*(1-b)-inward*b
        if book and male and dominant:sweep+=.1*b*math.sin(8*t)
        if male and not dominant:sweep+=.12*(1-b)
        if sky:sweep+=.15*b*math.sin(t-.2)
        # Vary only sagittal flexion at the elbow; axial twist is shared with shoulder.
        axis1=np.array([d*lateral,math.sin(math.radians(alpha)),-math.cos(math.radians(alpha))])
        axis2=np.array([d*sweep,math.sin(math.radians(beta)),-math.cos(math.radians(beta))])
        norm=np.cross(lib.unit(axis1),lib.unit(axis2))
        norm[0]=abs(norm[0])
        elbowaxis=lib.unit(.84*X+.16*norm)
        chain(p,arm,fore,axis1,elbowaxis)
        chain(p,fore,hand,axis2,elbowaxis)
        roll=d*(4*math.sin(t-.8)+(10 if book else -8)*c)
        wrist=(3*math.sin(t+.5*d)+(-13 if think else -6)*c)
        Rfore=rotation(p,fore)
        finger=(np.array([d*1.4,4.,-12]) if doc else np.array([-1.,9.,-22.]) if male and d>0 else np.array([d*5.,6.,-13.]))
        aim=lib.unit(axis2)
        if book:
            aim=lib.unit((1-c)*aim+c*np.array([-.82*d,.57,-.14 if d>0 else -.38]))
        if think:aim=lib.unit((1-c)*aim+c*np.array([.34,-.13,.95]))
        if sky:aim=lib.unit((1-c)*aim+c*np.array([.12,.62,.78]))
        align=lib.rot_from_vec_to_vec(lib.unit(Rfore@finger),aim)
        p[ids[hand],:3,:3]=lib.axis_angle_mat3(aim,math.radians(roll))@align@Rfore
def solve(name):
    global ids,bind
    role=name.split('_')[0] if '_' in name else 'Doctor'
    bpy.ops.wm.open_mainfile(filepath=str(targets[name]))
    rig=next(o for o in bpy.context.scene.objects if o.type=="ARMATURE")
    mesh=next(o for o in bpy.context.scene.objects if o.type=="MESH" and o.name.startswith("SK_"))
    apply(mesh,role)
    sc=bpy.context.scene
    total=sc.frame_end
    paths=set()
    for key in ["head","hand_l","hand_r","ball_l","ball_r"]:
        bone=rig.data.bones[key]
        paths.update([key]+[b.name for b in bone.parent_recursive])
    keys=[b.name for b in rig.data.bones if b.name in paths]
    inv={k:rig.data.bones[k].matrix_local.inverted() for k in keys}
    source=[]
    for f in range(1,total+1):
        sc.frame_set(f)
        source.append({k:flip@np.asarray(rig.pose.bones[k].matrix@inv[k])@flip for k in keys})
    bones,bind,ids,children=lib.extract_bind_from_rig(rig)
    chair=name in ['SitDown','SeatedWork','StandUp']
    stair=name in ['Rise','Descent']
    if stair:stairs=np.load(M/'R5'/(name+'.npz'))['goals']
    last={};res=[]
    for f,src in enumerate(source):
        ratio=f/(total-1)
        p=bind.copy()
        for k,i in ids.items():
            if k in src:p[i]=src[k]@bind[i]
        if stair or chair:
            if chair:
                q=1-ratio if name=='StandUp' else 1. if name=='SeatedWork' else ratio
                hip,goals=chairplan(q)
                delta=hip-point(p,'pelvis')
                p[1:,:3,3]+=delta
            for k,side in enumerate(['r','l']):
                d=-1 if k==0 else 1
                if stair:
                    x,y,z,yaw,angle,u=stairs[f,k]
                    goal=np.array([x,y,z])
                    shoe=lib.euler_xyz_to_rotmat(angle,0,yaw)
                else:yaw=0.;shoe=np.eye(3);goal=goals[k]
                res.append(leg(p,side,d,goal,shoe,yaw))
        else:arms(p,name,ratio)
        desired={}
        for k,i in ids.items():
            pb=rig.pose.bones[k]
            rest=pb.bone.matrix_local
            goal=Matrix((flip@p[i]@np.linalg.inv(bind[i])@flip).tolist())@rest
            desired[k]=goal
            rel=rest.inverted_safe()@goal if not pb.parent else rest.inverted_safe()@pb.parent.bone.matrix_local@desired[pb.parent.name].inverted_safe()@goal
            rot=rel.to_quaternion()
            if k in last:rot.make_compatible(last[k])
            last[k]=rot.copy()
            pb.rotation_mode='QUATERNION';pb.rotation_quaternion=rot
            pb.keyframe_insert("rotation_quaternion",frame=f+1)
            if k=="pelvis":
                pb.location=rel.translation
                pb.keyframe_insert("location",frame=f+1)
    action="A_Obs_Scientist_R6_"+name if role=="Doctor" else "A_Obs_Asst"+role+"_R6_"+name.split("_")[1]
    rig.animation_data.action.name=action
    lib.export_action(rig,action)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(name+".blend")),copy=True,relative_remap=True)
    print("DONE",name,"residual",max(res or [0]),flush=True)
    (R/(name+'_residual.json')).write_text(json.dumps(res))
for n in sys.argv[sys.argv.index('--')+1:]:solve(n)
