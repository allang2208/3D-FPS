"""Read the compressed key trajectories for the requested tactical sprint preflight."""
from pathlib import Path
import unreal as u,os,json,gzip
work=Path(os.environ['M16_WORK'])
catalog=json.loads((work/'catalog.json').read_text('utf8'))
names=['clavicle_l','upperarm_l','lowerarm_l','hand_l','clavicle_r','upperarm_r','lowerarm_r','hand_r','WPN_root','WPN_SOCKET_Muzzle']
for digit in ('index','middle','thumb','pinky','ring'):
    if digit!='thumb':names.append(digit+'_metacarpal_l')
    names.extend(digit+'_'+j+'_l' for j in ('01','02','03'))
for g,bank in catalog.items():
    opts=u.AnimPoseEvaluationOptions()
    opts.evaluation_type=u.AnimDataEvalType.COMPRESSED
    opts.optional_skeletal_mesh=u.load_asset(bank['mesh'])
    result={}
    for record in bank['clips']:
        k=record['key']
        if k not in ('idle','sprint_in','sprint_loop','sprint_out','super_sprint_in','super_sprint_loop','super_sprint_out','group','group_ads','fire','aim_idle'):continue
        seq=u.load_asset(record['path'])
        n=1 if k in ('idle','aim_idle') else int(round(seq.get_play_length()*120.))+1
        rows=[]
        for i in range(n):
            pose=u.AnimPoseExtensions.get_anim_pose_at_time(seq,min(i/120.,seq.get_play_length()),opts)
            row=[]
            for bone in names:
                tf=u.AnimPoseExtensions.get_bone_pose(pose,bone,u.AnimPoseSpaces.WORLD)
                p,q=tf.translation,tf.rotation
                row.append([p.x,p.y,p.z,q.x,q.y,q.z,q.w])
            rows.append(row)
        result[k]=rows
    with gzip.open(work/(g+'.json.gz'),'wt',compresslevel=2,encoding='utf8') as dst:json.dump(dict(names=names,clips=result),dst,separators=(',',':'))
    print('M16_SAMPLE',g,len(result),flush=True)
