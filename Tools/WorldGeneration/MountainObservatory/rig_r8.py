"""Female reader R8. Keep her measured bind shape, change cuff weights and palm frames."""
from pathlib import Path
import bpy,math,numpy as np,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import polish_scientist_research_motions as lib
from mathutils import Matrix
from rig_r7 import frame,rotblend,rx,flip,ease
out=Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/MountainObservatory/Motion/R8")
rev=Path("F:/FPSGAMEData/ArtReviews/MountainObservatory/ResearchR8_20261219")
base=out.parent/"R6"
lib.MASTERS_DIR=out
def fit(mesh,rig):
    # The cuff of this body already sits at its wrist. Keep all rest vertices.
    v=np.array([x.co[:] for x in mesh.data.vertices])*[1,-1,1]
    groups=[g.name for g in mesh.vertex_groups]
    w=np.zeros((len(v),len(groups)))
    for i,p in enumerate(mesh.data.vertices):
        for g in p.groups:w[i,g.group]=g.weight
    palms={}
    for s,d in [('l',1),('r',-1)]:
        E,W=[np.asarray(rig.data.bones[key+'_'+s].head_local)*[1,-1,1] for key in ('lowerarm','hand')]
        j,k=[groups.index(n+'_'+s) for n in ('lowerarm','hand')]
        along=(v-W)@lib.unit(W-E)
        m=(w[:,j]+w[:,k]>.80)&(along>-12.)
        for i in np.flatnonzero(m):
            i=int(i)
            a=float(ease(-12.,-2.25,along[i]))
            for h in [g.group for g in mesh.data.vertices[i].groups]:mesh.vertex_groups[h].remove([i])
            if a<1:mesh.vertex_groups[j].add([i],1-a,'REPLACE')
            if a>0:mesh.vertex_groups[k].add([i],a,'REPLACE')
        end=np.array([47.85,17.66,87.32] if d>0 else [-47.90,17.92,87.61])
        palms[s]=(end-W,np.array([-d,0.,0.]))
    mesh.data.update()
    return palms
def mesh_export():
    bpy.ops.wm.open_mainfile(filepath=str(base/'Female.blend'))
    rig=bpy.data.objects['root'];mesh=bpy.data.objects["SK_Obs_AssistantFemale_Body"]
    fit(mesh,rig)
    rig.animation_data_clear()
    for b in rig.pose.bones:b.matrix_basis=Matrix.Identity(4)
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action='DESELECT');mesh.select_set(True);rig.select_set(True)
    bpy.context.view_layer.objects.active=rig
    bpy.ops.export_scene.fbx(filepath=str(out/'SK_Obs_AssistantFemale_Body_R8.fbx'),use_selection=True,object_types={'MESH','ARMATURE'},use_mesh_modifiers=False,mesh_smooth_type='FACE',add_leaf_bones=False,bake_anim=False,axis_forward='-Y',axis_up='Z',global_scale=1.,apply_unit_scale=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(out/'Female.blend'),copy=True,relative_remap=True)
