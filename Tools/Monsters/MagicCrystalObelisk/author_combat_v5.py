"""Author V5 packages from the saved V4 shells and the mine's own climb animation."""
from pathlib import Path
import json
import os
import unreal as u
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import mine_render_policy as render_policy

project = Path(__file__).resolve().parents[3]
out = (project/"Content").resolve().parent/"ArtProduction/MagicCrystalObelisk/CombatV5_20261212"
out.mkdir(exist_ok=True,parents=True)
mine = "/Game/Monsters/MineZombies"
src = mine+"/MagicCrystalObelisk"
dest = src+"/CombatV5"
lib = u.EditorAssetLibrary
tools = u.AssetToolsHelpers.get_asset_tools()
ed = u.MaterialEditingLibrary
for folder in ("Meshes","Materials","Animations"):
    lib.make_directory(dest+"/"+folder)
receipt = {}
def save(obj):
    if not lib.save_loaded_asset(obj,False):
        raise RuntimeError("Could not save "+obj.get_path_name())
    receipt[obj.get_name()] = obj.get_path_name()
    u.log("V5_SAVED "+obj.get_path_name())

def material(name,additive=False):
    global mat
    folder = dest+"/Materials"
    path = folder+"/"+name
    mat = lib.load_asset(path) if lib.does_asset_exist(path) else tools.create_asset(name,folder,u.Material,u.MaterialFactoryNew())
    ed.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode",u.BlendMode.BLEND_ADDITIVE if additive else u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model",u.MaterialShadingModel.MSM_UNLIT if additive else u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("two_sided",not additive)
    return mat
def node(cls,x,y,**props):
    n=ed.create_material_expression(mat,cls,x,y)
    for k,v in props.items(): n.set_editor_property(k,v)
    return n
def connect(n,output,pin=""):
    if not ed.connect_material_property(n,pin,getattr(u.MaterialProperty,"MP_"+output)):
        raise RuntimeError(output)
def expr(code,inputs,y=0):
    n=node(u.MaterialExpressionCustom,-400,y,code=code,output_type=u.CustomMaterialOutputType.CMOT_FLOAT3)
    args=[]
    for key in inputs:
        p=u.CustomInput()
        p.set_editor_property('input_name',key)
        args.append(p)
    n.set_editor_property('inputs',args)
    for name,(source,pin) in inputs.items():
        if not ed.connect_material_expressions(source,pin,n,name): raise RuntimeError(name)
    return n
def tex(suffix,kind,y):
    return node(u.MaterialExpressionTextureSample,-1020,y,texture=lib.load_asset(src+"/Textures/T_MCO_Sapphire_"+suffix),
                sampler_type=getattr(u.MaterialSamplerType,"SAMPLERTYPE_"+kind))
def finish():
    ed.recompile_material(mat)
    save(mat)

