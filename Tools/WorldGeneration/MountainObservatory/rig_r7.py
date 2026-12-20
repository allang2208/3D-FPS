"""Recenter male field-researcher cuffs on the unmodified modular skeleton."""
from pathlib import Path
import bpy,numpy as np,sys,math,json
from mathutils import Matrix
sys.path.insert(0,str(Path(__file__).parent))
import polish_scientist_research_motions as lib
import skin_r6
out=Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/MountainObservatory/Motion/R7")
rev=Path("F:/FPSGAMEData/ArtReviews/MountainObservatory/ResearchR7_20261219")
base=out.parent/"R6"
lib.MASTERS_DIR=out
def ease(a,b,t):
    q=np.clip((t-a)/(b-a),0.,1.)
    return q*q*(3.-2.*q)
def frame(unit,normal):
    z=lib.unit(unit)
    y=lib.unit(np.cross(z,normal))
    return np.column_stack([np.cross(y,z),y,z])
def rotblend(a,b,u):
    return np.array(Matrix(a.tolist()).to_quaternion().slerp(Matrix(b.tolist()).to_quaternion(),float(u)).to_matrix())
def rx(angle):return lib.euler_xyz_to_rotmat(math.radians(angle),0,0)
tilt=rx(16)
flip=np.diag([1.,-1.,1.,1.])
def fit(mesh,rig):
    v=np.array([x.co[:] for x in mesh.data.vertices])*[1,-1,1]
    groups=[x.name for x in mesh.vertex_groups]
    w=np.zeros((len(v),len(groups)))
    for p in mesh.data.vertices:
        for g in p.groups:w[p.index,g.group]=g.weight
    results={}
    for s,d in [('l',1),('r',-1)]:
        E0=np.array([28.,-.2,112.8] if s=='l' else [-31.6,-.4,115.5])
        W0=np.array([39.65,15.5,91.8] if s=='l' else [-44.0,12.4,99.8])
        end=np.array([40.95,22.2,78.5] if s=='l' else [-47.95,18.5,86.4])
        E,W=[np.asarray(rig.data.bones[key+'_'+s].head_local)*[1,-1,1] for key in ('lowerarm','hand')]
        t0=lib.unit(W0-E0)
        t1=lib.unit(W-E)
        A=lib.rot_from_vec_to_vec(t0,t1)
        along=(v-W0)@t0
        # Fit the sleeve on its long axis. The palm and all digits move as ONE rigid island.
        ax=(v-W0)@A.T
        target=ax+W+np.minimum(0.,along[:,None])*t1*(np.linalg.norm(W-E)/np.linalg.norm(W0-E0)-1)
        i,j,k=[groups.index(n+'_'+s) for n in ('upperarm','lowerarm','hand')]
        weight=w[:,[i,j,k]].sum(1)
        u=ease(-36,-10,along)*ease(.30,.97,weight)
        pts=np.flatnonzero(u>.00001)
        for index in pts:
            n=int(index)
            p=mesh.data.vertices[n]
            p.co=(v[n]+(target[n]-v[n])*u[n])*[1,-1,1]
            amt=ease(-11.,-.85,along[n])
            if along[n]<-12:continue
            for z in [a.group for a in p.groups]:mesh.vertex_groups[z].remove([n])
            if amt<1.:mesh.vertex_groups[j].add([n],1-amt,'REPLACE')
            if amt>0.:mesh.vertex_groups[k].add([n],amt,'REPLACE')
        results[s]=(A@(end-W0),A@np.array([-d,0,0.]))
    mesh.data.update()
    return results
def mesh_export():
    bpy.ops.wm.open_mainfile(filepath=str(base/'Male.blend'))
    rig=bpy.data.objects["root"];mesh=bpy.data.objects["SK_Obs_AssistantMale_Body"]
    fit(mesh,rig)
    rig.animation_data_clear()
    for pb in rig.pose.bones:pb.matrix_basis=Matrix.Identity(4)
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action="DESELECT");mesh.select_set(True);rig.select_set(True)
    bpy.context.view_layer.objects.active=rig
    bpy.ops.export_scene.fbx(filepath=str(out/'SK_Obs_AssistantMale_Body_R7.fbx'),use_selection=True,object_types={'ARMATURE','MESH'},use_mesh_modifiers=False,mesh_smooth_type='FACE',add_leaf_bones=False,bake_anim=False,axis_forward='-Y',axis_up='Z',apply_unit_scale=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(out/'Male.blend'),copy=True,relative_remap=True)
