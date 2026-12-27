"""Update only existing animation packages, without deleting mesh or skeleton dependencies."""
from pathlib import Path
import json, hashlib, os
import unreal as ue

batch=Path(os.getenv("FPSGAME_MOTH_FLIGHT_BATCH","F:/FPSGAMEData/ArtProduction/CrimsonAntlerMoth/CombatR6_20261227"))
source=Path(os.getenv("FPSGAME_MOTH_SRC","F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/CrimsonAntlerMoth"))
project=Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir()))
prefix="AS_CrimsonAntlerMoth_"
root="/Game/Monsters/CrimsonAntlerMoth"
anims=root+"/Animations"
meta=json.loads((batch/"authored.json").read_text(encoding="utf8"))
backup=json.loads((batch/"Before/manifest.json").read_text(encoding="utf-8-sig"))
hashes={item['path']:item['sha256'].lower() for item in backup}
def digest(f):return hashlib.sha256(f.read_bytes()).hexdigest()
lib=ue.EditorAssetLibrary
tools=ue.AssetToolsHelpers.get_asset_tools()
ue.SystemLibrary.execute_console_command(None,"Interchange.FeatureFlags.Import.FBX 0")
mesh=ue.load_asset(root+"/SK_CrimsonAntlerMoth")
skel=mesh.get_editor_property("skeleton")
expected={'Attack_AntlerRam','Attack_MeleeSweep','Attack_Dive','Attack_WingGust','Skill_Lullaby'}
if not skel or set(meta)!=expected:raise RuntimeError("Unexpected motion selection or skeleton")
marker="MOTH_R6"
report=batch/"installed.json"
saved=json.loads(report.read_text(encoding="utf8")) if report.exists() else {}
def safe_file(name):
    key="Content/Monsters/CrimsonAntlerMoth/Animations/"+name+".uasset"
    file=project/key
    if digest(file) not in (hashes[key],saved.get(name,{}).get("sha256")):
        raise RuntimeError("Package changed during production "+name)
    return file
for short in meta:safe_file(prefix+short)
for short,row in meta.items():
    name=prefix+short
    fbx=source/"FBX_UE5_CM"/(name+".fbx")
    path=anims+'/'+name
    file=safe_file(name)
    if name in saved and digest(file)==saved[name]['sha256'] and digest(fbx)==saved[name]['fbx_sha256']:continue
    ui=ue.FbxImportUI()
    ui.automated_import_should_detect_type=False
    ui.mesh_type_to_import=ue.FBXImportType.FBXIT_ANIMATION
    ui.import_as_skeletal=False
    ui.import_mesh=False
    ui.import_animations=True
    ui.skeleton=skel
    data=ui.anim_sequence_import_data
    for k,v in dict(convert_scene=True,convert_scene_unit=False,
        animation_length=ue.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME,
        use_default_sample_rate=False,custom_sample_rate=60,do_not_import_curve_with_zero=False,
        delete_existing_morph_target_curves=False).items():data.set_editor_property(k,v)
    job=ue.AssetImportTask()
    job.filename=str(fbx)
    job.destination_name=name
    job.destination_path=anims
    job.automated=True
    job.replace_existing=True
    job.replace_existing_settings=True
    job.save=False
    job.options=ui
    tools.import_asset_tasks([job])
    seq=next((a for a in job.get_objects() if isinstance(a,ue.AnimSequence) and a.get_path_name().split('.')[0]==path),None)
    if not seq or seq.get_editor_property("skeleton")!=skel:raise RuntimeError("Import failed "+name)
    if abs(seq.get_play_length()-(row['frames']-1)/60.)>.002:raise RuntimeError("Wrong source interval "+name)
    # R6 renders from the synchronized attack state, remove only old moth FX notifies.
    for track in ('VFX_WingGust','VFX_Lullaby'):
        ue.AnimationLibrary.remove_animation_notify_events_by_track(seq,ue.Name(track))
    seq.set_editor_property("enable_root_motion",False)
    seq.set_editor_property("force_root_lock",False)
    # UE 5.8 exposes platform_target_frame_rate as read-only. The FBX
    # sampler owns the timebase. Refuse to publish a decimated sequence.
    samples=int(ue.AnimationLibrary.get_num_frames(seq))
    if samples not in (row["frames"]-1,row["frames"]):
        raise RuntimeError(f"Unexpected sample count {name} {samples}")
    safe_file(name)
    if not lib.save_loaded_asset(seq,False):raise RuntimeError("Save failed "+name)
    saved[name]=dict(package=path,skeleton=skel.get_path_name(),fps=60,frames=samples,seconds=seq.get_play_length(),
                     sha256=digest(file),fbx_sha256=digest(fbx))
    report.write_text(json.dumps(saved,indent=2),encoding="utf8")
    ue.log(marker+"_SAVED "+name)
ue.log(marker+"_COMPLETE "+str(len(saved)))



