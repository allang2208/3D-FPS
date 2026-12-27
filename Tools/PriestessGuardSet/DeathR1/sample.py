"""Extract compressed component-space poses from the actual guard sequences."""
from pathlib import Path
import gzip,json,os,hashlib
import unreal as u
d=Path(os.environ['PG_DEATH_WORK'])
name='/Game/Characters/ModularOutfit20260924/PriestessGuardSet20261222/Guard'
sk=u.load_asset(name+'/Mesh/SK_PG_Guard_Halberd')
opt=u.AnimPoseEvaluationOptions()
opt.optional_skeletal_mesh=sk;opt.should_retarget=True
opt.incorporate_root_motion_into_pose=False
opt.evaluation_type=u.AnimDataEvalType.COMPRESSED
ext=u.AnimPoseExtensions;world=u.AnimPoseSpaces.WORLD
ref=sk.skeleton.get_reference_pose()
bones=ext.get_bone_names(ref)
def sample(pose):
    ret=[]
    for bone in bones:
        m=ext.get_bone_pose(pose,bone,world)
        p=m.translation;q=m.rotation;s=m.scale3d
        ret.append([p.x,p.y,p.z,q.x,q.y,q.z,q.w,s.x,s.y,s.z])
    return ret
s={'bones':list(map(str,bones)),'ref':sample(ref),'clips':{},'sha256':{}}
for tag,count in [('Death',145),('DeathDown',145),('Knockdown',145),('Idle',41)]:
    path=name+'/Animations/A_PG_'+tag
    a=u.load_asset(path)
    sec=a.get_play_length()
    s['clips'][tag]=[sample(ext.get_anim_pose_at_time(a,min(sec,i/60.),opt)) for i in range(count)]
    s['sha256'][tag]=hashlib.sha256((Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir()))/(path[6:]+'.uasset')).read_bytes()).hexdigest()
    u.log('PG_DROP sampled '+tag+' '+str((len(bones),count)))
with gzip.open(d/'sampled.json.gz','wt',compresslevel=2) as file:json.dump(s,file,separators=(',',':'))
