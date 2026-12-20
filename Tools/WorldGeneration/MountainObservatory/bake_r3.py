"""R3 Colab retarget and continuous chair entry/exit. Local +Y is forward in pose space."""
import bpy,numpy as np,sys,math,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import polish_scientist_research_motions as base
d=Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/MountainObservatory")
root=d/"Motion/R3"
base.MASTERS_DIR=root/"Masters"
def choose(folder):
    def score(f):
        a=np.load(f)["joints3d"]
        arms=a[:,20:22]-a[:,0:1]
        instability=np.mean(np.std(a[:,[7,8]],axis=0))*4+np.mean(np.abs(np.diff(arms,n=2,axis=0)))*3
        if folder.name.endswith("Idle"):return instability+np.mean(arms[:,:,1])*.15
        if folder.name.endswith("Sky"): return instability-np.percentile(arms[:,1,1],95)
        if folder.name.endswith("Study"):return instability+np.percentile(np.linalg.norm(a[:,21]-a[:,15],axis=1),15)
        return instability+abs(np.median(arms[:,:,1])-.23)
    fs=sorted((folder/"Candidates").glob("*.npz"))
    assert len(fs)==3,folder
    selected=min(fs,key=score)
    (folder/"selection.json").write_text(json.dumps({"chosen":selected.name,"scores":{p.name:float(score(p)) for p in fs}},indent=2))
    return selected
def ease(a,b,t):
    f=np.clip((t-a)/(b-a),0,1)
    return f*f*(3-2*f)
def layer(name,p,b,idx,t,w,rotate,ik):
    chair=name.startswith("R3_")
    if chair:
        f=t/math.tau
        if name.endswith("StandUp"):f=1-f
        if name.endswith("SeatedWork"):f=1
        down=ease(.62,1,f)
        lean=math.sin(math.pi*ease(.45,1,f))
        if not name.endswith("SeatedWork"):p[:]=b
        shift=np.array([75*(f-ease(.13,.78,f)),34*ease(0,.38,f)*(1-down),96-37*down-4*lean])-p[idx["pelvis"],:3,3]
        for key,i in idx.items():
            if key!="root":p[i,:3,3]+=shift
        rotate(p,"spine_02",base.euler_xyz_to_rotmat(math.radians(-16*down-22*lean),0,0))
    if name.endswith("ObserveSky"):
        for bone,angle in [("spine_03",8),("neck_01",9),("head",12)]:
            rotate(p,bone,base.euler_xyz_to_rotmat(math.radians(angle*w),0,0))
    if name.endswith("SurveyNotes"):
        rotate(p,"spine_03",base.euler_xyz_to_rotmat(math.radians(6*w),0,0))
    for side,sg in (("l",1),("r",-1)):
        def pt(n):return p[idx[n+"_"+side],:3,3]
        if chair:
            foot="foot_"+side
            goal=b[idx[foot],:3,3].copy()
            u=ease(.03 if sg<0 else .17,.44 if sg<0 else .56,f)
            v=ease(.14 if sg<0 else .4,.57 if sg<0 else .79,f)
            goal+=np.array([75*(f-v),43*u,8*math.sin(math.pi*v)+4*math.sin(math.pi*u)])
            ik(p,"thigh_"+side,"calf_"+side,foot,goal,np.array([.08*sg,1.,0.]))
            rotate(p,foot,b[idx[foot],:3,:3]@p[idx[foot],:3,:3].T)
            write=t if name.endswith("SeatedWork") else 0
            rest=pt("upperarm")+[sg*9,12,-53]
            desk=np.array([sg*16+(3*math.sin(9*write) if sg<0 else 0),56+2*math.sin(3*write),84+math.sin(5*write)])
            reach=ease(.27,.93,f)
            hand=(1-reach)*rest+reach*desk
            hand[2]+=14*math.sin(math.pi*reach)
        else:
            origin=pt("upperarm")
            relax=origin+np.array([sg*10,9+1.7*math.sin(t),-49])
            raw=pt("hand")
            target=raw.copy()
            if name.endswith("Idle"):target=.87*relax+.13*raw
            elif name.endswith("ObserveSky"):
                target=origin+[-10,43,30] if sg<0 else relax
            elif name.endswith("PonderStudy"):
                target=p[idx["head"],:3,3]+[-8,16,-7] if sg<0 else relax
            else:
                write=3*math.sin(7*t) if sg<0 else 0
                target=p[idx["pelvis"],:3,3]+[sg*12+write,34,23+2*math.sin(2*t)]
            if name.endswith("SurveyNotes"):
                target=p[idx["pelvis"],:3,3]+[sg*16+write,32 if sg>0 else 40,22 if sg>0 else 32+1.6*math.sin(8*t)]
            hand=relax*(1-w)+w*(.82*target+.18*raw)
        ik(p,"upperarm_"+side,"lowerarm_"+side,"hand_"+side,hand,np.array([sg*.63,-.45,-.9]))
if __name__=='__main__':
    for name in sys.argv[sys.argv.index("--")+1:]:
        if name.startswith("R3_"):
            src=root.parent/"R2/SeatedWork/Candidates/obs_r2_SeatedWork_v01.npz"
            blend=base.RIG_BLEND
        else:
            src=choose(root/name)
            gender,act=name.split("_")
            blend=d/f"Assistants/Assembly/SK_Obs_Assistant{gender}_Body.blend"
            name="A_Obs_Asst"+gender+"_R3_"+act
        bpy.ops.wm.open_mainfile(filepath=str(blend))
        rig=next(o for o in bpy.context.scene.objects if o.type=="ARMATURE")
        result=base.retarget_clip_onto_rig(rig,None,name,src,pose_layer=layer)
        print(result,flush=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(base.MASTERS_DIR/(name+".blend")),copy=True,relative_remap=True)
