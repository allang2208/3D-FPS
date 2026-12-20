"""Read only the Oden hand and gun bones for the requested support/contact comparison."""
import unreal as u
from pathlib import Path
import json
project=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
out=project/'Work/ASH12_Oden_Game_20261218'
ed=u.get_editor_subsystem(u.UnrealEditorSubsystem)
if not (out/'installed.json').exists():raise RuntimeError('Wrong editor host')
if ed and ed.get_game_world():raise RuntimeError("PIE active")
data=json.loads((out/'catalog.json').read_text('utf8'))
tracks={}
for v,bank in data.items():
    opts=u.AnimPoseEvaluationOptions()
    opts.evaluation_type=u.AnimDataEvalType.COMPRESSED
    opts.optional_skeletal_mesh=u.load_asset(bank['mesh'])
    names=[s for s in bank['bones'] if s.endswith('_l') and s.split('_')[0] in ['hand','upperarm','lowerarm','clavicle','index','middle','ring','pinky','thumb']]+['WPN_root','WPN_RearSight','WPN_FrontSight']
    tracks[v]={'names':names,'clips':{}}
    for k in bank['clips']:
        if k.startswith('ref_') or k.startswith('grip_'):continue
        clip=u.load_asset(f'/Game/Weapons/ASH12/Oden_R1/{v}/A_ASH12_{v}_{k}')
        model=clip.get_editor_property('data_model_interface')
        n=model.get_number_of_keys()
        rows=[]
        for i in range(n):
            pose=u.AnimPoseExtensions.get_anim_pose_at_time(clip,min(i/60.,clip.get_play_length()),opts)
            row=[]
            for b in names:
                tf=u.AnimPoseExtensions.get_bone_pose(pose,b,u.AnimPoseSpaces.WORLD)
                p,q=tf.translation,tf.rotation
                row.append([p.x,p.y,p.z,q.x,q.y,q.z,q.w])
            rows.append(row)
        tracks[v]['clips'][k]=rows
    print('ODEN_READBACK',v,len(tracks[v]['clips']))
(out/'contacts.json').write_text(json.dumps(tracks,separators=(',',':')),encoding='utf8')
print('ODEN_HOST',str(project),bool(ed and ed.get_game_world()),len(u.EditorLoadingAndSavingUtils.get_dirty_content_packages()),len(u.EditorLoadingAndSavingUtils.get_dirty_map_packages()))
