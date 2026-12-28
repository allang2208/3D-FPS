"""Sample entire routed character animations at native key times. Read-only on UE content."""
from pathlib import Path
import unreal as u,hashlib,json,struct,gc
P=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
root=P/'SourceAssets/Afternoon/Garments/R10/Author/Tracks'
root.mkdir(exist_ok=True,parents=True)
if '-run=pythonscript' not in u.SystemLibrary.get_command_line().lower() and u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world():
    raise RuntimeError('PIE active')
rig=json.loads((root.parent/'rig.json').read_bytes())
mesh=u.load_asset(rig['source']['ref'])
names=[b['name']for b in rig['bones']]
opts=u.AnimPoseEvaluationOptions()
opts.optional_skeletal_mesh=mesh
opts.evaluation_type=u.AnimDataEvalType.COMPRESSED
opts.incorporate_root_motion_into_pose=False
folder='/Game/Characters/KaitlinPlayer20261023/Motion/Animations/'
manifest=dict(bones=names,mesh=mesh.get_path_name(),clips={})
def pack(t):
    p,q,s=t.translation,t.rotation,t.scale3d
    return (p.x,p.y,p.z,q.x,q.y,q.z,q.w,s.x,s.y,s.z)
for label,name in [
 ('Death','K_0e62996f75_J_Death_Standing'),
 ('CrouchDeath','K_bc4946f5fe_J_Death_Crouched'),
 ('Knockdown','K_Knockdown_Standing'),
 ('Land','K_6519d2b9f3_J_MM_Land'),
 ('SlideIn','K_32f2767533_J_M_Relaxed_Slide_FootOut_Into_Sprint_Rfoot'),
 ('StandUp','K_f44df44cd0_J_M_Relaxed_Slide_FootOut_Out_Idle_Stand'),
 ('CrouchWalk','K_cefd421ec3_J_M_Neutral_Crouch_Loop_F'),
 ('Spin','K_8eac32ade9_J_SK_KayKit_Medium_Anim_Melee_2H_Attack_Spin')]:
    path=folder+name;clip=u.load_asset(path)
    if not clip:raise RuntimeError('Missing motion '+name)
    duration=clip.get_play_length()
    count=int(clip.get_number_of_sampled_keys()) if hasattr(clip,'get_number_of_sampled_keys') else round(duration*60.)+1
    if count<2:raise RuntimeError('Empty '+name)
    with (root/(label+'.bin')).open('wb') as f:
        for i in range(count):
            pose=u.AnimPoseExtensions.get_anim_pose_at_time(clip,i*duration/(count-1),opts)
            values=[v for key in names for v in pack(u.AnimPoseExtensions.get_bone_pose(pose,key,u.AnimPoseSpaces.WORLD))]
            f.write(struct.pack('<%df'%len(values),*values))
    manifest['clips'][label]=dict(asset=path,keys=count,duration=duration,sha256=hashlib.sha256((P/'Content'/(path[6:]+'.uasset')).read_bytes()).hexdigest())
    (root/'manifest.json').write_text(json.dumps(manifest,indent=1))
    u.log('AFTERNOON_SAMPLED '+label+' '+str(count))
    gc.collect()
u.log('AFTERNOON_COMPLETE motion')
