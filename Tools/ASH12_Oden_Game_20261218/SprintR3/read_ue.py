"""Read the live compressed Oden keys used by the lift. No saving or map change."""
import unreal as u
from pathlib import Path
import json
project=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
work=project/'Work/ASH12_Oden_Game_20261218'
catalog=json.loads((work/'catalog.json').read_text('utf8'))
out={}
names=['clavicle_l','upperarm_l','lowerarm_l','hand_l','clavicle_r','upperarm_r','lowerarm_r','hand_r','WPN_root','WPN_SOCKET_Muzzle']
for digit in ('index','middle','thumb','pinky','ring'):
    if digit!='thumb':names.append(digit+'_metacarpal_l')
    names.extend(digit+'_'+j+'_l' for j in ('01','02','03'))
for v in ('OT','EX','RL'):
    opt=u.AnimPoseEvaluationOptions()
    opt.evaluation_type=u.AnimDataEvalType.COMPRESSED
    opt.optional_skeletal_mesh=u.load_asset(catalog[v]['mesh'])
    out[v]={}
    for k in ('idle','sprint_loop','super_sprint_in','super_sprint_loop'):
        clip=u.load_asset(f'/Game/Weapons/ASH12/Oden_R1/{v}/A_ASH12_{v}_{k}')
        rows=[]
        count=1 if k=='idle' else int(round(clip.get_play_length()*120))+1
        for i in range(count):
            pose=u.AnimPoseExtensions.get_anim_pose_at_time(clip,min(i/120.,clip.get_play_length()),opt)
            row=[]
            for bone in names:
                tf=u.AnimPoseExtensions.get_bone_pose(pose,bone,u.AnimPoseSpaces.WORLD)
                p,q=tf.translation,tf.rotation
                row.append([p.x,p.y,p.z,q.x,q.y,q.z,q.w])
            rows.append(row)
        out[v][k]=rows
    u.log('ODEN_LIFT_READ '+v)
(work/'SprintR3/compressed.json').write_text(json.dumps({'bones':names,'data':out},separators=(',',':')),'utf8')