import unreal as u
def build_material():
    path='/Game/Monsters/CrimsonAntlerMoth/VFX'
    name='M_Moth_Filament_R6'
    lib=u.MaterialEditingLibrary
    mat=u.load_asset(path+'/'+name) if u.EditorAssetLibrary.does_asset_exist(path+'/'+name) else u.AssetToolsHelpers.get_asset_tools().create_asset(name,path,u.Material,u.MaterialFactoryNew())
    lib.delete_all_material_expressions(mat)
    mat.set_editor_property('two_sided',True)
    mat.set_editor_property('shading_model',u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property('blend_mode',u.BlendMode.BLEND_ADDITIVE)
    def node(cls,x,y,**kw):
        n=lib.create_material_expression(mat,cls,x,y)
        for k,v in kw.items():n.set_editor_property(k,v)
        return n
    v=node(u.MaterialExpressionVertexColor,-900,-90)
    uv=node(u.MaterialExpressionTextureCoordinate,-900,110)
    z=node(u.MaterialExpressionPixelDepth,-900,270)
    pins=[]
    for k in ['Coords','Weight','Zcm']:
        pin=u.CustomInput()
        pin.set_editor_property('input_name',k)
        pins.append(pin)
    # Continuous, feathered strips and soft radial billboards use the same signed UV domain.
    mask=node(u.MaterialExpressionCustom,-490,155,description='Silk falloff',inputs=pins,output_type=u.CustomMaterialOutputType.CMOT_FLOAT1,
        code='float d=saturate(1.0-dot(Coords,Coords)); return Weight*d*d*(0.38+0.62*d*d)*smoothstep(12.,55.,Zcm);')
    def wire(s,p,d,k):
        if not lib.connect_material_expressions(s,p,d,k): raise RuntimeError('pin '+k)
    wire(uv,'',mask,'Coords')
    wire(v,'A',mask,'Weight')
    wire(z,'',mask,'Zcm')
    gain=node(u.MaterialExpressionMultiply,-600,-190,const_b=3.4)
    wire(v,'',gain,'A')
    ev=node(u.MaterialExpressionEyeAdaptationInverse,-280,-190)
    wire(gain,'',ev,'LightValueInput')
    if not lib.connect_material_property(ev,'',u.MaterialProperty.MP_EMISSIVE_COLOR):raise RuntimeError('emissive')
    if not lib.connect_material_property(mask,'',u.MaterialProperty.MP_OPACITY):raise RuntimeError('opacity')
    lib.recompile_material(mat)
    if not u.EditorAssetLibrary.save_loaded_asset(mat,False):raise RuntimeError('material save')
    u.log('MOTH_R6_MATERIAL '+mat.get_path_name())
build_material()

"""Read production AnimSequence poses without starting gameplay or modifying packages."""
from pathlib import Path
import json,os,hashlib
import unreal as u
root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
folder=Path(os.getenv('MOTH_REVIEW_WORK',str(root/'Work/CrimsonAntlerMothPreviewR4')))
folder.mkdir(exist_ok=True,parents=True)
prefix='/Game/Monsters/CrimsonAntlerMoth'
mesh=u.load_asset(prefix+'/SK_CrimsonAntlerMoth')
ref=mesh.get_editor_property('skeleton').get_reference_pose()
E=u.AnimPoseExtensions
joints=[str(n) for n in E.get_bone_names(ref)]
opt=u.AnimPoseEvaluationOptions()
opt.optional_skeletal_mesh=mesh
opt.incorporate_root_motion_into_pose=False
opt.evaluation_type=u.AnimDataEvalType.COMPRESSED
def sample(pose):
    transforms=[]
    for b in joints:
        x=E.get_bone_pose(pose,b,u.AnimPoseSpaces.WORLD)
        p=x.translation
        q=x.rotation
        s=x.scale3d
        transforms.append([p.x,p.y,p.z,q.x,q.y,q.z,q.w,s.x,s.y,s.z])
    return transforms
out={'bones':joints,'rest':sample(ref),'clips':{},'sha256':{},'rate':60}
quarters={}
for k in ('Idle','Attack_AntlerRam','Attack_MeleeSweep','Attack_Dive','Attack_WingGust','Skill_Lullaby'):
    path=prefix+'/Animations/AS_CrimsonAntlerMoth_'+k
    asset=u.load_asset(path)
    dt=asset.get_play_length()
    frames=int(round(dt*60))
    out['clips'][k]=[sample(E.get_anim_pose_at_time(asset,min(dt,f/60),opt)) for f in range(frames+1)]
    if os.getenv('MOTH_REVIEW_SUB') and k not in ('Idle','FlyForward'):
        quarters[k]=[sample(E.get_anim_pose_at_time(asset,min(dt,f/240),opt)) for f in range(frames*4+1)]
    out['sha256'][k]=hashlib.sha256((root/'Content'/(path[6:]+'.uasset')).read_bytes()).hexdigest()
    u.log('MOTH_POSE '+k+' '+str(frames+1))
(folder/'ue.json').write_text(json.dumps(out,separators=(',',':')),encoding='utf8')
if quarters:(folder/'ue-quarter.json').write_text(json.dumps(quarters,separators=(',',':')),encoding='utf8')
