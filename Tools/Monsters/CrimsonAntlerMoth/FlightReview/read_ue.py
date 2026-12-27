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
for k in ('Knockdown','DownedLoop','KnockdownRecover','Death','Idle','FlyForward'):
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