def shells():
    navy = material("M_MCO_DeepNavy")
    # One opaque colour response across the old translucent window and all solid facets.
    bc=tex("BC","COLOR",-280)
    nm=tex("NormalGL","NORMAL",165)
    orm=tex("ORM","MASKS",435)
    color=expr("""float stone = saturate(dot(Albedo, float3(0.18,0.55,0.27))*4.8);
return lerp(float3(.0025,.007,.023), float3(.014,.052,.153), pow(stone,.79));""",{"Albedo":(bc,"RGB")},-265)
    connect(color,"BASE_COLOR")
    connect(expr("return Blue*.115;",{"Blue":(color,"")},-510),"EMISSIVE_COLOR")
    connect(orm,"AMBIENT_OCCLUSION","R")
    connect(nm,"NORMAL","RGB")
    connect(node(u.MaterialExpressionConstant,-350,145,r=.425),"ROUGHNESS")
    connect(node(u.MaterialExpressionConstant,-350,270,r=.185),"SPECULAR")
    finish()
    for role in ("Foot","Body","CrystalWindow","Iris","Drift"):
        meshname="SM_MCO_"+role
        path=dest+"/Meshes/"+meshname
        obj=lib.load_asset(path) if lib.does_asset_exist(path) else lib.duplicate_asset(src+"/Meshes/"+meshname,path)
        count=0
        for i,entry in enumerate(obj.static_materials):
            label=str(entry.material_slot_name)
            if "Deep_Sapphire" in label or "Sapphire_SoulWindow" in label:
                obj.set_material(i,navy)
                count+=1
        if not count and role!="Iris": raise RuntimeError("No sapphire slot on "+role)
        if role in ("Foot","Body"):
            render_policy.rigid(obj)
            receipt[obj.get_name()] = obj.get_path_name()
        else:save(obj)

    # One moving, feathered beam shell. Its core and surrounding aura share the same axis.
    material("M_MCO_AzureBeam",True)
    angle=node(u.MaterialExpressionFresnel,-1020,-250,exponent=1.,base_reflect_fraction=.0)
    uv=node(u.MaterialExpressionTextureCoordinate,-1020,-55)
    tm=node(u.MaterialExpressionTime,-1020,120)
    depth=node(u.MaterialExpressionPixelDepth,-1020,250)
    beam=expr("""float v = saturate(1.-Rim);
float phase = Coord.x * 37.69911 + Coord.y * 29.0 - Seconds * 18.;
float strand = pow(.5+.5*sin(phase+1.5*sin(phase*.5+Seconds*4.)),6.);
float edge = smoothstep(.0,.76,v);
float hot = smoothstep(.88,1.,v);
float3 col = float3(.016,.285,2.6)*edge*(.64+strand*.52)
           + float3(.16,1.85,5.)*pow(v,6.) + float3(2.4,4.3,5.8)*hot;
return col * (.92+.08*sin(Seconds*31.)) * smoothstep(20.,105.,Depth);""",
              {"Rim":(angle,""),"Coord":(uv,""),"Seconds":(tm,""),"Depth":(depth,"")})
    connect(beam,"EMISSIVE_COLOR")
    connect(node(u.MaterialExpressionConstant,-380,230,r=1.),"OPACITY")
    finish()

