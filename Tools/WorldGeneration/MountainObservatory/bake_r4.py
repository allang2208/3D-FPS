"""R4: capelet drape, sleeve-safe arms, stair locomotion on SK_Obs_Scientist."""
import sys,math,json,bpy,numpy as np
from pathlib import Path
from mathutils import Matrix
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bake_local_r2 as old
import bake_r3 as sit
import polish_scientist_research_motions as base
old.colab=True
root=Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/MountainObservatory/Motion")
out=root/"R4"
out.mkdir(exist_ok=True)
base.MASTERS_DIR=out
def ease(x):
    a=min(1.,max(0.,x))
    return a*a*(3-2*a)
def ease_underarm(m):
    # Weld UV duplicates for diffusion only. A broad gradient at the inner
    # sleeve keeps the armpit from concentrating shoulder rotation on one row.
    names=[g.name for g in m.vertex_groups]
    verts=m.data.vertices
    pos=np.array([v.co[:] for v in verts])
    ids=np.where((np.abs(pos[:,0])>7)&(pos[:,2]>103)&(pos[:,2]<150))[0]
    unique,first,back=np.unique(pos[ids].round(4),axis=0,return_index=True,return_inverse=True)
    back=back.ravel()
    key=np.full(len(pos),-1,int);key[ids]=back
    edges=key[np.array([e.vertices[:] for e in m.data.edges])]
    edges=edges[np.all(edges>=0,axis=1)]
    a,b=np.concatenate([edges,edges[:,::-1]]).T
    count=np.bincount(a,minlength=len(unique)).clip(1)[:,None]
    weights=np.zeros((len(unique),len(names)))
    for i,j in enumerate(ids[first]):
        for g in verts[int(j)].groups:weights[i,g.group]=g.weight
    mask=(np.clip((np.abs(unique[:,0])-9)/6,0,1)*np.clip((unique[:,2]-106)/9,0,1)*np.clip((143-unique[:,2])/12,0,1))[:,None]
    active=np.where(weights.sum(0)>0)[0]
    data=weights[:,active]
    for _ in range(164):
        mean=np.array([np.bincount(a,weights=row[b],minlength=len(unique)) for row in data.T]).T/count
        data+=.65*mask*(mean-data)
    weights[:,active]=data
    for j,i in zip(ids,back):
        if mask[i,0]<.001:continue
        j=int(j)
        prev=[g.group for g in verts[j].groups]
        for group in prev:m.vertex_groups[group].remove([j])
        keep=np.argsort(weights[i])[-6:]
        total=weights[i,keep].sum()
        for group in keep:
            if weights[i,group]>1e-5:m.vertex_groups[int(group)].add([j],weights[i,group]/total,'REPLACE')
def tailor(m):
    names=[g.name for g in m.vertex_groups]
    touched=0
    for v in m.data.vertices:
        x,y,z=v.co
        # preserve the collar and centre back; let the outer hem follow the upper arm
        taper=ease((abs(x)-14)/11)*ease((z-115)/6)*ease((147-z)/14)
        if taper<.001:continue
        side="l" if x>0 else "r"
        weights={names[g.group]:g.weight for g in v.groups if g.weight>0}
        if not weights or any(k.startswith(("neck","head")) for k in weights):continue
        arm="upperarm_"+side
        clav="clavicle_"+side
        amt=.46*taper
        weights={k:w*(1-amt) for k,w in weights.items()}
        weights[arm]=weights.get(arm,0)+amt*.8
        weights[clav]=weights.get(clav,0)+amt*.2
        for g in list(weights):m.vertex_groups[g].remove([v.index])
        keep=sorted(weights.items(),key=lambda t:-t[1])[:4]
        total=sum(w for _,w in keep)
        for g,w in keep:m.vertex_groups[g].add([v.index],w/total,'REPLACE')
        # outward clearance at the cape edge above the sleeve
        v.co.x+=math.copysign(.9*taper,x)
        v.co.y+=.05*y*taper
        touched+=1
    ease_underarm(m)
    m.data.update()
    print("cape vertices",touched,flush=True)
