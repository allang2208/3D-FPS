"""Read back only the Desert Eagle reserve and fixed weapon bones in UE's compressed clips."""
import unreal as u
import json,math
from pathlib import Path
here=Path(__file__).resolve().parent
job=here.parents[1]/'Work'/here.name
opts=u.AnimPoseEvaluationOptions()
opts.evaluation_type=u.AnimDataEvalType.COMPRESSED
opts.optional_skeletal_mesh=u.load_asset('/Game/Weapons/DesertEagle/R13/Single/SK_DE50_Manny')
state=json.loads((job/'ue_import.json').read_text())
report={}
def v(t):return (t.x,t.y,t.z)
def bone(pose,n):return u.AnimPoseExtensions.get_bone_pose(pose,n,u.AnimPoseSpaces.WORLD)
for rel in state['saved']:
    if '/DesertEagle/' not in rel:continue
    clip=u.load_asset(rel)
    if not clip:raise ValueError(rel)
    poses=[]
    length=clip.get_play_length()
    for i in range(157):
        p=u.AnimPoseExtensions.get_anim_pose_at_time(clip,min(length,i/120.),opts)
        spare=bone(p,'DE_MagazineB')
        mag=bone(p,'WPN_SOCKET_Magazine')
        grip=bone(p,'WPN_root')
        poses.append((v(spare.translation),v(spare.scale3d),v(mag.translation),v(mag.scale3d),v(grip.translation)))
    ratio=max(max(abs(x) for x in b)/max(.000001,max(abs(x) for x in d)) for a,b,c,d,g in poses)
    drift=max(math.dist(a,poses[0][0]) for a,b,c,d,g in poses)
    reach=[math.dist(c,g) for a,b,c,d,g in poses]
    report[rel]=dict(samples=len(poses),seconds=length,spare_scale_ratio=ratio,spare_max_drift_cm=drift,
        seated_range_cm=[min(reach),max(reach)],start=poses[0],contact=poses[32])
(job/'compressed_de50.json').write_text(json.dumps(report,indent=2))
u.log('PAIR_SAVED reserve '+str(len(report))+' clips max scale ratio '+str(max(r['spare_scale_ratio'] for r in report.values())))