def run(n):
    bpy.ops.wm.open_mainfile(filepath=str(base/("Male_"+n+".blend")))
    rig=bpy.data.objects["root"];mesh=bpy.data.objects["SK_Obs_AssistantMale_Body"]
    palms=fit(mesh,rig)
    sc=bpy.context.scene
    keys=['upperarm_l','lowerarm_l','hand_l','upperarm_r','lowerarm_r','hand_r']
    def rest(b):return np.array(rig.data.bones[b].head_local)*[1,-1,1]
    def basis(b):
        pb=rig.pose.bones[b]
        return flip@np.asarray(pb.matrix@pb.bone.matrix_local.inverted())@flip
    source=[]
    for f in range(1,sc.frame_end+1):
        sc.frame_set(f)
        source.append({k:basis(k) for k in keys})
    prev={}
    for f,src in enumerate(source):
        sc.frame_set(f+1)
        t=f/(len(source)-1)
        record=n=="SurveyNotes"
        # Separate the supporting hand, page contact and withdrawal windows.
        left=ease(.105,.285,t)*ease(.905,.74,t) if record else 0.
        write=ease(.19,.33,t)*ease(.82,.68,t) if record else 0.
        right=ease(.10,.226,t)*ease(.90,.782,t) if record else 0.
        poses={}
        for d,s in [(1,'l'),(-1,'r')]:
            arm,fore,hand=[key+'_'+s for key in ('upperarm','lowerarm','hand')]
            def location(key):return (src[key]@np.r_[rest(key),1])[:3]
            shoulder=location(arm);elbow=location(fore);wrist=location(hand)
            U=rest(fore)-rest(arm)
            V=rest(hand)-rest(fore)
            raw=lib.unit(wrist-elbow)
            if s=="l":
                raw=lib.unit(raw-np.array([.285*(1-left),.09*(1-left),0]))
            active=left if d>0 else right
            if n=="ObserveSky" and d<0:active=ease(.04,.31,t)*ease(.975,.69,t)
            # Let the upper arms settle, avoiding the wide neutral reach inherited
            # from the old pouch compensation. Re-establish the source elbow at the lift.
            relax=(1.-active)
            upper=lib.unit(elbow-shoulder)
            delta=np.array([-.17*d,-.13,0]) if s=="l" else np.array([.12,0.,0])
            aim=lib.unit(upper+relax*delta)
            elbow=shoulder+aim*np.linalg.norm(U)
            src[arm][:3,:3]=lib.rot_from_vec_to_vec(upper,aim)@src[arm][:3,:3]
            src[arm][:3,3]=shoulder-src[arm][:3,:3]@rest(arm)
            if d>0:raw=lib.unit(raw+relax*np.array([.075,-.32,-.05]))
            else:raw=lib.unit(raw+relax*np.array([.105,.015,0.]))
            direction=raw.copy()
            if record:
                if s=='l':
                    goal=np.array([14.,39.5,111.5])+[.7*math.sin(2*math.pi*t),.45*math.sin(4*math.pi*t),.45*math.cos(4*math.pi*t)]
                    direction=lib.unit((1-left)*raw+left*lib.unit(goal-elbow))
                else:
                    goal=support+tilt@np.array([-29.+write*(3.2*math.sin(12*math.pi*t)),1.5+1.6*math.sin(6*math.pi*t),22.-6*write+1.2*math.cos(14*math.pi*t)])
                    direction=lib.unit((1-right)*raw+right*lib.unit(goal-elbow))
                    normal=tilt[:,2]
                    h=22.-5.46*write+.245*math.cos(14*math.pi*t)
                    reach=np.clip((h+normal@(support-elbow))/np.linalg.norm(V),-.98,.98)
                    tangent=lib.unit(goal-elbow-normal*(normal@(goal-elbow)))
                    safe=tangent*math.sqrt(1-reach**2)+normal*reach
                    direction=lib.unit((1-right)*raw+right*safe)
            wrist=elbow+np.linalg.norm(V)*direction
            if s=='l':support=wrist
            finger,inward=palms[s]
            normal=lib.unit([-d,0.,0.])
            neutral=frame(direction,normal)@frame(finger,inward).T
            bookframe=tilt@frame([-.84,.55,0.], [0,0,1.]) if s=='l' else tilt@frame([.73,.31,-.48],[0,0,-1.])
            palm=ease(.085,.213,t)*ease(.94,.815,t) if record else 0.
            if d>0:bookframe=tilt@lib.euler_xyz_to_rotmat(math.radians(-4),math.radians(11),0)@frame([-.84,.55,0.],[0,0,1.])
            rotation=rotblend(neutral,bookframe@frame(finger,inward).T,palm if d>0 else right)
            if n=='ObserveSky' and s=='r':
                point=frame([.07,.43,.92],[1.,0.,-.08])@frame(finger,inward).T
                rotation=rotblend(neutral,point,ease(.13,.38,t)*ease(.86,.64,t))
            # Share the axial roll between the sleeve and wrist. The elbow stays a hinge.
            nominal=lib.rot_from_vec_to_vec(raw,direction)@src[fore][:3,:3]
            align=lib.rot_from_vec_to_vec(rotation@V,direction)@rotation
            sleeve=rotblend(nominal,align,.43)
            for key,mat,loc in [(arm,src[arm][:3,:3],shoulder),(fore,sleeve,elbow),(hand,rotation,wrist)]:
                pb=rig.pose.bones[key]
                delta=np.eye(4);delta[:3,:3]=mat;delta[:3,3]=loc-mat@rest(key)
                goal=Matrix((flip@delta@flip).tolist())@pb.bone.matrix_local
                parent=pb.parent
                world=poses[parent.name] if parent.name in poses else parent.matrix
                local=pb.bone.matrix_local.inverted()@parent.bone.matrix_local@world.inverted()@goal
                rot=local.to_quaternion()
                if key in prev:rot.make_compatible(prev[key])
                prev[key]=rot.copy()
                pb.rotation_quaternion=rot;pb.keyframe_insert("rotation_quaternion",frame=f+1)
                poses[key]=goal
    k="A_Obs_AsstMale_R7_"+n
    rig.animation_data.action.name=k
    lib.export_action(rig,k)
    bpy.ops.wm.save_as_mainfile(filepath=str(out/("Male_"+n+".blend")),copy=True,relative_remap=True)
if __name__=="__main__":
    for n in sys.argv[sys.argv.index('--')+1:]:
        if n=='mesh':mesh_export()
        else:run(n)
