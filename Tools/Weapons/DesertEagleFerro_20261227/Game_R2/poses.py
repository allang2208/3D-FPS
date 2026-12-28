import unreal as u, sys, math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from env import *
ep=u.AnimPoseExtensions
def mat(t):
    p,q,s=t.translation,t.rotation,t.scale3d
    return [p.x,p.y,p.z,q.w,q.x,q.y,q.z,s.x,s.y,s.z]
def pose(clip,opts,time):return ep.get_anim_pose_at_time(clip,time,opts)
def data(p,ref=False):
    fn=ep.get_ref_bone_pose if ref else ep.get_bone_pose
    return {str(n):mat(fn(p,n,u.AnimPoseSpaces.WORLD)) for n in ep.get_bone_names(p)}
for hand in ['solo','r','l']:
    dual=hand!='solo'
    folder='/Game/Weapons/'+('DualAkimboMW19_20261220/DesertEagle/'+hand if dual else 'DesertEagle/R13/Single')
    key='SK_Dual_DE50_'+hand if dual else 'SK_DE50_Manny'
    stock=u.load_asset(folder+'/'+key)
    mesh=u.load_asset('/Game/Weapons/DesertEagle/FerroMKIV_20261228/'+key.replace('DE50_','DE50_Ferro_'))
    opts=u.AnimPoseEvaluationOptions()
    opts.evaluation_type=u.AnimDataEvalType.COMPRESSED
    opts.optional_skeletal_mesh=mesh
    ref=u.AnimPoseEvaluationOptions()
    ref.optional_skeletal_mesh=stock
    clips={}
    for role in ['idle','idle_empty','reload','reload_empty']:
        name=folder.replace('R13','R12')+'/Animations/'+('A_Dual_DE50_'+hand+'_' if dual else 'A_DE50_')+role
        clip=u.load_asset(name)
        if not clip:raise RuntimeError(name)
        n=round(clip.get_play_length()*60) if 'reload' in role else 0
        if role=='idle':
            info=dict(mesh=mesh.get_path_name(),stock=stock.get_path_name(),skeleton=mesh.skeleton.get_path_name(),match=mesh.skeleton==stock.skeleton,morphs=[str(k) for k in mesh.get_all_morph_target_names()],ref=data(pose(clip,opts,0),True),stock_ref=data(pose(clip,ref,0),True))
        clips[role]=dict(path=name,length=clip.get_play_length(),poses=[data(pose(clip,opts,min(k/60.,clip.get_play_length()))) for k in range(n+1)])
        u.log('POSE_READ '+hand+' '+role+' '+str(n+1))
    info['clips']=clips
    (out/('poses_'+hand+'.json')).write_text(json.dumps(info,separators=(',',':')),encoding='utf8')