def layer(name,p,b,idx,t,w,rotate,ik):
    if name.startswith("Before"):
        old.layer(name,p,b,idx,t,w,rotate,ik)
        return
    chair=name.endswith(("SeatedWork","SitDown","StandUp"))
    if chair:
        sit.layer(name.replace("R4_","R3_"),p,b,idx,t,w,rotate,ik)
        progress=t/math.tau
        if name.endswith("StandUp"):progress=1-progress
        if name.endswith("SeatedWork"):progress=1.
        reach=ease((progress-.13)/.62)
        settle=ease((progress-.65)/.35)
        rotate(p,"spine_02",base.euler_xyz_to_rotmat(math.radians(-4*settle),0,0))
        rotate(p,"neck_01",base.euler_xyz_to_rotmat(math.radians(7*settle),0,0))
        note=t if name.endswith("SeatedWork") else 0.
        for side,d in [("l",1),("r",-1)]:
            for bn in ("clavicle","upperarm","lowerarm","hand"):
                i=idx[bn+"_"+side];j=idx["spine_05"]
                p[i]=p[j]@np.linalg.inv(b[j])@b[i]
            rotate(p,"clavicle_"+side,base.euler_xyz_to_rotmat(0,-d*.09*reach,d*.15*reach))
            arm,el,hand=(c+"_"+side for c in ("upperarm","lowerarm","hand"))
            def direct(key,child,v):
                rotate(p,key,base.rot_from_vec_to_vec(base.unit(p[idx[child],:3,3]-p[idx[key],:3,3]),base.unit(np.array(v))))
            upper=math.radians(3+21*reach)
            direct(arm,el,[d*.38,math.sin(upper),-math.cos(upper)])
            lower=math.radians(10+91*reach+3*math.sin(note*5))
            stroke=.11*math.sin(9*note) if d<0 else 0.
            fore=np.array([d*(.14-.59*reach)+stroke,math.sin(lower),-math.cos(lower)])
            desk=np.array([d*15+25*stroke,54+math.sin(note*3),84+math.sin(note*5)])-p[idx[el],:3,3]
            direct(el,hand,(1-settle)*fore+settle*base.unit(desk))
            rotate(p,hand,base.euler_xyz_to_rotmat(-.25*reach,0,0))
        return
    stairs=name.endswith(("Ascend","Descend"))
    walk=name.endswith("Walk") or stairs
    idle=name.endswith("StandingIdle")
    if not idle and not walk:
        old.layer(name,p,b,idx,t,w,rotate,ik)
    def turn(k,x=0,y=0,z=0):
        rotate(p,k,base.euler_xyz_to_rotmat(*np.radians([x,y,z])))
    if walk or idle:
        if walk:
            old.layer("Walk",p,b,idx,t,w,rotate,ik)
        breath=math.sin(2*t-.3)
        sway=math.sin(t-.4)
        if idle:
            turn("spine_02",.55*breath,.7*sway,-1.4*sway)
            turn("spine_04",.35*math.sin(2*t),0,1.8*sway)
            turn("head",1.3*math.sin(2*t),0,4*math.sin(t))
        else:
            lean=10 if name.endswith("Ascend") else 5 if stairs else 2
            turn("spine_01",-lean*.6+1.4*breath,-2.8*math.sin(t),3*math.cos(t))
            turn("spine_03",-lean*.4+.8*breath,.8*sway,4*math.cos(t-.15))
            turn("neck_01",lean*.5-(8 if stairs else 1),0,-3*math.cos(t-.32))
        for side,d in [("l",1),("r",-1)]:
            # Recompose from the relaxed sleeve bind rather than stretching both arms to IK goals.
            parent=idx["spine_05"]
            delta=p[parent]@np.linalg.inv(b[parent])
            for bone in ("clavicle","upperarm","lowerarm","hand"):
                i=idx[bone+"_"+side]
                p[i]=delta@b[i]
            if idle:
                turn("clavicle_"+side,.6*breath,-d*(.4+.45*breath),d*.7*sway)
                turn("upperarm_"+side,1.5+1.2*math.sin(t+d),-d*(3+.65*sway))
                turn("lowerarm_"+side,4.5+1.3*math.sin(2*t+d))
                turn("hand_"+side,1.7*math.sin(t+d),0,1.5*breath)
            else:
                swing=-d*math.cos(t-.18)
                turn("clavicle_"+side,1,-d*(2+1.3*swing),d*(3+4*swing))
                turn("upperarm_"+side, (13 if stairs else 15)*swing-2,-d*(6+1.6*swing))
                turn("lowerarm_"+side,(22 if stairs else 13)+7*swing+3*math.sin(t+d))
                turn("hand_"+side,3*math.sin(t-.6),0,3*d*math.sin(t))
    else:
        # Fold the elbow in front of the cape. A direct wrist IK target near the chin
        # previously pulled the elbow through the waist on the shortest path.
        study=name.endswith("StudyNotes")
        log=name.endswith("LogReadings")
        sky=name.endswith("ObserveSky")
        think=name.endswith("PonderChin")
        if sky:turn("neck_01",6*w,0,5*math.sin(t)*w)
        for side,d in (("l",1),("r",-1)):
            a=w if study or log or d<0 else 0.
            for bone in ("clavicle","upperarm","lowerarm","hand"):
                i=idx[bone+"_"+side];j=idx["spine_05"]
                p[i]=p[j]@np.linalg.inv(b[j])@b[i]
            turn("clavicle_"+side,0,-d*(1+7*a),d*(1+12*a))
            arm,el,hd=(k+"_"+side for k in ("upperarm","lowerarm","hand"))
            def aim(bone,child,v):
                u=p[idx[child],:3,3]-p[idx[bone],:3,3]
                rotate(p,bone,base.rot_from_vec_to_vec(base.unit(u),base.unit(np.array(v))))
            angle=math.radians(3+a*((34 if think else 37 if sky else 25)+2*math.sin(t+d)))
            aim(arm,el,[d*(.36-.046*a),math.sin(angle),-math.cos(angle)])
            pen=log and d<0
            bend=166 if think else 126 if sky else 111 if pen else 96 if study else 89
            angle=math.radians(10+a*(bend-10+(5*math.sin(7*t) if pen else 3*math.sin(2*t+d))))
            cross=.12-a*(.77 if think else .27 if sky else .65)
            aim(el,hd,[d*cross,math.sin(angle),-math.cos(angle)])
            turn(hd,(-18 if think else -9)*a,0,d*6*a)