def run(n):
    bpy.ops.wm.open_mainfile(filepath=str(base/("Female_"+n+".blend")))
    rig=bpy.data.objects['root'];mesh=bpy.data.objects["SK_Obs_AssistantFemale_Body"]
    palms=fit(mesh,rig)
    sc=bpy.context.scene
    keys=['upperarm_l','lowerarm_l','hand_l','upperarm_r','lowerarm_r','hand_r']
    def rest(key):return np.array(rig.data.bones[key].head_local)*[1,-1,1]
    def basis(key):
        pb=rig.pose.bones[key]
        return flip@np.asarray(pb.matrix@pb.bone.matrix_local.inverted())@flip
    source=[]
    for f in range(1,sc.frame_end+1):
        sc.frame_set(f)
        source.append({k:basis(k) for k in keys})
    prev={}
    for f,src in enumerate(source):
        t=f/(len(source)-1)
        sc.frame_set(f+1)
        read=n=="ReadLedger"
        think=n=="PonderStudy"
        grip=ease(.04,.207,t)*ease(.953,.797,t) if read else 0.
        turn=ease(.078,.167,t)*ease(.944,.86,t) if read else 0.
        raise_book=ease(.176,.353,t)*ease(.836,.664,t)
        tau=math.tau*t
        goalcenter=np.array([1.25*math.sin(tau*1.5)*raise_book,29+6.7*raise_book+.48*math.sin(2*tau),
                             107.+7.6*raise_book+.53*math.cos(tau*2)])
        poses={}
        for d,s in [(1,'l'),(-1,'r')]:
            arm,fore,hand=[a+'_'+s for a in ('upperarm','lowerarm','hand')]
            def at(key):return (src[key]@np.r_[rest(key),1])[:3]
            A=at(arm);B=at(fore);C=at(hand)
            U,V=rest(fore)-rest(arm),rest(hand)-rest(fore)
            L1,L2=np.linalg.norm(U),np.linalg.norm(V)
            target=(1-grip)*C+grip*(goalcenter+[d*15.1,0.,0.])
            axis=lib.unit(target-A)
            length=np.clip(np.linalg.norm(target-A),abs(L1-L2)+.05,L1+L2-.08)
            pole=lib.unit(B-A-axis*(axis@(B-A)))
            if read:
                outside=np.array([d*.82,-.26,-1.])
                pole=lib.unit(pole*(1-grip)+lib.unit(outside-axis*(axis@outside))*grip)
            h=(L1*L1-L2*L2+length*length)/(2*length)
            elbow=A+axis*h+pole*math.sqrt(max(0,L1*L1-h*h))
            wrist=A+axis*length
            delta=lib.rot_from_vec_to_vec(lib.unit(B-A),lib.unit(elbow-A))
            armrot=delta@src[arm][:3,:3]
            D=lib.unit(wrist-elbow)
            nominal=lib.rot_from_vec_to_vec(lib.unit(C-B),D)@src[fore][:3,:3]
            finger,normal=palms[s]
            neutral=frame(D,[-d,0.,0.])@frame(finger,normal).T
            tilt=rx(5+15*raise_book)
            support=tilt@lib.euler_xyz_to_rotmat(0,math.radians(9*d),0)@frame([-.69*d,.73,.13],[0.,0.,1.])@frame(finger,normal).T
            rot=rotblend(neutral,support,turn)
            if think and d<0:
                # Independent easing for the fingers on the way to and from the chin.
                point=frame([.25,-.09,.96],[1.,0.,-.24])@frame(finger,normal).T
                rot=rotblend(neutral,point,ease(.11,.35,t)*ease(.925,.66,t))
            foreAligned=lib.rot_from_vec_to_vec(lib.unit(rot@V),D)@rot
            sleeve=rotblend(nominal,foreAligned,.60 if read else .42)
            for key,mat,loc in ((arm,armrot,A),(fore,sleeve,elbow),(hand,rot,wrist)):
                pb=rig.pose.bones[key]
                trans=np.eye(4);trans[:3,:3]=mat;trans[:3,3]=loc-mat@rest(key)
                goal=Matrix((flip@trans@flip).tolist())@pb.bone.matrix_local
                parent=pb.parent
                ref=poses.get(parent.name,parent.matrix)
                local=pb.bone.matrix_local.inverted()@parent.bone.matrix_local@ref.inverted()@goal
                q=local.to_quaternion()
                if key in prev:q.make_compatible(prev[key])
                prev[key]=q.copy()
                pb.rotation_quaternion=q;pb.keyframe_insert('rotation_quaternion',frame=f+1)
                poses[key]=goal
    label='A_Obs_AsstFemale_R8_'+n
    rig.animation_data.action.name=label
    lib.export_action(rig,label)
    bpy.ops.wm.save_as_mainfile(filepath=str(out/("Female_"+n+".blend")),copy=True,relative_remap=True)
if __name__=='__main__':
    for n in sys.argv[sys.argv.index('--')+1:]:
        if n=='mesh':mesh_export()
        else:run(n)
