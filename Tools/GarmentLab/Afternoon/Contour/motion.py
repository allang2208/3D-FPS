"""Offline native skeleton evaluation of the requested garment check poses. Read-only UE inputs."""
from pathlib import Path
import json,unreal as u,hashlib
P=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
a=P/'SourceAssets/Afternoon/Garments/R8/Author'
if '-run=pythonscript' not in u.SystemLibrary.get_command_line().lower() and u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world():
    raise RuntimeError('PIE active')
rig=json.loads((a/'rig.json').read_bytes())
mesh=u.load_asset(rig['source']['ref'])
names=[b['name'] for b in rig['bones']]
opt=u.AnimPoseEvaluationOptions()
opt.optional_skeletal_mesh=mesh
opt.evaluation_type=u.AnimDataEvalType.COMPRESSED
opt.incorporate_root_motion_into_pose=False
folder='/Game/Characters/KaitlinPlayer20261023/Motion/Animations/'
def pack(t):
    p,q,s=t.translation,t.rotation,t.scale3d
    return [p.x,p.y,p.z,q.x,q.y,q.z,q.w,s.x,s.y,s.z]
clips={}
for key,name,times in [
 ('ADS','K_6a090b598e_J_MF_Rifle_Idle_ADS',[.45]),
 ('Reload','K_216c8a3d58_J_MM_Rifle_Reload',[.32,.65]),
 ('BlockHit','K_61e54e4729_J_SK_KayKit_Medium_Anim_Melee_Block_Hit',[.33,.62]),
 ('GuardHit','K_b55a48bf0b_J_Hammer_Anatomical_GuardHit',[.4]),
 ('Spin','K_8eac32ade9_J_SK_KayKit_Medium_Anim_Melee_2H_Attack_Spin',[.21,.49,.72]),
 ('Death','K_0e62996f75_J_Death_Standing',[.46,1.]),
 ('CrouchDeath','K_bc4946f5fe_J_Death_Crouched',[1.])]:
    clip=u.load_asset(folder+name)
    if not clip:raise RuntimeError(name)
    path=P/'Content'/(folder[6:]+name+'.uasset')
    record=clips[key]=dict(source=folder+name,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),poses={})
    for ratio in times:
        pose=u.AnimPoseExtensions.get_anim_pose_at_time(clip,clip.get_play_length()*ratio,opt)
        record['poses'][str(round(100*ratio))]=[pack(u.AnimPoseExtensions.get_bone_pose(pose,n,u.AnimPoseSpaces.WORLD)) for n in names]
    u.log('AFTERNOON_SAMPLED '+key)
(a/'motion.json').write_text(json.dumps(dict(bones=names,clips=clips),separators=(',',':')))
u.log('AFTERNOON_COMPLETE motion')