for n in sys.argv[sys.argv.index("--")+1:]:
    bpy.ops.wm.open_mainfile(filepath=str(base.RIG_BLEND))
    rig=next(o for o in bpy.context.scene.objects if o.type=="ARMATURE")
    mesh=next(o for o in bpy.context.scene.objects if o.type=="MESH")
    if not n.startswith("Before"):tailor(mesh)
    if n=="Mesh":
        rig.animation_data_clear()
        for bone in rig.pose.bones:bone.matrix_basis=Matrix.Identity(4)
        bpy.context.view_layer.update()
        bpy.ops.object.select_all(action="DESELECT");mesh.select_set(True);rig.select_set(True)
        bpy.context.view_layer.objects.active=rig
        bpy.ops.export_scene.fbx(filepath=str(out/"SK_Obs_Scientist_R4.fbx"),use_selection=True,object_types={"ARMATURE","MESH"},axis_forward="Y",axis_up="Z",apply_unit_scale=True,apply_scale_options="FBX_SCALE_UNITS",add_leaf_bones=False,bake_anim=False,mesh_smooth_type="FACE",path_mode="STRIP",use_tspace=True)
        continue
    key=n.replace("Before","")
    if key in ("SitDown","StandUp"):key="SeatedWork"
    if key in ("Ascend","Descend"):key="Walk"
    source=root/f"R2/{key}/Candidates/obs_r2_{key}_v01.npz" if key!="StudyNotes" else base.CLIPS[0][1]
    base.retarget_clip_onto_rig(rig,mesh,("Before" if n.startswith("Before") else "R4_")+n,source,pose_layer=layer)
    bpy.ops.wm.save_as_mainfile(filepath=str(out/(n+".blend")),copy=True,relative_remap=True)