def emerge():
    # Resolve the miner and researcher in component space before writing local tracks.
    pose=u.AnimPoseExtensions
    local=u.AnimPoseSpaces.LOCAL
    miner=lib.load_asset(mine+"/Animations/A_MinerZombie_Emerge")
    mesh=lib.load_asset(mine+"/BlueCrystalResearcher/Meshes/SK_BlueCrystalResearcher")
    idle=lib.load_asset(mine+"/BlueCrystalResearcher/Animations/A_CrystalResearcher_Idle")
    skel=mesh.get_editor_property("skeleton")
    a=pose.get_reference_pose(miner.get_editor_property("skeleton"))
    b=pose.get_reference_pose(skel)
    import math
    world=u.AnimPoseSpaces.WORLD
    def at(p,k,space=world):return pose.get_bone_pose(p,k,space)
    def norm(q):
        d=math.sqrt(sum(x*x for x in q))
        return u.Quat(*(x/d for x in q))
    def united(q,r,t):
        a=(q.x,q.y,q.z,q.w)
        b=(r.x,r.y,r.z,r.w)
        sign=1 if sum(x*y for x,y in zip(a,b))>=0 else -1
        return norm([x*(1-t)+sign*y*t for x,y in zip(a,b)])
    def arc(v,w):
        def unit(p):
            d=math.sqrt(p.x**2+p.y**2+p.z**2)
            return (p.x/d,p.y/d,p.z/d)
        x,y,z=unit(v)
        l,m,n=unit(w)
        return norm([y*n-z*m,z*l-x*n,x*m-y*l,1.+x*l+y*m+z*n])
    def rotate(q,v):
        p=q*u.Quat(v.x,v.y,v.z,0)*q.inversed()
        return u.Vector(p.x,p.y,p.z)
    match={'pelvis':'Hips','spine_01':'Spine02','spine_02':'Spine02','spine_03':'Spine01',
           'spine_04':'Spine','spine_05':'Spine','neck_01':'neck','neck_02':'neck','head':'Head'}
    chains={}
    for side,prefix in (('l','Left'),('r','Right')):
        for key,suffix in zip(('clavicle','upperarm','lowerarm','hand','thigh','calf','foot','ball'),
                              ('Shoulder','Arm','ForeArm','Hand','UpLeg','Leg','Foot','ToeBase')):
            match[key+'_'+side]=prefix+suffix
        for parent,child in [('upperarm','lowerarm'),('lowerarm','hand'),('thigh','calf'),('calf','foot')]:
            chains[parent+'_'+side]=child+'_'+side
    src_names={str(v).lower():str(v) for v in pose.get_bone_names(a)}
    match={k:src_names[v.lower()] for k,v in match.items()}
    def hipaxis(p,left,right):
        d=at(p,left).translation-at(p,right).translation
        return math.atan2(d.y,d.x)
    yaw=(hipaxis(b,'thigh_l','thigh_r')-hipaxis(a,match['thigh_l'],match['thigh_r']))*.5
    axis=u.Quat(0.,0.,math.sin(yaw),math.cos(yaw))
    oldhip=at(a,'Hips').translation
    newhip=at(b,'pelvis').translation
    height=newhip.z/oldhip.z
    comp=u.new_object(u.SkeletalMeshComponent)
    comp.set_skeletal_mesh_asset(mesh)
    opts=u.AnimPoseEvaluationOptions()
    opts.should_retarget=False
    end=pose.get_anim_pose_at_time(idle,0.,opts)
    duration=miner.get_play_length()
    frames=2*round(duration*30)  # 60 Hz keys must end on a whole 30 Hz compression frame.
    tracks={k:([],[],[]) for k in match}
    refs={k:(at(b,k,local),at(end,k,local)) for k in match}
    parents={k:str(comp.get_parent_bone(k)) for k in match}
    fixed={k:at(b,v).rotation for k,v in parents.items() if v not in match}
    offsets={}
    for k,v in match.items():
        # Rotate the researcher's A-pose limbs onto the miner's actual rest axes.
        q=at(b,k).rotation
        if k in chains:
            c=chains[k]
            tgt=at(b,c).translation-at(b,k).translation
            source=at(a,match[c]).translation-at(a,v).translation
            q=arc(tgt,rotate(axis,source))*q
        offsets[k]=at(a,v).rotation.inversed()*axis.inversed()*q
    for i in range(frames+1):
        p=pose.get_anim_pose_at_time(miner,duration*i/frames,opts)
        blend=max(0.,min(1.,(i-frames+15)/15.))
        blend=blend*blend*(3.-2.*blend)
        rotations={k:axis*at(p,v).rotation*offsets[k] for k,v in match.items()}
        for k,v in match.items():
            ref,rest=refs[k]
            parent=rotations[parents[k]] if parents[k] in rotations else fixed[k]
            t=ref.translation
            if k=="pelvis":
                t=t+rotate(parent.inversed()*axis,at(p,v).translation-oldhip)*height
            q=parent.inversed()*rotations[k]
            pos,rot,scale=tracks[k]
            pos.append(t+(rest.translation-t)*blend)
            rot.append(united(q,rest.rotation,blend))
            scale.append(ref.scale3d)
    folder=dest+"/Animations"
    name="A_MCO_ResearcherEmerge"
    path=folder+"/"+name
    factory=u.AnimSequenceFactory()
    factory.set_editor_property("target_skeleton",skel)
    factory.set_editor_property("preview_skeletal_mesh",mesh)
    clip=lib.load_asset(path) if lib.does_asset_exist(path) else tools.create_asset(name,folder,u.AnimSequence,factory)
    ctl=clip.get_editor_property("controller")
    ctl.open_bracket("Researcher climb from miner",False)
    try:
        ctl.set_frame_rate(u.FrameRate(60,1),False)
        ctl.set_number_of_frames(u.FrameNumber(frames),False)
        for name,(p,q,s) in tracks.items():
            ctl.add_bone_curve(name,False)
            if not ctl.set_bone_track_keys(name,p,q,s,False): raise RuntimeError(name)
    finally:
        ctl.close_bracket(False)
    clip.set_preview_skeletal_mesh(mesh)
    clip.set_retarget_source_asset(mesh)
    clip.update_retarget_source_asset_data()
    clip.set_editor_property('enable_root_motion',False)
    clip.set_editor_property('force_root_lock',False)
    if not u.WeaponAnimationAuthoring.finalize_authored_animation(clip):raise RuntimeError("Compress climb")
    save(clip)
    receipt['emerge']={'source':miner.get_path_name(),'seconds':frames/60,'sourceSeconds':duration,'tracks':len(tracks),'heightRatio':height}
    u.log("V5_CLIMB "+json.dumps(receipt['emerge']))

if os.environ.get('MCO_V5_STAGE')=="animation":
    receipt=json.loads((out/"assets.json").read_text(encoding="utf-8"))
else:
    shells()
    (out/"assets.json").write_text(json.dumps(receipt,indent=2),encoding="utf-8")
emerge()
(out/"assets.json").write_text(json.dumps(receipt,indent=2),encoding="utf-8")
