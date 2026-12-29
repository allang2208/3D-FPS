from pathlib import Path
import sys, json, traceback
project=Path(__file__).resolve().parents[4]
sys.path.insert(0,str(project/'Tools/Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__,writes=False)
import unreal as u
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=project: raise RuntimeError('FPSGAME host required')
work=project/'Work/MW19BoltSlapR8Restore_20261226/SlapR2_20261229'
work.mkdir(parents=True,exist_ok=True)
P=u.AnimPoseExtensions
opt=u.AnimPoseEvaluationOptions()
opt.evaluation_type=u.AnimDataEvalType.COMPRESSED
keys=['WPN_root','upperarm_l','lowerarm_l','hand_l','middle_01_l','index_01_l','WPN_bolt','WPN_BoltCatch']
def trs(t):
    p,q=t.translation,t.rotation
    return [p.x,p.y,p.z,q.x,q.y,q.z,q.w]
out={}
for fam in ('QBZ191','M4A1','HK416','M16'):
    folder=project/'Content/Weapons'/('M16A2/MW19_R1' if fam=='M16' else 'M4A1_MW19_R8/'+fam+'/Animations')
    for file in sorted(folder.rglob('A_*_reload_empty*.uasset')):
        key='/Game/'+file.relative_to(project/'Content').with_suffix('').as_posix()
        seq=u.load_asset(key)
        dur=seq.get_play_length()
        drum='drum' in key
        first=98 if drum else 64
        last=184 if drum else 118
        rows=[]
        for k in range(first,last+1):
            pose=P.get_anim_pose_at_time(seq,k/60.,opt)
            if k==first:
                names=set(map(str,P.get_bone_names(pose)))
                picked=[b for b in keys if b in names]
            rows.append([trs(P.get_bone_pose(pose,b,u.AnimPoseSpaces.WORLD)) for b in picked])
        out[file.stem]=dict(path=key,duration=dur,bones=picked,first=first,rows=rows)
    (work/'poses.json').write_text(json.dumps(out,separators=(',',':')),'utf8')
    u.log('SLAP_POSE '+fam+' '+str(len(out)))
