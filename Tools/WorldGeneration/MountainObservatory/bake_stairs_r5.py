"""Bake the two R5 Colab takes onto the actual R4 robe. No flat-walk base or planted-idle envelope."""
import math,sys,bpy,json,numpy as np
from mathutils import Matrix,Vector
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import polish_scientist_research_motions as lib
root=Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/MountainObservatory/Motion/R5")
review=Path("F:/FPSGAMEData/ArtReviews/MountainObservatory/ResearchR5_20261219")
lib.MASTERS_DIR=root
flip=np.diag([1.,-1.,1.,1.])
def run(clip):
    src=np.load(root/(clip+".npz"))
    joints,hips,goals,fw,up=[src[k] for k in ("j","hips","goals","fw","up")]
    uphill=clip=="Rise"
    bpy.ops.wm.open_mainfile(filepath=str(root.parent/"R4/StandingIdle.blend"))
    rig=bpy.data.objects["Armature"]
    bones,bind,ids,children=lib.extract_bind_from_rig(rig)
    sc=bpy.context.scene
    sc.render.fps=60
    sc.frame_start=1;sc.frame_end=len(joints)
    prev={}
    misses=[]
    def rotate(bone,r):
        i=ids[bone]
        v=pose[i,:3,3].copy()
        M=np.eye(4);M[:3,:3]=r;M[:3,3]=v-r@v
        stack=[i]
        while stack:
            k=stack.pop()
            pose[k]=M@pose[k]
            stack.extend(children[k])
    def turn(bone,x,y,z):rotate(bone,lib.euler_xyz_to_rotmat(x,y,z))
    def at(name):return pose[ids[name],:3,3]
    def aim(a,b,v):rotate(a,lib.rot_from_vec_to_vec(lib.unit(at(b)-at(a)),lib.unit(np.asarray(v))))
    def direct(foot,side,target,knee):
        hip,calf,ankle=["thigh_"+foot,"calf_"+foot,"foot_"+foot]
        x,y,z,yaw,angle,u=target
        goal=np.array([x,y,z])
        start=at(hip).copy()
        A=np.linalg.norm(at(calf)-start);B=np.linalg.norm(at(ankle)-at(calf))
        line=goal-start;axis=lib.unit(line)
        distance=np.clip(np.linalg.norm(line),abs(A-B)+.05,A+B-.07)
        pole=np.array([np.clip(.11*side+.015*knee[0],-.26,.26)-.33*yaw,1.,0.])
        pole=lib.unit(pole-axis*(axis@pole))
        offset=(A*A-B*B+distance*distance)/(2*distance)
        center=start+axis*offset+pole*math.sqrt(max(0.,A*A-offset**2))
        aim(hip,calf,center-start);aim(calf,ankle,goal-at(calf))
        rot=lib.euler_xyz_to_rotmat(angle,0.,yaw)
        rotate(ankle,rot@pose[ids[ankle],:3,:3].T)
        misses.append(float(np.linalg.norm(goal-at(ankle))))
    def yaw(v):return math.atan2(v[1],v[0])
    def tilt(v):return -math.atan2(v[2],v[0])
    for f,j in enumerate(joints):
        pose=bind.copy()
        pose[1:,:3,3]+=hips[f]
        hip=j[1]-j[2]
        shoulder=j[16]-j[17]
        torso=j[12]-j[0]
        hrot=np.array([-.045,tilt(hip)*.78,yaw(hip)*.88])
        chest=np.array([-np.clip(math.atan2(torso[1],torso[2]),.02,.32)*.94,
                        .54*math.atan2(torso[0],torso[2])+.46*tilt(shoulder),
                        .84*yaw(shoulder)])
        turn("pelvis",*hrot)
        for spine,amount in enumerate([.17,.25,.27,.21,.1],1):
            turn(f"spine_{spine:02}",*((chest-hrot)*amount))
        gaze=fw[f,15]
        pitch=np.clip(math.asin(float(np.clip(gaze[2],-.95,.95)))*(.62 if uphill else .48)-chest[0],-.32,.18)
        glance=np.clip(-math.atan2(gaze[0],gaze[1])-chest[2],-.33,.33)
        for neck,w in [("neck_01",.27),("neck_02",.31),("head",.42)]:
            turn(neck,pitch*w,np.clip(up[f,15,0],-.2,.2)*.5*w,glance*w)
        for side,d,sh,el,wr in [("l",1,16,18,20),("r",-1,17,19,21)]:
            upper=lib.unit(j[el]-j[sh]);fore=lib.unit(j[wr]-j[el])
            # Use measured arm swing, preserving the R4 lateral room for the satchel.
            turn("clavicle_"+side,0.,-d*(.032+np.clip((j[sh,2]-j[12,2]+8)*.012,-.022,.045)),
                 d*float(np.clip(upper[1]*.13,-.11,.11)))
            arm,low,hand=["upperarm_"+side,"lowerarm_"+side,"hand_"+side]
            lateral=np.clip(.37+.26*(d*upper[0]-.17),.35,.51)
            armAngle=np.clip(math.atan2(upper[1],-upper[2])*.78+.105,-.46,.52)
            foreAngle=np.clip(math.atan2(fore[1],-fore[2])*.88+.07,armAngle+.10,1.08)
            aim(arm,low,[d*lateral,math.sin(armAngle),-math.cos(armAngle)])
            outward=np.clip(.15+.38*(d*fore[0]-.11),.115,.25)
            aim(low,hand,[d*outward,math.sin(foreAngle),-math.cos(foreAngle)])
            turn(hand,.14*fore[1],.09*fw[f,wr,0],.12*fw[f,wr,2])
            direct(side,d,goals[f,1 if d==1 else 0],j[4 if d==1 else 5]-j[1 if d==1 else 2])
        desired={}
        for i,b in enumerate(bones):
            key=b['name']
            bone=rig.pose.bones[key]
            bone.rotation_mode="QUATERNION"
            rest=bone.bone.matrix_local
            goal=Matrix((flip@pose[i]@np.linalg.inv(bind[i])@flip).tolist())@rest
            desired[key]=goal
            if bone.parent:
                basis=rest.inverted_safe()@bone.parent.bone.matrix_local@desired[bone.parent.name].inverted_safe()@goal
            else:basis=rest.inverted_safe()@goal
            q=basis.to_quaternion()
            if key in prev:q.make_compatible(prev[key])
            prev[key]=q.copy()
            bone.rotation_quaternion=q
            bone.keyframe_insert("rotation_quaternion",frame=f+1)
            if key=="pelvis":
                bone.location=basis.translation
                bone.keyframe_insert("location",frame=f+1)
    name="A_Obs_Scientist_R5_"+clip
    rig.animation_data.action.name=name
    lib.export_action(rig,name)
    bpy.ops.wm.save_as_mainfile(filepath=str(root/(clip+".blend")),copy=True,relative_remap=True)
    print(clip,"IK max residual (cm)",max(misses),flush=True)
    (review/(clip+"_ik.json")).write_text(json.dumps(misses))
for label in ("Rise","Descent"):run(label)
