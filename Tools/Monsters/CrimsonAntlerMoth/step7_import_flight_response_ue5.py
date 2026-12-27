"""Update only existing animation packages, without deleting mesh or skeleton dependencies."""
from pathlib import Path
import json, hashlib, os
import unreal as ue

batch=Path(os.getenv("FPSGAME_MOTH_FLIGHT_BATCH","F:/FPSGAMEData/ArtProduction/CrimsonAntlerMoth/FlightR4_20261227"))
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
contact={'Knockdown','DownedLoop','KnockdownRecover','Death'}
expected=contact if os.getenv("MOTH_CONTACT_ONLY")=="1" else contact | {
    'Idle','FlyForward','Hit','Stun','Attack_AntlerRam','Attack_MeleeSweep','Attack_Dive','Attack_WingGust','Skill_Lullaby'}
if not skel or set(meta)!=expected:raise RuntimeError("Unexpected motion selection or skeleton")
marker="MOTH_R5" if expected==contact else "MOTH_R4"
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
